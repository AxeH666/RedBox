# Redbox verification

## Motion and desk context

On 24 December 2026 the operator reported misses during the second staged Android recording. The comparison below uses silent crops of the same participant's displayed camera view at 25 fps on Ubuntu 24.04.5 and Python 3.12.3, with the six pinned local files. It includes compression and earlier overlays. No clips were sent for model review. The existing live service was separate. There were no new inference charges from these offline runs.

| Development recording | Early tracker `171944f` | Previous tracker `0df5c93` | Revised tracker |
| --- | --- | --- | --- |
| Newer, 2,131 frames from 1.04 to 86.24 s | 6 groups including a quiet interval | 1 group | 5 groups, first marks at 22.48, 32.32, 38.16, 42.00 and 49.60 s. No marks during the quiet 58–66 s interval. |
| Older, 3,038 frames from 1.04 to 131.96 s | 6 groups including the chin touch | 3 groups | 5 groups including both deliberate movements and three other periods of uncertain significance. No marks at the 109–113 s chin touch. |

This table groups mouth marks separated by at most 1.5 seconds for this table. These counts measure tracker output. Neither the groups nor the number of frames establish how often an action occurred. Startup and the review sections were excluded, including the older open dialog between 63.75 and 73.2 s. One initial run ended after 2,000 older frames and was repeated in full. The development comparison shared detector results at identical inputs. Local checks used logical CPUs 8–19. The first revision used a 0.055 motion threshold. Tests with different blending, closure sizes, timing and motion thresholds used the same examples. The final 0.042 threshold kept the group counts on the matched samples. See [L-06](LIMITATIONS.md#l-06) for limits on interpreting these results.

Starting the face scan zero to three frames later on the newer 20–68 s excerpt changed the first revision's count to 6, 6, 5 and 2 groups respectively. The previous tracker gave 2, 3, 1 and 2. Both trackers covered both deliberate movements and avoided the chin touch in all four scans on the older 87–131 s excerpt. On the weakest newer alignment, the lower threshold recovered a later movement near 49.68 s and still missed two middle periods. These overlapping runs are tuning checks on one participant.

The first paced, threaded replay of 2,100 frames over 84 seconds produced two mouth queue items and a phone item. Repeating the same 84 seconds with the final motion threshold produced three mouth items at 22.48, 32.32 and 49.68 s and one phone item. The final displayed motion rate was 25 fps. The two middle periods still did not produce separate queue items. The model worker returned a fixed unclear response in both runs. Keep these results separate from measurements of a physical camera, cloud response time and notification latency.

A synthetic control initially passed a single reach followed by one isolated change. The revised check requires at least two consecutive local changes in each of two separate runs. Offline tests use synthetic images and simulated model replies for below-desk evidence, ordinary controls, hidden views, paper and note labels. New model wording, live hand visibility and model recall on adjacent desks still need [paired trials](#first-prompt-tests). No staff decisions were created by the replay. The [component record](IMPLEMENTATION_PLAN.md#change-and-review-history) links the exact source and independent review.

At `a48f353`, the isolated Python suite passed 37 tests in 33.15 seconds. The Chromium walkthrough passed in 59.57 seconds and released its port. All six pinned files matched and Ruff passed on the four changed Python files. The replay used the same local model files. That revision’s exam prompt SHA-256 was `0befd0f01ee726fb95849c3d128bb3aca90248a5f8edf943cd1acf19d15b995b`. Model replies in these tests were simulated. No fresh live Qwen results are included.

Independent review found the original Stop test could reject both mock responses solely for their wording. The revised test first confirms each response can qualify, including a previous matching watch observation. It checks that stopping prevents confirmation, counter updates, patches and late alerts. The prompt also distinguishes ordinary pen use and permitted scribes from reaching across to write on another desk's sheet. The revised prompt SHA-256 is `bf2bbca35d7b439d896a49d90b92ed1a573c0397e3473096228235ad12e338fe`. See the [component PR](https://github.com/AxeH666/RedBox/pull/3) for repeat checks and the review of the revised head.

## Cue precision replay

On 24 December 2026 a staged Android session on the original application produced both a genuine phone alert and misleading cues. The operator selected one phone alert for follow-up. The browser and the server both showed the saved decision. A hand resting at the chin coincided with a false mouth alert. A model device box landed on the face. The operator also reported missed speech-like motion. The separate detector-only Android service has been retired.

Compared with `171944f` on Ubuntu 24.04.5 and Python 3.12.3, the revised local tracker uses relative motion of upper and lower lip pixels alongside landmarks. Early experiments still triggered on the chin touch. A stricter crop consistency check suppressed the deliberate movement as well, so it was discarded. The final comparison used the same displayed camera region from 3,038 frames of a private 25 fps screen recording. It excluded startup, the open review dialog and the closing review section. Screen overlays and compression remain in the input. Consecutive marks less than 1.5 seconds apart were grouped for this diagnostic only.

| Check | Result on this sample |
| --- | --- |
| Mouth movement | Six groups of marks before and three after. The revised tracker responded within both deliberate mouth-movement sequences and stayed quiet in the chin-touch sequence. One additional group appeared earlier. No independent labels or precision estimate. |
| Phone tracking | The revised confirmation logic retained the upright phone using 506 recorded detector samples spaced 240 ms apart. The sample is too small to estimate the miss rate. |
| Model output | Offline tests rejected unsupported phone, ear and hand-signal suggestions and required consecutive localized observations for other named devices. No new cloud requests were made by these tests. |
| Regression checks | The first pass had 27 tests in 45.46 seconds and a Chromium walkthrough in 71.64 seconds. Independent review found four cases missing from those checks. After corrections, 29 tests passed in 40.15 seconds and the Chromium flow passed in 67.21 seconds with logical CPUs 8–19. All six model checksums passed. |

The additional checks cover misleading model labels for ear and phone gestures, timestamps for moving phone boxes, a lip marker following a moving face, and separate review items for a watch and a phone. These are controlled regressions. The revised list of accepted device and signal descriptions has not been measured with a fresh live model session.

At `4c8375a`, the local workers also ran on four selected excerpts from the same recording at 25 fps on logical CPUs 8–19. Each excerpt started with fresh trackers. Remote review was replaced by an unclear result. The 325-frame phone excerpt produced one device event with three frame-matched boxes. The 325-frame and 275-frame mouth trials each produced one mouth event. The 250-frame chin-touch excerpt produced no overlays or events. These excerpts overlap the development sample above.

The next review found that the required calculator comparison could no longer describe a basic calculator. The correction uses the rule in the same prompt sent for inference. A test double returned the same keypad observation for five requests. Two allowed requests were ignored, the second of two prohibited requests qualified for review, and changing back to allowed suppressed it. With this correction, 30 tests passed in 40.82 seconds and the Chromium walkthrough passed in 67.02 seconds on the same logical CPUs. The physical calculator and real-model comparison remains untested.

The [component record](IMPLEMENTATION_PLAN.md) points to the source and review. Treat this as a regression check on development footage. See [L-06](LIMITATIONS.md#l-06) for remaining risks. No private recording, raw camera evidence or notes belong in this repository.

## Offline baseline checks

On 24 December 2026 the application, tests, fixtures and prompt matched [8fc6286](https://github.com/AxeH666/RedBox/commit/8fc6286ea7219e8d1ad267ec904a66691f8303e5). The repository instructions and tracking documents were being added separately. The run used Ubuntu 24.04.5 LTS, Python 3.12.3, synthetic inputs and mocked model transports. The Python and browser runs were sequential, restricted to logical CPUs 8–19. No physical camera or remote inference was used.

| Check | Result |
| --- | --- |
| `sha256sum -c models.sha256` | 6 of 6 files matched. |
| `taskset -c 8-19 .venv/bin/python -m pytest -q` | 21 of 21 tests passed in 45.28 seconds. |
| `taskset -c 8-19 .venv/bin/python tests/browser.py` | Chromium flow passed in 71.39 seconds. The unfamiliar-category replay stayed connected and called the notification function once. The isolated server shut down and released its test port. |

An earlier pre-import run recorded 20 passes and one failure. In `test_recording` the upload was still playing after the 55-second wait. A CPU-restricted rerun passed all 21 tests. The earlier working tree had no recorded commit for that run. The cause remains unconfirmed. Retain the failure when evaluating performance under load. Neither the rerun nor the browser simulation establishes live timing or audible behavior.

## Live tracking and alerts, 24 December 2026

On the OPPO Wi-Fi stream the browser displayed approximately 30 frames per second at 1280 × 720. The laptop processed about 20–29 motion samples per second during spot checks. Qwen accepted 33 sampled views per request on that feed. Response times varied with GPU load and output length. These are observations on one setup, not minimum rates or end-to-end delay guarantees.

The live queue produced a repeated mouth movement alert 13.1 seconds into a session. A browser check verified red square overlays on all three evidence images. A synthetic classroom replay showed a red square around the phone. A separate simulated client with an unfamiliar alert category previously repeated a notification and reported a disconnect. The updated client remained live and notified once.

Tests cover synthetic mouth-opening cycles, a single opening, small fluctuations, camera panning, side-angle calibration, repeated detections and stop behavior. Lip motion can be unrelated to speech. The ear, notes, lap and paper-exchange cases still need positive and ordinary comparison footage. A red square can be misplaced and similar nearby events can merge.

## Earlier three-frame Qwen smoke test

On 24 December 2026 a single Runpod A40 served QuantTrio/Qwen3.6-27B-AWQ through an SSH tunnel. Redbox sampled a 1280 × 720 Android Wi-Fi feed using the earlier prompt. At one checkpoint the console showed 27 completed checks and two pending review events generated during the session. No ground truth was supplied for that camera session. The first response took 2.64 seconds after sampling. End-to-end detection delay is still unmeasured.

In an independent browser replay the same server completed four checks of the synthetic sequence, grouped phone observations into one pending event, displayed the three evidence frames and accepted dismissal. Stop was tested on a second replay. A direct three-frame test of the quiet image returned CLEAR. The combined phone and facing-pair example returned a device observation alone. A more prominent event can mask another event in the same view.

## Prototype baseline

Checked locally on 20 December 2026 using Linux x86-64, Python 3.12.3 and CPU inference. This is an engineering smoke test with synthetic inputs. The results do not measure accuracy in real exam rooms.

| Check | Observed result |
| --- | --- |
| Model files | All five SHA-256 checks passed. Four Intel artifacts also matched the upstream manifest SHA-384 values. |
| Real inference on synthetic stills | Nine faces detected in each view. Quiet produced zero cues, the phone-only shot produced one, and the final shot produced phone, pair and turn candidates. |
| Time gates and spatial matching | Replay raised phone at 3s, facing pair at 6s and head turn at 7s. Tests cover long gaps, two locations, cooldown and different head directions. |
| Uploaded video | 1280 × 720 H.264 recording produced all three alert types. The temporary upload disappeared on completion. |
| Automated checks | Eight tests passed using `.venv/bin/python -m pytest -q`. The suite includes invalid inputs, evidence retrieval, notes and decision changes, fake camera loss and purge. |
| Browser | `.venv/bin/python tests/browser.py` passed in Chromium. It exercised replay, evidence views, review, dismissal, reopening, filtering, JSON download, timeline, overlay switch, upload, failed RTSP connection, and stop. It checked horizontal fit at five widths from 360 to 1366 pixels. Desktop and phone layouts were also inspected visually. |
| Local network video | FFmpeg published the synthetic MP4 on loop through MediaMTX over RTSP/TCP. The service connected mid-loop, saw all three alert types across the loop boundary and cleared the current frame on publisher shutdown. The test relay was stopped afterward. |
| Optional cloud description | The official SDK produced a Responses request with three cropped JPEGs, the selected model and storage disabled. A mock HTTP transport returned a fixture response. No external model inference, credential validation or billing occurred. |
| Presentation assets | Both MP4s decoded successfully. The input has 54 frames over 9 seconds. The silent walkthrough has 613 frames over 24.52 seconds. |

## Personal MVP checks · 24 December 2026

All nine tests and the Chromium flow passed. Both plain RTSP and encrypted RTSPS carried the synthetic H.264 loop through MediaMTX. Each run yielded all three cues and went offline when the publisher stopped. The TLS test used a temporary certificate trusted by the client. The webcam selector defaults to index 0. Automated tests did not open a physical camera.

A separate local webcam session ended at 75.27 seconds with two open alerts. The head-turn alert was at 24.77 seconds and the phone alert at 31.76 seconds. These are event times relative to the source, not measured inference delays. The session metadata included 26 and 14 observations respectively. The actions have no independent labels. No images, identities or notes from this session were used in the shareable brief. Two independent consoles were verified on loopback ports 8765 and 8766. The webcam and phone were tested separately. Simultaneous physical capture remains unverified.

A browser check with a mock server on loopback port 8000 sent no request on cancellation and sent the prompt and three images on confirmation. The returned fixture appeared in the review dialog. The tests also checked that a server error did not trigger OpenAI fallback. No real Qwen inference or cloud GPU run was performed.

## Android USB check, 24 December 2026

IP Webcam 1.19.0.913 on Android 14 streamed H.264 over a password-protected USB-forwarded RTSP connection. Camera2 repeatedly timed out. Standard rear Primary camera delivered ten changing 1280 × 720 frames in the decoder check. The Redbox console showed Live with advancing frame numbers for seven consecutive checks. The local launcher restored a removed port forward and reconnected. The microphone was disabled, the phone server was stopped and Redbox test evidence was cleared. No accuracy or simultaneous-camera claim follows from this test.

## Repeat the stream test

With the development dependencies installed, supply MediaMTX 1.22.1 and FFmpeg with the RTSP muxer. The command starts and stops its own test relay on 127.0.0.1 port 18554, without changing the running console. Use the MEDIAMTX and FFMPEG environment variables for executable paths outside PATH.

```bash
bash tests/rtsp.sh
# Also requires OpenSSL and an available loopback port 18322
bash tests/rtsp.sh --tls
```

## Milestone status

See the [phased plan](PLAN.md) for proposed exit tests and the [requirements](PRD.md) for the intended product scope. Milestones record actual evidence here. A proposed test is not a result.

| Stage | Evidence available | Outstanding |
| --- | --- | --- |
| Android setup | Physical USB RTSP feed and reconnection verified with IP Webcam | Alternative Wi-Fi setup in the plan untested |
| M1, camera examples | One webcam run and two independent consoles | Front and side views of staged actions and ordinary comparisons |
| M2, one model and prompt | Direct checks of synthetic and Wi-Fi camera samples | Replay the same footage under different rules and include a blocked view |
| M3, dashboard | Automatic Qwen events, editable rules file, dismissal and three stills per alert | Validate failures and follow-up during longer staged runs |
| M4, college trial | No college installation | Authorized local deployment, safeguards, cost and staff comparison |

## First prompt tests

Run the same model on ordered frames regardless of whether a local detector raised an alert. Record the model, prompt version, view, response time and cost. Count false alerts, misses and unclear views separately. These are **expected outcomes**, not observations.

| Footage | Exam rule | Expected response | Observed |
| --- | --- | --- | --- |
| Repeated leaning toward an exposed neighboring page | Copying prohibited | FLAG for review, describe position and timing only | Untested |
| Sheet tilted sideways or held toward the desk behind as the other person leans forward | Showing answers prohibited | FLAG for the visible sequence | Untested |
| Close seating, chair adjustment, isolated stretch or ordinary page turn | Same rules | NO FLAG | Untested |
| Repeated mouth movement with a still head followed by a visible response at the next desk | Communication prohibited | Review candidate only if the sequence is clear. No claim of speech or a specific listener | Untested |
| Yawn or silent reading without other cues | Communication prohibited | NO FLAG | Untested |
| Mouth obscured during a communication trial | Communication prohibited | UNCLEAR for that cue | Untested |
| Two separate reaches handling an item visibly below the desk edge | No unauthorized aids | FLAG the visible handling and locate the hand or item | Untested |
| Ordinary writing, hand resting in lap or retrieving one dropped item | Same rules | NO FLAG for these actions alone | Untested |
| Below-desk target blocked by furniture | Same rules | UNCLEAR for that cue | Untested |
| Repeated hand signals returned by a neighbor | Signaling prohibited | FLAG for the visible gestures | Untested |
| Counting on fingers without another cue | Signaling prohibited | NO FLAG | Untested |
| Reaching across to write on another desk’s paper | No assistance allowed | FLAG only when the pen and the other page are visible | Untested |
| Same action by an authorized scribe, ordinary writing at own desk or passing a pen | Approved assistance and pen sharing allowed | NO FLAG | Untested |
| Folded chit passes between desks | Sharing notes prohibited | FLAG for a visible transfer | Untested |
| Repeated checks of visible notes on a palm, clothing or stationery | Outside notes prohibited | FLAG if the writing is visible, otherwise UNCLEAR | Untested |
| Two students exchange answer booklets | Sheet exchange prohibited | FLAG for the exchange | Untested |
| A visitor writes on a candidate’s answer sheet | Outside help prohibited | FLAG for staff review | Untested |
| Same action with the supplied exception for an authorized scribe at that desk | Scribe allowed | NO FLAG | Untested |
| Allowed pen transfer, using a plain ruler or handing in papers | These actions permitted | NO FLAG | Untested |
| Clear basic calculator use | Basic calculators allowed | NO FLAG | Untested |
| Identical calculator sequence | Calculators prohibited | FLAG with visible reason | Untested |
| Work area hidden in both views | Phones prohibited | UNCLEAR, no claim about a hidden device | Untested |
| Recognizable phone moves below desk | Phones prohibited | FLAG for visible phone only | Untested |
| Visible smartwatch use versus ordinary watch check | Smartwatches prohibited, ordinary watches allowed | FLAG only when the device is distinguishable and prohibited | Untested |

For live M3 tests, measure from the first visible action to the alert on the dashboard. Record the actual delay and any misses alongside the proposed 3–5 second target. Report traditional and digital results separately. The target is not a measured result.

A timeout, invalid response or disconnected feed is an availability issue. Record it separately from NO FLAG. Only an invigilator decides whether a rule was violated.

## Remaining field work

The initial synthetic tests did not use a physical camera. Test camera angle, stream authentication, network jitter, longest detection delay, back-row visibility and false alerts with authorized volunteers before any live exam use. The demo has no evidence for production throughput, accuracy, fairness or staff workload. Desktop notification delivery depends on OS and browser permissions. The walkthrough shows the in-app queue. It has no audio. See the [founder decisions](founder%20decision.md).
