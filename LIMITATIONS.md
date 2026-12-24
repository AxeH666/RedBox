# RedBox limitations

These observations bound what the personal demo can show. Keep the original result, impact and open questions when adding a correction. Resolve each entry with dated evidence and link the corresponding [future work](Future%20Work.md).

## L-01

**One visible event can obscure another (M1–M2).** In the [earlier three-frame check](VERIFICATION.md#earlier-three-frame-qwen-smoke-test), Qwen reported the device alone in a synthetic scene with a phone and a facing pair. The relative effects of sampling, prompt and model are unknown. Current support for up to three events does not establish recall. Replay multi-cue scenes with each action in isolation, then together, alongside ordinary comparisons (FW-01 and FW-02). The dashboard can still be demonstrated on observed events.

## L-02

**Timing and visibility (M1–M3).** The [Wi-Fi spot checks](VERIFICATION.md#live-tracking-and-alerts-24-december-2026) found roughly 30 incoming frames and 20–29 motion samples per second. A mouth-motion event appeared 13.1 seconds into one session. Its onset time was unrecorded. Neither value measures action-to-alert delay. Occlusion, pose and desk distance can hide cues. Nearby events may merge and red squares may be misplaced. Test both angles, time from visible onset and retain misses, blocked views and false alerts (FW-01 through FW-03). Continue supervised rehearsal without latency or accuracy claims.

## L-03

**Notification regression (M3).** An unfamiliar alert category previously caused a simulated client to report a disconnect and repeat notifications. The [corrected replay](VERIFICATION.md#live-tracking-and-alerts-24-december-2026) stayed live and notified once. [The browser regression test](tests/browser.py) checks one notification call and the displayed connection state. It cannot confirm speaker behavior or diagnose every network failure. Keep the replay and verify real disconnect, recovery and sound behavior in FW-03. Local review can continue with sound disabled.

## L-04

**Camera compatibility (Android setup and M4).** In the [USB test](VERIFICATION.md#android-usb-check-24-december-2026), Camera2 repeatedly timed out. The standard Primary camera delivered ten changing frames and the console advanced over seven checks. The cause of the Camera2 failures remains unknown. Use the verified mode for rehearsal. Test the alternative app separately (FW-04). Institutional camera compatibility and performance remain unverified until FW-05.

## L-05

**Recording timeout (M3).** One [earlier offline run](VERIFICATION.md#offline-baseline-checks) failed to finish the uploaded replay within the test window. Later runs passed with restricted CPU affinity. The original run did not isolate the cause. Continue synthetic rehearsal and keep the existing timeout. Reproduce with controlled load before making performance claims (FW-07).

## L-06

**Ambiguous motion and objects (M2–M3).** The [staged test and replay](VERIFICATION.md#cue-precision-replay) exposed both false alerts and missed movements. Relative lip motion reduces crop jitter on this example. Oblique views, blocked lips, chewing and small movements remain ambiguous. Confirming phones across frames and other device categories across model checks can miss brief events. The limited device and finger descriptions reject some valid paraphrases. The model can also repeat a wrong observation. Keep the demo supervised and use FW-08 to measure the tradeoff on fresh footage before setting accuracy expectations.

The [follow-up replay](VERIFICATION.md#motion-and-desk-context) recovered more oblique mouth movements while also marking extra periods of uncertain significance. Motion in a hand-sized region cannot identify an object, and a blocked lap can defeat the check. A moving crop, changing light, poorly estimated pose or an unrecognized description can still cause errors. The wider window can space the same number of views farther apart. Continue supervised rehearsal because evidence remains available for a human decision. Keep physical desk trials and independent false-alert measurement open under FW-02 and FW-08.
