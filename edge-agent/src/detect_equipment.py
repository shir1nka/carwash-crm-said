import cv2
import json
import time
import argparse
import httpx
import numpy as np
from typing import Optional
from src.models.detector import EquipmentDetector, TagAccumulator


def draw_overlay(frame: np.ndarray, tags: list[str], fps: float):
    h, w = frame.shape[:2]
    cv2.rectangle(frame, (0, 0), (w, 80), (0, 0, 0), -1)
    cv2.putText(frame, f"FPS: {fps:.1f}", (10, 25),
                cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 0), 2)
    y = 50
    for tag in tags:
        cv2.putText(frame, tag, (10, y), cv2.FONT_HERSHEY_SIMPLEX,
                    0.7, (0, 255, 255), 2)
        y += 25
    if not tags:
        cv2.putText(frame, "Нет обнаруженного оборудования", (10, 50),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, (128, 128, 128), 2)


def match_tariffs(api_url: str, location_id: str, tags: list[str]) -> Optional[list[dict]]:
    try:
        with httpx.Client(timeout=10) as client:
            r = client.post(
                f"{api_url}/tariffs/match",
                json={"location_id": location_id, "tags": tags},
            )
            if r.status_code == 200:
                return r.json()
            print(f"[API] Error {r.status_code}: {r.text}")
    except Exception as e:
        print(f"[API] Request failed: {e}")
    return None


def main():
    parser = argparse.ArgumentParser(description="Edge Agent: детекция оборудования")
    parser.add_argument("--camera", type=int, default=0, help="ID веб-камеры")
    parser.add_argument("--model", type=str, default=None, help="Путь к YOLO-модели")
    parser.add_argument("--api-url", type=str, default="http://localhost:8000",
                        help="URL бэкенда")
    parser.add_argument("--location-id", type=str, required=True,
                        help="ID локации")
    parser.add_argument("--confidence", type=float, default=0.5,
                        help="Порог уверенности")
    parser.add_argument("--interval", type=float, default=2.0,
                        help="Интервал вызова API (сек)")
    args = parser.parse_args()

    detector = EquipmentDetector(model_path=args.model, confidence=args.confidence)
    accumulator = TagAccumulator()

    cap = cv2.VideoCapture(args.camera)
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)
    if not cap.isOpened():
        print(f"[ERROR] Не удалось открыть камеру {args.camera}")
        return

    print(f"[Detect] Камера {args.camera} запущена. Нажми Q для выхода.")
    last_api_call = 0
    frame_count = 0
    fps_start = time.time()

    while True:
        ret, frame = cap.read()
        if not ret:
            print("[ERROR] Нет кадра с камеры")
            break

        frame_count += 1
        detected = detector.classify(frame)
        accumulator.update(detected)

        now = time.time()
        fps = frame_count / (now - fps_start + 0.001)
        if frame_count > 100:
            frame_count = 0
            fps_start = now

        active_tags = accumulator.get_active_tags()
        draw_overlay(frame, active_tags, fps)

        if active_tags and (now - last_api_call) >= args.interval:
            last_api_call = now
            print(f"[Detect] Теги: {active_tags}")
            result = match_tariffs(args.api_url, args.location_id, active_tags)
            if result:
                print(f"[Match] Найдено тарифов: {len(result)}")
                for t in result:
                    print(f"  - {t['name']} ({t['code']}): {t['price']} сум")
            else:
                print("[Match] Нет подходящих тарифов")

        cv2.imshow("Equipment Detection", frame)
        if cv2.waitKey(1) & 0xFF == ord('q'):
            break

    cap.release()
    cv2.destroyAllWindows()
    print("[Detect] Завершено")


if __name__ == "__main__":
    main()
