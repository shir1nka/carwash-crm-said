import cv2
import numpy as np
import time
import json
import base64
import httpx
import threading
from typing import Optional
from src.config import config, CameraConfig
from src.camera import Camera
from src.models.lpr import LPRModel, TariffClassifier, FaceRecognizer
from src.models.tracker import ByteTrack, compute_session_id
from src.sync import get_db, insert_visit, add_event, get_unsynced_visits, get_unsynced_events, mark_synced


class Pipeline:
    def __init__(self):
        self.lpr = LPRModel()
        self.tariff_cls = TariffClassifier()
        self.face_recognizer = FaceRecognizer()
        self.tracker = ByteTrack()
        self.cameras: dict[str, Camera] = {}
        self.running = False

    def start_cameras(self):
        for cam_cfg in config.cameras:
            cam = Camera(cam_cfg)
            cam.start()
            self.cameras[cam_cfg.name] = cam
            print(f"[Camera] Started {cam_cfg.name} ({cam_cfg.role})")

    def process_entry(self, frame: np.ndarray) -> Optional[dict]:
        result = self.lpr.detect_plate(frame)
        if result is None:
            return None
        plate, conf, plate_crop = result
        if conf < config.confidence_threshold:
            return None
        session_id = compute_session_id(plate)
        _, buffer = cv2.imencode(".jpg", plate_crop)
        plate_photo = base64.b64encode(buffer).decode()
        return {"plate_number": plate, "session_id": session_id, "confidence": conf,
                "plate_photo": plate_photo, "event": "entry"}

    def process_post(self, frame: np.ndarray, post: int) -> Optional[dict]:
        tariff, conf = self.tariff_cls.classify(frame)
        if tariff is None or conf < config.confidence_threshold:
            return None
        face_id = self.face_recognizer.recognize(frame)
        return {"event": "post_update", "post_number": post, "tariff_code": tariff,
                "confidence": conf, "employee_id": face_id}

    def process_exit(self, frame: np.ndarray) -> Optional[dict]:
        result = self.lpr.detect_plate(frame)
        if result is None:
            return None
        plate, conf, _ = result
        if conf < config.confidence_threshold:
            return None
        return {"event": "exit", "plate_number": plate, "confidence": conf}

    def handle_entry(self, event: dict):
        print(f"[Entry] {event['plate_number']}")
        conn = get_db()
        insert_visit(conn, event["plate_number"], event["session_id"])
        add_event(conn, "entry", event)
        conn.close()

    def handle_post(self, event: dict):
        print(f"[Post {event['post_number']}] {event['tariff_code']}")
        conn = get_db()
        add_event(conn, "post_update", event)
        conn.close()

    def handle_exit(self, event: dict):
        print(f"[Exit] {event['plate_number']}")
        conn = get_db()
        add_event(conn, "exit", event)
        conn.close()

    def run_frame(self):
        for name, cam in self.cameras.items():
            frame = cam.get_frame(timeout=0.1)
            if frame is None:
                continue
            role = cam.config.role
            if role == "entry":
                event = self.process_entry(frame)
                if event:
                    self.handle_entry(event)
            elif role == "post":
                event = self.process_post(frame, cam.config.post_number)
                if event:
                    self.handle_post(event)
            elif role == "exit":
                event = self.process_exit(frame)
                if event:
                    self.handle_exit(event)

    def sync_to_cloud(self):
        conn = get_db()
        visits = get_unsynced_visits(conn)
        events = get_unsynced_events(conn)
        conn.close()

        if not visits and not events:
            return

        try:
            with httpx.Client(timeout=10) as client:
                headers = {"Authorization": f"Bearer {config.api_key}"} if config.api_key else {}
                for v in visits:
                    payload = {"location_id": config.location_id, "plate_number": v["plate_number"],
                               "session_id": v["session_id"], "post_number": v["post_number"]}
                    r = client.post(f"{config.api_url}/visits/", json=payload, headers=headers)
                    if r.status_code in (200, 201):
                        conn = get_db()
                        mark_synced(conn, "visits", [v["id"]])
                        conn.close()

                for e in events:
                    conn = get_db()
                    mark_synced(conn, "events", [e["id"]])
                    conn.close()
        except Exception as ex:
            print(f"[Sync] Error: {ex}")

    def sync_loop(self):
        while self.running:
            time.sleep(config.sync_interval)
            self.sync_to_cloud()

    def start(self):
        self.running = True
        self.start_cameras()
        threading.Thread(target=self.sync_loop, daemon=True).start()
        print("[Pipeline] Started")
        try:
            while self.running:
                self.run_frame()
                time.sleep(0.03)
        except KeyboardInterrupt:
            self.stop()

    def stop(self):
        self.running = False
        for cam in self.cameras.values():
            cam.stop()
        print("[Pipeline] Stopped")
