import json
import threading
from unittest.mock import Mock

import cv2
import numpy as np
import pytest

import live
from live import LiveReview, analyze, parse
from motion import HeadAngle, LipCycles, camera_moved, square
from vision import ROOT


def test_live_response():
    assert parse(" CLEAR\n") == ("CLEAR", [])
    assert parse("UNCLEAR")[0] == "UNCLEAR"
    status, marks = parse(
        "SHOW|[80,200,320,700]|Sheet held sideways.\nMOUTH|[500,230,615,363]|Lip movement."
    )
    assert status == "REVIEW" and [m.kind for m in marks] == ["show", "mouth"]
    assert marks[0].box == (0.08, 0.2, 0.32, 0.7)
    for invalid in (
        "FLAG",
        "DEVICE|[900,200,140,500]|Reversed",
        "DEVICE|[0,0,1000,1000]|Full frame",
        "EAR|[0,-1,40,45]|Invalid",
        "MOUTH|[2,2,9,9]|Tiny",
        "DEVICE|DESK|Phone",
        "PEEK|LEFT|",
        "CLEAR|LEFT|yes",
        "SHOW|CENTER|a\nb",
    ):
        with pytest.raises(ValueError):
            parse(invalid)


def test_live_request(monkeypatch):
    server = Mock()
    monkeypatch.setattr(live, "HTTPConnection", server)
    monkeypatch.setenv("OPENAI_API_KEY", "unused")
    monkeypatch.setenv("REDBOX_VLM_KEY", "private")
    image = (ROOT / "demo/quiet.png").read_bytes()
    reply = server.return_value.getresponse.return_value
    reply.status = 200
    reply.read.return_value = (
        b'{"choices":[{"message":{"content":"CLEAR"},"finish_reason":"stop"}]}'
    )
    assert analyze("Qwen", [(i, image) for i in range(3)])[0] == "CLEAR"
    server.assert_called_once_with("127.0.0.1", 8000, timeout=15)
    _, path, body, headers = server.return_value.request.call_args.args
    assert (
        path == "/v1/chat/completions" and headers["Authorization"] == "Bearer private"
    )
    assert "unused" not in body
    items = json.loads(body)["messages"][0]["content"]
    assert all(f"{i:.2f}s" in x["text"] for i, x in enumerate(items[1::2]))
    assert all(
        x["image_url"]["url"].startswith("data:image/jpeg;base64,") for x in items[2::2]
    )
    reply.status = 307
    with pytest.raises(ValueError):
        analyze("Qwen", [(i, image) for i in range(3)])
    assert server.return_value.close.call_count == 2


def test_busy_model_uses_latest_window_and_groups_repeats(monkeypatch):
    started = threading.Event()
    release = threading.Event()
    calls = []

    def review(model, samples):
        calls.append([s[0] for s in samples])
        started.set()
        assert release.wait(3)
        return parse("PEEK|[70,90,220,480]|Leaning over a neighboring sheet.")

    monkeypatch.setattr(live, "analyze", review)
    alert = Mock()
    monkeypatch.setattr(live, "decode", lambda _: np.zeros((50, 100, 3), np.uint8))
    worker = LiveReview(threading.RLock(), threading.Event(), "test", alert)
    for i in range(3):
        worker.sample(i, b"x")
    assert started.wait(2)
    for i in range(3, 11):
        worker.sample(i, b"x")
    worker.finish()
    release.set()
    worker.worker.join(3)
    assert not worker.worker.is_alive()
    assert calls == [[0, 1, 2], [5, 7, 10]]
    assert worker.info["checks"] == 2
    alert.assert_called_once()


