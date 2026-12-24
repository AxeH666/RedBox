"""Local geometry for the live console. Tracks expire on occlusion or camera movement."""

from collections import deque
from dataclasses import dataclass, field
from statistics import median

import cv2
import numpy as np

from vision import overlap


def unit_box(box, shape):
    h, w = shape[:2]
    a, b, x, y = box
    return tuple(round(v, 5) for v in (a / w, b / h, x / w, y / h))


def square(box, shape, padding=1.18):
    """A real square in image pixels, expressed as normalized xyxy."""
    h, w = shape[:2]
    x, y, r, b = box
    edge = min(w, h, max((r - x) * w, (b - y) * h) * padding)
    left = max(0, min((x + r) * w / 2 - edge / 2, w - edge))
    top = max(0, min((y + b) * h / 2 - edge / 2, h - edge))
    return unit_box((left, top, left + edge, top + edge), shape)


def xywh(box):
    a, b, c, d = box
    return [a, b, round(c - a, 5), round(d - b, 5)]


def nearby(box, other):
    x, y, r, b = box
    a, c, u, v = other
    return overlap(box, other) > 0.08 or (
        abs((x + r) - (a + u)) < 0.20 and abs((y + b) - (c + v)) < 0.28
    )


@dataclass(frozen=True)
class Mark:
    kind: str
    box: tuple
    detail: str
    since: float
    # Select a representative earlier frame, e.g. a mouth opening.
    peak: float | None = None


class LipCycles:
    """Count separate opening/closing cycles, independent of face size and roll."""

    def __init__(self):
        self.low = 1.0
        self.peak = 0.0
        self.high_at = 0.0
        self.last = -10.0
        self.cycles = deque(maxlen=12)
        self.recent = deque(maxlen=3)

    def update(self, t, gap):
        if t - self.last > 0.38:
            self.__init__()
        self.last = t
        self.recent.append((t, gap))
        # Filter isolated landmark glitches at higher camera rates.
        if len(self.recent) == 3 and t - self.recent[0][0] < 0.115:
            gap = median(g for _, g in self.recent)
        while self.cycles and t - self.cycles[0][0] > 2.6:
            self.cycles.popleft()
        self.low = min(self.low, gap)
        if gap > self.peak:
            self.peak, self.high_at = gap, t
        if self.peak - gap >= 0.035:
            if (
                self.peak >= 0.060
                and self.peak - self.low >= 0.042
                and (not self.cycles or self.high_at - self.cycles[-1][0] >= 0.15)
            ):
                self.cycles.append((self.high_at, self.peak))
            self.low = self.peak = gap
        if len(self.cycles) >= 3 and self.cycles[-1][0] - self.cycles[0][0] >= 0.42:
            return self.cycles[0][0], max(self.cycles, key=lambda item: item[1])[0]


class HeadAngle:
    """Compare with the resting angle at this desk in the current camera view."""

    def __init__(self):
        self.rest = deque(maxlen=32)
        self.base = None
        self.start = None
        self.excursions = deque(maxlen=8)
        self.last = -10.0

    def update(self, t, yaw):
        if t - self.last > 0.8:
            self.__init__()
        self.last = t
        if self.base is None:
            self.rest.append((t, yaw))
            if len(self.rest) >= 5 and t - self.rest[0][0] >= 1.4:
                self.base = median(v for _, v in self.rest)
            return
        delta = abs(yaw - self.base)
        while self.excursions and t - self.excursions[0] > 8:
            self.excursions.popleft()
        if delta < 15:
            self.base = 0.95 * self.base + 0.05 * yaw
            self.start = None
        elif delta >= 27 and self.start is None:
            self.start = t
        if self.start is not None and t - self.start >= 0.45:
            if not self.excursions or self.excursions[-1] != self.start:
                self.excursions.append(self.start)
            if len(self.excursions) >= 2 or t - self.start >= 2.0:
                return self.start


def camera_moved(previous, gray):
    """Look for coherent motion across the background, not just one face."""
    if previous is None:
        return False
    if previous.shape != gray.shape:
        return True
    if cv2.mean(cv2.absdiff(previous, gray))[0] < 2:
        return False
    points = cv2.goodFeaturesToTrack(previous, 96, 0.025, 9)
    if points is None or len(points) < 10:
        return False
    new, ok, err = cv2.calcOpticalFlowPyrLK(
        previous, gray, points, None, winSize=(15, 15), maxLevel=2
    )
    good = (ok.ravel() == 1) & (err.ravel() < 18)
    if good.sum() < 10:
        return cv2.mean(cv2.absdiff(previous, gray))[0] > 32
    a, b = points[good].reshape(-1, 2), new[good].reshape(-1, 2)
    transform, inliers = cv2.estimateAffinePartial2D(a, b, ransacReprojThreshold=1.6)
    if transform is None or inliers.mean() < 0.62:
        return False
    keep = inliers.ravel().astype(bool)
    span = np.ptp(a[keep], axis=0)
    h, w = gray.shape
    if span[0] < 0.57 * w or span[1] < 0.42 * h:
        return False
    return bool(np.median(np.linalg.norm((b - a)[keep], axis=1)) > 1.75)


