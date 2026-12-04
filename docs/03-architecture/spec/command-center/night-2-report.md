# Night 2: Report

4 Dec 2026, written by the coding agent (Claude Code). Branch `wp/a1-night-2`, made from `origin/main` at `e3baee3`. Not pushed. Six work packages in order, each its own commit. **Built on a proposal:** the requirement rows of this night take effect only when the human approves the row RC-006 in `changes.md`. This text is also meant as the description of the pull request.

## What the human should read first

1. **WP-1 to WP-5 are done, WP-6 (`factory init`) is left out entirely.** Its steps on GitHub cannot be confirmed without calling GitHub, which this session may not do; the section at the end says more.
2. **Speed: the cause was only in part the one expected.** One `factory overview` started 1,098 Git processes; 156 of them checked signatures, most of the rest read the same artifacts again and again. Now 285 the first time ever, about 130 after a new record, 1 when nothing changed. **Nothing was measured on Windows.** By the count of processes the very first run is still over the target of 5 s there (about 9 s); the other targets should hold.
3. **A cache now stands between a reading command and the signature checks.** It keeps only checks that passed, only for the signers and approvers they were made with, and no command that signs or merges reads it. It is a file of the same user: read the limit in the section of WP-1 before approving FR-148.
4. **The full suite found one failure after WP-1 was committed** (a test double of the owner tools did not take a new keyword). It is fixed in its own commit; WP-2 and WP-3 were already committed on top by then, with only the tests of their own files run. From there on every commit was green in the whole suite.
5. **Five new requirement rows wait for RC-006:** FR-148, QR-025, IR-026, FR-165, FR-166 (and no row for WP-2). Stage `A`, state `active`, "Stage A.1, RC-006" in the text, approval cell of RC-006 empty.

| WP | State | Commit |
| --- | --- | --- |
| 1 Speed | done | `bd5e4b9`, fix `f6a9d79` |
| 2 Small fixes | done | `a26ae69` |
| 3 Live updates | done | `f1275b0` |
| 4 Graph of the code | done | `3e12bd7` |
| 5 Public view | done | `1abf731` |
| 6 `factory init` | left out | – |

How to run it: `factory serve` (live, with updates and the graph), `factory graph`, `factory export --public FOLDER`.

No shell command was refused for want of a permission.

## WP-1: Speed

**Done.** What to look at first: `src/factory/records_branch.py`, the class `_PassedChecks`, because it decides which signature checks are skipped.

### What was measured

`factory overview --json` on a project made by the test helpers with 6 requirements, 12 tasks and 51 records, in my own container (Linux). The owner's Windows machine was not used; it starts a process far more slowly, so the count of processes is the number to compare.

| | Processes started | Time in the container |
| --- | --- | --- |
| Before (`main`) | 1,098 | 4.5 to 5.2 s |
| After, nothing cached (first run ever) | 285 | 2.3 s |
| After, checks cached, answer not (after a new record or a pull) | about 130 | 0.9 s |
| After, repeated with nothing changed | 1 | 0.33 to 0.39 s, of which 0.33 s is the start of Python |
| Command center, repeated request | 1 | 0.004 s |

Breakdown before, from cProfile and a count of `subprocess.run`: 588 `git show`, 296 `git ls-tree`, 72 `git merge-base`, 52 `git verify-commit`, 52 `git diff-tree`, 30 `git rev-parse`. By function: reading the records with their signatures 1.9 s; `views.overview` 4.3 s, of which the six calls of `chain` 3.3 s; `current_states` was called 48 times for 12 tasks and `read_task` 120 times.

**The expected cause was a third of it.** The signature checks are 156 of the 1,098 processes. The larger part was the same artifacts read again and again: every view read every task, its states and the merge state of every run for itself.

### What was changed

1. **Passed checks of records are kept** in `passed-checks.json` in the state folder of the user, outside the repository. The key of an entry is the commit that holds the record (its identifier is the hash of the record, its parent and its signature); the whole file is valid only for the hash of the allowed signers and the approvers it was made with. A failed check raises before anything is added. The checks of the history as a whole (one parent, rising times, each identifier once, no set-back) run every time.
2. **Only reading subcommands use it.** A subcommand with a key (`approve`, `run`, `merge` and the others) checks every record itself, as before.
3. **What is read at a commit is read once per process** (`status.at_commit`): only for a full commit identifier, never for a branch name, and errors are not remembered.
4. **The merge state of a run is asked of Git once per derivation,** not once per view.
5. **The answer of `overview` is kept** in `overview.json` under everything it was derived from: the commits of the default branch, the records branch and `origin/main`, the configuration of the clone, the text of the commands, and the code of the factory.
6. **The server calls the code of the command line in its own process** (`app.answer`) and keeps each answer until one of those commits moves; each request costs one `git for-each-ref`.

