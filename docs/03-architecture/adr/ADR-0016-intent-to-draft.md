# ADR-0016: From an Intent of the Human to a Draft of Requirement, Task and Acceptance Tests by an Agent

Status: accepted, 10 Dec 2026, Mazen Khamis; in force with RC-013, approved 10 Dec 2026. Written by a coding agent for the human's decision; not yet built. Belongs to the change record RC-013 ([draft](../../02-requirements/change-requests/RC-013-intent-draft.md)). Step B.2 of stage B ([portfolio.md](../spec/portfolio.md), section 9).

Decided at acceptance: one approval (factory approve task --from); option A, the drafting agent on GitHub in a context of its own; one task per intent, a plan is step B.3; the intent is typed on the command line.

## Requirements served

FR-021 (three approvals; approvals 1 and 2 of a change collapse into the one approval of states of FR-030 in the MVP, see open point 1), FR-030 (nothing starts without an approval of requirement, task and acceptance tests), FR-041 and FR-042 (the Planner and the Test Designer write the plan and the acceptance tests before the implementation), FR-044 (roles hand over through artifacts), FR-062 and FR-063 (the agent's own tests are accepted; a change outside its area stops the run), FR-081 and SR-020 (evidence counts only against the approved tests, which the implementing agent cannot change), FR-028 (without the human's answer the work waits), SR-007 (separate rights and credentials per run), SR-001 (no secret in a file or a record). Vision: R4 (agents propose, humans decide), R5 (whoever writes code does not set what it is measured against), J1, J2, J4, J5 and J9 of the journey, and the risk named in section 9 and in `05-security.md` ("acceptance tests and code written by the same model share the same mistake").

## Context

1. **What the human writes by hand today.** For every task of a project the human writes three files on the default branch, by hand: the requirement (`statement`, `acceptance_criteria`), the task (`instruction`, `allowed_paths`, `limits` with `time_minutes`, `turns` and `runs`, `acceptance_tests`, `test_support`, `model`) and the acceptance tests under `tests/acceptance/` ([record-formats.md](../spec/record-formats.md), section 3). Then the human signs the three states once with `factory approve task TASK-…` (FR-030). In `trusscalc` this took the human more of the time of a change than everything after it; the KPI baseline counts 5 to 7 steps of the human per accepted change, the writing of these files not among them because it happened before the first record ([kpi-baseline-v0.2.md](../../05-evaluation/kpi-baseline-v0.2.md), sections 1 and 2).
2. **What the vision asks.** J1 and J2: the human describes in one paragraph what the tool is to do, the factory asks at most seven questions and writes requirements with verifiable criteria, marking what it assumed. J4: it plans the tasks and writes, from the approved criteria, the acceptance tests every task must pass. J5: the human approves plan and acceptance tests. J9: for a change the human writes one sentence and sees what is affected before anything is touched. R5: whoever writes code does not set what it is measured against.
3. **What already keeps the coding agent away from the acceptance tests.** Three things, all in force since stage A and tested: the approval of states binds the blob identifiers of the requirement, the task and every file of the test state (`factory-approval-1`); the verification copies the approved tests from the trusted checkout over the candidate before it runs them (`verify-trusted.yml`, step 5, `make_result.py copy`) and the gate refuses evidence whose test state is not the approved one (`approval_gate.py`, step 5; FR-081); the patch of the coding agent is cut to `allowed_paths` and a change outside it is a blocker (`factory-agent.yml`, step 5; FR-063). The coding agent may add tests of its own, which count for nothing (FR-062). Nothing of this record changes these three.
4. **What does not exist.** No role of the factory writes a requirement, a task or an acceptance test. No record says who drafted a file before the human approved it. The vision's roles Requirements Analyst, Planner and Test Designer (section 9) have no implementation; FR-041 and FR-042 are stage B rows without a test.
5. **The constraint on the project type.** CR-020: one project type, an engineering tool in Python with a command line. The verification runs `pytest` on the approved tests (`verify-trusted.yml`, step 5). A project in another language has no place to say how its tests run.
6. **Where agents run today.** The coding agent runs on GitHub in `factory-agent.yml` with `contents: read`, from a work order on the records branch, with a model named in the task, and its result reaches the task branch through a step that holds the one credential that may push it (SR-007; [github-and-ci.md](../spec/github-and-ci.md)). The coding agent of the factory itself runs on the human's machine under the Windows user `factory-agent` ([agent-windows-user.md](../../04-engineering-process/agent-windows-user.md)).

