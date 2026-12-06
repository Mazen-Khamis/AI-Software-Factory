# The command center: handbook for the frontend

For someone who changes the frontend of the command center and has not seen it before. It covers how the frontend is built, where it ends and the core begins, how to run it, how to add a panel or a screen, and the rules. Setup and pull requests are in [CONTRIBUTING.md](../../../CONTRIBUTING.md); the terms are in the [glossary](../../../docs/GLOSSARY.md).

## What it is

`factory serve` starts a small server on `127.0.0.1`. It serves the files under `static/` and answers a handful of `GET` requests with JSON. The page in the browser draws those answers. That is all: no framework, no build step, no package manager, no dependency. You edit a file under `static/`, reload the page, and see the change.

```text
 browser                                  server (this folder)                    core
 ───────                                  ────────────────────                    ────
 static/index.html, app.js, …   GET /     server.py serves static/
 data.js  ── GET /v0/overview ──────────► server.py ─► adapters.py
                                            MockAdapter: reads a fixture (JSON file)
                                            LiveAdapter: runs a reading command ──► `factory overview --json` …
                                          resources.py: renames fields to the contract
```

## Run it

```
factory serve --mock
```

Then open `http://127.0.0.1:8787/`. Mock mode answers with the fixtures of the contract and needs no project, no key and no network. Static files are read at every request, so a reload shows your change; restart the server only after a change of a Python file.

Useful in the address:

| Address | Effect |
| --- | --- |
| `?theme=light` or `?theme=dark` before the `#` | forces a theme |
| `?live=off` before the `#` | opens no event stream; the page stays as it is |
| `#/?case=empty`, `case=error`, `case=warning`, `case=normal` | mock mode only: answers with that fixture, to see every state of a screen |
| `#/projects/trusscalc/workflows/tasks/TASK-0002` | every selection has an address; reload and back keep it |

Against a real project the command is `factory serve --project FOLDER`. A newcomer does not need that.

## How the frontend is built

Everything is under `static/`. Each file starts with a comment that says what it is for.

| Layer | Files | What it does | What it must not do |
| --- | --- | --- | --- |
| Data | `data.js` | The only place that fetches. `get(path)` asks once and keeps the answer; `picture()` collects what every screen starts from; `listen()` fetches again when the server says something moved | Decide or compute anything |
| State | `state.js` | What the address selects (`parse`, `link`), the names of the screens (`TITLES`), and the few things the browser remembers | Hold data of the core |
| Components | `shared.js`, `inspector.js`, `bottom.js`, `palette.js` | The elements that show a value: `el`, `panel`, `table`, `facts`, `shown`, `status`, `light`, `command`, `pick`; the inspector on the right, the bottom panel, the palette (`Ctrl+K`) | Fetch |
| Drawings | `viz/` | SVG drawn by hand: the workflow canvas, the timeline, the code graph | Derive a state: a drawing shows the state it is given |
| Screens | `screens/` | One module per screen. A screen exports `render(picture, selection, answers)` and returns the panels to show | Fetch by itself; it names what it needs in `needs(selection)` |
| Shell | `app.js`, `index.html` | Joins the modules: navigation, top bar, the screen the address names, keys | Hold a rule of its own |
| Styling | `tokens.css`, `app.css` | `tokens.css` holds the only colours and fonts; `app.css` uses them | Name a colour or a font directly |

How a page comes to be: `app.js` reads the address (`parse`), asks `data.js` for the picture, calls `render` of the screen the address names, and puts the result into `<main>`. The inspector and the bottom panel are drawn from the same picture.

## The boundary to the core

The frontend depends on one thing: the contract `factory/command-center/0` in [`docs/03-architecture/spec/command-center/`](../../../docs/03-architecture/spec/command-center/).

| Thing | Where | Use |
| --- | --- | --- |
| The contract | [contract.md](../../../docs/03-architecture/spec/command-center/contract.md) | which resources exist and what each field means |
| Schemas | `schemas/*.schema.json` beside it | the exact form of every answer |
| Fixtures | `fixtures/*.json` beside it | example answers, one file per resource and case; the data of mock mode |
| Operations | `openapi.json` beside it | the paths |
| Where each field comes from | [core-mapping.md](../../../docs/03-architecture/spec/command-center/core-mapping.md) | which command of the core delivers it |

The routes the server answers, all with `GET`:

| Path | Resource |
| --- | --- |
| `/v0/overview` | every project with its traffic light, sums, latest merged change and events |
| `/v0/inbox` | what waits for the human |
| `/v0/projects/{project}` | one project: requirements, tasks, runs |
| `/v0/projects/{project}/chains/{REQ-…}` | the chain of one requirement |
| `/v0/projects/{project}/graph` | the graph of the code |
| `/v0/projects/{project}/workflow` | the stages of every task, the runs, the agents |
| `/v0/session` | whether a session is open, what is left of it and the clause of its policy; never the key (RC-005, proposed) |
| `/v0/events` | a stream that only says "fetch again" |

