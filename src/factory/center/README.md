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
| `/v0/events` | a stream that only says "fetch again" |

Every answer has the same envelope: `outcome`, `data`, `next`, `error`, `derived`. `data.js` gives a screen only the `data` of an answer whose outcome is `done` or `nothing_to_do`; anything else is shown as an error panel by the shell.

What belongs to whom:

- **Yours:** how an existing field is shown: a text, a label, a panel, a table, a drawing, a style.
- **The owner's:** a new field, a new resource, a new route, any Python file. Those change the contract and need a requirement. If the field you want is not in the fixture, it does not exist yet: ask for it in an issue or a pull request, and build nothing that pretends it is there.

## The rules

1. **Read-only.** Only `GET`. No form that sends data, no `POST`, no WebSocket, no control that approves, signs, merges or writes. An action is shown with `command(text)`: the command as text, with a button that copies it. The human types it in a terminal.
2. **Nothing invented.** No status, sum or verdict is computed in the browser. Show the field as it is delivered.
3. **"Not available" stays visible.** A field the answer lacks is shown as "not available" (`shown(undefined)`), a field that says "none" as a dash (`shown(null)`). Never show a missing value as zero, as empty, or as success.
4. **Every screen has every state.** Normal, empty, loading and error. An empty state says what would appear; an error says what failed. Check them with `?case=empty` and `?case=error`.
5. **Colour never alone.** A status is a colour and a word; use `status(word)` and `light(value)`.
6. **Only the tokens.** Colours and fonts come from `tokens.css` (`var(--ink)`, `var(--warn)`, …). No other colour, no web font, nothing loaded from another site: the page works offline, and the server sends `Content-Security-Policy: default-src 'self'`.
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

## The other files of this folder

| File | What it is | Whose |
| --- | --- | --- |
| `server.py` | The server: static files, the routes, the event stream. `GET` only, loopback only | the owner's |
| `adapters.py` | Where answers come from: fixtures (mock) or the reading commands of the core (live) | the owner's |
| `resources.py` | Turns the answer of a command into a resource of the contract | the owner's |
| `export.py` | `factory export --public`: a static snapshot without commands, refused for a project that is not open | the owner's |