## The flow proposed

| Step | Who | What | What exists afterwards |
| --- | --- | --- | --- |
| 1 Intent | human | `factory intent TASK-…` with one paragraph of text, or a file; or in the command center, a field on the project screen that calls the same command (the only writing route besides approve and reject, see open point 4) | a file `.factory/intents/TASK-….md` on a branch `draft/TASK-…` of the project, the intent verbatim, and the time |
| 2 Questions | drafting agent | reads the default branch of the project at one commit and the intent; writes at most seven questions, each with the assumption it will make if unanswered (J1) | `questions.md` beside the intent, on the draft branch; one inbox item "answer the questions of TASK-…" |
| 3 Answers | human | answers in the file, or writes "you decide" (J2); `factory intent TASK-… --answered` | the answers on the draft branch |
| 4 Draft | drafting agent | writes the requirement, the task with its limits and allowed paths, and the acceptance tests with their support files, in the forms of record-formats.md, section 3; marks every assumption in the acceptance criteria with the word "assumed" | the three kinds of file on the draft branch; one inbox item "read the draft of TASK-…" with the command |
| 5 Reading | human | reads the draft in the command center or in the clone: the requirement, the task, the tests, the assumptions in one view (what FR-100 asks of the Reviewer for a change, here for a draft); corrects in the clone if wanted | nothing recorded |
| 6 Approval of the states | human | `factory approve task TASK-… --from draft/TASK-…`: the core merges the draft branch into the default branch as an owner change (ADR-0009, the owner branch is the draft branch) and signs the approval of the three states; the human key is asked twice, once for the signed owner commit of the merge and once for the approval; the draft branch is deleted | the approval record of FR-030, as today, naming the commit the draft came from |
| 7 and after | as today | `factory run`, verification, approval of the change, merge | unchanged |

Nothing is in force before step 6: a draft branch is not protected content, the gate does not read it, no run starts from it, and the states the approval names are those of the default branch after the merge, as today. If the human rejects the draft (`factory intent TASK-… --reject --reason "…"`), the reason is appended to the intent file and step 4 runs again with the reason, as FR-024 does for a change; after three drafts the task stops with a blocker.

A change to an existing project (J9) is the same flow with an intent of one sentence: the drafting agent's first answer is the list of affected requirements, interfaces, components and tests (FR-122), before the draft.

## Independence

**Three rules**, from R4 and R5 of the vision:

- **I1.** No agent checks its own work. The drafting agent writes requirement, task and tests; the coding agent writes code; the verification runs the tests; the human decides. No step asks a model whether its own result is right.
- **I2.** The agent that writes the acceptance tests must not see the work of the coding agent. For the first draft this holds by construction: the tests are written before any run of the task exists. It must also hold after a rejection or a failed verification: a new draft of the tests is written from the intent, the answers and the reason only, never from the diff or the trace of a run, and never in the context of a run.
- **I3.** The coding agent must not change the acceptance tests with effect. In force since stage A (context 3); unchanged.

**What I1 and I2 need that does not exist**: the drafting agent runs in a context of its own, reads the default branch of the project at one commit and nothing else of the project's Git (no task branch, no records branch, no trace), and its result reaches the draft branch through a step that is not the agent.

