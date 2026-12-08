# `factory init`, the GitHub Part (RC-010, Run 2): Report

8 Dec 2026, written by the coding agent (Claude Code). Branch `wp/a1-init-github`, from `origin/main` at `7df8ad0` (ADR-0014 accepted, RC-010 approved on 7 Dec 2026, the rows FR-175, FR-176, IR-029 and SR-048 on `main`), six commits, one per item of the owner's brief. Not pushed: the handover is a bundle (section "Handover"). The owner was away; every decision below that the brief did not take is the agent's and open. Nothing was run against GitHub; no key, login or configuration of the owner was used.

## What the human should read first

1. **The gate held.** `origin/main` at `7df8ad0` has ADR-0014 accepted (7 Dec 2026), the approval column of RC-010 filled (7 Dec 2026) and the four rows marked "approved 7 Dec 2026". `approvals.md` has no entry for any row of a change record; the approval of the rows is the RC-010 column, as for every change record before. If an entry in `approvals.md` is wanted, that is the owner's (open question 1).
2. **`factory init` now goes from a fresh clone to READY** with one confirmation per change: the files, the signed commit (`git commit -S` in your terminal, `ssh-keygen` asks the passphrase, the factory reads no key), the push, the records branch with the recording key, and every item of github-and-ci.md 7 and 8 through your `gh` login, each change shown in full before it is sent and read back from the API afterwards. On a protected `main` the own files go through `owner/factory-init` and a pull request (ADR-0009); a shipped file cannot reach a protected `main` by `init` (the exception of ADR-0008 stays outside).
3. **The order of RC-010 is kept.** The protection rule of `main` is "waiting" until the shipped workflows are on `main` and `verify-trusted` and `approval-gate` have each run once; `init` tells how to make them run (a pull request with the label `factory-recheck`) and sets the rule in the next run. This is the one step that needs a second run of `init` on a fresh repository.
4. **Nothing is ever lowered.** A required check that is not ours, a required review, a restriction, a lock, a rule of a ruleset, a pattern of allowed actions: all stay. What the baseline would have to lower (a review count above 0, a bypass actor, a disabled Actions) is named with its item and left to you; a change GitHub refuses makes the item BLOCKED, never a weaker setup; a change GitHub did not keep is reported after reading it back and not sent again.
5. **The four read gaps of run 1 are closed:** ruleset bypass actors, approval of workflows from forks, allowed actions, and the runs of the gate workflows. `factory doctor`, the start check and the merge check read the first three now. **Risk:** if trusscalc's live settings differ from what the fake assumes (section "Open questions", 2 to 4), `doctor` will say so at the first live run; nothing is changed by reading.

## What was built

How to try it, in the clone of a project (your terminal, your `gh` login):

```
factory init --dry-run --agent claude-code     # the plan, reads only
factory init --agent claude-code               # every open step, one confirmation each
factory doctor
```

| Commit | Item | What |
| --- | --- | --- |
| `c2f765c` | 1. publish | `project_publish.py` (new: the signed commit of exactly the written files, verified against `.factory/allowed_signers`; the push; the owner branch and its pull request), `cli/init_run.py` (new: performs one step, the plan is made again after each), `project_init.py` (the states `waiting`, the owner-branch route, the shipped-file rule of ADR-0008/0009), `cli/commands.py`, the schema, `tests/helpers/init_clone.py` (new fixture: a clone with a bare origin, throwaway keys, the fake of GitHub), `tests/unit/test_init_github.py` (new) |
| `7fe8b73` | 2. order | `GitHub.workflow_run_count` (`GET …/actions/workflows/{file}/runs`, `total_count`), the step `github protection main` waits with the reason and the way to make the workflows run |
| `683bb85` | 3. records branch | `create_records_branch` of stage A reused after a confirmation; a branch only here is pushed, only on origin is fetched; the step waits until the list of signers is on `main` |
| `784705b` | 4. baseline | `project_github.py` (new: for each item the change that adds the baseline and keeps what is stricter, shown and sent after a confirmation), the writes of the `GitHub` interface (`gh api --method … --input -`, the body on standard input), the fake keeps what was sent and answers the reads from it; BLOCKED on a refusal; "kept" and "not kept" after reading back |
| `7c904e2` | 5. read back, the gaps | the three reads and judgements in `project_setup.py` (bypass actors, fork approval, allowed actions), used by `check_project` and the plan; `init` sets the two that are settings; the table of 8.3 in github-and-ci.md gains three rows (marked not reviewed) |
| `(the last commit of the branch)` | 6. resume, the report | one test stops the run after each of its twelve confirmations and lets the next run finish it; the row of `init` in command-line.md; this report; the log |

### The steps, now

