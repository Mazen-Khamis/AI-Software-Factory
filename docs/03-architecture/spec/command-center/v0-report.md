# Command Center v0: Report

3 Dec 2026, written by the coding agent (Claude Code). Branch `wp/command-center-v0`, rebased onto `origin/main` at `ab1c1f0` (the research and the contract are merged), seven commits on top of it; the seventh is not pushed. **Built on proposals:** RC-003 Draft 5, the contract and the three new requirement rows are not approved. This text is also meant as the description of the pull request.

## 1. What the human should read first

1. **Live mode now shows real data on all four screens.** `factory overview` is new in the core and computes the traffic light there; the server only renames and passes on. It ran against a project made by the test helpers, not against a real project.
2. **The three requirement rows are in stage A, a stage that is approved and complete.** By the human's instruction FR-147, FR-164 and IR-025 carry the stage `A` and the state `active`, with "Stage A.1, RC-003 Draft 5" in their text. They take effect only with the approval of the RC-003 row in `changes.md`; no entry in `approvals.md` covers them. `coverage.md` counts them (74 rows in column A, was 71) and says so.
3. **More than "Proposed" was made optional in the contract's schemas.** Five fields tagged Implemented are optional too, because they need GitHub or a command the server does not call: `pr`, `state`, `verify-trusted`, `approval-gate` of a run, and `estimated_cost_usd`. Without that no live answer conforms. One Proposed field stayed required: `is_approval_evidence`, the constant `false`, so that its absence remains an error.
4. **The envelope requires `schema`, `resource` and `derived` again.** They are tagged Implemented, because the server sends them on every answer. The counts of the contract are now 208 Implemented and 188 Proposed of 411 fields; the report of the contract (`report.md`) keeps its numbers of the day it was written.
5. **The branch was pushed before; after the rebase it needs a forced push** (section 7).

## 2. What was built, and how to run it

```
factory overview              # the state of the project, with the traffic light; --json for programs
factory serve                 # http://127.0.0.1:8787/ for the project of FACTORY_PROJECT, --project or the current folder
factory serve --mock          # the fixtures of the contract, no project needed
```

| Commit | Content |
| --- | --- |
| Skills, Draft 5, v0 | the three commits of the first part, rebased, unchanged in content |
| Step 1 | `01-functional.md`: FR-147 (`factory overview`), FR-164 (four read-only screens). `02-interfaces.md`: IR-025 (`factory serve`). `changes.md`: one row "RC-003 (proposed, Draft 5)" with an empty approval cell |
| Step 2 | `factory overview`: `views.overview` and `views.light`, the subcommand, its schema from the generator, section 4.2 of `command-line.md` with the rule, three tests |
| Step 3 | `serve` in the parser and in `command-line.md`; the live adapter on `overview`; the mock's cases in `fixtures/mock/cases.json`; the schemas; the frontend; tests; screenshots; this report |
| Step 4 | the three rows with the stage `A` and the state `active`, the notes under "Open Points" removed, `coverage.md`; the envelope schema; counts in `contract.md` and `core-mapping.md` |

**The traffic light** (first rule that holds): an open blocker → blocked; a requirement or task that cannot be read → unknown; states to approve, a change to approve or to merge → attention; an open run → attention; else ok. The answer names the rule, the reason and the records.

**What `overview` leaves out and says so** (field `needs_github`): the number and state of a pull request, and the check runs `verify-trusted` and `approval-gate` as GitHub reports them. What is recorded of the verification is there: each evidence record with its result.

**The live adapter** calls `factory overview --json` for overview, project and inbox, and `factory chain` in addition for the chain. Nothing else. The project is addressed by the identifier of its frame; the placeholder `local` is gone.

Screenshots in [`v0-screenshots/`](v0-screenshots/): four live (`live-*-dark.png`), the four screens of the mock in both themes, three states.

## 3. Decisions I took

