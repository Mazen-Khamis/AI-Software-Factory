# The command center: handbook for the server folder

For someone who changes the server of the command center or its frontend and has not seen it before. Setup and pull requests are in [CONTRIBUTING.md](../../../CONTRIBUTING.md); the terms are in the [glossary](../../../docs/GLOSSARY.md).

## What it is

`factory serve` starts a small server on `127.0.0.1`. It serves the built frontend at `/` and answers the resources of the contract under `/v0/` as JSON. The frontend is the React application under [`next/`](next/) (ADR-0017), built by Vite in the keyless container; its built files under `next/dist/` are committed and shipped, and CI fails if a fresh build does not reproduce them byte for byte. The one file of this folder the page loads besides the build is `tokens.css`, the only colours and fonts (skill command-center-ui).

```text
 browser                                   server (this folder)                     core
 ───────                                   ────────────────────                     ────
 next/dist/index.html, assets   GET /      server.py serves next/dist and tokens.css
 fetch ── GET /v0/overview ───────────────► server.py ─► adapters.py
                                              MockAdapter: reads a fixture (JSON file)
                                              LiveAdapter: calls the reading operation ──► factory.application
                                            resources.py: renames fields to the contract
 fetch ── POST /v0/…/runs ────────────────► routes.py ─► jobs.py ─► a process of the core: `python -m factory.cli run …`
```

## Run it

cmd, PowerShell and bash:

```shell
factory serve --mock
```

Then open `http://127.0.0.1:8787/`. Mock mode answers with the fixtures of the contract and needs no project, no key and no network. `/next` and `/next/`, where the new frontend was served while the old one was at `/`, redirect to `/`. Against a real project the command is `factory serve --project FOLDER`; without a project it serves every registered project (IR-030). With `--session` it checks every project (`application/start_checks.py`: role keys, `main` equal to origin, shipped files) and then opens a session per project in the terminal (ADR-0022). The port is bound before both (`port.py`): if it is taken, the command says which process holds it and how to stop it.

To change the frontend: `npm ci --ignore-scripts` and `npm run build` in `next/`, in the container; see [next/report.md](next/report.md). Nothing is built on the owner's machine. `npm run smoke` opens every route in a browser against `factory serve --mock` (Playwright, ADR-0028); it needs `npx playwright install --with-deps chromium` once in the container, and refuses to start where a `FACTORY_*` variable is set.

The frontend has one table of its screens, `next/src/navigation.ts`: the sections of the workspace and of a project, the screens that exist, and those of the [function map](../../../docs/design/function-map.md) that have no source yet, each with its row and, where one is needed, the change record that decides it. Whether something can be used is shown by one component, `Availability.tsx`: available, planned, pending decision, restricted. Planned things show no figure; the switch "Show planned" hides them, and the public view neither shows nor offers them.

## The boundary to the core

The frontend depends on one thing: the contract `factory/command-center/0` in [`docs/03-architecture/spec/command-center/`](../../../docs/03-architecture/spec/command-center/): [contract.md](../../../docs/03-architecture/spec/command-center/contract.md) says which resources exist and what each field means, `schemas/` the exact form of every answer, `fixtures/` an example per resource and case (the data of mock mode), `openapi.json` the routes.

Reading routes, all `GET`: `/v0/overview`, `/v0/inbox`, `/v0/projects`, `/v0/portfolio`, `/v0/projects/{project}`, `/v0/projects/{project}/chains/{REQ-…}`, `/graph`, `/workflow`, `/lifecycle` (every task in nine links), `/plans`, `/session`, `/drafts`, `/drafts/{TASK-…}` (read from the draft branches, C.1e), `/v0/plans/{PLN-…}/live`, `/v0/proposals`, `/v0/jobs/{JOB-…}`, `/v0/session`, `/v0/assistant`, and `/v0/events`, a stream that only says "fetch again".

Writing routes, all `POST`, each taken only from the page of this start of the server (its Host, its Origin, the header `X-Factory-Token`), within a rate limit, and handed to the core in a process of its own whose environment holds no key: the decision on a change (`/v0/changes/{RUN}/approve|reject`, IR-028) and the operations of IR-035 (`routes.py`). Six of them run long and answer `202` with a job (`jobs.py`): the page polls `/v0/jobs/{job}` until the job has ended and reads the core's answer there. An operation of the owner's authority is refused while no session is open. The server holds no key, computes no approval and signs nothing (FR-192, SR-055).

Every answer has the same envelope: `outcome`, `data`, `next`, `error`, `derived`. What belongs to whom: how a field is shown is the frontend's; a new field, a new resource or a new route changes the contract and needs a requirement.

