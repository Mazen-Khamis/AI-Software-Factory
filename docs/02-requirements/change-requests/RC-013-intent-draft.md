# RC-013 (draft): From an Intent to a Draft of Requirement, Task and Acceptance Tests (Stage B, Step B.2)

Status: **proposed, not approved.** Draft 1, 9 Dec 2026, written by a coding agent from a task of the human. Nothing of it is built. The decision record is [ADR-0016](../../03-architecture/adr/ADR-0016-intent-to-draft.md) (proposed). The identifiers of the rows below are the next free ones at the time of writing; the human assigns them at approval.

## 1. The row for `changes.md`

| ID | Date | Affected IDs | What changed | Reason | Effects on requirements, tests, architecture, effort | Approved by, date |
| --- | --- | --- | --- | --- | --- | --- |
| RC-013 | 9 Dec 2026 | New: FR-179, FR-180, IR-031, SR-051. Stage plan; FR-041, FR-042, FR-122 (in part moved forward, not changed); FR-021 (read as FR-030 reads it, open point 1 of ADR-0016) | Proposed, not in force: step B.2 of stage B. A drafting agent writes, from an intent of the human, at most seven questions, then the requirement, the task with its limits and allowed paths, and the acceptance tests of a project, on a branch `draft/TASK-…` that nothing of the gate reads. The human approves the three states once, as `factory approve task` gives it today, with `--from draft/TASK-…`, which merges the draft as an owner change and signs; nothing is in force before. The drafting agent runs in a context of its own on GitHub, as the coding agent does, reads the default branch at one commit and nothing else, and never the diff, trace or run of a task (ADR-0016, I2, option A); the coding agent cannot change the acceptance tests with effect, as since stage A. Non-Python projects are a step of their own (B.2b; CR-020 unchanged). | The human writes requirement, task and acceptance tests by hand for every task; the vision asks for an intent of one paragraph and questions instead (J1, J2, J4, J5, J9; R5). | Requirements: four new rows; no approved row changes. Tests: `test_intent.py`, `test_draft_job.py`; the tests of the gate unchanged and passing. Architecture: ADR-0016; one workflow `factory-draft.yml` in the shipped files; `record-formats.md` gains the intent and the questions; `command-line.md` gains `factory intent`. Effort: three work packages (section 4). | — |

## 2. The requirement rows proposed

All with the stage `B` and the state `active`; in force only with the approval of RC-013.

### 2.1 Functional (`01-functional.md`)

| ID | Requirement | Source | Stage | State | Verification |
| --- | --- | --- | --- | --- | --- |
| FR-179 | `factory intent TASK-… "…"` (or `--file`) must write the intent of the human verbatim with its time to `.factory/intents/TASK-…/intent.md` on a branch `draft/TASK-…` of the project and start the drafting agent with it. The agent must first write at most seven questions, each with the assumption it makes if it is not answered, and the core must list them in the inbox; after `--answered`, or at once if the agent has no question, the agent must write the requirement, the task with `limits`, `allowed_paths`, `acceptance_tests` and `test_support`, and the acceptance tests, in the forms of record-formats.md, section 3, marking every assumption in the acceptance criteria. A draft must be rejectable with a reason (`--reject --reason`), which flows into the next draft; after three drafts the task must stop with a blocker. Nothing on a draft branch is protected content, is read by the gate or starts a run. (Stage B, RC-013, ADR-0016.) | J1, J2, J4, J9, R4, FR-041, FR-042, FR-024 | B | active | Test: In a temporary project the intent, the questions and the draft appear on the draft branch in the named forms, the inbox names each step with its command, `factory run` for the task is refused while the draft is not approved, and the third rejected draft ends in a blocker. |
| FR-180 | `factory approve task TASK-… --from draft/TASK-…` must, with the human key once, merge the draft branch into the default branch as an owner change (ADR-0009) and sign the approval of the three states of the result, in that order, so that one command of the human puts the draft in force; it must refuse, with nothing merged or signed, a draft that changes a file of an approved test state or of an approved requirement or task of another task, and name the file. Without `--from` the command must work as today. (Stage B, RC-013, ADR-0016.) | J5, FR-030, FR-025, FR-020 | B | active | Test: After the command the default branch holds the draft and the approval names the blob identifiers of the three states; a draft that changes an approved acceptance test of another task is refused with the file named and nothing is merged or signed. |

