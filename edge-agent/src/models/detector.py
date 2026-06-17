import os
import cv2
import numpy as np
from typing import Optional

MODELS_DIR = os.path.join(os.path.dirname(__file__), "..", "..", "models")


class EquipmentDetector:
    def __init__(self, model_path: str = None, confidence: float = 0.5):
        self.model = None
        self.classes: list[str] = []
        self.confidence = confidence
        model_path = model_path or self._find_best()
        self._init_model(model_path)

    def _find_best(self) -> str:
        candidate = os.path.join(MODELS_DIR, "equipment", "weights", "best.pt")
        if os.path.exists(candidate):
            return candidate
        return os.path.join(MODELS_DIR, "yolo11n-cls.pt")

    def _init_model(self, path: str):
        try:
            from ultralytics import YOLO
            self.model = YOLO(path)
            if hasattr(self.model, "model") and hasattr(self.model.model, "names"):
                self.names = self.model.model.names
            else:
                self.names = {}
            print(f"[Equipment] Loaded: {path}")
            print(f"[Equipment] Classes: {list(self.names.values())}")
        except Exception as e:
            print(f"[Equipment] Error: {e}")
            self.model = None

    def classify(self, frame: np.ndarray) -> list[tuple[str, float]]:
        if self.model is None:
            return []
        results = self.model(frame, verbose=False)
        detected = []
        for r in results:
            if r.probs is not None:
                top5 = r.probs.top5
                top5conf = r.probs.top5conf
                for idx, conf in zip(top5, top5conf):
                    conf = float(conf)
                    if conf >= self.confidence and idx < len(self.names):
                        detected.append((str(self.names[idx]), conf))
        return detected


class TagAccumulator:
    def __init__(self, decay_frames: int = 30):
        self.tags: dict[str, float] = {}
        self.decay_frames = decay_frames
        self.frame_count = 0

    def update(self, detected: list[tuple[str, float]]):
        self.frame_count += 1
        for tag, conf in detected:
            if tag not in self.tags:
                self.tags[tag] = 0.0
            self.tags[tag] = max(self.tags[tag], conf)
        expired = [tag for tag in self.tags if self.tags[tag] <= 0]
        for tag in expired:
            del self.tags[tag]

    def get_active_tags(self) -> list[str]:
        return list(self.tags.keys())

    def reset(self):
        self.tags = {}
        self.frame_count = 0
