import os
import sys
import argparse

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))
from src.training.collector import DataCollector
from src.training.dataset import Dataset
from src.training.train_lpr import train_plate_detection
from src.training.train_tariff import train_tariff
from src.training.train_face import FaceRegister, register_employees_interactive


def cmd_collect(args):
    collector = DataCollector(output_dir=args.output)
    if args.rtsp:
        collector.capture_from_rtsp(args.rtsp, zone=args.zone, interval=args.interval)
    else:
        collector.capture_from_camera(camera_id=args.camera, zone=args.zone, interval=args.interval)
    print("Stats:", collector.dataset_stats())


def cmd_collect_equip(args):
    """Сбор фото оборудования: показываем объект в камеру, жмём пробел для кадра."""
    import cv2
    cap = cv2.VideoCapture(args.camera)
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)
    out_dir = os.path.join(args.output, f"equip_{args.class_name}")
    os.makedirs(out_dir, exist_ok=True)
    count = 0
    print(f"[Collect Equip] Класс: {args.class_name}. SPACE = кадр, Enter = автосерия, Q = выход")
    auto_mode = False
    while True:
        ret, frame = cap.read()
        if not ret:
            break
        display = frame.copy()
        cv2.putText(display, f"Класс: {args.class_name} | Снято: {count}", (10, 30),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 255, 0), 2)
        if auto_mode:
            fname = f"{args.class_name}_{count:04d}.jpg"
            cv2.imwrite(os.path.join(out_dir, fname), frame)
            count += 1
        cv2.imshow("Collect Equipment", display)
        key = cv2.waitKey(1 if auto_mode else 0) & 0xFF
        if key == ord(' '):
            fname = f"{args.class_name}_{count:04d}.jpg"
            cv2.imwrite(os.path.join(out_dir, fname), frame)
            count += 1
            print(f"  [{count}] {fname}")
        elif key == 13:
            auto_mode = not auto_mode
            print(f"  Автосерия: {'ON' if auto_mode else 'OFF'}")
        elif key == ord('q'):
            break
    cap.release()
    cv2.destroyAllWindows()
    print(f"[Done] {count} фото сохранено в {out_dir}/")


def cmd_label(args):
    collector = DataCollector(output_dir=args.output)
    collector.label_post()


def cmd_prepare(args):
    dataset = Dataset(root=args.input)
    if args.type == "classification":
        dataset.prepare_classification(output_dir=args.output)
    elif args.type == "detection":
        dataset.prepare_detection(output_dir=args.output)
    elif args.type == "equipment":
        _prepare_equipment(args.input, args.output)
    print("Stats:", dataset.get_stats())


def _prepare_equipment(input_dir: str, output_dir: str):
    """Prepare equipment classification dataset from equip_* folders."""
    from sklearn.model_selection import train_test_split
    from shutil import copy2
    if output_dir is None:
        output_dir = "dataset_equipment"
    equip_dirs = [d for d in os.listdir(input_dir) if d.startswith("equip_")]
    if not equip_dirs:
        print(f"[WARN] Нет папок equip_* в {input_dir}")
        return
    for d in equip_dirs:
        class_name = d.replace("equip_", "")
        src = os.path.join(input_dir, d)
        files = [f for f in os.listdir(src) if f.endswith((".jpg", ".png"))]
        if len(files) < 2:
            print(f"[SKIP] {class_name}: всего {len(files)} файлов")
            continue
        train_files, val_files = train_test_split(files, test_size=0.2, random_state=42)
        os.makedirs(os.path.join(output_dir, "train", class_name), exist_ok=True)
        os.makedirs(os.path.join(output_dir, "val", class_name), exist_ok=True)
        for f in train_files:
            copy2(os.path.join(src, f), os.path.join(output_dir, "train", class_name, f))
        for f in val_files:
            copy2(os.path.join(src, f), os.path.join(output_dir, "val", class_name, f))
        print(f"  [{class_name}] Train: {len(train_files)}, Val: {len(val_files)}")
    print(f"[OK] Датасет оборудования: {output_dir}")


def cmd_train(args):
    if args.model == "lpr":
        train_plate_detection()
    elif args.model == "tariff":
        train_tariff(
            data_dir=args.data or "dataset_classification",
            epochs=args.epochs,
            model_name=args.model_path,
        )
    elif args.model == "equipment":
        train_tariff(
            data_dir=args.data or "dataset_equipment",
            epochs=args.epochs,
            model_name=args.model_path,
            output_dir=args.output or "models",
            name="equipment",
        )
    elif args.model == "face":
        register_employees_interactive()
    else:
        print("Unknown model. Use: lpr, tariff, equipment, face")


def main():
    parser = argparse.ArgumentParser(description="CarWash AI Training Pipeline")
    sub = parser.add_subparsers(dest="command")

    # collect
    c = sub.add_parser("collect", help="Collect data from camera")
    c.add_argument("--camera", type=int, default=0)
    c.add_argument("--rtsp", type=str, default=None)
    c.add_argument("--zone", type=str, default="entry",
                   choices=["entry", "exit", "post_t1", "post_t2", "post_t3", "faces"])
    c.add_argument("--interval", type=float, default=0.5)
    c.add_argument("--output", type=str, default="dataset")

    # collect-equip
    ce = sub.add_parser("collect-equip", help="Collect equipment photos for one class")
    ce.add_argument("--camera", type=int, default=0)
    ce.add_argument("--class-name", type=str, required=True,
                    help="Имя класса: karcher, pena, pylesos, gubka, vosk, sushka")
    ce.add_argument("--output", type=str, default="dataset")

    # label
    l = sub.add_parser("label", help="Label post tariffs live")
    l.add_argument("--output", type=str, default="dataset")

    # prepare
    p = sub.add_parser("prepare", help="Prepare dataset for training")
    p.add_argument("--input", type=str, default="dataset")
    p.add_argument("--output", type=str, default=None)
    p.add_argument("--type", type=str, required=True, choices=["classification", "detection", "equipment"])

    # train
    t = sub.add_parser("train", help="Train a model")
    t.add_argument("model", type=str, choices=["lpr", "tariff", "equipment", "face"])
    t.add_argument("--data", type=str, default=None)
    t.add_argument("--epochs", type=int, default=100)
    t.add_argument("--model-path", type=str, default="yolo11n-cls.pt",
                    help="Предобученная модель (по умолч. yolo11n-cls.pt)")
    t.add_argument("--output", type=str, default=None,
                    help="Папка для сохранения (для equipment)")

    args = parser.parse_args()
    if args.command == "collect":
        cmd_collect(args)
    elif args.command == "collect-equip":
        cmd_collect_equip(args)
    elif args.command == "label":
        cmd_label(args)
    elif args.command == "prepare":
        cmd_prepare(args)
    elif args.command == "train":
        cmd_train(args)
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
