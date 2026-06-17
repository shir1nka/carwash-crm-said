import cv2
import numpy as np
import os
import json
from typing import Optional

MODELS_DIR = os.path.join(os.path.dirname(__file__), "..", "..", "models")


def _find_best(path: str, default: str) -> str:
    if os.path.exists(path):
        return path
    best = os.path.join(MODELS_DIR, "lpr", "weights", "best.pt")
    if os.path.exists(best):
        return best
    return default


class LPRModel:
    def __init__(self, model_path: str = None):
        self.model = None
        self.ocr = None
        self.model_path = model_path or _find_best(
            os.path.join(MODELS_DIR, "license-plate.pt"), "yolo11n.pt"
        )
        self._init_models()

    def _init_models(self):
        try:
            from ultralytics import YOLO
            self.model = YOLO(self.model_path)
            print(f"[LPR] Loaded model: {self.model_path}")
        except Exception as e:
            print(f"[LPR] Model error: {e}")
            self.model = None
        try:
            from paddleocr import PaddleOCR
            self.ocr = PaddleOCR(use_angle_cls=False, lang='en', use_gpu=False)
        except Exception as e:
            print(f"[LPR] OCR error: {e}")
            self.ocr = None

    def detect_plate(self, frame: np.ndarray) -> Optional[tuple[str, float, np.ndarray]]:
        if self.model is None:
            return None
        results = self.model(frame, conf=0.3, verbose=False)
        for r in results:
            for box in r.boxes:
                cls = int(box.cls[0])
                if cls == 2:
                    x1, y1, x2, y2 = map(int, box.xyxy[0])
                    conf = float(box.conf[0])
                    car_bottom = frame[max(0, y1 + (y2 - y1) // 2):y2, x1:x2]
                    if car_bottom.size == 0:
                        continue
                    text = self._find_plate_text(car_bottom)
                    if text:
                        return text, conf, car_bottom
        text = self._find_plate_text(frame)
        if text:
            return text, 0.5, frame
        return None

    def _find_plate_text(self, region: np.ndarray) -> Optional[str]:
        if self.ocr is None:
            return None
        try:
            result = self.ocr.ocr(region, cls=False)
            if result and result[0]:
                for line in result[0]:
                    if line and len(line) > 1:
                        text = line[1][0]
                        conf = line[1][1]
                        text_clean = text.replace(" ", "").upper()
                        letters = sum(c.isalpha() for c in text_clean)
                        digits = sum(c.isdigit() for c in text_clean)
                        if letters >= 1 and digits >= 1 and 4 <= len(text_clean) <= 10:
                            return text_clean
            return None
        except Exception:
            return None

    def _recognize_text(self, crop: np.ndarray) -> Optional[str]:
        return self._find_plate_text(crop)


class TariffClassifier:
    def __init__(self, model_path: str = None):
        self.model = None
        self.classes = ["T1", "T2", "T3"]
        model_path = model_path or _find_best(
            os.path.join(MODELS_DIR, "tariff", "weights", "best.pt"), "yolo11n-cls.pt"
        )
        self._init_model(model_path)

    def _init_model(self, path: str):
        try:
            from ultralytics import YOLO
            self.model = YOLO(path)
            print(f"[Tariff] Loaded: {path}")
        except Exception as e:
            print(f"[Tariff] Error: {e}")
            self.model = None

    def classify(self, frame: np.ndarray) -> tuple[Optional[str], float]:
        if self.model is None:
            return None, 0.0
        results = self.model(frame, verbose=False)
        for r in results:
            if r.probs is not None:
                top_idx = int(r.probs.top1)
                conf = float(r.probs.top1conf)
                if top_idx < len(self.classes):
                    return self.classes[top_idx], conf
        return None, 0.0


class FaceRecognizer:
    def __init__(self, db_path: str = None):
        self.fr = None
        self.known_encodings = {}
        self.known_names = {}
        db_path = db_path or os.path.join(MODELS_DIR, "faces.json")
        self._init_model()
        self._load_db(db_path)

    def _init_model(self):
        try:
            import face_recognition
            self.fr = face_recognition
        except Exception:
            self.fr = None

    def _load_db(self, path: str):
        if os.path.exists(path):
            with open(path) as f:
                data = json.load(f)
            for name, info in data.items():
                enc = np.array(info["encoding"])
                self.known_encodings[name] = enc
                self.known_names[name] = info.get("samples", 1)
            print(f"[Face] Loaded {len(self.known_encodings)} people")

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
