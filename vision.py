"""Local inference. Boxes are pixel coordinates until serialized by the monitor."""

from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np
import openvino as ov

ROOT = Path(__file__).parent
cv2.setNumThreads(2)


@dataclass(frozen=True)
class Cue:
    kind: str
    box: tuple
    detail: str


def blob(img, side):
    return cv2.dnn.blobFromImage(img, size=(side, side))


def tiles(img):
    h, w = img.shape[:2]
    yield 0, 0, img
    if w > 900:
        # Overlap protects objects at a tile boundary.
        for y in (0, int(h * 0.4)):
            for x in (0, int(w * 0.4)):
                yield x, y, img[y : y + round(h * 0.6), x : x + round(w * 0.6)]


class Detector:
    def __init__(self):
        core = ov.Core()

        def load(name):
            return core.compile_model(
                ROOT / "models" / name,
                "CPU",
                {
                    "INFERENCE_NUM_THREADS": 4,
                    "NUM_STREAMS": 1,
                    "INFERENCE_PRECISION_HINT": "f32",
                },
            )

        self.face = load("face-detection-retail-0004.xml")
        self.pose = load("head-pose-estimation-adas-0001.xml")
        self.phone = load("yolox_s.onnx")
        self.mesh = core.compile_model(
            ROOT / "models" / "face_landmark.tflite",
            "CPU",
            {"INFERENCE_NUM_THREADS": 2, "NUM_STREAMS": 1, "ENABLE_CPU_PINNING": False},
        )
        grid = []
        for stride in (8, 16, 32):
            size = 640 // stride
            grid.extend((x, y, stride) for y in range(size) for x in range(size))
        self.grid = np.array(grid)

    def faces(self, img, *, with_pitch=False):
        boxes, scores = [], []
        for x, y, tile in tiles(img):
            h, w = tile.shape[:2]
            for _, _, score, x1, y1, x2, y2 in self.face(blob(tile, 300))[0][0, 0]:
                if score < 0.55:
                    continue
                a, b, c, d = np.clip([x1, y1, x2, y2], 0, 1) * [w, h, w, h]
                if min(c - a, d - b) >= 26:
                    boxes.append([int(x + a), int(y + b), int(c - a), int(d - b)])
                    scores.append(float(score))
        H, W = img.shape[:2]
        result = []
        for i in cv2.dnn.NMSBoxes(boxes, scores, 0.55, 0.32):
            x, y, w, h = boxes[i]
            cx, cy = x + w // 2, y + h // 2
            r = int(max(w, h) * 0.60)
            box = max(cx - r, 0), max(cy - r, 0), min(cx + r, W), min(cy + r, H)
            a, b, c, d = box
            pose = self.pose(blob(img[b:d, a:c], 60))
            face = (box, round(pose["fc_y"].item()))
            if with_pitch:
                face += (round(pose["fc_p"].item()),)
            result.append(face)
        return sorted(result)

    def phones(self, img):
        H, W = img.shape[:2]
        boxes, scores = [], []
        for x, y, tile in tiles(img):
            h, w = tile.shape[:2]
            ratio = 640 / max(h, w)
            frame = np.full((640, 640, 3), 114, dtype=np.uint8)
            rh, rw = int(h * ratio), int(w * ratio)
            frame[:rh, :rw] = cv2.resize(tile, (rw, rh))
            out = self.phone(blob(frame, 640))[0][0]
            # COCO cell phone is zero-based category 67.
            probs = out[:, 4] * out[:, 5 + 67]
            for i in np.flatnonzero(probs >= 0.2):
                gx, gy, s = self.grid[i]
                cx, cy = (out[i, :2] + [gx, gy]) * s / ratio + [x, y]
                bw, bh = np.exp(out[i, 2:4]) * s / ratio
                boxes.append(
                    [round(cx - bw / 2), round(cy - bh / 2), round(bw), round(bh)]
                )
                scores.append(float(probs[i]))
        result = []
        for i in cv2.dnn.NMSBoxes(boxes, scores, 0.2, 0.4):
            x, y, w, h = boxes[i]
            box = max(0, x), max(0, y), min(W, x + w), min(H, y + h)
            if box[2] > box[0] and box[3] > box[1]:
                result.append((box, round(scores[i], 3)))
        return result

    def observe(self, img, yaw_min=35, phone_min=0.65):
        faces = self.faces(img)
        cues = [
            Cue(
                "phone",
                box,
                f"Phone detector score {score:.2f}. Check for a calculator, pen or other object.",
            )
            for box, score in self.phones(img)
            if score >= phone_min
        ]
        return len(faces), cues + directions(faces, yaw_min)


def directions(faces, yaw_min):
    """Match adjacent, inward-facing heads at a similar height and scale."""
    cues = []
    paired = set()
    for i, ((x, y, r, b), yaw) in enumerate(faces):
        if yaw < yaw_min:
            continue
        for j in range(i + 1, len(faces)):
            (xx, yy, rr, bb), other = faces[j]
            size = max(r - x, rr - xx)
            if xx - x > 5 * size:
                break
            if (
                abs((y + b) - (yy + bb)) > 1.4 * size
                or min(r - x, rr - xx) < 0.55 * size
            ):
                continue
            if other <= -yaw_min and j not in paired:
                paired.update([i, j])
                cues.append(
                    Cue(
                        "pair",
                        (x, min(y, yy), rr, max(b, bb)),
                        f"Nearby heads angled inward ({yaw}° and {other}°). Speech cannot be verified.",
                    )
                )
            break
    for i, (box, yaw) in enumerate(faces):
        if i not in paired and abs(yaw) >= yaw_min:
            cues.append(
                Cue(
                    "turn",
                    box,
                    f"Estimated head angle {abs(yaw)}° toward image {'right' if yaw > 0 else 'left'}. Eye direction is unknown.",
                )
            )
    return cues


def overlap(a, b):
    def area(box):
        x, y, r, b = box
        return max(0, r - x) * max(0, b - y)

    inter = area((max(a[0], b[0]), max(a[1], b[1]), min(a[2], b[2]), min(a[3], b[3])))
    # Live tracks use unit coordinates, so even a valid union may be much smaller than 1.
    union = area(a) + area(b) - inter
    return inter / union if union > 0 else 0.0


@dataclass
class Track:
    cue: Cue
    start: float
    last: float
    count: int = 1
    sent: bool = False


class Tracker:
    def __init__(self):
        self.tracks = []
        self.recent = []

    def step(self, t, cues):
        self.recent = [(time, c) for time, c in self.recent if t - time < 12]
        remaining = [tr for tr in self.tracks if t - tr.last <= 1.4]
        hits, current = [], []
        for cue in cues:
            nearby = [
                tr
                for tr in remaining
                if tr.cue.kind == cue.kind and overlap(cue.box, tr.cue.box) > 0.2
            ]
            if nearby:
                tr = max(nearby, key=lambda item: overlap(cue.box, item.cue.box))
                remaining.remove(tr)
                tr.cue, tr.last = cue, t
                tr.count += 1
            else:
                tr = Track(cue, t, t)
            current.append(tr)
            duration = {"phone": 1, "pair": 2, "turn": 3}[cue.kind]
            if tr.sent or tr.count < 3 or t - tr.start < duration:
                continue
            if any(
                c.kind == cue.kind and overlap(c.box, cue.box) > 0.15
                for _, c in self.recent
            ):
                continue
            tr.sent = True
            self.recent.append((t, cue))
            hits.append(tr)
        self.tracks = current + remaining
        return hits
