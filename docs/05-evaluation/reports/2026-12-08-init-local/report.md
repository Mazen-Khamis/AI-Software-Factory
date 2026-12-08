# `factory init`, the Local Part (RC-010, Run 1): Report

8 Dec 2026, written by the coding agent (Claude Code). Branch `wp/a1-init-local`, from `origin/main` at `fceeaa9` (ADR-0014 accepted, RC-010 approved on 7 Dec 2026), five commits, one per item of the owner's brief. Not pushed: the handover is a bundle (section "Handover"). Every decision below that the brief did not take is the agent's and open.

## What the human should read first

1. **The gate held on the second attempt.** The first prompt of the night found ADR-0014 proposed and RC-010 absent on `main` and stopped (gate report in `C:\factory-handover\wp-a1-init-local-gate-report.md`); after the merge of the owner branch the same prompt went through.
2. **Four requirement rows were added with the next free identifiers,** as the owner decided: FR-175 (`factory init`, its steps and its result), FR-176 (`--dry-run`), IR-029 (the GitHub baseline, set by `init` and checked by `doctor`), SR-048 (never lowers a setting, the guard, the confirmation, no private key, no token, BLOCKED over a weaker setup). They stand in `01-functional.md`, `02-interfaces.md` and `05-security.md` with stage A and state active and are covered by no entry of `approvals.md` until the owner adds one. The RC-010 row of `changes.md` says its rows are "added by its work package"; the row itself was not touched.
3. **`factory init --dry-run` and the local part of `factory init` exist.** The plan lists every step of github-and-ci.md 7 and 8 with what was observed, what is desired, the work needed, whether it is blocked, whose authority it needs and a diagnosis. Without `--dry-run`, `init` writes the missing files of the factory after one yes at the terminal, stages exactly them, and lists the commit, the records branch and every GitHub setting as steps of the owner or of the next run. Nothing signs, nothing changes GitHub.
4. **A repository set up as trusscalc is set up gives no planned change and READY** (test `test_a_repository_set_up_as_trusscalc_gives_no_planned_change_and_is_ready`, with the fake of GitHub and the recorded event policy of 27 Nov 2026). The live check on trusscalc is the owner's (RC-010: owner acceptance in `verification.md`). Two checks of 7.1 that `doctor` did not make before are made now (section "Decisions", 9): if trusscalc's rule binds its checks to another source than the app GitHub Actions, or requires a review, `doctor` and `init` will now say so. That is a finding, not a regression of the rule.
5. **Nothing was run against GitHub** beyond fetches of `origin/main` without credentials; no key of the owner was used; tests ran in a container of the agent's own.

## What was built

How to try it, in the clone of a project:

```
factory init --dry-run --agent claude-code
factory init --agent claude-code
factory init --dry-run --json
```

| Commit | Item | Files |
| --- | --- | --- |
| `33a9c7e` | 1. requirements | `docs/02-requirements/01-functional.md` (FR-175, FR-176), `02-interfaces.md` (IR-029), `05-security.md` (SR-048), `coverage.md`, `docs/README.md` (ADR-0014 no longer called proposed) |
| `06534dc` | 2. planner | `src/factory/project_init.py` (new), `src/factory/project_setup.py` (the checks of 8.3 split into read and judgement), `tests/unit/test_init.py` (new) |
| `aca1a8c` | 3. `--dry-run` | `src/factory/cli/commands.py` (`init`), `cli/app.py`, `cli/config.py` (the configuration file never names the project of `init`), `tools/make_cli_schemas.py`, `schemas/cli/init.schema.json` (new), `envelope.schema.json`, `docs/03-architecture/spec/command-line.md`, `tests/unit/test_init.py`, `tests/unit/test_cli.py` |
| `437425e` | 4. `init`, local steps | `src/factory/project_init.py` (`write_missing`), `cli/commands.py` (the confirmation and the writing), `tests/unit/test_init.py` |
| `(the last commit of the branch)` | 5. doctor vs baseline, the report | `src/factory/project_setup.py` (two checks of 7.1), `cli/commands.py` (the line of 8.5), `command-line.md`, `tests/unit/test_project_setup.py`, `tests/unit/test_cli.py`, this report, `reports/README.md`, `docs/ai-use-log.md` |

