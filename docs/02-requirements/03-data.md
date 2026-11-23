# Data and Artifact Requirements (DR)

Status: Draft 9, 23 Nov 2026. Structure, rules, and stages are described in the [overview](README.md). Sources refer to the [vision](../01-vision/vision.md).

This file states which data exists, where it lives, and who owns it. The exact formats are defined by the specifications under `docs/03-architecture/spec/`.

Stage A is worked out. The requirements of later stages have their stage and method assigned; their wording is worked out when their stage is next.

Terms used in all requirement files:

- **State** means content, not the identifier of a commit: the content of a defined set of artifacts, for example a requirement file, or the code and tests of a change. Records about a state are not part of the state they refer to (DR-005).
- **Artifact:** engineering content of a project: a requirement, an interface, a plan or task, an acceptance test, code.
- **Frame:** what a human sets for a project: its approvers and its confidentiality level (SR-023).
- **Record:** a statement about artifacts or about the work on them: an approval, a work order, a run record, evidence, a blocker, or a decision. A record is written once and not changed afterwards.
- **Work order:** the instruction given to the coding agent for one task. It is written before the run starts and is not changed afterwards.
- **Run:** one execution of a work order by a coding agent.
- **Current status of a run:** running or unresolved. It is operational and is not written into project files.
- **Outcome of a run:** completed, failed or interrupted. It is recorded once, in the run record, when the end of the run is confirmed.
- **Status of a task:** for example blocked, waiting for verification, waiting for approval. It is derived from the records and from the current status of the run.

## 1. Project Files

| ID | Requirement | Source | Stage | State | Verification criterion |
| --- | --- | --- | --- | --- | --- |
| DR-001 | Everything that belongs to a project – its frame, requirements, interfaces, decisions, plan, acceptance tests, approvals, work orders, run records, verification evidence, blockers, and decisions about them – must live as a versioned file in that project's repository. | P1, G6 | A | active | Inspection: Every artifact of these kinds that exists is a versioned file in the project repository. For the walking skeleton these are: frame, requirement, task, acceptance test, approvals, work order, run record, evidence, blockers, and decisions that close a blocker. Test: After the branch of a rejected task has been deleted, the records of that task can still be read. |
| DR-002 | The project repository must be the single source of truth for engineering artifacts. | P1, P2 | A | active | Test: The engineering status of a project is the same with and without the operational state, and after every cache of the factory has been deleted. A verification run is consulted only at the moment its evidence is recorded (FR-081). |
| DR-003 | The factory must not contain any project content. | P1, section 1 | A | active | Inspection: The repository of the factory contains no artifacts of a target project, except test fixtures. |
| DR-004 | A project must remain readable and usable without the factory. | G6 | A | active | Inspection: All project files are plain text files in Git. Test: In an environment without the factory, the project can be built and its tests, including the acceptance tests, can be run. |
| DR-005 | A state must be identified by a value derived from the content of an explicitly defined set of artifacts, and a record that refers to a state must not change the identity of that state. | G2, P2 | A | active | Test: Changing one character in an artifact of the set changes the identifier. Two commits in which the content of the set is identical have the same identifier. Test: Adding an approval or evidence that refers to a state leaves the identifier of that state unchanged. |
| DR-006 | Every artifact and every record must have a stable identifier, and links between them must use these identifiers. | G1 | A | active | Test: For the walking skeleton, requirement, acceptance test, task, work order, evidence and approvals can be reached from one another through the recorded identifiers alone. |

## 2. Verification Status and Provenance

| ID | Requirement | Source | Stage | State | Verification criterion |
| --- | --- | --- | --- | --- | --- |
| DR-020 | The engineering verification status – approved, implemented, verified, stale – must be derived from approvals, evidence and recorded links and must never be set by hand. | P2, G3 | A | active | Inspection: No project record contains a field in which the derived verification status is entered by hand. Test: The status is computed only from artifacts, links, approvals and accepted evidence, and the same files always yield the same status. The behaviour is stated in FR-082. |
| DR-021 | For every generation by a model, the provenance must be recorded in the project repository: agent and its version, provider, the models used with their versions, parameters, and work order. | G2 | A | active | Test: For the run of the walking skeleton, these items are in the run record (DR-026) and match what the adapter returned (IR-005). If the model calls of a run are reported only in aggregate, the aggregate is recorded and marked as such. An item that is not reported is recorded as unknown, not guessed. |
| DR-022 | Evidence must record what it is bound to and what a repetition needs: the state of the implementation, the version of the acceptance tests, the verification run and its definition, the environment, the seeds, and the result. | G2, G3, S4 | A | active | Inspection: The evidence record of the walking skeleton contains these items and identifies the versioned artifacts and dependencies a repetition needs. That they suffice for a repetition is tested in QR-001. Which evidence counts is stated in FR-081. |
| DR-023 | Assumptions made by the factory must be recognisable as assumptions in the project files. | G4, section 9 | B | active | Test: A search for the marker finds all assumptions of a project. See FR-004. |
| DR-024 | Before a run starts, its work order must be recorded in the project repository with the identifier of the run, the task, and the approved states it starts from. | G1, G2 | A | active | Test: At the moment the start request is sent, the work order exists in the project repository. It names the identifier of the run (IR-008), the task, and the states of requirement, acceptance tests and task that the approval covers (FR-030). The work order is not changed after the start. |
| DR-025 | Evidence, once recorded, must remain valid without access to the system that executed the verification run. | P1, G6 | A | active | Test: Without access to GitHub Actions, the walking skeleton is still derived as verified from the project repository, and the origin of its evidence is verified on the basis of trust named in SR-024. |
| DR-026 | Every run whose end is confirmed must have a run record in the project repository that is linked to its work order and contains the provenance, the outcome and its reason. | G2, G6 via IR-005 | A | active | Test: The walking skeleton creates the work order before the run and a linked run record after it. Both name the same run. The work order is unchanged. |
| DR-027 | Every blocker must be recorded in the project repository with its identifier, its reason, the task or run it affects, and the event that caused it. | G4, P1 via FR-146 | A | active | Test: After a blocker has been created and the operational state deleted, the factory shows the blocker and its reason from the project repository. Test: A recorded human decision that closes the blocker changes its derived status; the blocker record itself is neither changed nor deleted. |