| Step | Reads | Init does, after a confirmation | Waits or leaves to the owner |
| --- | --- | --- | --- |
| `repository`, `remote`, `default-branch` | Git | pushes `main` | a diverged `main` blocks (`git pull --ff-only`) |
| `file <path>` | tree and `main` | writes a missing file, stages it | a file with other content blocks; a shipped file on a protected `main`: the exception of ADR-0008 |
| `commit` | the staged files of the factory | `git commit -S` with the human key, on `main` or on `owner/factory-init` when `main` is protected; verified against the list of signers | a commit the list does not verify stops the run and stays for you to look at |
| `publish` (protected `main` only) | the owner branch here and on origin, its pull request | pushes the branch, opens the pull request, switches back to `main` | "waiting" for `factory merge owner <n>`, then `git switch main && git pull` |
| `records-branch` | local, origin | creates the orphan branch with the recording key and pushes it; pushes; fetches | waits until the list of signers is on `main` |
| `github protection main` | `GET …/branches/main/protection`, the run counts | `PUT` the rule as it is plus the baseline (checks bound to the app GitHub Actions, up to date, administrators, no force push, no deletion, a pull request) | waits until the shipped workflows are on `main` and both have run once; a review count above 0 stays and is named |
| `github ruleset factory-records` | `GET …/rules/branches/factory-records`, `GET …/rulesets/{id}` | creates the ruleset `factory-records` or completes ours | a bypass actor, a foreign ruleset lacking a rule: named |
| `github workflow permissions` | `GET …/actions/permissions/workflow` | `PUT` read-only, no approval by Actions | – |
| `github fork approval` | `GET …/actions/permissions/fork-pr-contributor-approval` | raises to `all_external_contributors` | an unknown value stays |
| `github allowed actions` | `GET …/actions/permissions`, `…/selected-actions` | `all` → `selected`; the selection: GitHub's actions, no other creator, the patterns kept | disabled or `local_only`: named |
| `github secret scanning` | the repository | `PATCH` both on | – |
| `github event policy` | `GET …/actions/policies` | `POST` one policy per event group of the table of 7.3, actor the owner | an existing policy is not edited |
| `github signing key` | the keys of the account | nothing | `gh ssh-key add --type signing` (factory-init.md, section 2) |
| `check` | `check_project` (8.3) | nothing | READY only when it passes |

Result: BLOCKED if a step is blocked, SETUP INCOMPLETE if a step is open or waiting, READY otherwise. A step open again after its change was sent stops the run with what GitHub still shows (`init_not_confirmed_by_github`); a step where nothing can be added without lowering a setting stops it with what stays (`init_setting_kept`); a refused change blocks the step (`init_blocked`).

## Decisions

1. **The commit runs in your terminal, by `init`** (factory-init.md, open point 4, assumed as the brief says): `git -c gpg.format=ssh -c user.signingkey=<path> commit -S` with standard input inherited, so `ssh-keygen` asks the passphrase; then `git verify-commit` with `gpg.ssh.allowedSignersFile=.factory/allowed_signers` and `gpg.minTrustLevel=fully`. The factory reads neither the key nor the passphrase; the commit holds exactly the files `init` wrote or found staged from an interrupted run.
2. **The owner branch is for the own files only.** A protected `main` takes the frame, the list of signers and the policy through `owner/factory-init` and `factory merge owner`. A shipped file is blocked there, because ADR-0009 point 3 forbids `.github/` and shipped files on an owner branch and ADR-0008 point 5 lets them reach `main` only by the recorded exception. On a fresh repository `main` is unprotected and everything goes to `main` in one push.
3. **A change is derived by merging the baseline over the setting as it is**, not by writing the baseline. The protection rule is translated from the form `GET` returns into the form `PUT` takes (`enforce_admins` {enabled} → bool, `contexts` → `checks` with `app_id`, logins and slugs of restrictions kept); checks are the union; review settings, restrictions, linear history, conversation resolution, lock and fork syncing are kept as they are. The ruleset is created as `factory-records` when none applies, or ours is completed; a foreign ruleset is not touched.
4. **Read back is the plan itself.** After every change the plan is made again from GitHub; an item is ok only when the read judges it so. `init` keeps the list of steps it performed in this run and stops when one is open again instead of sending it twice.
5. **"Kept" versus "not kept".** When a step is open again, `init` asks `project_github` whether anything can still be added: nothing → the setting is stricter than the baseline and stays (`init_setting_kept`, exit 3, the item and the command named); something → GitHub did not keep the change (`init_not_confirmed_by_github`).
6. **BLOCKED on a refusal, with the answer of GitHub.** A `GitHubError` from a write blocks the step and names the error; the text says that a plan, a visibility or a missing permission of the login can be the reason. The run goes on to nothing after it; the next run tries the step again.
7. **The event policy is one `POST` per event group** (verify-trusted and approval-gate: `pull_request_target`; factory-agent: `workflow_dispatch`), with the owner as the only actor. factory-init.md open point 2 (the policy through the API) is unverified live; the body follows the documented endpoint.
8. **The fork approval is only raised**, over the order weakest to strictest the API documents; a value the factory does not know stays. The allowed actions become a selection with GitHub's actions, no other creator and the patterns the owner had; `local_only` and a disabled Actions stay the owner's.
9. **The records branch waits for the list of signers on `main`**, so the recording key that signs its first commit is the one `main` names.
10. **The REMOTE steps are "to do" now**, not "next run"; the state `next run` is gone from the schema.
11. **`gh api` with a body on standard input** (`--input -`), never as parameters: a setting is shown in full to the owner first, and the command line carries no setting. The list of calls in `test_gh_arguments.py` names every new method with its exact arguments, and every write names its method.
12. **The fake of GitHub keeps what was sent and answers the reads from it** (factory-init.md, open point 7), so "set, then read back" is one test. `fresh_repository()` gives the defaults a new repository has (no rule, no ruleset, Actions `all`, forks `first_time_contributors`, scanning off, no policy).

