# C.2-P7: the load time with many records (issue #141, the load time part)

Branch `wp/c2-p7-load-time`, from `main` at 5fb62b1. Afterwards `wp/c2-p9-stop-reasons` (with P1 to P4, P6 and P10) was merged in, to settle a conflict of one line in `overview.py`; section 10 has the checks of that state. Sections 2 to 9 describe the package alone. The part of #141 about polling GitHub and the event stream belongs to P5, so this package alone does not close the issue. Requirements: FR-148, SR-024, QR-025, ADR-0008.

## 1. Read first

1. **With 900 records, in the container, on an idle machine:** the first load of the overview takes 3.4 s instead of 17.6 s, and the load after one new record 0.14 s instead of 2.3 s. Both aims (clearly under 5 s, under 0.3 s) are met there.
2. **On Windows the first load stays long.** A process start costs about 26 ms there, and the 1802 starts of `ssh-keygen` remain. My estimate, not a measurement: about 25 s instead of about 2 min, and about 0.6 s instead of about 15 s after one new record (section 3).
3. **Security code to review:** `_check_history` and `_gather` in `records_branch.py`, and the new `records_facts.py`. The check that judges a commit is the one from before, still made commit by commit in order. Only its questions to Git are answered in advance, and any question without a clean answer is asked again for that one commit.
4. **A command that writes a record gains as well.** It checks every record itself and never uses the cache (FR-148), so each of them paid the time of a cold read.
5. **One question for you:** section 5, the faster YAML parser.

## 2. What was built

| Step | What | Where |
| --- | --- | --- |
| 1 | The merge commits of all runs come from one `git rev-list` per head of the default branch, instead of two processes per run. The history is remembered in the process under the full identifier of the head, so a rewritten branch, which has another head, never meets an old answer. | `views.py` (`_History`, `merge_commit`), one line in `overview.py` |
| 2 | The changes of all unchecked commits come from one `git diff-tree --stdin`, their record files from one `git cat-file --batch`. | `records_facts.py`, `_gather` |
| 3 | The signatures are verified by several `git verify-commit` processes at once, up to 32 commits each, while the commits before them are judged. | `records_facts.py`, `_check_history` |
| 4 | Smaller costs: a record is parsed without a temporary file, a schema is loaded once, `default_head` needs one process instead of three. | `records.py`, `views.py` |

Measure it, in the container: `python tools/measure_load.py --records 900 --rounds 3`

### Why the parallel check gives the result of the serial one

- **The order.** Parents and times are checked first and end the list at the first commit that breaks them. The commits before it are judged oldest first, by `_check_commit`. The first bad commit is therefore the same, with the same reason.
- **The signers.** Each signature is kept with the exact list of signers it was verified against. The judging step takes it only if its own list, made from grants already checked, is byte for byte the same.
- **Only clean answers count.** A group of signatures counts only if Git ends with 0 and prints exactly one good signature per commit. Otherwise each commit of the group is verified alone, as before.
- **Hashes.** `git show` refuses a file whose content does not match its name; `git cat-file --batch` does not look. The new code computes the hash itself and leaves such a file to `git show`.
- **ADR-0008.** The same Git command verifies, in UTC, with the same options, so `valid-before` is applied to the committer time as before.
- **The cache.** Its binding to the signers and approvers is unchanged. New: an entry that does not have the form of the record of its own commit is dropped and the commit is checked again. Before, an entry changed by hand to `null` left a record out silently.

`merge_rule.py` and the gate are not changed.

## 3. Measurements

**Machine and method.** AMD Ryzen 5 5600X (6 cores, 12 threads), the container `factory-dev` with Git 2.56.1. The project is made by the tool: 900 records signed with throwaway keys (about 280 runs, two of three merged, 10 grants of sessions). Each round uses a fresh copy. The times are those of the call of the server's adapter, without the start of Python. `main` and this branch take turns in every round; 3 rounds each. Processes are counted in a round of their own.

**Noise.** Other agents ran test suites on the same cores. A wrapper outside the repository waited up to 90 s before each round for 60 % idle processors. In the first table this was often not reached for the portfolio, the overview and the inbox (idle share 0.11 to 0.99); the project rows and the steps ran on a nearly idle machine (0.67 to 1.00).

### Before and after (median, least to most, in seconds)

