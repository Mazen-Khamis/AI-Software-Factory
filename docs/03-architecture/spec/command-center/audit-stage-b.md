# Command Center: Audit of the Eight Screens for Stage B

Status: draft of a coding agent, 12 Dec 2026, for the owner's decision. Not reviewed. Describes the frontend as it is on `main` at 375705c (`src/factory/center/static/`, 23 files, 1,932 lines) against stage B as built (B.1 portfolio, RC-012; B.2 intents and drafts, RC-013) and against the vision ([vision.md](../../../01-vision/vision.md), sections 2, 4 and 5). Basis of [information-architecture-stage-b.md](information-architecture-stage-b.md), [ADR-0017](../../adr/ADR-0017-frontend-technology.md) and [ADR-0018](../../adr/ADR-0018-actions-from-the-browser.md).

How to read it: "works" is what the screen shows today from the answers of the core; "missing for B.1/B.2" is what stage B added to the core and the browser does not show; "command line" is what the owner still types for the work of this screen; "short of the vision" names the gap to the Personal Engineering Command Center. Every claim names the module.

## 1. Mission Control (`screens/mission.js`, 87 lines)

| | |
| --- | --- |
| Purpose | Open on what needs the human; across all projects (FR-167, QR-021) |
| Works | Four panels from `overview`: "Needs you" (exceptions with light, reason, record links, copyable command), "Happening now" (open runs), "Completed, verification and cost" (counts, estimated cost), "Since your last visit" (events after a time kept in the browser). Empty, partial, error and "not available" states |
| Missing for B.1 | The registry view of B.1 is not used: the screen reads `overview`, not `/v0/portfolio`; the setup state and the session state per project (FR-178) are not shown |
| Missing for B.2 | An intent that waits for answers, a draft that waits for approval, the third rejected draft (a blocker): none appears; the inbox items of `factory intent` reach `overview.exceptions` only if the core lists them there (the core does: `waits_for`), but the screen does not know the kind and shows the command as text |
| Command line | `factory intent …` for every step of a draft; `factory approve task … --from …`; `factory run`; everything but approve and reject of a change |
| Short of the vision | No knowledge graph; the assistant is a tab of the inspector, not a presence; the screen is a list of panels, not a HUD that reads at a glance; nothing moves live except a quiet refetch every 5 s (IR-026) |

## 2. Projects (`screens/projects.js`, 16 lines; `screens/project.js`, 61 lines; `screens/chain.js`, 53 lines)

| | |
| --- | --- |
| Purpose | The portfolio (B.1) and the workspace of one project |
| Works | A table of `overview.projects` with light, reason, repository, confidentiality, waiting count and last record; the project view with facts, requirements, tasks, latest runs and the code graph tab (FR-165, FR-168); the chain of a requirement as a timeline (FR-168) |
| Missing for B.1 | `/v0/projects` (the registry with the clone state) and `/v0/portfolio` (setup, session, last activity per project, FR-178) are served and not read; no project can be registered from the browser (`factory projects add`); the switcher of RC-012 (B.1-2) is the navigation of one picture, not a switch of context |
| Missing for B.2 | Intents and drafts are not a resource of the contract and not of the server: no `draft/TASK-…` branch, no `intent.md`, `questions.md`, `answers.md`, `rejected.md`, `notes.md` is shown anywhere; a task that exists as a draft only does not appear in the project view |
| Command line | `factory projects add`, `factory intent` (all forms), `factory approve task --from` |
| Short of the vision | The project view is the "HUD" of the contract in name only: a list of facts and tables; no graph of requirement, task, run, evidence and decision at the top left; no live presence of the agent at work |

## 3. Workflows (`screens/workflows.js`, 48 lines; `viz/workflow.js`, 80 lines)

