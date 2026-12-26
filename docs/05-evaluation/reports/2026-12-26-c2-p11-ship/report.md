# C.2, package P11: `factory ship`

Branch `wp/c2-p11-ship`, base `main` at 5fb62b1 (v0.4.0). Fixes #153. Sources: ADR-0008, point 5; ADR-0014; github-and-ci.md, 6.2, 7.1, 8.3, 8.4 and 8.6; FR-033, SR-006, SR-023, SR-024, SR-048, SR-055. Written by the coding agent of the package. **The command has never been run against GitHub or a real project, only against throwaway repositories and a simulated GitHub in the container.**

## 1. Read first

1. **The core now holds code that lifts a protection.** `src/factory/application/ship.py`, `_publish` and `_set_again`, about 50 lines: read these first. The lift is sent only after the commit is signed, checked and its push rehearsed, and after your `y`.
2. **Question 1 below decides the merge**: whether you read ADR-0008 as allowing this. If not, do not merge.
3. **The first live run is the test of what is only simulated here**: the two calls to GitHub (`DELETE` and `POST …/protection/enforce_admins`), the push past the lifted rule, and Ctrl+C in a Windows console. Begin with `factory ship --dry-run`, and have the page Settings → Branches open.
4. **ADR-0023 is proposed**, for you to accept, change or reject. Nothing accepted was changed.

## 2. What was built

`factory ship [--dry-run] [--project FOLDER]`, typed by the owner in a terminal of their own.

1. It refuses before anything changes: under `factory serve` (`FACTORY_NO_HUMAN_KEY=1`), without a terminal, from a factory checkout that is not clean on `main` or not the `main` of its `origin`; a clone of the project that is not clean or whose `main` is not the one of `origin` and of the repository on GitHub; an incomplete protection rule; a file another program holds; a key that is not a human key of the project.
2. It shows the head before, the factory commit, each file (changed or new), the five steps, and a warning if a workflow is among the files and the `gh` login lacks the scope `workflow`.
3. It makes the commit with Git plumbing from the bytes the factory committed, so no branch and no file of the clone moves and line endings cannot change. The checks of `factory shipped` judge the commit as if it were pushed, and the push is rehearsed (`git push --dry-run`) under the conditions of the real one.
4. After one confirmation: lift, push, set again, read back. Setting again is tried five times, and also after a failed push, Ctrl+C, Ctrl+Break or an unclear answer to the lift. If it fails, the last lines are the page and the exact command, exit code 4.
5. The check of `factory shipped`, the local `main` moved forward, and the consequence said: the states need a new approval.

A second run goes on from what it finds: not pushed, a new commit; pushed and not checked, the check (after the `git pull` it names, if the local `main` is behind); still lifted, it offers to set it again first.

Reused: `replacement_checks`, `protection_rule_problems`, `default_branch_problems`, the guard, the tree and signature functions of `draft.py`.

## 3. Allowed by the accepted records, and only proposed

- **Allowed, and built:** the five steps as a command the owner starts and confirms. ADR-0008 names who acts and what is done, not the program; SR-048 keeps the lift out of `factory init` only; setting it again without a question is point 5.4 ("again at once"); a file new to the project is among the changed shipped files, as check 5.5 needs it. The table is in ADR-0023.
- **Proposed in ADR-0023:** that this reading is confirmed; that the limits are fixed (no option to skip the confirmation, one project per run, never from the server, a job or a role); that "in stage A only" means "until point 6 is built", as ADR-0020 and ADR-0022 already assume.
- **Not built, because ADR-0008 does not cover it:** removing a file the factory no longer ships; several projects in one run.

## 4. Decisions

- No option names a factory commit: it is the head of the factory checkout, which must be the `main` of `origin`. Another commit could bring files the running core then refuses.
- A missing scope `workflow` is a warning, not a refusal: Git may push with another credential than `gh`. If GitHub refuses the push for it, the next step is the command that adds the scope.
- A setting found lifted is set again after a confirmation, and the run goes on; without a yes, and with `--dry-run`, it is refused.
- The commit carries the principal of the human key as its author, as the owner commit of a draft does. GitHub may show it as unverified; the factory checks the signature itself.