### 2.2 Interfaces (`02-interfaces.md`)

| ID | Requirement | Source | Stage | State | Verification |
| --- | --- | --- | --- | --- | --- |
| IR-031 | The drafting agent must run as a job of GitHub Actions of the project, `factory-draft.yml` among the shipped files, with `contents: read`, from a work order of the kind `draft` on the records branch, with a checkout of the default branch at the commit the work order names and no other ref, and the model the work order names. Its result must be cut to `.factory/intents/TASK-…/`, the requirement and the task of that task and `tests/acceptance/`, scanned for secrets as the patch of a run is, and reach the branch `draft/TASK-…` only through the step that pushes task branches (SR-007). The command center must show a draft on the project screen with its assumptions first, and offer no control that writes to it. (Stage B, RC-013, ADR-0016, option A.) | SR-007, FR-044, FR-164 | B | active | Test: A prepared work order of the kind `draft` produces a checkout that names the default branch at one commit and no task or records branch; a patch outside the named paths is refused with a blocker; the screens of the command center stay GET only but for approve and reject. |

### 2.3 Security (`05-security.md`)

| ID | Requirement | Source | Stage | State | Verification |
| --- | --- | --- | --- | --- | --- |
| SR-051 | No agent must check its own work, and the agent that writes the acceptance tests of a task must never see the work of the coding agent on that task: a work order of the kind `draft` must carry the intent, the answers and, after a rejection, the reason, and never a diff, a trace, a run record or evidence of the task; a draft of the tests must never be written in the context of a run. The coding agent must not be able to change the acceptance tests with effect (SR-020, FR-081, unchanged). (Stage B, RC-013, ADR-0016, I1 to I3.) | R4, R5, section 9 of the vision | B | active | Test: A work order of the kind `draft` written after a rejection and after a failed run holds the reason and none of the diff, trace, run or evidence; the contents of the work order are the only input of the job besides the checkout. |

### 2.4 Quality

No new row. The baseline gains two counts, named in ADR-0016: the share of drafts approved without a correction, and the rounds of answers per draft.

## 3. What the change does not do

- It adds no second kind of approval: the one approval of the three states of FR-030 stays (ADR-0016, open point 1).
- It changes no gate, no test state, no allowlist and no key: the independence of the coding agent from the acceptance tests is what stage A built (SR-020, FR-081).
- It does not touch CR-020: a project of the factory stays a Python project with a command line until B.2b.
- It changes no session: a draft is approved with the human key, never with a session key (SR-047).
- It runs no agent on the human's machine: option A of ADR-0016.

## 4. Order if approved

1. The human accepts ADR-0016 (choosing A or B, and the answer to open point 1) and enters the row of section 1 and the rows of section 2.
2. Work package B.2-1: `factory intent`, the draft branch, the intent and the questions as files, the inbox items, `factory approve task --from`; tests with temporary repositories.
3. Work package B.2-2: the work order of the kind `draft`, `factory-draft.yml`, the job (from `agent_job.py`), the cut of the patch, the push to the draft branch; `factory init` and `factory shipped` learn the new file.
4. Work package B.2-3: the draft on the project screen with its assumptions first; the documents (record-formats.md, command-line.md, github-and-ci.md, the glossary, the handbook).
5. Acceptance by the human: AT-1 to AT-5 of ADR-0016 in `trusscalc`; recorded in `verification.md`, with the minutes for K1 and K2.

## 5. Open for the human

The open points of ADR-0016, and:

1. Whether the drafting agent may read the records branch for the list of affected requirements of a change (J9, FR-122), which I2 allows (records, not runs), or the default branch only.
2. The limits the drafting agent proposes for a task: a fixed default of the frame (today the human picks `time_minutes`, `turns`, `runs` by hand), or proposed per task within a ceiling of the frame.
