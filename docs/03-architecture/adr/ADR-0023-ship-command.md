# ADR-0023: The Owner's Exception for Shipped Files Is Carried Out by One Command

Status: accepted, 26 Dec 2026, Mazen Khamis, with [RC-021](../../02-requirements/changes.md), as proposed: point 1 confirmed, the limits of point 2 fixed, point 3 read as written (proposed 26 Dec 2026, draft of a coding agent). Adds to [ADR-0008](ADR-0008-key-retirement-and-shipped-files.md), decision point 5, and changes none of its words. Follows the [architecture principles](../principles.md). Specified in [github-and-ci.md](../spec/github-and-ci.md), section 8.6, and [command-line.md](../spec/command-line.md), section 4 (`factory ship`). Found as issue #153.

## Requirements served

FR-033 (no write to the target branch around the factory), SR-023 (a change of the frame comes from an authorised human), SR-024 (the origin of what counts can be verified), SR-006 (the owner's means out of reach of every automatic step).

## Context

1. ADR-0008, point 5, gives five steps to "the owner alone, on his own machine". So far the owner typed them by hand: about ten commands and two visits to a page of GitHub, with the protection of `main` lifted while he typed (integration-setup.md, section 16). The one step that must not be forgotten, setting the protection again, comes after the steps that fail.
2. ADR-0008 says who does the steps and what they are, not with which program. SR-048 (approved with RC-010) keeps the lift out of `factory init`; no accepted record keeps it out of every command. The same requirement says how a command changes a setting of GitHub with the owner's authority: from code the guard accepts, with the owner's `gh` login and a confirmation.
3. ADR-0008 speaks of stage A. Later accepted records (ADR-0020, ADR-0022) still send changed shipped files through it, and its point 6 names the end of the exception: the task type that replaces it, which does not exist.

## Which part the accepted records already allow

This part is built with this record and does not depend on its acceptance.

| What `factory ship` does | Where it is allowed |
| --- | --- |
| It is started by the owner, with a person at the terminal, the human key and its passphrase, the owner's `gh` login, from a clean and merged `main` of the factory; refused under `factory serve` | ADR-0008, point 5 ("the owner alone, on his own machine"); ADR-0014; SR-006, SR-055 |
| One commit with exactly the shipped files that differ, among them a file the project does not have yet, naming the commit of the factory and the head before | points 5.1 and 5.3; check 5.5 asks that every shipped file is there |
| It lifts the one setting, after a confirmation in the same run, and nothing else of the rule | point 5.2; the confirmation is the owner's act, as for every setting `init` changes |
| It sets the setting again without a further question, also after a failure or Ctrl+C | point 5.4 ("again at once") |
| It sets the setting again, after a confirmation, when a run finds it lifted | point 5.4, late |
| It makes the check of `factory shipped` | point 5.5 |

## What is proposed

1. **The reading above is confirmed**: a command the owner starts and confirms is the owner acting, also where the core sends the lift. If the owner reads ADR-0008 more narrowly, so that only his own hand in the browser may lift the setting, the command must not be merged as it is; steps 1, 3 and 5 could stay, and it would wait while the owner lifts and restores.
2. **The limits are fixed**, so that no later change widens them without a decision: no option that skips the confirmation or the terminal; one project per run; no route of the command center, no job and no role starts it; the lift is sent only when the commit is signed, has passed the checks of point 5.5 as if it were pushed, and its push was rehearsed.
3. **The words "in stage A only" are read as "until point 6 is built"**, as the accepted records since then already do.

## What goes beyond ADR-0008 and is not built

- **Removing a file the factory no longer ships.** ADR-0008 speaks of replacing, and its check refuses a commit that touches a path outside the shipped files of the named commit. No file has been retired so far. When one is, the check needs a rule for it.
- **Several projects with one confirmation.** Each would lift a protection the owner did not look at.

## Alternatives considered

| Alternative | Why not chosen |
| --- | --- |
| Leave the steps to the owner's hand | the window stays as long as the owner types, and a failed push leaves it open until the owner remembers |
| A command that does everything except the lift and the restore | safe against a wrong reading of ADR-0008, but the window still depends on the owner's memory; the fallback if point 1 is not confirmed |
| Send the whole rule (`PUT …/protection`) with one field changed | a field the core does not know could be lost; `POST` and `DELETE …/protection/enforce_admins` change this one setting |
| The task type of ADR-0008, point 6 | the right end state; needs its own work package |

## Remaining risks

- **A process that is killed while the setting is lifted cannot set it again**: a power cut, the end of the process in the task manager. The next run finds it and offers to set it again; the check before every start and merge refuses work until then.
- While the setting is lifted, the owner's account could push anything, as ADR-0008 says. The window is now the time of one push, which is ended after 120 seconds.
- The core holds code that lowers a protection. It can only do so with the owner's `gh` login, which it had before.
