import base64
import json

import cv2
import httpx2
import numpy as np
import openai
import pytest
from fastapi.testclient import TestClient

import app
from vision import ROOT, Cue, Tracker, directions


@pytest.fixture(scope="module")
def api():
    with TestClient(app.app, headers={"X-Redbox": "1"}) as client:
        yield client


def test_quiet_and_staged_pixels(api):
    # Use the actual networks for all three synthetic shots.
    assert [[c.kind for c in cues] for _, (_, cues) in app.desk.demo] == [
        [],
        ["phone"],
        ["phone", "pair", "turn"],
    ]
    s = api.get("/state").json()
    assert s["status"] == "Finished" and s["faces"] == 9
    assert [(e["kind"], e["t"]) for e in s["events"]] == [
        ("turn", 7),
        ("pair", 6),
        ("phone", 3),
    ]
    for e in s["events"]:
        assert "images" not in e
        frames = [api.get(f"/evidence/{e['id']}/{i}").content for i in range(3)]
        assert frames[0] != frames[-1] and all(f[:2] == b"\xff\xd8" for f in frames)
        assert e["samples"] >= 3


def test_review(api):
    key = api.get("/state").json()["events"][0]["id"]
    assert api.post("/review/" + key, json={"state": "guilty"}).status_code == 422
    for decision in ["flagged", "dismissed", "open"]:
        assert api.post(
            "/review/" + key, json={"state": decision, "note": "context"}
        ).is_success
        e = api.get("/state").json()["events"][0]
        assert (e["state"], e["note"]) == (decision, "context") and e["reviewed"]


def test_human_requested_cloud_only(api, monkeypatch):
    monkeypatch.delenv("REDBOX_SELF_HOSTED", raising=False)
    key = api.get("/state").json()["events"][0]["id"]
    monkeypatch.delenv("REDBOX_CLOUD", raising=False)
    assert api.post("/describe/" + key).status_code == 403
    requests = []

    def respond(req):
        requests.append(req)
        return httpx2.Response(
            200,
            json={
                "id": "resp_test",
                "object": "response",
                "created_at": 0,
                "model": "gpt-6.3-astra",
                "output": [
                    {
                        "type": "message",
                        "role": "assistant",
                        "id": "msg_test",
                        "status": "completed",
                        "content": [
                            {
                                "type": "output_text",
                                "text": "Fixture description",
                                "annotations": [],
                            }
                        ],
                    }
                ],
            },
        )

    client = openai.OpenAI
    monkeypatch.setattr(
        openai,
        "OpenAI",
        lambda **kwargs: client(
            **kwargs, http_client=httpx2.Client(transport=httpx2.MockTransport(respond))
        ),
    )
    monkeypatch.setenv("OPENAI_API_KEY", "mock-key")
    monkeypatch.setenv("REDBOX_CLOUD", "1")
    monkeypatch.delenv("REDBOX_MODEL", raising=False)
    assert api.get("/state").json()["cloud"] and not requests
    result = api.post("/describe/" + key)
    assert len(requests) == 1
    assert str(requests[0].url) == "https://api.openai.com/v1/responses"
    payload = json.loads(requests[0].content)
    assert payload["store"] is False and payload["model"] == "gpt-6.3-astra"
    crops = payload["input"][0]["content"][1:]
    assert len(crops) == 3
    for item in crops:
        data = base64.b64decode(item["image_url"].split(",")[1])
        assert cv2.imdecode(np.frombuffer(data, np.uint8), 1).shape[1] < 1672
    assert result.json() == {"text": "Fixture description"}
    assert api.get("/state").json()["events"][0]["state"] == "open"


