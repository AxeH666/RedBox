"""Review the freshest camera window, independently of local tracking and display."""

import base64
import itertools
import json
import math
import os
import re
import threading
import time
from collections import deque
from dataclasses import replace
from http.client import HTTPConnection
from pathlib import Path

import cv2
import numpy as np

from motion import Mark, Motion, Phones, nearby, square, xywh
from vision import overlap

RULES = Path(__file__).with_name("exam_rules.txt")
CATEGORIES = {
    "DEVICE",
    "PEEK",
    "SHOW",
    "PASS",
    "NOTES",
    "SIGNAL",
    "MOUTH",
    "EAR",
    "LAP",
    "SWAP",
}

# Constrain ambiguous model cues to complete observations in the prompt.
# A category prefix alone could turn "EARPIECE hand on ear" into an alert.
BASIC_CALCULATOR = "calculator numeric keypad and display"
DEVICE_OBSERVATIONS = {
    "watch illuminated screen on wrist",
    "earpiece visible earbud stem",
    "earpiece wired earbud in ear",
    "glasses camera lens on frame",
    "tablet large touchscreen in use",
    "calculator graph on display",
    BASIC_CALCULATOR,
}

SCENE_OBSERVATIONS = {
    "lap": {"repeated handling below desk"},
    "peek": {"leaning over a neighboring sheet", "leaning toward exposed sheet ahead"},
    "show": {"sheet held toward neighbor", "sheet tilted toward desk behind"},
    "pass": {
        "slip moving between hands",
        "booklet moving between desks",
        "writing on another desk's sheet",
    },
    "notes": {
        "checking writing on palm",
        "checking writing on clothing",
        "checking writing on desk",
        "checking writing on stationery",
        "checking writing on lap",
        "checking slip under page",
    },
    "swap": {"concealed sheet replacing page", "booklets exchanged between desks"},
}


def device_type(mark):
    detail = mark.detail.lower().rstrip(".")
    return detail.split()[0] if detail in DEVICE_OBSERVATIONS else None


def parse(text):
    text = text.strip()
    if text in {"CLEAR", "UNCLEAR"}:
        return text, []
    marks = []
    for line in text.splitlines():
        kind, coords, detail = (part.strip() for part in line.split("|"))
        raw = json.loads(coords)
        if (
            kind not in CATEGORIES
            or not 1 <= len(detail) <= 200
            or not isinstance(raw, list)
            or len(raw) != 4
            or any(type(v) not in (int, float) or not 0 <= v <= 1000 for v in raw)
        ):
            raise ValueError("Invalid model response")
        x, y, r, b = (v / 1000 for v in raw)
        if r - x < 0.008 or b - y < 0.008 or (r - x) * (b - y) > 0.65:
            raise ValueError("Invalid review box")
        if kind == "MOUTH":
            detail = "Possible repeated mouth movement. Silent frames cannot establish speech."
        elif kind == "EAR":
            detail = "Check the repeated hand movement around the ear and nearby activity. A hidden device cannot be verified."
        marks.append(Mark(kind.lower(), (x, y, r, b), detail, 0))
    if not 1 <= len(marks) <= 3:
        raise ValueError("Invalid event count")
    return "REVIEW", marks


def decode(data):
    return cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)


def image_item(img):
    jpg = cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, 75])[1]
    url = "data:image/jpeg;base64," + base64.b64encode(jpg).decode()
    return {"type": "image_url", "image_url": {"url": url}}