@pytest.mark.parametrize(
    "line",
    [
        "DEVICE|[320,240,450,530]|WATCH illuminated screen on wrist",
        "SHOW|[320,240,450,530]|Sheet held toward neighbor",
    ],
)
def test_stop_discards_pending_result(monkeypatch, line):
    stop = threading.Event()
    started = threading.Event()
    result = parse(line)

    def review(model, samples):
        started.set()
        assert stop.wait(2)
        return result

    monkeypatch.setattr(live, "analyze", review)
    alert = Mock()
    monkeypatch.setattr(live, "decode", lambda _: np.zeros((50, 100, 3), np.uint8))
    worker = LiveReview(threading.RLock(), stop, "test", alert)
    # Prove the in-flight result could raise an alert without Stop. The watch
    # needs one earlier observation at the same location.
    marks = result[1]
    if marks[0].kind == "device":
        assert not worker.confirmed(marks, 0)
    prior = worker.candidates.copy()
    assert worker.confirmed(marks, 2) == marks
    worker.candidates = prior
    confirmed = Mock(wraps=worker.confirmed)
    monkeypatch.setattr(worker, "confirmed", confirmed)
    for i in range(3):
        worker.sample(i, b"x")
    assert started.wait(2)
    stop.set()
    worker.finish()
    worker.worker.join(2)
    assert not worker.worker.is_alive() and not worker.frames
    assert worker.info["checks"] == 0 and worker.info["through"] is None
    assert not worker.patches and not worker.candidates and not worker.overlays
    confirmed.assert_not_called()
    alert.assert_not_called()


def test_solo_mouth_repetition_and_gap():
    samples = [0.015, 0.04, 0.15, 0.11, 0.026]
    lips = LipCycles()
    assert not any(lips.update(i / 15, g) for i, g in enumerate(samples))
    assert not any(lips.update(2 + i / 15, g) for i, g in enumerate(samples * 2))
    assert any(lips.update(2 + (10 + i) / 15, g) for i, g in enumerate(samples))
    lips = LipCycles()
    assert not any(
        lips.update(i / 20, g) for i, g in enumerate([0.02, 0.025, 0.05, 0.035] * 20)
    )


def test_side_view_requires_change_and_persistence():
    angle = HeadAngle()
    assert all(angle.update(i / 5, 48) is None for i in range(18))
    assert angle.base == pytest.approx(48)
    assert all(angle.update(i / 5, 12) is None for i in range(18, 22))
    assert angle.update(4.4, 48) is None
    assert any(angle.update(i / 5, 12) is not None for i in range(23, 29))
    assert angle.update(8, 5) is None and angle.base is None


def test_camera_pan_and_square_boxes():
    img = np.random.default_rng(32).integers(0, 256, (162, 288), dtype=np.uint8)
    assert not camera_moved(img, img)
    face_motion = img.copy()
    face_motion[45:100, 80:175] = img[50:105, 90:185]
    assert not camera_moved(img, face_motion)
    moved = cv2.warpAffine(img, np.float32([[1, 0, 6], [0, 1, 3]]), (288, 162))
    assert camera_moved(img, moved)
    for shape in [(720, 1280), (1280, 720)]:
        x, y, r, b = square((0, 0.83, 0.12, 1), shape)
        assert 0 <= x < r <= 1 and 0 <= y < b <= 1
        assert abs((r - x) * shape[1] - (b - y) * shape[0]) < 0.1


def test_dense_sampling_keeps_chronological_endpoints():
    samples = live.select_window([(t, b"") for t in range(120)])
    assert len(samples) == 33 and samples[0][0] == 0 and samples[-1][0] == 119
    assert samples == sorted(samples)


def test_still_images_never_prove_repeated_motion():
    _, marks = parse(
        "SIGNAL|[110,210,320,510]|Hand signals.\nMOUTH|[450,220,580,410]|Mouth moves.\nDEVICE|[10,120,90,300]|Phone."
    )
    a = np.zeros((144, 256), np.uint8)
    b = a.copy()
    b[32:68, 35:73] = 120
    assert [m.kind for m in live.supported(marks, [a, a, b, b, b])] == ["device"]
    assert [m.kind for m in live.supported(marks, [a, b, a, b, a])] == [
        "signal",
        "device",
    ]