### The plan

One step is one row: `id`, `kind` (clone, file, key, github, check), `state` (ok, to do, next run, owner, BLOCKED), `observed`, `desired`, `work`, `blocked`, `authority` (none, owner-confirm, owner-github), `diagnosis`. The steps, in the order of the setup:

| Step | Reads | Init does | Owner or next run |
| --- | --- | --- | --- |
| `repository`, `remote`, `default-branch` | Git: the top folder, `remote.origin.url` as configured, `main` here and on `origin` (one `ls-remote`) | nothing | a push of `main` is the owner's; a diverged `main` blocks |
| `file <path>` for the frame, the list of signers, the policy and the eight shipped files | the working tree and `main` | writes a missing file after the confirmation and stages it | a file that exists with other content blocks (a shipped file on `main` with other content: the exception of ADR-0008) |
| `commit` | which files of the factory are in the tree and not on `main` | nothing | the signed commit, with the command |
| `records-branch` | local, on `origin` | nothing | create with the recording key (next run), push, or fetch |
| `github protection main`, `ruleset factory-records`, `workflow permissions`, `secret scanning`, `event policy`, `signing key` | the read-only methods of `GitHub`, judged by the functions of the check of 8.3 | nothing | "next run"; the signing key is the owner's, `init` never adds one (factory-init.md, section 2) |
| `check` | `check_project` (8.3), only when every step above is done | nothing | a problem blocks |

Result: BLOCKED if a step is blocked, SETUP INCOMPLETE if a step has work, READY otherwise. An item GitHub did not answer reads `unavailable` and blocks.

## Decisions

1. **Rows to exactly the text of RC-010.** The four rows quote the change record and split it along the lines the owner's items follow: the command and its result (FR-175), `--dry-run` (FR-176), the baseline (IR-029), the rules that protect (SR-048). Sources name a goal and the chain (rule 2 of the overview); the counts in section 1 of `coverage.md` were not recomputed, as no earlier package did.
2. **The steps compare with `main`, not only with the working tree.** What the factory reads is `main`. A file in the tree and not on `main` is "written, not on main yet" and makes the step `commit` open; a shipped file on `main` with other content blocks, because `init` replaces no file and the shipped files change by the exception of ADR-0008, point 5. The frame, the list of signers and the policy are the owner's once they exist: their content is judged by the check of 8.2 and the policy check, not by `init`.
3. **`init` never fetches, pushes, commits or signs in this run.** The brief says no signing and no GitHub mutation; RC-010 puts the signed commit and the records branch in the owner's hands or in the GitHub part. They are steps of the plan with their exact command, so the owner sees the whole way.
4. **The GitHub baseline is read, never set.** Every item that differs is "next run" (run 2); every item GitHub does not answer blocks. "could not be read" is not "differs": the checks of 8.3 were split into the read and the judgement for this, and `check_project` keeps its behaviour.
5. **The project of `init` is the working directory or `--project`, never the configuration file.** The file names an existing project; a fresh clone is none yet, and `init` must not plan for another folder. A parser default (`project_from_file=False`) tells `config.load`; every other subcommand is unchanged.
6. **One confirmation for all files, at a terminal.** The question names the count and the folder. With `--json` and no terminal `init` stops with exit 3 and writes nothing, like a signing subcommand. No `--yes` (the tests of CL-07 forbid such an option on purpose).
7. **Staging.** `init` stages exactly what it wrote, plus the files of the factory an earlier interrupted run wrote; never anything else. The commit is the owner's.
8. **The records branch step says "next run"** although `create_records_branch` exists: it signs with the recording key, which this run does not do.
9. **Two checks of 7.1 added to `protection_rule_problems`** (item 5): every required check must be bound to the app GitHub Actions (`app_id` 15368, the value the fake has carried since stage A), and `required_approving_review_count` must be 0 (one account can give no review). Both are what RC-010 and section 7.1 say; both are read-only; both are used by `doctor`, by the start and merge checks and by `init` alike. Risk: a live rule of trusscalc that reports its checks without the app would now fail `doctor`; that would be a real difference from 7.1.
10. **One line of 8.5 in `doctor`:** whether the local `main` is the one of `origin`, from `default_branch_problems`, which the start check used already.
11. **The confirm question goes through `Output.note`,** so that with `--json` it lands on standard error and standard output stays one JSON object.