1. **"Stage A.1, RC-003 Draft 5" is a sentence at the end of each requirement,** and the source names RC-003 Draft 5. In `coverage.md` the rows are under G4, G8, P9 and R7 in column A and in the table of derived requirements; P9 is no longer listed as without a requirement in stage A.
2. **One row in `changes.md`, not three,** named "RC-003 (proposed, Draft 5)", to be replaced by the final row when the human decides.
3. **`unknown` means "could not be read",** not "not fetched": whether a clone is fresh needs the remote.
4. **Three fields beyond the task in `overview`:** `repository` (from the address of `origin`, null if it is no GitHub address), `last_activity`, `run_counts`. The screens need them, and they belong in the core.
5. **The server formats a run into the words of the table of runs** (`"EV-… passed"`), as `factory status` does. It judges nothing.
6. **`serve --json` answers when the server ends,** with the address; a port that cannot be used is exit 3, `port_not_usable`.
7. **The rule of the light got the value `states_unreadable` in the contract's schemas.**
8. **Tests name the proposed requirements** (`req("FR-147")`, `req("IR-025")`, `req("FR-164")`); mock-only tests stay support tests.
9. **The first three commits were not rewritten** beyond the rebase; `v0-report.md` is replaced by this text in step 3.

## 4. What is uncertain or not done

- **Still "not available" in live mode:** pull request, its state and the two check runs (GitHub); estimated cost (`factory use` is not called); the exceptions across projects, `since` of a waiting item, the summary counts and the graph (Proposed, not built); time and signature of each record in the chain (M-5 of `core-mapping.md`); the head of the records branch in `derived`.
- `overview` calls `chain` once per requirement; on a project with many requirements this is slow. Not measured.
- `overview` ignores `--repo`; the repository is read from the remote only.
- `core-mapping.md` and `frontend-handoff.md` still describe the state before `factory overview` existed (M-3 and M-4 are now built).
- No test runs the JavaScript. Numbers are not right-aligned; contrast was not measured.
- No live updates, no graph, no assistant, no public view.

## 5. Checks

- **Whole unit suite** in a container of my own, built from `.devcontainer/Dockerfile` and removed afterwards, on the tree of step 4: **1295 passed, 15 skipped, 42 deselected** (the integration tests), 11 min 4 s. The same count as after step 3: step 4 adds no test. `main` has 1266; the branch adds 29. The 15 skipped tests exist on Windows only or need a recorded bundle that does not exist yet. This report was changed after the suite ran; no test reads it.
- **What the new tests show:** the light for each rule of section 4.2; `overview` without GitHub (a call would have failed the test), without a key, with the records branch unchanged; its JSON against its schema; the four live answers through the real command line conform to the contract's schemas with nothing stripped; the server bound to `127.0.0.1`; no route accepts `POST`, `PUT`, `PATCH` or `DELETE`; a taken port ends `serve` with exit 3.
- **actionlint 1.7.12** on `.github/workflows/tests.yml` and the three shipped workflows: exit code 0.
- **`tools/check_protected_files.py origin/main HEAD`:** `protected-files: no finding.`, exit code 0.
- `tools/make_gate_script.py --check`: `ok`. `tools/check_packages.py`: `ok`. `schemas/cli/` is the output of its generator (a test of the suite).
- Screenshots: Chromium 156 headless, installed in my own container only; live mode against a project made by `tests/helpers/cli_project.py`.
- Not done: no integration test, no call of GitHub, no run against a real project, no push.

## 6. Diff size

| Step | Files | Added | Removed | Note |
| --- | --- | --- | --- | --- |
| 1 | 3 | 6 | 0 | |
| 2 | 10 | 767 | 11 | 548 of the added lines are the generated `schemas/cli/overview.schema.json`; about 220 written by hand |
| 3 | 43 | 420 | 490 | with this report; 270 of the removed lines are entries of `required` in the contract's schemas; 15 of the files are screenshots |
| 4 | 9 | 43 | 35 | with this report |

By hand, steps 2 and 3 are within the target of 600 to 1,200 lines. Step 3 is over the 400 lines of the skill because it changes the server, the tests and 17 schemas together.

## 7. Push

Branch: `wp/command-center-v0`. Six commits are on GitHub; the seventh is local:

```
git -C C:\Mazen\Studium\Master\Projects\AI-Software-Factory-agent push --force-with-lease origin wp/command-center-v0
```

🤖 Generated with [Claude Code](https://claude.com/claude-code)