def test_same_phone_moves_between_desk_and_hand():
    alert = Mock()
    stop = threading.Event()
    worker = LiveReview(threading.RLock(), stop, "test", alert)
    try:
        for t, x, y in [(2, 0.50, 0.15), (3, 0.54, 0.56), (4, 0.84, 0.67)]:
            evidence = [(t - 2, b"x"), (t - 1, b"x"), (t, b"x")]
            worker.emit(
                live.Mark("device", (x, y, x + 0.1, y + 0.16), "Phone visible.", t),
                evidence,
                1.0,
                33,
            )
        assert alert.call_count == 2
    finally:
        stop.set()
        worker.finish()
        worker.worker.join(1)


def test_mouth_box_from_landmark_sequence():
    # Exercise face association, aperture extraction and real-time alert location.
    from motion import Motion

    detector = Mock()
    detector.faces.return_value = [((120, 90, 240, 210), 31, 0)]
    img = np.zeros((360, 640, 3), np.uint8)
    tracker = Motion(detector)
    marks = []
    for i, gap in enumerate([0.01, 0.01, 0.03, 0.09, 0.09, 0.05, 0.01, 0.01] * 3):
        xyz = np.zeros((468, 3), np.float32)
        xyz[61, 0], xyz[291, 0] = 65, 125
        xyz[[87, 14, 317], 1] = gap * 60
        detector.mesh.return_value = (xyz, np.array([5.0]))
        current, moved = tracker.update(i / 25, img)
        assert not moved
        marks.extend(current)
    assert marks and {m.kind for m in marks} == {"mouth"}
    x, y, r, b = marks[0].box
    assert x < 120 / 640 and r > 240 / 640
    assert abs((r - x) * 640 - (b - y) * 360) < 0.1
    # The short visual hold must move with the same face after it stops mouthing.
    for t, left in [(1.08, 180), (1.28, 240)]:
        detector.faces.return_value = [((left, 90, left + 120, 210), 31, 0)]
        current, _ = tracker.update(t, img)
        assert current[0].box[0] == pytest.approx(x + (left - 120) / 640)
    assert tracker.update(1.56, img)[0] == []


def test_head_track_survives_multiple_detections_at_camera_scale():
    from motion import Motion
    from vision import overlap

    assert overlap((0.21, 0.2, 0.37, 0.4), (0.21, 0.2, 0.37, 0.4)) == pytest.approx(1)
    assert overlap((0, 0, 0, 0), (0, 0, 0, 0)) == 0
    detector = Mock()
    img = np.zeros((360, 640, 3), np.uint8)
    tracker = Motion(detector)
    for i in range(27):
        detector.faces.return_value = [
            ((140 + i % 3, 50, 172 + i % 3, 82), 52 if i < 13 else 14, 0)
        ]
        marks, _ = tracker.update(i / 5, img)
        if i < 22:
            assert not marks
    assert len(tracker.faces) == 1 and marks[0].kind == "look"


def test_lip_detection_needs_real_closures_and_expires_on_silence():
    for gaps in (
        [0.02] * 8 + [0.17] * 50 + [0.02] * 8,
        [0.05, 0.061, 0.032, 0.058, 0.029] * 20,
        [0.02, 0.021, 0.18, 0.02, 0.02, 0.02] * 6,
    ):
        lips = LipCycles()
        assert not any(lips.update(i / 25, g) for i, g in enumerate(gaps))
    lips = LipCycles()
    subtle = [0.024, 0.03, 0.074, 0.076, 0.075, 0.032, 0.024, 0.024]
    hits = [lips.update(i / 25, g) for i, g in enumerate(subtle * 4)]
    assert not any(hits[:24]) and any(hits[24:])
    assert lips.update(1.4, 0.024) is None
    assert lips.update(5, 0.024) is None and not lips.cycles