| Resource | Case | main | this branch | git | ssh-keygen |
| --- | --- | --- | --- | --- | --- |
| portfolio | cold | 23.6 (22.5 to 28.9) | 4.4 (3.7 to 7.5) | 3306 → 68 | 1802 → 1802 |
| portfolio | second request | 0.064 (0.060 to 0.079) | 0.093 (0.060 to 0.126) | 12 → 10 | 0 |
| portfolio | after one new record | 3.41 (2.65 to 3.81) | 0.17 (0.16 to 0.30) | 590 → 19 | 2 → 2 |
| portfolio | warm, new process | 0.095 (0.079 to 0.115) | 0.090 (0.054 to 0.131) | 12 → 10 | 0 |
| overview | cold | 24.0 (18.4 to 24.4) | 4.4 (3.6 to 5.5) | 3307 → 69 | 1802 → 1802 |
| overview | second request | 0.004 | 0.004 | 3 → 3 | 0 |
| overview | after one new record | 3.40 (2.94 to 4.48) | 0.14 (0.14 to 0.25) | 591 → 20 | 2 → 2 |
| overview | warm, new process | 0.011 (0.008 to 0.011) | 0.008 (0.008 to 0.012) | 3 → 3 | 0 |
| inbox | cold | 27.9 (25.9 to 28.6) | 5.4 (4.5 to 6.8) | 3307 → 69 | 1802 → 1802 |
| inbox | second request | 0.005 | 0.004 | 3 → 3 | 0 |
| inbox | after one new record | 3.94 (3.39 to 5.22) | 0.18 (0.17 to 0.20) | 591 → 20 | 2 → 2 |
| inbox | warm, new process | 0.010 | 0.009 | 3 → 3 | 0 |
| one project (idle machine) | cold | 17.9 (17.4 to 18.6) | 3.4 (3.3 to 3.9) | 3307 → 69 | 1802 → 1802 |
| one project | second request | 0.004 | 0.003 | 3 → 3 | 0 |
| one project | after one new record | 2.38 (2.34 to 2.43) | 0.13 (0.13 to 0.14) | 591 → 20 | 2 → 2 |
| one project | warm, new process | 0.008 | 0.008 | 3 → 3 | 0 |

Warm loads and second requests were fast before and did not change beyond the noise; no step aimed at them.

### Each step on its own (overview, each on top of the one before, idle machine)

| State | cold | after one new record | git, cold | git, new record |
| --- | --- | --- | --- | --- |
| main | 17.6 (17.5 to 26.7) | 2.35 (2.31 to 3.26) | 3307 | 591 |
| 1 merge commits | 15.4 (15.3 to 15.6) | 0.15 (0.15 to 0.15) | 2747 | 28 |
| 2 objects in batches | 12.4 (12.3 to 12.4) | 0.14 (0.14 to 0.15) | 948 | 28 |
| 3 signatures in parallel | 4.1 (4.0 to 4.4) | 0.15 (0.14 to 0.16) | 77 | 28 |
| 4 smaller costs | 3.4 (3.3 to 3.7) | 0.14 (0.13 to 0.18) | 69 | 20 |

Within step 3, judging while the later signatures are still verified was compared with waiting for all of them first, on a busy machine only: 9.0 s (8.5 to 9.5) against 10.0 s (8.6 to 10.7). The ranges overlap, so that gain is likely, not proven.

### Windows: an estimate

Measured on the host while other containers were busy: one `git --version` after the other takes 26 ms each (20.8 to 75.8); 12 at once take 11 ms per start. The factory itself was not run on Windows. Taking `ssh-keygen` as equally expensive:

| Case | main | this branch |
| --- | --- | --- |
| cold | 5109 starts × 26 ms ≈ 130 s | 69 × 26 ms + 1802 × 11 ms + 3 s of Python ≈ 25 s |
| after one new record | 593 × 26 ms ≈ 15 s | 22 × 26 ms ≈ 0.6 s |

### What is left of the cold load

- **`ssh-keygen`:** Git starts it twice per signature. Fewer starts would mean verifying without `git verify-commit`, which is a change of the means of verification; I did not make it.
- **Parsing:** about 2 ms per record for YAML and 1 ms for the schema, measured on the fixtures under load, so 2 to 3 s for 900 records in one thread.

## 4. Decisions I took

1. **The merge commits are remembered in memory, not on disk.** One process per head is cheap enough for a new process, and a file could be stale or changed by hand.
2. **A base commit that is not a first parent of the default branch** is still compared by Git, with one process for that run.
3. **`_NO_PROGRAMS`** (`core.hooksPath`, `core.fsmonitor=false`) is taken over from P2, commit eaa556e, with the same name and text. All calls of `records_branch.py`, the batches included, go through `_git`, which carries it; a test checks this.
4. **The tool is part of the repository**, with one small test, so the numbers can be repeated.

## 5. Questions for the owner

