"""Local geometry for the live console. Tracks expire on occlusion or camera movement."""

from collections import deque
from dataclasses import dataclass, field, replace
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
    # Timestamped detections belonging to this phone track only.
    positions: tuple = ()


class LipCycles:
    """Count completed movements, never consecutive frames of one opening."""

    def __init__(self):
        self.low = None
        self.peak = 0.0
        self.high_at = 0.0
        self.opened = None
        self.last = -10.0
        self.cycles = deque(maxlen=12)
        self.recent = deque(maxlen=3)
        self.flow = deque(maxlen=24)
        self.opening = None

    def update(self, t, gap, change=None):
        if t <= self.last or t - self.last > 0.38:
            self.__init__()
        self.last = t
        # Rapid movements may only partly close the mouth. Use shorter,
        # smaller excursions only when the lip pixels also moved recently.
        # Cap each contribution so one bad match cannot qualify a window.
        while self.flow and t - self.flow[0][0] > 0.45:
            self.flow.popleft()
        if self.opening is not None and change is not None:
            if abs(change) <= 0.18:
                self.flow.append((t, min(abs(change), 0.03)))
                gap = max(0.0, min(0.48, 0.75 * (self.opening + change) + 0.25 * gap))
            else:
                # Re-anchor on the mesh without rewarding a bad flow match.
                self.flow.append((t, 0.0))
        self.opening = gap
        moving = sum(delta for _, delta in self.flow) >= 0.042
        self.recent.append((t, gap))
        # Filter isolated landmark glitches at higher camera rates.
        if len(self.recent) == 3 and t - self.recent[0][0] < 0.115:
            gap = median(g for _, g in self.recent)
        while self.cycles and t - self.cycles[0][0] > 3.0:
            self.cycles.popleft()
        if self.low is None:
            self.low = gap
        if self.opened is None:
            self.low = min(self.low, gap)
            if gap - self.low < (0.03 if moving else 0.045):
                return
            self.opened = t
            self.peak, self.high_at = gap, t
        if gap > self.peak:
            self.peak, self.high_at = gap, t
        rise = self.peak - self.low
        duration = t - self.opened
        fall = max(0.028, rise * 0.4) if moving else max(0.04, rise * 0.5)
        if duration < 1.2 and self.peak - gap < fall:
            return
        self.opened, self.low = None, gap
        min_time, min_peak = (0.03, 0.055) if moving else (0.05, 0.07)
        if not min_time <= duration < 1.2 or self.peak < min_peak:
            return
        # Distinguish measured stillness from a crop without usable flow.
        if self.flow and not moving:
            return
        if self.cycles and self.high_at - self.cycles[-1][0] < 0.15:
            return
        self.cycles.append((self.high_at, self.peak, rise))
        # Allow subtler articulation when there is an extra confirming cycle.
        if len(self.cycles) < 3 or t - self.cycles[0][0] < 0.45:
            return
        strength = 0.05 if moving else 0.06
        if len(self.cycles) == 3 and median(c[2] for c in self.cycles) < strength:
            return
        return self.cycles[0][0], max(self.cycles, key=lambda c: c[1])[0]


class DownwardChecks:
    """Keep the first of two dips in the scene window. Never raise an alert."""

    def __init__(self):
        self.rest = deque(maxlen=32)
        self.base = None
        self.start = None
        self.dips = deque(maxlen=2)
        self.returned = None
        self.last = -10.0

    def update(self, t, pitch):
        if t <= self.last or t - self.last > 0.6:
            self.__init__()
        self.last = t
        if self.base is None:
            self.rest.append((t, pitch))
            if len(self.rest) >= 5 and t - self.rest[0][0] >= 1.4:
                self.base = median(v for _, v in self.rest)
            return
        delta = pitch - self.base
        if delta < 14 and (not self.dips or self.dips[-1] != self.start):
            self.start = None
        if delta <= 7:
            if self.returned is None:
                self.returned = t
            if t - self.returned >= 0.14:
                self.start = None
            if abs(delta) <= 7:
                self.base = 0.95 * self.base + 0.05 * pitch
        else:
            self.returned = None
        if delta >= 14:
            if self.start is None:
                self.start = t
            elif t - self.start >= 0.22 and (
                not self.dips or self.dips[-1] != self.start
            ):
                self.dips.append(self.start)
        if len(self.dips) == 2 and t - self.dips[0] <= 4.7 and t - self.dips[1] <= 2:
            return self.dips[0]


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
    downward: DownwardChecks = field(default_factory=DownwardChecks)
    context_start: float | None = None
    turn: float | None = None
    lip_points: np.ndarray | None = None
    mouth: Mark | None = None
    mouth_until: float = -1.0

    def lose_lips(self):
        self.lips = LipCycles()
        self.lip_points = None
        self.mouth = None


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
    marks = pred[0].reshape(-1, 3)
    corners = marks[291] - marks[61]
    width = np.linalg.norm(corners[:2])
    if width < 16:
        return None
    # Measure across the lips, excluding sideways landmark drift. A profile
    # shortens the projected mouth width and otherwise amplifies small errors.
    vertical = np.array([-corners[1], corners[0]]) / width
    pairs = marks[[87, 14, 317], :2] - marks[[82, 13, 312], :2]
    gap = np.median(np.abs(pairs @ vertical))
    # Carry just the upper and lower lip pixels and the two corners into the
    # next frame. The mesh itself lives in a moving 192 x 192 crop.
    points = marks[[0, 37, 267, 17, 84, 314, 61, 291], :2].copy()
    points *= (crop.shape[1] / 192, crop.shape[0] / 192)
    points += (int(a * w), int(c * h))
    return float(gap / max(width, 0.85 * np.linalg.norm(corners))), points