def test_lip_flow_rejects_whole_head_translation_and_measures_opening():
    from motion import lip_motion

    a = np.random.default_rng(9).integers(0, 256, (160, 200), np.uint8)
    points = np.float32(
        [
            [90, 50],
            [75, 50],
            [105, 50],
            [90, 105],
            [75, 105],
            [105, 105],
            [60, 80],
            [120, 80],
        ]
    )
    common = np.roll(a, 3, axis=0)
    assert abs(lip_motion(a, common, points)) < 0.01
    common[80:] = np.roll(a, 7, axis=0)[80:]
    assert lip_motion(a, common, points) == pytest.approx(4 / 60, abs=0.01)


def test_phone_requires_a_persistent_local_track_before_an_overlay():
    from motion import Phones

    detector = Mock()
    phones = Phones(detector)
    img = np.zeros((360, 640, 3), np.uint8)
    box = (300, 100, 360, 230)
    detector.phones.return_value = [(box, 0.95)]
    assert phones.update(1, img) == []
    detector.phones.return_value = []
    assert phones.update(1.2, img) == []
    detector.phones.return_value = [(box, 0.61)]
    for i in range(5):
        assert phones.update(2 + i * 0.2, img) == []
    detector.phones.return_value = [(box, 0.81)]
    assert phones.update(3, img) == []
    assert phones.update(3.2, img)[0].kind == "device"
    detector.phones.return_value = [((40, 60, 100, 180), 0.93)]
    assert not phones.update(3.4, img)
    assert not phones.update(3.6, img)
    assert phones.update(3.8, img)
    assert not phones.update(5, img)


def test_model_guesses_cannot_bypass_local_tracking():
    stop = threading.Event()
    worker = LiveReview(threading.RLock(), stop, "test", Mock())
    try:
        _, rejected = parse(
            "EAR|[100,100,300,400]|Hand at chin.\n"
            "DEVICE|[250,300,350,400]|Phone visible in hand.\n"
            "SIGNAL|[500,300,600,400]|Repeated hand gestures observed."
        )
        for t in (3, 5, 7):
            assert worker.confirmed(rejected, t) == []
        _, watch = parse("DEVICE|[100,200,180,260]|WATCH illuminated screen on wrist")
        assert not worker.confirmed(watch * 2, 8)
        assert not worker.confirmed(watch, 8)
        assert worker.confirmed(watch, 10) == watch
        worker.reset_view(11)
        assert not worker.confirmed(watch, 12)
        assert not worker.confirmed(watch, 25)
        _, paper = parse("SHOW|[100,200,600,700]|Sheet held toward neighbor")
        assert worker.confirmed(paper, 26) == paper
        assert not worker.confirmed(watch, 28)
    finally:
        stop.set()
        worker.finish()
        worker.worker.join(1)


def test_distinct_mouth_bursts_do_not_share_a_ten_second_cooldown():
    alert = Mock()
    stop = threading.Event()
    worker = LiveReview(threading.RLock(), stop, "test", alert)
    try:
        for t in (1, 1.3, 1.7, 5.5):
            worker.emit(
                live.Mark(
                    "mouth", (0.1, 0.2, 0.3, 0.4), "Repeated lip movement", t - 1
                ),
                [(t - 1, b"a"), (t - 0.5, b"b"), (t, b"c")],
                None,
                3,
            )
        assert alert.call_count == 2
    finally:
        stop.set()
        worker.finish()
        worker.worker.join(1)


