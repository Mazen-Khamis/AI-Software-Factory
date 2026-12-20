# C.1c-3: the routes of IR-035 in `factory serve`

Branch `wp/c1c-routes`, rebased on `main` 268af3f (with RC-020). Package 3 of C.1c (merge order 1, 2, 3). Sources: IR-035, IR-028, FR-173, FR-174, FR-191, FR-192, SR-055, SR-056 (RC-018, RC-019, approved 20 Dec 2026); ADR-0018 points 2-3, ADR-0022, ADR-0019 point 3; RC-020 (FR-171 reworded) for the session resource.

## 1. Read first

1. Fifteen `POST` routes in the pattern of IR-028, in a new module `src/factory/center/routes.py`; the decision on a change (IR-028) moved there from `server.py` with its behaviour unchanged. `server.py` went from 358 to 328 lines.
2. Six CLI words the routes send are not accepted by main's CLI yet (package 1): `approve task … --session`, `approve task … --from draft/… --session`, `approve plan … --session`, `decide … --session`, `plan pause … --session`, `plan resume … --session`. Until package 1 is merged the core exits with code 2 and the route answers `core_not_answered` (503); nothing is written. The tests use a stand-in core.
3. While no session is open, the server itself refuses an operation that needs the owner's authority (`no_session`, 409, with the command for the terminal) and starts no core. When a session is open, the core checks again. This refusal decides nothing (decision 3).
4. Two existing tests changed: `test_only_session_decisions_write_records_and_proposals_are_never_evidence` became `test_only_the_writing_routes_of_the_server_write_records_and_proposals_are_never_evidence`, and the imports of `test_decision_route.py` changed. `test_read_only_boundary.py` is unchanged and passes.
5. `openapi.json` grew by about 1,160 lines, and 45 fixtures are new, because the contract asks for request and answer schemas and three fixtures per route. A one-off script wrote them. The tests check every fixture against the envelope and against the CLI schema its operation names.

## 2. What was built, and how to run it

| Operation (operationId) | Route | Body | Words of the core (`python -m factory.cli … --project P --json --plain`) | Session |
| --- | --- | --- | --- | --- |
| submitIntent | `/v0/projects/{p}/intents/{TASK}` | `{"text"}` ≤ 4,000 | `intent TASK --file <temporary file>` | no |
| answerQuestions | `/v0/projects/{p}/intents/{TASK}/answers` | `{"text"}` ≤ 4,000 | `intent TASK --answers <temporary file>` | no |
| rejectDraft | `/v0/projects/{p}/intents/{TASK}/reject` | `{"reason"}` ≤ 500 | `intent TASK --reject --reason=…` | no |
| startRun | `/v0/projects/{p}/tasks/{TASK}/runs` | none | `run TASK --no-wait` | no |
| mergeChange | `/v0/changes/{RUN}/merge` | none | `merge RUN` | no |
| resumeRun | `/v0/runs/{RUN}/resume` | none | `resume RUN` | no |
| verifyRun | `/v0/runs/{RUN}/verify` | none | `verify RUN` | no |
| approveStates | `/v0/projects/{p}/tasks/{TASK}/approve` | none | `approve task TASK --session` | yes |
| approveDraft | `/v0/projects/{p}/drafts/{TASK}/approve` | none | `approve task TASK --from draft/TASK --session` | yes |
| approvePlan | `/v0/projects/{p}/plans/{PLN}/approve` | none | `approve plan PLN --session` | yes |
| decideBlocker | `/v0/projects/{p}/blockers/{BLK}/{retry or abandon}` | `{"note"}` ≤ 500 | `decide BLK retry --note=… --session` (or `abandon`) | yes |
| startPlan | `/v0/projects/{p}/plans/{PLN}/start` | none | `PlanService.start` (`plan run PLN --poll 10`, in the background) | no |
| pausePlan | `/v0/projects/{p}/plans/{PLN}/pause` | `{"reason"}` ≤ 500 | `plan pause PLN --reason=… --session` | yes |
| resumePlan | `/v0/projects/{p}/plans/{PLN}/resume` | none | `plan resume PLN --session`, then `PlanService.start` | yes |
| closeSession | `/v0/projects/{p}/session/close` | none | `session close` | yes |

Each route checks, in order:

1. The Host and Origin must be this server's, and `X-Factory-Token` must hold the token of this start (else 403).
2. The body must be exactly as listed, or absent (else 400).
3. At most five operations of IR-035 are taken per minute, all routes together (else 429).
4. Then the core runs in a process of its own (`adapters.run_core`). Its environment has no `FACTORY_HUMAN_KEY`, `FACTORY_RECORDING_KEY` or `FACTORY_ASSISTANT_API_KEY`, has `FACTORY_NO_HUMAN_KEY=1`, and gives it no terminal.

