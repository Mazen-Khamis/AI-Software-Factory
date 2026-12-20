# Portfolio: Several Projects in One Factory (Stage B, Step B.1)

Status: **proposal, not reviewed.** Draft 1, 8 Dec 2026, written by a coding agent from a task of the human. No code exists for it and none is part of this proposal. It belongs to the draft change record [RC-012](../../02-requirements/change-requests/RC-012-portfolio-draft.md), whose approval decides whether any of it is built. It follows the [contract of the command center](command-center/contract.md), the [command-line specification](command-line.md), the [record formats](record-formats.md) and the accepted decision records; where it would touch one of them, it says so.

Sources: `src/factory/application/config.py`, `src/factory/local_cache.py`, `src/factory/center/adapters.py`, `server.py`, `resources.py`, `assistant.py`, `export.py`, `src/factory/center/static/data.js`, `state.js`, `app.js`; the contract, sections 4, 5, 13; [core-mapping.md](command-center/core-mapping.md), M-1; the [vision](../../01-vision/vision.md), sections 2 and 6; the requirements FR-141, FR-160, FR-163, QR-021, QR-025, IR-025 to IR-028, SR-046.

## 1. Why

The vision asks for one place that shows every project of the human and lets the human step into any of them within seconds (sections 2 and 6: "Project Portfolio", "manage several projects in parallel and switch between them within a few seconds"). The requirements for it are approved for stage C: FR-141 (one inbox for all projects), FR-160 (a portfolio view), FR-163 (several projects side by side, separate artifacts), QR-021 (which project needs a decision, in under ten seconds). Stage A.1 built the command center for one project and left the loop over several to a later step (core-mapping M-1: "configuration and a loop; no change to a command").

Step B.1 is that loop and the places that assume one project. It is the foundation of the later steps of stage B (a General Manager agent, project agents), not those steps: it adds no agent, no new kind of record and no new signed action.

## 2. Inventory: how the factory finds "the project" today

| Where | How the project is found | Assumes one project | Already handles several |
| --- | --- | --- | --- |
| Command line, `config.load` | first found wins: `--project`; `FACTORY_PROJECT`; the working directory, if it is a repository with a branch `factory-records`; the key `project` of `%USERPROFILE%\.factory\config.toml`. The first line of every output names the project and its source | yes: every subcommand runs for exactly one project | – |
| Core (`records_branch`, `views`, `workflow`, `status`, `runs`, `verification`, `merge`) | every function takes the folder of the clone and reads that clone's branch `factory-records` and default branch | yes, by design: a record belongs to one repository | nothing, and nothing is needed: the core is called once per project |
| State of the human, `local_cache.state_folder` | one folder per clone, `<name>-<hash of the path>` under `XDG_STATE_HOME` or `~/.local/state/factory/`: the stored head of the records branch, the cache, the session key, the log of the assistant | per project, keyed by the path of the clone | several clones have several folders already; nothing lists them |
| Configuration file `config.toml` | paths only (`project`, the two keys, `gh`) and the list `assistant_projects` of identifiers; any other key is refused (`config_unreadable`) | one `project` | `assistant_projects` is a list of identifiers, but not of folders |
| `factory serve` | `LiveAdapter(session.project)`: one project; `GET /v0/projects/{other}` answers `project_unknown` ("this server shows the project …") | yes | – |
| Resources (`resources.py`) | `overview` is built as `projects: [one entry]`, `totals.projects: 1`; `inbox` items carry `project`; every answer under `/v0/projects/{project}/…` carries `project_of(overview)` | the list has one element | the shapes of the contract are lists per project, so the server can fill them with more than one |
| Event stream | the state of one adapter: the heads of the branches of one clone, the graph file, the session key; the reset event carries `project: null` and `refetch: [overview, inbox]` | yes | – |
| Frontend `data.js`, `app.js`, `state.js` | reads `overview.data.projects`, fetches `/v0/projects/{id}` and `/workflow` for each; a project switcher (`All projects (n)` and one entry per project); the address `#/projects/<id>/…`; a filter "belongs to the selected project" that lets everything through when none is selected | nothing: written for a list | yes, in form; it has only ever seen a list of one |
| Fixtures of the contract (`--mock`) | `projects.normal.json` has two projects (`trusscalc`, `beamcheck`, both `source: configuration file`); `overview.normal.json` has one | the overview fixture | the projects fixture |
| Assistant | the tools call the resources of the one adapter; the system text says "a local, read-only console for one software project"; it answers only if every project the server shows is `open` or listed in `assistant_projects` (SR-046); the log of its use lies in the state folder of the project | yes, in the text and in the tools | the rule of SR-046 is already written for "every project the server shows" |
| Public export | `factory export --public FOLDER` for the one project; the folder of the project is taken out | yes, and it stays so | – |
| `factory doctor`, `factory init` | the project of the command line; `init` never takes it from the file | yes; `doctor` calls GitHub (the checks of github-and-ci.md 8.3) | – |
| Signed actions (`approve`, `reject`, `decide`, `run`, `merge`, `session`) | the project of the command line; the session key lies in the state folder of that project; a grant names one policy of one project | yes, and it stays so (section 5) | – |
| The identifier of a project | the field `project` of the frame of the clone (`^[a-z0-9][a-z0-9-]*$`); the contract refuses two projects with the same identifier (section 5) | – | the rule for several exists already |