### Against the targets

- Repeated `overview` under 1 s and a repeated request under 100 ms: met in the container; on Windows one and one process are started, so both should hold. **Not measured on Windows.**
- First `overview` under 5 s: met in the container. On Windows the run with nothing cached starts 285 processes, against 1,098 that took about 35 s; by that ratio it takes about 9 s, **over the target**, once per project and after a change of the signers. After a new record it starts about 130, about 4 s by the same ratio. The remaining 156 processes of a first run are the three per record that check it; fewer would mean checking several commits in one process, which changes the check itself and was not done.

### Decisions

- The cache is a file of the same user. A program of that user that can write it could add a false entry; such a program can also replace the factory. To keep the damage of that small, no command that signs or merges reads the cache, and the checks that count for a merge run on GitHub without it. Recorded in `command-line.md`, section 5.
- New rows: FR-148 (the cache and its limits) and QR-025 (the three times).
- `app.main` is split into `main` and `answer`, so that the server gets the same JSON object without a second process.

### Checks and size

- New tests: `tests/unit/test_local_cache.py`, 9 tests. A record replaced by an unsigned one after a cached run is refused; a record added unsigned is refused twice and leaves no entry; a signer removed from the allowed signers makes its record refused although it was cached; a broken or deleted cache is an empty cache; a command with a key writes no cache; `overview` is derived once and again after a new record; the server keeps an answer until a branch moves.
- Whole suite on this commit: **1 failed, 1303 passed, 15 skipped, 42 deselected** (14 min 45 s). The failure: `test_owner_use_prints_the_sums_of_the_run_records_of_the_local_records_branch`, whose stand-in for the records branch takes no keyword. Fixed in `f6a9d79`: a command that keeps no checks makes the records branch exactly as before. Green from the suite of WP-4 on.
- actionlint 1.7.12: exit code 0. `make_gate_script --check`: `ok`. `check_packages`: `ok`.
- Size: 14 files, 452 added, 54 removed (with the start of this report); the fix 3 added, 1 removed.

## WP-2: Small fixes

**Done.** What to look at first: `views.exceptions` in `src/factory/cli/views.py`.

- **"Needs you first" in live mode.** `factory overview` has a new field `exceptions`: one entry per waiting item and per thing that could not be read, in the order of the rules of the traffic light, each with its rule, light, reason, record and command. The light of the project is the first of them, so the list and the light cannot disagree. The server passes the list on as the `exceptions` of the contract; the colour of an entry may now also be grey (`unknown`).
- **Short hashes.** `views.brief` cuts every commit in a reason to seven characters and every state to `sha256:` and twelve, with an ellipsis. It is applied where the reasons of the inbox are made, so `factory inbox`, `factory overview` and the screens show the same text. Identifiers of records and commands are not touched.
- **RC-003 in `changes.md`.** "Proposed, not in force: a stage A.1 with …" now reads "A stage A.1 with …". Nothing else in the row changed. The same cell still says that the rows "take effect only with the approval of this row"; that is true and now fulfilled, and I left it, because the task names the one phrase only.

No new requirement row: the three changes are within FR-147 and FR-164.

### Checks and size

- Tests changed or added in `tests/unit/test_cli.py` and `tests/unit/test_command_center_server.py`: the exceptions of `overview` in order with their commands, a reason without a long hash, `views.brief` on a commit and two states. The four affected files: `175 passed`.
- Whole suite: not run on this commit alone; green in the suite of WP-4.
- Size: 11 files, 134 added, 25 removed, of which 55 are the generated schema.

## WP-3: Live updates

**Done.** What to look at first: `Handler._send_events` in `src/factory/center/server.py`.

- `GET /v0/events` is a stream of Server-Sent Events, standard library only. Every 5 seconds (`EVENTS_INTERVAL`, documented in `contract.md`, section 7, and in the row of `serve` in `command-line.md`) the server asks its adapter what the answers are derived from: the commits of the default branch, the records branch and `origin/main`.
- When that moved it sends **one event `stream.reset`** of the contract's event schema, with `refetch` naming the overview and the inbox. It carries no state. Between events it sends a comment line, which is how a closed browser is noticed.
- The frontend opens one `EventSource`, fetches the shown screen again on an event without the loading line and without moving the focus, and fetches again when a lost stream is back. The browser reconnects by itself.
- Checked by hand in my container against a live server: an empty commit on the default branch gave one event at the next look; before it only comment lines.

