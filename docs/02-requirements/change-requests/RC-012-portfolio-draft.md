# RC-012 (draft): Several Projects in One Factory (Stage B, Step B.1)

Status: **proposed, not approved.** Draft 1, 8 Dec 2026, written by a coding agent from a task of the human. Nothing of it is built. The specification is [portfolio.md](../../03-architecture/spec/portfolio.md) (proposal, not reviewed). The row of section 1 is for the human to enter in [changes.md](../changes.md); the rows of section 2 are for the human to enter in the requirement documents with the approval of the change, with the stage and state given.

## 1. The row for `changes.md`

| ID | Date | Affected IDs | What changed | Reason | Effects on requirements, tests, architecture, effort | Approved by, date |
| --- | --- | --- | --- | --- | --- | --- |
| RC-012 | 8 Dec 2026 | New: FR-177, FR-178, IR-030, SR-050, QR-026. Stage plan; FR-141, FR-160, FR-163 (in part moved forward, not changed) | Proposed, not in force: step B.1 of stage B, several projects in one factory ([portfolio.md](../../03-architecture/spec/portfolio.md); in `changes.md` the path is `../03-architecture/spec/portfolio.md`). A registry of projects in the state of the human (`%USERPROFILE%\.factory\projects.toml`, paths only), kept with `factory projects add`, `list` and `remove`; a project is a local clone that the local part of `factory doctor` accepts; nothing is ever deleted on disk or on GitHub (FR-177). A portfolio in the core, `factory portfolio --json`: per registered project the traffic light, what waits, the open blockers, the last activity, the session, the last known state of the setup, and across projects one inbox whose items name their project; it reads the local clones only and never calls GitHub; a project that cannot be read is reported and the others answer (FR-178). `factory serve` without a named project serves the registered projects, one adapter per project; `GET /v0/projects` lists them; the project is switched in the command center without a restart, and a change of the registry is seen within the update interval (IR-030). Unchanged: every signed action names one project and runs from the command line or a session of that project; a session never spans projects; the read-only boundary and the two POST routes of IR-027 and IR-028 stay as they are; the public export shows one project. The assistant reads registered projects only, under SR-046 as worded (SR-050). The new rows have the stage `B` and the state `active`; they take effect only with the approval of this row and are covered by no entry in `approvals.md`. | The vision asks for one command center over all projects of the human (sections 2 and 6); the command center of stage A.1 shows one project, and the later steps of stage B (a General Manager agent, project agents) need the portfolio to stand on. | Requirements: five new rows (section 2); FR-141, FR-160 and FR-163 are approved for stage C and are not changed; this step builds the one inbox of FR-141 and the portfolio of FR-160 and shows the separation of FR-163, as RC-003 moved FR-160 and FR-161 forward in part. Tests: `tests/unit/test_projects.py`, `test_portfolio.py`, `test_command_center_server.py`, `test_workspace.py`, `test_assistant.py`; `test_read_only_boundary.py` unchanged and still passing. Architecture: the contract's resource `projects` becomes Implemented, `overview` gains fields per project or a resource `portfolio` is added (open point 1); `command-line.md` gains `projects` and `portfolio`; no accepted decision record changes. Effort: three work packages (portfolio.md, section 8). Deferred: B.2 to B.5 and the creation of projects from the command center (portfolio.md, section 9). | |

## 2. The requirement rows proposed

All with the stage `B` and the state `active`; in force only with the approval of RC-012.

### 2.1 Functional (`01-functional.md`)

| ID | Requirement | Source | Stage | State | Verification |
| --- | --- | --- | --- | --- | --- |
| FR-177 | The factory must keep a registry of the projects of the human in the state of the human and in no repository: paths of local clones only, no identifier, key or setting. `factory projects add FOLDER` must accept a folder only if it is a project the local part of `factory doctor` accepts and no registered project has the same identifier or path; `factory projects list` must show each registered project with its identifier, folder, repository and confidentiality read from the clone; `factory projects remove` must forget the entry and must delete nothing on disk or on GitHub. The clone of the factory itself must be refused. (Stage B, step B.1, RC-012.) | G8, vision section 6, via FR-163 | B | active | Test: a folder that is no project, a second project with the same identifier and the clone of the factory are refused; after `remove` the folder, its state folder and its repository are unchanged. Test: the registry with any other key than `folder` is refused as the configuration file is. |
| FR-178 | `factory portfolio --json` must answer, from the local clones only and without calling GitHub, for every registered project: its traffic light with its rule, what waits for the human with the command for each item, its open blockers, its last activity, its session and the last known state of its setup with the time it was checked; and across projects one inbox whose items each name their project, the totals, and the newest records as events with their project. A project whose clone cannot be read must be reported as such while the others answer. (Stage B, step B.1, RC-012.) | G8, J6, S6 via FR-141, FR-160 | B | active | Test: with two temporary projects, one of which waits for a decision and one of which has an open blocker, the answer holds both with their items, the inbox holds the items of both with their project, and the totals count both. Test: with a registered folder that was removed from disk, the answer names it under `errors` and the other project is complete. Inspection: no call of `gh` or of the API is reachable from the command. |

### 2.2 Interfaces (`02-interfaces.md`)

