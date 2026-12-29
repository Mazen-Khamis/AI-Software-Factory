# `merge_rule.py` finds its programs itself (issue #184, question 8 of the night run)

Branch `wp/gate-own-lookup`, on `wp/rc-023-approvals-stand` (fbc25b7), which lies on `wp/c2-stop-records` (#199). Sources: the owner's answer to question 8, SR-007, ADR-0008, the report `2026-12-29-d9-windows-lookup`, section 5.

## 1. Read first

1. The gap of #204 is closed for what `merge_rule.py` starts: with an empty entry, `.` or the current folder in `PATH`, a planted `git.exe` no longer runs, tried on Windows 11 with this file and with the shipped gate script.
2. A program that is missing ends the gate with exit code 1, never with a pass.
3. This changes the shipped gate, so it belongs into the same `factory ship` as #199 and RC-023.
4. Nothing needs to be set on Windows. The variable the factory sets for its own process stays.

## 2. What changed

- `merge_rule.py`: `_program`, the rule of `factory.programs.program` as a text of its own, used at its three starts: `git`, `ssh-keygen` and `gh` (`GhCommand`). It still imports nothing of the factory. The gate script is written again from it.
- `test_programs.py` puts the same cases to three lookups: `programs.py`, `merge_rule.py` and the gate script. `merge_rule.py` is no longer on the list of files that may start a program by its bare name.
- `command-line.md`, section 3, `github-and-ci.md`, section 6.2, and the comments in `programs.py` and `factory/__init__.py`.

## 3. Decisions

- **A missing program raises `FileNotFoundError`, not a reason of the rule.** If a missing `ssh-keygen` counted as "the policy does not verify", a rejection signed in a session would be ignored and an approval of the human key could pass. Now the check ends. In the job this is exit code 1 with a traceback whose last line names the program; in the core it is `tool_missing` and exit 3. A missing `gh` stays a refusal with "GitHub could not be asked".
- The gate in GitHub Actions gets `gh` by its full path, which is used as it is; `git` and `ssh-keygen` come from the absolute `PATH` of the runner.

## 4. Questions for the owner

None.

## 5. Open or uncertain

- **What `git` itself starts is not covered.** To verify a signature `git` starts `ssh-keygen` by its name from `PATH`. In a process of the factory on Windows the variable keeps the current folder out unless `PATH` names it. This holds for every verification of the factory, not only here.
- The other shipped scripts (`agent_job.py`, `draft_job.py`, `make_result.py`) and two scripts of `tools/` still name `git` without a folder. The shipped ones run on Linux only, where the current folder counts only if `PATH` names it.
- Not run in GitHub Actions. A test starts the shipped script as a process of its own on Linux, as the workflow does.

## 6. Tested

- **Whole unit suite:** `3367 passed, 18 skipped in 598.42s`. It holds the final code of `wp/rc-023-approvals-stand` as well.
- `test_programs.py`: `24 passed, 1 skipped` (the skipped test is for Windows). On the old `merge_rule.py` 8 of its tests fail and 8 more cannot run, because there is no lookup to ask. In 5 of the 8 the planted `git` of the workspace ran; 2 fail only on the wording, because the old gate ended with exit code 1 as well when `git` was nowhere; 1 is the list of files that start a bare name.
- **The gate script on Linux, as a process of its own:** with planted `git`, `gh` and `ssh-keygen` in the workspace and an empty entry and `.` before the real `PATH`, the real `git` answers and nothing planted runs. With `PATH` empty, `.` or without the programs, `approval-gate` and `--owner-verify` both end with exit code 1, and no result file is written.
- **Live on Windows 11** (Python 3.14, Git 2.47, gh 2.105), `whoami.exe` planted as `git.exe`, `ssh-keygen.exe` and `gh.exe` in the current folder, the variable removed; PyYAML is not installed there and was replaced by an empty module, which the lookup does not use:

| `PATH` | `git` by its bare name | `merge_rule.py` | gate script |
| --- | --- | --- | --- |
| as it is | planted ran | real `git`, `ssh-keygen`, `gh` | the same |
| begins with an empty entry | planted ran | real | the same |
| begins with `.` | planted ran | real | the same |
| begins with the folder itself | planted ran | real | the same |
| only an empty entry, `.` and the folder itself | not tried | refused, nothing ran | the same |

- References 6 passed; `actionlint`, `make_gate_script.py --check`, `check_packages.py`, `ai_use_log.py`: exit code 0.

## 7. Size

Source: 33 lines added and 5 removed in `merge_rule.py`, the same in its generated copy, and 3 lines of comment. Tests: 72 added and 11 removed.
