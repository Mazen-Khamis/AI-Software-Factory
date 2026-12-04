# Onboarding and documentation cleanup: Report

4 Dec 2026, written by the coding agent (Claude Code). Branch `wp/onboarding`, made from `origin/main` at `f6e25b1`. Not pushed. A baseline, then five work packages in order, eleven commits. The human was away; every decision I took is in the section "Decisions".

## What the human should read first

1. **Mock mode did not work from an installed package, and now it does.** `pip install .` in a clean environment gave a `factory` that answered `factory serve --mock` with "the fixtures of the contract are not at …". The fixtures lie under `docs/`, and the folder `static/viz/` was missing from the package data. The fix is in `pyproject.toml` and four lines of `adapters.py`; nothing was moved. It adds `setuptools` to the development packages, so run `python -m pip install -e ".[dev]"` once after the merge.
2. **The newcomer test passed in my hands; the 30 minutes are not confirmed.** In a fresh container, with only `README.md`, `CONTRIBUTING.md` and the handbook: clone, install, mock mode, one changed frontend text, 135 tests, 166 browser checks, one commit, in 322 seconds of execution and with no file changed outside the frontend. A script did it, not a person. My estimate for a person is 25 to 35 minutes, most of it reading. A human has to confirm it.
3. **One finding beyond the task: a package installed without `-e` cannot check a record.** `records.py` looks for `schemas/` two folders above itself, which exists only in a checkout. Mock mode needs no schema, so the quickstart works; any command on a real project from such an install fails. I did not fix it: the task forbids moving the schemas and changing behaviour. It is in the backlog (B-18) and in the manifest.
4. **Three things wait for your decision, and none is in force:** the row RC-008 in `changes.md` (new wording of FR-164 and FR-166, approval cell empty), the draft decision record ADR-0011 (a second human contributor), and the proposal for a `CODEOWNERS` file. No permission, no branch rule, no `.github/CODEOWNERS`, no line of `AGENTS.md` and no requirement row was changed.
5. **Old links from outside are dead.** Five reports, two drafts of RC-003, the proposal for `factory init` and the journal of the literature have new paths. Inside the repository every link is corrected and a test checks it. A link from another site to an old path on GitHub is not redirected.

## Baseline

On `origin/main` at `f6e25b1`, before any change, in a container of my own built from `.devcontainer/Dockerfile`.

| Check | Result |
| --- | --- |
| Whole unit suite | 1365 passed, 15 skipped, 42 deselected (three parts: 561 + 530 + 274 passed) |
| actionlint, gate script, packages, protected files | exit 0; ok; ok; no finding |
| (a) `factory serve --mock` from the source tree (`pip install -e`), in an empty folder, with an empty environment | works: the page, its style sheets, its script and all seven requests answered 200 |
| (b) the same from a fresh install that is not editable (`pip install .` in a clean virtual environment) | **failed**: exit 3, "the fixtures of the contract are not at /tmp/clean/lib/python3.12/docs/03-architecture/spec/command-center/fixtures"; the installed package also lacked the four files of `static/viz/` |

After the fix (commit `81b6d00`):

| Check | Result |
| --- | --- |
| (b) again, Linux | the page, all 21 files of the frontend and all seven requests answered 200 |
| (b) in a container without a network (only the loopback interface) | the same: 21 files, seven requests, all 200 |
| (b) on Windows 11, Python 3.14, `pip install .` in a new virtual environment, empty home folder | `/`, `/app.js`, `/viz/workflow.js`, `/v0/overview`, `/v0/inbox`, `/v0/projects/trusscalc/workflow` answered 200 |
| No project, no credentials, no key, no GitHub | the server ran in an empty folder with an environment of three variables; the test `test_packaging.py` repeats this at every run of the suite |

**The fix.** The fixtures stay with the contract under `docs/`. `pyproject.toml` declares that folder as a folder of the package (`factory.center.fixtures`), so a built package carries a copy, and adds `center/static/viz/*` to the package data. `adapters.py` uses the folder of the checkout when there is one and the folder beside itself otherwise. In a checkout nothing changes. The list of packages in `pyproject.toml` is now written out; a new package under `src/` has to be added there.

**Protected paths.** `docs/02-requirements/approvals.md`, `docs/02-requirements/verification.md`, and in `docs/03-architecture/adr/` every line that accepts a record (the check `tools/check_protected_files.py`, a job of CI). A change under `.github/workflows/` gives a warning. None was touched; the check says "no finding" for every commit.

