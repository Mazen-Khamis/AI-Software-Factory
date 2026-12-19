# RC-018 (draft): Stage C.1, the Command Center as the Owner's Working Surface

Status: **approved, 20 Dec 2026, Mazen Khamis.** Draft 1, 19 Dec 2026, written by a coding agent from a task of the human; approved with the decisions of section 8. The rows of section 3 are entered in the requirement files, the rewording of section 3.4 is made there, and section 4 is applied to the vision as version 1.2. Nothing of it is built yet. The decision record is [ADR-0022](../../03-architecture/adr/ADR-0022-session-at-server-start.md) (proposed); with this record the owner also accepts [ADR-0018](../../03-architecture/adr/ADR-0018-actions-from-the-browser.md) (proposed 12 Dec 2026), points 2 and 3. The identifiers of the rows below are the next free ones at the time of writing; the human assigns them at approval. FR-193 is not used: the task named the rows as they stand here.

## 1. The row for `changes.md`

| ID | Date | Affected IDs | What changed | Reason | Effects on requirements, tests, architecture, effort | Approved by, date |
| --- | --- | --- | --- | --- | --- | --- |
| RC-018 | 19 Dec 2026 | **Proposed, not approved.** New: FR-190, FR-191, FR-192, FR-194, FR-195, IR-035, SR-055, SR-056 (worded in the draft, not in the requirement files). Would reword FR-174, FR-173, SR-047, FR-164 and IR-025 (section 3); would change the vision, sections 11 and 17 (section 4). Stage plan: stage C becomes C.1 and C.2 | Stage C is split. C.1, local, until 15 Jan 2027: the command center becomes the owner's working surface, with four flows in the browser and no command typed but the start of the server once a day; the core runs in the background of the local server; signing happens once a day, when the server starts, in a session opened in the owner's terminal (ADR-0022); a public read-only view of an open project meets C1. C.2, after C.1: hosted, with sign-in for invited users. The owner accepts ADR-0018, points 2 and 3, with this record; registering a project stays in the terminal in C.1. CLI and server reach every operation through the same application functions; the server no longer parses the output of the CLI for a new route. | The owner types a command for nearly every step of stage B; the vision asks for an interactive control surface (section 2, G8) and the MVP for J1 to J9 in the browser (stage C, FR-162). C1 asks for a public address. | Requirements: eight new rows, five reworded (section 3). Tests: one per new row, in the kind of FR-174's tests. Architecture: ADR-0022, ADR-0018 accepted; the gate and the merge rule change (shipped files, ADR-0008); a split of the CLI module into groups and one layer of application functions (C.1a, C.1b). Effort: the stage up to 15 Jan 2027. Live acceptance: VR-022. | |

## 2. Purpose and the four flows

Stage C is split in two:

- **C.1, local, until 15 Jan 2027.** The command center is where the owner works. Four flows run in the browser without a command typed. The core runs in the background of the local server, so a plan goes on while no browser is open. Signing happens once a day, when the server starts (ADR-0022). A public read-only view of an open project meets constraint C1 (section 17 of the vision).
- **C.2, after C.1.** The same core, hosted, with sign-in for invited users. Not worded in this record.

The four flows of C.1:

| Flow | What the owner does in the browser |
| --- | --- |
| F1 Overview and inbox | sees the portfolio, what waits and why, and the cost |
| F2 From an intent to an approved plan | submits an intent, answers the questions, rejects a draft with a reason, reviews the draft and the plan, approves the plan |
| F3 A plan, live | starts, pauses and resumes a plan; follows its runs, attempts, reviews, budget and session live; the plan keeps running with the browser closed |
| F4 Decisions | approves, rejects and merges a change; decides a blocker; raises a budget; dismisses or follows a proposal of the General Manager |

ADR-0018 is accepted with this record for its points 2 and 3: submit an intent, answer the questions, reject a draft, start a run (point 2); merge an approved change, resume and verify (point 3). Registering a project, the first operation of point 3, stays in the terminal in C.1. The operations that need the owner's authority, which ADR-0018 point 4 kept in the terminal, move to the browser by ADR-0022, inside a session.