What follows from the inventory: the core needs no change of any reading function; the command line needs a list of projects and a loop; the server needs one adapter per project and a map from the identifier to it; the frontend needs almost nothing; the assistant needs a `project` argument on its tools and a new text.

## 3. The registry of projects

**Where.** In the state of the human, not in any repository: the file `%USERPROFILE%\.factory\projects.toml` beside `config.toml`. It holds paths and nothing else:

```toml
[[project]]
folder = "C:\\work\\trusscalc"

[[project]]
folder = "C:\\work\\beamcheck"
```

A file that holds any other key is refused like `config.toml` is (`config_unreadable`). The identifier, the repository and the confidentiality of a project are never stored here: they are read from the clone each time (the frame at the head of the default branch, the remote `origin`), so the registry can never disagree with the project.

Choice of the draft: a file of its own, not a list in `config.toml`, because `config.toml` holds what one call needs and is read on every call, while the registry is read by `projects`, `portfolio` and `serve` only. The human may decide otherwise (open point 3 of RC-012).

**Commands**, all without a key, all reading the clone and never GitHub:

| Command | What it does | Refuses when |
| --- | --- | --- |
| `factory projects add FOLDER` | checks that `FOLDER` is a project the local part of `factory doctor` accepts (a Git repository; a branch `factory-records` local or on `origin`; a frame that fits its schema at the head of the default branch; a list of signers that can be read), then adds its resolved path | the folder is not such a project; a registered project has the same identifier (contract, section 5) or the same path; the folder is the clone of the factory itself (the factory is not a project of the factory, glossary) |
| `factory projects list` | one row per registered project: identifier, folder, repository, confidentiality, and whether the clone answers now; `--json` gives the same | – |
| `factory projects remove ID\|FOLDER` | removes the entry | the entry does not exist |

**Nothing is ever deleted on disk or on GitHub.** `remove` forgets a path. The state folder of the project (cache, stored head, log of the assistant) stays; a session key file in it is not touched, and the command says so if one exists, so that the human closes the session first.

A project named with `--project` or `FACTORY_PROJECT` need not be registered: every command of today works as before. The registry adds; it takes nothing away.

## 4. The portfolio in the core: `factory portfolio --json`

A reading command of the core, like `overview`: it reads the local clones only and never calls GitHub (IR-025 holds for everything the server shows).

For each registered project, in the order of the registry:

| Field | From |
| --- | --- |
| `project` | identifier, repository, confidentiality, folder (the local view only), source `registry` |
| `light` | the traffic light of `factory overview` with its rule and text (command-line.md, 4.2) |
| `waiting` | the items of `factory inbox` with their reasons and commands, each with `project` |
| `blockers` | the open blockers (no decision yet), each with its code, text and task |
| `last_activity` | the time of the newest record of the records branch, and its kind and identifier |
| `session` | `factory session status --json`: open or not, until when, decisions left; never the key |
| `setup` | the last known state of the project: `READY`, `SETUP INCOMPLETE`, `BLOCKED` or `not checked`, with the time it was checked, from the result the last run of `factory doctor` or `factory init` on this machine stored in the state folder of the project (section 4.1) |
| `summary` | the `summary` of `factory overview` (decisions waiting, evidence per result, use) |

