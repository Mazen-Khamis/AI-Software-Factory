# Data and Artifact Requirements (DR)

Status: Draft 1, 23 Nov 2026. Structure, rules, and stages are described in the [overview](README.md). Sources refer to the [vision](../01-vision/vision.md).

This file states which data exists, where it lives, and who owns it. The exact formats are defined by the specifications under `docs/03-architecture/spec/`.

## 1. Project Files

| ID | Requirement | Source | Stage | Verification criterion |
| --- | --- | --- | --- | --- |
| DR-001 | Everything that belongs to a project – requirements, interfaces, decisions, plan, approvals, and verification evidence – must live as a versioned file in that project's repository. | P1, G6 | A | In stage A, requirement, acceptance test, approvals, and evidence are in the project repository; from stage B, all listed artifacts. |
| DR-002 | The project repository must be the single source of truth for engineering artifacts. | P1 | A | No engineering status is read from any source other than the project repository and the verification runs. |
| DR-003 | The factory must not contain any project content. | P1, section 1 | A | The repository of the factory contains no artifacts of a target project, except test fixtures. |
| DR-004 | A project must remain readable and usable without the factory. | G6 | A | All project files are plain text files in Git, and the project can be built and tested without the factory installed. |

## 2. Verification Status and Provenance

| ID | Requirement | Source | Stage | Verification criterion |
| --- | --- | --- | --- | --- |
| DR-020 | The engineering verification status – approved, implemented, verified, stale – must be derived from approvals and evidence and must never be set by hand. | P2, G3 | A | No project file contains a status field that can be set by hand. The same state of the files always yields the same status. |
| DR-021 | For every generation by a model, the provenance must be recorded: model, version, work order, and parameters. | G2 | A | These four items can be retrieved for every task branch. |
| DR-022 | For every verification run, the inputs needed for a repetition must be recorded: commit, environment, seeds. | G2 | A | The verification run can be repeated from the evidence with the same result. |
| DR-023 | Assumptions made by the factory must be recognisable as assumptions in the project files. | G4, section 9 | B | A search for the marker finds all assumptions of a project. See FR-004. |

## 3. Operational State

| ID | Requirement | Source | Stage | Verification criterion |
| --- | --- | --- | --- | --- |
| DR-040 | The factory must keep its own persistent operational state: running work orders, sessions, notifications, accounts, and the cost log. | P1, section 1 | C | After a restart, running work orders, accounts, and costs are available again. |
| DR-041 | The operational state must never decide the engineering status of a project. | P1, P2 | C | The verification status of a project is the same with and without the operational state. |
| DR-042 | Losing the operational state must not cost any engineering knowledge. | P1 | C | After deleting the operational state, requirements, decisions, approvals, and evidence of all projects can be read completely from the repositories. |
| DR-043 | Operational states of a work order – running, blocked, waiting for approval – must be kept in the operational state, not in the project files. | P2 | C | A running work order changes no project file as long as it has no result. |
