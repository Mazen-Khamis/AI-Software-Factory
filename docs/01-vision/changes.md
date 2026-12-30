# Change History of the Vision

Changes to [vision.md](vision.md), newest first. Before draft 7, changes were not recorded here.

## Version 1.4 – SYNAPT: workspace, managers, registry, graphs – 30 Dec 2026

Decided by the owner on 30 Dec 2026 after using the first screens of the new frontend and the concept SYNAPT V7 (PR #216, ADR-0028).

- Product name SYNAPT; the repository keeps its name for now (section 18).
- Section 2: workspace and project levels of the command center, Factory Core as a project, settings that show every connection.
- Section 3: a General Manager for the workspace and an Operations Manager per project as partners in conversation; R1 allows adjusting agents and skills through approved revisions; new rule R9: a manager's answer is not a source of state, and a conversation never approves by itself.
- Section 4: the engineering network from top to bottom, zoomable and focusable; the memory as a graph with provenance.
- Section 5: an identity of its own, dark and light; function before polish; the concept is not a template.
- Section 8: J1 starts with the General Manager and creates the repository on GitHub.
- Section 9: three classes of action from one catalog; the two managers in the table of roles.
- Section 11: the command center of the MVP follows section 2; new stage C.2 part 3 SYNAPT before C.3; "not in the MVP" narrowed (the managers and the agent team graph are in, learning stays out).
- Section 16: N6 narrowed to free conversation among agents and self-changing agents.
- Section 18: open questions on the name of the repository, the symbol and the managers' provider.

Requirements follow with RC-025; ADR-0025 to ADR-0027 are decided with it.

## Version 1.3 – C.2 is the user experience, hosting moves to C.3 (RC-021) – 26 Dec 2026

Approved by the owner, Mazen Khamis, with RC-021, 26 Dec 2026.

| No. | Where | Change | Reason |
| --- | --- | --- | --- |
| 1 | Section 11, stages, row C.2 | C.2 becomes "Command center, usable": the local command center works for the owner without help (a plan carries on by itself inside the session, status and next step from the records, approve and merge in one place, a reason for every stop, the load time measured, the shipped files delivered by one command). Done when the owner takes a plan of two tasks from an intent to two merges in the browser without typing a command after the start of the server (VR-023). | VR-022 showed that C.1 works but is not yet usable without the terminal (defects B1, B2; findings W1 to W18). Usability comes before hosting. |
| 2 | Section 11, stages, new row C.3 | "Command center, hosted": the former content of C.2, unchanged. | RC-021. |
| 3 | Section 11, table "In the MVP", row "Operating mode" | "Local first (C.1, C.2), with a public read-only view; hosted for invited users with open projects (C.3)." | RC-021. |
| 4 | Section 17, C1, consequence | "hosted operating mode in C.3". | RC-021. |

## Version 1.2 – stage C split (RC-018) – 20 Dec 2026

Approved by the owner, Mazen Khamis, with RC-018 and ADR-0022, 20 Dec 2026.

| No. | Where | Change | Reason |
| --- | --- | --- | --- |
| 1 | Section 11, stages, row B | The content names what stage B built: Analyst, Planner, Test Designer, Reviewer and Security Engineer; the three approvals; plans with graded approvals; a General Manager. The Architect is selected for a plan but not executed. The change impact preview moves to stage D. | Stage B as released in v0.3.0. |
| 2 | Section 11, stages, row C | Split into C.1, local: the command center is the owner's working surface (four flows in the browser, the core in the background of the local server, signing once a day at the start of the server, a public read-only view of an open project); and C.2, hosted, with sign-in for invited users. | RC-018, ADR-0022. |
| 3 | Section 11, stages, row D | Gains the change impact preview (J9) in a first version. | Moved from row B. |
| 4 | Section 11, table "In the MVP", row "Operating mode" | "Local first (C.1), with a public read-only view; hosted for invited users with open projects (C.2)." | RC-018. |
| 5 | Section 17, C1, consequence | "Met in C.1 by the public read-only view; hosted operating mode in C.2." | RC-018. |

The MVP's own "done when" stays unchanged.

## Correction attempts of a plan (RC-015) – 14 Dec 2026

Decided by the owner at the acceptance of RC-015 and ADR-0019, 14 Dec 2026. The version of the vision stays 1.1.

| No. | Where | Change | Reason |
| --- | --- | --- | --- |
| 1 | Section 9, table "When the factory stops and asks", H3 | "after a failed verification (later: after two failed correction attempts)" becomes "after a failed verification, or, for a task of an approved plan, when its correction attempts are exhausted (at most three, set by the plan)". | RC-015 and ADR-0019, decision 2: the owner allows a plan up to three correction attempts (decision of 13 Dec 2026). |

## Wording for the public release v0.1.0 – 1 and 2 Dec 2026

Wording only, made by the coding agent for the release and not approved. The version of the vision is still 1.1; whether these changes need a new version and a new approval is the human's decision. The rows below this section are unchanged and keep the wording of their time. On 2 Dec 2026 the rows 1, 3, 5 and 9 were corrected: the first wording, "constraint of the project", said of C2 and C7 something the project does not do. The places where a reason was replaced by "external constraint", and the constraints that no longer match a later decision (C2, C6, C7, C9), are listed in the [report of the release](../releases/v0.1.0-report.md) as candidates for a change record.

| No. | Where | Change | Reason |
| --- | --- | --- | --- |
| 1 | Section 17, title and first paragraph | "Constraints From the Course" becomes "External Constraints". The paragraph no longer names the source of C1 to C9 and the file that recorded their check; it says that they were set from outside the project when it started, that they were last checked against their source on 23 Nov 2026, that the source is not part of the repository, and that some no longer match later decisions of the project and are candidates for a change record. | Public release: the repository names no source outside it. No other reason for these constraints is written in the repository, and none is given. |
| 2 | Section 17, C1 | "the evaluators of the course receive access" becomes "those who evaluate the MVP receive access". | As no. 1. |
| 3 | Section 17, C2 | "Standard setup of the course" becomes "Standard setup suggested from outside"; "OpenCode as the candidate of the course" becomes "OpenCode as a candidate"; "as a choice in line with the course" becomes "as a choice in line with the standard setup"; "the owner's subscriptions" becomes "the human's subscriptions". | As no. 1; "the human" is the term of the release for the person who approves and decides. The setup is not the project's own: ADR-0007 chose other agents and another access. |
| 4 | Section 17, C6 | "5 Mar demo day" becomes "5 Mar final presentation". The dates are unchanged. | As no. 1. |
| 5 | Section 17, C7 | "The capstone is a team project of three to four persons" becomes "A team of three to four persons was foreseen". | As no. 1. The human states that the project is no longer a team project, so the sentence says what was foreseen, not what is. |
| 6 | Section 17, C8 | "part of what is graded with the MVP" becomes "part of what is assessed with the MVP". | As no. 1. |
| 7 | Section 17, C9 | "The key of the course is capped" becomes "The model key provided to the project is capped". | As no. 1. |
| 8 | Section 11, MVP table, row "Coding agent" | "OpenCode is the candidate of the course" becomes "OpenCode is a candidate". | As no. 1. |
| 9 | Section 19 | "course constraints (C)" becomes "external constraints (C)". The identifiers C1 to C9 are unchanged. | As no. 1. |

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