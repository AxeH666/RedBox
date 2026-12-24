# Redbox

Redbox helps invigilators review possible exam malpractice in any form. **Live Qwen and local motion tracking share one review dashboard.** A single editable prompt controls Qwen. The laptop checks faster changes between GPU requests. Staff review flagged moments, dismiss ordinary behavior or follow up.

Traditional cheating and digital devices have equal priority in the [starter prompt](PRD.md#one-editable-prompt). Compare a sheet shown to a neighbor with a page turn, a chit with an allowed pen transfer, and a visible phone with a hand retrieving a pen. Treat gestures and mouth movements as visual cues. Silent video cannot confirm whispering.

The [live rules](exam_rules.txt) are read on each check. See the [verification log](VERIFICATION.md) for tested behavior and outstanding comparisons.

## Project documents

- [Product requirements](PRD.md) define the objectives, end goal, use cases and acceptance tests. [Word](output/docx/Redbox-Product-Requirements.docx) and [PDF](output/pdf/Redbox-Product-Requirements.pdf) versions are available.
- [Phased delivery plan](PLAN.md) starts with Android setup and covers M1 through M4. [Word](output/docx/Redbox-Phased-Plan.docx) and [PDF](output/pdf/Redbox-Phased-Plan.pdf) versions are available.
- [One-page product brief](output/pdf/Redbox-Product-Brief.pdf) summarizes the proposal for a prospective college.
- [Founder decisions](founder%20decision.md) distinguish agreed scope from open pilot questions. [Verification](VERIFICATION.md) records completed tests.
- [Repository instructions](AGENTS.md) cover development, privacy, testing and PR review. The [documentation map](docs/README.md) points to current work, limitations and open decisions.

## What works now

The prototype is a single-camera exam-room review console. It highlights visible phones, inward-facing pairs and sustained sideways head positions so a human can check context. It cannot hear conversations, follow eye gaze, read intent or determine whether anyone copied.

### Live Qwen

Open the [Qwen console](http://127.0.0.1:8767). If the camera is already live, the check count and response time appear below the timeline. Otherwise choose **Connect source**, the camera or recording, **Live Qwen** and **Start monitoring**. Use **Qwen demo** for a synthetic replay. See [Runpod setup](#runpod-a40-with-qwen36-27b) for a fresh launch.

- Only use approved staged footage. Live Qwen sends up to 33 silent views per request through the private tunnel. Two chronological grids carry earlier views, followed by a larger latest view. The prompt includes elapsed times. Room labels, camera credentials, reviewer notes and local landmark coordinates stay on the laptop.
- **Feed** measures incoming frames processed by Redbox. **Motion** measures the local face tracking loop. **Last Qwen check** counts views in the most recently completed request. Preview, lip checks and phone detection run independently. They can skip frames under load. The request time excludes sampling and previous work.
- **Lip tracking** shows whether a mouth is visible in at least one face. Try facing the camera and silently mouthing a sentence for 4–5 seconds. The counter shows completed cycles in the last three seconds. Three clear cycles or four smaller ones can prompt review. The tracker compares the distance between the lips with their relative motion when it can follow the pixels. Quick partial closures can count when recent pixel motion supports them. Strong side views, lost landmarks and sudden turns can reset tracking. Chewing or mouthing words may look the same. Occlusion, a profile view and low resolution can prevent detection.
- Start in a normal writing position. The tracker learns each visible head's resting angle and resets after detected camera motion. A sustained change or two distinct turns within eight seconds can trigger review. The app uses short-lived spatial tracks without names or face recognition.
- Keep both the desk edge and lap visible for below-desk checks. Two dips from the initial head angle can extend the next request to include the first dip within the existing five-second buffer. The limit remains 33 views. Looking down alone produces no below-desk alert. Qwen must report repeated visible handling, and the laptop checks for separate changes at the reported hand or item. Only the newest evidence frame gets a square for this cue.
- For peeking, showing a page or passing a slip, include the adjacent desk and page in the picture. Check the visible sequence against ordinary writing, lifting a page and sharing a pen. The [scene observations](exam_rules.txt) use specific phrases. Editing those phrases also requires updating the accepted observations in [live.py](live.py).
- Qwen can report up to three observations per check. The local tracker handles phone boxes, repeated lip movements and head turns. A phone needs three consistent observations over at least 0.3 seconds, including two strong detections. Each phone evidence frame uses the box detected in that frame. A model-only phone guess or an ear-touch label is discarded.
- Other devices and repeated finger signals need a specific observation and matching locations on two successive model checks. The [exam rules](exam_rules.txt) list the accepted phrases. Keep them aligned with the checks in [live.py](live.py) when editing the prompt. Brief events and different wording can be missed. Local thresholds are in [motion.py](motion.py). Red squares are approximate. Hide them with the scan icon.
- Repeats close together in time and position are grouped. Each alert retains three evidence frames. Sound starts off and is limited to one chime per five seconds. A human chooses **Dismiss** or **Mark for follow-up**. A quiet queue cannot establish that nothing happened.
- **Unavailable** indicates a failed request or unusable response. Video can continue while model checks retry. **Unclear view** indicates that the model could not assess the scene. Neither result creates an alert.
- Press **Stop** to end sampling. A request already sent may finish remotely and its result is discarded. Closing the tab leaves the server running. Stop the Pod in Runpod to end GPU billing.

Use one console for the live demo. The model sees the full scene even when no local cue fires. The offline detector baseline remains available for comparison.

For the calculator comparison, change the line `Basic calculators are allowed.` to `Basic calculators are prohibited.` in [exam_rules.txt](exam_rules.txt) between runs. Keep the observation list intact and replay the same sequence. The server checks the exact prohibition line from the prompt used for each request. It ignores the basic-calculator description by default. Record any separate local phone misclassification as an error. Restore the original rule after the comparison.

## Run on this PC

For a running session use the [live dashboard](http://127.0.0.1:8767). For a fresh GPU session follow the [Runpod instructions](#runpod-a40-with-qwen36-27b). For an offline test only, start the local baseline in a terminal.

```bash
cd ~/redbox
./run.sh
```

Leave the terminal running and open the [offline dashboard](http://127.0.0.1:8765). Ctrl+C stops a foreground launch. The prepared virtual environment and bundled weights work offline. On a fresh Linux x86-64 machine use Python 3.12 with venv support. First launch needs access to PyPI to install pinned binary wheels. The launcher verifies the bundled model digests. Set `PORT` for a different local port. Use one worker and one operator per instance.

## Solo webcam demo

1. Open [Redbox](http://127.0.0.1:8765). Choose **Connect source → Local webcam**, keep index **0**, enter a room name like “Desk test” and click **Start monitoring**. Wait for **Live**. The initial sample alerts belong to a separate demo session.
2. Frame your face, hands and desk. Write for 10 seconds with your phone out of view. Check for false alerts.
3. Hold the back of a phone clearly toward the camera for 4 seconds. Check whether **Phone detected** appears. Put it away, open the alert and compare **Earlier**, **Onset** and **Alert**. Dismiss the staged example. If there was no alert, note the miss and try better lighting or a different distance.
4. Turn your head sideways for 5 seconds, then look forward. The pair cue requires a second consenting adult. You can show that cue separately using the synthetic replay.
5. Repeat the phone test five times, leaving at least 15 seconds with the phone hidden between attempts. Log attempts, detections, delay and any alerts while writing. The event log alone cannot count misses. Report the camera position and number of attempts alongside any results.
6. Use **Settings → Stop and clear data** when done. This also removes past demo alerts. Closing the tab alone leaves capture active.

## Phone over USB

On this laptop the installed phone app is **IP Webcam**. Its standard **Primary camera** mode delivered 1280 × 720 video. Camera2 timed out. Audio and cloud streaming are off.

1. Connect the configured phone by USB and authorize this laptop for debugging. Run `~/.local/share/redbox/platform-tools/adb devices -l` and match the serial and model to the intended phone. Replace `SERIAL` below with its serial. In IP Webcam tap **Start server**. Keep authentication enabled and use a trusted private network. The phone server may also be reachable over Wi-Fi while USB is connected.
2. Run `~/.local/share/redbox/platform-tools/adb -s SERIAL forward --no-rebind tcp:18080 tcp:8080`. If the port is taken, leave the existing forward alone. After success, choose **Connect source → Android or CCTV**. In the masked field use the phone's authenticated RTSP address with host and port replaced by `127.0.0.1:18080`. Preserve the private credentials and stream path. Keep the address private.
3. Press **Stop** in Redbox and **Stop → Yes** on the phone when finished. Check `~/.local/share/redbox/platform-tools/adb forward --list`. Only if this session created the matching serial and port pair, run `~/.local/share/redbox/platform-tools/adb -s SERIAL forward --remove tcp:18080`. Verify removal and switch USB debugging off when no longer needed.

## Old Android as a fixed camera

[Android IP Camera](https://github.com/DigitallyRefined/android-ip-camera#-rtsp-stream) is available on [F-Droid for Android 7 or later](https://f-droid.org/packages/com.github.digitallyrefined.androidipcamera/). This alternative Wi-Fi app has different menus from the tested USB setup above.

- Put the phone and laptop on the same private Wi-Fi. Prop the phone horizontally facing the desk. Start with the rear camera at 720p. Keep authentication enabled, deny microphone access and leave public remote access off.
- In the app choose **Settings → RTSP / ONVIF → Enable RTSP**. Use the main H.264 feed. In Redbox choose **Connect source → Android or CCTV**, then paste the complete address shown on the phone, including credentials if required. The usual format is `rtsps://USER:PASSWORD@PHONE_IP:8554/live`. Keep the address private.
- For a self-signed certificate, provide a trusted PEM copy of the public certificate or its issuing CA when starting Redbox. The certificate must match the address. The app [also accepts a custom certificate](https://github.com/DigitallyRefined/android-ip-camera#-httpstls-certificates). Stop the existing instance first, then run `REDBOX_CAMERA_CA=/path/to/camera.pem ./run.sh`. Redbox does not automatically switch to plaintext. If you explicitly choose plain RTSP on an isolated test network, use the app’s `rtsp://` address and disposable credentials. That stream is unencrypted.
- Use a second phone as the test object or use the laptop webcam to detect the Android itself. Stop both Redbox and the phone server after testing.

## Compare two live views

Use one dashboard and test each camera in turn for [M1](PLAN.md#m1-capture-the-same-actions-from-two-angles). Start with the Android, note the action times and visible details, then stop that source and select **Local webcam**. Repeat the same actions under the same rules. Distinguish separate rehearsals from synchronized capture. Include ordinary behavior and missed events.

Keep exports private. They can contain notes from earlier sessions. Stop the active source and the phone server when finished.

## Give the local detector demo

1. The initial view shows the completed synthetic scenario. Turn on the speaker in **Review queue** and press **Replay demo**. The first shot shows ordinary writing. A visible phone produces an alert at 3 seconds, an inward-facing pair at 6 seconds and a head turn at 7 seconds. The colored overlays show candidates before the time rules trigger.
2. Click an alert or a timeline marker. Compare **Earlier**, **Onset** and **Alert**. Try a note such as “Check whether the device is permitted.” Choose **Mark for follow-up** or **Dismiss**. Staff can reopen a review from **Reviewed** or **Event log**.
3. Use **Event log → Export JSON** to download the current event records and notes without images. This is a mutable review log. It does not preserve the history of each edit.
4. To demonstrate independent video decoding and inference, choose **Connect source → Upload recording** and select [demo/Redbox.mp4](demo/Redbox.mp4). The nine-second H.264 file contains the same three shots with an extra second at the end. A [silent walkthrough](demo/walkthrough.mp4) is available as a presentation backup.

The images are generated adult classroom scenes. [The prompts](demo/prompts.md) identify all three source files. Each unique built-in demo image runs through the actual detectors at startup. Replay reuses those results while each still is held. No alerts are inserted manually. Replay replaces previous demo decisions. A file or camera is analyzed from its decoded pixels without this cache.

## Connect a camera

- **RTSP** uses a TCP stream such as `rtsp://camera-host:554/stream`. Obtain the authorized camera URL from campus IT and use a read-only account on a trusted camera network. Supply the URL in the masked field or set `REDBOX_RTSP` in the launch environment and leave the field empty. The app does not save the URL to a configuration file. Plain RTSP does not provide transport encryption.
- **Local webcam** opens a device on the machine running Redbox after **Start monitoring**. Linux camera indices normally start at 0. No microphone or face recognition is used.
- **Upload recording** accepts trusted MP4, MOV or WebM files up to 250 MiB, subject to installed decoder support. Use constant frame rate H.264 for predictable timestamps. The server uses a temporary file, unlinked on completion, failure or stop. A crash may leave that file behind.
- Keep the monitor open for in-page alerts. The speaker enables a chime. **Settings → Enable desktop alerts** requests browser permission for generic notifications. Background throttling and OS notification settings can delay them. This release has no remote dispatch service.
- **Stop** ends monitoring. Closing the browser alone leaves the backend running. A disconnected camera shows **Offline** and requires reconnecting. Monitor the feed independently during any trial. The latest 100 events across sources, including three full-room JPEGs per event, stay in process memory until evicted, cleared or restarted. **Settings → Stop and clear data** clears the queue and evidence. Previously downloaded exports remain on disk.

Use a frontal view with enough detail to see heads, hands and devices. Test the back row and blind spots separately. Overhead views, profiles, masks, occlusion, small objects, camera skew and head posture can defeat these rules. Face counts measure visible detections only. A frozen camera repeatedly sending the same pixels may satisfy a duration rule.

## How local detectors generate alerts

[OpenCV](https://docs.opencv.org/4.x/d4/d15/group__videoio__flags__base.html) decodes the source. Live capture discards old frames when inference falls behind. Files sample around three frames per source second. Inputs longer than 1920 pixels on the longest side are reduced. Images over 900 pixels wide use overlapping tiles as well as a full frame. Duplicate boxes are suppressed. OpenVINO runs on CPU.

| Candidate | Rule in this prototype | Review delay |
| --- | --- | --- |
| Phone | YOLOX-S COCO cell phone score at least 0.65. The score measures the object detection only. | 1 second |
| Facing pair | Nearby, similarly sized faces at a similar height, estimated yaw of at least 35° toward one another. | 2 seconds |
| Head turn | An unpaired face with absolute estimated yaw of at least 35° relative to camera. | 3 seconds |

A spatial track needs three or more observations. A gap over 1.4 seconds breaks it. Continuous matches generate one event, with a 12-second cooldown for nearby repeats. The tracker compares overlapping boxes without names or embeddings. The timeline uses elapsed source time. Event creation and review timestamps are UTC. An event near the beginning may reuse the earliest available frame for context.

These are starting hypotheses. In the quiet synthetic image a writing hand scored about 0.55 for a phone, which informed the initial cutoff. The same scene is used for demonstration and regression checks. It provides no independent accuracy estimate. See [founder decisions](founder%20decision.md) for a pilot evaluation plan.

## Self-hosted model setup

### Runpod A40 with Qwen3.6-27B

Use one A40 with the Runpod PyTorch template, Python 3.12, `uv`, a CUDA 13 compatible driver and a persistent volume at `/workspace`. Enable SSH over TCP 22 and leave HTTP ports blank. The [launcher](runpod.sh) caches the [4-bit AWQ weights](https://huggingface.co/QuantTrio/Qwen3.6-27B-AWQ) under `/workspace/redbox/hf` and binds vLLM to the Pod's loopback interface. On a fresh Pod, use the current public IP and mapped SSH port from **Connect → SSH over exposed TCP**. Run this from the project directory on the laptop, replacing `HOST` and `PORT_NUMBER`.

```bash
ssh -p PORT_NUMBER -i ~/.ssh/id_ed25519 -o ExitOnForwardFailure=yes \
  -L 127.0.0.1:8000:127.0.0.1:8000 root@HOST 'bash -s' < runpod.sh
```

Leave that terminal open. Once the server is ready, run the following in another terminal. Use this on a fresh start only, since an existing tunnel or console already occupies its port.

```bash
curl -fsS http://127.0.0.1:8000/v1/models
PORT=8767 REDBOX_LIVE=1 REDBOX_SELF_HOSTED=1 REDBOX_VLM_MODEL=QuantTrio/Qwen3.6-27B-AWQ ./run.sh
```

Follow [Live Qwen](#live-qwen) to start automatic checks. The initial static demo is a local baseline. Omit `REDBOX_LIVE=1` to keep only the manual **Describe with** action on detector alerts.

### Other self-hosted models

The live detectors work offline on the CPU. For an optional description of an existing alert, try [Qwen3-VL-4B-Instruct with vLLM](https://huggingface.co/Qwen/Qwen3-VL-4B-Instruct). This example assumes a suitable GPU host with vLLM installed. On that machine run

```bash
vllm serve Qwen/Qwen3-VL-4B-Instruct --host 127.0.0.1 --port 8000 --max-model-len 8192
```

If the GPU is remote, run `ssh -N -o ExitOnForwardFailure=yes -L 127.0.0.1:8000:127.0.0.1:8000 user@gpu-host` on the laptop and leave that terminal open. Substitute your actual SSH destination. On the same machine as Redbox, skip the tunnel if the server already runs locally. Stop the existing Redbox instance, then run

```bash
REDBOX_SELF_HOSTED=1 ./run.sh
```

Open an alert, choose **Describe with** and confirm. The app sends a prompt and three cropped JPEGs to `127.0.0.1:8000/v1/chat/completions`. A tunnel carries those images to the remote machine. Only use images approved for that host. Set `REDBOX_VLM_MODEL` to change the served model name or `REDBOX_VLM_KEY` if your server requires a bearer token. The server must accept three images in a single request. Self-hosted mode takes precedence over OpenAI and never falls back to it on errors. Descriptions do not change alert decisions.

## Optional OpenAI descriptions in the current prototype

The separate OpenAI integration uses the [OpenAI Responses API](https://developers.openai.com/api/docs/guides/images-vision) with [GPT-6.3 Astra](https://developers.openai.com/api/docs/models/gpt-6.3-astra). It is a second look requested by the reviewer. Local detection and alerts continue without credentials. After stopping an existing instance, use a secret manager or enter the key privately in Bash.

```bash
read -rsp 'OpenAI API key: ' OPENAI_API_KEY
echo
export OPENAI_API_KEY REDBOX_CLOUD=1
./run.sh
unset OPENAI_API_KEY REDBOX_CLOUD
```

Only use an approved account and approved footage. Open an event and use **Describe with**. Confirmation sends three cropped JPEGs, which can include people, plus an observation-only prompt. No reviewer notes or room name are included. The description cannot change the review state. Model descriptions can be wrong. The cloud request uses `store=False`. [OpenAI data controls](https://developers.openai.com/api/docs/guides/your-data) describe separate abuse-monitoring retention. Check eligibility, policies, costs and institutional requirements before enabling. `REDBOX_MODEL` can select another approved image-capable Responses model.

## Verification

```bash
.venv/bin/python -m pip install --only-binary=:all: -r requirements-dev.txt
.venv/bin/playwright install chromium --only-shell
.venv/bin/python -m pytest -q
.venv/bin/python tests/browser.py
```

The browser test uses an isolated instance on port 18768. [Verification notes](VERIFICATION.md) cover the actual tests and limitations. [References](REFERENCES.md) lists the upstream models, licenses, and project documentation. Keep this prototype on loopback. It has no multi-user authentication or durable audit store. No real exam deployment has been validated.