**Shipped paths.** `src/factory/project_files/` (three workflows, the gate, the verification script, the agent job) goes into every project, and `src/factory/center/static/` goes into the package. Since this work the package also carries a copy of `docs/03-architecture/spec/command-center/fixtures/`. Nothing shipped was moved or renamed.

**Path conventions found.** Folders of `docs/` are numbered in the order the documents came to be, `90-archive` last. File names are lower case with hyphens; identifiers keep their capitals (`ADR-0006-…`, `RC-003-…`, `E1-…`), as do the usual entry files. Code looks for data relative to its own file: the frontend beside the server, the fixtures and the schemas from the top of the checkout. Reports had no home: five lay between the specifications. `reports/` at the top is where CI writes its JUnit file and is ignored by Git.

## Baseline fix and WP-1: Entry points

- `README.md` starts with what the factory is in five sentences, why, what works today, and a quickstart for Linux and Windows that ends with `factory serve --mock` in the browser. The sections on the idea, stage A, the use with a real project and the roadmap are kept; the row "Not yet: a command center" is corrected, and five commands that the table lacked are added. The terms moved to the glossary and the list of documents to the map.
- `CONTRIBUTING.md`: who does what, setup, tests, branches and pull requests, the rules for the frontend, what stays with the owner. It says that a review on GitHub is not an approval of the factory and that a proposal authorises nothing.
- `docs/README.md`: the map, by folder and by question, with "read first" marked and a note on how to read a status.
- `docs/ARCHITECTURE.md`: one page with a diagram in text, the parts, the flow of a task, the three boundaries.
- `docs/GLOSSARY.md`: 53 terms, each with the place that defines it.
- `.gitignore`: `build/`, which `pip install .` leaves in the checkout.

Every command in these files was run: the Linux commands in my container, the Windows quickstart on this machine in a virtual environment in a temporary folder, with an empty home folder so that no configuration of the human was read. On Windows, four test files of the command center passed as well (103 tests in 158 seconds).

## WP-2: Order of the documentation

The manifest [move-manifest.md](move-manifest.md) was written and committed before any move. It lists every reference, the protection status and the edits, and what I would move but did not.

Moves, each with its reference updates in one commit:

| Commit | Old path | New path |
| --- | --- | --- |
| `24dcd95` | `docs/03-architecture/spec/command-center/report.md` | `docs/05-evaluation/reports/2026-12-03-command-center-contract/report.md` |
| | `docs/03-architecture/spec/command-center/v0-report.md` | `docs/05-evaluation/reports/2026-12-03-command-center-v0/report.md` |
| | `docs/03-architecture/spec/command-center/v0-screenshots/` | `docs/05-evaluation/reports/2026-12-03-command-center-v0/screenshots/` |
| | `docs/03-architecture/spec/command-center/night-2-report.md` | `docs/05-evaluation/reports/2026-12-04-night-2/report.md` |
| | `docs/03-architecture/spec/command-center/night-2-screenshots/` | `docs/05-evaluation/reports/2026-12-04-night-2/screenshots/` |
| | `docs/03-architecture/spec/command-center/workspace-report.md` | `docs/05-evaluation/reports/2026-12-04-workspace/report.md` |
| | `docs/03-architecture/spec/command-center/workspace-screenshots/` | `docs/05-evaluation/reports/2026-12-04-workspace/screenshots/` |
| | `docs/03-architecture/spec/head-store-report.md` | `docs/05-evaluation/reports/2026-12-04-head-store-windows/report.md` |
| `060ab93` | `docs/07-optimization/RC-003-stage-a1-draft.md` | `docs/02-requirements/change-requests/RC-003-stage-a1-draft.md` |
| | `docs/07-optimization/RC-003-stage-a1-draft-5.md` | `docs/02-requirements/change-requests/RC-003-stage-a1-draft-5.md` |
| `6d183ea` | `docs/07-optimization/factory-init.md` | `docs/03-architecture/spec/factory-init.md` |
| `ad6e459` | `docs/00-research/Research_Results.md` | `docs/00-research/research-results.md` |

Proposed, not done (reasons in the manifest):