CLI and server reach every operation through the same application functions. A new route calls such a function; it does not start the CLI and parse its output, as `adapters.py` does today for the two routes of IR-028.

## 3. The requirement rows proposed

All with the stage `C` and the state `active`; in force only with the approval of RC-018.

### 3.1 Functional (`01-functional.md`)

| ID | Requirement | Source | Stage | State | Verification |
| --- | --- | --- | --- | --- | --- |
| FR-190 | The owner must be able to go through the flows F1 to F4 of RC-018 in the browser without typing a command, except starting the server once per day. (Stage C.1, RC-018.) | G8, R6, FR-162 | C | active | Demonstration: VR-022, the owner goes through J1 to J8 for one new change of the reference project in the browser. |
| FR-191 | A plan started from the command center must keep running while no browser is open, and must pause in a recorded, resumable state when the server stops. (Stage C.1, RC-018.) | G8, FR-181 | C | active | Test: A plan started through the route runs on with no client connected; stopping the server leaves a recorded pause from which `plan resume` continues. |
| FR-192 | Every operation that needs the owner's authority must be signed with the human key in the owner's terminal, or with the session key of a session opened there; never in the browser, never by the server process itself. (Stage C.1, RC-018, ADR-0022.) | G4, P3, SR-006, ADR-0005 | C | active | Test: Each route of an operation of the owner's authority is refused without a session and names the command; with a session, the record is signed by the session key and names the session. Inspection: the server's code holds no call that signs. |
| FR-194 | A public read-only view must show an open project's portfolio, plans, runs, reviews and evidence, without any action and without any key. (Stage C.1, RC-018; meets C1.) | C1, FR-166, R8 | C | active | Test: The view answers GET only, offers no control, and its process holds no key path. Demonstration: VR-022, the view is reachable and shows the same state as the local command center. |
| FR-195 | The CLI and the server must reach the same operations through the same application functions; neither may import the other's interface code. (Stage C.1, RC-018.) | R6, R7 | C | active | Test: An import check finds no import from the CLI's interface in the server and none from the server in the CLI; each route of IR-035 calls the application function the CLI command calls. |

### 3.2 Interfaces (`02-interfaces.md`)

| ID | Requirement | Source | Stage | State | Verification |
| --- | --- | --- | --- | --- | --- |
| IR-035 | `factory serve` must offer the routes of ADR-0018, points 2 and 3 (without registering a project), and the routes of ADR-0022, each in the pattern of IR-028: `POST` with the identifier in the path and typed text in the body, same origin, loopback, the page token, a rate limit, the core's answer returned unchanged. (Stage C.1, RC-018.) | IR-025, IR-028, FR-174 | C | active | Test: Per route, a request without the token, from another origin or another host, or beyond the rate limit is refused and nothing is written. |

### 3.3 Security (`05-security.md`)

| ID | Requirement | Source | Stage | State | Verification |
| --- | --- | --- | --- | --- | --- |
| SR-055 | The server process and the public view must never hold a key path, a passphrase or the human key in their environment or their logs. (Stage C.1, RC-018, ADR-0022.) | SR-006, C3, ADR-0005 | C | active | Test: The environment and the log of a server started with a session hold no path of the human key and no passphrase; the public view's hold no key path at all. |
| SR-056 | A session's scope (operations, projects, plans, budget per plan, hours, number of signatures) must be set by the signed policy; the core and the gate must refuse what lies outside it. (Stage C.1, RC-018, ADR-0022.) | SR-047, FR-171 | C | active | Test: For each field of the scope, an operation just outside it is refused by the core and, for a record that reaches the records branch, by the gate. |

### 3.4 Rows that would be reworded

The accepted records are not changed by this draft; the new wording is proposed here and in ADR-0022.