| | |
| --- | --- |
| Purpose | Every task by its seven stages, per project, with the inspector following the selection (FR-168) |
| Works | One SVG canvas per project; a filter by stage state; zoom, pan, fit; a legend; click on stage, task or blocker moves the address and the inspector |
| Missing for B.1 | Nothing: the canvas is per project already |
| Missing for B.2 | A draft has no stage: the seven stages begin at the approval of the states; "intent", "questions", "draft" and "approval of the draft" would be stages before stage 1 and are not drawn |
| Command line | Every command the inspector shows for a stage is text to copy (P-7); `run`, `resume`, `verify`, `merge` are typed |
| Short of the vision | Static shapes; no motion when a stage changes; no agent shown on the stage it works on (vision, section 4) |

## 4. Decisions (`screens/decisions.js`, 27 lines; `approve.js`, 137 lines)

| | |
| --- | --- |
| Purpose | The inbox: what waits for the human, with the decision (FR-141, FR-174) |
| Works | The inbox items filtered by project: kind, task, run, reason, since, decision by, command; `Approve` and `Reject` for a change while a session is open, with the dialog of FR-174 and the token of IR-028; the count in the navigation |
| Missing for B.1 | The inbox is already across projects (RC-012); the session is shown per project only inside the dialog |
| Missing for B.2 | The items of B.2 (answer the questions, approve the draft, reject it, the third rejection) are inbox items of the core with a command, and no more: no questions shown, no draft shown, no reject-with-reason, no approval; the reason of a rejection of a draft cannot be typed here |
| Command line | `factory intent --answers FILE`, `factory intent --reject --reason`, `factory approve task --from`, `factory decide`, `factory approve change` without a session |
| Short of the vision | The inbox is a table; the vision's "Review & Approval Center" shows what is to be decided with its evidence beside it |

## 5. Evidence (`screens/lists.js`, function `evidence`)

| | |
| --- | --- |
| Purpose | What was verified, by which run, with which result (vision: "Traceability & Evidence") |
| Works | The events of kind `evidence` of `overview.activity`, as a table; empty state |
| Missing for B.1 | Nothing new in B.1 |
| Missing for B.2 | Acceptance tests of a draft are not evidence and do not appear; nothing shows that a draft's tests failed on the project as it is (the drafting agent is told they must) |
| Command line | `factory verify RUN-…`; the chain of a requirement is a screen, the evidence itself (the four files of `evidence/EV-…`) is read in the records branch |
| Short of the vision | A list of events, not a trace from requirement to test to run to record; the `verification` resource of the contract (both checks, attestation, phase) is not built |

## 6. Activity (`screens/lists.js`, function `activity`)

| | |
| --- | --- |
| Purpose | Everything that happened, newest first |
| Works | All events of `overview.activity`, cut to the latest N with a note; empty state |
| Missing for B.1 | Nothing |
| Missing for B.2 | The commits of a draft branch are not records and not events: an intent, questions, answers, a draft, a rejection leave no trace here |
| Command line | None for reading; `factory status` and `factory inbox` give the same |
| Short of the vision | No live stream: new events arrive with the 5 s refetch and nothing marks them as new except "Since your last visit" on Mission Control |

## 7. Agents (`screens/lists.js`, function `agents`)

| | |
| --- | --- |
| Purpose | Which agent worked, with which model, on what, with which outcome (vision: "Agent Teams") |
| Works | Per project `workflow.agents`: agent, role, version, models, runs, evidence, outcomes, time worked |
| Missing for B.1 | Nothing |
| Missing for B.2 | The drafting agent is a second role (ADR-0016) and does not appear: its runs are not runs of the factory, its model and its turns are in the draft report the core never stores |
| Command line | None |
| Short of the vision | The vision's agent team as connected units, each on its task, is not drawn; this is a table of one row per agent |

## 8. Costs (`screens/lists.js`, function `costs`; `ask.js` for the assistant's use)

| | |
| --- | --- |
| Purpose | Estimated cost per project, task and model; the assistant's use (FR-170) |
| Works | `summary.use` per project with "Estimated, not billed"; the assistant's use from `/v0/assistant` |
| Missing for B.1 | A sum across projects is not shown; each project is a table of its own |
| Missing for B.2 | The drafting job's use (turns, tokens, model) is not counted anywhere: the draft report is read by the core and not kept |
| Command line | `factory use` |
| Short of the vision | No budget (FR-144, null in the contract), no human time (FR-145), no trend |

