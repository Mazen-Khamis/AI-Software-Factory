# Constraints (CR)

Status: Draft 1, 23 Nov 2026. Structure, rules, and stages are described in the [overview](README.md). Sources refer to the [vision](../01-vision/vision.md).

Constraints are givens that are not up for choice. According to the vision, the course constraints still have to be confirmed against the actual assignment.

## 1. Constraints From the Course

| ID | Constraint | Source | Stage | Verification criterion |
| --- | --- | --- | --- | --- |
| CR-001 | The MVP must be publicly reachable, with protected accounts and data. | C1 | C | The dashboard is reachable at a public address; the protection is covered by SR-002 to SR-004. |
| CR-002 | GitHub, Codespaces, OpenCode, and OpenRouter are the prescribed tools. | C2 | A | See IR-003, IR-040, IR-041, IR-043. |
| CR-003 | Only synthetic or public data may be used. | C3 | A | The reference project and all test fixtures contain no other data. |
| CR-004 | There must be an evaluation and a business case with total cost. | C4 | D | The comparison "agent alone" against "agent with factory" and the cost log are available. |
| CR-005 | AI use must be logged in `docs/ai-use-log.md`, from the first commit. | C5 | A | The file exists and has an entry for every work session. |

## 2. Dates

Source: C6.

| Date | Deliverable |
| --- | --- |
| 4 Dec | Pitch |
| 11 Dec | Architecture sketch |
| 15 Jan | MVP v0 |
| 29 Jan | MVP v1 and evaluation |
| 12 Feb | Business case draft |
| 26 Feb | Final MVP and governance |
| 5 Mar | Demo day |
| 19 Mar | Business case |

## 3. Scope of the MVP

| ID | Constraint | Source | Stage | Verification criterion |
| --- | --- | --- | --- | --- |
| CR-020 | The MVP supports exactly one project type: engineering tool in Python with a command line. The reference project is a truss calculator. | P7, P8, section 11 | A | There is exactly one project profile. |
| CR-021 | The MVP is built in stages A to D. A stage begins only when the previous one has met its done-criterion. | P8, section 11 | A | For every stage that has begun, the done-criterion of the previous one is proven. |
| CR-022 | What is not in the MVP table of the vision is not in the MVP. An addition is recorded as a decision and removes something else in return. | P8, section 11 | A | For every addition there is a decision under `adr/` that names what is dropped for it. |
| CR-023 | Existing agents, sandboxes, and tools are reused. Only the engineering layer is built. | P5, N1 | A | The factory contains no coding agent, sandbox, or editor of its own. |
| CR-024 | In the MVP, only one run is active at a time. | P8, section 11 | A | A second run is rejected or waits. |

## 4. Non-Goals

The non-goals N1 to N6 of the vision bound all requirements. A requirement that contradicts a non-goal is not accepted.

| ID | Not a goal |
| --- | --- |
| N1 | A new coding agent or editor. |
| N2 | Autonomy in consequential decisions. |
| N3 | An app generator for users without a technical background. |
| N4 | The control of physical devices. |
| N5 | A commercial product in the first phase. |
| N6 | Freely configurable agent teams or agent teams that converse among themselves. |