def test_self_hosted_review(api, monkeypatch):
    from unittest.mock import Mock

    monkeypatch.setenv("REDBOX_SELF_HOSTED", "1")
    monkeypatch.setenv("REDBOX_CLOUD", "1")
    monkeypatch.setenv("OPENAI_API_KEY", "unrelated-secret")
    monkeypatch.setenv("REDBOX_VLM_KEY", "server-key")
    monkeypatch.delenv("REDBOX_VLM_MODEL", raising=False)
    server = Mock()
    monkeypatch.setattr(app, "HTTPConnection", server)
    provider = Mock()
    monkeypatch.setattr(app, "cloud_description", provider)
    state = api.get("/state").json()
    key = state["events"][0]["id"]
    assert state["self_hosted"] and not state["cloud"] and not server.called
    assert "server-key" not in str(state)
    reply = server.return_value.getresponse.return_value
    reply.status = 200
    reply.read.return_value = (
        b'{"choices":[{"message":{"content":"Test description"}}]}'
    )
    assert api.post("/describe/" + key).json() == {"text": "Test description"}
    server.assert_called_once_with("127.0.0.1", 8000, timeout=35)
    method, path, body, headers = server.return_value.request.call_args.args
    assert (method, path) == ("POST", "/v1/chat/completions")
    assert headers["Authorization"] == "Bearer server-key"
    data = json.loads(body)
    assert data["model"] == "Qwen/Qwen3-VL-4B-Instruct"
    crops = data["messages"][0]["content"][1:]
    assert len(crops) == 3
    assert all(
        c["image_url"]["url"].startswith("data:image/jpeg;base64,") for c in crops
    )
    assert "Exam Hall A" not in body
    reply.status = 307
    assert api.post("/describe/" + key).status_code == 502
    assert server.return_value.close.call_count == 2
    provider.assert_not_called()


def test_durations_and_gaps():
    tracker = Tracker()
    turn = Cue("turn", (0, 0, 20, 20), "")
    other = Cue("turn", (120, 0, 140, 20), "")
    for i in [0, 1, 2, 5, 6, 7]:
        assert not tracker.step(i, [turn, other])
    assert len(tracker.step(8, [turn, other])) == 2
    for t in [9, 12, 13, 14, 15]:
        assert not tracker.step(t, [turn])
    assert tracker.step(21, [turn]) == []  # long gap, starts a new track


def test_pair_geometry():
    a, b, c = (10, 20, 50, 60), (100, 20, 140, 60), (100, 150, 140, 190)
    for heads, expected in [
        ([(a, 40), (b, -40)], ["pair"]),
        ([(a, -40), (b, 40)], ["turn", "turn"]),
        ([(a, 40), (c, -40)], ["turn", "turn"]),
        ([(a, 8), (b, -13)], []),
    ]:
        assert [cue.kind for cue in directions(heads, 35)] == expected


def test_input_guards(api):
    assert (
        api.post(
            "/source", json={"mode": "rtsp", "url": "file:///tmp/test"}
        ).status_code
        == 400
    )
    assert api.post("/recording", content=b"garbage").status_code == 400
    assert api.get("/state", headers={"Host": "unrelated.example"}).status_code == 400
    assert api.post("/clear", headers={"X-Redbox": "0"}).status_code == 403


def test_recording(api, tmp_path, monkeypatch):
    monkeypatch.setattr(app.tempfile, "tempdir", str(tmp_path))
    assert api.post(
        "/recording?room=Test", content=(ROOT / "demo/Redbox.mp4").read_bytes()
    ).is_success
    app.desk.worker.join(timeout=55)
    state = api.get("/state").json()
    assert state["status"] == "Finished" and not list(tmp_path.iterdir())
    alerts = [e for e in state["events"] if e["mode"] == "file"]
    assert [e["kind"] for e in alerts] == ["turn", "pair", "phone"]
    assert all(e["room"] == "Test" and e["t"] >= 3 for e in alerts)


def test_feed_loss_and_purge(api, monkeypatch):
    class Camera:
        def read(self):
            return False, None

        def release(self):
            pass

    monkeypatch.setattr("monitor.capture", lambda src: Camera())
    api.post(
        "/source", json={"mode": "rtsp", "url": "rtsp://private:secret@localhost/test"}
    )
    app.desk.worker.join(timeout=3)
    state = api.get("/state").json()
    assert (
        state["status"] == "Offline" and not state["seq"] and "secret" not in str(state)
    )
    key = state["events"][0]["id"]
    assert api.post("/clear").is_success
    assert api.get("/state").json()["events"] == []
    assert api.get("/evidence/" + key + "/2").status_code == 404
