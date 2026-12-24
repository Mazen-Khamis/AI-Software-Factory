# C.1d-1: the four flows of C.1 in the React frontend

Branch `wp/c1d-flows-frontend`, from `main` cf93313, **rebased on package 2 (`wp/c1d-jobs-backend`, 0a7ae17)**, which removes the old frontend, serves `next/dist` at `/`, adds the jobs and the widened session resource. Sources: RC-018, RC-019, RC-020; ADR-0017 (the step "after UI.1": one frontend), ADR-0018, ADR-0022; FR-164, FR-166, FR-167, FR-174, FR-190, FR-191, FR-192, FR-194, IR-035, SR-055, SR-056; the command-center contract; the skills `command-center-ui`, `readable-code`, `factory-work-package`.

## 1. Read first

1. **Every write goes through one component pair, `Act` and `Confirm`** (`src/Act.tsx`, `src/Confirm.tsx`), driven by one table of the operations (`src/actions.ts`: route, typed field, whether a session is needed, equivalent command). Read these three files first: they are the whole FR-174 pattern. The page sends identifiers in the path, one typed field in the body and `X-Factory-Token`; nothing before the second click.
2. **Jobs.** A `202 {"job", "resource"}` answer is followed with `GET /v0/jobs/<job>` every 2 seconds until `done` or `failed` (`followJob` in `src/data.ts`); the dialog shows running, done or failed live and then the core's answer in full. Package 2 provides the route; here it is mocked in the tests.
3. **Read-only mode** (`window.FACTORY_READ_ONLY === true`, read once at start): no `Act` renders, no `Command` renders, no token is read, no `EventSource`, no assistant, no POST; the data comes from `window.FACTORY_DATA` keyed by the path after `/v0/` without a query string; a missing key gives "not in this snapshot". The one control left is the project selector in the top bar, a `<select>` that only changes the address (navigation, no write). Tested in `src/readonly.test.tsx`.
4. **Two dependency changes, one lock change**: `happy-dom` 21.0.4 added (dev; a DOM for the interaction tests: second click, dialog, polling), `playwright` 1.58.2 removed (its only use, `browser.mjs`, tested the preview mode that is gone). `npm ci --ignore-scripts` works; `npm audit` found 0 vulnerabilities.
5. **Screens of the old frontend not ported** are listed in section 4.4: the two drawn views (workflow canvas, code graph), the chain screen, the inspector, the bottom panel, the palette and the keyboard shortcuts. Package 2 deletes the old frontend, so they are gone until a later package builds them.

## 2. What was built, and how to run it

The React app under `src/factory/center/next/` is now the one command center. Screens and their addresses (the format of FR-167 is kept: `#/projects/<id>/<screen>/tasks/<TASK>/runs/<RUN>?case=…`; `#/inbox` still opens Decisions):

| Screen | Address | What it shows | Writes (IR-035, IR-028) |
| --- | --- | --- | --- |
| Overview (F1) | `#/` | the inbox ("Needs you"), the General Manager, the project lines with the **session of each project** (id, valid until, count used/max or decisions left, approves, projects, plans, budget per plan, hours, approvals at most, policy hash) or "No session · start `factory serve --session`", the activity | closeSession |
| Decisions (F1, F4) | `#/decisions`, `#/projects/<id>/decisions` | each waiting item with kind, reason, run, record, since, decision by; the core's command as text; the audit list of what the plans approved | approve_change: approveChange, rejectChange (reason); approve_states: approveStates; blocker: decideBlocker retry and abandon (note); merge: mergeChange; open_run: resumeRun, verifyRun |
| Projects | `#/projects` | the registry: each project, readable or not, with its error | – |
| Project | `#/projects/<id>` | status, repository, folder, agent; the session; requirements and tasks; latest runs with their verification; the sums | per task approveStates, startRun; per run mergeChange, resumeRun, verifyRun (folded under "Act on the run") |
| Intent (F2) | `#/projects/<id>/intent[/tasks/<TASK>]` | the task identifier; the drafter's answer as the core gave it (branch, head, phase, waits for, files, redraft changes); the session | submitIntent (job, text), answerQuestions (job, text), rejectDraft (reason), approveDraft, approveStates, startRun |
| Plans (F3) | `#/plans`, `#/projects/<id>/plans` | each plan with goal, state, budget used against the budget, team, tasks with attempts, reviews and findings, the audit list; the **live state** from `GET /v0/plans/<plan>/live` read every 3 seconds (once in the snapshot) | approvePlan (the dialog names the budget in minutes and USD and the tasks), startPlan, pausePlan (reason), resumePlan |
| Session | `#/projects/<id>/session` | the session panel alone | closeSession |
| Workflows, Agents | `#/workflows`, `#/agents`, per project | the workflow as a list of requirements, tasks and stages; the agents the records name | – |
| Activity, Evidence, Costs | `#/activity`, `#/evidence`, `#/costs` | the events; the counts of evidence per project; the estimated cost per project | – |

