import os
import cv2
import json
import numpy as np
from pathlib import Path


class FaceRegister:
    def __init__(self, db_path: str = "models/faces.json"):
        self.db_path = db_path
        self.known_faces = {}
        self._load()

    def _load(self):
        if os.path.exists(self.db_path):
            with open(self.db_path) as f:
                raw = json.load(f)
                self.known_faces = raw
        else:
            self.known_faces = {}

    def _save(self):
        os.makedirs(os.path.dirname(self.db_path), exist_ok=True)
        with open(self.db_path, "w") as f:
            json.dump(self.known_faces, f)

    def register_from_camera(self, employee_name: str, camera_id: int = 0, samples: int = 10):
        import face_recognition
        cap = cv2.VideoCapture(camera_id)
        print(f"[Register] Look at camera. Collecting {samples} samples for {employee_name}.")
        encodings = []
        while len(encodings) < samples:
            ret, frame = cap.read()
            if not ret:
                break
            small = cv2.resize(frame, (0, 0), fx=0.5, fy=0.5)
            rgb = cv2.cvtColor(small, cv2.COLOR_BGR2RGB)
            face_locs = face_recognition.face_locations(rgb)
            if face_locs:
                encoding = face_recognition.face_encodings(rgb, face_locs)[0]
                encodings.append(encoding.tolist())
                cv2.putText(frame, f"Sample {len(encodings)}/{samples}", (10, 30),
                            cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 255, 0), 2)
            cv2.imshow("Face Registration", frame)
            if cv2.waitKey(1) & 0xFF == ord('q'):
                break

        cap.release()
        cv2.destroyAllWindows()

        if encodings:
            avg_encoding = np.mean(encodings, axis=0).tolist()
            self.known_faces[employee_name] = {"encoding": avg_encoding, "samples": len(encodings)}
            self._save()
            print(f"[OK] Registered {employee_name} with {len(encodings)} samples.")
        else:
            print("[ERROR] No face detected.")

    def register_from_image(self, employee_name: str, image_path: str):
        import face_recognition
        image = face_recognition.load_image_file(image_path)
        face_locs = face_recognition.face_locations(image)
        if not face_locs:
            print(f"[ERROR] No face in {image_path}")
            return
        encoding = face_recognition.face_encodings(image, face_locs)[0].tolist()
        self.known_faces[employee_name] = {"encoding": encoding, "samples": 1}
        self._save()
        print(f"[OK] Registered {employee_name} from {image_path}")

    def list_faces(self):
        return {k: v["samples"] for k, v in self.known_faces.items()}

    def delete_face(self, employee_name: str):
        if employee_name in self.known_faces:
            del self.known_faces[employee_name]
            self._save()
            print(f"[OK] Deleted {employee_name}")


def register_employees_interactive():
    register = FaceRegister()
    while True:
        print("\n=== Face Registration ===")
        print("1. Register from camera")
        print("2. Register from image file")
        print("3. List registered")
        print("4. Delete")
        print("5. Exit")
        choice = input("> ")

        if choice == "1":
            name = input("Employee name: ")
            register.register_from_camera(name)
        elif choice == "2":
            name = input("Employee name: ")
            path = input("Image path: ")
            register.register_from_image(name, path)
        elif choice == "3":
            for k, v in register.list_faces().items():
                print(f"  {k}: {v} samples")
        elif choice == "4":
            name = input("Name to delete: ")
            register.delete_face(name)
        elif choice == "5":
            break


if __name__ == "__main__":
    register_employees_interactive()
