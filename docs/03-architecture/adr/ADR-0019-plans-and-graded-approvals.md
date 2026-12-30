# ADR-0019: Plans, Correction Attempts, Graded Approvals and Several Agents on One Plan (Step B.3)

Status: accepted, 14 Dec 2026, Mazen Khamis; in force with RC-015, approved 14 Dec 2026. Point 3 added to on 20 Dec 2026 with RC-019: besides a person at the terminal of the command, two acts count as the owner's word for `plan pause` and `plan resume`, both still written with the recording key: (a) the owner stopping `factory serve` with Ctrl+C or Ctrl+Break in the terminal it runs in, for the pause of the plans that server runs; (b) a confirmed click in the command center while a session of [ADR-0022](ADR-0022-session-at-server-start.md) is open whose policy lists the plan, for the pause and the resume of that plan. The row "pause or resume a plan" of the table below changes accordingly; nothing else of this record changes. Written by a coding agent for the owner's decision; the six open points were decided by the owner on 13 Dec 2026 and the record was reworded to his answers the same day. Step B.3 was built on it as a proposal (pull requests #91 to #95 of 13 Dec 2026); nothing of it reaches a project before the owner ships the changed files (ADR-0008). Belongs to the change record RC-015 in [changes.md](../../02-requirements/changes.md). Builds on [ADR-0013](ADR-0013-session-key.md) (the session key) and [ADR-0016](ADR-0016-intent-to-draft.md) (one intent, one task, one approval), and on what step B.2 showed in use ([VR-015 and VR-020](../../02-requirements/verification.md)). Follows the [architecture principles](../principles.md). The browser's part is marked for the roadmap ([roadmap-ui.md](../spec/command-center/roadmap-ui.md), UI.4); the frontend's `future-api.md` was not on `origin/main` when this was written, so section 8 names the browser actions B.3 would need. Added to on 30 Dec 2026 (ADR-0025, open point 2; RC-026): a confirmed click in the command center with a reason counts as the owner's word for `plan pause` also while no session is open, because a pause only stops work; while a session is open, (b) holds for it as before, and a resumption keeps the rule of this point.

## Requirements served

FR-021 (approval 2 is the plan with its acceptance tests), FR-024 (the reason of a rejection flows into the next attempt), FR-029 (routine decisions within an approved plan are the factory's alone, logged), FR-041 (the Planner plans tasks with order and test obligations), FR-064 (several tasks of a plan one after another), FR-066 (a run that does not finish ends in a blocker), FR-171 and SR-047 (what a session may approve), SR-006 (the means of approval stays out of every automatic step), SR-008 (`limits.runs`), SR-051 (no agent checks its own work). The rows this record would add or reword are proposed in RC-015, not here.

## Context

| What holds today (B.2) | Where | What B.3 asks |
| --- | --- | --- |
| One intent gives one task; the human approves frame, requirement, task and tests with one signature of the human key, one passphrase | ADR-0016, FR-180, `approve task` | several tasks approved once, as a plan (vision J4, J5; FR-021, FR-041) |
| One run per approval; a failed verification leaves the task free for a new attempt only after the human acts: a rejection with a reason, a decision `retry` on a blocker, or `approve task --again` | command-line.md; record-formats.md, "Limit of runs" | the factory tries again within limits it was given, and stops when the correction attempts of the plan are exhausted (vision H3, section 10 of 01-functional.md; the number is the owner's decision 3 below) |
| `limits.runs` caps the work orders of a task per approval; a new approval starts the count again | record-formats.md (SR-008) | the cap stays the hard limit of every automatic step |
| A session key signs the approval or the rejection of a change, and its own end, nothing else; at most four hours and ten approvals, bound to a signed policy; the human clicks or types each one | ADR-0013, points 3 and 6; FR-171 to FR-174, SR-047 | the human approves some changes one by one and lets a plan or a session cover others, by risk |
| The human's steps per task in VR-020: intent, answers, two rejections, approval with two passphrases, run, approval in a session, merge; the active time was not measured | VR-020 | fewer steps of the human for the tasks of a plan, without one approval the human did not give (X2) |
| The coding agent of a task is one agent on one branch; the factory's own repository had, until 13 Dec 2026, one file every branch had to edit, and two agents in parallel conflicted on it | ai-use-log, reports index; this night's package 1 | several coding agents on one plan at the same time, each on its own branch and worktree, no shared file |
| Stops and asks: H1 to H9; never X1 to X7 | vision, section 9 | the list of what is never automated, written down |

## Options, with their trade-offs

The tables of this section are the options as they were put to the owner; the decision below says which ones he took and where his answers changed them.

### A. The plan

| | A1. A plan record, approved once | A2. No plan record: N approvals of states, one command | A3. The plan as a draft folder, approvals per task as today, runs in order |
| --- | --- | --- | --- |
| What it is | `plans/PLN-….yaml` on the default branch: ordered tasks, each with its requirement, allowed paths and tests; one approval of states whose `covers` lists the states of every task of the plan and names the plan | `approve plan` signs N approvals of states, one per task | the drafting agent writes N tasks from one intent; each is approved and run as in B.2, the next starts when the one before is merged |
| Signatures of the human key | one, one passphrase | N, N passphrases (ADR-0005: the key is never held unlocked, so one process may not sign N times from one passphrase) | N |
| The gate | learns that an approval of states may cover several tasks and name a plan; a task's state that changes after the approval lapses the cover of that task only (H6) | unchanged | unchanged |
| What the human reads | one plan with its order and its tests, once | the same, N times | the same, N times, with waits between |
| Risk | the one signature covers more; the human must read all of it (the risk ADR-0016 names, larger) | none new | none new |

### B. Correction attempts

| | B1. None (today) | B2. Bounded attempts set by the plan | B3. A Diagnoser agent |
| --- | --- | --- | --- |
| After a failed verification | the task stops; the human decides (`retry`, rejection, `--again`) | the core writes a new work order from the same approval, with the names of the failed acceptance tests as the reason (the form of FR-024), at most `attempts.max` times, each attempt a run record that names the one before; then a blocker | an agent classifies the failure and prepares the correction (vision, after the MVP) |
| Who sees what | — | the coding agent of the next attempt sees its own branch and the failed test names; never the verifier's environment, never the drafting agent's reasoning (SR-051 holds: the drafting agent sees none of this) | a third agent reads the diff and the trace |
| Hard limit | `limits.runs` | `limits.runs` stays the cap; `attempts.max` bounds the correction attempts (at most 3, the owner's decision 3; the option was put to him with 2) | out of scope here |
| Cost | the human's time | up to four runs for one task; nothing to decide until the end | a new role, a new record |

### C. Graded approvals

| | C-a. A plan plus an open session may cover a change of a low grade | C-b. A key of the plan | C-c. Grades sort the inbox only |
| --- | --- | --- | --- |
| Who signs the approval of a change of grade 1 | the core, with the session key, inside an open session, without a click, when every criterion of grade 1 holds; the policy must allow the kind `plan-change`, and the grant's time and count bind it as today | a key made at the approval of the plan, valid for the plan: a new key kind | the human, always; the inbox shows what is routine first |
| Changes ADR-0013 | point 3 (one more kind a session key signs), point 6 (no click for grade 1), and SR-047 (the gate's conditions gain the plan) | points 2, 3, 4: a second key kind, its grant, its end | nothing |
| Bound | four hours, ten approvals, the policy, the plan, the plan's budget | the plan's duration and count | none needed |
| What the human still does | opens the session, reads the plan, decides blockers and every grade 2 | the same | every merge |

The grades, as this record proposes them (the owner took C-a, decision 2; the budget replaces the size limit of the first draft, decision 1):

| Grade | What | Who decides | Example |
| --- | --- | --- | --- |
| 0, routine | order of the tasks of a plan; dispatch and re-dispatch after an infrastructure error; a correction attempt within `attempts.max`; a new run because the default branch moved and the task's branch no longer merges; the pause of a plan at its budget | the factory alone, logged (FR-029) | "attempt 2 of TASK-0007 started: 3 acceptance tests failed in attempt 1" |
| 1, covered | the merge of a change of a task of an approved plan whose evidence passed for exactly its head, whose diff stays within the task's allowed paths, within the plan's budget, and that adds no dependency, touches no workflow file, nothing under `.factory/` and no acceptance test | the plan and an open session together (C-a); refused outside a session | the fourth task of a plan of six, in two allowed files |
| 2, one by one | the plan itself (the approval of states); a decision of a blocker (`retry`, `abandon`); the resumption of a paused plan; a change that fails one criterion of grade 1; every owner change, the policy, the frame, the list of signers; a new dependency; a change of an acceptance test; raising a limit or the budget | the human, with the human key or, for a change, by click or command as today | a change that touches `pyproject.toml`; a task whose attempts are exhausted; a plan over its budget |

### D. Several coding agents on one plan

| | D1. One agent per task, tasks in parallel when their allowed paths are disjoint | D2. Several agents on one task |
| --- | --- | --- |
| Branches | one task branch per task, as today; the plan marks which tasks may run at the same time, and the core refuses to start two tasks whose allowed paths overlap | one branch, several writers |
| Shared files | none: records are files per task and per run; the records branch is written by the core of the human only, one writer; the lesson of 13 Dec 2026 for the factory's own repository (one log file per branch, no index) holds for every project | the branch itself |
| When another task merges first | the default branch moves; if the open task's pull request no longer merges, the core writes a new run of grade 0 with that reason, within `limits.runs`; the gate still needs passed evidence for exactly the head | — |
| Attribution | each run names its agent and model (CR-005, the frame's list of agents) | lost |

## Decision

1. **A plan is a record** (A1, decisions 1, 4 and 6): `plans/PLN-<time>-<6 hex>.yaml` on the default branch (schema `factory/plan/1`), written by the drafting job of B.2 from one intent when the intent asks for more than one task (open point 3 of ADR-0016; the drafting agent proposes, the owner reviews and signs). It opens with a **summary for the owner**: the goal, each task with its purpose and its allowed paths, and the budget, so that one signature means he understood it. It holds the ordered tasks, each with its requirement, its allowed paths and its tests; `attempts.max` (0 to 3, default 3); and the **budget**, an estimated cost and wall time derived from the tasks' limits and the recorded costs of earlier runs. There is **no limit on the number of tasks** and no `max_change_lines`: the drafting agent cuts small tasks as a rule of good cutting (each task one reviewable change), not as a cap. The human approves the plan with `factory approve plan PLN-…`: **the existing approval of states, with a field `plan`**, signed with the human key, whose `covers` lists the frame, the plan and the requirement, task and tests of every task; not a record kind of its own. A state of a task that changes afterwards lapses the cover of that task only; the rest of the plan stands. A change of the plan file itself (its tasks, its limits, its budget) lapses the whole approval: raising a budget or a limit is a new signature.
2. **Correction attempts are bounded and recorded** (B2, decisions 3 and 5): after a failed verification of a task of a plan, the core starts the next attempt itself, at most `attempts.max` times, **on the task branch of the failed attempt** (the agent corrects its own work; the pull request stays the same, the evidence is for the new head). Each attempt is a run record with `attempt: n` and `after: RUN-…`, its work order carrying the names of the failed acceptance tests and nothing of the verifier's environment; the last failure writes a blocker with the reason `attempts_exhausted`. `limits.runs` stays the cap of every start, automatic or not. A task that is not in a plan keeps B.2's behaviour. **Deviation from the vision:** H3 says the factory stops "after two failed correction attempts"; the owner allows up to three, three by default. The vision is not changed here; the wording for H3 is proposed to the owner with RC-015.
3. **A plan runs, pauses and resumes.** `factory plan run PLN-…` works a plan off: it starts the tasks in order, in parallel only for tasks whose allowed paths do not overlap, waits for their verifications, starts the correction attempts, merges where point 4 allows, and stops at every blocker. **Before every start the budget is checked**: the cost and the wall time of the plan's runs so far against the budget of the plan; exceeded means the plan pauses with a blocker `budget_exceeded` that names the budget and what was used, and nothing of the plan starts or merges until the human has decided. `factory plan pause PLN-… --reason` and `factory plan resume PLN-…` write a record `plan-control` with the recording key; after a pause nothing of the plan starts and nothing is merged until the owner resumes; both commands need a present person at the terminal, as `session close` does. `factory plan status PLN-…` shows the tasks, their state, their attempts and the budget used.
4. **Approvals are graded** (C-a, decision 2) as the table above says. Grade 1 is signed by the core with the session key only inside an open session whose policy allows the kind `plan-change` and whose grant names that plan, and only if every criterion of grade 1 holds; the record names the plan, the grade and every criterion as checked. The gate counts such an approval only under SR-052. Everything else of the plan is grade 0 or grade 2. Without an open session the plan's tasks run, are verified, and wait before the merge.
5. **Several agents work on one plan** (D1): one agent per task, task branches as today, parallel only for tasks with disjoint allowed paths, the records branch with one writer. The core refuses to start two tasks whose allowed paths overlap; a task whose pull request no longer merges after another merge is restarted as a routine step within `limits.runs`.
6. **What is never automated**, whatever the plan or the policy says: the approval of states and of a plan; a decision of a blocker; the resumption of a paused plan; an owner change, the policy, the frame, the list of signers; a new dependency; a change of an acceptance test or of a workflow file or of anything under `.factory/`; raising `limits.runs`, `attempts.max` or the budget; a merge without passed evidence for exactly the head (X1, X3, FR-033); an approval outside an open session or after its time or count (SR-047); continuing a plan after the human paused or ended it; and the reading of a draft or a plan on the human's behalf (X2, X4). The human key is never held unlocked and no agent ever holds it (ADR-0005; ADR-0013, point 3).

## What it means

| For | Change |
| --- | --- |
| Signing (ADR-0005) | nothing: one passphrase per signature of the human key; the plan approval is one signature |
| Signing (ADR-0013) | point 3: a session key signs one more kind, the approval of a change of grade 1 under a plan (`by: <grant id>@role-session`, with `plan`, `grade` and `criteria`); point 6: that approval needs no click; everything else of the record stays. These are changes of an accepted record, to be made by the human in a new wording when RC-015 is approved; this record does not make them. The wording is proposed in the pull request of 13 Dec 2026 and in the report of step B.3 |
| The gate (SR-052) | for an approval with `plan` and `grade: 1`: the plan approval is on the branch before it, signed by a human approver, covers the task at its current states; the policy allows `plan-change` and the grant names the plan; the criteria of grade 1 hold for the diff (changed paths within the allowed paths, no forbidden file); the conditions of SR-047 stay. It never counts a session approval of states, of a plan, of a decision or of an owner change |
| Records | new artifact `plans/PLN-….yaml` (schema `factory/plan/1`) with `summary`, `tasks`, `attempts.max` and `budget`; the approval of states gains `plan` and covers the states of several tasks; the work order and the run record gain `attempt` and `after`; the blocker gains the reasons `attempts_exhausted` and `budget_exceeded`; the approval of a change gains `plan`, `grade` and `criteria`; a new record `plan-control` (`plan-controls/PLC-….yaml`, by the recording key) with `plan`, `action: pause` or `resume` and `reason`; the policy gains `session.approves: [change, plan-change]` and `session.plans: all` or a list of plans; the grant gains `plans` |
| The command line | `factory approve plan PLN-…`, `factory plan status PLN-…`, `factory plan run PLN-…`, `factory plan pause PLN-… --reason`, `factory plan resume PLN-…` (pause and resume are written with the recording key: they make nothing happen, they stop and release things); `factory session open --plan PLN-…` |
| The command center | the plan as a group of tasks in the project workspace with the chain of attempts under each task, the grade of every approval and the budget used; the inbox shows grade 2 first, then the approvals the plan gave (an audit list, "done by the plan, read it"), then the rest; the Factory overview counts open plans (IA, section 4; roadmap UI.4) |
| The factory's own repository | the rule of package 1 of 13 Dec 2026 stands for every project: no file every branch must edit |

## Browser actions B.3 would need

Named here because `future-api.md` of the frontend was not on `origin/main`; every row follows the pattern of ADR-0018 (the browser prepares, the signing stays in the terminal or the session; the browser never runs a shell, never sees a key).

| Action | Key | In the browser |
| --- | --- | --- |
| read plans, attempts, grades, the budget (`plans` resource) | none | yes, read-only, first |
| approve a plan | human | prepared: the dialog shows the plan with its summary and the command; signed in the terminal |
| pause or resume a plan | recording | prepared as a command: the contract allows one write under IR-028, the decision on a change, and nothing that starts or stops a run; B.3 package 4 shows the text to copy beside each plan and in the command dock. Since RC-019 (20 Dec 2026): a confirmed click while a session of ADR-0022 lists the plan, and the pause of the server's plans by Ctrl+C on `factory serve` |
| decide a blocker (`retry`, `abandon`) | human | prepared, signed in the terminal |
| open a session for a plan | human | terminal only (ADR-0013, point 2) |
| approve or reject a change of grade 2 in a session | session | as today (FR-174) |

## Remaining risks

- **The one signature covers more.** A plan of many tasks approved by a tired human binds many requirements; the mitigation of ADR-0016 (the assumptions shown first) must hold for plans. Without a size limit (decision 1) the mitigation is the summary at the top of the plan, which `approve plan` shows before anything is signed, and the budget: a plan that costs more than its estimate pauses and asks.
- **A large plan under one signature** (new with decision 1): the owner signs the summary, not every line; a task the summary describes wrongly is approved wrongly. Mitigation: the summary names each task with its purpose and its allowed paths, `approve plan` prints it and refuses a plan whose summary does not name every task; and a state that changes after the approval lapses the cover of that task, so nothing beyond the signed plan runs.
- **Three attempts cost more** (new with decision 3): a task that fails four times costs four runs before the human hears of it. Mitigation: the budget of the plan bounds the sum, `limits.runs` bounds the task, and the blocker `attempts_exhausted` names every attempt and its failed tests, so the human reads one record.
- **The core merges by itself** (new with decision 2): grade 1 removes the human's reading of the diff for small changes within a plan, inside a session. What remains is the evidence, the allowed paths, the forbidden files, the budget, and that a program of the human's user could already sign such approvals while a session is open (ADR-0013, remaining risks). Mitigation: the session must name the plan in its grant (`session open --plan`), so a session opened for one task never covers a plan; the session's count and time bound the damage; every grade 1 record names the criteria checked, the human reads the audit list afterwards, and a rejection stands (FR-024). The gate counts a grade 1 approval only under SR-052, so a core that signed one wrongly merges nothing.
- **A correction attempt feeds the agent its own failure**, which is the vision's Diagnoser without the diagnosis; four runs may cost what one human minute would have.
- **Parallel tasks and a moving default branch** make runs that merge nothing: grade 0 restarts within `limits.runs`, and the cap stops it.
- **Pause and resume with the recording key**: a stolen recording key could resume a paused plan. It still starts nothing the approvals do not permit and merges nothing the gate refuses; the risk is the same as for every record of the factory (ADR-0006). The alternative, the human key for `resume`, costs a passphrase per resumption and was not chosen; the owner may change this when he accepts.

## Acceptance tests

Unit tests with temporary repositories and fakes, and one demonstration of the human.

| No. | What | Expected |
| --- | --- | --- |
| AT-1 | `approve plan` for a plan of three tasks | one approval of states with `plan`, one signature, `covers` with the frame, the plan and the states of the three tasks; the summary is shown before the signature; `run` of each task starts from it |
| AT-2 | the requirement of task 2 changes after the approval | task 2 has no approval (H6); tasks 1 and 3 keep theirs |
| AT-3 | a failed verification of a plan task with `attempts.max: 3` | attempt 2 starts without a question on the branch of attempt 1, its work order names the failed tests, its run record names attempt 1; after the fourth failure a blocker `attempts_exhausted`, no fifth run |
| AT-4 | `limits.runs: 2` and `attempts.max: 3` | the second start is the last; the blocker names `run_limit` |
| AT-5 | a change of grade 1 with a session open whose policy allows `plan-change` and whose grant names the plan | signed by the session key without a click, with `plan`, `grade` and the criteria; counted toward the session's count |
| AT-6 | the same without a session, or with a policy that allows `change` only, or with a grant that does not name the plan, or after the session's time | nothing is signed; the change waits for the human |
| AT-7 | a change that touches `pyproject.toml`, `.factory/`, a workflow file or an acceptance test, or a plan over its budget | grade 2: waits for the human, with the criterion that failed named |
| AT-8 | the gate reads a grade 1 approval whose plan approval does not cover the task, or whose diff leaves the allowed paths, or whose grant does not name the plan | refused, and only that approval |
| AT-9 | two tasks whose allowed paths overlap, marked parallel | the second is refused to start until the first is merged or abandoned |
| AT-10 | the default branch moves and a task's pull request no longer merges | a new run of grade 0 with that reason, logged, no question; within `limits.runs` |
| AT-11 | the runs of a plan have used its budget | the next start pauses the plan with a blocker `budget_exceeded` that names the budget and what was used; nothing starts or merges until the human decides |
| AT-12 | `plan pause`, then a verification passes and a session is open | nothing starts, nothing is signed, nothing merges; after `plan resume` the plan goes on |
| AT-13 | the human, in `trusscalc`: one intent for a plan of three small tasks, one approval, one session, the tasks run and merge; the human notes the steps and the minutes | the chain shows plan, approval, runs with attempts, evidence, approvals with their grades, merges, the budget used |

## Decided by the owner, 13 Dec 2026

The six points that were open for the human, with his answers; the decision above is worded to them.

1. **The size of a plan**: no limit; as many tasks as the intent needs. The drafting agent cuts small tasks as a rule of good cutting (each task one reviewable change), not as a cap. Instead of a task count or `max_change_lines`, every plan carries a budget (estimated cost and wall time); when it is exceeded the plan pauses and asks the owner. A plan opens with a short summary for the owner (goal, tasks with their purpose and allowed paths, budget), so that one signature means he understood it.
2. **Grade 1 exists** (C-a): the core merges routine changes of an approved plan with the session key inside an open session whose policy allows `plan-change` for that plan, under the criteria of FR-183, with the plan size limit replaced by the task's allowed paths and the plan budget. Without an open session, tasks run and wait before the merge.
3. **`attempts.max`**: up to 3, default 3 in a plan. This differs from vision H3 ("after two failed correction attempts"); the deviation is named in decision 2 above, and the vision is changed by the owner only.
4. **The plan approval is the existing approval of states** with a field `plan`, not a new record kind.
5. **A correction attempt continues the task branch** of the failed attempt.
6. **The drafting agent proposes plans** from one intent; the owner reviews and signs.

## Accepted by

Mazen Khamis, 14 Dec 2026
