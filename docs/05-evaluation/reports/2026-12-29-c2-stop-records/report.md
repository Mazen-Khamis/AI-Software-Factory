# The reason of every stop is a record (ADR-0024)

Branch `wp/c2-stop-records`, on `main` at a049a41. Fixes #151. Sources: ADR-0024 (accepted with RC-022), ADR-0006, ADR-0008, SR-024, SR-052, FR-029, FR-182.

## 1. Read first

1. **After the merge you must ship to every project before anything starts there.** This package changes the shipped gate. `factory doctor` reports the old one, `factory serve --session` refuses to start, and a `plan run` or `run` started by hand writes a blocker you then have to decide. Per project, with the server stopped, from a clean and current `main` of the factory: `factory ship --dry-run`, then `factory ship`. The next start needs a new approval of the states (github-and-ci.md, 8.6).
2. **Decide about the public view before you ship** (question 1). The shipped `public-view.yml` installs the factory at c500e61, which does not know the kind `stop`. From the first stop record on, its export refuses the project and the page is not updated any more. The fix is one line in a workflow file, which I did not touch.
3. **Every machine needs this version, or `main` since a049a41, before the first ship.** A core of v0.4.0 or older refuses the whole records branch once it holds a stop.
4. **There is no way back.** Records are never removed, so a project with a stop record cannot return to the old gate.
5. Until a project is shipped to, nothing changes for its branch: the reason stays a note on the machine, as today.

## 2. What changed

- **The gate and the rule for a merge** (`merge_rule.py`, and its generated copy): the two entries ADR-0024 names, the kind `stop` for the recording key and its path. Nothing else. The rule reads nothing from the record.
- **Nothing had to be switched on.** Package C.2-P9 had built the schema, the writing, the look at the gate of the project (in the clone and on `origin`) and the display on page and terminal. No page source, contract form, fixture, mock or generated type changed.
- **Seven tests of other packages expected no record after a stop** and now allow for it: three of `test_cli.py` (Ctrl+C), one each of `test_plan_state.py`, `test_plans_service.py`, `test_roles.py` and `test_visibility.py`. The newest record a page names for a plan the server ran (`last_record`) is now often its stop; `last_activity` still leaves stops out.
- **Specification:** the word "proposed" beside ADR-0024 is gone where it was wrong; record-formats.md and github-and-ci.md say what an older core and an older pin do.
- **SR-052 (RC-022).** The case "plan approved with a session key, `plan` in the policy" existed. The case without `plan` is new: the gate refuses that approval, with this as the only reason. It passed at once; the rule was not changed for it.

## 3. Both directions of the transition

| Project | What the core writes | Test |
| --- | --- | --- |
| gate of v0.4.0 | the note only, for each of 16 ways a `plan run` ends; that gate still passes the change | `test_a_project_with_the_gate_of_before_…`, `test_after_the_stops_of_a_project_…` |
| gate of v0.4.0, this core, before `factory ship` | a blocker (`rule_missing`) and the note; the old gate reads the branch | `test_before_the_gate_is_shipped_…` |
| new gate in the clone or on `origin` only | the note only | `test_no_record_is_written_while_the_gate_on_origin_…` |
| new gate in both | the signed record, for each of the 16 ways; the gate decides the same with and without it | `test_every_way_a_plan_run_ends_…`, `test_the_gate_lets_the_change_pass_…` |

The 16 ways include a refusal at the start, a missing role key, a local `main` behind, ahead of, diverged from and held against `origin`, no answer from GitHub, an unexpected error and Ctrl+C. A killed process, a single `run`, `resume` and `verify` have tests of their own.

**Older cores, tried once** with the real code of each commit on a throwaway project (not kept as a test, it needs the whole history):

| Core | without a stop, `export --public` and `overview` | with one stop |
| --- | --- | --- |
| c500e61, the pin of `public-view.yml` | exit 0 | exit 1, `records_invalid: … adds stops/STP-….yaml, which is not the path of a record` |
| 5fb62b1, v0.4.0 | exit 0 | exit 1, the same |
| a049a41, `main` today | exit 0 | exit 0 |

## 4. Decisions

- **"Not written again" means: not twice in a row.** A stop equal to the last one of the plan or task, in the same state, gives no record. If another reason came between, it is written again: otherwise other clones and the public view would go on showing the other reason as the last. The server's carrying on does not grow it: it does not try again in the same state (tested), and a GitHub that does not answer is tried 12 times at most.
- **A record that cannot be written** changes neither the end nor the exit code of the command; the terminal says that the reason is kept on this machine only, and the page shows "Known on this machine only". Tested for an error and for an ordinary end.
- **The next step in the record can be a command** (`factory plan run PLN-…`, `git log …`), as ADR-0024, point 1, asks. Folder options, paths and what has the form of a secret are cut out. The command line of the process that stopped is not recorded.

## 5. Questions for the owner

1. **Which factory commit shall the public view use?** In `src/factory/project_files/.github/workflows/public-view.yml`, `FACTORY_COMMIT: c500e61201f8cfd002738ab9d8c74c8f35351e00` has to name a commit that knows the kind.
   - (a) `a049a41a53aaf745b151e5a0b11ebba5a820377e`, or a later merge, changed and merged before you ship, so that one shipping brings both. **Recommended.** The comment above it ("the merge commit of pull request #136") changes with it.
   - (b) Ship now and change the pin later: the public page stands still from the first stop until then. Merges are not affected.

## 6. Open or uncertain

- Nothing was run on GitHub, on Windows or in a real project. The first real stop record appears after your first shipping.
- A stop before the core knows the project (wrong folder, a wrong word in the command) is on the terminal only, and so is the end of `factory merge` and `factory intent` alone; ADR-0024 does not name them.
- Reading the records takes longer with every commit (#141); stops add to it.

## 7. Checks

All in the container.

| Check | Result |
| --- | --- |
| whole suite, `python -m pytest -q -n 6` | 1 failed, 3091 passed, 17 skipped in 567.64 s |
| the one failure, `test_roles.py`: it listed the kinds of record allowed and met the stop of its own preparation | test corrected (it now compares only what the role wrote); `test_roles.py` alone: 25 passed. The whole suite was not run again after this change of one test |
| the new behaviour on the old gate and rule | 19 of 19 selected tests of `test_stops.py` fail there, as they should |
| references | 6 passed |
| `tools/make_gate_script.py --check`, `tools/check_packages.py`, `tools/ai_use_log.py`, `actionlint` | exit 0 each |
| `tools/check_protected_files.py origin/main HEAD` | protected-files: no finding. |

Size: source and tools about 10 lines of effect and as many corrected comments; tests about 130 lines added; the rest is specification and this report.
