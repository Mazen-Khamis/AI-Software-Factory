# Report: steps B.5 and B.4, project agent teams and the General Manager (wp/b5-*, wp/b4-*)

Stacked work packages of 14 and 15 Dec 2026, one branch and one draft pull request each, every package green on the whole suite before its push. The base of each pull request is the branch before it, so each diff shows one package; merging them in order (#97 first) gives `main` the whole step. Everything is a proposal under RC-016 and ADR-0020 (both proposed): nothing accepted was changed, nothing of it reaches a project before the owner accepts the records and ships the gate file (section 7).

| Package | Branch | Pull request | Base |
| --- | --- | --- | --- |
| 0, the decisions as documents | `wp/b5-decisions` | https://github.com/Mazen-Khamis/AI-Software-Factory/pull/97 | `main` |
| 1, the framework of roles | `wp/b5-roles` | https://github.com/Mazen-Khamis/AI-Software-Factory/pull/106 | `wp/b5-decisions` |
| 2, the Reviewer | `wp/b5-reviewer` | https://github.com/Mazen-Khamis/AI-Software-Factory/pull/107 | `wp/b5-roles` |
| 3, the Security Engineer | `wp/b5-security` | https://github.com/Mazen-Khamis/AI-Software-Factory/pull/108 | `wp/b5-reviewer` |
| 4, the command center, this report | `wp/b5-center` | https://github.com/Mazen-Khamis/AI-Software-Factory/pull/109 | `wp/b5-security` |

Step B.4 (packages 5 to 7, the General Manager) follows on `wp/b4-decisions`, `wp/b4-gm` and `wp/b4-center`, stacked on package 4; section 10 says how far it came. This report is written in package 4 and extended in the last B.4 package reached.

## What the owner must decide or do first

1. **Accept or change RC-016 and ADR-0020.** Both stay proposed; the packages build on them. The six open points of ADR-0020 are each answered by a recommendation the packages follow (section 8); every one is reversible by a small change. The rewordings of accepted records an acceptance needs (FR-183, SR-051, SR-052) are named in the ADR and in section 8; nothing of them was changed (rules 2 and 3 of `AGENTS.md`).
2. **Set the model access of the reviewing roles** in `config.toml` before the first live `plan run`: `[roles.reviewer]` and `[roles.security-engineer]`, each with `model`, `provider` (`anthropic` or `openai`) and `credential` (the name of an environment variable or the path of a file that holds a key of its own, never the key and never `ANTHROPIC_API_KEY` or `FACTORY_ASSISTANT_API_KEY`). Without them, beside a live coding agent, `plan run` refuses the role run and the change waits for the owner as grade 2 with the reason.
3. **Merge the stack in order** (#97, #106, #107, #108, #109), each after review.
4. **Ship one changed project file to trusscalc** (`.factory/gate/approval_gate.py`; ADR-0008 steps in section 7). Until then trusscalc's gate refuses every approval of grade 1 the core signs after this step, because it does not know the tenth criterion and the two new record paths.
5. **Decide whether the Security Engineer's word list is wide enough** (ADR-0020, open point 2). Today a plan whose tasks say nothing of authentication, input, the network, secrets or dependencies gets no Security Engineer. One word in `roles.py` widens the rule.

## 0. Package 0: the decisions as documents (`wp/b5-decisions`, #97)

**Read first.** ADR-0020 words the six decisions of 14 Dec 2026: the catalog of roles, the selection by fixed rules, records as the only way roles work together, no role approves or starts anything, the Reviewer on another model than the Implementer, every role run in the budget. RC-016 proposes FR-185 to FR-187, SR-053 and IR-033 and names the rewordings an acceptance needs.

**Built.** Documents only: `docs/03-architecture/adr/ADR-0020-project-agent-teams.md`, row RC-016 of `docs/02-requirements/changes.md`.

**Decisions.** Severities `blocking`, `should`, `note`; only `blocking` requests changes. A review names the head it reviewed; a new head is reviewed again. The Analyst, the Planner and the Test Designer stay the one drafting job of ADR-0016. The budget estimate adds one role run per reviewing role per expected run.

**Checks.** Suite `1833 passed, 15 skipped in 367.93s`; actionlint, protected files, gate copy, packages: ok. Diff 2 files, about +130 lines.

## 1. Package 1: the framework of roles (`wp/b5-roles`, #106)

**Read first.** The catalog is data (`src/factory/roles.py`, `factory roles`): fourteen entries with purpose, reads, writes, never-sees, the rule in words and whether the factory runs the role yet. The core writes `team` into a drafted plan by the rules (`roles.select`), with the reason of each role, and `approve plan` refuses a plan whose team differs from the rules (item 5). A role run is a record `role-runs/RR-….yaml` with its inputs, the model asked and reported, the credential by name, the records it wrote and its usage; a review is a record `reviews/REV-….yaml` with findings and a verdict. The runner (`role_runs.RoleRunner`) builds exactly the inputs of the role's scope, scans them for the forms of a secret, refuses a credential that names the owner's keys and refuses the Implementer's model.

**Built.** `roles.py`, `role_runs.py`, the test role adapter (`adapters/scripted_role.py`), `plan.py` (team in the summary, role runs in `used_budget` and `budget_for`), `draft.py`, `records.py` and `records_branch.py` (kinds, paths, roles of the signing key), `config.py` (`[roles.<role>]`), schemas and fixtures, docs, `tests/unit/test_roles.py` (AT-1 to AT-4, AT-10, AT-11, items 1, 2, 5 to 10 and 12).

**Decisions.** A plan without `team` is refused by `approve plan` until it holds the team the rules give. The rules match words with plural and verb endings; a word of the goal counts for the whole plan. The Reviewer's inputs come from the project repository and the records branch, never the work order, the run record, the trace or the usage.

**Checks.** Suite `1847 passed, 15 skipped in 394.05s`; the four checks ok. Diff 33 files, +1815/−45.

## 2. Package 2: the Reviewer (`wp/b5-reviewer`, #107)

**Read first.** `plan run` runs every reviewing role of the team that has no review for the head yet, after the passed verification and before the grade; a review `ok` is one criterion of ten (`no_blocking_finding`) and approves nothing; `changes_requested` makes the change grade 2 or, within `attempts.max`, starts a correction attempt whose work order carries the findings (`review: REV-…`). The gate (`merge_rule.py` and its shipped copy) requires the reviews of the team's reviewing roles before a grade 1 approval and refuses one with a review that requests changes. A provider adapter for the messages API of `anthropic` and `openai` (`adapters/http_role.py`, standard library only, the key read at request time from a variable or a file, never logged).

**Built.** `merge_rule.py` and the gate copy, `grades.py` (`review_state`), `plan.py` (`latest_reviews`, `follow_up` after a review), `cli/plan_run.py`, `cli/commands.py` (`_reviewed`, `_perform_role`, `_role_access`, `_role_adapter`), `role_runs.py` (`TEST_ACCESS`, the secret check of a credential), `adapters/http_role.py`, `cli/activity.py` (events of plan control, role runs and reviews), schemas (approval criteria, work order `review`, CLI event kinds, contract id patterns and event enums), docs, `tests/unit/test_reviewer.py` (AT-5 to AT-7, AT-9, items 3, 4, 7, 11, the HTTP adapter with a fake sender), `tests/unit/test_merge_rule_grades.py` (AT-8), `tests/helpers/cli_project.py`.

**Decisions.** The Reviewer runs with or without a session; without one the change waits for the owner with the review shown. The HTTP adapter uses the standard library, not a provider SDK (rule of the readable-code skill: no new dependency; and one adapter for both providers). `attempts.max` is shared between failed verifications and reviews. A refused role run leaves no record; the reason is in the steps of `plan run` and in the waiting text of the inbox. The contract of the command center was extended in this package because the overview must stay valid with the new record kinds.

**Checks.** Suite `1860 passed, 15 skipped in 455.95s`; the four checks ok. Diff 33 files, +626/−46.

## 3. Package 3: the Security Engineer (`wp/b5-security`, #108)

**Read first.** The second reviewing role is built: selected by the rules where a task or its paths speak of authentication, a password, a session, a token, a secret, a credential, a permission, the network, HTTP, a request, a socket, an upload, parsing or validating input, or a dependency, or a dependency file lies within the allowed paths. It reads what the Reviewer reads plus the dependency files of the head, writes a review with findings and a verdict, blocks grade 1 the same way; the gate's list of reviewing roles gains it, so the shipped gate copy changed again.

**Built.** `roles.py` (`built=True`), `merge_rule.py` (`REVIEWING_ROLES`) and the gate copy, `command-line.md`, `tests/unit/test_security_engineer.py` (selection with the reason, both reviews before the approval with `dependency_files`, blocking by the Security Engineer alone, the gate without its review, a plan without security words), small changes of `test_plan_run.py`, `test_roles.py`, `test_reviewer.py`.

**Decisions.** Selected by the rules, not for every plan (open point 2). Its instruction is the generic one of a reviewing role with its purpose. One configuration shape for both roles.

**Checks.** Suite `1864 passed, 15 skipped in 463.27s`; the four checks ok. Diff 8 files, +90/−9.

## 4. Package 4: the command center (`wp/b5-center`, #109)

**Read first.** The command center shows, read-only in both frontends, the team of every plan as the rules chose it (role, specialisation, the reason, whether the factory runs it), under each attempt the reviews of its head (role, verdict, the count of findings, the model the role run reported) and every finding (run, role, severity, path, text), and the count of role runs in the budget used. The contract gained no operation: the resource `plans` carries three more read fields (`team`, `runs[].reviews`, `used.role_runs`), each marked Proposed with RC-016 and IR-033. Nothing configures a team, nothing writes a review.

**Built.**
- Core: `plan.used_budget` counts `role_runs`; `plan status` and `plan list` answer `team` and, per attempt, `reviews` (`commands._team_rows`, `_review_rows`).
- CLI schemas (`tools/make_cli_schemas.py`, `schemas/cli/plan-list.schema.json`, `plan-status.schema.json`).
- Contract: `schemas/plans.schema.json`, `openapi.json`, `contract.md`, `core-mapping.md`, fixtures `plans.normal.json` and `plans.warning.json`.
- Old frontend: `static/screens/plans.js` (team table, reviews column, findings table per task).
- `/next`: `Plans.tsx` (team table, reviews column, findings list, role runs in the budget line), rebuilt `dist/` (reproducible, checked by `test_next.py`).
- Tests: `tests/unit/test_plan_center.py` (AT-12 of ADR-0020 beside IR-032): `plan list` answers the team and the review of the graded attempt with its role run and model; the fixture is what the projection delivers; both frontends read the new fields and write nothing.
- Run: `factory serve --mock --port 8135`, open `http://127.0.0.1:8135/#/plans` and `http://127.0.0.1:8135/next#/plans`; live: `factory serve` in a project with a plan.

**Decisions.** The reviews hang under the attempt they belong to rather than in a resource of their own: the chain of attempts is where the owner reads what happened to a change, and the contract stays at one read resource per project. The model of a review is the one the role run reported, so the owner sees that the Reviewer's model differs from the Implementer's. The role run records themselves are not listed as a table: their identifier is on each review and the inspector of the chain shows every record.

**Uncertain or not done.** No screenshots: the container has no browser installed (`npx playwright install chromium` in `src/factory/center/next` would add one); the owner sees both screens with the mock server above. The overview does not count open reviews. The events of role runs and reviews appear in the activity of the overview since package 2.

**Checks.** Suite `1864 passed, 15 skipped in 409.92s`; the four checks ok; the `/next` build and its 50 tests ok. Diff 20 files changed, 754 insertions(+), 43 deletions(-).

## 5. What is never automated: the tests

Each item of ADR-0020, point 7, has one test: items 1 and 2 (`test_roles.py`: a role holds no key and writes only its records, and the Implementer and the reviewing roles are refused anything else), item 3 (`test_reviewer.py`: `ok` without a session waits for the human), item 4 (`test_reviewer.py`: a review starts nothing but a correction attempt within the limits), item 5 (`test_roles.py`: a hand-edited team is refused by `approve plan`; the configuration holds no team), item 6 (`test_roles.py`: inputs are only the records and artifacts of the catalog), item 7 (`test_roles.py`, `test_reviewer.py`: the Reviewer never sees the trace, the run record, the usage, the instruction or the work order), item 8 (`test_roles.py`: the Test Designer reads requirement and task only), item 9 (`test_roles.py`: an input with the form of a secret and a credential of the owner's keys are refused), item 10 (`test_roles.py`, `test_reviewer.py`: the Implementer's model is refused before any request), item 11 (`test_reviewer.py`, `test_merge_rule_grades.py`, `test_security_engineer.py`: the gate counts no grade 1 without the team's reviews or with `changes_requested`, and the core signs none), item 12 (`test_roles.py`, `test_grades.py`: usage recorded and counted, a plan over its budget starts no role run).

## 6. Acceptance tests of ADR-0020 and where they are

| No. | Test |
| --- | --- |
| AT-1 | `test_roles.py`: the catalog in `factory roles` |
| AT-2 | `test_intent.py`, `test_roles.py`: the core writes the team and the reasons; `approve plan` signs them |
| AT-3 | `test_roles.py`, `test_security_engineer.py`: password, interface files, `docs/` select the roles with their reasons |
| AT-4 | `test_roles.py`: a hand-edited team is refused |
| AT-5 | `test_reviewer.py`, `test_security_engineer.py`: role run and review before the approval, inputs named |
| AT-6 | `test_reviewer.py`, `test_security_engineer.py`: `changes_requested` starts a correction attempt with the findings; the new head is reviewed again |
| AT-7 | `test_reviewer.py`: no attempt left, grade 2 with the findings, the human merges |
| AT-8 | `test_merge_rule_grades.py`, `test_security_engineer.py`: a forged review or a grade 1 approval without the reviews is refused |
| AT-9 | `test_roles.py`, `test_reviewer.py`: the Implementer's model is refused |
| AT-10 | `test_roles.py`, `test_grades.py`: role runs in `used`; over budget pauses |
| AT-11 | `test_roles.py`: the test role adapter |
| AT-12 | `test_plan_center.py`: team, role runs and reviews read-only in both frontends |

## 7. Shipped files that changed, and the ADR-0008 steps for trusscalc

One file under `src/factory/project_files/` changed across the packages (`git diff --stat wp/b5-decisions..wp/b5-center -- src/factory/project_files`):

| File in trusscalc | Package | What changed |
| --- | --- | --- |
| `.factory/gate/approval_gate.py` | 2, 3 | the record paths `role-runs/` and `reviews/` with the factory role as signer; the tenth criterion `no_blocking_finding`; the reviews of the team's reviewing roles (Reviewer, Security Engineer) must lie before a grade 1 approval and none may request changes (SR-052 as RC-016 rewords it) |

The steps, exactly as ADR-0008 point 5 words them, done by the owner alone on the owner's machine after the stack is merged into `main`:

1. Take the file from the merged commit of the factory repository and note that commit (`<factory commit>`); note the head of trusscalc's default branch before the exception (`<head before>`): `git -C <trusscalc> rev-parse origin/main`.
2. In trusscalc's protection rule of the default branch lift "Do not allow bypassing the above settings", and nothing else.
3. Commit exactly the file, signed with the human key, with a message that names `<factory commit>` and `<head before>`, and push.
4. Set "Do not allow bypassing the above settings" again at once.
5. Check with the core: `factory shipped --before <head before> --factory <factory commit>`; it must say that the default branch is exactly one commit ahead, signed with a human key on the list, changing only shipped files, each equal to the factory's version.

Until the file is shipped, the old gate refuses an approval with ten criteria ("unknown criterion"), so the core's grade 1 approvals after this step do not count in trusscalc; every change then waits for the owner's own approval, as before B.3.

## 8. Open points of ADR-0020, the recommendations followed, and texts for the owner

The six open points were each answered by the recommendation of the ADR: (1) the model name of the second provider is set once by the owner in `config.toml`, no default shipped; (2) the Security Engineer by the rules; (3) only `blocking` requests changes; (4) the reviewing roles run in the core's process on the owner's machine; (5) role runs do not count toward the approvals of a session; (6) reviews are not shown to the Implementer of the next task. Each is one small change if the owner decides otherwise.

Accepted records that an acceptance of RC-016 rewords, unchanged here: FR-183 (grade 1 has one more criterion, `no_blocking_finding`), SR-052 (the gate checks the reviews of the team before a grade 1 approval), SR-051 (the Reviewer's model differs from the Implementer's). The wording is in ADR-0020, points 4 and 5, and in the row RC-016.

## 9. Roles of the catalog still to be built

Built in B.5: Analyst, Planner and Test Designer (the drafting job of ADR-0016), the Implementer (the coding agent), the Reviewer and the Security Engineer; the Verifier is CI. Catalog entries with rules and scopes that refuse to run until built: Architect, UX/UI Designer, DevOps/Release, Performance Engineer, Accessibility Reviewer, Technical Writer; the General Manager comes with B.4. Each reviewing one is built as the Security Engineer was: `built=True`, its name in the gate's `REVIEWING_ROLES` if it may block, its inputs in `RoleRunner._inputs`, tests of selection and blocking. The drafting ones need a step of their own, because today the drafting job is one agent.

## 10. Plan for the live acceptance of B.5 in trusscalc, run by the owner

Preconditions: the stack merged; the gate file shipped (section 7); `[roles.reviewer]` and `[roles.security-engineer]` in `config.toml` with keys of their own (point 2 above); the policy of B.3 with `plan-change` on trusscalc's `main`; `factory doctor` green.

1. **One intent that yields a plan whose team has both reviewing roles.** In the trusscalc clone: `factory intent TASK-0008 "Two steps, as one plan. First, validate the input of the truss file: refuse a member that names a node the file does not define, with a message that names the member (src/trusscalc/input/). Second, after the first, report the count of refused members in the summary (src/trusscalc/report/)."`. The summary of the plan on the draft branch lists the team: Analyst, Planner, Test Designer, Implementer (backend), Reviewer and Security Engineer with the reason `TASK-0001 speaks of 'input'` (or 'validate'). `factory approve plan PLN-…` signs it.
2. **The first live review.** `factory session open --plan PLN-…`, then `factory plan run PLN-… --poll 30`. After the first passed verification the steps show `the Reviewer reviewed the head …: role run RR-…, review REV-…, verdict …` and the same for the Security Engineer; `factory plan status PLN-…` shows both reviews under the attempt with the model each role reported (different from the Implementer's). With both `ok` the core grades and merges; `factory chain TASK-0001` shows the role runs and the reviews before the approval, and the gate on GitHub passes.
3. **Provoke `changes_requested`.** Before approving the plan, leave a hint for the Reviewer in the second task's description, for example "keep the old counter untouched", and let the acceptance test demand the new one; or set `attempts.max: 1` and read the first review's findings. Expected: `changes requested by the Reviewer; a correction attempt follows`, a work order with `review: REV-…` and the findings in its instruction; after its passed verification the new head is reviewed again.
4. **The command center.** `factory serve`, open `/#/plans` and `/next#/plans`: the team table, the reviews column and the findings of the attempts.
5. **Record** the run as a verification in `verification.md` (the owner's file): the records written, the gate's checks on GitHub, the cost of the role runs in `used`, and what differed from this plan.

## 11. Observations for the owner (not caused by the packages)

- The container leaves one defunct `git` process per test that uses Git (PID 1 does not reap); a restart before each full run clears it.
- The whole suite with one worker per core ran the host out of memory on 14 Dec 2026; the runs of this session used three or four workers (`-n 4`) and took about seven to eight minutes.
