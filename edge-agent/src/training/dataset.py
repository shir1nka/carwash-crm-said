import os
import random
import json
import cv2
import numpy as np
from sklearn.model_selection import train_test_split
from shutil import copy2


class Dataset:
    def __init__(self, root: str = "dataset"):
        self.root = root
        self.classes = ["T1", "T2", "T3"]

    def prepare_classification(self, output_dir: str = "dataset_classification", test_size: float = 0.2):
        os.makedirs(os.path.join(output_dir, "train", "T1"), exist_ok=True)
        os.makedirs(os.path.join(output_dir, "train", "T2"), exist_ok=True)
        os.makedirs(os.path.join(output_dir, "train", "T3"), exist_ok=True)
        os.makedirs(os.path.join(output_dir, "val", "T1"), exist_ok=True)
        os.makedirs(os.path.join(output_dir, "val", "T2"), exist_ok=True)
        os.makedirs(os.path.join(output_dir, "val", "T3"), exist_ok=True)

        for cls_name in self.classes:
            src = os.path.join(self.root, f"post_{cls_name.lower()}")
            if not os.path.exists(src):
                print(f"[WARN] {src} not found")
                continue
            files = [f for f in os.listdir(src) if f.endswith((".jpg", ".png"))]
            train_files, val_files = train_test_split(files, test_size=test_size, random_state=42)

            for f in train_files:
                copy2(os.path.join(src, f), os.path.join(output_dir, "train", cls_name, f))
            for f in val_files:
                copy2(os.path.join(src, f), os.path.join(output_dir, "val", cls_name, f))
            print(f"[{cls_name}] Train: {len(train_files)}, Val: {len(val_files)}")

        yaml_content = f"""
path: {os.path.abspath(output_dir).replace(os.sep, '/')}
train: train
val: val
nc: 3
names: ['T1', 'T2', 'T3']
"""
        with open(os.path.join(output_dir, "dataset.yaml"), "w") as f:
            f.write(yaml_content.strip())
        print(f"[OK] Dataset prepared at {output_dir}")

    def prepare_detection(self, output_dir: str = "dataset_detection"):
        os.makedirs(os.path.join(output_dir, "train", "images"), exist_ok=True)
        os.makedirs(os.path.join(output_dir, "train", "labels"), exist_ok=True)
        os.makedirs(os.path.join(output_dir, "val", "images"), exist_ok=True)
        os.makedirs(os.path.join(output_dir, "val", "labels"), exist_ok=True)

        plate_dir = os.path.join(self.root, "plates")
        entry_dir = os.path.join(self.root, "entry")
        if not os.path.exists(plate_dir):
            print(f"[WARN] {plate_dir} not found")
            return

        for fname in os.listdir(plate_dir):
            if not fname.endswith((".jpg", ".png")):
                continue
            img = cv2.imread(os.path.join(plate_dir, fname))
            if img is None:
                continue
            h, w = img.shape[:2]
            label_path = os.path.join(plate_dir, fname.rsplit(".", 1)[0] + ".txt")
            if not os.path.exists(label_path):
                lbl = f"0 {0.5} {0.5} {1.0} {1.0}"
            else:
                with open(label_path) as f:
                    lbl = f.read().strip()
            out_dir_train = os.path.join(output_dir, "train")
            out_dir_val = os.path.join(output_dir, "val")
            target_dir = out_dir_train if random.random() > 0.2 else out_dir_val
            copy2(os.path.join(plate_dir, fname), os.path.join(target_dir, "images", fname))
            with open(os.path.join(target_dir, "labels", fname.rsplit(".", 1)[0] + ".txt"), "w") as f:
                f.write(lbl + "\n")

        print(f"[OK] Detection dataset at {output_dir}")

    def augment(self, image: np.ndarray) -> list[np.ndarray]:
        augmented = [image]
        h, w = image.shape[:2]
        augmented.append(cv2.flip(image, 1))
        for angle in [-10, 10]:
            M = cv2.getRotationMatrix2D((w / 2, h / 2), angle, 1.0)
            augmented.append(cv2.warpAffine(image, M, (w, h)))
        for bright in [0.7, 1.3]:
            augmented.append(np.clip(image * bright, 0, 255).astype(np.uint8))
        return augmented

    def get_stats(self) -> dict:
        return {
            cls: len(os.listdir(os.path.join(self.root, f"post_{cls.lower()}")))
            for cls in self.classes if os.path.exists(os.path.join(self.root, f"post_{cls.lower()}"))
        }
