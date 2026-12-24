"""One feed per workstation. All snapshots and review decisions are process-local."""

import os
import threading
import time
import uuid
from collections import deque
from datetime import datetime, timezone
from pathlib import Path

import cv2

from live import LiveReview
from motion import xywh
from vision import ROOT, Detector, Tracker


def live_available():
    return (
        os.getenv("REDBOX_SELF_HOSTED") == "1"
        and os.getenv("REDBOX_LIVE") == "1"
        and bool(os.getenv("REDBOX_VLM_MODEL"))
    )


def jpeg(frame):
    return cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 88])[1].tobytes()


def normalized(box, frame):
    h, w = frame.shape[:2]
    x, y, r, b = box
    return [round(v, 5) for v in (x / w, y / h, (r - x) / w, (b - y) / h)]


def trim(frame):
    h, w = frame.shape[:2]
    scale = min(1, 1920 / max(w, h))
    return (
        cv2.resize(frame, (round(w * scale), round(h * scale))) if scale < 1 else frame
    )


def capture(src):
    if isinstance(src, int):
        return cv2.VideoCapture(src)
    return cv2.VideoCapture(
        src,
        cv2.CAP_FFMPEG,
        [cv2.CAP_PROP_OPEN_TIMEOUT_MSEC, 5000, cv2.CAP_PROP_READ_TIMEOUT_MSEC, 4000],
    )


def camera_frames(src, stop, slot, ready):
    """Drain the decoder even when inference is slower than the camera."""
    cap = None
    try:
        cap = capture(src)
        while not stop.is_set():
            ok, frame = cap.read()
            if not ok:
                break
            slot.append((time.monotonic(), trim(frame)))
            ready.set()
    except cv2.error:
        pass
    finally:
        if cap is not None:
            cap.release()
        slot.append(None)
        ready.set()


def stream(src, stop):
    slot = deque(maxlen=1)
    ready = threading.Event()
    threading.Thread(
        target=camera_frames, args=(src, stop, slot, ready), daemon=True
    ).start()
    start = None
    while not stop.is_set():
        if not ready.wait(0.25):
            continue
        ready.clear()
        item = slot[-1]
        if item is None:
            raise ValueError(
                "Camera unavailable or disconnected. Check the address and trusted certificate (REDBOX_CAMERA_CA)."
                if isinstance(src, str) and src.lower().startswith("rtsps://")
                else "Camera unavailable or disconnected. Check the device or RTSP address and reconnect."
            )
        stamp, frame = item
        start = start or stamp
        yield stamp - start, frame, None


def video(path, stop, full_rate=False):
    cap = capture(str(path))
    try:
        fps = cap.get(cv2.CAP_PROP_FPS)
        if not cap.isOpened() or not 0 < fps <= 240:
            raise ValueError("Cannot read this recording. Try an MP4 with H.264 video.")
        index = 0
        start = time.monotonic()
        while not stop.is_set():
            ok, frame = cap.read()
            if not ok:
                if not index:
                    raise ValueError("No readable frames in this recording.")
                break
            if full_rate or index % max(1, round(fps / 3)) == 0:
                t = index / fps
                if stop.wait(max(0, start + t - time.monotonic())):
                    break
                yield t, trim(frame), None
            index += 1
    finally:
        cap.release()


