import cv2
import os
import time
import json
from datetime import datetime


class DataCollector:
    def __init__(self, output_dir: str = "dataset"):
        self.output_dir = output_dir
        self.session_id = datetime.now().strftime("%Y%m%d_%H%M%S")
        self.frame_count = 0
        self._init_dirs()

    def _init_dirs(self):
        for sub in ["entry", "exit", "post_t1", "post_t2", "post_t3",
                     "faces", "plates",
                     "equip_karcher", "equip_pena", "equip_pylesos",
                     "equip_gubka", "equip_vosk", "equip_sushka"]:
            os.makedirs(os.path.join(self.output_dir, sub), exist_ok=True)
        self.metadata_path = os.path.join(self.output_dir, "metadata.jsonl")

    def capture_from_camera(self, camera_id: int = 0, zone: str = "entry", interval: float = 0.5, max_frames: int = 1000):
        cap = cv2.VideoCapture(camera_id)
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)
        print(f"[Capture] Camera {camera_id} -> {zone}. Press Q to stop.")

        while self.frame_count < max_frames:
            ret, frame = cap.read()
            if not ret:
                break

            self.frame_count += 1
            timestamp = datetime.now().isoformat()
            filename = f"{zone}_{self.session_id}_{self.frame_count:06d}.jpg"
            filepath = os.path.join(self.output_dir, zone, filename)
            cv2.imwrite(filepath, frame)

            with open(self.metadata_path, "a") as f:
                f.write(json.dumps({"file": filename, "zone": zone, "timestamp": timestamp, "session": self.session_id}) + "\n")

            cv2.putText(frame, f"Frame {self.frame_count}", (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 255, 0), 2)
            cv2.imshow("Data Collection", frame)
            if cv2.waitKey(1) & 0xFF == ord('q'):
                break
            time.sleep(interval)

        cap.release()
        cv2.destroyAllWindows()
        print(f"[Capture] Done. {self.frame_count} frames saved to {self.output_dir}/{zone}/")

    def capture_from_rtsp(self, rtsp_url: str, zone: str = "entry", interval: float = 0.5):
        cap = cv2.VideoCapture(rtsp_url, cv2.CAP_FFMPEG)
        if not cap.isOpened():
            print(f"[ERROR] Cannot open {rtsp_url}")
            return

        print(f"[Capture] RTSP {rtsp_url} -> {zone}. Press Q to stop.")
        while True:
            ret, frame = cap.read()
            if not ret:
                break
            self.frame_count += 1
            filename = f"{zone}_{self.session_id}_{self.frame_count:06d}.jpg"
            filepath = os.path.join(self.output_dir, zone, filename)
            cv2.imwrite(filepath, frame)

            with open(self.metadata_path, "a") as f:
                f.write(json.dumps({"file": filename, "zone": zone, "timestamp": datetime.now().isoformat()}) + "\n")

            cv2.putText(frame, f"Frame {self.frame_count}", (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 255, 0), 2)
            cv2.imshow("Data Collection", frame)
            if cv2.waitKey(1) & 0xFF == ord('q'):
                break
            time.sleep(interval)

        cap.release()
        cv2.destroyAllWindows()
        print(f"[Capture] Done. {self.frame_count} frames.")

    def label_post(self, zone: str = "post_t1"):
        cap = cv2.VideoCapture(0)
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)
        print(f"[Label] Press 1=T1, 2=T2, 3=T3, S=skip. Q to quit.")

        while True:
            ret, frame = cap.read()
            if not ret:
                break
            cv2.imshow("Label Post", frame)
            key = cv2.waitKey(0) & 0xFF
            if key == ord('1'):
                self._save_labeled(frame, "post_t1")
                print("T1")
            elif key == ord('2'):
                self._save_labeled(frame, "post_t2")
                print("T2")
            elif key == ord('3'):
                self._save_labeled(frame, "post_t3")
                print("T3")
            elif key == ord('s'):
                continue
            elif key == ord('q'):
                break

        cap.release()
        cv2.destroyAllWindows()

    def _save_labeled(self, frame, subdir: str):
        self.frame_count += 1
        filename = f"{subdir}_{self.session_id}_{self.frame_count:06d}.jpg"
        filepath = os.path.join(self.output_dir, subdir, filename)
        cv2.imwrite(filepath, frame)
        with open(self.metadata_path, "a") as f:
            f.write(json.dumps({"file": filename, "label": subdir, "timestamp": datetime.now().isoformat()}) + "\n")

    def dataset_stats(self):
        stats = {}
        for root, dirs, files in os.walk(self.output_dir):
            for d in dirs:
                path = os.path.join(root, d)
                count = len([f for f in os.listdir(path) if f.endswith((".jpg", ".png"))])
                stats[d] = count
        return stats