def test_model_device_and_signal_need_a_specific_visible_feature():
    stop = threading.Event()
    worker = LiveReview(threading.RLock(), stop, "test", Mock())
    still = np.zeros((144, 256), np.uint8)
    moving = [still, still + 100, still, still + 100]
    try:

        def check(line, stamp):
            _, marks = parse(line)
            return worker.confirmed(live.supported(marks, moving), stamp)

        box = "|[100,120,170,200]|"
        invalid = (
            "DEVICE" + box + "EARPIECE hand touching ear",
            "DEVICE" + box + "WATCH phone near face",
            "DEVICE" + box + "WATCH",
            "DEVICE" + box + "EARPIECE no visible earbud stem",
            "SIGNAL" + box + "Finger rubbing ear",
            "SIGNAL" + box + "Two fingers raised twice to chin",
        )
        for line in invalid:
            assert not check(line, 1)
            assert not check(line, 2)
        prompt = live.RULES.read_text().lower()
        for feature in sorted(live.DEVICE_OBSERVATIONS):
            assert feature in prompt
            assert not check("DEVICE" + box + feature, 3)
            assert check("DEVICE" + box + feature, 4)
        signal = "SIGNAL" + box + "Two fingers raised twice."
        assert not check(signal, 5)
        assert check(signal, 6)
    finally:
        stop.set()
        worker.finish()
        worker.worker.join(1)


def test_phone_evidence_follows_one_track_and_other_devices_stay_separate():
    from motion import Phones

    detector = Mock()
    tracker = Phones(detector)
    frame = np.zeros((360, 640, 3), np.uint8)
    for t, x in [(0.2, 280), (0.4, 300), (0.6, 320)]:
        detector.phones.return_value = [((x, 40, x + 40, 135), 0.94)]
        marks = tracker.update(t, frame)
    (phone,) = marks
    positions = dict(phone.positions)
    assert list(positions) == [0.2, 0.4, 0.6]
    assert positions[0.2][0] < positions[0.4][0] < phone.box[0]
    alert = Mock()
    stop = threading.Event()
    worker = LiveReview(threading.RLock(), stop, "test", alert)
    try:
        _, watches = parse("DEVICE|[480,700,560,820]|WATCH illuminated screen on wrist")
        worker.emit(watches[0], [(0, b""), (0.1, b""), (0.3, b"")], 1, 3)
        assert alert.call_args.args[-1] == [None, None, watches[0].box]
        worker.emit(phone, [(0, b""), (0.2, b""), (0.6, b"")], None, 3)
        assert alert.call_count == 2
        assert alert.call_args.args[-1] == [None, positions[0.2], phone.box]
    finally:
        stop.set()
        worker.finish()
        worker.worker.join(1)


def test_basic_calculator_requires_prohibition_in_the_prompt(monkeypatch, tmp_path):
    server = Mock()
    monkeypatch.setattr(live, "HTTPConnection", server)
    reply = server.return_value.getresponse.return_value
    reply.status = 200
    observation = "DEVICE|[100,200,220,420]|CALCULATOR numeric keypad and display."
    reply.read.return_value = json.dumps(
        {"choices": [{"message": {"content": observation}, "finish_reason": "stop"}]}
    ).encode()
    rules = live.RULES.read_text()
    scratch = tmp_path / "exam_rules.txt"
    monkeypatch.setattr(live, "RULES", scratch)
    samples = [(i, (ROOT / "demo/quiet.png").read_bytes()) for i in range(3)]
    stop = threading.Event()
    worker = LiveReview(threading.RLock(), stop, "test", Mock())
    try:
        for stamp, policy in enumerate(
            ["allowed", "allowed", "prohibited", "prohibited", "allowed"], 1
        ):
            text = rules.replace(
                "Basic calculators are allowed.", f"Basic calculators are {policy}."
            )
            scratch.write_text(text)
            _, marks = analyze("test", samples)
            payload = json.loads(server.return_value.request.call_args.args[2])
            assert payload["messages"][0]["content"][0]["text"] == text
            assert bool(marks) == (policy == "prohibited")
            assert bool(worker.confirmed(marks, stamp)) == (stamp == 4)
    finally:
        stop.set()
        worker.finish()
        worker.worker.join(1)


