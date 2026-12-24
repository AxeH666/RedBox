# RedBox documentation map

Start with the [operating guide](../README.md) to run the demo or the [repository instructions](../AGENTS.md) to change it. For the next task, check the [implementation record](../IMPLEMENTATION_PLAN.md).

| If the question is… | Read or update |
| --- | --- |
| What must the demo prove? | [PRD](../PRD.md) for observable cues, human review and acceptance tests |
| What did the founder decide? | [Founder decisions](../founder%20decision.md) for product choices, proposed pilot defaults and dated changes |
| What comes next? | [Phased plan](../PLAN.md) for Android setup, M1–M4 prerequisites and exit criteria |
| Which rules are active? | [Exam prompt](../exam_rules.txt) for the live model, [motion.py](../motion.py) for local tracking and [live.py](../live.py) for model input and response handling |
| How do I start and stop it? | [README](../README.md) for current commands, operating limits and session cleanup |
| What is implemented and reviewed? | [Implementation record](../IMPLEMENTATION_PLAN.md) for components, PRs, source revisions, checks and review links |
| What happened in testing? | [Verification](../VERIFICATION.md) for dated observations, unsuccessful attempts, controls, measurements and milestone results |
| What still limits the demo? | [Limitations](../LIMITATIONS.md) for observed behavior, impact, uncertainty and why other work can continue |
| What still needs doing? | [Future work](../Future%20Work.md) for IDs, affected requirements, status and prerequisites |
| Which decisions are missing? | [Owner inputs](../pending_answers.md) for questions, safe parallel work, answers and dates |
| Which dependencies and assets are used? | [References](../REFERENCES.md), [licenses](../licenses/) and [model checksums](../models.sha256) |

The PRD describes review outcomes in plain language. In the live protocol a valid category and box create a review candidate, `CLEAR` means no model flag and `UNCLEAR` means the view prevented assessment. A timeout or rejected reply indicates lost model coverage. Keep local motion cues distinct from model output.

Record a result once and link to it. Preserve older observations when a later run differs. Keep stable IDs after resolution and add the date, PR and evidence. For a new decision, record who answered and when. Keep proposals separate from approvals and never record access secrets.

The Markdown files govern the project. Files in [output](../output/) are dated exports. Refresh affected exports when preparing a new handout. Private evidence and session exports stay outside the public record.