## Tests (all with temporary git repositories and the fake of GitHub)

| What the brief asked | Test |
| --- | --- |
| fresh repository to READY | `test_a_fresh_repository_reaches_ready_with_one_confirmation_per_change_and_every_item_read_back` (twelve confirmations, the rule after the two runs, READY stable) |
| trusscalc's settings give no change | `test_a_repository_set_up_as_trusscalc_gives_no_planned_change_and_is_ready` (run 1, still green; the fake's `set_up` is the recorded trusscalc) |
| failure and resume at each step | `test_a_run_stopped_at_any_step_is_continued_by_the_next_run_without_repeating_or_skipping_a_step` (parametrized over the twelve confirmations), `test_github_that_cannot_enforce_an_item_blocks_it_and_the_next_run_continues_there`, `test_a_declined_push_keeps_the_commit…`, `test_a_publish_stopped_before_the_pull_request_is_continued…`, `test_a_records_branch_that_exists_only_here_or_only_on_origin…` |
| no lowering of a stricter setting | `test_a_stricter_setting_stays_and_init_names_what_it_leaves_to_the_owner`, `test_the_body_of_the_rule_adds_the_baseline_and_keeps_what_is_stricter`, `test_the_items_of_7_3_that_are_narrower_already_stay…` |
| BLOCKED on a missing feature or permission | `test_github_that_cannot_enforce_an_item_blocks_it…` (HTTP 422 on secret scanning) |
| dry-run makes no mutating call | `test_a_dry_run_on_a_fresh_repository_plans_every_item_and_sends_nothing`, and every dry-run test of run 1 (`WRITES & calls == set()`) |
| read back | `test_a_change_github_did_not_keep_is_reported_and_not_sent_again` |
| the order | `test_the_rule_of_main_waits_until_the_gate_workflows_are_on_main_and_have_run_once` |
| the owner branch | `test_on_a_protected_main_the_own_files_go_through_the_owner_branch…`, `test_a_shipped_file_cannot_reach_a_protected_main…` |

## Owner acceptance steps (RC-010)

Fresh test repository (your login, a repository you can delete):

1. `gh repo create <you>/factory-init-test --public --clone`, `cd` into it, one commit on `main`.
2. `factory init --dry-run --agent claude-code`: every file "missing", `commit`, `records-branch` and every GitHub item "to do" or "waiting", result SETUP INCOMPLETE.
3. `factory init --agent claude-code`: confirm the files, the passphrase of the human key, the push, the records branch, then each GitHub change as it is shown. Expected: every item ok except `github protection main` "waiting" with the instruction to make the workflows run.
4. Open a pull request from any branch, `gh pr edit <n> --add-label factory-recheck`, wait for both runs (red is fine), `factory init --agent claude-code` again: the rule of `main` is shown and sent; result READY; `factory doctor` passes.
5. `factory init --agent claude-code` once more: nothing is asked, READY.
6. In the browser: the rule of `main`, the ruleset, the permissions, the fork approval, the allowed actions, secret scanning and the two policies read as github-and-ci.md 7 says.

trusscalc:

1. `factory init --dry-run --agent claude-code` and `factory doctor` in your clone: expected READY and every line ok. If a line names the bypass actors, the fork approval or the allowed actions, the live setting differs from what the fake assumed (open questions 2 to 4) and the browser shows what to change, or the judgement in `project_setup.py` has to follow the live value.
2. `factory init --agent claude-code`: expected no question, READY.

## Open questions

