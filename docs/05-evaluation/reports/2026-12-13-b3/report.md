# Report: step B.3, plans, correction attempts, graded approvals, the command center (wp/b3-*)

Five stacked work packages of 13 Dec 2026, one branch and one draft pull request each, every package green on the whole suite before its push. The base of each pull request is the branch before it, so each diff shows one package; merging them in order (#91 first) gives `main` the whole step. Everything is a proposal under RC-015 and ADR-0019 (both proposed): nothing accepted was changed, nothing of it reaches a project before the owner accepts the records and ships the files (section 7).

| Package | Branch | Pull request | Base |
| --- | --- | --- | --- |
| 0, the decisions as documents | `wp/b3-decisions` | https://github.com/Mazen-Khamis/AI-Software-Factory/pull/91 | `main` |
| 1, the plan record, its approval, the budget | `wp/b3-plan` | https://github.com/Mazen-Khamis/AI-Software-Factory/pull/92 | `wp/b3-decisions` |
| 2, running a plan, correction attempts, pause and resume | `wp/b3-attempts` | https://github.com/Mazen-Khamis/AI-Software-Factory/pull/93 | `wp/b3-plan` |
| 3, grades in the core and the gate, sessions bound to plans | `wp/b3-grades` | https://github.com/Mazen-Khamis/AI-Software-Factory/pull/94 | `wp/b3-attempts` |
| 4, the command center, this report | `wp/b3-center` | https://github.com/Mazen-Khamis/AI-Software-Factory/pull/95 | `wp/b3-grades` |

## What the owner must decide or do first

1. **Accept or change RC-015 and ADR-0019.** Both stay proposed; the packages build on them. The texts an acceptance needs in accepted records (vision H3, ADR-0013 points 3 and 6, FR-171, SR-047, CR-024) are in section 8; nothing of them was changed (rules 2 and 3 of `AGENTS.md`).
2. **Merge the stack in order** (#91, #92, #93, #94, #95), each after review. Package 4 fixes a defect of package 2 (`Merge._change` looked for the pull request of a correction attempt under the attempt's own run instead of the branch it continues, so a corrected change could not be approved or merged); until #95 is in, a correction attempt that passes cannot be merged. Merging #93 or #94 alone therefore works only for plans without a correction attempt.
3. **Ship six changed project files to trusscalc** (ADR-0008, point 5; section 7 has the steps). Until then trusscalc's drafting job knows no plan, its agent job cannot continue a task branch, its result carries no `failed_tests`, and its gate counts no grade-1 approval.
4. **Decide the policy of trusscalc** before the live acceptance: a signed `.factory/policy.yaml` with `approves: [change, plan-change]` and `plans: all` (or the plan's identifier) is what lets the core merge grade 1 in a session. Without it everything of B.3 works, but every passed change waits for the owner.
5. **Three choices the agent made** that the owner may reverse (each is one small change): the gate does not re-check the budget (SR-052 as worded lists none; the core checks it before every start and before every grade); a human approval in a session never carries a grade (grade 2 is derived, not written); pause and resume are written with the recording key and need a present person at the terminal, and the command center only prepares them as text (IR-028 allows one write, the decision on a change).

## 0. Package 0: the decisions as documents (`wp/b3-decisions`, #91)

**Read first.** ADR-0019 reworded to the owner's six answers of 13 Dec 2026, status proposed, "Accepted by" open; RC-015 reworded (FR-181 to FR-184, SR-052, IR-032). The deviation from the vision's H3 ("after two failed correction attempts" versus up to three) is named in the ADR, decision 2; the vision is untouched.

**Built.** Documents only: `docs/03-architecture/adr/ADR-0019-plans-and-graded-approvals.md`, row RC-015 of `docs/02-requirements/changes.md`.

**Decisions.** A change of the plan file lapses the whole plan approval (raising a budget is a new signature). `attempts.max` counts correction attempts (up to 3 means up to four runs of a task). Pause and resume with the recording key, at the word of a present person.

**Checks.** Suite `1735 passed, 15 skipped in 186.73s`; actionlint, protected files, gate copy, packages: ok. Diff 2 files, +74/−64.

## 1. Package 1: the plan record, its one approval and the budget (`wp/b3-plan`, #92)

**Read first.** A plan is an artifact `plans/PLN-….yaml` (schema `factory/plan/1`) on the default branch with `summary`, `tasks` (each with purpose, requirement, allowed paths, acceptance tests, `after`), `attempts.max` (0 to 3) and `budget` (minutes, estimated cost, basis). Its approval is the existing approval of states with the field `plan`, covering the frame, the plan and the requirement, the task and the tests of every task; a changed task lapses that task's cover only, a changed plan lapses the whole approval. The budget is derived by the core from the tasks' limits and the recorded runs (`plan.budget_for`), never by the drafting agent.

**Built.** `src/factory/plan.py`; `factory approve plan PLN-… [--from draft/TASK-…]` (shows the summary first, one signature of the human key); `factory plan status PLN-…`; the drafting agent writes a plan when the intent asks for several tasks (the core reserves the identifier; the shipped `draft_job.py` and `factory-draft.yml` gain the input `plan`); the budget check before every start with the blocker `budget_exceeded`; schemas `factory-plan-1`, approval `plan`, CLI schemas; `record-formats.md`, `command-line.md`.

**Decisions.** The identifier has the form of a record identifier, reserved by the core when the intent is written. The budget check is strict `>`. A plan's later tasks may share the first requirement or bring their own.

**Checks.** Suite `1749 passed, 15 skipped in 202.54s`; the four checks ok. Diff 30 files, +2089/−113 (generated schemas +715).

## 2. Package 2: running a plan, correction attempts, pause and resume (`wp/b3-attempts`, #93)

**Read first.** `factory plan run PLN-…` works a plan off: tasks in order, each after its `after` tasks are merged, side by side only where allowed paths do not overlap (FR-184), one coding agent per task on its own branch; it follows runs and verifications, starts correction attempts, and stops at a pause, at the budget and at every blocker. A failed verification of a plan task writes evidence `failed` and no blocker; the next attempt continues the same task branch and pull request (owner's decision 5), at most `attempts.max`, never beyond `limits.runs`; its work order names the failed acceptance tests and nothing of the verifier's environment; the last failure writes `attempts_exhausted` (or `run_limit`). A passed change whose base the default branch left is restarted as a routine step (FR-032, FR-184). `factory plan pause PLN-… --reason` and `factory plan resume PLN-…` write the new record `plan-control` (`plan-controls/PLC-….yaml`, recording key, present person); while paused, `run`, `plan run` and `merge` refuse everything of the plan. A task outside a plan keeps B.2's behaviour.

**Built.** `src/factory/cli/plan_run.py` (one look at the records: what to advance, verify, start, and why the plan stops), `plan run/pause/resume` in `commands.py`, `plan.follow_up`, `runs.py` (parallel starts, FR-184 refusal), `verification.py`, `task_branch.py` (a continuation commits on the head of the existing branch), the shipped `agent_job.py` (output `checkout`), `factory-agent.yml` (`ref: ${{ steps.order.outputs.checkout }}`), `make_result.py` (`failed_tests`), `merge_rule.py` and the gate copy (plan-control path and role, `run_ref` of a continued branch), schemas (work order `attempt`/`after`/`continues`, run `attempt`/`after`, blocker `attempts_exhausted`, result `failed_tests`, `factory-plan-control-1`), docs, `tests/unit/test_plan_run.py`.

**Decisions.** `plan run` holds no state: it re-reads the records at every tick and stops as soon as nothing is in flight and nothing started. Refusals that write nothing come before the budget blocker. CR-024 (one run at a time) is relaxed for one case: two tasks of one approved plan with disjoint allowed paths (section 8).

**Checks.** Suite `1761 passed, 15 skipped`; the four checks ok. Diff 47 files, +1527/−81 (two commits).

## 3. Package 3: grades in the core and the gate, sessions bound to plans (`wp/b3-grades`, #94)

**Read first.** Grade 1 exists and only here: inside an open session whose policy says `approves: [change, plan-change]` and names the plan in `plans`, and whose grant names the plan (`factory session open --plan PLN-…`), `plan run` approves a routine change of a plan task with the session key by itself and merges it; the record names `plan`, `grade: 1` and every criterion as checked (`criteria`). Everything else is grade 2 and waits for the human, with the failed criterion named. The nine criteria are fixed in `merge_rule.GRADE_CRITERIA` and the approval schema: `evidence_passed_for_head`, `plan_approval_covers_task`, `within_allowed_paths`, `within_budget`, `no_dependency`, `no_acceptance_test`, `no_workflow_file`, `nothing_under_factory`, `no_state_file`. The gate (SR-052) counts a graded approval only if it is signed by a session key with grade 1 and every criterion, the policy allows `plan-change` for the plan, the grant names the plan, the plan approval the work order started from is a human's, lies before it and covers the task at its current states, and the files of the pull request (asked from GitHub) pass the six path criteria. The path lists fail closed (second commit, after an automated security review): anything under `.github/`, test setup files (`conftest.py`, `pytest.ini`, `tox.ini`, `noxfile.py`, `.gitattributes`), `requirements*`/`constraints*` lists and `.gitmodules` are no routine change. "What is never automated" (ADR-0019, decision 6) has one test per item in `tests/unit/test_merge_rule_grades.py`, each proving the core refuses and the gate does not count it under a policy that allows a session everything a policy can allow.

**Built.** `src/factory/grades.py` (`grade_change`), `merge.approve_change(..., graded=)`, `commands.plan_run` (grades, approves grade 1, merges one change per look and re-reads the default head), `session open --plan` (refused with `policy_without_plan` if the policy does not allow it), `session.py` (`Policy.approves/plans/allows_plan`, grant `plans`), `merge_rule.py` and the gate copy (`path_criteria`, `_grade_problems`, `_cover_gaps`, `GhCommand.pull_request_files`), `verification.GitHub.pull_request_files`, schemas (approval `grade`/`criteria` with rules, grant `plans`, policy `plans` required with `plan-change`), fixtures, docs.

**Decisions.** The plan approval the gate checks is the work order's `starts_from.approval` with the same `plan`. An acceptance test is a path the task names or anything under `tests/acceptance/`. A human approval given in a session stays ungraded; the schema and the gate refuse a `grade` on a human-signed approval. A `session open --plan` the policy does not allow is refused entirely (no key made). `plan.money` became public for `grades.py`.

**Checks.** Suite `1826 passed, 15 skipped in 293.21s`; the four checks ok. Diff 35 files, about +1470/−70.

## 4. Package 4: the command center (`wp/b3-center`, #95)

**Read first.** The command center shows plans, the chain of attempts under each task, the grade of every approval and the budget, read-only, in both frontends. The contract gained one read resource, `GET /v0/projects/{project}/plans` (`listPlans`, schema `plans.schema.json`, fixtures `plans.{normal,warning,empty,error}.json`), built from the new reading command `factory plan list --json`; the resource `session` now carries the plans the grant names and what the policy approves. Pause and resume are **prepared as commands**, not clicks: IR-028 allows one write, the decision on a change, and the contract (section 6) says a start or stop needs its own decision; the core delivers the text of `plan pause` and `plan resume` per plan, the old frontend shows it beside each plan with a copy button, `/next` shows it in the plan card and in the command dock (Studio: "Pause plan", "Resume plan", with the plan identifier). IR-032's audit list is there: the Decisions screen shows what waits for the human first, then "Approved by the plans, read it" (every grade-1 approval with task, run and time); `/next` shows the same under the queue.

**Built.**
- Core: `factory plan list` (reads only) and, per task of `plan status` and `plan list`, `runs`: the chain of attempts (run, attempt, the run it followed, outcome, phase, verification, the approval of its change with its grade, who signed it and when); per plan `paused`, `commands`, `approved_by_plan`. The `approvals` of a run in `overview`, `status` and `chain` carry `grade`; the project table shows `APR-… (grade 1)`.
- Server: `resources.plans`, route `/v0/projects/{project}/plans`, `resources.session` with `plans`, `approves` and policy `plans`.
- Contract: `openapi.json`, `schemas/plans.schema.json`, `schemas/session.schema.json`, `schemas/envelope.schema.json` (resource `plans`), fixtures, `mock/cases.json`, `contract.md`, `core-mapping.md`, `frontend-handoff.md`, `future-api.md` (the steps `pause` and `resume` of the command dock).
- Old frontend: screen Plans (`static/screens/plans.js`, nav glyph PL, key 9), the audit panel of Decisions, `app.js` hands each screen the projects it may need.
- `/next`: `Plans.tsx` (plan cards, attempts table, audit list, prepared commands), `App.tsx` (screen Plans, the audit under Decisions), `Studio.tsx` and `future/api.ts` (pause and resume), `data.ts`; `dist/` rebuilt in the container (`npm run build`, `npm test`: 50 cases).
- Export (`factory export --public`): the snapshot holds the Plans screen and the answer `plans` of the project; its prepared commands are taken out like every other command (the fields may be null, schema and `/next` know it).
- Fix: `Merge._change` finds the pull request of a continued task branch (`branch_name(order)`), found by the new test that approves a corrected attempt.
- Tests: `tests/unit/test_plan_center.py` (IR-032, FR-182, FR-183, FR-164): `plan list` answers the chain and the grade; the live adapter serves `plans` and the session's plans without GitHub and writes nothing; fixture, projection and both frontends prepare pause and resume and send no write.
- Run: `factory serve --mock --port 8135`, open `http://127.0.0.1:8135/#/plans` and `http://127.0.0.1:8135/next#/plans`; live: `factory serve` in a project with a plan.

**Decisions.** One resource `plans` per project rather than one per plan: the frontends show every plan of a project at once and the inbox audit needs them all. The Factory overview does not yet count open plans (ADR-0019 names it; not in the brief's four items); the frontends count them on the Plans screen. The number keys of the old frontend now reach nine screens.

**Uncertain or not done.** The overview's count of open plans; a Plans row in the inspector of the old frontend (the Plans screen links tasks and runs into the existing inspector instead). The `/next` build was checked in the agent's container only (`test_next.py` rebuilds it byte for byte in CI).

**Checks.** Whole suite in the container with four workers (`python -m pytest -n 4`): `1833 passed, 15 skipped in 363.32s`, with one failure of `test_next.py` (the rebuilt bundle), fixed and rerun green with `test_plan_center.py`, `test_export.py` and the conformance tests (`84 passed`).. `actionlint` on both workflow folders: ok. `tools/check_packages.py`: ok. `tools/make_gate_script.py --check`: ok. `tools/check_protected_files.py origin/main HEAD`: no finding. `npm run build` and `npm test` in the container: built, 50 passed. Diff 53 files, +2373 / −91 against `wp/b3-grades`..

## 5. What is never automated: the tests

`tests/unit/test_merge_rule_grades.py`, under a policy `approves: [change, plan-change], plans: all`: 1 the approval of states (the terminal is needed; a session-signed approval of states makes the records invalid), 2 a decision of a blocker, 3 the resumption of a paused plan (a session-signed plan-control is refused; a paused plan starts and merges nothing), 4 an owner change signed with a session key, 5 to 7 the policy, the frame, the list of signers (criterion `nothing_under_factory`), 8 a new dependency, 9 an acceptance test, a workflow file, anything under `.factory/`, 10 raising a limit, the attempts or the budget (`no_state_file`), 11 a merge without passed evidence for exactly the head (gate and core), 12 an approval outside an open session or after its time (and a human approval with a grade), 13 continuing a plan after the human paused or ended it (also with a copy of the session key), 14 a plan read and approved on the human's behalf.

## 6. Acceptance tests of ADR-0019 and where they are

| AT | Test |
| --- | --- |
| AT-1, AT-2 (plan approval, lapse of one task) | `tests/unit/test_plan.py` |
| AT-3, AT-4 (attempts, run limit) | `tests/unit/test_plan_run.py` |
| AT-5 (grade 1 signed and counted) | `tests/unit/test_grades.py` |
| AT-6 (no session that covers the plan) | `tests/unit/test_grades.py`, four variants |
| AT-7 (a criterion fails: grade 2, named) | `tests/unit/test_grades.py` |
| AT-8 (the gate refuses a grade-1 approval that fails SR-052) | `tests/unit/test_merge_rule_grades.py` |
| AT-9, AT-10 (parallel tasks, overlap refused) | `tests/unit/test_plan_run.py` |
| AT-11 (budget) | `tests/unit/test_plan.py`, `tests/unit/test_grades.py` |
| AT-12 (pause) | `tests/unit/test_plan_run.py` |
| AT-13 (the demonstration) | section 9, run by the owner |
| IR-032 (the command center) | `tests/unit/test_plan_center.py` |

## 7. Shipped files that changed, and the ADR-0008 steps for trusscalc

Six files under `src/factory/project_files/` changed across the packages (`git diff --stat origin/main..wp/b3-center -- src/factory/project_files`):

| File in trusscalc | Package | What changed |
| --- | --- | --- |
| `.factory/agent/draft_job.py` | 1 | the input `plan`: the drafting agent writes `plans/PLN-….yaml` with the tasks when the intent header reserves a plan |
| `.github/workflows/factory-draft.yml` | 1 | the input `plan` handed to the job |
| `.factory/agent/agent_job.py` | 2 | output `checkout`: a correction attempt checks out the head of the branch it continues; the manifest names that commit |
| `.github/workflows/factory-agent.yml` | 2 | step "Check out the commit the work order starts from", `ref: ${{ steps.order.outputs.checkout }}` |
| `.factory/verify/make_result.py` | 2 | `failed_tests` (at most 50 names) in `result.json`, so a correction attempt is told what failed |
| `.factory/gate/approval_gate.py` | 2, 3 | plan-control path and role; `run_ref` of a continued branch; SR-052: grade-1 approvals, `plan-change` policies, the changed files of the pull request |

The steps, exactly as ADR-0008 point 5 words them, done by the owner alone on the owner's machine after the stack is merged into `main`:

1. Take the six files from the merged commit of the factory repository and note that commit (`<factory commit>`); note the head of trusscalc's default branch before the exception (`<head before>`): `git -C <trusscalc> rev-parse origin/main`.
2. In trusscalc's protection rule of the default branch lift "Do not allow bypassing the above settings", and nothing else.
3. Commit exactly the six files, signed with the human key, with a message that names `<factory commit>` and `<head before>`, and push: for example `git commit -S -m "Shipped files of the factory at <factory commit>; head before <head before>"`.
4. Set "Do not allow bypassing the above settings" again at once.
5. Check with the core: `factory shipped --before <head before> --factory <factory commit>`; it must say that the default branch is exactly one commit ahead, signed with a human key on the list, changing only shipped files, each equal to the factory's version, and that the protection rule is complete. Keep the output with the verification record. The commit changes the frame state: the next start needs a new approval of the states (for a plan, a new `approve plan`).

Then the policy: an owner change (`owner/…` branch, `factory merge owner`) that puts `.factory/policy.yaml` with `approves: [change, plan-change]`, `plans: all` (or the plan's identifier), `tasks: all`, `max_hours: 4`, `max_approvals: 10` and its signature `.factory/policy.yaml.sig` (namespace `factory-policy`, the human key) on `main`.

## 8. Texts for the owner to apply on acceptance (accepted records, not changed here)

The wording of vision H3, ADR-0013 points 3 and 6, FR-171 and SR-047 is in the description of #91 (section 3 there) and unchanged. Two additions from the later packages:

- **CR-024** ("at most one agent run or verification run managed by the factory may be executing at a time"): with RC-015 it needs the exception "except two or more tasks of one approved plan whose allowed paths do not overlap, each on a branch of its own (FR-184)". Until then `plan run` deviates from CR-024 for exactly this case.
- **ADR-0013, point 4** (the conditions the gate checks for a session approval): add "and, for an approval of grade 1 under a plan, the conditions of SR-052" so that the gate's rule and the record agree.

## 9. Plan for the live acceptance (AT-13), run by the owner

Preconditions: the stack merged; the six files shipped (section 7); the policy with `plan-change` on trusscalc's `main`; `factory doctor` green; the owner's keys in place as for B.2.

1. **One intent that yields a plan of three tasks, two of them parallel.** In the trusscalc clone:
   ```
   factory intent TASK-0007 "Three steps, as one plan. First, compute the axial force of every member of a statically determinate planar truss (new module src/trusscalc/forces/). Second, independently, compute the reaction at every support from the loads alone (new module src/trusscalc/reactions/). Third, after both, print one report that lists the member forces and the reactions in a table (new module src/trusscalc/report/). Each step is a task of its own with its own acceptance tests under tests/acceptance/; the first two touch no common file."
   ```
   Answer the drafting agent's questions with `--answers`; the draft branch then holds `plans/PLN-….yaml` with three tasks: the first two with disjoint allowed paths (`src/trusscalc/forces/`, `src/trusscalc/reactions/`), the third with `after` naming both. Check the summary at the top of the plan, then `factory approve plan PLN-… --from draft/TASK-0007` (two confirmations, the human key).
2. **Provoke one correction attempt.** Before approving, edit the draft's acceptance test of the second task so that it checks one detail the task's description does not name (for example the sign convention of a reaction, or a rounding to three decimals the test fixes but the task text leaves open), and keep the task text as it is; then approve. The first attempt of that task will fail its verification on exactly that test; `plan run` starts attempt 2 on the same branch with the failed test named in the work order (`attempt: 2`, `after: RUN-…`), and the agent reads the test and fixes it. `factory plan status PLN-…` shows `attempts 2` for that task; the command center shows both runs under the task.
3. **One grade-1 merge in a session.** `factory session open --plan PLN-…` (human key once; refused if the policy does not name the plan), then `factory plan run PLN-… --poll 30`. The two parallel tasks run side by side; the first passed change is graded: every criterion holds, the core approves it with the session key (`approvals/changes/<head>/APR-….yaml` with `plan`, `grade: 1`, `criteria`) and merges it; the second passed change is restarted on the new base (FR-184), runs again and is merged the same way; the third task starts after both, passes and is merged. Watch `http://127.0.0.1:<port>/#/plans` or `/next#/plans`: the chain of attempts, "grade 1 · signed by the core in a session", the budget used; Decisions shows the audit list "Approved by the plans, read it". `factory session close` at the end.
4. **Optional, grade 2:** let one task's change touch `pyproject.toml` or a file under `tests/acceptance/`: `plan run` names the criterion (`no_dependency`, `no_acceptance_test`) and waits; the owner approves by click or command, as today.
5. **Record** the run as VR-021 in `verification.md` (the owner's file): the records written, the gate's checks on GitHub, and what differed from this plan.