| What | From | To |
| --- | --- | --- |
| The data of the contract: fixtures, schemas, `openapi.json` | `docs/03-architecture/spec/command-center/` | beside the code, for example `src/factory/center/contract/` |
| The schemas of the records and of the command line | `schemas/` | into the package |
| The backlog of the command center | `docs/07-optimization/` | `docs/06-backlog/` |
| The research for stage A.1 | `docs/07-optimization/research/` | `docs/00-research/` |
| The report of the release | `docs/releases/` | `docs/05-evaluation/reports/` |
| The earlier scripts of the owner | `tools/owner/` | an archive, when the command line has replaced them |

Also in this package:

- A `README.md` in `src/`, `src/factory/`, `tests/`, `schemas/`, `tools/`, `profiles/` and `docs/05-evaluation/reports/`: what is in the folder and what is not.
- `tests/unit/test_references.py`: every relative Markdown link and anchor of 89 files resolves (about 450 links); every pattern of the package data names a file; every path that the workflow of CI, the dev container and the browser checks name exists; the loaders of fixtures and schemas find their files. Exceptions, each with its reason in the test: the archive, the copied source notes of the research, and `reports/junit.xml`.
- `.gitignore` ignored every folder named `reports`; it now ignores only the one at the top.

## WP-3: Frontend handbook and the read-only boundary

- `src/factory/center/README.md`: how the frontend is built, the boundary to the core with the routes, running with `--mock`, the eight rules, a worked example, adding a screen, the browser checks. I applied the worked example in a fresh container by taking its three code blocks from the handbook itself: the panel appeared, its check passed at both window sizes (68 of 68), and the unit tests stayed green. It is not committed; it is an example.
- `tests/unit/test_read_only_boundary.py`, on what can be observed:
  - Every method but `GET` (ten of them, also `HEAD` and `OPTIONS`) is refused on every route, on the event stream and on a static file.
  - While every route is asked on a server that serves a real project with a change waiting for approval, nothing may be reached that signs, writes a record, merges, approves or calls GitHub. The test replaces those functions (16 by name, and every method of the two classes that call `gh`) and stops any start of `gh`, `ssh-keygen` or a writing Git command. Afterwards every reference of the repository and the working tree are as before. A second test shows that this guard does stop a write.
  - Only `data.js` asks the server, and without a method or a body.
- `tests/browser/run.sh` fails if one of the three servers saw a request that is not a `GET`; in a run they saw 666 requests, all `GET`.
- The refusal and the scrubbing of the public export were already tested in `tests/unit/test_export.py`; I added nothing there.
- The packaging test is the one of the baseline fix: `tests/unit/test_packaging.py` builds the package without the network and serves every screen from it.

No violation of the boundary was found, so nothing was fixed.

## WP-4: Small fixes

- **RC-008** is a new row of `changes.md`, proposed, approval cell empty, with the exact new wording of FR-164 and FR-166. The two rows are untouched.
- **The table of sums on Mission Control** was cut at 1920x1080 because table headers could not wrap. They wrap now. The same fault existed at 1366x768 on the screens Costs, Project and Agents; the check "nothing is clipped" had looked at the height only and now looks at the width too.
- **"Needs you" showed a command twice**, in the table and again as the next step below it. The next step is now shown only when the table does not already hold it.
- Four new browser checks; run against the code of before they fail eleven times, against the fix none. Screenshots: [before, 1920x1080](screenshots/before-mission-1920x1080.png), [after, 1920x1080](screenshots/mission-1920x1080.png), [after, 1366x768](screenshots/mission-1366x768.png).
- **The date** of the note on the stored head in `command-line.md` is 4 Dec 2026. I had written 5 Dec 2026 in two more places, row 67 of the AI use log and the first line of that report, and corrected both.
- **The backlog** of the command center has six new entries, B-13 to B-18. They are in the commit of WP-5, because B-16 links to the draft decision record.

## WP-5: Collaboration proposal

- `docs/03-architecture/adr/ADR-0011-second-human-contributor.md`, status proposed, "Accepted by: Open". A second person works through branches and pull requests; the owner merges; approvals, signing and keys stay with the owner; agents keep their rules. It lists ten places that assume one person and what each would need, explains what `CODEOWNERS` does and does not do, and holds the proposed text of a section "Human contributors" for `AGENTS.md`.
- `docs/04-engineering-process/codeowners-proposal.md`: the proposed file, with the owner for everything and the frontend contributor beside the owner for `src/factory/center/static/`, `tests/browser/` and the handbook.

