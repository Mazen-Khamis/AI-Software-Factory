# D9, `factory ship`: V10 (#180) and V11 (#181)

## Read first

1. **V10 is fixed.** `factory ship` accepts `gpg.ssh.allowedSignersFile` in a clone with exactly the value `.factory/allowed_signers`, in the local configuration. Every other value, a second value and the worktree level are refused as before.
2. **V11 is not a change made by the dry run, as far as the code and the tests show.** No code path of `factory ship` prints "Fast-forward": every Git call of it is captured, and both merges run with `--quiet`. I could not reproduce the line. The likely source, not observed: when a `main` is behind, the refusal ends with "Nothing was changed" and names `git pull --ff-only origin main` as the next command; that command prints "Fast-forward" when it is run.
3. **No code of the factory writes the setting of V10**, although VR-023 and #180 say that the factory sets it. `factory init` writes `gpg.format` and `user.signingkey` only; the setup guide names the list with `git -c` for one call. I accepted the value VR-023 names.

## What changed

- `project_publish.py`: one exact triple of scope, key and value (`SIGNERS_SETTING`) passes the check of the clone.
- `ship.py`: a refusal that names a pull now says "Nothing was changed; the next command is yours to run, and it moves the branch".
- `command-line.md`, row of `factory ship`: the setting and its limits.

## What an attacker gains from the accepted value

Nothing in the decision to ship. The setting names a file of the working folder, but `ship` never judges by it: the check writes the list of the commit before (`git show <head before>:.factory/allowed_signers`) into a temporary folder and gives Git that file with `-c`, which wins over the clone. The key is looked up in the list on the default branch as well. A test replaces the list in the working folder, hides the change from `git status`, and shows that a key that is only on the replaced list is refused and that a commit signed with it fails the check.

## Decisions

- An absolute path to the same file is refused: nothing sets it, and the issue asks for one value.
- The text of the two refusals was changed because the pull they name is the only origin of "Fast-forward" I found.

## Questions for the owner

1. #181: did you run the `git pull --ff-only origin main` that the refusal named, before the line appeared? If not, please add the whole output to the issue; it should then stay open.
2. #180: where did the setting in the clone of trusscalc come from? If `factory init` is meant to set it, that is a change of its own.

## Open or uncertain

- V11 has no reproduced cause. This package refers to #181 and does not claim to end it.
- Not run on a Windows host. The tests ran in the Linux container.
- When a protection was left lifted, the command suggests `git log --show-signature -5` "to look at". That Git call does read the setting, so it shows signatures by the list in the working folder. It is for the eyes only and no check uses it. It was so before this change.

## Tests

In the Linux container, on fakes and throwaway repositories; `factory ship` was never run against GitHub or a real project.

- With the old `src/`, 5 of the new tests failed: the setting in a dry run and in a whole run, the replaced list, and the two texts of a refusal that names a pull. The other cases of the dry run passed on the old code as well: they prove that a dry run never changed anything, they do not show a defect.
- The dry-run test compares every file of both clones, the remote and the local state (content and time of change) before and after, at six different ends of a dry run, and what the programs it starts print.
- Whole unit suite: `3103 passed, 17 skipped in 2033.68s`. After it, one line of a test helper changed (Git's background upkeep of the run before could remove its own lock file during the comparison); then `tests/unit/test_ship.py`: `118 passed, 1 skipped`.
- `-k references`: 6 passed. `actionlint`: 0. `make_gate_script.py --check`: ok. `check_packages.py`: ok. `ai_use_log.py`: 0. `check_protected_files.py origin/main HEAD`: no finding.

Diff: 6 files, about 160 lines, of them 6 changed lines in `src/`.

Fixes #180
Refs #181