Decisions:

- **One coarse kind of event, not the twelve of the contract.** The task asks for an event "when overview, inbox or a chain changed"; the server sends it when a branch moved, which is the same moment or slightly more often (a commit that changes no view also sends one). The finer kinds need a comparison of answers and were left out.
- **`Last-Event-ID` is not used:** the server keeps no events; after a reconnect the frontend fetches again.
- **The interval has no option.** It is a constant; `make_server` takes another value for tests.
- An open stream holds one thread of the server. Threads are daemon threads, so Ctrl+C ends the server at once.
- Not looked at: the checks of the platform, because the server never calls GitHub. A run that changes only on GitHub shows after the next fetch of the clone.

New row: IR-026.

### Checks and size

- New tests in `tests/unit/test_command_center_server.py`: one event after a prepared change, conforming to the event schema, and none in about six looks without a change; the live adapter reports a moved branch; `/v0/events` refuses POST, PUT, PATCH and DELETE. The file: `23 passed`.
- Whole suite: not run on this commit alone; green in the suite of WP-4.
- Size: 10 files, 167 added, 17 removed.

## WP-4: Graph of the code (Graphify)

**Done.** What to look at first: `src/factory/code_graph.py` (the reader and what it refuses), then the screenshot `night-2-screenshots/night2-live-project-dark.png`.

- **Graphify ran only in a container of my own,** a separate one that held nothing but a copy of `src/factory`: `pip install graphifyy==0.9.125`, then `graphify extract . --code-only` with `GRAPHIFY_BACKEND=none` and no provider key in the environment. It reported "no LLM extraction" and wrote 1,509 nodes, 3,686 links and 74 communities for 46 code files. The container is removed. Nothing was installed on the owner's machine, and the package is not a dependency of the factory.
- **The core reads the file, the factory never runs the tool.** `code_graph.read` gives the file the form of the contract's resource `graph`; `factory graph` is the subcommand; the server serves `GET /v0/projects/{project}/graph` and notices a newly written file like a moved branch.
- **The reader is strict.** It takes schema version 1 only, and it refuses a file in which a link is not marked as coming from the code parser, so a graph made with a model is not shown.
- **The project screen draws it** as SVG written by hand, no library: each community of the file is a round cluster, clusters in rows. Hover or keyboard focus on a dot shows name, kind and file. Filled dots are code, hollow dots other kinds; dashed lines are inferred links. Below it: counts, provenance, tool and version. Without a file the panel says how a graph is made.
- The test fixture `tests/fixtures/graphify/graph.json` is a cut of the real output (two modules, 25 nodes, 36 links).

Decisions and limits:

- **The commit is not in Graphify's file.** The command shown to the human writes it next to the graph (`git rev-parse HEAD > graphify-out/commit`); without that file the screen says "not available". The time shown is the time the file was written.
- **How a model-made part is marked was not observed,** because no model was called. The rule is: every link must say `_origin: ast`, and a node may say `ast` or nothing (35 of 1,509 nodes of the real file say nothing). If Graphify marks model parts differently, the rule has to change.
- **`graphify-out/` lies in the working tree of the project** and is not ignored by Git there; whether it is committed is the human's choice.
- The layout shows clusters and density, not structure one can read link by link; with 3,686 links the lines are a haze. A layout that reads better needs a real layout algorithm.
- The first answer for the graph of 1,509 nodes took 1.7 s in the container, repeated 0.01 s; the answer is 0.8 MB.
- A screenshot with the event stream open never finished in the headless browser, so the frontend got the switch `?live=off`.

New row: FR-165.

### Checks and size

- New tests: `tests/unit/test_code_graph.py`, 10 tests with the parameters: the cut of the real file read into the form of the contract and valid against its schema; refused for another schema version, a link or node from a model, a link without origin, a file without nodes; the limit of an answer; no `subprocess` in the reader and no dependency on Graphify; `factory graph` and the server end to end.
- Whole suite on this commit: **1318 passed, 15 skipped, 42 deselected** (12 min 15 s). actionlint: exit code 0. `make_gate_script --check`: `ok`. `check_packages`: `ok`.
- Size: 27 files, 1,295 added, 34 removed, of which about 900 are the fixture cut from the real file and the generated schema, and three are screenshots. About 400 lines written by hand; over the 400 of the skill because reader, subcommand, route, drawing and tests belong together.