def lip_motion(previous, gray, points):
    """Measure relative movement of both lips in camera coordinates."""
    if previous is None or points is None or previous.shape != gray.shape:
        return None
    dx, dy = points[-1] - points[-2]
    width = np.hypot(dx, dy)
    if width < 19:
        return None
    tracked, ok, errors = cv2.calcOpticalFlowPyrLK(
        previous, gray, points[:6], None, winSize=(17, 17), maxLevel=2
    )
    valid = (ok.ravel() == 1) & (errors.ravel() < 19)
    if valid[:3].sum() < 2 or valid[3:].sum() < 2:
        return None
    # Subtraction cancels translation of the entire head. Projection onto
    # the perpendicular rejects sideways motion and accounts for head roll.
    delta = (tracked - points[:6]) @ np.array([-dy, dx]) / width**2
    upper = np.median(delta[:3][valid[:3]])
    lower = np.median(delta[3:][valid[3:]])
    return float(lower - upper)


class Motion:
    def __init__(self, detector):
        self.detector = detector
        self.faces = []
        self.visible = 0
        self.cycles = 0
        self.scan = -1.0
        self.previous = None
        self.previous_lips = None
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
            found = self.detector.faces(small, with_pitch=True)
            prev = self.faces
            self.faces = []
            for box, yaw, pitch in found:
                box = unit_box(box, small.shape)
                match = max(prev, key=lambda f: overlap(f.box, box), default=None)
                if match and overlap(match.box, box) > 0.25 and t - match.seen < 0.65:
                    prev.remove(match)
                    face = match
                    if abs(face.yaw - yaw) > 18:
                        face.lose_lips()
                        face.downward = DownwardChecks()
                    face.box, face.yaw, face.seen = box, yaw, t
                else:
                    face = Face(box, t, yaw)
                face.turn = face.angle.update(t, yaw)
                face.context_start = face.downward.update(t, pitch)
                self.faces.append(face)
            self.faces.extend(f for f in prev if t - f.seen < 0.35)
        marks = []
        self.visible = 0
        self.cycles = 0
        if not self.faces:
            self.previous_lips = None
            return marks, moved
        h, w = img.shape[:2]
        size = (min(w, 800), round(min(w, 800) * h / w))
        gray = cv2.cvtColor(cv2.resize(img, size), cv2.COLOR_BGR2GRAY)
        for face in self.faces:
            if t - face.seen > 0.25:
                face.lose_lips()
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
            measurement = (
                aperture(self.detector.mesh, img, face.box)
                if abs(face.yaw) <= 65
                else None
            )
            if measurement is None:
                face.lose_lips()
                continue
            gap, points = measurement
            points *= (size[0] / w, size[1] / h)
            if t - face.lips.last > 0.38:
                face.lose_lips()
            change = lip_motion(self.previous_lips, gray, face.lip_points)
            face.lip_points = points
            self.visible += 1
            cycles = face.lips.update(t, gap, change)
            self.cycles = max(self.cycles, len(face.lips.cycles))
            if cycles:
                face.mouth = Mark(
                    "mouth",
                    box,
                    "Repeated lip opening and closing. Silent video cannot distinguish speech from mouthing or chewing.",
                    *cycles,
                )
                face.mouth_until = t + 0.48
            if face.mouth and t <= face.mouth_until:
                marks.append(replace(face.mouth, box=box))
        self.previous_lips = gray
        return marks, moved


class Phones:
    def __init__(self, detector):
        self.detector = detector
        self.previous = []

    def update(self, t, img):
        scale = min(1, 800 / max(img.shape[:2]))
        small = cv2.resize(img, None, fx=scale, fy=scale)
        found, marks = [], []
        previous = self.previous.copy()
        for raw, score in self.detector.phones(small):
            if score < 0.60:
                continue
            box = square(unit_box(raw, small.shape), img.shape)
            match = max(previous, key=lambda row: overlap(box, row[0]), default=None)
            history = deque()
            if (
                match
                and overlap(box, match[0]) >= 0.2
                and 0 < t - match[1][-1][0] < 0.75
            ):
                previous.remove(match)
                history = match[1]
            history.append((t, score, box))
            while t - history[0][0] > 1.5:
                history.popleft()
            found.append((box, history))
            # Apply the same confirmation before drawing a box or saving evidence.
            if (
                len(history) >= 3
                and t - history[0][0] >= 0.30
                and sum(conf >= 0.70 for _, conf, _ in history) >= 2
            ):
                marks.append(
                    Mark(
                        "device",
                        box,
                        "Phone-shaped object visible in multiple frames. Check for a permitted calculator or other aid.",
                        history[0][0],
                        positions=tuple((stamp, pos) for stamp, _, pos in history),
                    )
                )
        self.previous = found
        return marks
