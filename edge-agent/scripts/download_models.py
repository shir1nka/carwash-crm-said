import os
import urllib.request
import zipfile
import tarfile

MODELS_DIR = os.path.join(os.path.dirname(__file__), "..", "models")
os.makedirs(MODELS_DIR, exist_ok=True)


def download(url: str, dest: str):
    path = os.path.join(MODELS_DIR, dest)
    if os.path.exists(path):
        print(f"[SKIP] {dest} already exists")
        return path
    print(f"[DOWNLOAD] {url} -> {dest}")
    urllib.request.urlretrieve(url, path)
    print(f"[OK] {dest}")
    return path


def download_yolo():
    url = "https://github.com/ultralytics/assets/releases/download/v8.3.0/yolo11n.pt"
    download(url, "yolo11n.pt")

    url_cls = "https://github.com/ultralytics/assets/releases/download/v8.3.0/yolo11n-cls.pt"
    download(url_cls, "yolo11n-cls.pt")

    url_seg = "https://github.com/ultralytics/assets/releases/download/v8.3.0/yolo11n-seg.pt"
    download(url_seg, "yolo11n-seg.pt")


def download_plate_model():
    path = download(
        "https://github.com/akanametov/yolo-v9/releases/download/v0.1/yolov9-c-license-plates.pt",
        "license-plate.pt"
    )


def download_all():
    print("=== Downloading pre-trained models ===")
    download_yolo()
    try:
        download_plate_model()
    except Exception as e:
        print(f"[WARN] Plate model: {e}")
    print("=== Done ===")


if __name__ == "__main__":
    download_all()
