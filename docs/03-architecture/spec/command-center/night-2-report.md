# Night 2: Report

4 Dec 2026, written by the coding agent (Claude Code). Branch `wp/a1-night-2`, made from `origin/main` at `e3baee3`. Not pushed. Six work packages in order, each its own commit. **Built on a proposal:** the requirement rows of this night take effect only when the human approves the row RC-006 in `changes.md`. This text is also meant as the description of the pull request.

SUMMARY_PLACEHOLDER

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

WP1_CHECKS

## WP-2: Small fixes

**Done.** What to look at first: `views.exceptions` in `src/factory/cli/views.py`.

- **"Needs you first" in live mode.** `factory overview` has a new field `exceptions`: one entry per waiting item and per thing that could not be read, in the order of the rules of the traffic light, each with its rule, light, reason, record and command. The light of the project is the first of them, so the list and the light cannot disagree. The server passes the list on as the `exceptions` of the contract; the colour of an entry may now also be grey (`unknown`).
- **Short hashes.** `views.brief` cuts every commit in a reason to seven characters and every state to `sha256:` and twelve, with an ellipsis. It is applied where the reasons of the inbox are made, so `factory inbox`, `factory overview` and the screens show the same text. Identifiers of records and commands are not touched.
- **RC-003 in `changes.md`.** "Proposed, not in force: a stage A.1 with …" now reads "A stage A.1 with …". Nothing else in the row changed. The same cell still says that the rows "take effect only with the approval of this row"; that is true and now fulfilled, and I left it, because the task names the one phrase only.

No new requirement row: the three changes are within FR-147 and FR-164.

### Checks and size

WP2_CHECKS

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

WP3_CHECKS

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

WP4_CHECKS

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

WP5_CHECKS