@dataclass
class Face:
    box: tuple
    seen: float
    yaw: float
    lips: LipCycles = field(default_factory=LipCycles)
    angle: HeadAngle = field(default_factory=HeadAngle)
    turn: float | None = None


def aperture(model, img, box):
    h, w = img.shape[:2]
    x, y, r, b = box
    if min(w * (r - x), h * (b - y)) < 55:
        return None
    a, c, d, e = square(box, img.shape, 1.23)
    crop = img[int(c * h) : int(e * h), int(a * w) : int(d * w)]
    resized = cv2.resize(crop, (192, 192))
    pred = model(resized[None, :, :, ::-1].astype(np.float32) / 255.0)
    if pred[1].item() < 0.5:
        return None
    marks = pred[0].reshape(-1, 3)[:, :2]
    width = np.linalg.norm(marks[61] - marks[291])
    if width < 16:
        return None
    # Three inner lip pairs are less sensitive to one unstable landmark.
    gap = np.linalg.norm(marks[[82, 13, 312]] - marks[[87, 14, 317]], axis=1)
    return float(np.median(gap) / width)


class Motion:
    def __init__(self, detector):
        self.detector = detector
        self.faces = []
        self.visible = 0
        self.cycles = 0
        self.scan = -1.0
        self.previous = None
        self.settle_until = -1.0

    def update(self, t, img):
        moved = False
        if t - self.scan >= 0.14:
            self.scan = t
            gray = cv2.cvtColor(cv2.resize(img, (288, 162)), cv2.COLOR_BGR2GRAY)
            moved = camera_moved(self.previous, gray)
            self.previous = gray
            if moved:
                self.faces.clear()
                self.settle_until = t + 0.65
            if t < self.settle_until:
                return [], moved
            scale = min(1, 800 / max(img.shape[:2]))
            small = cv2.resize(img, None, fx=scale, fy=scale)
            found = self.detector.faces(small)
            prev = self.faces
            self.faces = []
            for box, yaw in found:
                box = unit_box(box, small.shape)
                match = max(prev, key=lambda f: overlap(f.box, box), default=None)
                if match and overlap(match.box, box) > 0.25 and t - match.seen < 0.65:
                    prev.remove(match)
                    face = match
                    face.box, face.yaw, face.seen = box, yaw, t
                else:
                    face = Face(box, t, yaw)
                face.turn = face.angle.update(t, yaw)
                self.faces.append(face)
            self.faces.extend(f for f in prev if t - f.seen < 0.35)
        marks = []
        self.visible = 0
        self.cycles = 0
        for face in self.faces:
            if t - face.seen > 0.25:
                continue
            box = square(face.box, img.shape, 1.06)
            if face.turn is not None:
                marks.append(
                    Mark(
                        "look",
                        box,
                        "Head repeatedly or persistently turned away from the resting angle in this view. Check the surrounding activity.",
                        face.turn,
                    )
                )
            gap = aperture(self.detector.mesh, img, face.box)
            if gap is None:
                continue
            self.visible += 1
            cycles = face.lips.update(t, gap)
            self.cycles = max(self.cycles, len(face.lips.cycles))
            if cycles:
                marks.append(
                    Mark(
                        "mouth",
                        box,
                        "Repeated lip opening and closing. Silent video cannot distinguish speech from mouthing or chewing.",
                        *cycles,
                    )
                )
        return marks, moved


class Phones:
    def __init__(self, detector):
        self.detector = detector
        self.previous = []

    def update(self, t, img):
        scale = min(1, 800 / max(img.shape[:2]))
        small = cv2.resize(img, None, fx=scale, fy=scale)
        found = []
        for raw, score in self.detector.phones(small):
            if score < 0.70:
                continue
            box = square(unit_box(raw, small.shape), img.shape)
            same = [
                start
                for old, last, start in self.previous
                if t - last < 0.8 and nearby(box, old)
            ]
            found.append((box, t, min(same, default=t)))
        self.previous = found
        return [
            Mark(
                "device",
                box,
                "Phone-shaped object visible in consecutive frames. Check for a permitted calculator or other aid.",
                start,
            )
            for box, _, start in found
        ]