## 3. Operational State

| ID | Requirement | Source | Stage | State | Verification criterion |
| --- | --- | --- | --- | --- | --- |
| DR-040 | The factory must keep its own persistent operational state: running work orders, sessions, notifications, accounts, and the cost log. | P1, section 1 | C | active | Test: After a restart, running work orders, accounts, and costs are available again. |
| DR-041 | The operational state must never decide the engineering status of a project. | P1, P2 | C | removed | Covered by DR-002. |
| DR-042 | Losing the operational state must not cost any engineering knowledge. | P1 | A | active | Test: After deleting the operational state and after a restart, requirements, approvals, work orders, run records and evidence can be read completely from the repository. An open run is found again through its work order (DR-024); if its status cannot be established, it is unresolved (IR-007) and is not started again (FR-067). Existing blockers are shown again from their records (DR-027). |
| DR-043 | The current status of a run must not be written into project files, and the status of a task must be derived, not entered. | P2 | A | active | Test: While a run is in progress, no project file changes because of its status. Test: The outcome of a run and every blocker are recorded once and not changed afterwards; the status of the task follows from these records and from the current status of the run. |

## Record Formats Required for Stage A

The specifications under `docs/03-architecture/spec/` define these formats. They add no scope.

| Record | Must contain at least | For |
| --- | --- | --- |
| Frame of the project | Approvers, confidentiality level | SR-005, SR-040, SR-020 |
| Requirement | Identifier, statement, acceptance criteria | FR-120, DR-006 |
| Task | Identifier, requirement it implements, acceptance tests it must pass | FR-030, DR-006 |
| Approval | Person, time, the states it covers | FR-020, FR-031, DR-005 |
| Work order | Identifier of the run, task, approved states it starts from, instruction to the agent | DR-024, FR-030, IR-008 |
| Run record | Identifier of the run, link to the work order, provenance, outcome and reason | DR-021, DR-026, IR-005 |
| Evidence | State of the implementation, version of the acceptance tests, verification run and its definition, environment, seeds, result | DR-022, DR-025, FR-081 |
| Blocker | Identifier, reason, task or run it affects, event that caused it | DR-027, FR-146 |
| Decision that closes a blocker | Person, time, reason, the blocker it refers to | FR-066, DR-027 |

## Open Points

- **Where records are stored.** Records must survive the deletion of a task branch (DR-001). Where in the repository they are kept is an architecture decision.
- **Principle P2 of the vision.** P2 keeps "blocked" and "waiting for approval" in the operational state. DR-027 and DR-043 derive them from records, so that they survive the loss of the operational state. The operational state may hold computed task statuses for speed, but never as a truth of its own. This is a correction of wording in P2, not a new feature. P1 and section 11 of the vision also list "work orders" under the operational state; meant are running runs, since the work order is now a record. See items 5 and 6 of the list in the [overview](README.md).
- **Operational state in stage A.** DR-040 stays in stage C, as in the vision. Whether stage A needs a small stored operational state, or derives the status of runs and tasks from the project repository and the adapter each time, is an architecture decision. Either way, a restart must cause neither a second run nor a lost blocker (DR-042).
- **Evidence and the lifetime of CI runs (DR-025).** A CI service does not keep its runs for ever. How long GitHub keeps them has not been checked. The evidence record must therefore stand on its own once it is recorded.
- **Protection of records.** If evidence stands on its own, a forged evidence record is the obvious attack, and its trustworthiness must remain checkable after the data of the CI service is gone. What must hold is stated in SR-024: a record counts only if integrity and origin can be verified on a basis of trust the agent cannot change. No technique is fixed here. Who writes the evidence record, the verification run or the factory, is an architecture decision with consequences for this protection.
- **What the provenance can contain (DR-021).** Which items OpenCode and OpenRouter report, in particular the exact version of the model, and whether they report them per model call or only per run, has not been tried. Part of the first experiment of stage A.
- **What a repetition needs (DR-022).** The dependencies named in the evidence must be obtainable again. What is pinned, and where it is kept, is defined in the specification.
- **Identification of a state (DR-005).** Which artifacts belong to which state – for an approved requirement, for an approved task with its acceptance tests, for a change – is defined in the specification.
- **Frame and profile of a project.** The frame with approvers and confidentiality level is needed in stage A (SR-005, SR-040) and is part of the record formats above. The project profile follows when stage B is worked out.