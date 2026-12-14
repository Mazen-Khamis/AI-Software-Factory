# Constraints (CR)

Status: Draft 7, 23 Nov 2026. Structure, rules, and stages are described in the [overview](README.md). Sources refer to the [vision](../01-vision/vision.md).

Constraints bound the project: what was set from outside the project and what the MVP may contain. Unlike the other five files, most of them are checked by inspection, not by a test of the system.

The constraints C1 to C9 of the vision were set from outside the project when it started. They were last checked against their source on 23 Nov 2026; the source is not part of this repository. Some no longer match later decisions of the project; they are candidates for a change record. How they are assessed in detail is still outstanding.

## 1. External Constraints

| ID | Constraint | Source | Stage | State | Verification criterion |
| --- | --- | --- | --- | --- | --- |
| CR-001 | The MVP must be publicly reachable, with protected accounts and data. | C1 | C | removed | Covered by IR-022 and SR-002 to SR-004. |
| CR-002 | GitHub, Codespaces, OpenCode, and OpenRouter are the prescribed tools. | C2 | A | removed | Covered by IR-003, IR-040, IR-041, IR-042 and IR-043. |
| CR-003 | Only synthetic or public data may be used. | C3 | A | active | Inspection: The reference project, all test fixtures and all records in the repositories contain no other data. An inspection cannot guarantee this; it is a statement of a human, as with the confidentiality level in SR-040. |
| CR-004 | An evaluation and a business case with total cost must be delivered. | C4 | D | active | Inspection: The evaluation reports the comparison according to QR-040 to QR-061. The business case states the total cost on the basis of the cost log (FR-143) and the measured human time (FR-145). |
| CR-005 | AI use must be documented in `docs/ai-use-log.md`: which tools were used and how the results were verified. | C5 | A | active | Inspection: The file has an entry for every work session in which an AI was used, including the work on vision, requirements and reviews, and it is up to date at every submission. Entries written afterwards are marked as reconstructed. |
| CR-006 | No personal and no confidential company data must be sent to an AI service. | C3 | A | active | Inspection: Work orders, prompts and records name persons by an identifier only. The reference project and the test fixtures contain no such data. This holds for every use of an AI in the project, not only for the factory. |
| CR-007 | A documented specification of the MVP must exist in the repository. | C8 | A | active | Inspection: Vision and requirements are in the repository and are named as the specification in its entry page. Whether a single document in a given form is expected is open. |
| CR-008 | The commit history of the repository must be clean. | C8 | A | active | Inspection: Every commit has one purpose and a message that states it. No commit contains a secret. |
| CR-009 | The use of every model must be documented from actual usage – model, tokens and cost – for every key that is used. | C9, C4 | A | active | Measurement: At the completion of each stage, the documented usage per key matches what the provider reports, and the usage of the model key provided to the project is below its cap. |

## 2. Dates

The dates of the project (C6) are not part of the requirements. They are kept in the vision only.

## 3. Scope of the MVP

| ID | Constraint | Source | Stage | State | Verification criterion |
| --- | --- | --- | --- | --- | --- |
| CR-020 | The MVP must support no more than one project type: engineering tool in Python with a command line, with a truss calculator as reference project. | P7, P8, section 11 | A | active | Inspection: At most one project profile exists. The reference project is a truss calculator of this type. |
| CR-021 | A stage of the MVP must begin only when the previous one has met its done-criterion. | P8, section 11 | A | removed | Moved to [04-engineering-process](../04-engineering-process/). It is a rule for the project, not a property of the system. |
| CR-022 | What is not in the MVP table of the vision must not be added to the MVP without a recorded change that names what is dropped in return. | P8, section 11 | A | removed | Moved to [04-engineering-process](../04-engineering-process/), in a less rigid form: an addition needs a change record with its effects; something is dropped in return only if the addition would otherwise exceed what was agreed. |
| CR-023 | The factory must reuse existing agents, sandboxes and tools and must not contain a coding agent, a sandbox or an editor of its own. | P5, N1 | A | active | Inspection: The repository of the factory contains none of the three. The test adapter is not a coding agent; it makes no model call (IR-004). |
| CR-024 | In the MVP, at most one agent run or verification run managed by the factory may be executing at a time, except two or more tasks of one approved plan whose allowed paths do not overlap, each on a branch of its own (FR-184). (The exception with RC-015, approved 14 Dec 2026.) | P8, section 11 | A | active | Test: While a run managed by the factory is executing, a further start is rejected or waits, and no second run starts. Requests that arrive at the same time cannot get around the limit. In stage A a rejection is enough. Other jobs of the platform are not concerned. The limit per task is stated in FR-067. |

## 4. Non-Goals

The non-goals N1 to N6 of the vision bound all requirements. A requirement that contradicts a non-goal is not accepted. They are not copied here; the vision, section 16, is their only place.

Which requirements enforce which non-goal is listed in [coverage.md](coverage.md). N3, N4 and N5 exclude scope and need no requirement of their own: there is nothing to build or to test, only something not to accept.

## Open Points

- **Open questions on the external constraints.** How the constraints are assessed in detail is not yet known. Three questions were answered on 23 Nov 2026: the agent may run outside a codespace, other keys and models are allowed, and a sign-in for invited users counts as public. Two questions are open: the cap of the team key and the form of the specification.
- **Form of the specification (CR-007).** Vision and requirements are taken as the documented specification until something else is asked for.
- **Cap of the team key.** Its amount is not known. CR-009 needs it for its second condition, that the usage of the model key provided to the project stays below its cap. Until it is known, the cap of the personal key is the planning basis.
- **Size of stage A.** Many requirements of stage A describe the same few functions from different sides, so their number is not reduced for its own sake. Instead they are grouped into work packages with their dependencies: feasibility of the infrastructure; data and approvals; agent execution; independent verification; controlled merge and traceability. These are packages within stage A, not further stages.
- **CR-024 and stage C.** With several projects and invited users, one run at a time means that the others wait. Whether this stays is to be settled when stage C is worked out.