The core's answer comes back unchanged, in the envelope of the new resource `action`. `mergeChange`, `resumeRun` and `verifyRun` find their project by the run in a registry, as the decision does; the other routes name their project in the path. The mock answers `fixtures/action.<normal|refused|error>.<operation>.json`; `?case=` chooses the case.

Run: `factory serve --mock`, then for example `POST /v0/projects/trusscalc/plans/PLN-20261213T100000Z-1a2b3c/approve` with the token of the page. Tests: `PYTHONPATH=src python -m pytest -q tests/unit/test_action_routes.py`.

## 3. Decisions taken

1. **One resource `action` for all fifteen operations.** Its data is the data of the command line unchanged, with its `project`, so the core's answer is returned unchanged (IR-035). In `openapi.json` each operation names the CLI schema of its data; `startPlan` names `plan-live`. The fixtures are named `action.<case>.<operation>.json` because the package ships only `fixtures/*.json`, and `pyproject.toml` is not a file of this package.
2. **Paths.** The routes of ADR-0018 keep ADR-0018's paths; the routes of ADR-0022 sit under `/v0/projects/{p}/…`. Approving a draft has a path of its own (`/drafts/{TASK}/approve`), so `--from` follows from the identifier and the request needs no body.
3. **Without an open session, the server refuses an operation of the owner's authority.** It reads the project's `session` resource and answers with the command for the terminal, as the test of FR-192 asks ("refused without a session and names the command"). When a session is open, the core checks policy, grant, time and count again. The decision on a change (IR-028) is unchanged: the core refuses it.
4. **Which operations need a session.** The ones ADR-0022 names (states, draft, plan, blocker, close), plus pausing and resuming a plan (RC-019). Starting a plan does not need one: it is `plan run` with the recording key, like starting a run, and it needs an approved plan.
5. **One environment for every route.** It is filtered as IR-028 filters it: no key variable at all, plus `FACTORY_NO_HUMAN_KEY=1`. The recording-key operations then find the recording key only in the configuration file.
6. **One rate limit for the fifteen operations together:** five per minute (ADR-0018 open point 2). It is separate from the five decisions per minute of IR-028.
7. **A longer limit for the core: 30 minutes** (`ACTION_TIMEOUT`). `intent` follows its drafting job, and `resume` and `verify` wait for the checks on GitHub; the 180 seconds of IR-028 would cut them off.
8. **The server limits typed text:** `text` to 4,000 characters (ADR-0018), `reason` and `note` to 500 (as FR-173 does for a rejection). The core still applies its own rules.
9. **Pause goes through the core, not the service.** `PlanService` cannot pause a single plan, and `plans_service.py` is shared. So the route runs `plan pause PLN --reason … --session` as a process of its own, and the running plan sees the pause within its poll interval (10 s). Resume runs `plan resume … --session` itself, because the service's `resume` sends no `--session`, and then calls `PlanService.start`.
10. **The temporary file of an intent is removed once the core has answered.** If Windows still holds the file (`PermissionError`), it is left for the system to clear from its temporary folder (tested).
11. **The session resource follows RC-020** (`schemas/session.schema.json`). `approves` allows `change`, `plan-change`, `states`, `plan`, `decision` and `plan-control`. `max_hours` is 1 to 12 and `max_approvals` 1 to 50; both stay required, because the core reports the values it resolved (4 and 10 when the policy sets none). `projects` (owner/name, or `all`) and `budget_per_plan_usd` (a number of at least 0) are new and optional, so that a policy of before ADR-0022 still conforms. `plans` is kept. Each new field has its `x-status` and `x-source`. A new fixture `session.widened.json` holds an ADR-0022 policy, and a new contract test checks it, the old policy and each bound. contract.md, section 4, `session`, names the new fields.

## 4. Uncertain or not done

