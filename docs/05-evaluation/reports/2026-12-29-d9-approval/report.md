# D9: an interrupted approval of a draft is continued (issue #174)

## 1. Read first

1. The same command, or the same click, now completes an approval of a draft (task or plan) that stopped at any point. The owner removes nothing by hand for that.
2. It goes on only with a commit that proves to be its own: parent, tree and message are the ones this approval would make, and the signature is of a key of the owner that is valid now or of a session. Everything else under that name is refused, with what differs and how to remove it, and stays as it is.
3. **The factory now closes a pull request and deletes a branch in one case**: the commit is its own, but the session that signed it has ended, so the gate can never count it. The branch is deleted only while it is still at that commit; then a new commit is signed. This is a decision for the owner to confirm (question 1).
4. The rule of the gate, `merge_rule.py` and every shipped file are unchanged.
5. Tested against the fakes only, in the container (Linux). Never run against GitHub or on Windows.

## 2. What changed

| Interrupted after | Before | Now |
| --- | --- | --- |
| the local commit, before the push | a new commit is made | the same: nothing refers to the old commit |
| the push (also before the clone has the branch) | "the branch exists already" | goes on with the commit, opens the pull request |
| the pull request, or while the checks run | "the branch exists already" | uses the open pull request, asks the checks again |
| the merge on GitHub | "the branch exists already" | finds the merge on `main` of GitHub, brings it here, signs the approval |
| `main` was brought here | "needs a new intent" | signs the approval, deletes the draft branch |
| the draft branch was deleted, on GitHub only or everywhere | "needs a new intent" or "there is no branch" | signs the approval |
| the approval was written, not pushed | refused as above | pushes it; nothing is signed twice (`nothing_to_do`) |

- `src/factory/owner_draft.py` (new) makes, proves, takes up and withdraws the owner commit; `application/intent.py` uses it.
- `main` moved before the merge: refused as FR-180 asks; the refusal now also names the branch that is left and how to remove it.
- `main` moved after the merge: the approval is signed only if every state it covers is the one the command showed, also a requirement, a test or a support file the draft did not write; else it is refused (`merged_not_signed`), names what differs and the plain approval. A policy that changed since the merge is refused as well.
- The draft moved on after its merge: with the head that was read, what was merged is signed; the newer commit is kept and never signed.
- A second approval of the same draft while the first still runs is refused with `at_work`; it would otherwise take up a commit that is being merged.
- `bring_default` refuses to move a local `main` that holds commits GitHub does not have; before, it could drop them when `main` was not checked out.

### After the security review (second commit of the fix)

- **A branch name could stand for another one.** `git ls-remote` also lists a branch whose name *ends* in the one asked for (`refs/heads/a/refs/heads/main`), and the first line was taken. Only the line with exactly the name counts now: in `draft.py`, and by the same function in `project_setup.py` and `task_branch.py`, which had the defect too. `project_init.py` looks the exact name up already. The head of `main` that is brought here comes from GitHub's API, as after a merge.
- **The second signature was not bound to what was shown.** `approve_states` and `approve_plan_states` take the states that were shown and refuse any other at the commit they sign. This also closes the moment between a fresh merge and its approval. The plain approvals are as before.

## 3. Decisions

- An owner commit of a session that is still open is also continued with the human key, and one of the human key in a session: the gate counts both.
- A commit made from another head of the draft is "different", even with a good signature, and is refused. After a new draft of the same task the owner therefore still removes the old branch himself, with the commands the refusal prints.

## 4. Questions for the owner

1. Is it right that the factory withdraws its own commit of an ended session (closes its pull request, deletes its branch)? No accepted record forbids it and none names it. Proposed sentence for FR-180: "An approval that was interrupted is continued by the next one from its own owner commit; a commit signed in a session that has ended is withdrawn and signed anew; any other commit on `owner/draft-TASK-…` is refused and left."

## 5. Open or uncertain

- If the approval used up the last signature of the session and the command stopped right after it, the next call in that session is refused with "has given its … decisions". The approval stands; only the end record is missing until the session is closed or the server stops.
- On GitHub, deleting the branch closes its pull request; the core closes it first, so the order does not matter. This was not tried on GitHub.
- Outside this package's files: small hunks in `application/plan.py`, `application/task.py`, `application/recording.py`, `project_setup.py` and `task_branch.py`.

## 6. Checks

In the container (Python 3.12):

- Whole unit suite: `3128 passed, 17 skipped in 549.76s`.
- `test_approval_continued.py` (42 tests, new): each of ten points of interruption with the human key; three of them for a plan through the route of the page with a session; a session that ended; an interrupted withdrawal; twelve cases of a foreign branch; `main` and the draft moving; two approvals at once.
- The same file against the old code, for the 14 tests of interruptions (the names of the new module pointed at `draft.py`): `14 failed`. The case "signed, not yet pushed" fails there only because a third call after success was refused; that interruption itself was no defect.
- The tests of the two findings of the review were run on the code before their fix: `6 failed` (four of them signed a state that was never shown).
- CI of the first version failed in `…session_that_has_ended_is_withdrawn…`: a grant is stamped a second after the record before it, and the test signed before that second had begun. The tests of this file that open a session now wait for it; the cause in `session open` is another package's.
- `-k references`: `6 passed`. `actionlint`, `make_gate_script.py --check`, `check_packages.py`, `ai_use_log.py`: exit 0.

Diff: about 330 added lines of code and documents, 360 of tests, besides this report and the log. Over 400 with the tests, because every point of interruption has its own case.

Fixes #174