def test_partial_lip_closures_need_pixel_motion():
    def cycles(sequence, flow):
        tracker = LipCycles()
        previous = sequence[0]
        hits = []
        for i, gap in enumerate(sequence):
            change = gap - previous if flow == "pixels" else flow
            if tracker.update(i / 25, gap, change):
                hits.append(i)
            previous = gap
        return hits

    partial = [0.055, 0.055, 0.092, 0.092, 0.055, 0.055] * 4
    assert cycles(partial, "pixels") == [23]
    assert not cycles(partial, None)
    larger = [0.06, 0.06, 0.12, 0.12, 0.07, 0.07] * 3
    assert cycles(larger, "pixels")
    assert not cycles(larger, 0)
    assert not cycles(larger, 0.23)
    assert not cycles([0.06, 0.06, 0.15, 0.06, 0.06, 0.06] * 6, "pixels")


def test_oblique_motion_and_profile_loss():
    from motion import Motion

    detector = Mock()
    detector.faces.return_value = [((120, 90, 240, 210), 60, 8)]
    tracker = Motion(detector)
    frame = np.zeros((360, 640, 3), np.uint8)
    for i, gap in enumerate([0.01, 0.01, 0.1, 0.1, 0.1, 0.01, 0.01] * 3):
        xyz = np.zeros((468, 3), np.float32)
        xyz[61, 0], xyz[291, 0] = 65, 125
        xyz[[87, 14, 317], 1] = gap * 60
        detector.mesh.return_value = (xyz, np.array([5.0]))
        marks, _ = tracker.update(i / 25, frame)
    assert [m.kind for m in marks] == ["mouth"]
    detector.faces.return_value = [((120, 90, 240, 210), 68, 8)]
    assert tracker.update(1, frame)[0] == []
    assert tracker.visible == tracker.cycles == 0


def test_pitch_only_extends_context_after_two_separate_dips():
    from motion import DownwardChecks

    for rest in (-10, 22):
        tracker = DownwardChecks()
        offsets = [0] * 9 + [4, -6, 15, 4, 0] + [17] * 7 + [2] + [17] * 3
        for i, delta in enumerate(offsets):
            assert tracker.update(i / 5, rest + delta) is None
        assert len(tracker.dips) == 1
        for i, delta in enumerate([0, 0, 18, 18, 18], len(offsets)):
            result = tracker.update(i / 5, rest + delta)
        assert result == pytest.approx(14 / 5)
        assert tracker.update(8, rest + 18) is None
        assert tracker.base is None and not tracker.dips


def test_dips_expand_one_window_and_never_alert_alone(monkeypatch):
    from motion import Motion

    detector = Mock()
    frame = np.zeros((180, 320, 3), np.uint8)
    motion = Motion(detector)
    # Small faces have unreliable mouth geometry but still provide head pose.
    offsets = [0] * 9 + [18] * 3 + [0] * 10 + [18] * 3
    for i, pitch in enumerate(offsets):
        detector.faces.return_value = [((50, 50, 90, 90), 0, pitch)]
        assert motion.update(i / 5, frame) == ([], False)
    assert motion.faces[0].context_start == 1.8

    review = Mock(return_value=("UNCLEAR", []))
    monkeypatch.setattr(live, "analyze", review)
    stop = threading.Event()
    alert = Mock()
    worker = LiveReview(threading.RLock(), stop, "test", alert)
    try:
        with worker.ready:
            worker.context_start = motion.faces[0].context_start
            worker.last_sent = 3.8
            for i in range(126):
                worker.sample(i / 25, b"frame")
            worker.finish()
        worker.worker.join(2)
        review.assert_called_once()
        _, samples = review.call_args.args
        assert len(samples) == 33
        assert samples[0][0] <= 1.8 and samples[-1][0] == 5
        assert worker.info["status"] == "Unclear view"
        alert.assert_not_called()
        worker.reset_view(6)
        assert worker.context_start is None
    finally:
        stop.set()
        worker.finish()
        worker.worker.join(1)


