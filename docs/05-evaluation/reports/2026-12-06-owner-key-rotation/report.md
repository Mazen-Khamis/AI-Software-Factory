# The Owner Retired His Human Key: the Check of the Owner Counts Keys That Are Valid Now (SR-023, ADR-0008): Report

6 Dec 2026, written by the coding agent (Claude Code). Branch `wp/owner-key-rotation`, from `origin/main` at `29b06c8`, one commit. Not pushed: the handover is a bundle (section "Handover"). The owner's brief of 6 Dec 2026 named the defect and the fix; every decision below that the brief did not take is the agent's and open.

## What the human should read first

1. **The defect.** In trusscalc the owner retired his human key as ADR-0008, point 1, says (`valid-before="20261206200000Z"` on its line) and added a line for `owner@role-human` with a new key. `owner_problems` in `src/factory/project_setup.py` required exactly one key of the owner on the list and counted the retired one, so `factory doctor` failed "rules of the project (8.3)" and every start and merge would have been refused with `rule_missing`. The check contradicted ADR-0008: a key is never removed, only retired.
2. **The fix, without weakening the check.** The list must hold exactly one key of the owner that is valid at the time of the check: no `valid-before` at or before it, no `valid-after` after it (`keys_valid_now` of the rule for a merge, which the owner-change rule used already). That key must be an SSH signing key of the account that owns the repository. The commit that added the frame must still verify as signed by the owner's principal against the list as it is, in UTC; a retired key verifies a commit of before its limit, so the old frame commit of trusscalc still verifies. Two valid keys of the owner, only retired keys, a valid key that GitHub does not publish, and a frame commit signed by another principal are refused.
3. **Nothing else counts owner keys that way.** The rule for an owner change (`check_owner_change` in `merge_rule.py` and the shipped gate) took the keys valid now since work package 10 (`keys_valid_now`, tests OC-01 and OC-06). The records branch maps every key to its principal and leaves the validity of a signature to Git at the committer time, as ADR-0008 decides. No gate patch is needed and none is prepared.
4. **The time of the check comes from the clock of the core now**: `check_project(…, clock)` is called with the clock of the merge and of the command line, so that a test can move the time; `owner_problems(…, now)` takes the seconds. Before, the check had no time at all.
5. **The policy of a session is signed with the old key, if trusscalc has one.** `ssh-keygen -Y verify` reads the list at the time of the verification (no `-Overify-time` is given, in `session.py` and in the rule), so a retired key verifies no policy any more: the policy has to be signed again with the new key, as an owner change. The backlog entry says so.

## What was built

How to try it, in a container of the agent's own, nothing against GitHub:

```
python -m pytest -q tests/unit/test_project_setup.py -k "owner or retired or frame"
```

| File | Change |
| --- | --- |
| `src/factory/project_setup.py` | `owner_problems(repo_dir, github, commit, now=None)`: the keys of the owner valid at `now` (`keys_valid_now`), exactly one; its message says "that is valid at the time of this check"; the published-key message names the key "that is valid now"; the owner must be a string; `check_project(…, clock=None)` passes the time of its clock |
| `src/factory/merge.py`, `src/factory/cli/commands.py` | `check_project` gets the clock of the merge, of the start and of `factory doctor` |
| `docs/03-architecture/spec/github-and-ci.md` | section 8.2: the two conditions reworded for a retired key |
| `docs/06-backlog/backlog.md` (new), `docs/README.md` | the backlog of open items that no stage plan holds; entry BL-1, recovery of a lost human key; linked from the index of the documentation |
| `tests/unit/test_project_setup.py` | new: `test_a_retired_key_of_the_owner_stays_on_the_list_and_only_the_key_valid_now_counts` (SR-023, SR-024); the frame test takes `guest` as another principal; the "exactly one key" test renamed for the valid key |
| `docs/05-evaluation/reports/README.md`, `docs/ai-use-log.md` (row 77), this report | the records of the session |

The six cases of the brief, all with throwaway keys and the fake of GitHub:

