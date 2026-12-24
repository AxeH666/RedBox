# Redbox founder decisions

## Objective and end goal

Redbox helps exam authorities detect and review **possible malpractice in any form**. A single person can trigger an alert. Relevant cases include prohibited aids, copying, sharing answers, unauthorized communication and breaches of exam procedures. A camera can only flag what the view supports. Staff handle unseen conduct and check permissions, exceptions and context.

AI flags an event and notifies the designated invigilator. The invigilator examines evidence and dismisses ordinary behavior or requests a check. Only authorized staff decide whether malpractice occurred. No automated penalties or judgments about intent.

## MVP decision

Use **one vision model, one editable prompt and one dashboard**. Send consecutive frames directly to the model. Put the exam rules, including allowed aids and exceptions, in the [starter prompt](PRD.md#one-editable-prompt). An individual event can trigger a review. The same model can also flag actions involving several desks.

For the demo, choose one approved API or an open-weight model on our cloud GPU. Prefer an open-weight model on our own hardware for production. The demo uses Qwen3.6-27B-AWQ on one A40. Slow single-frame sampling missed brief lip motion. The laptop now checks lip and head movement and phone position while Qwen reviews the wider scene.

## Current personal MVP

We have a webcam, an old Android phone and no college partner yet. Begin with the [Android setup and phased plan](PLAN.md). The current local detectors and optional manual descriptions provide a baseline. Direct model review is running on sampled Android frames. Performance across the staged scenarios still needs measurement.

Give traditional and digital malpractice equal weight. Include peeking, showing answers to the side or rear, body movement, possible whispering, hand signals, chits, concealed notes, exchanged sheets, unauthorized help and device use. Compare each with ordinary behavior. A single posture change or lip movement is insufficient. Repeated mouth movement is reviewable in a solo test. Use the [verification record](VERIFICATION.md#first-prompt-tests) to separate missed events, false alerts and unclear views.

## Before a real exam

| Decision | Proposed pilot default | Founder answer and owner |
| --- | --- | --- |
| Who is the first partner and what problem are we measuring? | One named college, one room, one staffed review station. Measure time to notice a visible cue and workload per invigilator. | |
| Who may participate? | Begin with informed adult volunteers in staged sessions. Obtain institution approval, establish the lawful basis, agree notice, alternatives and accommodations with the college before collecting student footage. | |
| Which events matter? | Match visible actions to exam rules. Agree on devices, materials, movement, timing and accommodations. | Founder set the broad malpractice scope. Pilot-specific rules remain open. |
| How should staff handle alerts? | An invigilator verifies context independently. A second staff member checks any proposed escalation. No penalties from a Redbox alert. Provide a correction and appeal route. | |
| What can leave the room? | Keep cloud review off for student footage until written approval covers the provider, data transfers, retention and billing. Confirm whether even cropped faces may leave campus. | |
| Who can see evidence, and for how long? | Use a supervised local workstation. Clear at session end. Avoid names in notes. Decide access controls, encryption, audit, permitted exports, deletion deadlines and incident response before any shared deployment. | |
| What coverage does the room allow? | Get a camera position diagram, example frame, stream protocol, resolution, seat count and an IT contact. Test front-facing views at the farthest desk. If details are too small, change coverage before reducing thresholds. | |
| How will staff receive alerts? | One staffed monitor with sound and optional desktop notifications. Decide the escalation contact, response target and backup if the feed drops. No external messages are sent. | |

## Validation and commercial decisions

| Question | How to decide | Founder answer and owner |
| --- | --- | --- |
| What miss rate and alert burden can staff accept? | Pre-register a target for each cue, false alerts per camera-hour, alert delay and total review minutes per exam. Include a stop criterion if any group or seating area is poorly served. | |
| What should we use for ground truth? | Two independent reviewers label observable actions and uncertain cases. Include benign movements, accessibility needs, low light, occlusions, approved devices and ordinary writing. Keep a separate room and session for final evaluation. | |
| Which deployment is viable? | Compare college-owned PCs and an on-premise server. Benchmark feeds per machine, latency and stalled feeds. Set a per-room cost ceiling and a separate cloud budget if enabled. | |
| Can we distribute the product commercially? | Have counsel and procurement verify licenses for code, weights, training data, codecs, provider terms and geographic requirements. Record versions and notices in the release package. | |
| What evidence would earn a paid rollout? | Review false alarms, missed cues, staff acceptance and time saved against ordinary supervision. A synthetic demo is insufficient for an accuracy claim. | |

## Decision record

| Date | Decision | Owner | Evidence or rationale | Revisit date |
| --- | --- | --- | --- | --- |
| 2026-12-24 | Build the personal demo first. | Founder | A working demonstration is needed before approaching a college. | After the first repeatable live demo |
| 2026-12-24 | Use the laptop webcam or an old Android. | Founder | No dedicated CCTV available. | After testing both views |
| 2026-12-24 | Prefer local inference on our own hardware for production. Use one approved API or a model on our cloud GPU for the demo. | Founder | Test the concept before committing to hardware. | After measuring the local baseline |
| 2026-12-24 | Cover all forms of exam malpractice, including individual conduct and procedural violations. | Founder | Interaction between people is one scenario, never a prerequisite. | When defining each exam’s rules |
| 2026-12-24 | AI alerts staff. Staff dismiss, investigate or escalate. | Founder | Ordinary behavior must be easy to clear. | After testing the review workflow |
| 2026-12-24 | Prioritize peeking, showing sheets to the side or rear, leaning across desks and discreet phone use for the demo. | Founder | Demonstrate significant cases at home using two angles. | After M1 coverage checks |
| 2026-12-24 | Use one vision model, one editable prompt and one review dashboard. | Founder | Test rule changes directly on the same frames before considering additional detectors. | After the M2 and M3 results |
