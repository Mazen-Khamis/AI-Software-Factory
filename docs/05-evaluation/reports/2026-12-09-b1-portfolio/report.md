# Report: step B.1, several projects in one factory (RC-012)

Branch `wp/b1-portfolio` from `origin/main` (7daeecc), 9 Dec 2026. Five commits, one per item of the brief. No push. Written by a coding agent; the owner was away, so every open point is a question below, not a decision.

## 1. Read this first

1. **The gate held.** RC-012 is approved on `main` (row RC-012 of `changes.md`, 9 Dec 2026). Everything here is what that row words; where `portfolio.md` differs, the row won (section 3).
2. **Nothing is deleted, nothing is signed, GitHub is never called by what is new.** `factory projects remove` forgets a path; `factory portfolio` and the command center over the registry read local clones only.
3. **The read-only boundary test is unchanged and passes.** The three routes that come with a registry (`/v0/projects`, `/v0/portfolio`, `/v0/projects/{project}/session`) live in a second tuple `REGISTRY_ROUTES`, so `ROUTES` and the test that counts them are as they were; the new routes have their own write-method test.
4. **Three places where I had to choose** without the owner: what "without a named project" means for `factory serve` (3.4), what the assistant reads of a `restricted` project (3.5), and what `GET /v0/projects` carries (3.6).
5. **One pre-existing gap in the contract was fixed on the way:** the schemas of `overview`, `project`, `chain` and `digest` did not allow a session grant or end (`SES-…`, `END-…`) as the newest record, so the live overview of a project with an open session did not conform. The patterns now allow them.

## 2. What was built, and how to run it

| Item | Commit | What |
| --- | --- | --- |
| 1 | `05f071a` | FR-177, FR-178, IR-030, SR-050, QR-026 in the requirement files, stage B, state active, with the text the row of RC-012 implies; a note in `coverage.md` |
| 2 | `e647bb7` | `src/factory/cli/registry.py`; `factory projects add FOLDER`, `list`, `remove ID\|FOLDER`; schemas; rows in `command-line.md`; `tests/unit/test_projects.py` |
| 3 | `7d0b4bd` | `src/factory/cli/portfolio.py`; `factory portfolio [--json]`; `doctor` and `init` store their last result with its time; `tests/unit/test_portfolio.py` |
| 4 | `a26b980` | `RegistryAdapter` in the command center, `GET /v0/projects`, `GET /v0/portfolio`, `GET /v0/projects/{project}/session`; decisions routed by the run; the assistant per project and the rule for `restricted`; contract, schemas, fixtures, OpenAPI |
| 5 | (this commit) | this report, `command-line.md`, the handbook table, two glossary rows, the log row |

Run, from a folder that is **not** a project (the home folder, for example), with the factory installed:

```
factory projects add C:\path\to\trusscalc
factory projects add C:\path\to\factory-init-test
factory projects list
factory portfolio
factory portfolio --json
factory serve
```

`factory serve` then prints `the registered projects of %USERPROFILE%\.factory\projects.toml; name a project with --project to show one` and the address. Both projects appear in the switcher of the command center; `GET /v0/projects` lists them; `GET /v0/portfolio` is the answer of `factory portfolio --json`.

**What the registry is.** `%USERPROFILE%\.factory\projects.toml`, beside `config.toml`, holding only

```
[[project]]
folder = "C:\\path\\to\\trusscalc"
```

Any other key, a wrong type or a file that is not TOML stops every command that reads it with exit 3, `registry_unreadable`, and nothing repairs the file behind the human. `config.toml` keeps keys and settings as before.

**What `doctor` and `init` store.** In the state folder of the project (`local_cache`), `doctor.json` holds `{"result": "passed"|"failed", "at": <time>, "failed": [names]}` and `init.json` holds `{"result": READY|SETUP INCOMPLETE|BLOCKED, "at", "dry_run"}`. The portfolio shows them under `setup`; `null` until the command ran once.

**The command center over the registry.** One `LiveAdapter` per registered folder; the registry is read again at every look at the state, so a project added or removed in a terminal is seen by an open command center with the next event (within the 5 s interval of IR-026) and without a restart. `overview` and `inbox` are the entries of every project side by side, the events in time order; a resource of one project (`project`, `chain`, `graph`, `workflow`, `session`) goes to the adapter whose overview names that project, and an unknown identifier is refused `project_unknown`. A decision (`POST /v0/changes/{run}/{approve,reject}`) goes to the one project whose waiting items or latest runs hold the run; two projects that know the run refuse it with `run_ambiguous` and nothing is handed to a core; none is `run_unknown`.

## 3. Decisions I took

