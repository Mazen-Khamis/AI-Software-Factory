# Report: step B.2, from an intent to a draft, the decision record and the change request (drafts)

Branch `wp/b2-intent-draft` from `origin/main` (7daeecc), 9 Dec 2026. Documents only; nothing built, nothing in force. No push. The owner was away: every open point is a question, not a decision.

## 1. Read this first

1. **Two drafts for the owner's decision:** [ADR-0016](../../../03-architecture/adr/ADR-0016-intent-to-draft.md) (status proposed) and [RC-013](../../../02-requirements/change-requests/RC-013-intent-draft.md) (proposed, not approved). Neither is accepted, approved or entered in `changes.md`; that is the owner's step.
2. **The recommendation in five lines** is section 2 below.
3. **Nothing of stage A moves:** the one approval of the three states, the gate, the test state, the allowlist and the human key stay as they are; the drafting agent is a new role in front of them.
4. **Non-Python projects are proposed as a step of their own**, B.2b, because CR-020 is an approved constraint and the drafting of this record does not depend on it.
5. **Open questions for the owner** are section 4; the first (one approval or two) decides the shape of RC-013.

## 2. The recommendation in five lines

1. The human writes one intent per task; a drafting agent asks at most seven questions, then writes requirement, task with limits and acceptance tests on a branch `draft/TASK-…` that the gate never reads.
2. The human approves once, with `factory approve task TASK-… --from draft/TASK-…`, which merges the draft as an owner change and signs the three states; nothing is in force before.
3. Independence: no agent checks its own work; the agent that writes the tests never sees a diff, trace or run of the task, also after a rejection; the coding agent cannot change the tests, as since stage A.
4. The drafting agent runs on GitHub as the coding agent does (option A), with a checkout of the default branch at one commit and nothing else; a second model for the tests is an optional setting of the frame (option D), not a requirement.
5. Non-Python projects follow in B.2b with the test command in the frame; B.3 to B.5 stay deferred as portfolio.md lists them.

## 3. Decisions I took in the drafts

- **One approval, not two.** FR-021 names three approvals, FR-030 and `factory approve task` give one of three states. The draft keeps the one, because a second kind of approval needs a new record, a gate change and a change of what a session may approve (B.3). Question 1.
- **The draft lives on a branch of the project**, `draft/TASK-…`, not on the records branch and not in the state of the human, so that the human reads it where the files will be, and so that nothing of the gate sees it until the merge.
- **The merge and the signature in one command** (`--from`), with the human key once, so that the human's steps stay those of today (K1).
- **Option A over B** because its boundary is a workflow file a reader can check, and because it reuses the one way an agent reaches a project (SR-007). B is named with its cost and risk.
- **I2 after a rejection** is spelled out: the next draft of the tests comes from intent, answers and reason, never from the diff or the trace. This is the case the "written before the code" argument does not cover.
- **The four requirement rows** FR-179, FR-180, IR-031, SR-051 use the next free identifiers; the owner assigns them at approval.
- **KPIs:** K1 and K2 move; K4 must not fall; two new counts proposed for the baseline (drafts approved without correction, rounds of answers per draft). `kpi-baseline-v0.2.md` is referenced, not changed.

## 4. Questions for the owner

1. One approval of the three states (as drafted) or approval 1 of the requirement as a separate step, recorded or signed?
2. Option A (GitHub) or B (the agent's Windows user), and whether two models (D) from the start?
3. One task per intent in B.2, or a plan of several tasks approved one by one (FR-041)?
4. Where the intent is written: the terminal only, or also a field of the command center, which would be its third writing route (FR-164)?
5. The names: `factory intent`, `.factory/intents/`, `draft/`.
6. B.2b as its own step after B.2, or folded in?
7. (RC-013) May the drafting agent read the records branch for the list of affected requirements of a change (J9), and are the limits of a task a default of the frame or proposed per task within a ceiling?

## 5. Uncertain or not done

- The time the human spent writing requirement, task and tests by hand in `trusscalc` is not in the repository; the ADR says "more of the time of a change than everything after it" from the count of files and the baseline's note that the writing happened before the first record. The owner corrects this if wrong.
- No prototype, no prompt and no schema change; the forms of the intent and the questions are named in words only (record-formats.md gains them in B.2-3).

## 6. Checks

Documents only. In the agent's container: `tests/unit/test_references.py` and `tests/unit/test_conflict_markers.py` on this tree: `11 passed in 0.49s`. On Windows after the commit: `python -I tools/check_protected_files.py origin/main HEAD`: `protected-files: no finding.` `approvals.md`, `verification.md`, `changes.md` and every accepted decision record untouched.

## 7. Diff size

Three new files and three rows (this report's index row, the log row), 224 lines inserted, all documents.
