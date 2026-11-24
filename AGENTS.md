# AGENTS.md

Rules for coding agents working in this repository.

1. Do not create or change `docs/02-requirements/approvals.md` or `docs/02-requirements/verification.md`.
2. Do not set any decision record to "accepted", and do not fill in "Accepted by" or any confirmation line. Only a human does this.
3. Do not change the text of an accepted decision record; report what should change instead.
4. Never write a key, token or other secret into a file, a commit, a prompt or a log. Use no personal and no confidential data.
5. Do not push. The owner pushes.
6. Find each place to change by its content. If it is not there, change nothing and report it.
7. Add one row to `docs/ai-use-log.md` for every session in which you change the repository.
8. Follow `docs/04-engineering-process/development-workflow.md`: work on a branch of a work package, write tests that name their requirement, and open a pull request; the owner merges.
