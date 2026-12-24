# RedBox implementation record

**Personal MVP · 24 December 2026.** Live review has been demonstrated. M1–M4 remain open. The next practical step is to stage the same sheet-showing action and ordinary page turn from two angles, then compare the model's responses. See [FW-01 and FW-02](Future%20Work.md).

Use [PLAN.md](PLAN.md) for the sequence and exit criteria. This file records work and review status. The [milestone table](VERIFICATION.md#milestone-status) owns measured progress.

| Component | Current evidence | Remaining work |
| --- | --- | --- |
| Capture and local baseline | [USB and Wi-Fi observations](VERIFICATION.md) with IP Webcam, separate webcam test and synthetic replay | M1 paired examples and visibility checks (FW-01). Alternative app unverified (FW-04). |
| Live model and tracking | [Qwen smoke tests](VERIFICATION.md#earlier-three-frame-qwen-smoke-test) and [motion checks](VERIFICATION.md#live-tracking-and-alerts-24-december-2026) | M2 controlled comparisons, missed secondary cues and rule changes (FW-02). |
| Dashboard and review | Three evidence images, approximate overlays and dismissal demonstrated. Browser replay checks the unfamiliar-category regression. | M3 extended live decisions, action-to-alert timing, sound and recovery (FW-03). Replay under controlled load after the earlier timeout (FW-07). |
| Institutional deployment | Personal demo only. No partner installation. | M4 awaits an authorized partner and safeguards (FW-05). Distribution review is deferred (FW-06). |

## Change and review history

| Date | Component and source | Checks and disposition |
| --- | --- | --- |
| 2026-12-24 | Initial public baseline at [8fc6286](https://github.com/AxeH666/RedBox/commit/8fc6286ea7219e8d1ad267ec904a66691f8303e5) | [Offline checks](VERIFICATION.md#offline-baseline-checks) cover this application revision. Earlier camera reports retain their original scope. No independent PR verdict recorded for the initial import. |
| 2026-12-24 | Repository workflow and records, branch `docs/redbox-repository-rules` | Documentation and ignore rules only. See the [workflow PR](https://github.com/AxeH666/RedBox/pulls?q=is%3Apr+head%3Adocs%2Fredbox-repository-rules) for the final reviewed commit, findings, checks and merge status. |
| 2026-12-24 | M2–M3 · [live cue precision](https://github.com/AxeH666/RedBox/pulls?q=is%3Apr+head%3Afix%2Flive-cue-precision) | One Android console, paired lip motion, confirmed phone boxes and stricter model cues. See [replay checks](VERIFICATION.md#cue-precision-replay), L-06 and FW-08. The PR records independent review and merge status. |
| 2026-12-24 | M2–M3 · [motion and desk context](https://github.com/AxeH666/RedBox/pulls?q=is%3Apr+head%3Afix%2Flive-motion-recall) | Partial lip closures, per-track pitch, hand-region evidence and visible paper interactions. See [matched replay](VERIFICATION.md#motion-and-desk-context), [public implementations](REFERENCES.md#comparing-public-implementations), L-06 and FW-08. See the PR for reviewed revisions and verdicts. |

For each subsequent component, add the affected milestone, source or PR, test evidence, limitations and review record. Keep the final SHA and independent verdict in the PR so recording the verdict does not change the reviewed source. Preserve failed attempts and unresolved blockers.
