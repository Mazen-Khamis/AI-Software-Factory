# Functional Requirements (FR)

Status: Draft 1, 23 Nov 2026. Structure, rules, and stages are described in the [overview](README.md). Sources refer to the [vision](../01-vision/vision.md).

## 1. Project and Clarification

| ID | Requirement | Source | Stage | Verification criterion |
| --- | --- | --- | --- | --- |
| FR-001 | It must be possible to create a project with a description of one paragraph. | G8, J1 | B | One command with a description creates a project with the project files according to DR-001. |
| FR-002 | The factory must recognise the project type and assign the matching project profile. | P7, J1 | B | For the description of the truss calculator, the profile "engineering tool" is chosen and shown. |
| FR-003 | The factory must ask at most seven targeted clarifying questions about what the description leaves open. | G4, P3, J1 | B | The number of clarifying questions per project start is never greater than seven. |
| FR-004 | On the answer "you decide", the factory must make an assumption and mark it as an assumption in the requirements. | G4, J2 | B | Every statement created this way carries the marker "assumption" in the requirement file. |
| FR-005 | The factory must write requirements with verifiable acceptance criteria. | G1, G3, J2 | B | Every generated requirement has at least one acceptance criterion. |
| FR-006 | The factory must stop and ask when information is missing or requirements contradict each other. | G4, section 9 | B | A prepared contradiction leads to a question in the inbox and not to a silent resolution. |

## 2. Approvals and Decisions

| ID | Requirement | Source | Stage | Verification criterion |
| --- | --- | --- | --- | --- |
| FR-020 | An approval must record exactly which state a human approved. | G4, J3 | A | The approved content can be restored unambiguously from the approval. |
| FR-021 | There must be three approvals: requirements (1), plan and acceptance tests (2), merge of a change (3). | G4, J3, J5, J8 | B | Without the preceding approval, the next step does not start. In stage A, approvals 1 and 3 apply. |
| FR-022 | The factory must never merge without approval. | G4, N2 | A | A merge attempt without a valid approval 3 is rejected. |
| FR-023 | The factory must only record approvals that a human has given. | G4, P3 | A | No agent and no automatic step can create an approval. |
| FR-024 | A rejection must have a reason, and the reason must flow into the next attempt. | G4, J8 | B | The work order of the next attempt contains the reason for the rejection. |
| FR-025 | If an approved state changes afterwards, the approval must lapse and the factory must stop. | G4, P2, section 9 | B | After a change to an approved file, the status is "stale" and dependent work waits. |
| FR-026 | Exceptions – skipping a check, lowering the process level, raising the budget, loosening a tolerance – may only be granted by a human, with a reason. | G4, section 9 | B | Every exception is recorded with person and reason. Without a reason it is not accepted. |
| FR-027 | Every decision brief must have the same form: occasion, options, recommendation with reason, evidence, consequences with risks and cost, consequence of not deciding. | G4, P3, section 9 | B | Every brief contains all six parts. For a real choice, it contains at least two options. |
| FR-028 | Without a human's answer, the work must wait. The factory never decides on a human's behalf. | G4, N2 | A | An unanswered question or approval stays open, however long. |
| FR-029 | The factory must make routine decisions within an approved plan independently and log them. | G4, section 9 | B | Order of tasks, retry after an infrastructure error, and model choice for simple steps appear in the log and create no question. |

## 3. Design and Planning

| ID | Requirement | Source | Stage | Verification criterion |
| --- | --- | --- | --- | --- |
| FR-040 | The Architect role must derive components, interfaces, and decision briefs from the approved requirements. | G4, J4 | B | For the truss calculator, components and interfaces exist as project files. |
| FR-041 | The Planner role must plan tasks with order and test obligations. | G1, J4 | B | Every task names the requirements it implements and the acceptance tests it must pass. |
| FR-042 | The Test Designer role must write acceptance tests from the approved acceptance criteria before implementation. | G3, P10, J4 | B | Every acceptance criterion is assigned to at least one acceptance test before the first task starts. In stage A, a human writes the acceptance test. |
| FR-043 | The roles and their sequence must be defined by the factory and must not require configuration per project. | N6, section 3 | B | A project start requires no configuration of roles or prompts. |
| FR-044 | Roles must hand over their work through artifacts, not through free conversations among themselves. | N6, P1, section 3 | B | Every handover between two roles is traceable as a file in the project repository. |

## 4. Implementation

| ID | Requirement | Source | Stage | Verification criterion |
| --- | --- | --- | --- | --- |
| FR-060 | The factory must create a work order from an approved task and start the coding agent with it automatically. | G6, J6 | A | One command starts the agent in the cloud environment, without further input. |
| FR-061 | Every task must be implemented on its own branch. | G1, G4, J6 | A | After implementation, exactly one branch exists per task. |
| FR-062 | The implementing agent may add its own tests. | G3, section 9 | A | Additional tests on the task branch do not lead to a blocker. |
| FR-063 | The factory must detect when an agent has changed something outside its allowed area, and then stop. | G3, G4, section 9 | B | A prepared change outside the allowed area creates a blocker. The protection of the acceptance tests already applies from stage A, see SR-020. |
| FR-064 | The factory must work through several tasks of a plan one after another. | G4, J6 | B | A plan with at least three tasks runs without intervention until the next approval or blocker. |
| FR-065 | If a new dependency becomes necessary, the factory must stop and ask. | G4, section 9 | B | A new dependency on the task branch without approval creates a question. |

