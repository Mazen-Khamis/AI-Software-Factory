# `factory init` on a Fresh Repository: the KeyError of the Acceptance Test (RC-010): Report

8 Dec 2026, written by the coding agent (Claude Code). Branch `wp/a1-init-fresh-fix`, from `origin/main` at `3e88f14` (run 2 of RC-010 merged), two commits: the fix with its tests, and this report. Not pushed: the handover is a bundle (section "Handover"). Nothing was run against GitHub; no key, login or configuration of the owner was used.

## What the human should read first

1. **The error is reproduced and fixed.** A clone with only README.md and a remote, no file of the factory, the fake of GitHub as an empty unprotected repository, `factory init --dry-run` without `--agent`: before the fix exit 3 with `the command ended with an error it does not know: KeyError: '.factory/allowed_signers'`; after it, the plan with the frame and the list of signers BLOCKED ("name the adapter of the project with --agent"; "made together with .factory/frame.yaml: …"), every other file "to do", exit 1 (a blocked plan), nothing written.
2. **The cause was in the planner, as suspected, but not quite where.** `wanted_files` makes the frame and the list of signers in one call of `project_files`. It did so only when neither had a reason not to be made. Without `--agent` the frame had a reason, the list of signers had none, so its step was open ("write .factory/allowed_signers") and the plan looked its content up in the dictionary of contents, where it was not. The mirror case, `--agent` given and a key file missing, would have crashed on `.factory/frame.yaml`. Now a file that cannot be made because its twin cannot says so and is blocked with it.
3. **A second assumption fell with the same test:** GitHub answers 404 for the rules of a branch that does not exist (`factory-records` before `init` creates it) and for the runs of a workflow that is not in the repository. `GhCli` turned both into "unavailable", which blocks the item, while a missing protection rule was already read as None. Both are read as "nothing there" now, so an empty repository plans "to do".
4. **Why the tests of run 1 and run 2 did not catch it:** section "Why the tests missed it".
5. **Acceptance:** repeat the owner's step in the fresh test repository: `factory init --dry-run` without and with `--agent claude-code`, then `factory init --agent claude-code`. The expected plan is in section "What was built".

## What was built

| Commit | What |
| --- | --- |
| `897d284` | `project_init.wanted_files`: the twin file gets the reason of the other; `verification.GhCli.branch_rules` and `workflow_run_count`: a 404 is `[]` and `0`; six tests (section "Tests") |
| the second commit | this report, the row in `reports/README.md`, the row 81 of `docs/ai-use-log.md` |

The expected plan on an empty repository, `factory init --dry-run --agent claude-code`:

| Step | State | Observed |
| --- | --- | --- |
| `repository`, `remote`, `default-branch` | ok | |
| `file …` (eleven files) | to do | missing |
| `commit` | ok | nothing to commit yet |
| `records-branch` | waiting | none; after the list of signers is on main |
| `github protection main` | waiting | main has no protection rule; waits: 8 shipped files are not on main yet |
| `github ruleset factory-records`, `workflow permissions`, `fork approval`, `allowed actions`, `secret scanning`, `event policy` | to do | what the defaults of a new repository are |
| `github signing key` | ok | if the human key is a signing key of the account; otherwise owner |

Result SETUP INCOMPLETE, exit 0. Without `--agent`: the frame and the list of signers BLOCKED, result BLOCKED, exit 1, Next: `file .factory/frame.yaml: name the adapter of the project with --agent`.

## Why the tests missed it

- **Every dry-run test of a fresh clone passed `--agent test`.** Run 1 added `tests/unit/test_init.py` with the fixture `fresh` (`helpers.init_clone.Fresh`: a clone with one commit on `main`, a bare origin, two throwaway keys in the environment, the fake of GitHub). All of its calls were `fresh.factory("init", "--dry-run", "--agent", "test")` or `("init", "--agent", "test")`; run 2 kept the habit in `test_init_github.py`. With `--agent` and both keys, `wanted_files` always made both files, and the branch "one twin has a reason, the other has none" was never taken.
- **The one dry run without `--agent` ran on trusscalc** (`test_a_repository_set_up_as_trusscalc_gives_no_planned_change_and_is_ready`, fixture `CliProject`), where every file is on `main`: no step is open, no content is looked up.
- **The pure test of the reasons** (`test_frame_and_signers_need_the_adapter_and_both_public_keys…`) used `Inputs()` with nothing given: both files had a reason, so both were blocked and the dictionary was never indexed. No test gave exactly one of the two inputs.
- **The fake of GitHub never answered 404.** For a missing rule it returned None, for missing rules an empty list, for a workflow without runs a count of 0; the translation of a 404 lives in `GhCli`, which the tests of `init` replaced with the fake. `test_gh_arguments.py` checks every argument `GhCli` passes to `gh` but answers each call with success. So the two 404s of an empty repository were never seen by a test.