1. **Where the row of RC-012 overrides `portfolio.md`.** (a) The draft put the preferred fields into `overview`; the row makes `portfolio` a resource of its own, and `overview` stays as it is. Built as the row says. (b) The draft left the weaker rule of SR-046 open; the row says name and status only for `restricted`. Built as the row says, see 3.5. (c) The draft proposed `GET /v0/projects/{project}/session`; the row is silent. Built, because a session belongs to one project (SR-050) and the frontend needs the session of the item's project; `/v0/session` stays and answers when the server shows one project. (d) The refusals of the draft (same identifier, same path, the clone of the factory) are kept.
2. **The local part of `doctor`** that `projects add` applies: a Git repository with the branch `factory-records` and a frame that conforms at the head of the default branch, the same two things `doctor` checks under `project`. The signers are not read at registration; a bad signers file surfaces in the portfolio under `errors` when the records are read.
3. **`remove` by identifier or by folder**, because the identifier is what the human sees and the folder is what the file holds.
4. **"Without a named project" for `factory serve`:** named means `--project`, `FACTORY_PROJECT`, or a working directory that is a project. From inside a project folder `factory serve` therefore still shows that project, as the command line's rule of section 3 says; from any other folder it shows the registry. The `project` key of `config.toml` does not count as naming a project for `serve`. IR-030 is worded that way. Question 1 below.
5. **The assistant and `restricted`** (SR-050 as the row words it, "under SR-046 as worded"): SR-046 decides whether the assistant answers at all (every shown project `open` or listed under `assistant_projects`, else refused and nothing sent). SR-050 then limits what it reads of a project that is not `open`: the tools return `{"project", "status", "note"}` for it, its items leave the inbox, its events and exceptions leave the overview, its use leaves `use`. I applied the limit to `local only` as well as to `restricted`, the stricter reading. Question 2.
6. **`GET /v0/projects`** carries the registry and, per project, `{id, repository, confidentiality, folder, source: "registry"}` with `readable` and `error`. The first draft of the contract also named the frame, the version of the factory and a hash of the shipped files; nothing in RC-012 asks for them and nothing shows them, so they are not built, and the schema says so. A server that shows one project lists that project with `registry: null`.
7. **The three registry routes outside `ROUTES`** (point 3 of section 1), so that `test_read_only_boundary.py` stays unchanged.
8. **The portfolio keeps the overview of each project** in the state folder under the digest of its branches and of the code, as `factory overview` does (FR-148), so that the second call with nothing changed derives nothing; the records are read each time (the signature checks are remembered). A measurement of QR-026 on the owner's machine is open, question 4.
9. **The order of items** in the portfolio's inbox is the order of the registry, then the order of `factory inbox`; `Next:` is the first change to approve across projects, as `factory inbox` chooses it.
10. **Two glossary rows and three rows of the handbook table** were added; `ARCHITECTURE.md` was not touched.

## 4. Uncertain or not done

- **The frontend** got one change: the buttons of a decision read the session of the item's project (`/v0/projects/{project}/session`). The Projects screen shows what `overview` gives, so several projects appear through the switcher that existed; nothing shows the stored results of `doctor` and `init` in the browser yet (they are in `factory portfolio` and `GET /v0/portfolio`). Question 3.
- **Not measured:** QR-026 (five projects, under 10 s first, under 1 s unchanged) needs the owner's machine and projects.
- **Browser checks** (`tests/browser/run.sh`) were not run; they start `factory serve --project …` and are unchanged.
- **The fixture `portfolio.normal.json`** was generated from two temporary projects through the real command line (folders replaced by `C:/work/…`); in it, `doctor` had been run for `beamcheck` and not for `trusscalc`, which shows both forms of `setup`.
- **One pre-existing test was adjusted** (`test_local_cache.py`): the set of reading labels gained the four new ones.

## 5. Questions for the owner

1. Should `factory serve` inside a project folder show the registry when one exists, instead of that project? Today it shows the project (3.4).
2. Is the name-and-status rule meant for `local only` too, or for `restricted` only (3.5)?
3. Should the Projects screen show the stored results of `doctor` and `init` and the `errors` of the portfolio? A small change of `projects.js` reading `/v0/portfolio`.
4. The measurement of QR-026: the three times on your machine, with the projects named.
5. The `partial` field of the envelope is an enum of sources (`platform`, `graph`, `signatures`, `use`); a project whose clone cannot be read is therefore not in `partial` but in `GET /v0/projects` (`readable: false`) and in the portfolio's `errors`. Should the enum gain `project`?

## 6. Acceptance by the human

1. `factory projects add <trusscalc clone>` and `factory projects add <factory-init-test clone>` from a terminal; `factory projects list` shows both with their repository and confidentiality.
2. `factory portfolio`: one table with both projects, their light, what waits, the session, the last `doctor` and `init`; one inbox across them; `Next:` names the first change with `--project`.
3. `factory doctor --project <trusscalc clone>`, then `factory portfolio` shows `passed <time>` or `failed <time>` for trusscalc.
4. `factory serve` from a folder that is no project; open the address: both projects in the switcher; `http://127.0.0.1:8787/v0/projects` lists both; `/v0/portfolio` answers.
5. In one project `factory session open` (passphrase once), then in the command center, with that project selected, one approval by click; the dialog names the session of that project; the other project shows no buttons.
6. `factory projects remove factory-init-test`: the clone, its state folder and its repository on GitHub are as they were; the command center drops it within 5 s.

## 7. Checks and their output

Full unit suite in the agent's container before each commit:

| Before commit | Result |
| --- | --- |
| 1 | `1577 passed, 15 skipped in 948.64s` |
| 2 | `1 failed, 1588 passed, 15 skipped` — the one failure was the set of reading labels in `test_local_cache.py`, which gained the new labels; that file alone ran again green (`13 passed`) before the commit |
| 3 | `1596 passed, 15 skipped in 930.02s` |
| 4 | `1608 passed, 15 skipped in 943.94s`; commit 5 changes documents only (this report, the handbook, the glossary, the indexes), checked with the tests of the references and the conflict markers |

Other checks (container): `actionlint` on the workflows: no finding; `tools/make_gate_script.py --check`: ok; `tools/check_packages.py`: ok. On Windows after each commit: `python -I tools/check_protected_files.py origin/main HEAD`: `protected-files: no finding.` `tests/unit/test_read_only_boundary.py` unchanged and passing.

## 8. Diff size

48 files, 3598 insertions and 215 deletions against `origin/main` after commit 4, of which about 1700 lines are generated or copied: the schemas under `schemas/cli/` and the contract, the fixture `portfolio.normal.json` and the OpenAPI paths. Over 400 changed lines because the brief asks for five items in one package: requirement rows, a registry with its command and tests, a portfolio with its command and tests, the command center over the registry with contract, schemas and fixtures, and the documents. Each item is its own commit.
