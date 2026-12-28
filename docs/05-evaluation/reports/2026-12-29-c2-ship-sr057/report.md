# `factory ship` and SR-057

Stacked on `wp/d9-ship` (#180, #181): review and merge that one first.

## Read first

1. **Three clauses of SR-057 were not met and are built now**: the refusal while a server runs, the window of 120 seconds as a whole, and the state named at every stop. The other clauses held already; their tests now carry SR-057.
2. **The server is found by a lock, not by a port.** `factory serve` holds a lock file from the moment it has its port until its sessions are closed. The operating system frees it when the process ends, also when it is killed.
3. **Any server of the same user counts, whichever projects it shows.** SR-057 says "the local server", and the registry a server shows can grow while it runs. A server for another project alone therefore also has to be stopped first.
4. **A server that was started before this version holds no lock.** Restart every server once after the update; `factory ship` does not see an older one.
5. **When GitHub does not take the setting back, the window can last longer than 120 seconds.** The command tries five times, then ends with the page and the command that set it by hand. No program on this machine can end such a lift.

## Clause by clause

| Clause of SR-057 | Before | Code | Test (`tests/unit/test_ship.py`) |
| --- | --- | --- | --- |
| one command that carries out ADR-0008, point 5, and nothing else | met | `ship.ship` | `test_ship_brings_the_files_by_one_signed_commit…`; inspection below |
| refuses without a person at the terminal | met | `_owner_present` | `test_ship_is_refused_before_anything_changes[no_terminal]` |
| refuses while the local server runs | **only when started from the server, or while it followed a run** | `alone.serving`, `alone.ports_served`, `_require_no_server`; held in `cli/commands/center.py` | `test_ship_is_refused_while_a_server_runs_that_was_started_elsewhere` (a real `factory serve` process, killed at the end), `test_a_server_that_starts_while_the_owner_is_asked…`, `test_serve_holds_its_sign…`, `test_the_server_and_what_it_starts_never_ship` |
| lifts only `enforce_admins` of the default branch | met | `GitHub.set_enforce_admins` | `test_ship_brings_the_files…` (`sent == [LIFT, RESET]`) |
| only after the signed commit passed the checks and the owner confirmed | met, order not tested as a whole | `_prepare`, `_signed_commit` | `test_the_lift_comes_after_the_checks_the_rehearsal_and_the_confirmation` (new), `test_nothing_differs_and_a_declined_confirmation…` |
| set again in every case, also after an error or Ctrl+C | met | `_publish`, `_set_again` | `test_a_push_that_fails…`, `test_ctrl_c_during_the_lift…`, `test_ctrl_c_during_a_push_that_arrives…`, `test_an_unclear_answer_to_the_lift…`, `test_setting_the_protection_again_is_tried…` |
| window at most 120 seconds; a longer lift is ended | **the push alone had 120 seconds, the calls to GitHub came on top** | `WINDOW`, `SET_AGAIN` in `ship.py`; `until` of `push_commit` | `test_the_time_of_the_lift_counts_for_the_window…`, `test_the_window_is_at_most_120_seconds…`, `test_a_push_does_not_start_when_no_time_is_left…`, `test_a_push_that_hangs_is_ended…` |
| names the state it left when it stops | **not when GitHub did not answer, another process worked, an unknown error came after the push, or Ctrl+C answered "Set it again now?"** | `_naming`, `ship`, `_require_protection` | `test_a_stop_because_github_does_not_answer…`, `test_a_stop_because_another_process_works…`, `test_an_error_after_the_push…`, `test_no_answer_to_setting_it_again…`, `test_a_protection_that_stays_lifted…` |
| a dry run changes nothing | met | `_prepare`, `_no_other` | `test_a_dry_run_changes_no_branch_file_index_or_setting…` (from `wp/d9-ship`) |

**Inspection, "nothing beyond the steps".** What the command sends or changes: `DELETE` and `POST …/protection/enforce_admins`; one push of one commit to `main`, without tags; the local `main` moved forward to that commit; the commit object in the clone; its lock files in the state folder. Everything else reads.

## The 120 seconds

From the moment before the lift is sent, the push may run until second 80. It then has 5 seconds to end, and the call that sets the setting again has 30, which leaves 5 to spare. The rehearsal before the lift has the same limit of 80 seconds, so a push that is too slow is found before anything is lifted.

## Decisions

- `--dry-run` works while a server runs, as it works without a terminal: it only reads.
- A protection that an earlier run left lifted is set again, after the confirmation, also while a server runs; then the command is refused. Leaving it lifted until the server is stopped would be worse.
- `factory serve --mock` holds no lock: it shows fixtures and has no project.
- A `factory serve` on a port whose earlier server still closes its sessions is refused with `at_work`. Without that, the new server would run without a sign.
- Ctrl+C at "Set it again now?" ends as the refusal `protection_lifted` (exit code 1) and not as `interrupted` (130), because that text says what is still open and how to close it.

## Questions for the owner

1. Should a server that shows only other projects stop `factory ship`? It does now, by the words of SR-057. Allowing it would need the words "a local server that shows this project".

## Open or uncertain

- **Not run on Windows.** The lock uses the same calls (`msvcrt.locking`) as the locks of #139; the tests ran in the Linux container only.
- **Closing the window or killing the process while the setting is lifted** cannot be answered by the command (ADR-0023, remaining risks). The next run finds it and offers to set it again.
- Between the lift and the push, the configuration of the clone is read once more by a local `git config` without a limit of its own. It read the same files moments before, in the rehearsal; if it hung, the window would last as long.
- A server of another user of the machine is not seen: the lock lies in the state folder of the user.
- The first live run against GitHub is still to come.
- `ship.py` is far over the 300 lines the rules aim for, as before.

## Files outside this package

`src/factory/application/alone.py`, `src/factory/cli/commands/center.py` (one line and its import) and `src/factory/project_publish.py`; `docs/README.md`, `docs/GLOSSARY.md`, `docs/ARCHITECTURE.md` and `system-architecture.md` (the word "proposed" for ADR-0023). `docs/README.md` also still calls ADR-0024 proposed; that is left to its own package.

## Tests

In the Linux container, on fakes and throwaway repositories.

- With the `src/` of `wp/d9-ship`, the new tests of the server, the window and the named states failed. That run is a weak proof for some of them: `push_commit` there does not know `until`, so every test that reaches the push failed for that reason too (36 failed in all). The ones that fail for their own reason are those that end before the push: GitHub does not answer (3 cases), another process works, and no answer to "Set it again now?" (2 cases). The three tests that ask for the sign of a server fail because `alone.serving` and `alone.ports_served` do not exist there.
- `test_the_lift_comes_after_the_checks…` proves behaviour that was there before.
- Whole unit suite: `3118 passed, 17 skipped in 572.63s`.
- `-k references`: 6 passed. `actionlint`: 0. `make_gate_script.py --check`: ok. `check_packages.py`: ok. `ai_use_log.py`: 0. `check_protected_files.py origin/main HEAD`: no finding.

Diff against `wp/d9-ship`: 14 files, about 330 lines added and 56 removed, of them about 110 in `src/`; the rest is tests, this report and the specification.
