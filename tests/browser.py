"""End-to-end demo and browser controls on an isolated local server."""

import json
import os
import subprocess
import time
import urllib.request
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

root = Path(__file__).resolve().parents[1]
port = "18768"
url = f"http://127.0.0.1:{port}"
video_dir = os.environ.get("RECORD_DIR")


def demo(page):
    page.goto(url)
    expect(page.locator("#items .entry")).to_have_count(3)
    expect(page.locator("#annotations .rect")).to_have_count(3)
    page.wait_for_timeout(1350)
    page.click("#sound")
    page.click("#replay")
    expect(page.locator("#count")).to_have_text("0")
    expect(page.locator("#count")).to_have_text("1", timeout=6000)
    expect(page.locator("#count")).to_have_text("3", timeout=7000)
    expect(page.locator("#playState")).to_have_text("Demo complete")
    page.wait_for_timeout(1000)
    page.locator("#items .entry").filter(has_text="Phone detected").click()
    page.wait_for_timeout(1100)
    page.click('[data-step="0"]')
    page.wait_for_timeout(1200)
    page.click('[data-step="2"]')
    page.wait_for_timeout(1000)
    page.locator("#note").press_sequentially(
        "Check the device with the invigilator.", delay=55
    )
    page.click('[data-save="flagged"]')
    expect(page.locator("#count")).to_have_text("2")
    page.wait_for_timeout(900)
    page.locator("#items .entry").filter(has_text="Sustained").click()
    page.wait_for_timeout(1200)
    page.click('[data-save="dismissed"]')
    expect(page.locator("#count")).to_have_text("1")
    page.click("#doneTab")
    page.wait_for_timeout(1400)
    page.click("#logLink")
    expect(page.locator("#records .entry")).to_have_count(3)
    page.wait_for_timeout(1800)
    page.click("#monLink")
    page.click("#openTab")
    page.wait_for_timeout(1100)


def controls(page):
    page.goto(url + "/#log")
    page.select_option("#filter", "flagged")
    expect(page.locator("#records .entry")).to_have_count(1)
    with page.expect_download() as download:
        page.click("#export")
    data = json.loads(download.value.path().read_text())
    assert (
        len(data) == 3
        and data[-1]["note"].startswith("Check")
        and "images" not in data[-1]
    )
    page.click("#records .entry")
    page.click('[data-save="open"]')
    page.click("#monLink")
    expect(page.locator("#count")).to_have_text("2")
    page.click(".marker.phone")
    expect(page.locator("#dialogTitle")).to_have_text("Phone detected")
    page.click("#close")
    page.click("#boxes")
    expect(page.locator("#annotations")).to_be_hidden()
    page.click("#boxes")
    page.click("#settings")
    expect(page.locator("#desktop")).to_be_visible()
    page.click("#close")
    for width in [360, 390, 768, 1024, 1366]:
        page.set_viewport_size({"width": width, "height": 830})
        page.wait_for_timeout(160)
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), (
            width
        )
    page.click("#connect")
    page.select_option("#source", "file")
    page.fill("#name", "Lecture hall")
    page.set_input_files("#file", root / "demo/Redbox.mp4")
    page.click("#start")
    expect(page.locator("#room")).to_have_text("Lecture hall")
    expect(page.locator("#playState")).to_have_text("End of video", timeout=50000)
    expect(page.locator("#count")).to_have_text("3")
    page.click("#connect")
    expect(page.locator("#source")).to_have_value("usb")
    expect(page.locator("#device")).to_have_value("0")
    page.select_option("#source", "rtsp")
    page.fill("#url", "rtsps://127.0.0.1:1/missing")
    page.click("#start")
    expect(page.locator("#playState")).to_have_text("Offline", timeout=12000)
    expect(page.locator("#placeholder")).to_contain_text("Camera unavailable")
    page.click("#replay")
    page.click("#stop")
    expect(page.locator("#playState")).to_have_text("Stopped")


def unfamiliar_alert(page):
    """A new server category must not trigger repeated alerts in an older tab."""
    state = {
        "session": "test",
        "status": "Live",
        "mode": "rtsp",
        "room": "Example",
        "t": 10,
        "events": [],
        "seq": None,
        "faces": 0,
        "size": None,
    }
    page.route("**/state", lambda route: route.fulfill(json=state))
    page.goto(url)
    expect(page.locator("#playState")).to_have_text("Live")
    page.evaluate("""() => {
        window.alertCalls = 0;
        const notifyOnce = notify;
        notify = (event) => { window.alertCalls++; notifyOnce(event); };
    }""")
    state["events"] = [
        {
            "id": "new",
            "session": "test",
            "room": "Example",
            "t": 9,
            "state": "open",
            "mode": "rtsp",
            "duration": 1,
            "kind": "future_kind",
            "box": [0, 0, 1, 1],
        }
    ]
    expect(page.locator("#items")).to_contain_text("Review requested")
    page.wait_for_timeout(900)
    expect(page.locator("#offline")).to_be_hidden()
    expect(page.locator("#playState")).to_have_text("Live")
    assert page.evaluate("window.alertCalls") == 1


if __name__ == "__main__":
    env = {**os.environ, "PORT": port, "REDBOX_CLOUD": "0", "REDBOX_SELF_HOSTED": "0"}
    with subprocess.Popen([str(root / "run.sh")], cwd=root, env=env) as server:
        try:
            for _ in range(80):
                assert server.poll() is None
                try:
                    urllib.request.urlopen(url, timeout=2).close()
                    break
                except OSError:
                    time.sleep(0.2)
            with sync_playwright() as p:
                browser = p.chromium.launch()
                errors = []
                options = {"viewport": {"width": 1440, "height": 1010}}
                if video_dir:
                    options.update(
                        record_video_dir=video_dir,
                        record_video_size=options["viewport"],
                    )
                page = browser.new_page(**options)
                page.on("pageerror", lambda e: errors.append(str(e)))
                demo(page)
                page.close()
                page = browser.new_page()
                page.on("pageerror", lambda e: errors.append(str(e)))
                controls(page)
                page.close()
                page = browser.new_page()
                page.on("pageerror", lambda e: errors.append(str(e)))
                unfamiliar_alert(page)
                browser.close()
                assert not errors, errors
                print("Browser flow passed")
        finally:
            server.terminate()
