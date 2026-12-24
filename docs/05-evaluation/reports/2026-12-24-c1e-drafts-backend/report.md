# C.1e-1: the drafts resource and the session fields

Branch `wp/c1e-drafts-backend`, from `f5182dd` (the head of pull request #134, merged into `main` as `50dee7c`). Sources: RC-018 to RC-020, ADR-0016, ADR-0017, ADR-0018, ADR-0022, FR-166, FR-174, FR-190 to FR-195, IR-035, SR-055, SR-056, the command-center contract. Written by the coding agent of the package (Claude Code, Claude Opus 5.5) and handed back as text; the coordinator of stage C.1e put it into this file unchanged in substance.

## 1. Read first

1. **Two read-only routes for drafts.** `GET /v0/projects/{project}/drafts` (`listDrafts`) and `GET /v0/projects/{project}/drafts/{task}` (`getDraft`) read the branches `draft/TASK-NNNN` through `git for-each-ref`, `git ls-tree` and `git show`, the way the core reads a draft; nothing is checked out and nothing is written. Read `src/factory/application/drafts.py` first: it is the whole read model.
2. **A change to the core.** `session.policy_clause` now returns `projects` and `budget_per_plan_usd` of the session clause, so `factory session status --json` and `session open --json` carry them and the resource `session` fills its flat fields from them. The nested `policy` of the resource is unchanged.
3. **No `factory drafts` command.** `src/factory/cli/commands` was out of scope except for `session status`; the server reaches `application/drafts.py` through its own table `CENTER_OPERATIONS` in `adapters.py`. This is a gap against FR-195 (every operation of the center is also a command).
4. **`approved` means the task is on the default branch.** The core deletes the draft branch after the merge, so an approved draft is listed only where that deletion failed.
5. **Answers are read from one file**, `answers.md`: `questions[].answer` is the item with the same number in that file, or null when the answers are not numbered; `answers` always carries the whole text.

## 2. What was built

- New `src/factory/application/drafts.py` (read model: list, one draft, the states, the questions with assumptions and answers, the files of the draft as text).
- `src/factory/center/server.py`, `resources.py`, `adapters.py`, `README.md`: the two routes in `ROUTES` with the same project resolution as the other project routes; the mock answers the fixtures; `LiveAdapter.state` includes the draft refs so the cache and the event stream move when a draft moves.
- Contract: `schemas/drafts.schema.json`, `schemas/draft.schema.json`, `envelope.schema.json` and `session.schema.json` changed; `openapi.json` and `contract.md` extended; fixtures `drafts.{normal,empty,error}.json`, `draft.{normal,questions,answered,rejected,approved,error}.json`; `fixtures/mock/cases.json`.
- `src/factory/session.py` (`policy_clause`), `tools/make_cli_schemas.py`, `schemas/cli/session-open.schema.json` and `session-status.schema.json` regenerated.
- Tests: new `tests/unit/test_drafts_resource.py`; `test_command_center_server.py`, `test_read_only_boundary.py`, `test_session.py`, `test_session_resource.py` extended.

Field names. List: `{project, drafts: [{task, branch, state, created}], unreadable: [{branch, text}]}`, `state` one of `questions`, `ready`, `approved`, `rejected`. Draft: `{project, task, branch, state, created, head, requirement, rejections, intent, questions: [{number, text, assumption|null, answer|null}], answers: string|null, content: null | {requirements: [{path, text}], tasks: [{path, text}], tests: [{path, text}], plan: {path, text}|null}}`. An unknown task answers HTTP 404 with outcome `usage` and error `not_found`; a branch whose intent cannot be read is listed under `unreadable` and refused with `draft_unreadable` on the single route.

To try it: `factory serve --mock`, then `http://127.0.0.1:8787/v0/projects/trusscalc/drafts` and `/v0/projects/trusscalc/drafts/TASK-0004`.

## 3. Decisions

- The states: `questions` covers everything before the first draft (questions not yet asked, asked, or answered with the draft still due); `ready` while a draft waits for the human; `rejected` from a rejection until the next draft; `approved` once the task is on the default branch.
- Additions beyond the shared contract, nothing renamed: `content.tasks`, `head`, `requirement`, `rejections`, `answers`, `assumption` in each question, `unreadable` in the list.
- `not_found` answers 404, as the other project routes do for an unknown identifier.
- The core change to `policy_clause` was made inside this package, because the contract asks for the two fields from the core and no smaller place delivers them; the session clause already holds both keys (`merge_rule.py`).

## 4. Uncertain or not done

- The questions are parsed from the drafting agent's numbered Markdown list; a list in another form becomes one question.
- VR-022 is not written (it belongs to the live acceptance).
- No `factory drafts` command (point 3 above).
- The full unit suite, `test_next.py` and `test_packaging.py` were left to the coordinator (machine limit: one full suite at a time); see the pull request for their result.

## 5. Checks (container from `.devcontainer/Dockerfile`, `pytest -n 2`)

- Session and schema tests (`test_session_resource`, `test_server_session`, `test_session`, the contract test, `test_cli`): 286 passed, 1 failed; the failure was an exact assertion on the clause in `test_session.py`, fixed, the file passed again.
- Center tests (`test_drafts_resource`, `test_command_center_contract`, `test_command_center_server`, `test_read_only_boundary`, `test_session_resource`, `test_application_layer`, `test_references`, `test_action_routes`, `test_plan_center`, `test_decision_route`, `test_markers`): 333 passed.
- `test_cli`, `test_session`, `test_server_session`, `test_drafts_resource`, `test_command_center_server`: 194 passed.
- `tools/make_gate_script.py --check`: exit 0. `tools/check_packages.py`: ok. `tools/ai_use_log.py`: exit 0, lists the new file. `tools/check_protected_files.py origin/main HEAD`: no finding. No workflow file changed.

## 6. Diff size

31 files, +1432 −36 before this report, mostly JSON (fixtures, schemas, openapi, CLI schemas). The code is about 160 lines, the new tests about 120.