def test_lap_needs_separate_recent_changes_in_a_local_hand_region():
    still = np.zeros((144, 256), np.uint8)
    hand = still.copy()
    hand[95:115, 90:110] = 128
    box = (0.3, 0.6, 0.5, 0.85)
    times = [i / 4 for i in range(9)]
    frames = [still, hand, still, still, still, still, hand, still, hand]
    assert live.lap_activity(box, frames, times) == (0.25, 1.0)
    assert not live.lap_activity((0.1, 0.2, 0.9, 0.95), frames, times)
    assert not live.lap_activity((0.3, 0.1, 0.4, 0.5), frames, times)
    assert not live.lap_activity((0.35, 0.7, 0.36, 0.72), frames, times)
    for views in (
        [still] * 9,
        [still, hand, still] + [still] * 6,
        [still, hand, still, hand] + [hand] * 5,
        [still, hand, still, still, hand] + [hand] * 4,
        [still, still + 128, still] * 3,
    ):
        assert not live.lap_activity(box, views, times)
    assert not live.lap_activity(box, frames, [t / 4 for t in times])


def test_model_lap_evidence_tracks_hand_without_snapping_to_face(monkeypatch):
    server = Mock()
    monkeypatch.setattr(live, "HTTPConnection", server)
    reply = server.return_value.getresponse.return_value
    reply.status = 200
    reply.read.return_value = json.dumps(
        {
            "choices": [
                {
                    "message": {
                        "content": "LAP|[300,600,500,850]|Repeated handling below desk."
                    },
                    "finish_reason": "stop",
                }
            ]
        }
    ).encode()
    alert = Mock()
    stop = threading.Event()
    worker = LiveReview(threading.RLock(), stop, "test", alert)
    still = np.zeros((288, 512, 3), np.uint8)
    hand = still.copy()
    hand[190:230, 180:220] = 128
    try:
        with worker.ready:
            # Close enough to attract the old face-based evidence box.
            worker.face_anchors.append((2, [(0.32, 0.53, 0.48, 0.68)]))
            for i, frame in enumerate(
                [still, hand, still, still, still, still, hand, still, hand]
            ):
                worker.sample(i / 4, cv2.imencode(".jpg", frame)[1].tobytes(), frame)
            worker.finish()
        worker.worker.join(2)
        server.assert_called_once()
        alert.assert_called_once()
        mark, evidence, _, count, boxes = alert.call_args.args
        assert mark.kind == "lap" and count == 9
        assert [t for t, _ in evidence] == [0.25, 1.0, 2.0]
        assert boxes == [None, None, square((0.3, 0.6, 0.5, 0.85), hand.shape)]
        worker.face_anchors.append((2, [(0.3, 0.6, 0.5, 0.85)]))
        _, proposed = analyze("test", [(t, data) for t, data in worker.frames])
        assert proposed and not worker.confirmed(proposed, 2)
        assert worker.confirmed(proposed, 2.4)
    finally:
        stop.set()
        worker.finish()
        worker.worker.join(1)


def test_traditional_cues_require_specific_visible_observations():
    stop = threading.Event()
    worker = LiveReview(threading.RLock(), stop, "test", Mock())
    try:
        prompt = live.RULES.read_text().lower()
        for name, options in live.SCENE_OBSERVATIONS.items():
            for observation in options:
                assert f'"{observation}"' in prompt
                _, marks = parse(f"{name.upper()}|[100,300,450,600]|{observation}.")
                if name == "lap":
                    assert not worker.confirmed(marks, 3)
                else:
                    assert worker.confirmed(marks, 3) == marks
        for unsupported in (
            "LAP|[100,500,200,800]|Looking down repeatedly",
            "SHOW|[100,300,450,600]|Turning page",
            "PASS|[100,300,450,600]|Hands near each other",
            "SWAP|[100,300,450,600]|Stack of pages",
            "NOTES|[100,300,450,600]|Possibly hidden note",
            "PEEK|[100,300,450,600]|Brief glance at camera",
        ):
            assert not worker.confirmed(parse(unsupported)[1], 4)
    finally:
        stop.set()
        worker.finish()
        worker.worker.join(1)