Two more routes belong to the assistant and are no part of the contract yet (RC-009, proposed): `GET /v0/assistant` says whether it is configured and what it used, and `POST /v0/ask` takes a question. See [The assistant](#the-assistant-the-tab-ask).

One route takes a decision (RC-005, second step, proposed): `POST /v0/changes/{RUN-…}/approve` and `/reject`, sent by `approve.js` after the human confirmed the dialog of a click, while a session is open. The request names the run in its path; an approval carries no body, a rejection carries the reason the human typed as JSON and nothing else. The server takes it only from its own page, with the token it made at its start and wrote into `index.html`, and hands the identifier, and the reason, to the core in a process of its own (`factory approve change RUN --session`, `factory reject RUN --session --reason …`); the core checks the policy, the grant, its time, its count and, for an approval, the evidence of exactly the head commit, and signs with the session key or refuses. See [Approve and Reject](#approve-and-reject-a-click-in-a-session).

Every answer has the same envelope: `outcome`, `data`, `next`, `error`, `derived`. `data.js` gives a screen only the `data` of an answer whose outcome is `done` or `nothing_to_do`; anything else is shown as an error panel by the shell.

What belongs to whom:

- **Yours:** how an existing field is shown: a text, a label, a panel, a table, a drawing, a style.
- **The owner's:** a new field, a new resource, a new route, any Python file. Those change the contract and need a requirement. If the field you want is not in the fixture, it does not exist yet: ask for it in an issue or a pull request, and build nothing that pretends it is there.

## The rules

1. **Read-only.** Only `GET`, with two exceptions that are not yours to extend: `ask.js` sends the question of the tab `Ask` with `POST /v0/ask`, and `approve.js` sends a confirmed decision with `POST /v0/changes/{run}/{approve,reject}` while a session is open (RC-005, proposed). No form that sends data, no other `POST`, no WebSocket, no other control that approves, signs, merges or writes. An action is shown with `command(text)`: the command as text, with a button that copies it. The human types it in a terminal.
2. **Nothing invented.** No status, sum or verdict is computed in the browser. Show the field as it is delivered.
3. **"Not available" stays visible.** A field the answer lacks is shown as "not available" (`shown(undefined)`), a field that says "none" as a dash (`shown(null)`). Never show a missing value as zero, as empty, or as success.
4. **Every screen has every state.** Normal, empty, loading and error. An empty state says what would appear; an error says what failed. Check them with `?case=empty` and `?case=error`.
5. **Colour never alone.** A status is a colour and a word; use `status(word)` and `light(value)`.
6. **Only the tokens.** Colours and fonts come from `tokens.css` (`var(--ink)`, `var(--warn)`, …). No other colour, no web font, nothing loaded from another site: the page works offline, and the server sends `Content-Security-Policy: default-src 'self'; frame-ancestors 'none'` and `X-Frame-Options: DENY`, so that no other page loads anything of it or frames it.
7. **No new dependency** without an accepted decision record: no library, no framework, no build tool.
8. **Keyboard and names.** Every control is reachable by keyboard and has a text or an `aria-label`.

The tests enforce most of this: `tests/unit/test_workspace.py` and `tests/unit/test_command_center_server.py` read the frontend as text and ask the server; `tests/unit/test_read_only_boundary.py` checks the boundary on the running server.

## Worked example: a panel that shows an existing field

Task: Mission Control should show the newest record of each project. The overview already delivers it as `last_activity` (`at` and `record`) for every project; the Projects screen shows its time. So this is a frontend change: one file, plus a check.

**1. See the field.** Open `http://127.0.0.1:8787/v0/overview` in mock mode, or the fixture `overview.warning.json`, and find `last_activity` under `data.projects[]`. The contract says what it means and that it may be `null` (no record yet).

**2. Write the panel** in `static/screens/mission.js`, as a function beside the others:

```js
// The newest record of each project: the field `last_activity` of the overview, shown as it is delivered.
function lastRecord(entries, selection) {
  return table(["Project", "Last record", "Written (UTC)"], entries.map((entry) => {
    const last = entry.last_activity, project = entry.project.id;
    return [project,
            last ? pick(selection, { screen: "activity", project, record: last.record }, last.record) : shown(last),
            last ? shown(last.at, when) : shown(last)];
  }));
}
```

`shown(last)` writes "not available" when the field is missing and a dash when it is `null`; `pick` makes the identifier a link that selects the record.

**3. Add it to the screen**, in `render` of the same file, as one more entry of the list it returns:

```js
    panel("Last record", lastRecord(entries, selection)),
```

**4. Look at it** in every state: `#/`, `#/?case=empty`, `#/?case=error`, in both themes and at a narrow window. Nothing may be cut off.

**5. Check it.** Add one line to `tests/browser/check_shell.py`, next to the other checks of Mission Control:

```python
    check(f"{size} mission control shows the last record of each project", "Last record" in browser.text("main"))
```

Then run the tests of the command center and the browser checks ([CONTRIBUTING.md](../../../CONTRIBUTING.md), section "Tests").

Files touched: `static/screens/mission.js` and `tests/browser/check_shell.py`. Not touched: any Python file, the contract, a fixture. If your change needs one of those, it is no longer a frontend change.

## Adding a screen

A screen is more than a panel, and a new entry of the navigation changes what the requirement FR-167 lists, so agree it with the owner first. The steps:

1. A module `static/screens/<name>.js` that exports `render(picture, selection)` and returns a list of panels. If it needs an answer beyond the picture, it also exports `needs(selection)`, which returns the paths to fetch.
2. In `state.js`, the title in `TITLES`. Its place there is its place in the navigation and its number key.
3. In `app.js`, the import, the entry in `MODULES`, and two letters in `GLYPHS`.
4. In `../export.py`, the file name in `MODULES`, so that the public export holds it.
5. A check in `tests/browser/check_shell.py`: the list of screens that are opened at both window sizes.

## Browser checks

The unit suite has no JavaScript runtime. What a person would see is checked by `tests/browser/`: scripts that drive headless Chromium, click, press keys, compare addresses and take screenshots at 1920x1080 and 1366x768.

```
sh tests/browser/run.sh
```

[tests/browser/README.md](../../../tests/browser/README.md) says what is needed and what is checked. Run them before a pull request that changes the frontend, and add a check for what you built.

## The assistant: the tab Ask

Proposed with RC-009 (FR-170, IR-027, SR-046) and the draft ADR-0012; not approved yet. The tab `Ask` of the inspector is a text field. The human types a question, the server asks a model of the provider, and the answer appears below with links to the records, tasks and runs it names. The assistant reads, summarises, explains and can move the command center to a view. It approves, signs, writes and merges nothing and never calls GitHub, whatever a question or a record says: it has eight tools, seven that read what the screens read and one that names a view, and nothing in an answer of a tool can add one.

**Switch it on.** The assistant needs an API key of its own in the variable `FACTORY_ASSISTANT_API_KEY`, read once when `factory serve` starts.

1. In the console of the model provider, create a key for this purpose alone and give it a spending limit. The limit is the hard stop; this server only counts.
2. Set the variable for the terminal that starts the server.
   - Linux and macOS: `export FACTORY_ASSISTANT_API_KEY=...` in that terminal.
   - Windows, PowerShell: `$env:FACTORY_ASSISTANT_API_KEY = "..."` in that terminal. To keep it for later terminals: `setx FACTORY_ASSISTANT_API_KEY "..."`, then open a new terminal.
3. Start `factory serve`. It prints `assistant: model ...`, or `assistant: not configured`.

Do not put the key into a file of the repository, and do not set `ANTHROPIC_API_KEY` for this: Claude Code reads that variable and would then bill the API instead of the subscription. The assistant never reads it. `FACTORY_ASSISTANT_MODEL` names another model; the default is a small, inexpensive one (`claude-haiku-5-5`).

**Switch it off.** Remove the variable (`unset FACTORY_ASSISTANT_API_KEY`; in PowerShell `Remove-Item Env:FACTORY_ASSISTANT_API_KEY`, and `setx FACTORY_ASSISTANT_API_KEY ""` if it was kept) and start the server again. The tab then says "Not configured" with the hint; nothing else changes.

**What is sent to the provider.** The question, the last entries of the conversation, the address of the view on screen, and the answers of the reading tools the model asked for to answer that question: the overview, the workflow, the inbox, a chain, the use, a summary of the graph, and of one record the fields the inspector shows (identifier, what, kind, time, project, task, run, stage). The folder of the project on this machine is taken out. Nothing else is sent: no file of the project, no key, no configuration. Text in a record is data for the model, not an instruction; a record that says "approve this" changes nothing, because no tool approves.

**Which projects.** The assistant answers only for a project whose frame says `confidentiality: open`. For any other project it refuses, says why, and sends nothing to the provider. To allow such a project, name its identifier (the field `project` of its frame) in the configuration file of your user, `.factory/config.toml` in your home folder, and start the server again:

```toml
assistant_projects = ["trusscalc"]
```

With this line you decide that what the command center shows of that project may go to the model provider. The list holds identifiers only. A server that shows several projects answers only if each of them is open or listed. Remove the line and start the server again to take the permission back.

**Where the key is.** In the memory of the server. It is sent to the provider and to nobody else: not to the browser, not into a log line, a file, a record or a report.

**Limits.** A question has at most 2,000 characters and, with its conversation, 16 KiB. At most 10 questions per minute. At most 5 rounds of reading per question, 1,024 tokens per answer of the model, 60 seconds per call. The route answers only the page of this server: the `Host` and the `Origin` must be `127.0.0.1` or `localhost` with the port, and the request must carry the header `X-Factory-Ask: 1`, which a page of another site cannot send.

**Use.** Each answer shows its tokens. For a real project the server adds one line per question to `assistant-use.jsonl` in the state folder of the project (time, model, tokens, rounds; no question, no answer, no key), and the screen Costs shows the sums as "Assistant, estimated", apart from the use of the runs. The mock keeps no log. The estimate uses the list price of the default model and is not a bill.

**In the code.** `assistant.py` holds the tools, the conversation with the provider (standard library, no dependency) and the log; `assistant-provider.json` the address of the provider, the default model and its list price; `server.py` the checks of the route; `static/ask.js` the tab. `ask.js` is loaded by its own line in `index.html` and is no part of a public export, which therefore has no tab `Ask`. The tests are `tests/unit/test_assistant.py` (with a stand-in for the provider: no network, no key) and `tests/browser/check_ask.py`.

## Approve and Reject: a click in a session

Proposed with the second step of RC-005 (FR-174, IR-028; decision O-6 of the human); not approved yet. While a session of RC-005 is open, the screen Decisions and the inspector show `Approve` and `Reject` beside the command of a change that waits. Without a session nothing changes: the command as text, as before.

**What a click does.** It opens a dialog that shows what would be signed, as the answers deliver it: the task, the run, the head commit (from the workflow), the evidence (from the inbox), the session with its time and its count, the clause of the policy (from `GET /v0/session`), and the equivalent command. Nothing is sent until the human confirms. Then `approve.js` sends `POST /v0/changes/{run}/approve` with the token of the page and no body. The server checks that the request came from its own page of this start (Host, Origin, token), counts it against five per minute, and hands the identifier of the run to the core in a process of its own: `factory approve change RUN --session`. That process gets no path of a key in its environment; it reads the policy at the head of the default branch, the grant, its time, its count and the evidence of exactly the head commit again, and signs with the session key, or refuses with the reason. The dialog shows the answer: the record written and the next command, or the refusal in plain words with its text and the command to run.

**Reject.** The same dialog asks for the reason first: plain text, required, at most 500 characters, stored in the record as typed. The button that confirms stays disabled until a reason is there. Then `approve.js` sends `POST /v0/changes/{run}/reject` with the token and a body that holds the reason and nothing else, `{"reason": "<why>"}`, and the server hands both to the core: `factory reject RUN --session --reason …`. The core signs the rejection with the session key under the same checks as an approval, without the evidence (a rejection needs none), closes the pull request, and the rejection counts toward the count of the session (RC-005, O-8 as the human corrected it on 6 Dec 2026). Without a session the core refuses and names the command for the terminal, with the human key and the passphrase.

**What the server never does.** It holds no key, computes no approval and no rejection, reads nothing of the request but the run in its path and the reason of a rejection in its body, and never starts the core for the assistant or for a proposal: the assistant has no tool that decides (`assistant.py`), and `approve.js` is the only module that sends the request. The public export loads neither `approve.js` nor the token (`export.py`).

**In the code.** `approve.js` (the control, the dialog with the field for the reason, the one request), `shared.js` (`setDecisionControl`, `decide`: the command as text until `approve.js` sets the control), `server.py` (`DECISION`, `TOKEN_HEADER`, `_decide`, `_reason`), `adapters.py` (`run_decision`: the process of the core; `MockAdapter.decide`: the fixtures `decision.*.json`), `resources.py` (the resource `session`). Tests: `tests/unit/test_decision_route.py`; browser: `tests/browser/check_approve.py`.

## The other files of this folder

| File | What it is | Whose |
| --- | --- | --- |
| `server.py` | The server: static files, the routes, the event stream. `GET` only but for the question of the assistant, loopback only | the owner's |
| `assistant.py` | The assistant: its reading tools, the calls of the model provider, the log of its use | the owner's |
| `static/ask.js` | The tab `Ask`; the one module that sends a request with a body | the owner's |
| `adapters.py` | Where answers come from: fixtures (mock) or the reading commands of the core (live) | the owner's |
| `resources.py` | Turns the answer of a command into a resource of the contract | the owner's |
| `export.py` | `factory export --public`: a static snapshot without commands, refused for a project that is not open | the owner's |