- **Nothing in the window can wait without end** (second commit, after a review finding). The push is ended after 120 seconds whatever the transport, or at Ctrl+C, and each `gh` call of the lift, the restore and the read-back after 30, always with every child process (`bounded_run.py`: a Windows job, `windows_job.py`; the process group elsewhere). Output goes to files, so no child that holds a pipe delays the restore.
- **The push may ask nothing**: no terminal, no askpass program, `GCM_INTERACTIVE=never`, and `BatchMode`, `ConnectTimeout` and `ServerAlive…` added to your own `core.sshCommand` or `GIT_SSH_COMMAND`. A program other than `ssh`, such as plink, gets no options; the limit still holds. **If your SSH key has a passphrase, it must be in the agent**: otherwise the rehearsal refuses, before the lift, and says what to do.
- **No hook and no fsmonitor command of the clone runs**, in the rehearsal, the push and the move of the local `main`, by the call `draft.py` already used. A rehearsal with hooks would test something else than the push. Not covered: a credential helper or `ssh` command that you configured does run, because the push needs it.
- A push that was ended may have arrived: `main` on GitHub is looked at three times. If the commit is there, the run goes on; if not, it says that the commit may still arrive and that the next run finds it.

- **A Windows job instead of `taskkill`** (third commit). `taskkill /T` ended the push but not its `ssh`: Git for Windows starts it through its own `sh`, which breaks the chain of parents. The program is now started suspended, put into a job and then resumed, so no child can be outside; closing the job ends all of them, also when the factory itself dies. Without a job nothing starts, which the rehearsal finds before the lift. The job is closed also after a normal end: a helper that the call left running (a credential daemon, a shared `ssh` connection) ends with it and is started anew by the next call.
- **The clone's own configuration may hold only known, harmless keys** (`clone_configuration`; fourth commit). A list of forbidden keys, as in the third commit, always misses one (`protocol.ext`, `http.curloptResolve`), so the list `PLAIN` in `project_publish.py` says what is allowed: what Git, an editor and `factory init` write. Every other key is refused by its name. `extensions.partialClone` and `remote.*.promisor` are left out, so a partial clone is refused. Your global configuration is not limited. **If the clone of a project sets anything else, such as `core.sshCommand`, `core.hooksPath` or a local Git LFS, move it to your global configuration or remove it before you ship.**
- **`origin` must be one address: the project's repository on GitHub**, by https or ssh. The whole address must match one expression, because `name_from_remote` also accepts an address that only contains `github.com/…`, such as `https://github.com:x@other.host/github.com/owner/name` (corrected by the coordinator after the last full run; `test_ship.py` was run again, the whole suite runs in the CI); an alias of a host from your `ssh` configuration is refused. `GIT_ALLOW_PROTOCOL` keeps Git to https and ssh in every call to `origin`. The tests replace two names of `project_publish.py` for their folders; no option or variable of the command does it.
- The configuration is read again inside `push_commit` and before the local `main` is moved, so no filter of the clone runs there.
- **A filter that only the clone sets is refused** in the check of the working folder (`checkout_problem`, also used by your scripts), and so is an index with a submodule. A filter your own configuration sets alike, such as Git LFS, stays.

## 5. Questions for the owner

1. **Is a lift sent by a command you start and confirm your own act in the sense of ADR-0008, point 5?** Options: (a) yes, accept ADR-0023; (b) no, only your hand in the browser lifts: the command would then wait while you lift and restore, and a further package changes it before the merge. Recommendation: (a), because the window shrinks to one push and the step that is forgotten is no longer yours to remember.
2. **Shall the command get a requirement?** None exists; none was written. Proposed wording: "The owner must be able to replace the shipped files of a project by one command that carries out the exception of ADR-0008, point 5, and nothing else. It must refuse without a person at the terminal and under the local server, lift the one setting only after the signed commit has passed the checks and the owner has confirmed, set it again in every case, and name the state it left when it stops." Security, stage C.

## 6. Uncertain or not done

- **A process killed while the setting is lifted cannot restore it** (power cut, task manager). The next run finds it; the check before every start and merge refuses work until then.
- Windows behaviour is simulated on Linux: the held file by a `PermissionError`, the line endings by `core.autocrlf=true`, Ctrl+C by a real `SIGINT`. Ctrl+Break and closing the window (`SIGBREAK`) are handled in the code and not tested. Ending a hanging push was run live on Windows (section 7).
- **Small finding, not built: Windows looks for `git` and `gh` in the current folder before `PATH`** (`CreateProcess`). A `git.exe` planted in the folder you type in would run. This holds for every command of the factory, not only for `ship`, and needs a package of its own.
- **Accepted as remaining risk:** somebody who can write into your clone or its `.git` while `ship` runs, or who can change your global configuration, already acts as you; and Git's index trusts the file times it recorded.
- `name_from_remote` is used elsewhere without this check of the whole address; not changed here.
- A ruleset on `main` beside the protection rule would refuse the push also while the setting is lifted; the run then restores and says so. Projects have none (7.1).
- `integration-setup.md`, section 16, still gives the steps by hand; they stay valid.
- `ship.py` is over the 300 lines the rules aim for. It was kept as one file so that the window can be read with what comes before and after it.