## 5. Verification and Evidence

| ID | Requirement | Source | Stage | Verification criterion |
| --- | --- | --- | --- | --- |
| FR-080 | The Verifier role must run acceptance tests and checks in an independent environment, without AI judgement. | G3, J6 | A | The verification result is produced in a CI run. The requirements on independence are in SR-020 and SR-021. |
| FR-081 | Evidence must only arise from a verification run that was actually executed. | G3 | A | Every piece of evidence refers to a verification run. Evidence without a run cannot be created. |
| FR-082 | The factory must never report "works" without executed evidence. | G3 | A | The status "verified" appears only when passed evidence exists, see DR-020. |
| FR-083 | After a failed verification, the factory must stop and ask. | G4, section 9 | A | A failed verification run creates a blocker and no new attempt. |
| FR-084 | If a check cannot be executed, the factory must stop and ask. | G3, section 9 | B | A check that cannot be executed does not count as passed and creates a blocker. |
| FR-085 | The project profile must define what "verified" means for a project type. | P7 | B | The profile "engineering tool" names the checks that must pass for the status "verified". |

## 6. Review

| ID | Requirement | Source | Stage | Verification criterion |
| --- | --- | --- | --- | --- |
| FR-100 | For every change, the Reviewer role must show in one view: what was changed, which requirements are affected, which tests passed, what is not yet proven, and which risks stand out. | G1, G4, J7 | B | The brief for approval 3 contains all five items. |

## 7. Traceability and Changes

| ID | Requirement | Source | Stage | Verification criterion |
| --- | --- | --- | --- | --- |
| FR-120 | One command must show the chain from the requirement through the test to the evidence. | G1 | A | For the requirement of the walking skeleton, the command shows requirement, acceptance test, and evidence. |
| FR-121 | Traceability must include the implementing code and work in both directions. | G1 | B | From a requirement one reaches code and evidence; from a code location or a piece of evidence one gets back to the requirement. |
| FR-122 | Before a change, the factory must show which requirements, interfaces, components, and tests are affected and which are not. | G5, J9 | B | For a prepared change to the truss calculator, the list exists before any file is changed. |
| FR-123 | The change impact preview must use recorded links and links read from the code. | G5, section 10 | B | For every hit, the preview states which of the two sources it comes from. |

## 8. Status, Inbox, and Cost

| ID | Requirement | Source | Stage | Verification criterion |
| --- | --- | --- | --- | --- |
| FR-140 | There must be an inbox for decisions with three kinds of entries: questions, approvals, blockers. | G4, G8, section 9 | B | Every stop according to section 9 appears as exactly one entry of one of the three kinds. |
| FR-141 | The inbox must show the entries of all projects in one place. | G8 | C | Entries from two projects appear in the same view. |
| FR-142 | The factory must only contact the human for a question, a blocker, or a result awaiting approval. | G4, J6 | C | During an undisturbed run, no notification is created. |
| FR-143 | Every model call must be logged with its cost, attributable to step, task, and project. | G7, C4 | MVP | The total of the log matches the provider's bill. |
| FR-144 | A budget per project must be enforced: at the limit, the factory stops and asks. | G7, section 9 | MVP | A run with too small a budget ends with a blocker and does not exceed the limit. |
| FR-145 | The active human time and the lead time per change must be recorded. | G7, S7 | D | Both values are available for each of the four comparison changes. |

## 9. Command Center

| ID | Requirement | Source | Stage | Verification criterion |
| --- | --- | --- | --- | --- |
| FR-160 | The command center must have five views: portfolio, workflow of a project, inbox with review, traceability & evidence, cost. | G8 | C | All five views are reachable in the browser and show data of the truss calculator. |
| FR-161 | Every representation must show real state: engineering status from project files and verification runs, operation from the operational state. | P9, P1 | C | Every displayed value can be traced back to a project file, a verification run, or an entry of the operational state. |
| FR-162 | It must be possible to give approvals, rejections, and answers to questions in the command center. | G4, G8 | C | An invited person goes through J1 to J9 in the browser. |
| FR-163 | It must be possible to manage several projects side by side, with separate tasks, costs, decisions, and artifacts. | G8, section 6 | C | Two projects appear separately in the portfolio. No artifact of one is visible in the other. |

## 10. Noted for After the MVP

These points are in the vision but explicitly not in the MVP. They receive an ID as soon as they are scheduled.

- Return after a break (J10): a view showing what is done and proven, what is open, and what is waiting.
- Further project types and the adoption of existing repositories.
- Further coding agents and interactive operation in one's own editor.
- Diagnoser and automatic correction attempts; stop only after two failed correction attempts.
- Knowledge base and learning across projects.
- Team communication and addressing a role directly.
- Agent team graph and data flow view.
- Several simultaneous runs.
- Three process levels that adapt the effort to the project (P4).
