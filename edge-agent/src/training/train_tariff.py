import os


def train_tariff(data_dir: str = "dataset_classification",
                 model_name: str = "yolo11n-cls.pt",
                 epochs: int = 100,
                 imgsz: int = 224,
                 batch: int = 32,
                 output_dir: str = "models",
                 name: str = "tariff"):
    from ultralytics import YOLO

    if not os.path.isdir(data_dir):
        print(f"[ERROR] {data_dir} not found. Run dataset.prepare_classification() first")
        print(f"       Expected subdirs: {data_dir}/train/<class>/")
        return

    model = YOLO(model_name)
    results = model.train(
        data=data_dir,
        epochs=epochs,
        imgsz=imgsz,
        batch=batch,
        device="cpu",
        project=output_dir,
        name=name,
        exist_ok=True,
        patience=30,
    )
    print(f"[TRAIN] Done. Best: {results.save_dir}/weights/best.pt")
    return results


def train_tariff_on_cpu():
    train_tariff(epochs=50, batch=8, imgsz=224)


if __name__ == "__main__":
    train_tariff_on_cpu()