**May the core parse records with the C parser of PyYAML (`CSafeLoader`)?** It is in the installed package. On the fixtures it took 0.46 ms per file instead of 1.96 ms, which could save about 1.3 s of a cold load.

- (a) Keep the parser written in Python. My recommendation: the aim is met, and the C parser could in rare cases read a text differently from the parser used now.
- (b) Switch the core, after comparing both on all records of the real projects.

## 6. Uncertain or not done

- No measurement on Windows with the real command center. VR-023 could take the first load and the load after one new record.
- The whole history of the default branch is read once per head. For a very long history this costs more than two calls for a single run.
- In a shallow clone that is deepened while the server runs, a merge could stay unseen until the default branch moves or the server restarts.
- The cache remains a file of the same user. A well-formed forged entry is still believed, as `command-line.md` already says; the merge gate does not use it.
- Two earlier long measurements were thrown away: a leftover process of mine ran beside them. The tables above come from later runs, after I had checked that nothing of mine was left running.

## 7. Files outside the ownership of P7

- `src/factory/application/overview.py`: one line in `inbox`, so that a call without `known` also asks Git once (P4 owns the file).
- `src/factory/application/views.py`: `default_head`, besides `merge_commit`.
- `src/factory/README.md`: the name of the new module.

## 8. Checks

All in the container (Python 3.12).

| Check | Result |
| --- | --- |
| Whole unit suite (`python -m pytest -q -n 6`) | 2325 passed, 15 skipped; `main`: 2262 passed, 15 skipped (number from the brief) |
| New tests | 63: 58 in `test_records_facts.py`, 4 in `test_merge_commits.py`, 1 in `test_measure_load.py` |
| Existing tests | no test file changed |
| `actionlint` (both workflow folders) | exit 0 |
| `tools/make_gate_script.py --check`, `tools/check_packages.py` | ok, exit 0 |
| `tools/check_protected_files.py origin/main HEAD` | no finding, exit 0 |

The new tests read each case twice, with the answers gathered and with nothing gathered, and compare the records, or the refused commit and its reason: 17 kinds of bad commit, each with and without another bad commit after it, a retired key at and one second past its limit, and tampered objects. The cache is tested with changed entries, a file Windows holds (`PermissionError`) and three processes at once. The rewritten branch and the changed signers were already covered by `test_records_cache_reads.py` and `test_local_cache.py`.

## 9. Diff size

1,043 lines added and 75 deleted without this report: about 335 added in `src`, 490 in tests and 215 in the tool. It is over 400 lines because the comparison with the serial check needs many cases and the benchmark is a tool of its own.

## 10. After the merge of P9

- Whole unit suite: `2747 passed, 15 skipped`. `make_gate_script.py --check` and `check_packages.py`: ok.
- Processes for 900 records, overview and one project: cold 70 `git` and 1802 `ssh-keygen`, after one new record 20 and 2. The saving is kept.
- Times on a machine fully loaded by other test suites (load 11 to 15 on 12 processors), 3 rounds, median: overview cold 6.8 s, after one new record 0.28 s; one project cold 7.1 s, after one new record 0.24 s. They are not comparable with section 3, which was measured on an idle machine. Whether the merged packages cost time of their own is open until this is measured again on an idle machine.

## 11. Measured again on an idle machine, with all packages

Load below 1.2 on 12 processors, 900 records, 3 rounds in turn, median in seconds. "All" is the state with P1 to P10 and P12.

| Resource | Case | main | P7 alone | all | git, main → all |
| --- | --- | --- | --- | --- | --- |
| overview | cold | 17.58 | 3.33 | 3.35 | 3307 → 70 |
| overview | after one new record | 2.33 | 0.13 | 0.13 | 591 → 20 |
| overview | warm, new process | 0.008 | 0.008 | 0.010 | 3 → 3 |
| one project | cold | 17.55 | 3.34 | 3.34 | 3307 → 70 |
| one project | after one new record | 2.35 | 0.13 | 0.13 | 591 → 20 |
| one project | warm, new process | 0.008 | 0.007 | 0.009 | 3 → 3 |

This answers the open point of section 10: the other packages cost no load time; the longer times there came from the busy machine.

## 12. A false alarm "set back or replaced", found by CI

CI failed once here and once in P5 (#163) with "the branch does not descend from the last checked head". Nothing was set back: a record was written between the two looks of a reader, first at the branch, then at the head checked last. `main` has the same order. The fix of P5 is taken over unchanged: `read_records` reads the stored head first, and looks again up to four times within 0.23 s before it refuses. A branch that was really set back is refused as before. Two tests in `test_records_branch.py` fail on the old code and pass on the new.
