# Change History of the Vision

Changes to [vision.md](vision.md), newest first. Before draft 7, changes were not recorded here.

## Version 1.1 – 24 Nov 2026

| No. | Where | Change | Reason |
| --- | --- | --- | --- |
| 1 | Section 17, C2 | OpenRouter is no longer the first model provider; the coding agents are Claude Code and Codex with the owner's subscriptions. | Decision of the owner, 24 Nov 2026; ADR-0007; RC-001. |

## Version 1.0 – 24 Nov 2026

No change of content against draft 9. The owner declares this draft version 1.0.

## Draft 9 – 24 Nov 2026

| No. | Where | Change | Reason |
| --- | --- | --- | --- |
| 1 | Section 11, MVP and stage A | The coding agent of the MVP is no longer named. One agent is supported first; which one is an architecture decision. OpenCode is the candidate of the course. | The course prescribes no tool (answer of the instructor, 23 Nov 2026). Which agent is used is a "how" and does not belong in vision and requirements. |
| 2 | Section 17, C2 | The consequence names the choice of the agent as an architecture decision. | As no. 1. |
| 3 | Section 18 | The question whether the platform can enforce the security requirements is answered and removed. New: which coding agent is supported first. | Experiment E1, part 1, see `docs/05-evaluation/experiments/E1-results-part-1.md`. |

## Draft 8 – 23 Nov 2026

| No. | Where | Change | Reason |
| --- | --- | --- | --- |
| 1 | Section 17, C1 | A sign-in for invited users satisfies the public address; the evaluators of the course receive access. | Answer of the instructor, 23 Nov 2026. |
| 2 | Section 17, C2 | Other agents, models and providers are allowed. A coding agent may run unattended outside a codespace. | Answer of the instructor, 23 Nov 2026. |
| 3 | Section 17, C3 | A key appears in no file, no prompt, no commit and no log and is kept only as a secret of the platform that needs it. The restriction to a Codespaces secret is dropped. | Answer of the instructor, 23 Nov 2026. |
| 4 | Section 17, C9 | The key of the course is capped; model use through other keys is allowed; model, token usage and cost are documented from actual usage. Consequence: cost recorded per key. | Answer of the instructor, 23 Nov 2026. |
| 5 | Section 18 | The questions about the hosted operating mode and about where the coding agent may run are removed. New: whether the platform can enforce the security requirements. | Answer of the instructor, 23 Nov 2026. |

## Draft 7 – 23 Nov 2026

| No. | Where | Change | Reason |
| --- | --- | --- | --- |
| 1 | Whole file | Translated from German to English. No change of content. | All other documents of the repository are in English. |
| 2 | Header | Changes are recorded in this file, not under `docs/03-architecture/adr/`. | A change of the vision is not an architecture decision. |
| 3 | Section 2 | The sentence on dashboard, command line and agent interface has the identifier R6. | Binding statements need an identifier so that requirements can refer to them. |
| 4 | Section 3 | The five fixed rules have the identifiers R1 to R5. | As no. 3. |
| 5 | Section 7 | "One core, two operating modes" is R7; the confidentiality level per project is R8. | As no. 3. |
| 6 | Section 9 | The stop conditions are a table with H1 to H8. New: H9, an agent run that does not finish or whose end cannot be confirmed. | As no. 3. H9 existed in the requirements (FR-066) but not in the vision. |
| 7 | Section 9 | "What the factory never does" is a table with X1 to X7. | As no. 3. |
| 8 | Section 9 | Independence of verification: a second limit and what "verified" means in the MVP. | Threat model in `docs/02-requirements/05-security.md`. |
| 9 | Sections 1, 11, P1 | The operational state holds runs in progress, not work orders. The work order is a record in the project repository. | DR-024. |
| 10 | P2 | Only the current status of a run is operational. The status of a task is derived. The operational state may hold derived statuses, never as a truth of its own. | DR-027, DR-043. |
| 11 | P9 | "Nothing is only decoration" replaced by "no representation shows anything other than the actual state". | FR-161, QR-024. |
| 12 | G5, J9, section 10 | Change impact has three states: affected, not affected, unknown. | FR-122. |
| 13 | Section 11, stage A | The chain starts with frame, requirement, task and acceptance test before the approval. A test adapter is named. | FR-030, IR-004. |
| 14 | Section 11, stage A | Done-criterion: complete run with the test adapter every time; two executions with OpenCode, at least one up to the merge. | QR-003. |
| 15 | Section 11 | Done-criterion 4: "passed test" becomes "valid, passed verification record". | Overview of the requirements, section "Verification". |
| 16 | Section 11 | An addition to the MVP is recorded as a change with its effects; something is dropped only if the scope would otherwise be exceeded. | Process rule moved from CR-022. |
| 17 | Section 11 | "A calm, dark design" becomes "a dark, readable design". | QR-024. |
| 18 | Section 17 | C1, C2, C3, C4 and C5 reworded; C7, C8 and C9 added; note on the check. | Check against the pages of the course, `docs/00-research/course-assignment.md`. |
| 19 | Section 18 | "Alone or in a team" is answered and removed. New: who in the team may approve; where the coding agent may run. | As no. 18; experiment E1. |
| 20 | Section 19 | Requirements may also refer to R, H and X. Derived requirements name what they are derived from. A non-goal or X statement is a valid source. | Overview of the requirements, rules 1 and 2. |