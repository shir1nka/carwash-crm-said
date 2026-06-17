import hashlib
import time


class ByteTrack:
    def __init__(self):
        self.tracks = {}
        self.next_id = 1
        self.track_lost_time = {}
        self.max_lost = 30

    def _calculate_iou(self, box1, box2):
        x1 = max(box1[0], box2[0])
        y1 = max(box1[1], box2[1])
        x2 = min(box1[2], box2[2])
        y2 = min(box1[3], box2[3])
        inter = max(0, x2 - x1) * max(0, y2 - y1)
        area1 = (box1[2] - box1[0]) * (box1[3] - box1[1])
        area2 = (box2[2] - box2[0]) * (box2[3] - box2[1])
        union = area1 + area2 - inter
        return inter / union if union > 0 else 0

    def update(self, detections: list[tuple]) -> list[dict]:
        current_time = time.time()
        matched = set()
        results = []

        for det in detections:
            x1, y1, x2, y2, conf = det
            box = (x1, y1, x2, y2)
            best_id = None
            best_iou = 0.3

            for track_id, tbox in self.tracks.items():
                iou = self._calculate_iou(box, tbox)
                if iou > best_iou:
                    best_iou = iou
                    best_id = track_id

            if best_id is not None:
                self.tracks[best_id] = box
                self.track_lost_time[best_id] = current_time
                matched.add(best_id)
                results.append({"id": best_id, "box": box, "conf": conf})
            else:
                new_id = self.next_id
                self.next_id += 1
                self.tracks[new_id] = box
                self.track_lost_time[new_id] = current_time
                results.append({"id": new_id, "box": box, "conf": conf})

        lost_ids = [tid for tid in self.tracks if tid not in matched
                    and current_time - self.track_lost_time.get(tid, current_time) > self.max_lost]
        for lid in lost_ids:
            del self.tracks[lid]
            if lid in self.track_lost_time:
                del self.track_lost_time[lid]

        return results


def compute_session_id(plate: str) -> str:
    return hashlib.md5(plate.encode()).hexdigest()[:16]
