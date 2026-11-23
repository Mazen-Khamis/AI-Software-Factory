# Constraints (CR)

Status: Draft 5, 23 Nov 2026. Structure, rules, and stages are described in the [overview](README.md). Sources refer to the [vision](../01-vision/vision.md).

Constraints bound the project: what the course prescribes and what the MVP may contain. Unlike the other five files, most of them are checked by inspection, not by a test of the system.

According to the vision, the course constraints C1 to C6 are taken from the project brief and still have to be confirmed against the actual assignment.

## 1. Constraints From the Course

| ID | Constraint | Source | Stage | State | Verification criterion |
| --- | --- | --- | --- | --- | --- |
| CR-001 | The MVP must be publicly reachable, with protected accounts and data. | C1 | C | removed | Covered by IR-022 and SR-002 to SR-004. |
| CR-002 | GitHub, Codespaces, OpenCode, and OpenRouter are the prescribed tools. | C2 | A | removed | Covered by IR-003, IR-040, IR-041, IR-042 and IR-043. |
| CR-003 | Only synthetic or public data may be used. | C3 | A | active | Inspection: The reference project, all test fixtures and all records in the repositories contain no other data. An inspection cannot guarantee this; it is a statement of a human, as with the confidentiality level in SR-040. |
| CR-004 | An evaluation and a business case with total cost must be delivered. | C4 | D | active | Inspection: The evaluation reports the comparison according to QR-040 to QR-061. The business case states the total cost on the basis of the cost log (FR-143) and the measured human time (FR-145). |
| CR-005 | AI use must be logged in `docs/ai-use-log.md`, from the first commit. | C5 | A | active | Inspection: The file exists from the first commit and has an entry for every work session in which an AI was used, including the work on vision, requirements and reviews. If commits exist from before the file, the constraint is not fully met: the file says so itself, and the earlier use is reconstructed and marked as reconstructed. |

## 2. Dates

The dates of the course (C6) are not part of the requirements. They are kept in the vision only.

## 3. Scope of the MVP

| ID | Constraint | Source | Stage | State | Verification criterion |
| --- | --- | --- | --- | --- | --- |
| CR-020 | The MVP must support no more than one project type: engineering tool in Python with a command line, with a truss calculator as reference project. | P7, P8, section 11 | A | active | Inspection: At most one project profile exists. The reference project is a truss calculator of this type. |
| CR-021 | A stage of the MVP must begin only when the previous one has met its done-criterion. | P8, section 11 | A | removed | Moved to [04-engineering-process](../04-engineering-process/). It is a rule for the project, not a property of the system. |
| CR-022 | What is not in the MVP table of the vision must not be added to the MVP without a recorded change that names what is dropped in return. | P8, section 11 | A | removed | Moved to [04-engineering-process](../04-engineering-process/), in a less rigid form: an addition needs a change record with its effects; something is dropped in return only if the addition would otherwise exceed what was agreed. |
| CR-023 | The factory must reuse existing agents, sandboxes and tools and must not contain a coding agent, a sandbox or an editor of its own. | P5, N1 | A | active | Inspection: The repository of the factory contains none of the three. The test adapter is not a coding agent; it makes no model call (IR-004). |
| CR-024 | In the MVP, at most one agent run or verification run managed by the factory may be executing at a time. | P8, section 11 | A | active | Test: While a run managed by the factory is executing, a further start is rejected or waits, and no second run starts. Requests that arrive at the same time cannot get around the limit. In stage A a rejection is enough. Other jobs of the platform are not concerned. The limit per task is stated in FR-067. |

## 4. Non-Goals

The non-goals N1 to N6 of the vision bound all requirements. A requirement that contradicts a non-goal is not accepted. They are not copied here; the vision, section 16, is their only place.

Which requirements enforce which non-goal is listed in [coverage.md](coverage.md). N3, N4 and N5 exclude scope and need no requirement of their own: there is nothing to build or to test, only something not to accept.

## Open Points

- **The assignment has not been read.** C1 to C6 come from the project brief. Until the actual assignment of the course is available, every constraint in section 1 is an assumption and is treated as such; the requirements are not changed for now. To be checked in particular: whether the tools are prescribed or only recommended; what exactly the public deployment must fulfil; what evaluation and business case must contain. This is the cheapest open point in the whole folder and should be closed first.
- **Identity of persons and CR-003.** Approvals must be attributable to a person (FR-020, SR-005, SR-023), and such information is not automatically public data. Whether the constraint of the course covers such metadata or only the data of projects and tests is to be read from the assignment. Until then, records name a person by an identifier, for example an account of the platform, and hold no further personal data. The question grows with stage C, when other persons are invited.
- **CR-005 and commits that already exist.** Whether a reconstruction afterwards satisfies the course is to be read from the assignment. The wording of CR-005 is changed only if it does.
- **Size of stage A.** Stage A has 65 requirements. Many describe the same few functions from different sides, so the number is not reduced for its own sake. Instead, the requirements of stage A are grouped into work packages with their dependencies: feasibility of the infrastructure; data and approvals; agent execution; independent verification; controlled merge and traceability. These are packages within stage A, not further stages.
- **CR-024 and stage C.** With several projects and invited users, one run at a time means that the others wait. Whether this stays is to be settled when stage C is worked out.