| Option | What it is | Independence | Cost | Risks |
| --- | --- | --- | --- | --- |
| A | The drafting agent runs on GitHub as the coding agent does: a workflow `factory-draft.yml` (or `factory-agent.yml` with a kind `draft`), `contents: read`, a checkout of the default branch at the commit of the intent, the model of the frame; the patch is cut to `.factory/intents/TASK-…/`, the requirement, the task and `tests/acceptance/` and pushed to `draft/TASK-…` by the step that pushes task branches today | by construction: a fresh runner, a checkout without task branches, no trace in reach | one workflow and one kind of work order; the core learns to start it and to read its result, as it does for runs | the drafting agent reads a repository the coding agent wrote to; a comment left in code by the coding agent is text the drafting agent reads (stage B, untrusted text, `05-security.md`) |
| B | The drafting agent runs on the human's machine under the Windows user `factory-agent`, in a clone of its own that fetches the default branch only (`remote.origin.fetch` limited to it), from a prompt the core writes; the core pushes the draft branch with the human's `gh` login | by configuration: the refspec and the separate user; a wider fetch or a second clone breaks it silently | nothing on GitHub; the agent that builds the factory today drafts for the projects too | the clone of `factory-agent` is also where that agent builds the factory: two jobs in one user, with one sign-in to the model provider |
| C | One run of the coding agent drafts tests and code together, in one context | none: I2 broken by design | nothing | listed to be refused |
| D | A or B, and a model for the tests different from the model for the code, named in the frame | I2 as in A or B, and the shared-mistake risk of section 9 lowered | two providers or two models to pay and to keep keys for | not every provider offers a second model of the needed quality; the gain is unmeasured |

**Recommendation: A, with D as a setting of the frame the human may use later.** A is the only option whose independence a reader can check in a workflow file; it reuses the job of `factory-agent.yml`, the work order, the pushing step and the evidence of SR-007 rather than adding a second way for an agent to reach a project. B is cheaper tonight and right for one person on one machine, but its boundary is a line of Git configuration nobody reads back. D is kept open because the risk it answers is real and named since the vision, and because `model` is already a field of the task: the frame gains `models: {draft: …, code: …}` when the human wants it, and until then both are the one model of the task.

## Non-Python projects

CR-020 limits the MVP to one project type and is an approved constraint. What a second type needs is small and belongs to the frame, which is protected content the coding agent cannot change with effect:

- the frame names the test command: `verification: {command: [...], report: "path of the JUnit file"}`, for example `["python", "-m", "pytest", "-p", "no:cacheprovider", "--junitxml", "{report}"]` today and `["npm", "test", "--", "--reporter=junit"]` for a Node project;
- `verify-trusted.yml` runs the command of the frame of the trusted checkout, after it copied the approved tests over the candidate as today, and `make_result.py` reads the report the frame names; what the evidence records does not change (the test state, the exit code, the report);
- `factory init` writes the Python command into the frame of every project it sets up, and `doctor` refuses a frame without it.

**Recommended: its own step, B.2b, after this one, with its own change request**, because it changes an approved constraint (CR-020), the workflow of every project and `factory init`, and because the drafting of this record does not depend on it: a drafting agent for Python projects is complete without it. What B.2 does for it: the task's `acceptance_tests` and `test_support` already carry paths, not Python; nothing in the draft flow names `pytest`.

## What the human still decides

The intent; the answers to the questions; the one approval of the states (step 6); the approval or rejection of the change (FR-173, FR-174); every blocker; the frame of the project, including the model and, with D, the models. Routine inside this stays the factory's and is logged (FR-029): the order of the questions, the limits proposed for a task, the paths of the tests.

**KPIs this step is to move** ([kpi-baseline-v0.2.md](../../05-evaluation/kpi-baseline-v0.2.md)): K1, interventions of the human per accepted change, today 5 to 7 counted steps plus the uncounted writing of three files; with B.2 the writing becomes one intent, at most one round of answers and one reading, which the rules of counting of section 1 should name as steps from the first draft on. K2, the active time per accepted change, by the minutes the three files took; the human's table of section 3 gains a column "draft read, minutes". K4, the share of tasks completed autonomously, must not fall: a draft that leads to a failed verification counts against B.2. New, to be added to the baseline: the share of drafts approved without a correction by the human, and the number of rounds of answers per draft.

