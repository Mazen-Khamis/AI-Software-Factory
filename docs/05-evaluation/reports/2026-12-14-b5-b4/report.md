# Report: steps B.5 and B.4, project agent teams and the General Manager (wp/b5-*, wp/b4-*)

Stacked work packages of 14 and 15 Dec 2026, one branch and one draft pull request each, every package green on the whole suite before its push. The base of each pull request is the branch before it, so each diff shows one package; merging them in order (#97 first) gives `main` the whole step. Everything is a proposal under RC-016 and ADR-0020 (both proposed): nothing accepted was changed, nothing of it reaches a project before the owner accepts the records and ships the gate file (section 7).

| Package | Branch | Pull request | Base |
| --- | --- | --- | --- |
| 0, the decisions as documents | `wp/b5-decisions` | https://github.com/Mazen-Khamis/AI-Software-Factory/pull/97 | `main` |
| 1, the framework of roles | `wp/b5-roles` | https://github.com/Mazen-Khamis/AI-Software-Factory/pull/106 | `wp/b5-decisions` |
| 2, the Reviewer | `wp/b5-reviewer` | https://github.com/Mazen-Khamis/AI-Software-Factory/pull/107 | `wp/b5-roles` |
| 3, the Security Engineer | `wp/b5-security` | https://github.com/Mazen-Khamis/AI-Software-Factory/pull/108 | `wp/b5-reviewer` |
| 4, the command center, this report | `wp/b5-center` | https://github.com/Mazen-Khamis/AI-Software-Factory/pull/109 | `wp/b5-security` |
| 5, ADR-0021 and RC-017 (B.4) | `wp/b4-decisions` | https://github.com/Mazen-Khamis/AI-Software-Factory/pull/110 | `wp/b5-center` |
| 6, the General Manager and its commands (B.4) | `wp/b4-gm` | https://github.com/Mazen-Khamis/AI-Software-Factory/pull/111 | `wp/b4-decisions` |
| 7, the proposals in the command center (B.4), the end of this report | `wp/b4-center` | https://github.com/Mazen-Khamis/AI-Software-Factory/pull/112 | `wp/b4-gm` |

Step B.4 (the General Manager) follows on the same stack: package 5 (`wp/b4-decisions`, #110), package 6 (`wp/b4-gm`, #111) and package 7 (`wp/b4-center`, #112); sections 12, 13 and 15 describe them, section 14 the live acceptance of B.4. All seven packages of the night are pushed. This report was written in package 4 and extended in packages 6 and 7.

## What the owner must decide or do first

0. **Accept or change RC-017 and ADR-0021** (B.4, sections 12 and 13): the General Manager runs on your machine from `factory gm run` and your own task scheduler, its proposals are unsigned files in your state folder, the model ranks and explains only what the core found, and it decides, signs, starts and merges nothing. Four open points with recommendations (schedule once a day; no proposals about the factory repository; a dismissed fact stays dismissed; budget proposals allowed). Set `[roles.general-manager]` with `model`, `provider`, `credential` and `limit` before the first run.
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

## 12. Package 5: ADR-0021 and RC-017, the General Manager (`wp/b4-decisions`, #110)

**Read first.** ADR-0021 words the owner's brief: a role of the framework of ADR-0020 above all projects; it reads the portfolio of every registered project and proposes; it decides, signs, starts and merges nothing, never sees a key, never writes an approval, a decision or an intent. Where it runs: on the owner's machine in the core's process (`factory gm run`), on demand and from the owner's task scheduler; not GitHub Actions (the portfolio exists only on the owner's machine; a workflow would need every project's records and a credential in the cloud; an agent may not change workflow files). The core finds the facts and prepares every command; the model ranks and explains; an answer that names what the candidates do not name is refused. Proposals are unsigned files in the owner's state folder. RC-017 proposes FR-188, FR-189, SR-054 and IR-034; nothing accepted is reworded.

**Built.** Documents only: `docs/03-architecture/adr/ADR-0021-general-manager.md`, row RC-017 of `docs/02-requirements/changes.md`.

**Decisions.** Option C1 for the proposals (files of the human's state, so a proposal may be about the portfolio itself and no key is involved); limits per run (`input_tokens` 60 000, `output_tokens` 4 000, `cost_usd` 1.00 compared with the reported cost); no candidates, no request.

**Checks.** Suite `1863 passed, 1 failed` (a link of the new ADR to a wrongly named file, fixed, reference tests rerun green); the four checks ok. Diff 2 files, +114.

## 13. Package 6: the General Manager and its commands (`wp/b4-gm`, #111)

**Read first.** `factory gm run` reads the portfolio as `factory portfolio` does (local clones only, no GitHub) and builds candidates: every item that waits with its age and the command the inbox prepared, a change whose review requests changes (kind `review`), a plan paused by a control (`plan resume`), a failed `doctor` (`doctor`), an open session with nothing waiting (`session close`), an unreadable registered project (`projects list`). The General Manager's own model (`[roles.general-manager]`: `model`, `provider`, `credential`, `limit`) ranks them and gives a reason; the core refuses an answer that names a candidate it did not give. The proposals and the run are files under `%USERPROFILE%\.factory\general-manager\` (schemas `factory/proposal/1`, `factory/gm-run/1`), unsigned. `factory gm proposals` lists them ranked with the prepared command as text; `factory gm dismiss PRP-…` marks one dismissed. `factory gm run --schedule` prints the line for the Windows Task Scheduler and for `cron` and runs nothing. A run over its cost limit is marked `over_limit`, and the next run refuses until the limit is raised.

**Built.** `src/factory/general_manager.py` (candidates, the request cut to the input limit and scanned for secrets, the check of the answer, the files), `role_runs.Ranking` and `RoleAdapter.propose`, the test role adapter (ranks oldest first; a prepared ranking for the tests) and the provider adapter (`RANKING_FORM`, `max_tokens` from the limit), the General Manager `built` in the catalog, the record kinds `GMR` and `PRP`, `config.py` (`limit` as a table of numbers in a role's table), `gm run`, `gm proposals`, `gm dismiss` in `commands.py` and `app.py` (reading commands that span the registry), schemas (`factory-gm-run-1`, `factory-proposal-1`, the CLI schemas of the three commands, the envelope), `command-line.md`, `record-formats.md`, `tests/unit/test_general_manager.py` (AT-1 to AT-8 of ADR-0021 and the items of "what is never automated"), the command lists of `test_cli.py` and `test_local_cache.py`, `test_roles.py`.

**Decisions.** The kinds of a proposal name what waits (`approval`, `decision`, `blocker`, `budget`, `review`, `setup`, `session`, `portfolio`), never an action, as the hard limit of the command center contract asks of every proposal kind. The age of an item comes from the time in the identifier of its record or run, else from the project's last activity. The test role adapter ranks by age and takes the fact as the reason, so the tests need no model. The reason of a proposal is cut to 600 characters. A candidate the model neither ranks nor leaves out is recorded as "not named by the model". The General Manager is not run by `RoleRunner` (which serves the reviewing roles of one project) but by its own module with the same contract of inputs, access and adapter. The "done" marking of a proposal whose item no longer waits (a mitigation named in the ADR) is not built: `gm proposals` shows the time of the last run instead.

**What is never automated, the tests.** (1) no key: `gm run` is a reading command; the test replaces every key path of the commands with an assertion and the files carry no signature; (2) starts nothing: the agent adapters and GitHub are replaced with assertions; (3) approves and merges nothing: the records branches and default branches of both projects are unchanged after a run and a dismissal; (4) writes nothing outside its folder: the registry and the clones are unchanged; (5) the commands are the core's: an answer with an unknown identifier is refused and leaves no proposal; (6) a candidate with the form of a secret stops the request; (7) the cost is bounded and recorded: `over_limit`, the refusal of the next run, the input limit leaving candidates out.

**Checks.** Suite `1876 passed, 15 skipped in 432.66s`; the four checks ok. Diff 27 files changed, 2115 insertions(+), 43 deletions(-), of which about 900 lines are generated schemas.

## 14. Plan for the live acceptance of B.4, run by the owner

Preconditions: the stack merged; `[roles.general-manager]` in `config.toml` with `model`, `provider` (`anthropic` or `openai`), `credential` (a variable name or a file path of a key of its own) and, if wanted, `limit`; at least trusscalc registered (`factory projects list`).

1. `factory gm run`: the first line names the registry; the run says `completed`, the count of candidates and proposals; the table shows the proposals ranked with their commands. `factory gm proposals` shows the same; the files lie under `%USERPROFILE%\.factory\general-manager\`.
2. Read one reason and run its command yourself (for example `factory approve change RUN-… --project "…"`); run `factory gm run` again: the fact is gone from the candidates.
3. `factory gm dismiss PRP-…` for one proposal; `factory gm proposals` hides it, `--all` shows it.
4. `factory gm run --schedule`, and put the printed line into the Task Scheduler if a daily run is wanted.
4a. `factory serve` without a project, open the command center: Mission Control shows the panel "General Manager" with the same proposals ranked, each with fact, reason, evidence links, the command and the dismiss command as text; `/next` shows them under "General Manager" on the overview. Run `factory gm dismiss PRP-…` in a terminal: the page updates within the interval of the event stream without a refresh. Nothing on the page runs or dismisses anything.
5. Record the run as a verification in `verification.md` (the owner's file), with the reported cost of the run from the run file.

## 15. Package 7: the proposals in the command center (`wp/b4-center`, #112)

**Read first.** The contract already had the resource `proposals` (`GET /v0/proposals`, Proposed, for the interface's and the assistant's proposals, never built) and the route `POST /v0/proposals/{proposal}/dismiss` without a handler. The General Manager's proposals are served through that resource with `origin: general-manager` and the fields of the record (`run`, `project`, `rank`, `fact`, `reason`, `since`, `evidence`, `dismissed`, and `last_run` beside the list); every proposal carries `is_approval_evidence: false`. The server answers it across the registry from `factory gm proposals --json`, read-only; the server of one project answers it too, because the proposals belong to the human, not to a project. Both frontends show the proposals on Mission Control (old) and the overview (`/next`), ranked, each with fact, reason, evidence links and the prepared command; **dismissing is prepared as the command `factory gm dismiss PRP-…`**, because the route of the contract has no handler and the page starts nothing (IR-028). A run or a dismissal in a terminal changes the state the event stream watches, so an open page follows. A public snapshot (`factory export --public`) carries no proposals: they are the human's own.

**Built.** `src/factory/center/resources.py` (`proposals`), `adapters.py` (`proposals_answer`, `proposals_state`, both adapters), `server.py` (the route, GET only), `general_manager.py` (`folder`, `Store.state`), `cli/commands.py` (uses `general_manager.folder`); the contract: `schemas/proposals.schema.json` (extended, every new field `Proposed` with its source), the fixtures `proposals.normal/warning/empty.json` (the General Manager's; `error` unchanged), `mock/cases.json`, `openapi.json`, `contract.md`, `core-mapping.md`; the old frontend `static/screens/mission.js` and `static/data.js`; `/next` `data.ts`, `Overview.tsx`, `App.tsx`, `App.test.tsx`, `dist/` rebuilt; `tests/unit/test_gm_center.py`, `test_command_center_server.py` (the registry paths).

**Decisions.** One resource `proposals` for every origin rather than a second resource: the contract's own words ("what was proposed, why, grounded in which records, the command to run, a state") fit the General Manager exactly, and a second "proposals" would confuse. The assistant's fields (`input`, `utterance`, `summary`, `grounded_in`) stay in the schema, Proposed and not built. The fixtures of the resource now show the General Manager's proposals; the assistant's example moved out, its error fixture stays. No "done" marking of a proposal whose fact is gone (see package 6).

**Checks.** Suite `1879 passed, 15 skipped in 497.84s`; `/next` build and 51 vitest tests ok; the four checks ok. Diff 25 files changed, 564 insertions(+), 123 deletions(-).

## 16. How far the night came

All seven packages are pushed as draft pull requests, each green on the whole suite before its push: #97, #106, #107, #108, #109 (B.5) and #110, #111, #112 (B.4). Nothing is marked ready, approved or merged. The owner decides first what section "What the owner must decide or do first" lists; the live acceptances are in sections 10 and 14.
