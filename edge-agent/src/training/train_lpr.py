import os
import cv2
import numpy as np
from pathlib import Path


def train_lpr(data_yaml: str = "dataset_detection/dataset.yaml",
              model_name: str = "yolo11n.pt",
              epochs: int = 100,
              imgsz: int = 640,
              batch: int = 16,
              output_dir: str = "models"):
    from ultralytics import YOLO
    model = YOLO(model_name)
    results = model.train(
        data=data_yaml,
        epochs=epochs,
        imgsz=imgsz,
        batch=batch,
        device="cpu",
        project=output_dir,
        name="lpr",
        exist_ok=True,
        patience=20,
    )
    print(f"[TRAIN] LPR done. Best model: {results.save_dir}/weights/best.pt")
    return results


def export_onnx(weights_path: str, output_path: str = None):
    from ultralytics import YOLO
    model = YOLO(weights_path)
    out = model.export(format="onnx", imgsz=640)
    print(f"[EXPORT] ONNX: {out}")
    return out


def train_plate_detection():
    data_yaml = "dataset_detection/dataset.yaml"
    if not os.path.exists(data_yaml):
        print("[ERROR] Run dataset.prepare_detection() first")
        return
    # try with pre-trained plate model, fallback to yolo
    model_path = "models/license-plate.pt"
    if not os.path.exists(model_path):
        model_path = "yolo11n.pt"
    train_lpr(data_yaml, model_path, epochs=150)


if __name__ == "__main__":
    train_plate_detection()