## Tests

| Test | What it proves |
| --- | --- |
| `test_every_file_of_the_factory_has_a_content_or_a_reason_whatever_input_is_missing` (three cases: no `--agent`, no human key, no recording key) | the invariant of `wanted_files` the plan relies on; failed before the fix |
| `test_a_dry_run_without_agent_on_a_fresh_clone_blocks_the_frame_and_the_list_of_signers_and_does_not_crash` | the owner's command on the owner's repository; failed before the fix with the owner's error |
| `test_the_whole_plan_and_the_local_steps_on_an_empty_repository_with_the_fake` | the plan in JSON, then the files and the signed commit, with the fake as an empty repository |
| `test_the_whole_plan_and_the_local_steps_on_an_empty_repository_as_github_answers_for_one` | the real `GhCli` over a stand-in for `gh` (`GitHubOfAnEmptyRepository`) that answers 404 for the rule of `main`, the rules of `factory-records` and the runs of the two workflows; every call of `gh api` is a GET; failed before the fix with the ruleset BLOCKED as "unavailable" |

Before the fix, run on the tree with the tests only: `KeyError: '.factory/allowed_signers'` in the owner's test, `REFUSED (init_blocked): 1 steps are blocked: github ruleset factory-records` in the 404 test, `assert False` in the three invariant cases.

## Decisions

1. **The twin gets a reason, not a content.** The frame could be made without the keys and the list of signers without the adapter, but `project_files` makes and validates both together, and splitting it for this would change a function the setup guide and the fakes use. The reason names the twin, so the owner sees one cause.
2. **A 404 is "nothing there" only for the three reads where GitHub means that:** the rule of a branch, the rules of a branch, the runs of a workflow. Every other 404 (a repository, a user, a policy) stays an error.
3. **The stand-in for `gh` is in the test, not in the fake of GitHub.** The fake stands below `GhCli`; the 404s are `GhCli`'s to translate, so the test puts the real `GhCli` back and answers `subprocess.run` for `gh` only, passing every other program (git) through.
4. **A blocked dry run exits 1,** as every blocked plan did since run 1; the test asserts that and the Next line.

## Checks

| Check | Real output |
| --- | --- |
| whole suite, commit 1 | `1567 passed, 15 skipped in 891.20s (0:14:51)`, exit 0 (the tree before the decorator tidy; `test_init_github.py` ran again after it: `58 passed` together with the two document tests) |
| `test_references.py`, `test_protected_files.py` on the documents of commit 2 | `58 passed in 22.11s` (with `test_init_github.py`), exit 0 |
| `actionlint …` | no output, exit 0 (no workflow changed) |
| `tools/check_protected_files.py origin/main HEAD` | `protected-files: no finding.`, exit 0 |
| `tools/make_gate_script.py --check`, `tools/check_packages.py` | `ok`, `ok` |
| delete pass | done; a decorator written as a reassignment replaced by the decorator |

## Diff size

Commit 1: 4 files, about 150 lines added and 3 removed; 13 of them in `src/`, the rest tests.

## Handover

The branch is `wp/a1-init-fresh-fix`, from `origin/main` (`3e88f14`). The bundle `C:\factory-handover\wp-a1-init-fresh-fix.bundle` holds the two commits. In the owner's own clone:

```
git fetch C:\factory-handover\wp-a1-init-fresh-fix.bundle wp/a1-init-fresh-fix:wp/a1-init-fresh-fix
git switch wp/a1-init-fresh-fix
git push -u origin wp/a1-init-fresh-fix
```

Then a pull request from `wp/a1-init-fresh-fix` to `main`, with this report as its description.