Then, across projects: `inbox` (every waiting item of every project, each with its `project`, oldest first), `totals` (projects, waiting, per colour), `activity` (the newest records of all projects as events with their project, a bounded number, newest first), and `errors` (one entry per registered project whose clone could not be read: the folder is missing, is no longer a project, or the records branch is not valid; the other projects still answer, as the contract's `partial` foresees).

Shape: the resource `overview` of the contract (section 4) already has exactly these lists per project; `portfolio` is `overview` with more than one entry plus `blockers`, `last_activity`, `session` and `setup` per project. Whether the new fields go into `overview` as a version `0.x` of the contract or into a resource `portfolio` of its own is open point 1 of RC-012; the draft prefers the fields in `overview`, because the frontend reads `overview.data.projects` already.

### 4.1 The state of the setup, without calling GitHub

`factory doctor` and `factory init` call GitHub, which the server must not do. For the portfolio to show whether a project is set up, the result of the last run of either command on this machine is kept: `doctor.json` in the state folder of the project, with the time, the command, the result and its lines, written by the command when it ends. The portfolio shows it with its time ("READY, checked 8 Dec 2026 21:10") or `not checked`. It is never computed by the server and never older than it says. This is a new behaviour of `doctor` and `init`: open point 4 of RC-012.

### 4.2 Time to answer

QR-025 gives `factory overview` five seconds the first time and one second when nothing changed, and the command center 100 milliseconds for a repeated request. For the portfolio: the same per project, run one after the other, so a portfolio of n projects answers in at most n times the limits of QR-025 the first time and within QR-025's one second when nothing changed, because every project keeps its own cache. A target of its own is proposed as QR-026 in RC-012 (at most 10 seconds the first time for five projects; one second afterwards).

## 5. The command center with several projects

**Serving.** `factory serve` without `--project` and without `FACTORY_PROJECT` serves the registered projects (`source: registry`); with one of them it serves that one project as today (`source: --project` or `FACTORY_PROJECT`). `--mock` serves the fixtures. A registry that is empty and no project named: the server starts and shows the empty state of every screen, with the command `factory projects add FOLDER` as the next step.

**One adapter per project.** The server holds a map from the identifier to a `LiveAdapter` of that clone. `GET /v0/projects/{project}/…` goes to the adapter of that identifier; an unknown identifier answers `project_unknown` as today. `GET /v0/overview` and `GET /v0/inbox` are built across the adapters (section 4). `GET /v0/projects` lists the registered projects with their frames: the resource of the contract that is "Proposed" since the contract was written.

**Switching without a restart.** The server reads the registry again at every tick of the event stream (today 5 seconds, IR-026) and at every request of `overview` and `projects`. A project added with `factory projects add` appears in the switcher of an open command center within the interval; one removed disappears. The address of the selection (`#/projects/<id>/…`) is what it is today; the switcher of the shell and the filter of `state.js` work as written. The reset event of the stream names the project whose branches moved (`data.project`), so that the frontend fetches that project again and not all of them; a change of the registry sends a reset with `project: null` and `refetch: [overview, projects, inbox]`.

**One inbox.** `GET /v0/inbox` holds the items of every project, each with its `project`, as the contract says ("Implemented per project; Approved across projects (FR-141)"). The screen Decisions shows them in one list, grouped or sorted by project, each item linking into its project.

**Screens.** Mission Control shows every project with its light (the fixture `overview.warning.json` of the contract already shows how several lights look), the exceptions of all projects most urgent first (QR-021); Projects lists the registered projects with light, waiting count, last activity, session and setup state; every per-project screen (Workflows, Chain, Evidence, Activity, Agents, Costs) is reached from them and keeps its address. Nothing new is drawn; what exists is filled with more than one project.

## 6. What does not change

- **Every signed action still names one project and runs from the command line or a session of that project.** `approve`, `reject`, `decide`, `run`, `merge`, `session open|close` take the project of the command line as today; the portfolio shows the command with `--project "<folder>"`, as the inbox does for a project named with `--project`. A session is opened for one project, its key lies in the state folder of that project, its grant names the policy of that project; a session never spans projects. `GET /v0/session` answers for the project of the selection: with several projects the server needs the identifier, which is open point 2 of RC-012 (`GET /v0/projects/{project}/session`, keeping `GET /v0/session` for a server of one project).
- **The read-only boundary and the two POST routes stay as they are.** `POST /v0/ask` asks the assistant; `POST /v0/changes/{run}/{approve|reject}` hands a confirmed click to the core in a process of its own, with the folder of the project (IR-028). With several projects the server finds the project of the run among the registered ones; a run identifier found in two projects is refused (`run_ambiguous`) and nothing is signed. The route keeps its form, so IR-028 is not reworded; whether the human prefers a route that names the project is open point 2.
- **The public export shows one project.** `factory export --public` keeps `--project`; a portfolio is never exported, because a static page across projects would carry the folders of this machine or the list of the human's projects.
- **The records.** No new kind of record, no field added. A record belongs to the records branch of one repository; nothing of a portfolio is written anywhere but the state of the human.
- **The guard, the keys, the gate.** Untouched.

## 7. What the assistant may read across projects

- Its tools gain an argument `project` (an identifier of a registered project) and a tool `portfolio` that returns section 4. It reads **only registered projects**, through the same adapters as the screens, and nothing of a folder that is not registered.
- SR-046 holds as worded: the assistant answers only if every project the server shows is `open` or listed in `assistant_projects`. With a portfolio that means: one restricted project that is not listed switches the assistant off for the whole server, and the resource `assistant` says which project and how to list or remove it. The human may prefer a weaker rule (the assistant answers for the allowed projects only and says that one is excluded); that would be a change of SR-046, open point 5.
- The system text changes from "one software project" to "the projects of one person, each named by its identifier"; the rule that it reads, summarises, explains and navigates and nothing else is unchanged (FR-170).
- The log of its use lies in the state folder of the project a question was about; a question about the portfolio is logged in a folder `portfolio` of the state of the human.

## 8. Effects

**Requirements** (proposed rows, exact text in RC-012, section 2): FR-177 (registry and `factory projects`), FR-178 (`factory portfolio`), IR-030 (`factory serve` with the registry, `GET /v0/projects`, `GET /v0/projects/{project}/session`), SR-050 (the registry holds paths only; a session never spans projects; the assistant reads registered projects only), QR-026 (time to answer). FR-141, FR-160 and FR-163 are approved for stage C; RC-012 proposes to move them forward in part, as RC-003 did for FR-160 and FR-161, without changing their text: the portfolio of FR-160 and the inbox of FR-141 are built by this step; the separation of FR-163 is shown by its test ("No artifact of one is visible in the other"), which the per-project adapters give.

**Tests** (each names its requirement): `tests/unit/test_cli.py` or a new `test_projects.py` (the registry: add, list, remove, refusals, nothing deleted); `test_portfolio.py` (the command, with two temporary projects of the test helpers, one of them unreadable); `test_command_center_server.py` (the server with a registry of two, the routes, the inbox across projects, the event stream after a change of the registry, `run_ambiguous`); `test_workspace.py` (the overview with two entries); `test_assistant.py` (the argument `project`, the rule of SR-046 with a mixed portfolio); `test_read_only_boundary.py` (unchanged, it must still pass); a fixture `overview.normal.json` with two projects would change the contract and is a versioning question (open point 1).

**Architecture.** The contract: the resource `projects` becomes Implemented; `overview` gains fields or a resource `portfolio` is added (open point 1); section 13 gains "reads the registered clones". `command-line.md` gains `projects` and `portfolio`. `ARCHITECTURE.md` and the glossary gain the registry and the portfolio. No accepted decision record changes; no new decision record is needed unless the human wants the registry in the state of the human recorded as a decision (then a short ADR-0016).

**Effort, in work packages of the size of stage A.1:**

| Package | Content |
| --- | --- |
| B.1-1 | the registry, `factory projects add`, `list` and `remove`, `factory portfolio --json`, the stored result of `doctor` and `init`; tests |
| B.1-2 | `factory serve` with the registry: one adapter per project, `GET /v0/projects`, the inbox across projects, the event stream, the switcher without a restart; the screens filled with several projects; tests and a browser check |
| B.1-3 | the assistant across projects; the documents (contract, command line, architecture, glossary, handbook); the fixtures if open point 1 says so |

## 9. Deferred to later steps of stage B

Not part of B.1 and not prepared by it beyond what section 6 keeps unchanged:

| Step | Content | Why not now |
| --- | --- | --- |
| B.2 | drafts of requirements and tests by an agent, with a test agent that cannot see the coding agent's work | a new role and a new kind of record; needs its own change record and decision record |
| B.2 | non-Python projects | needs a change of CR-020 ("no more than one project type"), which is an approved constraint |
| B.3 | autonomous runs of an approved plan, with graded approvals | changes what a session may approve (FR-171, SR-047) |
| B.4 | the General Manager agent | reads the portfolio of this step; decides nothing; its own change record |
| B.5 | project agents | one agent team per project (vision, section 6) |
| later | creating a project from the command center | the command center stays read-only but for its two routes; `factory init` stays a command of the human with the owner's `gh` login (SR-048) |

## 10. Open for the human

The open points are collected in RC-012, section 5.