## 7. Checks

In the package's own container, on the state of the commit except for the text of this report:

- Whole suite, `python -m pytest -q -n 6`: `2308 passed, 15 skipped in 1080.78s` (baseline on `main`: 2262 passed, 15 skipped). A run before it had one failure, `test_cl07_only_the_four_subcommands…`: a message of `ship.py` said "its passphrase" where the test allows only "the passphrase". The message was corrected, and a test added that everything signed is shown first. The list of signing commands in that test finds functions of one form only and does not see `ship` (nor `init`).
- `tests/unit/test_ship.py`: 38 tests in the first commit. The simulated remote refuses a push to `main` unless the setting is lifted. Five faults put into `ship.py` on purpose each made tests fail: no lift, no restore after a failed push, a push after Ctrl+C, a restore not read back, interruptions not held back.
- `actionlint` on both workflow folders: exit 0. `make_gate_script.py --check`: ok. `check_packages.py`: ok. `ai_use_log.py`: exit 0.
- `check_protected_files.py origin/main HEAD`: one finding on the first commit, an empty section "Accepted by" in ADR-0023; the section was removed, and the check was run again on the corrected commit: no finding.

Second commit (the limits of the push), on its state except for the text of this report:

- Whole suite: `2317 passed, 15 skipped in 640.52s`. The run before it had three failures, all from this change: a message with the word "passphrase" in another form than the test allows; the name `SSH_ASKPASS` in the source, which `test_rights.py` forbids (an empty `GIT_ASKPASS` does the same, and the name is gone); and a stand-in for `gh` in `test_init_github.py` that did not see the calls with a limit.
- `test_ship.py`: 9 more, 47 in all. A push held by a hook of the remote is ended with its children and the protection set again; one that had arrived is found on `main`; Ctrl+C ends a hanging push; programs planted in the clone do not run; credentials that must be asked for, and `ssh`, fail in the rehearsal, before the lift; a hanging `gh` ends with its children. Eight faults put in on purpose each made a test fail.
- `make_gate_script.py --check`, `check_packages.py`, `ai_use_log.py`, `actionlint`: exit 0. `check_protected_files.py origin/main HEAD`: no finding.

Third commit, on its state except for the text of this report:

- Whole suite: `2347 passed, 16 skipped in 505.53s`. After it only the two filter tests were made stricter (a mutation had shown that one of them passed without the change it tests), and `test_ship.py` and `test_owner_tools.py` were run again: 149 passed, 9 skipped.
- `test_ship.py` and `test_owner_tools.py`: each key that is refused, included files, the worktree, a password inside a key, what `init` and `gh` write, a filter that would hide a change, no tag pushed, the order of the calls to Windows and each of their failures (simulated on Linux). One test with a real job is skipped outside Windows.
- **Run live on the Windows host** with a throwaway repository and a hanging SSH program, no network: nothing was left running after the rehearsal at its limit, the push at its limit (8.1 s with a limit of 8), an interruption, a tree of two Python programs, a helper left by a program that ended normally, a child that asked to leave the job, and the death of the calling process. A quick program gave its output and exit code. The filter check was run there too. **Not run on Windows:** the whole command `factory ship`, and pytest.
- `make_gate_script.py --check`, `check_packages.py`, `ai_use_log.py`, `actionlint`: exit 0. `check_protected_files.py origin/main HEAD`: no finding.

Fourth commit, on its state except for the text of this report:

- Whole suite: `2363 passed, 16 skipped in 628.19s`.
- `test_ship.py` and `test_owner_tools.py`: 21 planted keys, seven addresses that are not the repository, a second address, `ext::` also when the owner's configuration allows it, a filter planted after the rehearsal and one planted during the push, a filter in the check of the working folder, a key that is not UTF-8, a submodule. Eight faults put in on purpose each made a test fail.
- Run live on Windows again: the hanging cases of the third commit, nothing left; a fresh clone made by Git for Windows passes the list; the check of the working folder refuses a planted filter and does not run it.
- `make_gate_script.py --check`, `check_packages.py`, `ai_use_log.py`, `actionlint`: exit 0. `check_protected_files.py origin/main HEAD`: no finding.

