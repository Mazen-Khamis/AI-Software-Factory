# Answers of the owner built: limit for the pushes of a draft, Ctrl+Break, one name

Branch `wp/followups-29-dec`, base `main` at a6ce9e0. Package 4 of the run of 29 Dec 2026.

## 1. Read first

1. **Question 4:** every call of a draft to GitHub (push, look, fetch, deletion of its branch) ends after 60 seconds, with everything it started.
2. **Question 5 needs your hand:** FR-191 is an approved requirement, so its new wording is only proposed here (section 3). The specification already says what really happens.
3. **Question 14 is not here:** the resource `lifecycle` exists only on `wp/c2-v4`, so it is built with package 5 (`wp/c2-v4-sync`).
4. **Question 10:** "RC-022" is now "RC-P (proposal)" in `docs/design/vision-1.4-proposal.md`; it stood there once.

## 2. What changed

- `src/factory/draft.py`: the four calls to the remote go through `bounded_run`, as the pushes of `factory ship` do. It also ends the programs that Git started, for example a sign-in window.
- A push that was ended may have arrived all the same, and the message says so. The local branch is not moved then. An approval that stopped there goes on when it is given again (#174).
- The message of a failed push says "did not succeed" instead of "was refused", because a limit is no refusal.
- `command-line.md`, 4.5: on Windows, Ctrl+Break ends the plans at once, without a recorded pause; `plan run` continues them.

**Consequence of the limit:** these calls can ask nothing at the terminal any more. Whoever reaches GitHub with an SSH key that has a passphrase needs `ssh-agent`. A sign-in window still opens, but has to be answered within the 60 seconds.

## 3. Texts for the owner

- **FR-191** (question 5): replace "with Ctrl+C (or Ctrl+Break) in the terminal it runs in" by "with Ctrl+C in the terminal it runs in", and "(a signal from another program, the console window closed)" by "(a signal from another program, Ctrl+Break, the console window closed)".
- **FR-180** (question 3, answered with yes, built with #197), to be added: "An approval that was interrupted is continued by the next one from its own owner commit; a commit signed in a session that has ended is withdrawn and signed anew; any other commit on `owner/draft-TASK-…` is refused and left."

## 4. Tested

- `test_draft_limit.py`, new: a look, a fetch and a push to a remote whose `ssh` waits and leaves a child behind. With the limit set to 1 second: 3 passed in 2.7 s. On the old code: 3 failed, each after 40 seconds.
- On this Windows machine, the same silent remote with a limit of 2 seconds: ended after 2.1 s. Not tried with a real sign-in window, and not against GitHub.
- Whole unit suite in the container: `3328 passed, 18 skipped in 957.07s`.
- `-k references`, `actionlint`, `make_gate_script.py --check`, `check_packages.py`, `ai_use_log.py`, `check_protected_files.py`: exit 0.

## 5. Size

About 25 lines of code and 45 of tests.
