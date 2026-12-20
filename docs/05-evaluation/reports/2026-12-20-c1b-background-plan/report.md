# C.1b-2: the plan in the background of the local server (FR-191), and the first load

Branch `wp/c1b-background-plan`, from `main` at 268feed (the merge of #124). Two commits: part C, the split of `views.py`; then parts A and B.

## 1. Read first

1. **Part A is built, with one conflict that is yours to decide.** FR-191 asks for a recorded pause whenever the server stops. Accepted ADR-0019, point 3, says that `plan pause` and `plan resume` "need a present person at the terminal".

   The service therefore asks the core for the pause with the server's own standard input, and the core keeps its check.
   - **Ctrl+C in the owner's terminal:** the core writes the pause, and `plan resume` followed by `plan run` go on from it. This is tested.
   - **SIGTERM from another program, or a server without a terminal:** the core refuses the pause. The service then ends the plan after a bounded wait and prints the refusal.
   - **Closing the Windows console:** this ends every process attached to that console, the plan's process included, without a pause.

   In the last two cases the plan stays resumable from its records (`factory plan run` picks it up), but no pause is recorded. Section 4 proposes wording for this.
2. **I did not keep the read model of part B.** The measurements show that the existing cache of passed checks (FR-148, WP-1 of 4 Dec 2026) already verifies only the new commits. My read model, built and measured, gave no measurable gain (section 2, table). It would also add a second full copy of every record in the state folder, a copy not tied to any Git object.

   What is actually slow:
   - **The very first read with an empty cache:** every signature is checked once, about 20 ms per record. At 900 records that is 18 s.
   - **The inbox after any change:** two `git` processes per run to find its merge commit, 1.0 s at 300 runs.

   Neither is a matter of a read model. Section 4 proposes the two changes that would help. The brief's tests for part B are kept, run against the existing cache: only new commits are verified, a rewrite verifies every changed commit again, and a tampered old commit is caught.
3. **Part C:** `application/views.py` (505 lines) is now `views.py` (234), `status_table.py` (79) and `overview.py` (215). There is no change of behaviour.
4. **The child process of the core gets no path of the human key** (SR-055). It gets the path of the recording key and the variables of the role credentials, because `plan run` signs with the one and its roles read the others (section 3, decision 3).
5. **Test changes to look at:**
   - `test_command_center_server.py`: the stand-in for `serve` takes the new parameter `plans`.
   - The view split moved names in `test_cli.py`, `test_local_cache.py` and `test_portfolio.py`. Their assertions are unchanged.

## 2. What was built

### Part A, the service of plans

`src/factory/center/plans_service.py` (170 lines) holds `PlanService`, created by `factory serve` for a project or the registry, not for `--mock`:

- **`start(project, plan)`:** starts `python -m factory.cli plan run PLN-… --poll 10 --project <folder> --json --plain` as a list of words, with no shell. The process runs in a process group of its own, with standard input closed. Its JSON answer goes to `<state folder>/plans/PLN-….json`, and its progress lines to the server's terminal. While a plan of the same project runs, `start` raises `PlanRefused`: one plan per project.
- **`resume(project, plan)`:** asks the core for `plan resume`, then starts `plan run`. The core still requires a person at the terminal (ADR-0019), so from a page the core refuses, and the refusal is returned unchanged.
- **`live(plan)`:** returns:
  - the state: `running`, then `paused`, `finished` or `failed`, or `not_started` for a plan this server did not start;
  - `started` and `ended`;
  - `stopped_by`, as `plan run` answered it;
  - the newest record written since the start;
  - the core's error, if the plan failed.
- **`stop()`:** called at the end of `serve`. It works in four steps:
  1. For each running plan, it calls `plan pause PLN-… --reason "factory serve was stopped; …"` with the server's standard input.
  2. It waits up to 60 s for each plan to see the pause at its next look. The look comes at most 10 s apart, plus the time of one step.
  3. It ends any plan still running only after that wait.
  4. `serve` prints the core's answer for each plan.

The changes to `server.py`:
- **Stop signals:** SIGTERM, and SIGBREAK (Ctrl+Break) on Windows, now stop the server the way Ctrl+C does. The earlier handlers are put back at the end.
- **New route:** `GET /v0/plans/{plan}/live` is read only, with the resource `plan-live`. Under `--mock` it answers the fixtures, and a server without the service answers 503 `plans_not_served`.
- **No starting route:** there is no route that starts a plan; that comes with IR-035 in C.1c.

**Contract:**
- `schemas/plan-live.schema.json`, with every field classified;
- fixtures `plan-live.normal`, `.paused`, `.empty` and `.error`;
- the resource in the envelope's enum;
- the OpenAPI path `getPlanLive`, with `x-writes-records: false`;
- the default case of the mock;
- one row and one paragraph in `contract.md`.

Run:

```text
python -m pytest -q tests/unit/test_plans_service.py
factory serve --mock     # then GET /v0/plans/PLN-20261213T100000Z-1a2b3c/live, or ?case=paused
```

### Part B, measured

The benchmark is a records branch of the trusscalc frame, with work orders, runs and blockers taken from the record fixtures and signed with throwaway keys. All 900 records are registered as one project, and `/v0/portfolio` is called through the server's adapter, in the test container. The script (about 60 lines) is not committed; it can be added as a tool if you want it.

All times are seconds.

| Records | Tree | First load (empty cache) | Second load | After one new record | Records only, after one new record | Records only, same head |
| --- | --- | --- | --- | --- | --- | --- |
| 60 | main | 1.23 | 0.022 | 0.11 | 0.032 | 0.014 |
| 60 | with the read model | 1.24 | 0.024 | 0.12 | 0.037 | 0.012 |
| 300 | main | 6.33 | 0.042 | 0.45 | 0.043 | 0.021 |
| 300 | with the read model | 5.89 | 0.033 | 0.37 | 0.045 | 0.018 |
| 900 | main | 17.44 | 0.074 | 1.04 | 0.070 | 0.042 |
| 900 | with the read model | 17.97 | 0.061 | 1.05 | 0.091 | 0.031 |

What the table shows:
- **The second load is fast** without a read model, because the answer of the portfolio is kept until a branch moves.
- **The records themselves are cheap after one new record**, at 0.07 s for 900 records, because only the new commit is verified. The time after one new record is the inbox's merge-commit lookups.
- **A profile of the 1.04 s case at 900 records:** 0.96 s is spent in `views.merge_commit`, which makes 600 `git` calls for 300 runs.

### Part C, the split

| Module | Lines | What |
| --- | --- | --- |
| `views.py` | 234 | `default_head`, `snapshot`, `brief`, `short`, `CHECKS`, the phases, `RunView`, `run_views`, `abandoned_tasks`, `merge_commit`, `phase_of`, `run_summary` |
| `status_table.py` | 79 | `COLUMNS`, `ACTIONS_APP`, `latest_check`, `status_rows`, `table` |
| `overview.py` | 215 | `tasks_of`, `inbox`, `chain`, `LATEST_RUNS`, `NEEDS_GITHUB`, `LIGHT_RULES`, `DECISIONS_WAITING`, `exceptions`, `light`, `requirements_of`, `overview` |

The changes that went with the split:
- The callers import the new modules, as `overview as overview_view` and `status_table`.
- `tools/owner/owner.py` calls `status_table.status_rows` and `status_table.table`.
- The code digest that keys the cached overview now covers both new modules, so a change of their code derives the overview again.

## 3. Decisions I took

1. **The pause at a stop goes through the core.** The service asks for `plan pause` and inherits the server's standard input. It neither writes the record itself nor passes a flag that skips the core's terminal check. So the core decides, as for every plan control (ADR-0019, point 3), and the stop of a server in the owner's terminal is the owner's word. Without a terminal the pause is refused and reported, and the plan is ended after the wait. Writing a pause without a person would go against the accepted ADR-0019.
2. **The core's process runs in a process group of its own** (`CREATE_NEW_PROCESS_GROUP` on Windows, a new session elsewhere). Ctrl+C in the server's terminal therefore reaches the server only, which pauses first, instead of interrupting `plan run` in the middle of a step.
3. **The environment of the child process (SR-055).**
   - It is the server's environment without `FACTORY_HUMAN_KEY` and without `FACTORY_ASSISTANT_API_KEY`.
   - It keeps `FACTORY_RECORDING_KEY`, because `plan run` signs work orders, runs, evidence, blockers, role runs and reviews with it.
   - It keeps the credential variables of the roles, which the configuration names per role and the core reads (`FACTORY_REVIEWER_KEY` in the test), and the way to `gh`.
   - The decision route of IR-028 keeps its stricter filter, which also removes `FACTORY_RECORDING_KEY`. Its process signs with the session key only.
   - The server process holds whatever the owner's environment holds, as before. This package adds no key to it.
4. **The JSON answer goes to a file in the state folder** (`plans/PLN-….json`), not to a pipe. A plan's answer may be large, and a pipe that nobody reads would block the plan.
5. **The live route is answered from the service, not from an adapter.** The service belongs to the server process, and with a registry the plan identifier finds its plan without naming the project.
6. **`last_record`** is the newest record of the branch that was not on it when the service started the plan. With one plan per project, this is the plan's own record, unless the owner writes one in a terminal at the same time.
7. **The read model is not kept** (section 1, point 2). It was built as briefed (the records up to the last verified head; only commits after it checked; a full check after a rewrite or another trusted basis), passed the tests of the brief, and was measured. Then I took it out again, because it doubled the cache for no gain. Its tests are kept as tests of the existing cache in `test_records_cache_reads.py`, under FR-148.
8. **The names of the split:** `status_table` and `overview`. `overview` is imported as `overview_view` wherever a local name `overview` exists.

## 4. Uncertain, open, or for you to decide

- **FR-191 against ADR-0019, point 3.** Neither is changed here. Suggested wording for a change record, at your choice:
  - (a) ADR-0019, point 3, gains: "The stop of `factory serve` in the owner's terminal counts as the owner's word for a pause of the plans the server runs; a stop without a terminal writes no pause and ends the plan, which `plan run` resumes from its records."
  - (b) FR-191 narrows "when the server stops" to "when the owner stops the server in its terminal".

  Until then, the behaviour is the one in section 1, point 1.
- **The Windows console close** ends every process attached to the console within about 5 s, the plan's process and a pause included. I found no way to write the pause in that time that keeps the terminal check, so it is not handled. A console handler could be added once the decision above is made.
- **The SIGTERM path was checked by hand, not in the suite.** A `factory serve --mock` that gets SIGTERM ends with exit 0 and its closing line. The suite tests that the end of `serve` calls the stop of the service.
- **The fast first load** needs one of two changes, not a read model:
  1. Verify the signatures of a cold read in parallel: independent `ssh-keygen` checks between two grants, with the signer list of each segment. This is security-relevant code in `records_branch.py` and wants its own package and review.
  2. Keep the merge commit of a run once it is found, under the head of the default branch. That is about 1 s of every load after a change at 300 runs.

  Both measured, neither built.
- **`center/server.py`** is now 358 lines, up from 311, over the 300-line aim. Splitting the handler of the routes from the start of the server would be the next cut.
- **`plan resume` from a page** will be refused by the core while ADR-0019, point 3 holds. This matters for flow F3 in C.1c.

## 5. Checks

All checks ran in container `fu1` (Python 3.12).

| Check | Result |
| --- | --- |
| Suite on main (268feed) | 1956 passed, 15 skipped |
| Suite on this branch, as the CI runs it | 1972 passed, 15 skipped: the 1956 of main, the 12 new tests and 4 new fixtures checked by the contract tests |
| New tests | 8 in `test_plans_service.py`, 4 in `test_records_cache_reads.py` |
| `--help` of every subcommand against main | `diff` empty (1050 lines) |
| CLI schemas, regenerated, against `schemas/cli/` and main | `diff -r` empty |
| `factory serve --mock` | `/` 200, `/next/` 200, `/v0/portfolio` 200, `/v0/plans/PLN-…/live` 200 |
| `factory serve --mock` and SIGTERM | ends with exit 0 and its closing line |
| actionlint (both workflow folders) | exit 0 |
| `tools/make_gate_script.py --check` | ok, exit 0 |
| `tools/check_packages.py` | ok, exit 0 |
| `tools/check_protected_files.py origin/main HEAD` | no finding, exit 0 |
| Files with CRLF | 0 |

## 6. Diff size

Against main: 31 files, about 1,390 lines added and 330 deleted, including the report and the log entry. The parts:

| Part | Added | Deleted |
| --- | --- | --- |
| Code, `src` and `tools` | about 560 | about 315 |
| Tests | about 370 | about 10 |
| Contract (schema, fixtures, OpenAPI) and docs | about 460 | 2 |

The new code is about 230 lines: the service (170) and about 50 lines in the server. Most of the code diff is the split of `views.py`, about 290 lines moved into two new modules.

This is over 400 lines because the package has three parts, each in its own commit. Part C is the first commit and can be read by itself.