| ID | Requirement | Source | Stage | State | Verification |
| --- | --- | --- | --- | --- | --- |
| IR-030 | `factory serve` without a project named by `--project` or `FACTORY_PROJECT` must serve the registered projects, one adapter per project, and keep everything of IR-025 to IR-028: 127.0.0.1 only, GET only but for the two routes, never a signature, a record or a call of GitHub. `GET /v0/projects` must list the registered projects; `GET /v0/overview` and `GET /v0/inbox` must hold every registered project; `GET /v0/projects/{project}/…` must answer from the adapter of that project and refuse an unknown identifier. A change of the registry must be seen by an open command center within the update interval of IR-026, without a restart. A decision of IR-028 whose run is found in more than one registered project must be refused and nothing signed. (Stage B, step B.1, RC-012.) | G8, R7, P9 via IR-025, IR-026, IR-028 | B | active | Test: a server over a registry of two temporary projects answers the three routes with both; after a third is registered the next event names it and `projects` lists it; a run identifier prepared in two projects is refused with `run_ambiguous`. Test: the tests of the read-only boundary pass unchanged. |

### 2.3 Security (`05-security.md`)

| ID | Requirement | Source | Stage | State | Verification |
| --- | --- | --- | --- | --- | --- |
| SR-050 | The registry of projects must hold paths and nothing else, never a key, a token or a setting. A session must belong to one project: its key lies in the state folder of that project, its grant names the policy of that project, and no approval of a session may name a task of another project. The assistant of the command center must read registered projects only, and the rule of SR-046 must hold for every project the server shows. The public export must show one project and never the registry. (Stage B, step B.1, RC-012.) | G4, P3 via SR-006, SR-046, SR-047 | B | active | Test: a registry with a key other than `folder` is refused. Test: an approval of a session for a run of another registered project is refused by the core and does not count in the gate. Test: with one registered project that is `restricted` and not listed in `assistant_projects`, the assistant answers nothing and the resource `assistant` names the project. Inspection: the export takes `--project` and writes no list of projects. |

### 2.4 Quality (`04-quality.md`)

| ID | Requirement | Source | Stage | State | Verification |
| --- | --- | --- | --- | --- | --- |
| QR-026 | With five registered projects of the size of QR-025, `factory portfolio` must answer in under 10 seconds the first time and in under 1 second when nothing changed, and the command center must show the registered projects within the update interval of IR-026 after one was added. (Stage B, step B.1, RC-012.) | G8, S6 via QR-021, QR-025 | B | active | Measurement: the three times on the machine of the human, with the projects named, recorded with the number of started processes. |

## 3. What the change does not do

- It adds no agent and no new kind of record; the General Manager agent and the project agents are B.4 and B.5 (portfolio.md, section 9).
- It changes no signed action, no key and no gate: a session is per project (SR-050 restates what ADR-0013 and SR-047 give for one project).
- It does not change the text of FR-141, FR-160 or FR-163: it builds what they ask of a portfolio and an inbox, and leaves their stage-C rows as they are, as RC-003 did for FR-160 and FR-161.
- It creates no project and runs `factory init` for none: `init` stays a command of the human with the owner's `gh` login (SR-048).
- It does not touch CR-020: a registered project is a Python project with a command line until CR-020 changes (B.2).

## 4. Order if approved

1. The human enters the row of section 1 and the rows of section 2, and decides the open points of section 5 (or leaves them to the first work package to propose and report).
2. Work package B.1-1: registry and portfolio in the core, the stored result of `doctor` and `init`, tests.
3. Work package B.1-2: the server with the registry, the screens, the event stream, a browser check.
4. Work package B.1-3: the assistant across projects, the documents, the fixtures if open point 1 says so.
5. Acceptance by the human: two real projects (trusscalc and a second one set up with `factory init`) in one command center; recorded in `verification.md`.

## 5. Open for the human

1. **Shape of the answer.** Fields added to the resource `overview` (per project: `blockers`, `last_activity`, `session`, `setup`; the frontend reads `overview.data.projects` already) as a version `0.x` of the contract, or a resource `portfolio` of its own beside an unchanged `overview`. The fixtures of the contract would change in the first case.
2. **The routes that name a run or a session.** `POST /v0/changes/{run}/{approve|reject}` (IR-028) keeps its form and the server finds the project of the run among the registered ones, refusing a run found twice; or the route names the project, which rewords IR-028. Likewise `GET /v0/session` for one project against `GET /v0/projects/{project}/session`.
3. **Where the registry lives.** A file `projects.toml` beside `config.toml` (the draft), or a list `projects` in `config.toml`, which today holds paths of one call only.
4. **The stored result of `doctor` and `init`.** Whether the two commands may write their last result into the state folder of the project, so that the portfolio can show the state of the setup without calling GitHub; otherwise the portfolio shows `not checked` and nothing more.
5. **The assistant with a mixed portfolio.** SR-046 as worded switches the assistant off for the whole server when one project is restricted and not listed; the alternative, answering for the allowed projects only, rewords SR-046.
6. **Moving stage-C rows forward.** Whether FR-141, FR-160 and FR-163 are named as "in part moved forward" in the row, as RC-003 did, or whether the new rows stand alone and the stage-C rows wait.
7. **The size of the first acceptance.** Two real projects, or trusscalc and a throwaway repository set up with `factory init` and removed afterwards.

## 6. Approval

| Approved by, date |
| --- |
| |