Nothing of this is switched on.

## Newcomer checklist

Run in a fresh container of my own from the image of `.devcontainer/Dockerfile`, as the user of that image, by a script that does only what `README.md`, `CONTRIBUTING.md` and the handbook say. The repository was given as a local copy in place of the address on GitHub. The unit suite of another commit ran on the same machine at the same time, so the times are upper bounds.

Prerequisites: Git (2.56.1 there) and Python 3.12 or later (3.12.16 there). For the browser checks: the right to install Chromium.

| No. | Step | Command | Outcome | Time |
| --- | --- | --- | --- | --- |
| 1 | Clone | `git clone <address> factory`, `cd factory` | done | under 1 s (local copy) |
| 2 | Environment | `python3 -m venv ../venv` | done | 4 s |
| 3 | Install | `../venv/bin/python -m pip install .` | done | 10 s |
| 4 | Mock mode | `../venv/bin/factory serve --mock` | printed `command center: http://127.0.0.1:8787/`; the page and `/v0/overview` answered 200; Git saw no new file | 3 s |
| 5 | Setup for a change | `. ../venv/bin/activate`, `python -m pip install -e ".[dev]"`, `python tools/check_packages.py` | "ok" | 8 s |
| 6 | Branch | `git checkout -b wp/mission-wording` | done | under 1 s |
| 7 | Change one visible text | in `static/screens/mission.js`: "Nothing waits for you and nothing is blocked." got a comma | one line changed | under 1 s |
| 8 | Tests of the command center | the six files of the table in `CONTRIBUTING.md` | 135 passed | 65 s |
| 9 | Chromium | `sudo apt-get install -y chromium`, `pip install websocket-client` | Chromium 156 installed | 73 s |
| 10 | Browser checks | `sh tests/browser/run.sh` | 66 + 56 + 38 + 6 of 166 ok; the servers saw only `GET` | 159 s |
| 11 | Commit | `git add -A`, `git commit -m "…"` | **failed at first:** "Author identity unknown". After `git config user.name` and `user.email`: one commit, one file, one line | under 1 s |
| 12 | Nothing outside the frontend | `git diff --name-only main` | only `src/factory/center/static/screens/mission.js` | – |

Total: 322 seconds of execution.

Errors and what I changed because of them:

- **Step 11 failed** as written, in a container without a Git identity. `CONTRIBUTING.md` now says what to do when Git asks who you are.
- **Before the run, reading as a newcomer,** I found that `CONTRIBUTING.md` named `../venv/bin/python` for the setup and plain `python` for the tests, and that `tests/browser/run.sh` calls `python`. Followed to the letter, the tests would have run with a Python that has no `pytest`. The setup now activates the environment, and both documents say that every command assumes it. The run above used the corrected text.
- The pull request itself was not opened: step 4 of "Branches, commits, pull requests" needs GitHub. `CONTRIBUTING.md` now names the push command.

**My execution against a human.** The 322 seconds are a script that knows what to type. For a person who reads everything once I estimate: README to the quickstart 5 minutes, quickstart with downloads 3 to 5, looking at the command center 3, `CONTRIBUTING.md` 5, the handbook 8 to 10, the change and the tests 3 to 5, in all 27 to 33 minutes without the browser checks, and about 5 more with them. That is an estimate, not a measurement. The target of 30 minutes is confirmed only when a person who has not seen the repository has done it.

Not tested: the dev container opened from an editor, a clone from GitHub, macOS, and the steps 5 to 11 on Windows.

## Decisions

1. **The fixtures are shipped by a package folder mapped to `docs/`,** not by moving them and not as data files outside the package. It keeps one copy in the repository and puts the copy of the package where the adapter can find it without knowing the installation.
2. **`setuptools>=77` joined the development packages.** It is the build tool the project already names; the packaging test needs it to build without the network. It is no dependency of the installed package.
3. **Moves are grouped into four commits,** one per kind and destination: the five reports with their screenshots, the two drafts, the proposal, the journal. Each commit holds its moves and all their reference updates.
4. **A path written as text is not corrected in records of their time:** the AI use log, approved rows of `changes.md`, the report of the release and the bodies of reports. The README of the reports folder leads from each old path to the new one.
5. **No `README.md` in `.github/`, `.devcontainer/` and `.claude/`.** GitHub shows a `README.md` in `.github/` as the front page of the repository, in place of the one at the top. The layout in `README.md` describes the three.
6. **The reports are named `report.md` in a dated folder,** as this one is.
7. **The quickstart uses `pip install .`,** the contributor setup `pip install -e ".[dev]"`. The first proves that nothing of a checkout is needed.
8. **Table headers wrap everywhere,** not only in the one table that was reported. It also repaired three screens at the smaller window.
9. **The backlog entries moved from the commit of WP-4 to the commit of WP-5,** so that no commit links to a file that is not in it.
10. **ADR-0011 adds a contributor, not an approver.** A second approver would change requirements; the record names which.
11. **Things I saw and left:** FR-164 and FR-166 (RC-008 proposes the wording), the stale status lines of documents whose change requests are approved by now (for example `frontend-handoff.md` and `contract.md` say "proposal, not approved"), and `schemas/` outside the package.