| Row | What it says today | What would change |
| --- | --- | --- |
| FR-174 | "no control may open a session" | The session is opened only when the server starts, in the owner's terminal (`factory serve --session`); the browser never opens one (ADR-0022, c). |
| FR-173 | "Every other signed record must still need the human key and the passphrase" | The kinds of ADR-0022 (b) may be signed with the session key under the policy; every other signed record still needs the human key. |
| SR-047 | refuses "whatever the policy says, a session approval of states, of a plan, a decision" and bounds a grant by four hours | Counts such records under a valid grant and the policy; the bound of hours becomes twelve. |
| FR-164, IR-025 | read-only but for the named exceptions; GET only but for IR-027 and IR-028 | The exceptions gain the routes of IR-035. |

## 4. Proposed change of the vision

The owner would copy this section into [docs/01-vision/changes.md](../../01-vision/changes.md) as version 1.2. Nothing of it is applied to `vision.md` by this draft.

> ## Version 1.2 – stage C split (RC-018)
>
> | No. | Where | Change | Reason |
> | --- | --- | --- | --- |
> | 1 | Section 11, stages, row B | The content names what stage B built: Analyst, Planner, Test Designer, Reviewer and Security Engineer; the three approvals; plans with graded approvals; a General Manager. The Architect is selected for a plan but not executed. The change impact preview moves to stage D. | Stage B as released in v0.3.0. |
> | 2 | Section 11, stages, row C | Split into C.1, local: the command center is the owner's working surface (four flows in the browser, the core in the background of the local server, signing once a day at the start of the server, a public read-only view of an open project); and C.2, hosted, with sign-in for invited users. | RC-018, ADR-0022. |
> | 3 | Section 11, stages, row D | Gains the change impact preview (J9) in a first version. | Moved from row B. |
> | 4 | Section 11, table "In the MVP", row "Operating mode" | "Local first (C.1), with a public read-only view; hosted for invited users (C.2)." | RC-018. |
> | 5 | Section 17, C1, consequence | "Met in C.1 by the public read-only view; hosted mode in C.2." | RC-018. |
>
> The MVP's own "done when" stays unchanged.

## 5. Done when, for C.1

1. The owner goes through J1 to J8 for one new change of the reference project in the browser.
2. A plan keeps running with the browser closed, and resumes after a restart of the server.
3. The public view is reachable and shows the same state, read-only.
4. A live acceptance record VR-022 states the result.

## 6. What the change does not do

- It hosts nothing and signs nobody in: that is C.2.
- It does not move the human key: the key signs in the owner's terminal, once, when the session opens (ADR-0005, point 2).
- It lets the browser open no session (FR-174 as reworded).
- It keeps the registering of a project in the terminal.
- It changes no accepted decision record: ADR-0013 is added to by ADR-0022, not reworded.

## 7. Order if approved

1. The human accepts ADR-0018 (points 2 and 3), ADR-0022 and this row, enters the rows of section 3, rewords the rows of section 3.4 and copies section 4 into the change history of the vision.
2. C.1a: the CLI's commands split into groups (pure restructuring).
3. C.1b: one layer of application functions, used by CLI and server; the import cycle between `cli` and `center` resolved.
4. C.1c: `factory serve --session`, the widened policy, the routes of IR-035; the gate and the merge rule for the new kinds, shipped under ADR-0008.
5. C.1d: the flows F1 to F4 in the second frontend; the plan in the background of the server.
6. C.1e: the public read-only view.
7. Acceptance by the human: VR-022.

## 8. Open for the human

Decided by the owner on 20 Dec 2026: point 1 by option 1 of ADR-0022 (the session key signs the owner commit of a draft; ADR-0009, point 2, is added to); point 2 by one grant per project, opened when the server starts; the bound of hours is twelve, and a session ends when the server stops; point 3: the core signs in a process of its own, as IR-028 does today; point 4 stays open until C.1e.

1. The open point of ADR-0022 on `approve task --from draft/…`.
2. A session today is one grant on the records branch of one project; a server for several projects needs one grant per project or a grant that names several. Which one.
3. Whether a route runs the application function in the server's process or in a process of its own, as IR-028 does today. SR-055 forbids the human key's path and the passphrase there; the session key's file is read by the core in either case.
4. The address and the hosting of the public view of C.1 (a static export published by the owner, or a server of its own).