1. **`approvals.md`:** the rows FR-175, FR-176, IR-029, SR-048 are approved by the RC-010 column only, like every change-record row so far; an entry in `approvals.md` is yours if wanted.
2. **The live shape of the fork approval** (`fork-pr-contributor-approval`, values `first_time_contributors_new_to_github`, `first_time_contributors`, `all_external_contributors`) and of the policy `POST` (`restrict_action_events`, `restrict_actions_actors`) follow the REST documentation read on 8 Dec 2026; neither was called live. A difference shows as a `GitHubError` → BLOCKED with the answer of GitHub, never as a weaker setting.
3. **trusscalc's allowed actions:** the fake assumes `selected` with GitHub's actions allowed and no verified creator. If trusscalc has `all`, `doctor` will say so and `init` offers the narrowing.
4. **trusscalc's rulesets:** the check now requires `ruleset_id` on each rule to read bypass actors (the API gives it); a ruleset with a bypass actor is a finding.
5. **The review count** of the rule of `main`: the baseline says 0, a stricter 1 is kept and named at every run (`init_setting_kept`, exit 3) until you change it; is exit 3 the right outcome for "complete but stricter"?
6. **factory-init.md** still describes `init` as proposed (open points 1, 2, 4, 7 are now decided by this code as above); its text is not an ADR and was not edited. Say whether it should follow.
7. `sha_pinning_required` of `PUT …/actions/permissions` is not set; the pinning of the shipped workflows is tested in the factory.

## Checks

All in a container of the agent's own (image `factory-agent-doctor:wp`, from `.devcontainer/Dockerfile`), on the tree of each commit, `tests/unit` piped in without `.git`; `check_protected_files.py` on Windows with the Python of the agent's user. Nothing installed on the machine of the human.

| Check | Real output |
| --- | --- |
| whole suite, commit 1 | `1556 passed, 15 skipped, 42 deselected in 853.93s (0:14:13)`, exit 0 (the invocation of run 1 over `tests/`) |
| whole suite, commit 2 | `1480 passed, 15 skipped in 857.62s (0:14:17)`, exit 0 (`tests/unit`; a first run found one failure in `test_gh_arguments.py`, the new method was listed and the call names GET) |
| whole suite, commit 3 | `1482 passed, 15 skipped in 855.05s (0:14:15)`, exit 0 |
| whole suite, commit 4 | `1520 passed, 15 skipped in 849.96s (0:14:09)`, exit 0 |
| whole suite, commit 5 | `1549 passed, 15 skipped in 863.85s (0:14:23)`, exit 0 |
| whole suite, commit 6 (final tree) | `1561 passed, 15 skipped in 868.80s (0:14:28)`, exit 0 (the tree without this line; `test_references.py` ran again on the final documents) |
| `actionlint .github/workflows/*.yml src/factory/project_files/.github/workflows/*.yml` | no output, exit 0, before every commit (no workflow changed) |
| `tools/check_protected_files.py origin/main HEAD` | `protected-files: no finding.`, exit 0, before every commit |
| `tools/make_gate_script.py --check`, `tools/check_packages.py` | `ok`, exit 0, both, before every commit |
| delete pass | done per commit; a duplicated docstring, an f-string without a field, a convoluted bypass check removed |

## Diff size

Over the six commits: 21 files, about 1800 lines added and 180 removed (this report included). Of these:

| Part | Why |
| --- | --- |
| `src/factory/project_github.py` (new, about 200 lines) | the change of every item: the translation of the protection rule between its two API forms is most of it |
| `src/factory/cli/init_run.py` (new, about 150 lines) | one function per step init performs |
| `tests/unit/test_init_github.py` (new, about 450 lines) | 17 tests over the publish route, the records branch, the baseline, the order, the resume |
| `tests/helpers/fake_github.py` (+ about 150 lines) | the writes, the reads of the three gaps, `fresh_repository()` |
| `src/factory/project_init.py` (+ about 120 lines) | the owner-branch route, the states `waiting`, the two new items; still one module of about 600 lines, as run 1 announced; splitting it is a package of its own |
| `project_setup.py`, `verification.py`, `test_gh_arguments.py`, `commands.py` | the interface, the checks, the list of calls |

Six items in one package as the brief asked; each commit ran green alone.

## Handover

The branch is `wp/a1-init-github`, from `origin/main` (`7df8ad0`). The bundle `C:\factory-handover\wp-a1-init-github.bundle` holds the six commits. In the owner's own clone:

```
git fetch C:\factory-handover\wp-a1-init-github.bundle wp/a1-init-github:wp/a1-init-github
git switch wp/a1-init-github
git push -u origin wp/a1-init-github
```

Then a pull request from `wp/a1-init-github` to `main`, with this report as its description.
