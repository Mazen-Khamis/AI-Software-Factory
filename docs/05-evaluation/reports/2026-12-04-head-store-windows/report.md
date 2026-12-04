# Stored head of the records on Windows: Report

4 Dec 2026 (first written here as 5 Dec 2026, corrected on 4 Dec 2026), written by the coding agent (Claude Code). Branch `wp/fix-head-store-windows`, made from `origin/main` at `1f7b8e3`. Not pushed. No new requirement; the change serves ADR-0006, point 4, and FR-148.

## What the human should read first

1. **The defect is reproduced on Windows and gone with the fix.** A script of mine, outside the repository, let 8 threads store and read one file 3,200 times on Windows 11. The way of before (a temporary file per thread, no lock, one try) failed 2,710 times with `[WinError 5]`; the new functions failed 0 times and left no temporary file.
2. **A head that cannot be stored is no longer "records invalid".** A reading command answers and writes one line `Warning: the last checked head could not be stored in …`. A command that writes a record is refused with `write_refused` before anything is written.
3. **The rollback check is as strict as before.** The head stored before stays in place and the next read compares with it; a test sets the branch back after a failed store and the read is refused. A stored head that cannot be read is still a refused read, after five tries.
4. **The warning is not visible in the command center.** `factory serve` asks the core with `--json`; the warning goes to standard error there, which the server drops. The answer itself is complete. Showing it would need a field in the contract, which is a change request.
5. **One thing more than asked:** the read of a state file is tried again like the move. On Windows a reader of another process was refused 6 times in 3,200 while the file was being replaced.

## What was built

- `src/factory/local_cache.py`: `lock_of` (one lock per file and process), `read_text` and `write_in_one_step`. A read or a move refused with `PermissionError` is tried five times, with waits of 20, 40, 70 and 100 ms. The temporary file is named by process and thread and is removed in every case. `load` and `store` use them.
- `src/factory/records_branch.py`: the stored head is read and written through these functions. `read_records` stores the head after all checks have passed and outside the block that turns an error into `RecordsInvalid`; a failed store sets `head_not_stored`. `write_record` refuses with `WriteRefused` when it is set. A store that fails after a record was written raises `HeadNotStored`, an `OSError`, which ends the command as an unexpected error, as before.
- `src/factory/cli/commands.py`: `Session.read` writes the warning.

To try it on Windows: `factory serve`, open the command center and reload a few times; no screen should say "the records branch is not valid".

## Decisions I took

1. **Which command "reads" is decided by what it does, not by a list.** Every read answers; only `write_record` refuses. So a command that reads and then writes warns first and is then refused.
2. **The refusal of a write is `WriteRefused`,** shown as `write_refused`, not a new error code. The text of the next step there speaks of the key and the record and fits only loosely.
3. **The warning is a line for the person,** not a field of the JSON answer, because a field would change the schemas of the command line and the contract.
4. **The old test with two readers held at the moment of the move is replaced.** With a lock the two can no longer be at that point together; the new test lets 8 threads read 24 times.
5. **The retries also apply on Linux,** where a file without permission now costs 0.23 s before the same result.

## What is uncertain or not done

- **The unit tests simulate the refusal** by replacing `os.replace` and `Path.read_text`. The real behaviour of Windows was seen only with my script, on one machine, on the functions of `local_cache.py`, not through `factory serve`.
- **Two processes are not serialised,** only the threads of one. Two `factory` processes at once rely on the five tries.
- **Not changed:** a reader that checked an older head can still store it after a reader that checked a newer one. Both heads were checked; the reference point can be one commit older for a moment. It was so before.
- **`push`** reads the branch and does not look at `head_not_stored`; it writes no record.

## Checks

In a container of my own; the whole suite in three parts, one after the other, as on 4 Dec 2026. The numbers were filled in after the run; nothing else changed after it.

| Check | Result |
| --- | --- |
| Part 1: `tests/unit/test_[a-l]*.py` | 561 passed, 6 skipped |
| Part 2: `tests/unit/test_[m-r]*.py` | 530 passed, 8 skipped |
| Part 3: `tests/unit/test_[s-z]*.py`, `tests/conformance`, `tests/security`, `tests/integration` | 274 passed, 1 skipped, 42 deselected |
| Whole unit suite, sum | 1365 passed, 15 skipped, 42 deselected; the suite collects 1380 |
| actionlint on the four workflows | exit 0 |
| `tools/make_gate_script.py --check`, `tools/check_packages.py` | ok, ok |
| `tools/check_protected_files.py origin/main HEAD` | protected-files: no finding |
| On Windows, outside the repository: 3,200 stores and reads by 8 threads | before: 2,710 and 2,808 errors in two runs; after: 0 errors, no temporary file left |

## Size

Against `origin/main`: 8 files changed, 289 insertions(+), 28 deletions(-). Of the added lines about 70 are code, about 125 are tests and about 70 are this report and the other documents. Under the mark of 400 changed lines.

## To push

Branch: `wp/fix-head-store-windows`

```
git -C C:\Mazen\Studium\Master\Projects\AI-Software-Factory-agent push -u origin wp/fix-head-store-windows
```

🤖 Generated with [Claude Code](https://claude.com/claude-code)
