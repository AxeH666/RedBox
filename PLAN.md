# Redbox phased delivery plan

Start with the Android phone and laptop webcam. Prove that one vision model can apply a single editable exam prompt to real camera frames. Then connect its flags to the review dashboard.

## Step 1. Prepare the Android camera

**Gather the equipment.** Use an old Android phone, a stable mount, the laptop, private Wi-Fi, blank sheets, a pen, a basic calculator and a second phone as a prop. Use consenting adults and keep unrelated people and personal documents out of frame.

### Install and configure

1. **Check compatibility.** Find the Android version under Settings → About phone. The [F-Droid listing](https://f-droid.org/packages/com.github.digitallyrefined.androidipcamera/) specifies Android 7 or newer. If the phone is incompatible, continue with the webcam while you arrange another device.
2. **Install Android IP Camera.** Use F-Droid or the [developer’s releases](https://github.com/DigitallyRefined/android-ip-camera/releases). Allow camera access, deny microphone access and disable public remote access. Set a unique password and keep authentication and TLS enabled.
3. **Position the phone.** Connect both devices to the same private Wi-Fi. Place the rear camera sideways in landscape, looking across the desks. Start with 720p H.264. Check that hands, paper and the desk edge are visible.
4. **Start streaming.** In [the app’s RTSP settings](https://github.com/DigitallyRefined/android-ip-camera#-rtsp-stream), choose Settings → RTSP / ONVIF → Enable RTSP. Start the server. Keep the main stream address private. The usual format is rtsps://USER:PASSWORD@PHONE_IP:8554/live.

### Open the feed in Redbox

Open [the local console](http://127.0.0.1:8765). If it is stopped, run `cd ~/redbox` and then `./run.sh`. Choose Connect source → Android or CCTV. Paste the complete address in the masked field and start monitoring.

**If the certificate is self-signed,** use a verified public PEM certificate for the phone address or its issuing CA. See the [app’s certificate guide](https://github.com/DigitallyRefined/android-ip-camera#-httpstls-certificates). Save any needed results before restarting Redbox. Replace the example path and launch from the project directory with `REDBOX_CAMERA_CA=/path/to/camera.pem ./run.sh`.

**Ready for M1** when the console says Live and shows fresh motion as you wave a hand. If it fails, check the phone server, Wi-Fi isolation, address, port, credentials and certificate. Keep credentials out of screenshots and test notes.

## M1. Capture the same actions from two angles

**Goal.** Test traditional cheating and device use from the front and side. Record what each camera can see, independently of any alert.

1. **Check the webcam.** Select Local webcam, index 0. Use the same console for both views. Stop one source before switching to the other.
2. **Compare views.** With consenting adults, try side-by-side and front-to-back seating. Repeat the same sequence for each view and wave once to mark each start. Keep microphones off.
3. **Collect examples.** Save approved sequences and note the action times. Use a separate capture tool if needed. Redbox currently keeps three stills per alert.

| Action to stage | Ordinary comparison |
| --- | --- |
| Lean toward a neighbor’s page twice. | Look at a clock or stretch. |
| Tilt a sheet sideways, then backward as the rear person leans forward. | Turn a page or adjust a chair. Repeat with the same close seating and no page movement. |
| Whisper facing forward while a neighbor visibly responds. | Read silently or yawn. Repeat with the mouth hidden. Video alone cannot confirm speech. |
| Exchange finger signals or a chit. | Count on fingers or lend an allowed pen. |
| Consult a note on a palm or ruler. | Check a plain ruler or wipe a hand. |
| Swap booklets or write on another person’s page. | Hand in a booklet or receive approved help. |
| Briefly show a phone below the desk or use a smartwatch. | Retrieve a pen or check an ordinary watch. |

**Done when** both views have examples and a list of blind spots. Stop capture and the phone server. Closing the browser alone leaves capture running.

## M2. Test one vision model and one prompt

1. **Choose one model** that accepts ordered images. Use an approved API or your cloud GPU with staged footage cleared for that host.
2. **Run the PRD prompt** on every sequence, including ordinary actions and scenes that triggered no local alert. Check each explanation against the visible frames.
3. **Change one rule.** Replay the same calculator sequence with use allowed, then banned. Expect NO FLAG, then FLAG. A fully blocked view should return UNCLEAR.

**Done when** fresh traditional and digital examples produce useful explanations and the rule change works. Log misses and false alerts for each case.

## M3. Put live alerts in one dashboard

**Goal.** Show the full experience from a live camera to a human decision. Start with the clearer M1 view, then switch to the other camera using the same dashboard.

1. **Connect the live feed.** Send short, ordered frame sequences to the chosen model at regular intervals. Start with the M2 prompt and make its exam rules editable before the session. Show the active rules and whether the model is responding.
2. **Route results.** A FLAG opens a review item with the relevant rule, camera, time, location, explanation and frames. Combine repeats. NO FLAG leaves the queue unchanged. UNCLEAR shows a visibility issue. A timeout or malformed reply shows a processing error.
3. **Rehearse live.** Stage a sheet shown backward, an ordinary page turn and a visible phone. Check alert timing and evidence. Dismiss a false alert if one occurs and mark an event for follow-up. Disconnect the feed and check that stale frames generate no alerts.

**Done when** staff can inspect and resolve live alerts and recognize lost coverage. Measure time from visible action to notification. The proposed 3–5 second target is unverified.

## M4. Test an existing college camera

**Dependency.** This phase starts when a college authorizes a staged trial. Until then, use the Android stream to rehearse the connection and keep the demo labeled as a personal MVP.

1. **Connect one authorized feed.** Ask IT for a read-only RTSP or RTSPS stream from a compatible camera or recorder. Leave existing recording intact. If only exports are available, demonstrate offline review and disclose the delay.
2. **Move inference on site.** Run one open-weight vision model on local hardware. Repeat the same tests without internet access. Agree on permitted aids, accommodations, staff access, retention, deletion and a way to correct mistakes.
3. **Compare with ordinary supervision.** Stage similar sessions with and without Redbox. Check visibility at the farthest desk, how quickly staff notice events and how much time they spend reviewing alerts.

**Done when** staff can decide whether a limited pilot is worthwhile from documented results, costs and blind spots. Stop if evidence is exposed, coverage is inadequate or alerts interfere with supervision.

### Keep one simple test log

For each attempt, record the view, action, rule, expected result, actual response, delay and reviewer decision. Count missed visible events, false alerts and unclear views separately. Track cost per hour. Add a specialized detector only if these measurements reveal a specific problem the simpler approach cannot resolve.