1. The six `--session` words of section 1, point 2, need package 1. `session close` is sent without `--session`, because the shared contract lists no such flag for it.
2. `plans_service.py` (shared) still starts `plan run` without `FACTORY_NO_HUMAN_KEY=1` and with the recording key variable. Whether its child processes should get the flag is for package 1 or a later change.
3. If the owner sets the recording key only in the variable `FACTORY_RECORDING_KEY` (not in the configuration file), the recording-key routes fail in the core. Decision 5 follows the contract; passing that one variable through would first need a reading of SR-055.
4. FR-195 asks each route of IR-035 to call the same application function as the CLI. Here the routes start the CLI in a process of its own, as the contract of this package says (ADR-0022: "the core signs in a process of its own"). That process calls the same application function.
5. A route waits up to 30 minutes for its core, so a long intent or verification keeps the request open. A background job, as the service of plans has, would suit them better; it is not built.
6. With a registry, `mergeChange`, `resumeRun` and `verifyRun` find the project only for a run that is waiting or among the latest runs (the same rule as the decision).
7. No frontend: the page has no buttons for the new routes yet (not part of this package).
8. **The long requests must move to background jobs in C.1d,** as the plans did: `submitIntent`, `answerQuestions` and `rejectDraft` (which follow the drafting job), and `resumeRun` and `verifyRun` (which follow the checks on GitHub). Today they keep the HTTP request open for up to 30 minutes (`ACTION_TIMEOUT`).
9. **Six routes answer 503 `core_not_answered` until package 1 is merged,** because main's CLI refuses `--session` on their words: `approveStates` (`approve task TASK --session`), `approveDraft` (`approve task TASK --from draft/TASK --session`), `approvePlan` (`approve plan PLN --session`), `decideBlocker` (`decide BLK retry|abandon --note=… --session`), `pausePlan` (`plan pause PLN --reason=… --session`) and `resumePlan` (`plan resume PLN --session`). Nothing is written in that state.
10. The live server does not show the new policy fields yet: `resources.session` copies only the fields in `POLICY_FIELDS` (`src/factory/center/resources.py`, not a file of this package). Showing `projects` and `budget_per_plan_usd` needs that list widened once the core's `session status --json` delivers them (package 1). The schema already allows them.

## 5. Checks

All checks ran in the container `fu1` on a copy of the worktree (`PYTHONPATH=src`), except the protected-files check, which ran on the host.

- Whole suite (`python -m pytest -q -n auto`), after the rebase on 268af3f: **2115 passed, 1 failed, 15 skipped** in 497 s. The failure is `tests/conformance/test_contract.py::test_ct14_run_without_a_report_has_an_explicit_outcome_and_unreported_agent_fields[claude-code]`: "another start of the run … holds the lock of the working directory". It is not in a file of this package. When the file runs alone with `-n 4`, other `claude-code` cases fail with the same message; with `-n 0` all 58 of its tests pass. Two other agents were running suites in the same container at the time; whether they share that lock was not checked further. Before the rebase the whole suite gave 2114 passed, 15 skipped.
- New tests: 97 items in `test_action_routes.py`, 46 fixture items of `test_every_fixture_conforms_to_its_schema` (45 `action.*` and `session.widened`), and `test_the_session_carries_a_policy_of_before_adr_0022_and_one_of_adr_0022_within_the_bounds_of_rc_020`.
- After the session change: `test_command_center_contract.py`, `test_command_center_server.py`, `test_decision_route.py` and `test_references.py` together gave 188 passed.
- New and changed tests, run on their own (`test_action_routes.py`, `test_decision_route.py`, `test_command_center_contract.py`, `test_read_only_boundary.py`, `test_references.py`): 252 passed.
- Help texts against main (`helps.py`, diff with `help-main.txt`): no difference.
- CLI JSON schemas (`tools/make_cli_schemas.py /tmp/x3`): no difference to `schemas/cli` or to main's.
- `factory serve --mock --port 8733`: `/` 200, `/next/` 200, `/v0/portfolio` 200, `/v0/session?case=widened` 200. `POST …/plans/PLN-…/approve` with the token: 200 (fixture); without it: 403.
- `actionlint` on both sets of workflows: exit 0. `tools/make_gate_script.py --check`: ok, exit 0. `tools/check_packages.py`: ok, exit 0.
- Host: `python tools/check_protected_files.py origin/main HEAD`: "protected-files: no finding.", exit 0.
- Main's CLI on the route words: the six `--session` words exit 2 with "unrecognized arguments: --session". `session close`, `intent --file`, `run --no-wait`, `merge` and `verify` are accepted (exit 3 on an empty folder).

## 6. Diff size

3,188 lines added and 89 removed, in 59 files (`git diff --shortstat origin/main...HEAD`). About 1,160 of the added lines are `openapi.json` and about 920 are the 46 new fixtures; both are contract data the package asks for. Code: `routes.py` 244 new lines, `server.py` 30 fewer, `adapters.py` 37 more. Tests: about 430 lines.
