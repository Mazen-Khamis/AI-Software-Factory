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
3. It makes the commit with Git plumbing from the bytes the factory committed, so no branch and no file of the clone moves and line endings cannot change. The checks of `factory shipped` judge the commit as if it were pushed, and the push is rehearsed (`git push --dry-run`).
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

## 5. Questions for the owner

1. **Is a lift sent by a command you start and confirm your own act in the sense of ADR-0008, point 5?** Options: (a) yes, accept ADR-0023; (b) no, only your hand in the browser lifts: the command would then wait while you lift and restore, and a further package changes it before the merge. Recommendation: (a), because the window shrinks to one push and the step that is forgotten is no longer yours to remember.
2. **Shall the command get a requirement?** None exists; none was written. Proposed wording: "The owner must be able to replace the shipped files of a project by one command that carries out the exception of ADR-0008, point 5, and nothing else. It must refuse without a person at the terminal and under the local server, lift the one setting only after the signed commit has passed the checks and the owner has confirmed, set it again in every case, and name the state it left when it stops." Security, stage C.

## 6. Uncertain or not done

- **A process killed while the setting is lifted cannot restore it** (power cut, task manager). The next run finds it; the check before every start and merge refuses work until then.
- Windows behaviour is simulated on Linux: the held file by a `PermissionError`, the line endings by `core.autocrlf=true`, Ctrl+C by a real `SIGINT`. Ctrl+Break and closing the window (`SIGBREAK`) are handled in the code and not tested.
- A ruleset on `main` beside the protection rule would refuse the push also while the setting is lifted; the run then restores and says so. Projects have none (7.1).
- `docs/README.md` and `system-architecture.md` list the decision records and do not name ADR-0023 yet, because another package adds ADR-0024 there. `integration-setup.md`, section 16, still gives the steps by hand; they stay valid. `GLOSSARY.md` and `ARCHITECTURE.md` belong to P8.
- **To add when merged after P6:** `ship` in `SUBCOMMANDS` of `src/factory/center/export.py`. The tuple is on P6's branch, not in this base, and P6's `test_export.py` fails while a subcommand is missing there. The coordinator adds it when the branches are combined.
- `ship.py` is over the 300 lines the rules aim for. It was kept as one file so that the window can be read with what comes before and after it.

## 7. Checks

In the package's own container, on the state of the commit except for the text of this report:

- Whole suite, `python -m pytest -q -n 6`: `2308 passed, 15 skipped in 1080.78s` (baseline on `main`: 2262 passed, 15 skipped). A run before it had one failure, `test_cl07_only_the_four_subcommands…`: a message of `ship.py` said "its passphrase" where the test allows only "the passphrase". The message was corrected, and a test added that everything signed is shown first. The list of signing commands in that test finds functions of one form only and does not see `ship` (nor `init`).
- `tests/unit/test_ship.py`: 38 tests. The simulated remote refuses a push to `main` unless the setting is lifted. Five faults put into `ship.py` on purpose each made tests fail: no lift, no restore after a failed push, a push after Ctrl+C, a restore not read back, interruptions not held back.
- `actionlint` on both workflow folders: exit 0. `make_gate_script.py --check`: ok. `check_packages.py`: ok. `ai_use_log.py`: exit 0.
- `check_protected_files.py origin/main HEAD`: one finding on the first commit, an empty section "Accepted by" in ADR-0023; the section was removed, and the check was run again on the corrected commit: no finding.

## 8. Files outside the package, and size

Smallest hunks in `src/factory/verification.py` (two calls of the interface `GitHub`: the one setting, the scopes of the login), `src/factory/project_publish.py` (push of one commit, moving `main` forward), `cli/commands/__init__.py`, `docs/04-engineering-process/walking-skeleton.md` (one sentence that said no command does this), `tests/helpers/fake_github.py`, `tests/unit/test_gh_arguments.py`, `tests/unit/test_cli.py`.

About 460 lines of code (`ship.py` 404), 460 of tests, 200 of generated schema, 60 of the decision record, and the documents. Over 400, because each kind of failure in the window has its own state, message and test.