## Doctor against the baseline (item 5)

| Item of github-and-ci.md 7 and 8 | `factory doctor` | `factory init` plan |
| --- | --- | --- |
| 7.1 pull request required, no required review | required a pull request; **the count 0 is checked now** | `github protection main` |
| 7.1 checks `verify-trusted`, `approval-gate` from GitHub Actions | the names; **the binding to the app is checked now** | same |
| 7.1 up to date, administrators included, no force push, no deletion | checked | same |
| 7.2 ruleset: deletions, force pushes, linear history | checked (active rulesets that apply to the branch) | `github ruleset factory-records` |
| 7.2 ruleset without bypass | **gap**: `GET /rules/branches/...` does not report bypass actors; needs `GET /repos/{o}/{r}/rulesets/{id}` | – |
| 7.3 workflow permissions read, no approval by Actions | checked | `github workflow permissions` |
| 7.3 workflows from forks need approval | **gap**: not read (needs `GET …/actions/permissions/fork-pr-contributor-approval`) | – |
| 7.3 allowed actions, pinned to a SHA | **gap**: not read per project (`GET …/actions/permissions/selected-actions`); the pinning of the shipped workflows is tested in the factory | – |
| 7.3 secret scanning, push protection | checked | `github secret scanning` |
| 7.3 event policy | checked | `github event policy` |
| 7.4 restricted project on a paid plan | checked when the frame is `restricted` | in `check` |
| 8.1 the files on `main` | shipped files checked; frame and signers through 8.2 | one step per file |
| 8.1 the records branch | the project is read from it | `records-branch` |
| 8.2 owner and first frame | checked | `github signing key`, the rest in `check` |
| 8.5 local `main` is the remote's | **checked now** | `default-branch` |
| RC-010: the gate workflows have run once before protection is set | **gap**: no read-only method lists the runs of `approval-gate`; `workflow_runs` lists `verify-trusted` for `pull_request_target` only | run 2 |

The gaps were not closed because each needs a new method of the `GitHub` interface and of its fake, and a judgement whose values for trusscalc the agent could not read (no login): a check added blind could refuse trusscalc's start and merges.

## What is left for run 2 (the GitHub part)

- Setting each baseline item through the owner's `gh` login with a confirmation per change, never lowering a setting (SR-048); the records branch with the recording key; the signed commit if the owner wants `init` to run it (factory-init.md, open point 4); the push.
- The order of RC-010: the gate workflows on `main` and run once before the protection is set; a read of the runs of `approval-gate`.
- The gaps of the table above, each with a read of GitHub first.
- BLOCKED when GitHub cannot enforce the baseline (a private repository on a free plan).
- A record of what `init` set? (factory-init.md, section 4, "what init leaves behind") — optional, needs a format.

## Owner to-dos