def select_window(frames):
    # Two chronological grids plus a full-size newest view fit this Pod's three-image limit.
    n = min(4, math.isqrt((len(frames) - 1) // 2))
    return [
        frames[i] for i in np.linspace(0, len(frames) - 1, 2 * n * n + 1, dtype=int)
    ]


def lap_activity(box, views, times):
    """Select evidence of separate bouts of change in the reported hand region."""
    x, y, r, b = box
    if r - x > 0.5 or (r - x) * (b - y) > 0.16:
        return None
    h, w = views[0].shape
    rows = slice(int(y * h), int(b * h) + 1)
    cols = slice(int(x * w), int(r * w) + 1)
    if min(views[0][rows, cols].shape) < 5:
        return None
    changes = []
    for i, (before, after) in enumerate(itertools.pairwise(views), 1):
        diff = cv2.absdiff(before, after) > 15
        # A global exposure change is weak evidence for a moving hand.
        if diff[rows, cols].mean() > diff.mean() + 0.04:
            changes.append(i)
    # Ignore isolated changes. One reach, a pause and a single cut are
    # insufficient to support a second episode of visible handling.
    bouts = []
    for _, run in itertools.groupby(enumerate(changes), lambda pair: pair[1] - pair[0]):
        indices = [i for _, i in run]
        if len(indices) >= 2:
            bouts.append(indices)
    if len(bouts) < 2:
        return None
    first, last = bouts[0], bouts[-1]
    if times[last[-1]] - times[first[0]] < 0.6 or times[-1] - times[last[-1]] > 1.0:
        return None
    return times[first[0]], times[(first[-1] + last[0]) // 2]


def supported(marks, views, times=None):
    """Don't interpret one cut or a held pose as repeated movement."""
    result = []
    for mark in marks:
        if mark.kind in {"mouth", "ear"}:
            # A model guess cannot establish lip cycles or a hidden earpiece.
            continue
        if mark.kind == "lap":
            activity = lap_activity(mark.box, views, times) if times else None
            if not activity:
                continue
            mark = replace(mark, since=activity[0], peak=activity[1])
        if mark.kind == "signal":
            x, y, r, b = mark.box
            crops = [
                v[int(y * 144) : int(b * 144) + 1, int(x * 256) : int(r * 256) + 1]
                for v in views
            ]
            transitions = sum(
                np.mean(cv2.absdiff(a, b) > 15) > 0.03
                for a, b in itertools.pairwise(crops)
            )
            if transitions < 3:
                continue
        result.append(mark)
    return result


def analyze(model, samples):
    n = math.isqrt((len(samples) - 1) // 2)
    rules = RULES.read_text(encoding="utf-8")
    content = [{"type": "text", "text": rules}]
    views = []
    for i in (0, n * n):
        chunk = samples[i : i + n * n]
        tiles = []
        for stamp, data in chunk:
            frame = cv2.imdecode(
                np.frombuffer(data, np.uint8), cv2.IMREAD_REDUCED_COLOR_2
            )
            views.append(
                cv2.cvtColor(cv2.resize(frame, (256, 144)), cv2.COLOR_BGR2GRAY)
            )
            h, w = frame.shape[:2]
            side = 896 // n
            scale = side / max(w, h)
            tiles.append(
                cv2.resize(
                    frame,
                    (round(w * scale), round(h * scale)),
                    interpolation=cv2.INTER_AREA,
                )
            )
        sheet = np.vstack([np.hstack(tiles[j : j + n]) for j in range(0, n * n, n)])
        content.extend(
            [
                {
                    "type": "text",
                    "text": f"{n}x{n} earlier views, {chunk[0][0]:.2f} to {stamp:.2f}s",
                },
                image_item(sheet),
            ]
        )
    stamp, last = samples[-1]
    frame = decode(last)
    views.append(cv2.cvtColor(cv2.resize(frame, (256, 144)), cv2.COLOR_BGR2GRAY))
    scale = min(1, 960 / max(frame.shape[:2]))
    content.extend(
        [
            {
                "type": "text",
                "text": f"Final image at {stamp:.2f}s. Report boxes relative to this view.",
            },
            image_item(
                cv2.resize(
                    frame, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA
                )
            ),
        ]
    )
    payload = {
        "model": model,
        "messages": [{"role": "user", "content": content}],
        "temperature": 0,
        "max_tokens": 128,
        "chat_template_kwargs": {"enable_thinking": False},
    }
    headers = {"Content-Type": "application/json"}
    if token := os.getenv("REDBOX_VLM_KEY"):
        headers["Authorization"] = f"Bearer {token}"
    conn = HTTPConnection("127.0.0.1", 8000, timeout=15)
    try:
        conn.request("POST", "/v1/chat/completions", json.dumps(payload), headers)
        reply = conn.getresponse()
        if reply.status != 200:
            raise ValueError("Model unavailable")
        choice = json.loads(reply.read(65536))["choices"][0]
        if choice["finish_reason"] != "stop":
            raise ValueError("Incomplete model response")
        status, marks = parse(choice["message"]["content"])
        # Enforce the same rule sent with these frames, even if edited in flight.
        if "Basic calculators are prohibited." not in rules.splitlines():
            marks = [
                mark
                for mark in marks
                if mark.kind != "device"
                or mark.detail.lower().rstrip(".") != BASIC_CALCULATOR
            ]
        return status, supported(marks, views, [t for t, _ in samples])
    finally:
        conn.close()


def rate(times):
    return (
        round((len(times) - 1) / (times[-1] - times[0]), 1)
        if len(times) > 1 and times[-1] > times[0]
        else 0
    )


def gray_view(img):
    return cv2.resize(cv2.cvtColor(img, cv2.COLOR_BGR2GRAY), (384, 216))


def relocate(template, box, view):
    """Only redraw an older model observation when its patch is still visible nearby."""
    h, w = view.shape
    x, y, r, b = box
    l, t = int(x * w), int(y * h)
    patch = template[t : int(b * h), l : int(r * w)]
    if min(patch.shape) < 5 or patch.std() < 9:
        return None
    u, v = max(0, l - 38), max(0, t - 24)
    region = view[v : int(b * h) + 24, u : int(r * w) + 38]
    result = cv2.matchTemplate(region, patch, cv2.TM_CCOEFF_NORMED)
    _, score, _, (dx, dy) = cv2.minMaxLoc(result)
    if score < 0.66:
        return None
    return (
        (u + dx) / w,
        (v + dy) / h,
        (u + dx + patch.shape[1]) / w,
        (v + dy + patch.shape[0]) / h,
    )


class LiveReview:
    """The GPU and each local tracker only pick up the latest available work."""

    def __init__(self, lock, stop, model, alert, detector=None):
        self.ready = threading.Condition(lock)
        self.stop = stop
        self.model = model
        self.alert = alert
        self.frames = deque(maxlen=240)
        self.latest = None
        self.last_alert = []
        self.end = False
        self.last_sent = None
        self.generation = 0
        self.resume = 0
        self.overlays = {}
        self.face_anchors = deque(maxlen=360)
        self.context_start = None
        self.patches = []
        self.candidates = []
        self.times = deque(maxlen=60)
        self.info = {
            "status": "Sampling",
            "checks": 0,
            "latency": None,
            "through": None,
            "fps": 0,
            "motion_fps": 0,
            "views": 0,
            "camera": "Calibrating",
            "mouths": 0,
        }
        self.worker = threading.Thread(target=self.run, daemon=True)
        self.worker.start()
        if detector:
            for checker in (Motion(detector), Phones(detector)):
                threading.Thread(
                    target=self.track, args=(checker,), daemon=True
                ).start()

    def reset_view(self, t):
        self.generation += 1
        self.resume = t + 0.65
        self.frames.clear()
        self.face_anchors.clear()
        self.context_start = None
        self.overlays.clear()
        self.patches.clear()
        self.candidates.clear()
        self.last_alert.clear()
        self.last_sent = None
        self.info.update(camera="Recalibrating", status="Sampling", mouths=0, cycles=0)

    def sample(self, t, snapshot, img=None):
        with self.ready:
            if self.stop.is_set() or self.end:
                return []
            if self.latest and (
                t - self.latest[0] > 1.5
                or (img is not None and img.shape != self.latest[1].shape)
            ):
                self.reset_view(t)
            self.latest = t, img
            self.times.append(t)
            self.info["fps"] = rate(self.times)
            if t >= self.resume:
                self.frames.append((t, snapshot))
            while self.frames and self.frames[0][0] < t - 5:
                self.frames.popleft()
            self.ready.notify_all()
            cues = [
                {"kind": m.kind, "box": xywh(m.box), "live": True}
                for until, marks in self.overlays.values()
                if until >= t
                for m in marks
            ]
            self.patches = [p for p in self.patches if p[0] >= t]
            if self.patches and img is not None:
                view = gray_view(img)
                for _, kind, box, reference in self.patches:
                    if any(
                        c["kind"] == kind and nearby(box, (x, y, x + w, y + h))
                        for c in cues
                        for x, y, w, h in [c["box"]]
                    ):
                        continue
                    found = relocate(reference, box, view)
                    if found:
                        cues.append({"kind": kind, "box": xywh(found), "live": True})
            return cues

    def track(self, checker):
        face = isinstance(checker, Motion)
        group = "face" if face else "phone"
        last = -1.0
        times = deque(maxlen=40)
        generation = 0
        while True:
            with self.ready:
                self.ready.wait_for(
                    lambda last=last: (
                        self.stop.is_set()
                        or self.end
                        or (self.latest and self.latest[0] > last)
                    )
                )
                if self.stop.is_set() or self.end:
                    return
                last, img = self.latest
                if self.generation != generation:
                    checker = type(checker)(checker.detector)
                    generation = self.generation
                if last < self.resume:
                    continue
            try:
                if face:
                    marks, moved = checker.update(last, img)
                else:
                    marks = checker.update(last, img)
                    moved = False
            except (ValueError, RuntimeError, cv2.error):
                with self.ready:
                    self.info[group + "_error"] = True
                continue
            with self.ready:
                if self.stop.is_set() or self.end:
                    return
                if generation != self.generation:
                    continue
                self.info[group + "_error"] = False
                if moved:
                    self.reset_view(last)
                    continue
                if face:
                    times.append(last)
                    self.info.update(
                        motion_fps=rate(times),
                        mouths=checker.visible,
                        cycles=checker.cycles,
                        camera="Calibrating" if last < self.resume + 1.5 else "Steady",
                    )
                    boxes = [
                        square(f.box, img.shape, 1.06)
                        for f in checker.faces
                        if last - f.seen < 0.25
                    ]
                    self.face_anchors.append((last, boxes))
                    # Keep both dips in the next ordinary model request. No
                    # position, pose estimate or extra request leaves the PC.
                    self.context_start = min(
                        (
                            f.context_start
                            for f in checker.faces
                            if last - f.seen < 0.25 and f.context_start is not None
                        ),
                        default=None,
                    )
                self.overlays[group] = (last + (0.32 if face else 0.40), marks)
                for mark in marks:
                    if mark.positions:
                        positions = dict(mark.positions)
                        history = [item for item in self.frames if item[0] in positions]
                    else:
                        history = [
                            item
                            for item in self.frames
                            if item[0] <= last
                            and item[0] >= max(last - 2.6, mark.since - 0.25)
                        ]
                    if len(history) < 3:
                        continue
                    mid = history[len(history) // 2]
                    if mark.peak is not None:
                        mid = min(
                            history[1:-1], key=lambda item: abs(item[0] - mark.peak)
                        )
                    self.emit(mark, [history[0], mid, history[-1]], None, len(history))

    def emit(self, mark, evidence, latency, count):
        t = evidence[-1][0]
        self.last_alert = [row for row in self.last_alert if t - row[0] < 10]
        for i, (when, other) in enumerate(self.last_alert):
            # A new burst after a pause deserves its own review. Keep grouping
            # continuous movement and delayed duplicate observations.
            interval = 3 if mark.kind == "mouth" else 10
            if mark.kind != other.kind or abs(t - when) >= interval:
                continue
            # A phone moves vertically between a lap, a hand and the desk.
            # Never let another device suppress an independent phone track.
            if mark.kind == "device" and device_type(mark) != device_type(other):
                continue
            dx = abs(mark.box[0] + mark.box[2] - other.box[0] - other.box[2]) / 2
            if nearby(mark.box, other.box) or (
                mark.kind == "device"
                and device_type(mark) is None
                and dx < 0.21
                and abs(t - when) < 6
            ):
                if t > when:
                    self.last_alert[i] = (t, mark)
                return
        self.last_alert.append((t, mark))
        if mark.kind == "device":
            positions = dict(mark.positions)
            boxes = [positions.get(stamp) for stamp, _ in evidence]
        else:
            boxes = [self.anchor(mark, stamp) for stamp, _ in evidence]
        boxes[-1] = boxes[-1] or mark.box
        self.alert(mark, evidence, latency, count, boxes)

    def anchor(self, mark, stamp):
        if mark.kind not in {"look", "mouth", "peek"}:
            return None
        x, y, r, b = mark.box
        candidates = []
        for t, boxes in reversed(self.face_anchors):
            if t < stamp - 0.45:
                break
            if abs(t - stamp) > 0.45:
                continue
            for box in boxes:
                a, c, d, e = box
                dist = math.hypot((a + d - x - r) / 2, (c + e - y - b) / 2)
                if dist < max(0.14, min(0.27, (d - a) * 0.9)):
                    candidates.append((dist + abs(t - stamp) * 0.13, box))
        return min(candidates)[1] if candidates else None

    def finish(self):
        with self.ready:
            self.end = True
            if self.stop.is_set():
                self.frames.clear()
                self.latest = None
                self.face_anchors.clear()
                self.context_start = None
                self.patches.clear()
                self.candidates.clear()
                self.overlays.clear()
            self.ready.notify_all()

    def confirmed(self, marks, stamp):
        """Check model observations before either drawing boxes or saving alerts."""
        current, accepted = [], []
        for mark in marks:
            if mark.kind in {"mouth", "ear"}:
                continue
            if mark.kind == "device":
                # Phone boxes come exclusively from the multi-frame local track.
                # A delayed model reply must never resurrect a phone on a face.
                kind = device_type(mark)
                if not kind:
                    continue
            elif mark.kind == "signal":
                if not re.fullmatch(
                    r"(?:thumb|index finger|one finger|(?:two|three|four) fingers) "
                    r"raised (?:twice|repeatedly)\.?",
                    mark.detail,
                    re.IGNORECASE,
                ):
                    continue
                kind = "SIGNAL"
            else:
                allowed = SCENE_OBSERVATIONS.get(mark.kind, ())
                if mark.detail.lower().removesuffix(".") not in allowed:
                    continue
                if mark.kind == "lap":
                    # A face can also contain local motion. Do not treat a
                    # misplaced model box on a known face as a hand.
                    x, y, r, b = mark.box
                    if mark.peak is None or any(
                        a <= (x + r) / 2 <= u and c <= (y + b) / 2 <= v
                        for t, boxes in reversed(self.face_anchors)
                        if abs(t - stamp) <= 0.25
                        for a, c, u, v in boxes
                    ):
                        continue
                accepted.append(mark)
                continue
            # Repeated claims must describe the same region on two different
            # checks. Never count two lines in one model reply as corroboration.
            current.append((kind, mark.box, stamp))
            if any(
                name == kind
                and 0 < stamp - prev <= 8
                and overlap(box, mark.box) >= 0.25
                for name, box, prev in self.candidates
            ):
                accepted.append(mark)
        self.candidates = current
        return accepted

    def pending(self):
        if len(self.frames) < 3 or self.frames[-1][0] == self.last_sent:
            return False
        if self.end:
            return True
        return self.frames[-1][0] - self.frames[0][0] >= 1.95 and (
            self.last_sent is None or self.frames[-1][0] - self.last_sent >= 0.8
        )

    def run(self):
        while True:
            with self.ready:
                self.ready.wait_for(
                    lambda: self.stop.is_set() or self.end or self.pending()
                )
                if self.stop.is_set() or not self.pending():
                    if self.info["checks"] == 0 and self.info["status"] == "Sampling":
                        self.info["status"] = "Insufficient frames"
                    return
                last = self.frames[-1][0]
                since = min(
                    last - 2.4, self.last_sent if self.last_sent is not None else last
                )
                if self.context_start is not None:
                    since = min(since, self.context_start - 0.2)
                window = [s for s in self.frames if s[0] >= since - 0.05]
                samples = select_window(
                    window if len(window) >= 3 else list(self.frames)[-3:]
                )
                generation = self.generation
                self.last_sent = last
                if self.info["status"] == "Sampling":
                    self.info["status"] = "Checking"
            start = time.monotonic()
            try:
                status, marks = analyze(self.model, samples)
                if marks:
                    img = decode(samples[-1][1])
                    reference = gray_view(img)
            except Exception:  # noqa: BLE001
                # Don't leak frame contents, transport credentials or server responses.
                with self.ready:
                    if self.stop.is_set():
                        return
                    if generation == self.generation:
                        self.info["status"] = "Unavailable"
                        self.candidates.clear()
                if self.stop.wait(2):
                    return
                continue
            with self.ready:
                if self.stop.is_set():
                    return
                if generation != self.generation:
                    continue
                latency = round(time.monotonic() - start, 2)
                self.info.update(
                    status="Unclear view" if status == "UNCLEAR" else "Active",
                    checks=self.info["checks"] + 1,
                    latency=latency,
                    through=round(last, 2),
                    views=len(samples),
                )
                self.patches.clear()
                for raw in self.confirmed(marks, last):
                    box = self.anchor(raw, last) or square(raw.box, img.shape)
                    evidence = [samples[0], samples[len(samples) // 2], samples[-1]]
                    if raw.kind == "lap":
                        frames = dict(samples)
                        evidence[:2] = [(t, frames[t]) for t in (raw.since, raw.peak)]
                    mark = Mark(raw.kind, box, raw.detail, evidence[0][0])
                    self.patches.append(
                        (self.latest[0] + 2.5, mark.kind, mark.box, reference)
                    )
                    self.emit(mark, evidence, latency, len(samples))