## 9. Across the screens

- **The assistant** (`ask.js`, `inspector.js`): a tab "Ask" in the inspector; eight reading tools; it can navigate. It is not a visible presence on every screen and it knows nothing of intents or drafts.
- **Live updates** (`data.js`, `/v0/events`): one `stream.reset` every 5 s when something moved, then a full refetch. Nothing is pushed per event; nothing is animated.
- **The design** (`tokens.css`, `app.css`): ten colour tokens, dark by default, the four lights of the traffic light; calm, readable, not dense; no grid pattern, no graph as the first thing seen; coral is "highlights in code" only.
- **What is not in the contract at all**: intents, drafts, the registry as a screen, the setup and session state per project, the drafting agent's use, a graph of the project (requirement → task → run → evidence → decision; the code graph of FR-165 is another thing).

## 10. Capability × CLI / backend / browser

"CLI" is the command; "backend" is the route of `factory serve` or the resource of the contract; "browser" is what the screen offers. ● built, ○ served or specified but not shown, — nothing.

| Capability | CLI | Backend | Browser |
| --- | --- | --- | --- |
| See all projects with their light | ● `overview`, `portfolio` | ● `/v0/overview`, `/v0/portfolio`, `/v0/projects` | ● Mission Control, Projects (from `overview` only) |
| Register, list, remove a project | ● `projects add/list/remove` | — | — |
| Setup and session state per project | ● `portfolio` | ○ `/v0/portfolio` | — |
| See one project: requirements, tasks, runs | ● `status`, `chain`, `workflow` | ● `/v0/projects/{p}`, `/chains`, `/workflow` | ● Project, Chain, Workflows |
| Code graph | ● `graph` | ● `/v0/projects/{p}/graph` | ● Project, tab |
| Write an intent | ● `intent TASK "…"` | — | — |
| See the questions of the drafting agent | ● `intent TASK` | — | — |
| Answer the questions | ● `intent --answers FILE` | — | — |
| See a draft (requirement, task, tests, notes, diff against the rejected one) | ● `intent TASK` | — | — |
| Reject a draft with a reason | ● `intent --reject --reason` | — | — |
| Approve a draft (merge as owner change, sign the states) | ● `approve task --from` | — | — |
| Approve the states of a task | ● `approve task` | — | — |
| Start a run | ● `run` | — | — |
| Follow a run, resume | ● `run`, `resume`, `verify` | ○ `workflow`, `activity` | ● Workflows (state), Activity (events) |
| See the inbox across projects | ● `inbox`, `portfolio` | ● `/v0/inbox` | ● Decisions, Mission Control |
| Approve or reject a change in a session | ● `approve change --session`, `reject --session` | ● `POST /v0/changes/{run}/{approve\|reject}` | ● Decisions (dialog, token) |
| Approve or reject a change with the human key | ● `approve change`, `reject` | — | — (command as text) |
| Decide a blocker | ● `decide` | — | — (command as text) |
| Merge an approved change | ● `merge` | — | — (command as text) |
| Merge an owner change | ● `merge owner` | — | — |
| Open or close a session | ● `session open/close` | ○ `GET /v0/session` (status) | ○ "session open" in the top bar |
| Recover a failed step (`doctor`, `shipped`) | ● `doctor`, `shipped` | ○ `environment` (contract, not built) | — |
| Evidence and verification of a run | ● `verify`, records | ○ `verification` (contract, not built) | ● Evidence (events only) |
| Agents and their work | ● `workflow` | ● `workflow.agents` | ● Agents |
| Cost and use | ● `use` | ● `summary.use`, `/v0/assistant` | ● Costs |
| Ask the assistant | — | ● `POST /v0/ask` | ● Inspector, tab Ask |
| Public snapshot | ● `export --public` | — | ● bundle without controls |
| Live update | — | ● `/v0/events` (reset every 5 s) | ● quiet refetch |

Reading of the table: of 28 capabilities, 12 have a browser view (● in the last column); of the eight that stage B added (rows 2, 3 and 6 to 11), none has one. Every writing capability but one (the decision of a change in a session) is the terminal's.
