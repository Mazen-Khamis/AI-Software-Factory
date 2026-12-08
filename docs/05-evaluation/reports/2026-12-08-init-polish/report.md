# `factory init`, the Findings of the Acceptance (RC-010, VR-016): Report

8 Dec 2026, written by the coding agent (Claude Code). Branch `wp/a1-init-polish`, from `origin/main` at `3e88f14`, six commits: the fix of `wp/a1-init-fresh-fix` carried over (section "Decisions", 1), one commit per finding of VR-016, and this report. Not pushed: the handover is a bundle (section "Handover"). The owner was away; every decision the brief did not take is the agent's and open. Nothing was run against GitHub; no key, login or configuration of the owner was used.

## What the human should read first

1. **The four findings are fixed, one commit each.** The help of `init` describes the whole command (1); the step `commit` is "waiting" until the files exist and "to do" until they are in a signed commit (2); the step `check` is "waiting" until it ran, never ok with "not run" (3); the last step of the plan sets `gpg.format ssh` and `user.signingkey` to the path of the `.pub` file of the human key after a confirmation, when nothing of it is set (4).
2. **The branch carries the fix of the fresh repository** (`wp/a1-init-fresh-fix`, commit `897d284`, here `4764f62`) as its first commit, because the tests the brief asks for, the fresh repository without `--agent` and with 404 answers, need it. The patch is the same; whichever branch merges first, the other applies on top without a conflict.
3. **A setting that is set stays, whatever it is.** When `gpg.format` or `user.signingkey` is set in the clone, `init` sets nothing and shows both as configured, even when one of the two is missing: it completes no half configuration (section "Decisions", 3). The fixture of the project tests was given the owner's configuration, so trusscalc's plan stays "no change, READY".
4. **The fresh repository, with the fake and over the real `GhCli` with 404 answers,** now plans: every file "to do", `commit` "waiting", `records-branch` "waiting", the rule of `main` "waiting", the other items "to do", `signing-config` "to do", `check` "waiting"; without `--agent`, the frame and the list of signers BLOCKED and the rest the same.
5. **Open question:** `user.signingkey` as the path of a `.pub` file (section "Open questions", 1).

## What was built

| Commit | Finding | What |
| --- | --- | --- |
| `4764f62` | – | the fix of `wp/a1-init-fresh-fix`, carried over |
| `f905118` | 1 | the help of `init` in `cli/app.py`; a test reads `factory init --help` and finds the signed commit, the records branch, the settings through the `gh` login, "read back", "never lowered", and neither "local part" nor "never changed" |
| `c12d654` | 2 | `_commit_step`: ok when every file of the factory is on `main` or committed on the owner branch (also in its open pull request); "to do" when a file is in the tree and not on `main`; "waiting" with its work otherwise |
| `ecd5cd0` | 3 | `_check_step`: "not run: N steps are open, waiting or blocked" is `waiting`; the result stays SETUP INCOMPLETE |
| `ddfb5d8` | 4 | the step `signing-config` (kind clone, last in the plan), `Clone.gpg_format` and `Clone.signing_key` read with `git config --local --get`, `Inputs.human_key` (the configured path), `project_publish.configure_signing` (two `git config --local`), the step performed by `init_run` after a confirmation |
| the last commit | – | this report, the row in `reports/README.md`, the row 82 of `docs/ai-use-log.md` |

## Decisions

1. **The fix of the fresh repository is on this branch.** The brief asks for tests of the fresh repository without `--agent` and with 404 answers; before that fix both end in an error. Cherry-picked unchanged (`git cherry-pick 897d284`); the report and the log row of that package were not copied.
2. **The step `commit` says "waiting", not "to do", while nothing exists**, because `init` cannot perform it yet: the files come first. The brief allows either. The step keeps its work text so the owner sees what follows.
3. **A half configuration is the owner's.** `gpg.format openpgp` with no `user.signingkey`, or a key with no format: `init` sets nothing and shows both as they are. Completing one half with the other's value could make a wrong pair (an SSH key under `openpgp`), and the brief forbids changing what is set.
4. **The signing step is the last step of the plan,** after the items of GitHub and before the check: it is for the owner's future commits, not for `init`'s own commit, which passes the key on its command line as before. Placing it last also keeps the order of the confirmations of every earlier test; only the runs that reach READY see one more question.
5. **The path written is `<human key>.pub`, absolute,** derived from the configured path of the human key; the file itself is never opened by `init` (`_public_key` reads it for the list of signers, as before). Without a configured key or without the `.pub` file the step is BLOCKED with the same reason the list of signers gives.
6. **The project fixture signs like the owner's clone.** `RecordsProject` sets `gpg.format ssh` and `user.signingkey` in its clone, as the owner's trusscalc clone has them, so the tests of a project that is set up completely plan no change. The owner can confirm with `factory init --dry-run` on trusscalc: `signing-config` must read ok.
7. **The `.pub` path is taken from the configuration when the step runs,** not parsed back from the step text, so a path with a space cannot be cut.