1. Approve FR-175, FR-176, IR-029 and SR-048 in `approvals.md` if the rows read as RC-010 meant them; or say what should change.
2. Run `factory init --dry-run` in trusscalc with your login (reads only) and `factory doctor`; the expected result is READY and every line ok. If `doctor` now names the app binding or the review count of the rule of `main`, the rule differs from 7.1 and the browser shows what to tick.
3. Record the acceptance of RC-010 (fresh test repository, trusscalc) in `verification.md` when run 2 is done.
4. Decide open point 4 of factory-init.md for run 2: does `init` run the signed commit (`ssh-keygen` asks the passphrase) or print the command, as this run does.

## Checks

All in a container of the agent's own, built from `.devcontainer/Dockerfile` (image `factory-agent-doctor:wp`, Python 3.12.16), on the tree of each commit; the working tree was piped in, `.git` stayed outside, so `check_protected_files.py` ran on Windows with the Python of the agent's user. Nothing was installed on the machine of the human.

| Check | Real output |
| --- | --- |
| baseline, `origin/main` before any change | `1520 passed, 15 skipped, 42 deselected in 889.52s (0:14:49)`, exit 0 |
| whole suite, commit 1 | the baseline run above (the item 1 edits are documents only; `test_protected_files.py`, `test_references.py`: `28 passed`) |
| whole suite, commit 2 | `1535 passed, 15 skipped, 42 deselected in 871.43s (0:14:31)`, exit 0 |
| whole suite, commit 3 | `1544 passed, 15 skipped, 42 deselected in 865.70s (0:14:25)`, exit 0 |
| whole suite, commit 4 | `1548 passed, 15 skipped, 42 deselected in 856.90s (0:14:16)`, exit 0 |
| whole suite, commit 5 (final tree) | `1550 passed, 15 skipped, 42 deselected in 862.30s (0:14:22)`, exit 0 (the tree without this line of the table and the size of the diff; `test_references.py` and `test_protected_files.py` ran again on the committed documents) |
| `actionlint .github/workflows/*.yml src/factory/project_files/.github/workflows/*.yml` | no output, exit 0 (no workflow changed in this package) |
| `tools/check_protected_files.py origin/main HEAD` | `protected-files: no finding.`, exit 0, before every commit |
| `tools/make_gate_script.py --check`, `tools/check_packages.py` | `ok`, exit 0, both |
| delete pass over the diff of each commit | done; `_blob` and a duplicated diagnosis removed, `observe_clone` split |

## Diff size

Over the five commits: 20 files, about 1455 lines added and 46 removed. Of these:

| Part | Lines | Why so many |
| --- | --- | --- |
| `src/factory/project_init.py` (new) | 466 | the whole planner: the observation of the clone, the baseline, nine kinds of step with their texts, the writing. It is over the guideline of 300 lines of one module; the split into read, judgement and writing is marked by sections, and a second run (the GitHub part) would make the setting of GitHub a module of its own rather than growing this one |
| `tests/unit/test_init.py` (new) | 471 | 26 tests: the pure planner, the observation, the dry run, the guard, the real run, the interrupted run, trusscalc |
| `schemas/cli/init.schema.json` (new) | 165 | generated |
| `src/factory/project_setup.py` | 94 (+59, -35) | the checks of 8.3 split into read and judgement, the two checks of 7.1 |
| `src/factory/cli/commands.py`, `app.py`, `config.py`, `make_cli_schemas.py` | 114 | the subcommand, its parser, the project source, the schema |
| documents | 153 | the four rows and their coverage, the row of `init` in command-line.md, this report, the log |

The brief asked for five items in one package with one commit each; the commits can be reviewed one by one, and each ran green alone.

## Handover

The branch is `wp/a1-init-local`, from `origin/main` (`fceeaa9`). The bundle `C:\factory-handover\wp-a1-init-local.bundle` holds the five commits. In the owner's own clone:

```
git fetch C:\factory-handover\wp-a1-init-local.bundle wp/a1-init-local:wp/a1-init-local
git switch wp/a1-init-local
git push -u origin wp/a1-init-local
```

Then a pull request from `wp/a1-init-local` to `main`, with this report as its description.