## The rules

1. **Read-only but for the routes above.** The frontend sends `GET`, the question of the assistant, and the confirmed clicks of the routes of IR-028 and IR-035; nothing else writes. No control approves or signs in the browser: the core does, in a process of its own.
2. **Nothing invented.** No status, sum or verdict is computed in the browser or in the server. A field is shown as it is delivered; a field the answer lacks is shown as "not available", never as zero, empty or success.
3. **Every screen has every state.** Normal, empty, loading and error; mock mode answers `?case=empty` and `?case=error`.
4. **Colour never alone**, and **only the tokens** of `tokens.css`. The three fonts are files of this repository (`next/public/fonts`, each with its licence, the OFL 1.1); nothing comes from another site: the server sends `Content-Security-Policy: default-src 'self'; frame-ancestors 'none'` and `X-Frame-Options: DENY`.
5. **No new dependency** without an accepted decision record; a change of `package-lock.json` is a reviewed change (ADR-0017).
6. **Keyboard and names.** Every control is reachable by keyboard and has a text or an `aria-label`.

The tests enforce most of this: `tests/unit/test_command_center_server.py`, `test_action_routes.py`, `test_jobs.py` and `test_decision_route.py` ask the server; `tests/unit/test_read_only_boundary.py` checks the boundary on the running server; `tests/unit/test_export.py` the public export; `tests/unit/test_next.py` rebuilds the frontend in the container and compares every byte.

## The public export

`factory export --public FOLDER` (FR-166, FR-194) writes the same page for an open project so that it opens from the folder without a server: the answers stand at the head of the page as `window.FACTORY_DATA`, with `window.FACTORY_READ_ONLY`, the one script and the stylesheets of the build, with the fonts, are written into the page (the licences of the fonts lie beside it), and the token, every command and every next step are taken out (`export.py`).

## The assistant: the tab Ask

Added with RC-009 (FR-170, IR-027, SR-046; approved on 5 Dec 2026) and ADR-0012. The assistant of the command center is a text field of the page. The human types a question, the server asks a model of the provider, and the answer appears below with links to the records, tasks and runs it names. The assistant reads, summarises, explains and can move the command center to a view. It approves, signs, writes and merges nothing and never calls GitHub, whatever a question or a record says: it has eight tools, seven that read what the screens read and one that names a view, and nothing in an answer of a tool can add one.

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

**In the code.** `assistant.py` holds the tools; `../model_access.py` the conversation with the provider (standard library, no dependency) and the log, which the managers use as well; `../assistant-provider.json` the address of the provider, the default model and its list price; `server.py` the checks of the route. `ask.js` is loaded by its own line in `index.html` and is no part of a public export, which therefore has no tab `Ask`. The tests are `tests/unit/test_assistant.py` (with a stand-in for the provider: no network, no key) and `tests/browser/check_ask.py`.

## The other files of this folder

| File | What it is | Whose |
| --- | --- | --- |
| `server.py` | The server: the built frontend, the reading routes, the event stream; loopback only | the owner's |
| `routes.py` | The writing routes of IR-028 and IR-035: the checks of a request. What each operation is comes from the action catalog, `../application/actions.py` (FR-196) | the owner's |
| `conversations.py` | The conversations with the two managers: what the page reads, and the environment of the process that answers a question | the owner's |
| `workspace.py`, `agent_registry.py` | The memory graph and the registry of the agents (FR-201, FR-203), from what the core delivers | the owner's |
| `settings.py` | The connections of the workspace (FR-204): runs `factory doctor` in the background and keeps its last answer | the owner's |
| `parts.py` | Whether a part of a resource has a value, and if not, why (FR-161) | the owner's |
| `jobs.py` | The background jobs of the long operations, in the memory of the server | the owner's |
| `plans_service.py` | The plans the server runs in the background (FR-191) and pauses when it stops | the owner's |
| `assistant.py` | The assistant: its reading tools, the calls of the model provider, the log of its use | the owner's |
| `adapters.py` | Where answers come from: fixtures (mock) or the reading commands of the core (live) | the owner's |
| `resources.py` | Turns the answer of a command into a resource of the contract | the owner's |
| `export.py` | `factory export --public`: a static snapshot without commands, refused for a project that is not open | the owner's |
| `tokens.css` | The only colours and fonts of the command center | the frontend's |
| `next/` | The frontend: sources, build and committed build output (ADR-0017). `next/src/actions.ts` is written by `tools/make_page_actions.py` from the action catalog | the frontend's |