## Decision 

1. The flow of the table above, with one approval of the human of the three states, as `factory approve task` gives it today; nothing before it is in force.
2. Independence by rules I1 to I3; I2 by option A; D as an optional setting of the frame.
3. Non-Python projects in a step of their own, B.2b, with the frame carrying the test command.
4. Deferred to later steps, unchanged from portfolio.md, section 9: B.3, autonomous runs of an approved plan with graded approvals (changes what a session may approve, FR-171, SR-047); B.4, the General Manager agent (reads the portfolio, decides nothing); B.5, project agents, one team per project. B.2 prepares for B.3 only in that a draft of several tasks of one requirement is an ordered plan the human approves task by task.

## Reasons

- It builds the Planner and the Test Designer of the vision as artifacts and one approval, not as a conversation among agents (R2, FR-044), and it leaves every rule of stage A standing: the gate, the test state, the allowlist, the human key.
- The one approval keeps what the human already knows; a second approval kind would mean a new record, a new check of the gate and a change of SR-047 for sessions, which is B.3.
- Option A puts the boundary of I2 where the boundary of SR-007 already is.

## Remaining risks

- **The drafting agent reads text the coding agent wrote** (the code of the project), and so does every reader of a repository (stage B, untrusted text). The draft is proposed, read and approved by the human before anything runs; that is the mitigation the vision names.
- **The human reads less when the draft is good.** A requirement with a wrong reference value, approved by a tired human, is binding; the acceptance criteria must say what was assumed, and the command center must show the assumptions first.
- **A draft that is approved and then fails** costs a run; three failures stop the task. Whether the drafting agent's tests are too strict or the coding agent too weak is a question of the evidence, not of either agent's word (X5).

## Acceptance tests

For the change request that builds this, as unit tests with temporary repositories and one demonstration by the human:

| No. | What | Expected |
| --- | --- | --- |
| AT-1 | `factory run TASK-…` for a task whose files exist only on a draft branch | refused: no approval of states (FR-030), nothing started |
| AT-2 | the draft branch holds a change to an existing approved acceptance test | the draft is listed, and `factory approve task --from` refuses the merge: an approved test state may not change through a draft; the human changes it as an owner change and approves again (FR-025) |
| AT-3 | a prepared work order of the drafting agent | its checkout names the default branch at one commit and no other ref; the patch outside the intent folder, the requirement, the task and `tests/acceptance/` is refused (I2) |
| AT-4 | a rejection of a draft with a reason | the next draft's work order carries the reason and no trace, diff or run of the task (I2, FR-024) |
| AT-5 | the human, in `trusscalc`: one intent of one paragraph for a small change, the questions, the answers, the draft read in the command center, one approval, one run | the chain of the requirement shows intent, draft, approval, run, evidence; the human notes the minutes and the steps for K1 and K2 |

## Open for the human

1. **One approval or two.** FR-021 names three approvals, requirements (1) and plan with tests (2) among them; FR-030 and `factory approve task` give one approval of the three states. This record keeps the one; the human may want approval 1 as a reading step recorded without a signature, or as a second signed record (then a new record kind and a gate change).
2. **A or B** for the drafting agent, and whether D, two models, is wanted from the start.
3. **Whether the drafting agent may propose several tasks for one requirement** (a plan, FR-041), approved one by one, or exactly one task per intent in B.2.
4. **Where the intent is written:** the terminal only, or also a field in the command center, which would be its third writing route beside approve and reject (FR-164 says read-only but for those two).
5. **The names:** `factory intent`, the folder `.factory/intents/`, the branch prefix `draft/`.
6. **B.2b**, non-Python projects, as its own step after B.2, or folded into B.2.

## Accepted by

Mazen Khamis, 10 Dec 2026