## WP-5: Minimal public view (static export)

**Done.** What to look at first: `src/factory/center/export.py`, the function `answers`, because it decides what gets out.

- `factory export --public FOLDER` writes `index.html`, two style sheets, `bundle.js`, `data.js`, the answers again as JSON files under `data/`, and a marker file. For the test project with 6 requirements and the real graph: 16 files, 2.0 MB, of which the graph is most.
- **It opens from the folder.** A browser loads neither modules nor JSON from a folder, so the modules of the frontend are written out as one plain script (`export.bundle`, about 15 lines of text replacement, no build tool) and the answers as one script of data. Opened from the disk in the headless browser of my container; screenshot `night-2-screenshots/night2-export-inbox-from-folder-dark.png`.
- **Refused for a project that is not `open`,** before anything is written.
- **What is kept out:** the answers are derived without the folder of the project and with commands that name no path; every text is scrubbed of what has the form of a token or a private key; the frontend in a snapshot opens no event stream and shows a command as text without a copy control. A test puts a token-shaped text into the graph file and finds it nowhere in the export.
- It writes only into a folder that is empty, new, or holds the marker of an earlier export.

Decisions:

- **"No command to run appears" and "commands are shown as text" are both in the task.** I read them as: a command is shown as text, without a control and without anything of this machine in it. If no command at all should appear in public, `answers` has to drop the fields `command` and `next`; say so.
- **The snapshot holds more than the public projection of the contract** (section 10: seven fields per project, no free text): it holds reasons, statements of requirements, identifiers of records and the graph of the code. For an `open` project all of that is in the public repository anyway; the contract now says that the two differ.
- **One frontend, two ways to load it.** The screens are the same modules as in the live command center; only the loading differs. A test fails when a module is added and not named in the bundle, or named before one it imports.
- `derived.source` got the value `export`.

Not done: no hosting, no automatic update of a published folder, no view across several projects.

New row: FR-166.

### Checks and size

- New tests: `tests/unit/test_export.py`, 5 tests with the parameters (see above and the row FR-166).
- Whole suite on this commit: **1323 passed, 15 skipped, 42 deselected** (12 min 3 s), in a container of my own built from `.devcontainer/Dockerfile` and removed afterwards. `main` has 1295; the branch adds 28. The 15 skipped tests exist on Windows only or need a recorded bundle that does not exist yet. actionlint 1.7.12 on `.github/workflows/tests.yml` and the three shipped workflows: exit code 0. `make_gate_script --check`: `ok`. `check_packages`: `ok`. The report and the row of the AI use log were finished after this run; no test reads them.
- Size: 19 files, 364 added, 14 removed, of which 83 are the generated schema.

## WP-6: `factory init`

**Not done, left out entirely.** Nothing of it is in the branch.

- RC-003 Draft 3, section 3, outcome 1, asks that each step on GitHub is tried once against a test repository before `init` is built on it. This session may not call GitHub, so no such step could be confirmed, and `factory-init.md` marks twelve of nineteen steps as "API, confirm".
- The local half alone (files, the signed first commit, the records branch, the printed manual steps) would have been possible, but it signs with the human key and pushes, and it is not what "finished" means in the draft. A half was not wanted.
- "With one-command installation" in the task is not in the draft; I could not tell whether it means the installation of the factory or of a project.

What would unblock it: one session that may call a test repository on GitHub with its own token, or the human running the twelve calls once and recording which the API takes.

## Checks of the whole branch

- `tools/check_protected_files.py origin/main HEAD`: `protected-files: no finding.`, exit code 0.
- No file under `docs/02-requirements/approvals.md` or `verification.md` changed; no decision record changed.
- Every container of mine is removed; the image `factory-agent-own:a1` stays. Chromium and Graphify were installed only inside containers.
- Not done: no integration test, no call of GitHub, no run against a real project, no measurement on Windows, no push.

## Diff size of the branch

Seven commits. Against `main`: 44 files, 2,451 added and 119 removed lines, and four screenshots. Of the added lines 1,038 are generated schemas and the fixture cut from the real Graphify file; 234 are this report and the other documents; about 1,180 are code and tests written by hand.

## Push

Branch: `wp/a1-night-2`

```
git -C C:\Mazen\Studium\Master\Projects\AI-Software-Factory-agent push -u origin wp/a1-night-2
```

🤖 Generated with [Claude Code](https://claude.com/claude-code)