## 8. Files outside the package, and size

Smallest hunks in `src/factory/verification.py` (two calls of the interface `GitHub`: the one setting, the scopes of the login; a limit of 30 seconds for the calls of the window, which are also used elsewhere), `src/factory/draft.py` (`git_call`, taken out of `_git` for reuse), `tools/owner/common.py` (it asks no fsmonitor command, writes no index, and refuses a filter of the clone and a submodule; the guard uses it on the clone of the project), `src/factory/project_publish.py` (push of one commit, moving `main` forward, the check of the clone), `src/factory/project_setup.py` (`default_branch_problems` takes variables for its call to the remote), `cli/commands/__init__.py`, `docs/04-engineering-process/walking-skeleton.md` (one sentence that said no command does this), `tests/helpers/fake_github.py`, `tests/unit/test_gh_arguments.py`, `tests/unit/test_init_github.py`, `tests/unit/test_owner_tools.py`, `tests/unit/test_cli.py`.

About 460 lines of code (`ship.py` 404), 460 of tests, 200 of generated schema, 60 of the decision record, and the documents. Over 400, because each kind of failure in the window has its own state, message and test.

## 9. Merged onto the other packages of C.2

`wp/c2-p8-architecture-glossary` and `wp/c2-p12-shell-hints` (P1 to P10 and P12) are merged into this branch. Five files conflicted, each because both sides add a command to a list (`command-line.md`, `envelope.schema.json`, `cli/app.py`, `test_cli.py`, `make_cli_schemas.py`); both sides are kept, and the schemas equal what `make_cli_schemas.py` writes. `ship` is in `SUBCOMMANDS` of `center/export.py`.

- **`ship` and a running server keep apart.** `ship` holds two locks of `application/alone.py`: `ship`, and the one of the runs and plans. While a run or a plan is followed, in a terminal or by the server, `ship` is refused with `at_work` before anything changes; while `ship` works, nothing else follows a run, and `factory pull`, the watcher and the pull after a merge leave the local `main` alone (`main_held`, which the watcher tries again). **A protection that was left lifted is looked at before the second lock**, so a plan that works does not keep you from setting it again. `ship` holds the locks also while it waits for your passphrase and your answer. A run whose agent works on GitHub and that no process follows does not stop `ship`; its pull request is then no longer up to date, as the last lines say. A pull that began a moment before `ship` is not waited for: at worst the local `main` is not moved, and the run names the pull.
- **One way to call Git without programs of the clone.** `draft.git_call` uses `_NO_PROGRAMS` of `records_branch.py`, and `default_branch.py` uses `git_call`; two copies are gone.
- **Every command `ship` shows goes through `shell.py`** and names its shell inside a sentence. The command that restores the protection holds no folder and has one text for cmd and PowerShell. The test of P12 now also finds a `context.command(…)` or `context.git_command(…)` put into a sentence as it is. Run live on Windows with a folder named `my 100% %TEMP% $HOME folder`: the command that opens the configuration of the clone reached that clone in cmd and in PowerShell 5.1, and the restoring command, with a program that prints its arguments in place of `gh`, arrived the same in both. No call to GitHub was made.
- **No note of a stop for `ship` (P9).** A note belongs to a plan or a task and is shown there; `ship` has neither, so it would need a new kind of subject and a place to show it. What an end of `ship` leaves is found by the next run and by the checks before every start and merge.
- ADR-0023 is unchanged and proposed. It and ADR-0024 are named as proposed in `docs/README.md` and `system-architecture.md`; `ARCHITECTURE.md` and `GLOSSARY.md` got one entry each.

Checks on the merged state, except for the text of this report: whole suite `3084 passed, 17 skipped in 468.52s`; page build and `npm test`: 307 passed, `dist` unchanged. The machine ran low on memory during the first try of the smaller checks, so they were run afterwards, one by one, on the same commit: `make_gate_script.py --check` ok, `check_packages.py` ok, `ai_use_log.py` exit 0, `actionlint` on both workflow folders exit 0. `check_protected_files.py`: no finding.
