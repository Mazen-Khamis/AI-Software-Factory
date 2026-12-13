# AGENTS.md

Rules for coding agents working in this repository.

1. Do not create or change `docs/02-requirements/approvals.md` or `docs/02-requirements/verification.md`.
2. Do not set any decision record to "accepted", and do not fill in "Accepted by" or any confirmation line. Only a human does this.
3. Do not change the text of an accepted decision record; report what should change instead.
4. Never write a key, token or other secret into a file, a commit, a prompt or a log. Use no personal and no confidential data.
5. Do not push. The owner pushes.
6. Find each place to change by its content. If it is not there, change nothing and report it.
7. Add one file `docs/ai-use-log/<yyyy-mm-dd>-<branch slug>.md` for every session in which you change the repository, with the five fields `Date`, `Tool and model` (as actually used), `Task`, `Result and affected files` and `Human review`, one line each, as the introduction of `docs/ai-use-log.md` shows; one file per session and branch, with no running number. Never change `docs/ai-use-log.md` itself, the frozen archive, and do not keep an index of the reports: the report of a session goes into its own folder `docs/05-evaluation/reports/<yyyy-mm-dd>-<topic>/`, and nothing else lists it.
8. Follow `docs/04-engineering-process/development-workflow.md`: work on a branch of a work package, write tests that name their requirement, and open a pull request; the owner merges.
9. Work only in the agent's own clone of this repository (`AI-Software-Factory` in the home folder of the Windows user `factory-agent`), never in the owner's clone: do not switch its branch, do not change, add or delete a file in it, and do not run its scripts. If you find yourself in the owner's clone, stop and say so.
10. Never use the owner's configuration, the owner's key paths or the owner's `gh` login. The configuration includes the file `.factory/config.toml` in the owner's home folder and the `FACTORY_*` variables of the owner's environment. Work only with test keys and test repositories in temporary folders.
