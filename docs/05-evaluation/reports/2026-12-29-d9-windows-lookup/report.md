# Programs are found on PATH, never in the current folder (issue #184)

Branch `wp/d9-windows-lookup`, base `main` at a049a41. Fixes #184.

## 1. Read first

1. The defect was real and wider than `git` and `gh`: a planted `ssh-add.exe` ran too, and a planted `gitleaks.exe` in the current folder made the secret scan of a package answer "nothing found".
2. Every start in the factory now names an absolute path from `PATH` (`src/factory/programs.py`).
3. `merge_rule.py` is shipped and was not changed. A variable of Windows that the factory now sets for its own process covers it, tried live, with **one gap**: an empty entry, `.` or the current folder itself in `PATH` (section 5).
4. Claude Code sets that same variable for the programs it starts. A trial of this defect from an agent's session hides it unless the variable is removed first.
5. In a command prompt that did not run `factory-env.bat`, `factory` or `git` typed by hand is still looked for in the current folder first. That is `cmd`, not the factory (question 2).

## 2. What changed

- `programs.py`: `program("git")` gives the absolute path. Empty and relative entries of `PATH`, and any entry that is the current folder (compared as a folder, not as text), do not count. None found: `FileNotFoundError`, which the commands already answer with `tool_missing` and exit 3; nothing is started.
- One word at every start of `git`, `gh`, `ssh-keygen`, `ssh-add` and `gitleaks` in `src/factory`, and in three scripts of `tools/owner`.
- `factory/__init__.py` sets `NoDefaultCurrentDirectoryInExePath=1`, for `merge_rule.py` and for what the started programs start. `tools/owner/common.py` and `tools/check_protected_files.py` set it themselves: they start `git` without the package. `factory-env.bat` sets it for the window, and clears it when it refuses.
- `command-line.md`, section 3: one entry, marked not reviewed.

## 3. Decisions

- **Only `.exe`, not all of `PATHEXT`.** A start without a shell adds only `.exe`, so nothing that worked is lost. A `.cmd` or `.bat` would run through `cmd.exe`, which reads arguments such as a title or a branch name by its own rules. Whoever names `gh.cmd`, or gives a path with `--gh` or `FACTORY_GH`, gets it.
- **"Once" means once for each value of `PATH`.** A later change of the current folder changes nothing; a changed `PATH` is searched again; a failure is not remembered. The memory is `functools.lru_cache`, which is safe between threads: two at once may both search and find the same.
- The same rule holds on Linux, so the tests there run the code of Windows except for the ending `.exe`.

## 4. Questions for the owner

1. At the next shipping (ADR-0008), should `merge_rule.py` find its programs itself? It must stay one file without imports of the factory, so: a function of about ten lines like `programs.program` in it, used in `_git`, for `ssh-keygen` and in `GhCommand`; then `make_gate_script.py`. In a project it runs on Linux, where the defect does not exist, so this alone needs no shipping.
2. Set `NoDefaultCurrentDirectoryInExePath=1` as a variable of your Windows user? It would cover `factory` and `git` typed in any command prompt. A script of the current folder then needs `.\` before its name.

## 5. Open

- `merge_rule.py` with a `PATH` that itself names the current folder: seen live, the planted `git.exe` runs. The same holds for `tools/owner/common.py` (`checkout_problem`) and `tools/check_protected_files.py`.
- A folder below the current one that stands in `PATH` with its full path counts, as the user put it there (an activated `.venv` of a project, for example).
- Windows searches the folder of `python.exe` and the system folders before `PATH` for a bare name. This now concerns `merge_rule.py` and the two scripts only. On this host a normal user cannot write into the folder of Python; who can, controls Python already.
- `tools/measure_load.py` keeps bare names: it counts programs through `PATH`, for a POSIX shell only. `netstat` already had its full path. `ssh`, `docker`, `claude`, `cmd`, `powershell` and `taskkill` are started nowhere by the factory itself.
- What `git` starts: a planted `ssh-keygen.exe` (sign, verify), `ssh.exe`, `sh.exe` and, through an alias with `!`, `gh.exe` in the repository were not run, with and without the variable. The credential helper `!gh …` takes the same way through `sh`; it was configured, but the server of the trial never asked for a login, so it is not proven by itself.
- Tests that replace `subprocess.run` for `gh` now need a `gh` on `PATH`, as the devcontainer has it.

## 6. What was tested

- Whole unit suite in the container (Linux): `3093 passed, 18 skipped in 492.47s`. The Windows-only tests are among the skipped.
- `test_programs.py`: the planted program with six forms of the current folder in `PATH`; none on `PATH`; a changed `PATH` and a changed folder; a batch file; the variable in a fresh process; and a search of all sources for a start by bare name. That search finds 53 such starts in 30 files of a049a41, and now only the four files it names with their reason.
- pytest is not installed for Python on the Windows host. The body of the Windows-only test in `test_programs.py` was run there as a script and holds; the tests of `factory-env.bat` were not run there.
- Live on Windows 11 (Python 3.12, Git 2.47, gh 2.105), from a repository with planted programs that only write their name into a log, the variable removed first:

| Start | a049a41 | this branch | this branch, `PATH` begins with an empty entry and `.` |
| --- | --- | --- | --- |
| `gh` (`GhCli`, also in a job with a limit) | planted ran | gh 2.105.0 | gh 2.105.0 |
| `git` (`ControlledGit`) | planted ran | the real one | the real one |
| `gitleaks` (secret scan) | planted ran, "nothing found" | refused: not installed | refused: not installed |
| `ssh-add` | planted ran | the real one | the real one |
| `git` of `merge_rule.py` | planted ran | the real one | **planted ran** |
| `factory-env.bat`, then `git` typed | planted ran, 4 times | none | not tried |

With only the current folder in `PATH`, every start except the one of `merge_rule.py` was refused and nothing ran.

- The variable must be in the starting process; given only in `env=` of the start it has no effect. The folder in `cwd=` of a start does not matter, the current folder of the factory does.
- Checks: references 6 passed; `actionlint` 0; `make_gate_script.py --check` ok; `check_packages.py` ok; `ai_use_log.py` 0; `check_protected_files.py origin/main HEAD` 0.

## 7. Size

Code 137 lines added and 51 removed in 34 files, nearly all of it one word or one import; tests 137 added and 5 removed; documents about 70 added.