| Case | Test | Answer |
| --- | --- | --- |
| one owner key, as before | `test_gc09_frame_whose_human_key_is_not_a_signing_key_of_the_owners_account_is_refused`, first assertion; `test_frame_must_have_been_added_in_a_commit_signed_with_the_owners_key`, `human` | passes |
| one retired plus one valid | `test_a_retired_key_of_the_owner_stays_on_the_list_and_only_the_key_valid_now_counts`: the list of the project with the first key retired one second after it signed the frame and a second key added, checked an hour later; GitHub publishes the new key | passes; the frame commit, signed with the retired key before its limit, verifies |
| two valid keys of the owner | the same test, checked one second before the limit; `test_owner_of_the_frame_must_have_exactly_one_valid_human_key_on_the_list` | refused, "exactly one key of the owner" |
| only retired keys | the same test, the list without the new key | refused, "exactly one key of the owner … valid at the time of this check" |
| the valid key not published on GitHub | the same test, the account publishes the old key only; also through `check_project` with a `FakeClock` at the time of the check | refused, "that is valid now is not an SSH signing key of the GitHub account owner" |
| a frame commit signed by another principal | `test_frame_must_have_been_added_in_a_commit_signed_with_the_owners_key`: `guest` (another human on the list), the recording key, unsigned | refused, "that added the frame is not signed with the key of owner@role-human" |

## Decisions

1. **`keys_valid_now` of the rule, not a second reading of the options.** The owner check imports it from `factory.merge_rule`, as it imports `parse_signers` already; one implementation of `valid-before` and `valid-after` in the core (readable-code: one name per concept).
2. **The time of the check is the clock of the core, as for the owner change** (`merge.py` computes `now` the same way for `check_owner_change`). Where the command line has no clock at hand it has the session's; `owner_problems` falls back to the wall clock only when called without a time, as the integration tests do.
3. **The frame commit is verified against the list as it is**, unchanged: Git applies `valid-before` at the committer time, in UTC (`_git` of `project_setup.py` sets `TZ=UTC`, ADR-0008, point 3). The check does not re-read the frame commit with the keys valid now, because the frame was signed when the retired key was valid; that is what ADR-0008 preserves.
4. **The backlog is a new file**, `docs/06-backlog/backlog.md`, because `06-backlog/` held only the plan of stage A and `07-optimization/` holds findings and the backlog of the command center; an open item that belongs to no stage plan had no place. The entry records what happened and what is missing, and decides nothing (the rules of `07-optimization/README.md`).
5. **Section 8.2 of `github-and-ci.md` is reworded**, since it said "the key of role `role-human` in `allowed_signers`", one key, which ADR-0008 contradicts. The specification is not an accepted decision record; the ADR stands as it is.

## What is uncertain or not done

- **Whether trusscalc passes now** needs the owner: `factory doctor` on his machine, with the list as pushed in `cf4e432`. The check reads `valid-before="20261206200000Z"` as 6 Dec 2026, 20:00 UTC; the frame commit of trusscalc must lie before that time, and the new key must be published as an SSH signing key of his account.
- **The integration tests of the owner check** (`tests/integration/test_setup_github.py`) call `owner_problems` without a time and are deselected by default; they were not run.
- **The policy of a session** (point 5 above) and every file signature in the namespace `factory-policy` made with the retired key verify no more; the owner signs them again with the new key.
- Nothing was pushed, nothing was run against GitHub beyond the fetch of `origin/main` without credentials, no key of the human was used: throwaway keys in temporary folders only.

## Checks

All in a container of the agent's own, built from `.devcontainer/Dockerfile` (image `factory-agent-own:a1`, Python 3.12.16, the package installed in a virtual environment). Nothing was installed on the machine of the human.

| Check | Real output |
| --- | --- |
| targeted run (`test_project_setup.py`, `test_owner_change.py`, `test_cli.py`) | `193 passed in 239.99s (0:03:59)`, exit 0 |
| whole suite, final tree (`python -m pytest -q`, every folder of `tests`, integration deselected) | `1519 passed, 15 skipped, 42 deselected in 859.22s (0:14:19)`, exit 0 |
| `actionlint .github/workflows/*.yml` | `actionlint ok` (no finding), exit 0 |
| `tools/check_protected_files.py origin/main <this tree>` | `protected-files: no finding.`, exit 0 |
| `tools/make_gate_script.py --check`, `tools/check_packages.py` | `ok`, `ok`, exit 0 |
| delete pass over the diff | done |

## Diff size

Against `origin/main` (`git diff --stat`): 10 files changed, about 160 insertions(+) and 26 deletions(-); this report and the backlog file are about 100 of the insertions, the code of the fix is 20 lines in `project_setup.py` and four call sites.

## Handover

The branch is `wp/owner-key-rotation`, from `origin/main` (`29b06c8`). The bundle `C:\factory-handover\wp-owner-key-rotation.bundle` holds the one commit. In the owner's own clone:

```
git fetch C:\factory-handover\wp-owner-key-rotation.bundle wp/owner-key-rotation:wp/owner-key-rotation
git switch wp/owner-key-rotation
git push -u origin wp/owner-key-rotation
```

Then a pull request from `wp/owner-key-rotation` to `main`, with this report as its description.