Every screen has its states: loading (`role="status"`, "Loading …"), empty (a sentence that says what would appear), error (`role="alert"` with the core's text and its next step), normal; "not available" for a value the core does not deliver; "not in this snapshot" in read-only mode. The dialog has `role="dialog"`, `aria-modal`, a title, focus moved into it, Tab kept inside, Escape to close (not while sending); tables have column headers; every status is colour, shape and word together.

Run, in the agent's container or on a machine without keys:

```
cd src/factory/center/next
npm ci --ignore-scripts && npm run build && npm test
```

With package 2 merged: `factory serve --mock`, open `http://127.0.0.1:<port>/`. Until then the built page is served at `/next/` by the existing server (assets are relative, so both work).

## 3. Decisions

1. **One frontend, the preview mode dropped.** The React app's `?mode=preview` simulation (`Studio.tsx`, `future/api.ts`, the sample fixtures bundled into the page, `browser.mjs`) was a stand-in for writes that now exist. Removed; the bundle no longer holds fixtures.
2. **The typed field lives in the dialog.** An intent, an answer, a reason or a note is typed in the dialog of `Confirm`, after the first click; the second click sends it. One pattern for all seventeen controls, and nothing is typed on the page that could be sent by accident.
3. **The equivalent command is composed from identifiers for display only** (`actions.ts`), as the old `approve.js` composed the rejection's command. Nothing of it is sent. Where the core answers a command (`next.command`, the inbox item's `command`) it is shown as well.
4. **Without a session, a control of the owner's authority is disabled and shows two commands**: `factory serve --session` (what opens a session) and the operation's own terminal command. The decision on a change (IR-028) is treated the same way, as FR-174 asks: its controls are live only while the session of the item's project is open.
5. **A job is recognised by its body** (`{"job", "resource"}` without `outcome`), and followed at `resource`. A job answer the server does not know (`GET` refused) is shown as failed with the server's envelope.
6. **The session's scope is read from the generated type of the contract** (`schemas/session.schema.json` after package 2: `count`, `approves`, `projects`, `budget_per_plan_usd`, `max_hours`, `max_approvals`, all required and nullable). A real project of before ADR-0022 delivers null for `projects` and `budget_per_plan_usd` at the top (package 2's deviation 2); then the policy's clause is shown; what neither holds is "not available" (null and undefined alike). `count` null shows "left <approvals_left>". Nothing is computed.
7. **`tokens.css` moved into the bundle** (`src/tokens.css`, the tokens of the skill unchanged). The old page served `/tokens.css` from the static folder that package 2 deletes; the exported folder has no server. Package 2 may delete `static/tokens.css`.
8. **Build:** `vite build --base=./`, `modulePreload: false`, `cssCodeSplit: false`, `inlineDynamicImports: true`, no manual chunks (`vite.config.ts`). The output is one JS file and one CSS file; the JS parses as a classic script (`new Function(source)` in Node succeeds: no `import`, `export`, `import.meta` or top-level `await`). Caveat for package 2: a module runs in strict mode and a classic script does not; the bundle is written for strict mode and was not run as a classic script in a browser here.
9. **The drafter's questions are not in the contract.** `factory intent --json` names the files and `waits_for`, not the text of `questions.md`. The Intent screen says where the questions are (`<folder>/questions.md` on `draft/<TASK>`) and marks the text "not available". A later package needs a GET resource for a draft (section 4.1).
10. **The draft's state is what the core answered last in this page.** No resource reads a draft branch, so a fresh page shows the intent form and a sentence saying that; after an answer the draft and its controls appear.
11. **Decisions and Inbox are one screen** named Decisions (FR-167's name), reached by both `#/decisions` and `#/inbox`.
12. **No theme toggle in read-only mode**, so that the snapshot holds no `<button>` at all (the tests assert it); the colours follow the system scheme through `color-scheme`.

## 4. Uncertain or not done

### 4.1 Needs another package

1. Package 2: `GET /v0/jobs/{job}`, the 202 answers of the six long operations, the widened session fields, `/` serving `dist`, the redirect of `/next/`, the removal of `static/` (including `tokens.css`), the export writing `FACTORY_READ_ONLY` and `FACTORY_DATA` before the inlined script. All mocked here.
2. A read resource for a draft branch (the questions of the drafter, the draft's files and state) so that F2 can start from a reload, not only from the answer of the last write. Not in the contract; nothing was built for it.
3. The `202 {job, resource}` answer of a write has no schema of its own; `Started` in `data.ts` is the one hand-written type left (two fields). `Job` and `Session` come from `generated/` (ADR-0017 point 5).

### 4.2 Not verified

- No browser run and no screenshots: the host has no server for the new routes (package 2) and Playwright was removed. The skill's "screenshot of each screen in dark and light" is not met; the states are covered by the DOM tests only.
- The Python suite was not run (the task forbids it on this host). `tests/unit/test_next.py` rebuilds `dist` in CI and compares bytes; the build here reproduced byte for byte twice.
- The bundle as a classic script was parsed, not executed, in a browser (decision 8).

### 4.3 Open to the owner

- Whether `mergeChange`, `resumeRun` and `verifyRun` should be offered on every run row (as now, folded) or only on the runs the inbox names. The core refuses what does not apply and the refusal is shown.
- Whether `startRun` should also need a session (ADR-0018 open point 1). Here it does not, as `routes.py` does not.

### 4.4 Screens of the old frontend not ported (dropped with package 2)

| Old module | What it was | Why not now |
| --- | --- | --- |
| `screens/workflows.js`, `viz/workflow.js`, `viz/svg.js` | the SVG canvas of each task's seven stages, zoom and drag, state filter | drawing; F1–F4 do not need it; the Workflows screen shows the same data as a list |
| `screens/project.js` tab "Code graph", `viz/graph.js` | the code graph of a project (`/graph`) | drawing; not needed by F1–F4 |
| `screens/chain.js` | the chain of a requirement (`/chains/REQ-…`) with the timeline of its records | not needed by F1–F4; no link to it remains |
| `inspector.js` | the side inspector following the selection: task, stage, run, record, agent details, the trace of a run | the data is shown inline (details, tables); selection by address still marks the row |
| `bottom.js`, `viz/timeline.js` | the bottom panel: timeline chart, verification history, durations and counts, cost and use tables | charts and sums; the `/v0/assistant` use table included |
| `palette.js` | Ctrl+K: jump to anything, copy a command | not needed by F1–F4 |
| `app.js` keys `1`–`9`, `[`, `b`, `?` and the help dialog; the collapsible navigation; the "mock case" links | shortcuts and the shell's folding | not ported; the navigation is a list of links reachable by Tab |
| `screens/mission.js` "Since your last visit", "Happening now", "Latest completed work" | three panels of Mission Control | the inbox, the lines and the activity cover F1; the last-visit memory used `localStorage` |
| `screens/lists.js` evidence and activity as event **tables** with record links; costs with the per-model use table | list screens | kept as simpler lists (counts, events) |
| `screens/projects.js` as a table with waiting counts and last record | the Projects screen | the Projects screen now shows the registry (`/v0/projects`), readable or not |

### 4.5 Also removed from the React app

The preview mode and its `Studio` ("Start work"), the `Decision` component (replaced by `Act approveChange`/`rejectChange`), `browser.mjs`.

## 5. Checks

All on the host with Node 24.13.0 and npm 11.6.2, in the worktree `asf-c1d-1`, after `npm ci --ignore-scripts` (exit 0, 0 vulnerabilities); the figures are those after the rebase on package 2.

- `npx tsc`: no error, no warning.
- `npm test` (vitest 4.1.12, happy-dom): **Test Files 4 passed (4), Tests 84 passed (84)**, duration 2.1 s; no React warning in the output. Files: `App.test.tsx` (every screen in normal, empty, partial, error and loading: 53 cases; "not available"), `data.test.ts` (route round trip; the token, the path and the body of a write; a job polled every 2 s from `job.running` to `job.normal`; `job.failed`; an unknown job, `job.error`; the event stream), `flows.test.tsx` (F1 session scope and no-session command; F1/F4 inbox controls enabled and disabled; FR-174 second click, dialog facts, token, no body; rejection reason required and sent alone, Escape and Cancel; a refusal shown in full; F2 intent as a job to done and the draft; a job to failed; F3 budget, live polling, pause with reason; F3 without a session; F4 blocker with note), `readonly.test.tsx` (six addresses render with no button, form, textarea, input, token, fetch or EventSource; the snapshot's session, inbox and plans; a query string dropped; "not in this snapshot" without an alert).
- `npm run build`: `dist/index.html 0.44 kB`, `dist/assets/style-fr2x-T_P.css 5.28 kB`, `dist/assets/index-aDIKKYnN.js 233.50 kB`; "✓ built in 696ms"; no warning. Exactly one JS and one CSS file; `index.html` references `./assets/…`.
- Reproducible: two builds from a clean `dist` gave identical SHA-256 sums (`index.html c7fa60fc…`, `index-aDIKKYnN.js a726ed90…`, `style-fr2x-T_P.css 2616c425…`); the bundle holds no path of this machine.
- `new Function(bundle)` in Node: parses as a classic script.
- Not run here: the Python suite, `actionlint`, `tools/check_protected_files.py`, `tools/make_gate_script.py --check`, `tools/check_packages.py` (the coordinator or CI runs them; no file outside `src/factory/center/next/`, this report and the AI use log changed).

## 6. Integration with package 2

Rebased on `wp/c1d-jobs-backend` 0a7ae17 without a conflict (no file is in both packages). The rebase brought the new contract: `npm run generate` now yields `generated/job.ts` and a `Session` with the top-level scope; `SessionData` and the hand-written `Job` were dropped for the generated types; a `folder` the registry does not deliver (`projects.schema.json`, now optional) is "not available". The coordinator ran the bundle as a classic inline script in read-only mode against the fixtures (`#/`, `#/decisions`, `#/projects`, `#/plans`): no error, no fetch, no `EventSource`. Not yet re-run after the rebase: the Python suite (`tests/unit/test_next.py` reproduces `dist` in CI).

## 7. Diff size

`git diff --shortstat`: 36 files, +1,435 −673 in all. Without `dist` and the lock file: 30 files, +1,322 −612; the lock: +101 −48 (happy-dom in, playwright out). Why over 400: the package replaces the shell, the data layer and every screen of the React app (ten new source files of 34 to 137 lines, four rewritten), adds the four flows with seventeen controls, and 415 lines of tests in four files. Splitting would have left a frontend with half of the flows on `main`.
