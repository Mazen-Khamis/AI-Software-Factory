# ADR-0006: Records Are Kept on a Protected Branch of Their Own

Status: proposed, 24 Nov 2026. Decision D5 of the [system architecture](../system-architecture.md). Follows the [architecture principles](../principles.md).

## Requirements served

DR-001 (everything of a project is kept in its repository), DR-024 and DR-026 (work orders and run records in the project repository), DR-027 (blockers are records), SR-024 (origin and integrity of a record can be verified), and the definition of a record in [03-data.md](../../02-requirements/03-data.md): written once and not changed afterwards.

## Alternatives considered

| Alternative | Why not chosen |
| --- | --- |
| A folder on the default branch, each record through a pull request | The default branch accepts changes only through a pull request with passed checks ([ADR-0005](ADR-0005-approvals-and-merge.md)). Every work order, blocker and approval would need a pull request and a verification run of its own; a blocker after a failed run could not wait for one. |
| Records on the task branch | Lost with the task branch; violates DR-001. |
| A database outside the repository | Against P1: the project repository is the single source of truth. Not needed in stage A. |

## Decision

1. Records are kept on a branch of their own in the project repository. Only the core writes to it.
2. A ruleset protects the branch, without a bypass: "Restrict deletions", "Block force pushes" and "Require linear history".
3. Whenever the core reads the branch, it checks every commit: it has exactly one parent, except the first commit of the branch, and it only adds new files. Any other kind of change counts, whether a modification, a deletion, a rename or a change of the type of a file; rename detection is off for this check. If one commit fails, the records are invalid. The factory stops and reports the failure, and it writes nothing more to the branch.
4. The core keeps, in the human zone, the last head of the branch it has checked. At every read, the new head must descend from it. A branch that was set back to an older commit therefore fails, as long as the core has seen the later state.
5. Before work on a project starts, and before a merge, the core checks that the ruleset of point 2 is active.
6. Every commit on the branch is signed: with the human key for approvals, decisions and the frame, and with the recording key of the factory for all other records. The core checks signature and role.
7. Records refer to states of the default branch and of the task branch by their identifiers (DR-005).

## Reasons

- Records are written at once, also when nothing was verified. The default branch stays as protected as it is.
- The ruleset refused deletion, force push and merge commits, also for the owner, while a normal push succeeded (E1, tests 1.19 and 1.22).
- Rulesets are a function of GitHub. Only the check for growth and origin is built (principles, rule 4).

## Remaining risks

- The ruleset does not make the branch append only: a normal commit that changes or deletes a record was accepted (E1, test 1.19). The check of point 3 closes this gap. If the check is skipped, a changed record goes unnoticed.
- An administrator can switch the ruleset off, set the branch back to an older valid commit, and switch the ruleset on again. Every remaining commit would still be signed and only add files, so point 3 would pass. Point 4 notices this only if the core had seen the later state and still has its record of it; point 5 notices it only while the ruleset is off. Without a trusted reference point outside the repository, such a rollback cannot be detected reliably. For the MVP this is accepted; the administrator is the owner of the project.
- The head kept by point 4 is a small piece of state in the human zone. It is not a status of the project (D7) but a reference point for this check. If it is lost, point 4 starts again from the current head.

## Accepted by

Names, date: Mazen Khamis, 24 Nov 2026