class Monitor:
    def __init__(self):
        self.detector = Detector()
        self.lock = threading.RLock()
        self.switch = threading.Lock()
        self.picture = threading.Condition(self.lock)
        self.events = {}
        self.stop = threading.Event()
        self.worker = None
        self.live = None
        self.seq = 0
        self.demo = []
        for name in ("quiet", "phone", "scene"):
            frame = cv2.imread(str(ROOT / "demo" / f"{name}.png"))
            self.demo.append((frame, self.detector.observe(frame)))
        self.start("demo", "Exam Hall A", instant=True)

    def demo_frames(self, instant):
        # Three held shots. Cache inference only for identical demo pixels.
        for i in range(17):
            if not instant and i and self.stop.wait(0.5):
                return
            frame, obs = self.demo[int(i >= 4) + int(i >= 8)]
            yield i * 0.5, frame, obs

    def halt(self):
        with self.lock:
            self.stop.set()
            if self.live:
                self.live.finish()
        if self.worker:
            self.worker.join()
        with self.lock:
            self.status = "Stopped"
            self.error = ""
            self.size = None
            self.frame = None
            self.cues = []
            self.faces = 0

    def start(self, mode, room, src=None, instant=False, live=False):
        with self.switch:
            self.halt()
            with self.lock:
                self.mode, self.room = mode, room
                self.session = uuid.uuid4().hex
                self.stop = threading.Event()
                self.live = (
                    LiveReview(
                        self.lock,
                        self.stop,
                        os.environ["REDBOX_VLM_MODEL"],
                        self.live_alert,
                        self.detector,
                    )
                    if live
                    else None
                )
                self.status, self.error, self.t = "Connecting", "", 0
                self.size = None
                self.session_count = 0
                if mode == "demo":
                    # Replay replaces previous demo data only.
                    self.events = {
                        k: e for k, e in self.events.items() if e["mode"] != "demo"
                    }
            if instant:
                self.run(src, True)
            else:
                self.worker = threading.Thread(
                    target=self.run, args=(src, False), daemon=True
                )
                self.worker.start()

    def add_event(self, kind, box, detail, samples, duration, count, **extra):
        key = uuid.uuid4().hex
        self.session_count += 1
        self.events[key] = dict(
            id=key,
            session=self.session,
            room=self.room,
            mode=self.mode,
            kind=kind,
            box=box,
            detail=detail,
            t=round(samples[-1][0], 2),
            duration=round(duration, 1),
            samples=count,
            created=datetime.now(timezone.utc).isoformat(),
            state="open",
            note="",
            reviewed=None,
            times=[round(x, 2) for x, _ in samples],
            images=[data for _, data in samples],
            **extra,
        )
        if len(self.events) > 100:
            self.events.pop(next(iter(self.events)))

    def live_alert(self, mark, samples, latency, count, boxes):
        x, _, r, _ = mark.box
        zone = ("LEFT", "CENTER", "RIGHT")[min(2, int((x + r) * 1.5))]
        self.add_event(
            mark.kind,
            xywh(mark.box),
            mark.detail,
            samples,
            samples[-1][0] - samples[0][0],
            count,
            zone=zone,
            model=self.live.model if latency is not None else "Local tracking",
            latency=latency,
            located=True,
            boxes=[xywh(box) if box else None for box in boxes],
        )

    def run(self, src, instant):
        tracker = Tracker()
        history = deque(maxlen=18)
        try:
            if self.mode == "demo":
                frames = self.demo_frames(instant)
            elif self.mode == "file":
                frames = video(src, self.stop, full_rate=bool(self.live))
            else:
                frames = stream(src, self.stop)
            for t, img, obs in frames:
                if self.stop.is_set():
                    return
                if self.live:
                    count, cues = 0, []
                else:
                    count, cues = obs if obs is not None else self.detector.observe(img)
                snapshot = jpeg(img)
                if not self.live:
                    history.append((t, snapshot))
                hits = [] if self.live else tracker.step(t, cues)
                with self.lock:
                    self.status = "Playing" if self.mode in ("demo", "file") else "Live"
                    self.seq += 1
                    self.t, self.frame, self.faces = round(t, 2), snapshot, count
                    self.size = list(img.shape[1::-1])
                    self.cues = [
                        dict(kind=c.kind, box=normalized(c.box, img)) for c in cues
                    ]
                    if self.live:
                        self.cues = self.live.sample(t, snapshot, img)
                    self.picture.notify_all()
                    for tr in hits:
                        cue = tr.cue

                        def closest(at):
                            return min(history, key=lambda item: abs(item[0] - at))

                        samples = [
                            closest(tr.start - 1),
                            closest(tr.start),
                            history[-1],
                        ]
                        self.add_event(
                            cue.kind,
                            normalized(cue.box, img),
                            cue.detail,
                            samples,
                            t - tr.start,
                            tr.count,
                        )
            if self.live:
                self.live.finish()
                with self.lock:
                    self.status = "Finishing"
                while self.live.worker.is_alive() and not self.stop.is_set():
                    self.live.worker.join(timeout=0.1)
            with self.lock:
                self.status = "Finished"
        except Exception as exc:
            with self.lock:
                self.stop.set()
                self.status = "Offline"
                self.error = (
                    str(exc)
                    if type(exc) == ValueError
                    and str(exc).startswith(
                        ("Camera unavailable", "Cannot read", "No readable")
                    )
                    else "Feed analysis interrupted. Check the source and restart."
                )
                self.frame, self.cues, self.faces = None, [], 0
        finally:
            self.stop.set()
            if self.live:
                self.live.finish()
            if self.mode == "file":
                Path(src).unlink(missing_ok=True)

    def state(self):
        hosted = os.getenv("REDBOX_SELF_HOSTED") == "1"
        cloud = not hosted and bool(
            os.getenv("OPENAI_API_KEY") and os.getenv("REDBOX_CLOUD") == "1"
        )
        with self.lock:
            return dict(
                session=self.session,
                mode=self.mode,
                room=self.room,
                status=self.status,
                error=self.error,
                t=self.t,
                seq=self.seq if self.frame else None,
                faces=self.faces,
                cues=self.cues,
                size=self.size,
                count=self.session_count,
                cloud=cloud,
                self_hosted=hosted,
                live_available=live_available(),
                live=dict(self.live.info) if self.live else None,
                model=(
                    os.getenv("REDBOX_VLM_MODEL", "Qwen/Qwen3-VL-4B-Instruct")
                    if hosted
                    else os.getenv("REDBOX_MODEL", "gpt-6.3-astra")
                ),
                events=[
                    {k: v for k, v in e.items() if k != "images"}
                    for e in reversed(self.events.values())
                ],
            )