## Tests

| Finding | Test |
| --- | --- |
| 1 | `test_the_help_of_init_describes_the_whole_command_not_the_local_part` |
| 2 | `test_the_commit_step_waits_while_no_file_of_the_factory_exists_and_is_ok_only_with_every_file_on_main` (pure); the dry run of a fresh clone, the owner's command without `--agent`, the empty repository with the fake and over the real `GhCli` with 404 answers assert `commit` "waiting" |
| 3 | `test_the_check_step_is_never_ok_unless_the_check_ran` (pure); the same four tests assert `check` "waiting" |
| 4 | `test_the_signing_configuration_of_the_clone_is_set_only_when_nothing_of_it_is_set` (pure: unset, half set, set, no key); `test_a_signing_configuration_that_exists_stays_and_a_declined_one_is_not_set` (openpgp stays; declined sets nothing; confirmed sets both, the value is the `.pub` path); the fresh repository to READY and the resume test (thirteen confirmations) include the step; the fresh clone without `--agent` and the 404 case assert "to do" and no configuration written by the dry run |

## Open questions

1. **`user.signingkey` as the path of a `.pub` file.** With `gpg.format ssh`, Git hands the value to `ssh-keygen -Y sign -f`; for a public key file `ssh-keygen` signs with the matching private key from the ssh-agent, not from the file next to it. The brief asked for the public half, so that is what is written; if the owner signs without an agent, the value would have to be the path of the private key (which `init` would then only name, still not read). The owner's own `gpg.format`/`user.signingkey` in trusscalc shows which form works on their machine.
2. **Exit code of a blocked dry run** on a fresh clone without `--agent` is 1 (BLOCKED), as every blocked plan; the test of the fresh fix asserts it. Say if a dry run that only lacks `--agent` should rather end with 0.
3. **The states.** "waiting" now covers four different things: a step that waits for another step (`commit`, `records-branch`, `check`), a step that waits for the owner on GitHub (`publish`), a step that waits for a workflow run (the rule of `main`). The diagnosis says which; a finer word was not introduced here.

## Checks

All in a container of the agent's own (image `factory-agent-doctor:wp`), `tests/unit` on the tree of each commit; `check_protected_files.py` on Windows with the Python of the agent's user. Nothing installed on the machine of the human.

| Check | Real output |
| --- | --- |
| whole suite, commit 1 (help) | `1568 passed, 15 skipped in 890.20s (0:14:50)`, exit 0 |
| whole suite, commit 2 (commit step) | `1569 passed, 15 skipped in 875.06s (0:14:35)`, exit 0 |
| whole suite, commit 3 (check step) | `1570 passed, 15 skipped in 872.42s (0:14:32)`, exit 0 |
| whole suite, commit 4 (signing configuration) | `1573 passed, 15 skipped in 882.66s (0:14:42)`, exit 0; after it decision 7 changed three lines of `init_run.py`, and `test_init.py`, `test_init_github.py` ran again: `66 passed` |
| the documents of the last commit (`test_references.py`, `test_protected_files.py`) | `28 passed in 2.50s`, exit 0 |
| `actionlint …` | no output, exit 0, before every commit (no workflow changed) |
| `tools/check_protected_files.py origin/main HEAD` | `protected-files: no finding.`, exit 0, before every commit |
| `tools/make_gate_script.py --check`, `tools/check_packages.py` | `ok`, `ok`, before every commit |
| delete pass | done per commit; the `.pub` path no longer parsed from the step text |

## Diff size

The four commits of the findings: about 230 lines added and 30 removed over 10 files; the fix carried over adds 144 more. The largest part is the tests.

## Handover

The branch is `wp/a1-init-polish`, from `origin/main` (`3e88f14`). The bundle `C:\factory-handover\wp-a1-init-polish.bundle` holds the six commits. In the owner's own clone:

```
git fetch C:\factory-handover\wp-a1-init-polish.bundle wp/a1-init-polish:wp/a1-init-polish
git switch wp/a1-init-polish
git push -u origin wp/a1-init-polish
```

Then a pull request from `wp/a1-init-polish` to `main`, with this report as its description. If `wp/a1-init-fresh-fix` is merged first, the first commit of this branch is already on `main` and the merge takes the rest.