## What is uncertain or not done

- **A person has not done the newcomer test.**
- **The tree that was tested was sometimes larger than the commit.** Files of a later package that were already written and not yet committed (the reference test, the boundary tests, the handbook, the two proposals) were in the copy the suite ran on. Each commit was followed by a run that held it completely; no commit was tested as a smaller tree than itself, except that the commit of WP-4 was tested together with the six backlog entries that I then moved to WP-5.
- **The numbers of the last commit are not in this report,** because the report is part of it. They are in the message of the agent.
- **The package installed without `-e` is good for mock mode only** (point 3 at the top).
- **Status lines are stale in several specifications.** Not changed: deciding what holds is the owner's.
- **The glossary and the architecture page are summaries written by me.** Where they differ from a specification, the specification is right; a review by the owner would be good before a newcomer relies on them.
- **The boundary test knows writing functions by name.** A new function that writes, under a new name, is caught only by the second net: no `gh`, no `ssh-keygen` and no writing Git command may start, and no reference may move.
- **The anchors of links are formed as GitHub forms them for the headings in use here.** Unusual headings (with emoji, or two that differ only in punctuation) could differ.
- **One removal was refused** by a safety check of my tools: a command that removed a container by a variable name. I ran it again with the name written out. Nothing in the repository was affected.

## Checks

In a container of my own; the whole suite in three parts, one after the other, before every commit. The first number is what the suite collected.

| Commit | Collected | Passed, skipped, deselected | Other checks |
| --- | --- | --- | --- |
| `f6e25b1` baseline (`origin/main`) | 1380 | 1365, 15, 42 | actionlint exit 0; gate script ok; packages ok; protected files: no finding |
| `81b6d00` mock mode from an installed package | 1382 | 1367, 15, 42 | the same |
| `a5438b1` WP-1 entry points | 1390 | 1375, 15, 42 | the same |
| `af36e99` WP-2 manifest, READMEs, reference test | 1390 | 1375, 15, 42 | the same |
| `24dcd95` WP-2 move of the reports | 1394 | 1379, 15, 42 | the same |
| `060ab93` WP-2 move of the drafts of RC-003 | 1394 | 1379, 15, 42 | the same |
| `6d183ea` WP-2 move of the proposal for `factory init` | 1394 | 1379, 15, 42 | the same |
| `ad6e459` WP-2 rename of the journal | 1394 | 1379, 15, 42 | the same |
| `1b554fe` WP-3 handbook and boundary tests | 1394 | 1379, 15, 42 | the same |
| `a992478` WP-4 small fixes | 1394 | 1379, 15, 42 | the same |
| `4160d4d` WP-5 collaboration proposal | 1394 | 1379, 15, 42 | the same |

Browser checks, in the same container: 166 of 166 with the fixes of WP-4 (66 + 56 + 38 + 6), and "the servers saw only GET requests (666)". Against the code of before WP-4: 55 of 66 in the first script.

## Size

Against `origin/main`, without this report and the last commit: 89 files changed, 1,350 lines added, 72 removed. 46 of the files are screenshots that moved or were added. Of the added lines about 900 are documents (the entry files, the handbook, the manifest, the READMEs, the two proposals), about 400 are three new test files, and about 40 are code, the packaging and the browser checks. The moved reports count as renames. It is over 400 lines because the task is documentation.

## To push

Branch: `wp/onboarding`

```
git -C C:\Mazen\Studium\Master\Projects\AI-Software-Factory-agent push -u origin wp/onboarding
```

🤖 Generated with [Claude Code](https://claude.com/claude-code)
