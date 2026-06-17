import time
import json
import cv2
import numpy as np
import httpx
import threading
from typing import Optional
from src.config import config
from src.camera import Camera


class AttendanceTracker:
    def __init__(self):
        self.fr = None
        self.known_encodings = {}
        self.known_ids = {}
        self.employee_names = {}
        self.last_seen = {}
        self.last_checkin = {}
        self.checked_in = set()
        self.report_interval = 30
        self.timeout_minutes = 15
        self._init_face()
        self._load_employees()

    def _init_face(self):
        try:
            import face_recognition
            self.fr = face_recognition
        except Exception as e:
            print(f"[Attendance] face_recognition not available: {e}")
            self.fr = None

    def _load_employees(self):
        if not config.api_key:
            print("[Attendance] No API key, cannot load employees")
            return
        try:
            with httpx.Client(timeout=10) as client:
                headers = {"Authorization": f"Bearer {config.api_key}"}
                r = client.get(f"{config.api_url}/employees?location_id={config.location_id}", headers=headers)
                if r.status_code != 200:
                    print(f"[Attendance] Failed to load employees: {r.status_code}")
                    return
                employees = r.json()
                for emp in employees:
                    if emp.get("face_encoding"):
                        try:
                            enc = np.array(json.loads(emp["face_encoding"]))
                            self.known_encodings[emp["id"]] = enc
                            self.known_ids[emp["id"]] = emp["id"]
                            self.employee_names[emp["id"]] = emp["full_name"]
                        except Exception as e:
                            print(f"[Attendance] Bad encoding for {emp['full_name']}: {e}")
                print(f"[Attendance] Loaded {len(self.known_encodings)} faces")
        except Exception as e:
            print(f"[Attendance] Load error: {e}")

    def recognize(self, frame: np.ndarray) -> Optional[str]:
        if self.fr is None or not self.known_encodings:
            return None
        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        face_locations = self.fr.face_locations(rgb)
        if not face_locations:
            return None
        face_encodings = self.fr.face_encodings(rgb, face_locations)
        for encoding in face_encodings:
            matches = self.fr.compare_faces(list(self.known_encodings.values()), encoding, tolerance=0.6)
            if True in matches:
                idx = matches.index(True)
                return list(self.known_encodings.keys())[idx]
        return None

    def send_checkin(self, employee_id: str, loc_id: str):
        try:
            with httpx.Client(timeout=5) as client:
                headers = {"X-API-Key": config.api_key} if config.api_key else {}
                r = client.post(f"{config.api_url}/attendance/check-in", json={
                    "employee_id": employee_id,
                    "location_id": loc_id,
                    "face_confidence": 0.9,
                }, headers=headers)
                if r.status_code in (200, 201):
                    print(f"[Attendance] Check-in: {self.employee_names.get(employee_id, employee_id)}")
                    self.checked_in.add(employee_id)
        except Exception as e:
            print(f"[Attendance] Check-in error: {e}")

    def send_checkout(self, employee_id: str, loc_id: str):
        try:
            with httpx.Client(timeout=5) as client:
                headers = {"X-API-Key": config.api_key} if config.api_key else {}
                r = client.post(f"{config.api_url}/attendance/check-out", json={
                    "employee_id": employee_id,
                    "location_id": loc_id,
                    "face_confidence": 0.9,
                }, headers=headers)
                if r.status_code in (200, 201):
                    print(f"[Attendance] Check-out: {self.employee_names.get(employee_id, employee_id)}")
                    self.checked_in.discard(employee_id)
        except Exception as e:
            print(f"[Attendance] Check-out error: {e}")

    def process_frame(self, frame: np.ndarray):
        if self.fr is None:
            return
        now = time.time()
        employee_id = self.recognize(frame)
        if employee_id:
            self.last_seen[employee_id] = now
            if employee_id not in self.last_checkin or (now - self.last_checkin[employee_id]) > self.report_interval:
                self.send_checkin(employee_id, config.location_id)
                self.last_checkin[employee_id] = now

    def check_timeouts(self):
        now = time.time()
        for emp_id, last_seen in list(self.last_seen.items()):
            if now - last_seen > self.timeout_minutes * 60:
                if emp_id in self.checked_in:
                    self.send_checkout(emp_id, config.location_id)
                del self.last_seen[emp_id]

    def loop(self, stop_event: threading.Event, entry_cam: Camera):
        print("[Attendance] Loop started")
        while not stop_event.is_set():
            frame = entry_cam.get_frame(timeout=1.0)
            if frame is not None:
                self.process_frame(frame)
            self.check_timeouts()
            stop_event.wait(2.0)
