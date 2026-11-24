# AI Use Log

This log fulfils course constraint C5 of the [vision](01-vision/vision.md) and constraint CR-005 of the [requirements](02-requirements/06-constraints.md).

## Rules

- Every work session in which an AI tool created or changed content of this repository gets an entry.
- An entry names the date, the tool and model, the task, the result with the affected files, and the state of human review.
- "Open" in the review column means: generated, but not yet reviewed for content by a human.
- New entries are added at the end of the table.

## Entries

| No. | Date | Tool and model | Task | Result and affected files | Human review |
| --- | --- | --- | --- | --- | --- |
| 1 | 22 Nov 2026 | Claude Code, Claude Fable 5.2 | Describe the existing folder structure | Information only, no change | Not needed |
| 2 | 23 Nov 2026 | Claude Code, Claude Fable 5.2 | Create the folder structure according to a given plan | Folders with placeholders under `.github/`, `docs/`, `profiles/`, `schemas/`, `src/factory/`, `tests/`; `AGENTS.md` as a placeholder; minimal `pyproject.toml` (build backend and Python version chosen by the AI) | Open |
| 3 | 23 Nov 2026 | Claude Code, Claude Fable 5.2 | Create commits | Commits `311ec73` and `9ea76b6`; commit messages worded by the AI, content and timing specified by the human | Requested by the human |
| 4 | 23 Nov 2026 | Claude Code, Claude Fable 5.2 | Create a skeleton for the system architecture | `docs/03-architecture/system-architecture.md` as an outline without content; section "System Context" moved there from `architecture-decisions.md`; row added to `README.md` | Open |
| 5 | 23 Nov 2026 | Claude Code, Claude Fable 5.2 | Rename the research folder and derive requirements from the vision | `docs/02-research/` moved to `docs/00-research/`, links adjusted; `docs/02-requirements/` with an overview and six category files (FR, IR, DR, QR, SR, CR) as draft 1; categories, wording, stage assignment, and verification criteria proposed by the AI | Open |
| 6 | 23 Nov 2026 | Claude Code, Claude Fable 5.2 | Create this log and enter the steps so far | `docs/ai-use-log.md` | Open |
| 7 | 23 Nov 2026 | Claude Code, Claude Fable 5.2 | Translate all German documents into English | `docs/01-vision/vision.md` (translation of draft 6, content unchanged), all files under `docs/02-requirements/`, `docs/ai-use-log.md` | Open |
| 8 | 23 Nov 2026 | Claude Code, Claude Fable 5.2 | Record the answers of the instructor and update the documents according to a given list of edits; move two misplaced files | `docs/00-research/course-assignment.md` (draft 2), `docs/01-vision/vision.md` (draft 8), `docs/01-vision/changes.md`, `docs/02-requirements/` (`02-interfaces.md`, `05-security.md`, `06-constraints.md`, `README.md`, `coverage.md`); wording of the edits specified by the human, applied by the AI; commit `7700df6` moves `course-assignment.md` and the change history of the vision to their intended folders | Open |
| 9 | 23 Nov 2026 | Claude Code, Claude Fable 5.2 | Finish the update after the answers of the instructor: check and commit two files supplied by the human, reword one open point | `docs/03-architecture/adr/risk-acceptance-code-under-test.md` and `docs/05-evaluation/experiments/E1-agent-execution-and-trust.md` (content supplied by the human, not changed by the AI; references checked); `docs/02-requirements/06-constraints.md` (open point on the cap of the team key, wording specified by the human) | Open |
| 10 | 23 Nov 2026 | Claude Code, Claude Fable 5.2 | Work the results of experiment E1, part 1, into the security requirements according to a given list of edits | `docs/02-requirements/05-security.md` (draft 7: SR-007, SR-021, threat model, open points), `docs/02-requirements/coverage.md` (basis line); wording of the edits specified by the human, applied by the AI. `docs/05-evaluation/experiments/E1-results-part-1.md` was supplied by the human and committed unchanged; the experiment itself was not run in this session | Open |
| 11 | 23 Nov 2026 | Claude (claude.ai, cloud session), Claude Fable 5.2 | Ran experiment E1, part 1, tests 1.1 to 1.17: wrote the workflows and the prepared agent script in the throwaway repository `Mazen-Khamis/factory-e1-sandbox`, opened the pull requests, read the runs, ran the signature tests in a throwaway repository inside the session, wrote the results file; drafted the changes to requirements and risk decision that follow from it | `docs/05-evaluation/experiments/E1-results-part-1.md`; the sandbox repository | (to be filled in by the author) |
| 12 | 23 Nov 2026 | Claude Code, Claude Fable 5.2 | Attempt to run experiment E1, part 1, stopped at the preconditions; add row 11 to this log; create the folder for the pitch; fetch the new results file and work the results of tests 1.12 to 1.17 into risk decision and requirements according to a given list of edits | No experiment run by this tool: the GitHub CLI was not installed, nothing was created. Commit `7d0e2e3`: row 11 of this log. Commit `91ac595`: `00-pitch/README.md` (text supplied by the human) and one line in `README.md`. This commit: `docs/05-evaluation/experiments/E1-results-part-1.md` (fetched from `Mazen-Khamis/factory-e1-sandbox` at commit `45bf0ef`, SHA-256 checked, not changed), `docs/03-architecture/adr/risk-acceptance-code-under-test.md` (conditions, open points; status unchanged), `docs/02-requirements/` (`05-security.md` draft 8, `01-functional.md` draft 13, `coverage.md` basis line), row 11 of this log; wording of the edits specified by the human, applied by the AI | Open |
| 13 | 24 Nov 2026 | Claude Code, Claude Fable 5.2 | Remove the fixed choice of the coding agent from vision and requirements according to a given list of edits; search for remaining mentions of OpenCode | `docs/01-vision/vision.md` (draft 9), `docs/01-vision/changes.md`, `docs/02-requirements/` (`README.md` draft 12, `02-interfaces.md` draft 8, `03-data.md` draft 11, `04-quality.md` draft 6, `coverage.md` basis line), `docs/04-engineering-process/rules-from-requirements.md`, `docs/05-evaluation/experiments/E1-agent-execution-and-trust.md` (status line); decision and wording of the edits by the human, applied by the AI | Open |

## Still to Be Added

This log starts with the work session of 22 Nov 2026. Earlier AI use is not recorded here and must be added by the author if it took place. This concerns above all:

- the vision (`docs/01-vision/vision.md`, drafts 1 to 6),
- the original documents under `docs/00-research/`, `docs/03-architecture/`, `docs/04-engineering-process/`, `docs/05-evaluation/`, and the `README.md`,
- the structure plan for the repository.
