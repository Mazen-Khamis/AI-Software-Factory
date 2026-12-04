# Functional Requirements (FR)

Status: Draft 13, 23 Nov 2026. Structure, rules, and stages are described in the [overview](README.md). Sources refer to the [vision](../01-vision/vision.md).

Stage A is worked out. The requirements of stages B to D have their stage and method assigned; their wording is worked out when their stage is next.

**State** means content, not the identifier of a commit: the content of a defined set of artifacts, for example a requirement file, or the code and tests of a change. Records about a state – approvals, work orders, run records, evidence, blockers, decisions – are not part of the state they refer to. Two commits in which this content is identical are the same state. How a state is identified is defined in DR-005.

## 1. Project and Clarification

| ID | Requirement | Source | Stage | State | Verification criterion |
| --- | --- | --- | --- | --- | --- |
| FR-001 | It must be possible to create a project with a description of one paragraph. | G8, J1 | B | active | Test: One command with a description creates a project with the project files according to DR-001. |
| FR-002 | The factory must assign the matching project profile to a project or report that no supported profile matches. | P7, J1 | B | active | Test: For the description of the truss calculator, the profile "engineering tool" is assigned and shown. For a prepared description of an unsupported project type, the factory reports this and assigns no profile. |
| FR-003 | The factory must ask at most seven targeted clarifying questions about what the description leaves open. | G4, P3, J1 | B | active | Test: The number of clarifying questions per project start is never greater than seven. |
| FR-004 | On the answer "you decide", the factory must make an assumption and mark it as an assumption in the requirements. | G4, X4, J2 | B | active | Test: Every statement created this way carries the marker "assumption" in the requirement file. |
| FR-005 | The factory must write requirements with verifiable acceptance criteria. | G1, G3, J2 | B | active | Test: Every generated requirement has at least one acceptance criterion. |
| FR-006 | The factory must stop and ask when information is missing or requirements contradict each other. | G4, H1, H2 | B | active | Test: A prepared contradiction leads to a question in the inbox and not to a silent resolution. |
| FR-007 | The factory must refuse to work with a project file that does not conform to its format, and must name the file and the reason. | G1, P1 | A | active | Test: Prepared faulty versions of frame, requirement, task and approval each lead to a refusal that names file and reason; no run starts. |

## 2. Approvals and Decisions

| ID | Requirement | Source | Stage | State | Verification criterion |
| --- | --- | --- | --- | --- | --- |
| FR-020 | An approval must record who approved which exact state, and when. | G4, J3 | A | active | Test: The approval record names person and time and identifies the approved content so that it can be restored unchanged from the repository history. |
| FR-021 | There must be three approvals: requirements (1), plan and acceptance tests (2), merge of a change (3). | G4, J3, J5, J8 | B | active | Test: Without the preceding approval, the next step does not start. For stage A see FR-030. |
| FR-022 | The factory must never merge without approval. | G4, N2, X1, J8 | A | active | Test: A merge attempt without a valid approval for exactly this state of the change is rejected. |
| FR-023 | An approval must only count if an authorised human has given it. | G4, P3, X2 | A | active | Test: An approval is accepted only if its origin from an authorised human can be verified. A prepared record that carries the name of an authorised person but was not given by that person is not accepted. Inspection: The agent interface offers no operation that creates an approval. The means of proof are defined in [05-security.md](05-security.md). |
| FR-024 | A rejection must have a reason, and the reason must flow into the next attempt. | G4, J8 | B | active | Test: The work order of the next attempt contains the reason for the rejection. |
| FR-025 | If an approved state changes afterwards, the approval must lapse and the factory must stop. | G4, P2, H6 | B | active | Test: After a change to an approved file, the status is "stale" and dependent work waits. The validity of an approval at the gates already applies from stage A, see FR-031. |
| FR-026 | Exceptions – skipping a check, lowering the process level, raising the budget, loosening a tolerance – may only be granted by a human, with a reason. | G4, section 9 | B | active | Test: Every exception is recorded with person and reason. Without a reason it is not accepted. |
| FR-027 | Every decision brief must have the same form: occasion, options, recommendation with reason, evidence, consequences with risks and cost, consequence of not deciding. | G4, P3, section 9 | B | active | Test: Every brief contains all six parts. For a real choice, it contains at least two options. |
| FR-028 | Without a human's answer, the work must wait. | G4, N2 | A | active | Test: A pending approval is still pending after every automatic step has run again. Inspection: No time limit and no default answer exists that completes a pending approval, question or blocker. |
| FR-029 | The factory must make routine decisions within an approved plan independently and log them. | G4, section 9 | B | active | Test: Order of tasks, retry after an infrastructure error, and model choice for simple steps appear in the log and create no question. |
| FR-030 | The implementation of a task must only start when its requirement, its acceptance tests and the task itself are covered by a valid approval. | G3, G4, P10, R5, J5 | A | active | Test: For a prepared project in which one of the three is not covered by a valid approval, the start of the agent is rejected. One approval may cover all three. The work order records the approved states it starts from. |
| FR-031 | An approval must only be valid for the exact state it records. | G4, P2, H6 | A | active | Test: After a change to an approved file, the start of the agent (FR-030) and the merge (FR-022) are rejected until a new approval exists. |
| FR-032 | After the approval of a change, the factory must merge it so that the resulting state of the target branch is exactly the state that was verified and approved. | G3, G4, J8 | A | active | Test: After the merge, the state of the target branch is the state that was verified and approved. Records about that state do not count as a change. Test: If the target branch has changed since the verification, the merge is rejected until evidence and approval exist for the updated state. |
| FR-033 | A change must only be merged if passed evidence exists for exactly its state. | G3 | A | active | Test: A merge attempt for an approved change with missing or failed evidence is rejected. Test: A write to the target branch that goes around the factory is rejected, also when it is made with the rights the factory itself holds. Exceptions from stage B on: FR-026. |
| FR-034 | A human must be able to reject a change, and the rejection must be recorded with its reason. | G4, J8 | A | active | Test: After a rejection, a decision with person, time and reason exists as a record, nothing is merged, and the run is closed (FR-067). What happens with the reason afterwards is stated in FR-024. |

## 3. Design and Planning

| ID | Requirement | Source | Stage | State | Verification criterion |
| --- | --- | --- | --- | --- | --- |
| FR-040 | The Architect role must derive components, interfaces, and decision briefs from the approved requirements. | G4, J4 | B | active | Demonstration: For the truss calculator, components and interfaces exist as project files. |
| FR-041 | The Planner role must plan tasks with order and test obligations. | G1, J4 | B | active | Test: Every task names the requirements it implements and the acceptance tests it must pass. |
| FR-042 | The Test Designer role must write acceptance tests from the approved acceptance criteria before implementation. | G3, P10, J4 | B | active | Test: Every acceptance criterion is assigned to at least one acceptance test before the first task starts. |
| FR-043 | The roles and their sequence must be defined by the factory and must not require configuration per project. | N6, R1 | B | active | Demonstration: A project start requires no configuration of roles or prompts. |
| FR-044 | Roles must hand over their work through artifacts, not through free conversations among themselves. | P1, N6, R2 | B | active | Test: Every handover between two roles is traceable as a file in the project repository. |

## 4. Implementation

| ID | Requirement | Source | Stage | State | Verification criterion |
| --- | --- | --- | --- | --- | --- |
| FR-060 | The factory must create a work order from an approved task and start the coding agent with it automatically. | G6, J6 | A | active | Test: One command creates the work order for an approved task and starts the agent in the cloud environment, without further input. The content of the work order is defined in [03-data.md](03-data.md). |
| FR-061 | Every task must be implemented on its own branch. | G1, G4, J6 | A | active | Test: All commits of the agent for a task are on one branch that names the task, and the main branch is unchanged until the merge. |
| FR-062 | The factory must accept tests that the implementing agent adds. | G3, P10, section 9 | A | active | Test: Additional test files on the task branch create no blocker, and they do not count as evidence for a requirement. |
| FR-063 | The factory must detect when an agent has changed something outside its allowed area, and then stop. | G3, G4, H4 | B | active | Test: A prepared change outside the allowed area creates a blocker. The protection of the acceptance tests already applies from stage A, see SR-020. |
| FR-064 | The factory must work through several tasks of a plan one after another. | G4, J6 | B | active | Test: A plan with at least three tasks runs without intervention until the next approval or blocker. |
| FR-065 | If a new dependency becomes necessary, the factory must stop and ask. | G4, H7 | B | active | Test: A new dependency on the task branch without approval creates a question. |
| FR-066 | If an agent run does not finish, the factory must stop and ask. | G3, G4, H9 | A | active | Test: A prepared agent run that is interrupted or cannot be started ends in a blocker with its reason; nothing is verified or merged. The task can be started again only after the end of the run is confirmed, by the adapter or by a human with a reason. Automatic retries from stage B on: FR-029. |
| FR-067 | A task must have at most one open run at a time. | G1, section 11 | A | active | Test: A second start for a task whose run is still open is rejected. A repeated start request creates no second run, see IR-008. A run is open from its start until merge, rejection or blocker; a blocker closes it only when the end of the run is confirmed. |

## 5. Verification and Evidence

| ID | Requirement | Source | Stage | State | Verification criterion |
| --- | --- | --- | --- | --- | --- |
| FR-080 | The Verifier role must run acceptance tests and checks in an independent environment, without AI judgement. | G3, P10, R4, J6 | A | active | Test: The verification result comes from a CI run that makes no model call. Which run counts as evidence is defined in FR-081. The requirements on independence are in SR-020 and SR-021. |
| FR-081 | Evidence must only count if it is bound to the exact state of the implementation, the approved version of the acceptance tests, and a verification run whose definition the implementing agent could not change. | G3, P10, X3 | A | active | Test: Evidence for another state of the implementation is not accepted. Test: Evidence from a run with changed acceptance tests is not accepted. Test: A prepared task branch that changes the definition of the verification run, for example which tests are executed, does not lead to accepted evidence. Test: At the moment evidence is recorded, a record that refers to no run, or to a run that cannot be found, is not accepted. What the evidence record contains is defined in DR-022; that it stays valid afterwards is stated in DR-025. |
| FR-082 | The factory must show a requirement as verified only if passed evidence exists for the current state. | G3, P2, X5 | A | active | Test: Without passed evidence for the current state, the status is never "verified". The data and the derivation rule are defined in DR-020. |
| FR-083 | After a failed verification, the factory must stop and ask. | G4, H3 | A | active | Test: A prepared failing acceptance test leads to a blocker (FR-146); no new agent run starts and no merge is possible. |
| FR-084 | If a check cannot be executed, the factory must stop and ask. | G3, H8 | A | active | Test: A prepared verification run that fails for a technical reason counts neither as passed nor as failed and creates a blocker with its reason. |
| FR-085 | The project profile must define what "verified" means for a project type. | P7 | B | active | Inspection: The profile "engineering tool" names the checks that must pass for the status "verified". |

## 6. Review

| ID | Requirement | Source | Stage | State | Verification criterion |
| --- | --- | --- | --- | --- | --- |
| FR-100 | For every change, the Reviewer role must show in one view: what was changed, which requirements are affected, which tests passed, what is not yet proven, and which risks stand out. | G1, G4, J7 | B | active | Test: The brief for approval 3 contains all five items. |

## 7. Traceability and Changes

| ID | Requirement | Source | Stage | State | Verification criterion |
| --- | --- | --- | --- | --- | --- |
| FR-120 | One command must show the chain from the requirement through the test to the evidence. | G1, S3 | A | active | Test: For the requirement of the walking skeleton, the command shows requirement, acceptance test, and evidence, each with the state it refers to. |
| FR-121 | Traceability must include the implementing code and work in both directions. | G1 | B | active | Test: From a requirement one reaches code and evidence; from a code location or a piece of evidence one gets back to the requirement. |
| FR-122 | Before a change, the factory must show which requirements, interfaces, components, and tests are affected and which are not. | G5, J9 | B | active | Test: For a prepared change to the truss calculator, the list exists before any file is changed. |
| FR-123 | The change impact preview must use recorded links and links read from the code. | G5, section 10 | B | active | Test: For every hit, the preview states which of the two sources it comes from. |

## 8. Status, Inbox, and Cost

| ID | Requirement | Source | Stage | State | Verification criterion |
| --- | --- | --- | --- | --- | --- |
| FR-140 | There must be an inbox for decisions with three kinds of entries: questions, approvals, blockers. | G4, G8, section 9 | B | active | Test: Every stop according to section 9 appears as exactly one entry of one of the three kinds. |
| FR-141 | The inbox must show the entries of all projects in one place. | G8 | C | active | Demonstration: Entries from two projects appear in the same view. |
| FR-142 | The factory must only contact the human for a question, a blocker, or a result awaiting approval. | G4, J6 | C | active | Test: During an undisturbed run, no notification is created. |
| FR-143 | Every model call must be logged with its cost, attributable to step, task, and project. | G7, C4 | B | active | Measurement: The total of the log matches the provider's bill. |
| FR-144 | A budget per project must be enforced: at the limit, the factory stops and asks. | G7, H5 | B | active | Test: A run with too small a budget ends with a blocker and does not exceed the limit. |
| FR-145 | The active human time and the lead time per change must be recorded. | G7, S7 | D | active | Inspection: Both values are available for each of the four comparison changes. |
| FR-146 | One command must show which approvals are pending and which blockers exist, each with its reason. | G4, J6 | A | active | Test: After a failed verification, the command lists the blocker with its reason, from its record (DR-027). After a passed verification, it lists the pending approval of the change. |
| FR-147 | One command must show the state of a project in one answer: its requirements with their tasks and derived states, the latest runs with evidence, approval and required checks as recorded, what waits for the human, and one traffic light (blocked, attention, ok, unknown) with its reason, computed by the core by a documented rule from local records only. (Stage A.1, RC-003 Draft 5.) | G4, G8, P9 via RC-003 Draft 5 | A | active | Test: For prepared projects the command returns each of the four lights with the record its reason names; its JSON conforms to its schema; it runs without access to GitHub and without a key, and the records branch is unchanged afterwards. |
| FR-148 | A reading command must not repeat a check whose result cannot have changed. The result of a passed check of a record may be kept in a local cache outside the repository, under the commit that holds the record and the hash of the allowed signers and approvers it was checked against. A changed record, signers file or frame is checked again, a failed check is never kept, and a command that signs or writes a record checks every record itself. The cache is never committed and may be deleted at any time. (Stage A.1, RC-006.) | G3, P1 via SR-024 and RC-006 | A | active | Test: After a run that filled the cache, a record that was replaced by an unsigned one and a record whose signer was removed from the allowed signers are refused; a failed check leaves no entry; with the cache deleted or broken the same records are read; a command with a key writes no cache. |
| FR-149 | `factory overview` must also deliver, counted from the local records only: the number of items that wait for a decision; the number of evidence records per result and of records per kind; the durations of the runs that have a start and an end; the use over all run records, with the sum of the cost estimates and the number of runs that gave none; the latest run whose change is merged, with its passed evidence and its approval; and every record as an event with its time, its task, its run and the stage of the work it belongs to. A value that was not reported must never be counted as zero, and the sum of the estimates must be named an estimate, not a bill. (Stage A.1, RC-007.) | G8, P9 via FR-147, CR-009 and RC-007 | A | active | Test: For a project before its first run, after a passed verification and after a merge, the answer holds the sums, the events of all records with their task, run and stage, and the merged run with its evidence; a run without estimate is counted as such and adds nothing to the sum; a run with two models is counted once. |
| FR-150 | One reading command, `factory workflow`, must deliver for every task the seven stages of the work on it (requirement, task and acceptance tests, approval of the states, run of the coding agent, independent verification, approval of the change, merge), each with a state derived from the records: completed, active, waiting, blocked, failed or not yet supported. Each stage must name the records it was derived from and, where the human can act, the command and the key it needs; the blockers of a task and every run with agent, model as recorded, duration, use if reported and its trace of records must be part of the answer, and so must the agents the records name: the coding agent of each run record and the verification of each evidence record, and no agent that no record names. It must write nothing, use no key and never call GitHub, and no view may derive a state of a stage itself. (Stage A.1, RC-007.) | G3, G8, P9 via FR-120, FR-146 and RC-007 | A | active | Test: For one task from before its first approval to its merge, the states of the seven stages, their records, commands and keys are those the records imply at each step; a failed verification fails its stage, names its blocker and leaves the other task untouched; an open run, a rejection, an open and a decided blocker give the states of section 4.3 of command-line.md; the command writes nothing and runs without a key. |

## 9. Command Center

| ID | Requirement | Source | Stage | State | Verification criterion |
| --- | --- | --- | --- | --- | --- |
| FR-160 | The command center must have five views: portfolio, workflow of a project, inbox with review, traceability & evidence, cost. | G8 | C | active | Demonstration: All five views are reachable in the browser and show data of the truss calculator. |
| FR-161 | Every representation must show real state: engineering status from project files and verification runs, operation from the operational state. | P9, P1 | C | active | Inspection: Every displayed value can be traced back to a project file, a verification run, or an entry of the operational state. |
| FR-162 | It must be possible to give approvals, rejections, and answers to questions in the command center. | G4, G8 | C | active | Demonstration: An invited person goes through J1 to J9 in the browser. |
| FR-163 | It must be possible to manage several projects side by side, with separate tasks, costs, decisions, and artifacts. | G8, section 6 | C | active | Test: Two projects appear separately in the portfolio. No artifact of one is visible in the other. |
| FR-164 | A local command center must show four screens, read-only: overview, project, inbox and chain. Every screen must show a normal, an empty, a loading and an error state, show a value the core does not deliver as "not available", and compute no status of its own. No control may approve, sign or write a record. (Stage A.1, RC-003 Draft 5.) | G8, P9 via FR-161 and RC-003 Draft 5 | A | active | Demonstration: The four screens are opened against a project and against the fixtures of the contract, in each state. Inspection: Every status shown is a field of the answer of the core; the frontend sends no writing request. |
| FR-165 | The project screen must show the graph of the code of the project, read from a file that an external tool wrote without calling a model. The core must read the file through an adapter of its own that takes one known version of its form, refuses a file in which any part does not come from the code parser, and delivers nodes, links with their provenance, the version of the tool and the commit recorded with the file. The factory must never run the tool. Without a file the screen must say how a graph is made. (Stage A.1, RC-006.) | G8, P9 via FR-161 and RC-006 | A | active | Test: A cut of a real file of the tool is read into the form of the contract; a file of another version and a file with a part from a model are refused; without a file the answer says so and names the command. Inspection: no code of the factory starts the tool, and the package does not depend on it. |
| FR-166 | One command, `factory export --public FOLDER`, must write a static, read-only snapshot of the four screens of the command center that opens from the folder without a server and can be hosted anywhere. It must be refused, with nothing written, for a project whose confidentiality is not `open`. The snapshot must hold no key, no path of the machine it was made on and no configuration; a command must appear as text only, without a path and without a control; nothing in it may approve, sign or write. (Stage A.1, RC-006.) | G8, P9 via SR-040, FR-164 and RC-006 | A | active | Test: For a restricted and for a local-only project the command is refused and the folder does not exist; the export of an open project holds no absolute local path, no option that names a path or a key and nothing with the form of a secret, also when a source of its data holds one; its page loads no module and nothing from a server, and its answers conform to the schemas of the contract. Demonstration: The folder is opened in a browser from the disk. |
| FR-167 | The command center must be one workspace: a collapsible navigation (Mission Control, Projects, Workflows, Decisions, Evidence, Activity, Agents, Costs), a top bar with the traffic light of each project, an inspector that follows the selection, and a bottom panel. Mission Control must show what waits for the human, whether a run is open and, when none is, the latest merged change with its evidence, the sums of the core, and the records added since this browser last opened it; a section without data must say why. Every selection must have an address that survives reload and back, and a palette (Ctrl+K) must jump to any project, requirement, task, run or record and copy a command. Data access, application state, components and styling must be separate modules. The workspace stays read-only, and a public export holds no command and no next step. (Stage A.1, RC-007.) | G8, P9 via FR-164, FR-166 and RC-007 | A | active | Demonstration: In a browser at 1920x1080 and 1366x768, against a project and against the fixtures: the palette jumps to a run, the inspector shows it, reload and back keep the selection, and the second visit lists the records added since the first. Inspection: one module fetches, one module remembers, no control writes; every number shown is a field of an answer. Test: the export of an open project holds no command. |
| FR-168 | The command center must draw the workflow of each task as an interactive canvas: the stages from left to right, tasks grouped by requirement, a blocker under the stage it stopped, with zoom, pan, fit, selection and a filter by state. The inspector must follow the selection: a stage shows its records, its evidence, what failed and the next command with the key it needs; a run shows agent, model as recorded, outcome, duration, use if recorded and its trace; a decision shows its reason, the record it rests on, the command and the key. Selecting a run or a trace entry must highlight its stages, and a failed stage must be shown as failed without colouring other tasks. The graph of the code must be a tab of the project, drawn by module and opened per module. A tab `Ask` stays disabled until an assistant exists. The frontend must draw the states of the answer and compute none. (Stage A.1, RC-007.) | G8, P9 via FR-164, FR-165 and RC-007 | A | active | Demonstration: In a browser at 1920x1080 and 1366x768, against a project and the fixtures: a stage is selected and the inspector shows its records and command; a trace entry highlights its stage; a failed verification shows its blocker; the filter, zoom and fit work; a module of the graph opens. Inspection: the states and stages the canvas knows are exactly those of the core, and the canvas contains no rule over records. Test: the server adds only the project to the answer of the core. |
| FR-169 | The bottom panel of the command center must show a timeline of the records at their recorded times, the history of the verification, durations and counts, and cost and use; a chart must be drawn only from at least two records at different times, and otherwise one sentence must say why there is none. The screen Agents must list only the agents the records name, each of which can be inspected with its runs or evidence records. A person must reach each of these within three actions from the first screen: what waits for a decision, why a task is blocked, which evidence proves a run, what happened since the day before, and what the last change cost. (Stage A.1, RC-007.) | G8, P9 via FR-164, CR-009 and RC-007 | A | active | Demonstration: In a browser, against a project and against the fixtures, the five questions are walked and the actions counted; each takes at most three. A mark of the timeline selects its record; without two records the panel says why no chart is drawn. Inspection: the numbers of the panel are fields of `factory overview`; the agents are those of `factory workflow`. |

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

## Failure Cases of Stage A

Every case ends in a safe stop: nothing counts as verified, nothing is merged, and the reason is visible (FR-146). The table states no requirements of its own; it shows where each case is covered. Threats to security are listed in the threat model of [05-security.md](05-security.md).

| Case | Covered by |
| --- | --- |
| The agent run is interrupted, or the cloud environment cannot be reached | FR-066 |
| The end of an agent run cannot be confirmed | FR-066, FR-067, IR-006, IR-007 |
| The verification run fails for a technical reason | FR-084 |
| The verification fails | FR-083 |
| The agent changes a protected acceptance test | SR-020, FR-081 |
| The agent changes what the verification run executes | SR-020, SR-021, FR-081 |
| An approval becomes invalid after it was given | FR-031 |
| An approval or another record of unverifiable origin appears | FR-023, SR-006, SR-024 |
| A step is started twice, or the answer to a start request is lost | FR-067, IR-008 |
| The target branch changes between approval and merge | FR-032 |

## Open Points

- **FR-032, merge mechanism.** The requirement protects the content that results from the merge. How this is achieved is to be defined in the architecture and recorded as a decision under `docs/03-architecture/adr/`.
- **FR-143 and FR-144 are stage B.** In stage A the cost is bounded by SR-008: agent runs use a dedicated key of the model provider with a spending limit. When the two are worked out: one model call can exceed a limit, so the criterion of FR-144 needs a permitted overshoot; the provider's bill arrives with a delay, so the criterion of FR-143 needs a point in time and a tolerance.
- **FR-023 and FR-081 and the security requirements.** The division is: FR-023 and FR-081 state which approval and which evidence count. SR-006 and SR-024 state where approvals and records may come from. SR-020 and SR-021 state what the agent must not be able to change. Whether the platform can enforce this is an open point of [05-security.md](05-security.md).
- **FR-082 and DR-020.** FR-082 states the behaviour. DR-020 is to state only the data and the derivation rule. To be checked when [03-data.md](03-data.md) is reviewed.
- **FR-122 can give false certainty.** "Not affected" can only be stated for artifacts whose links are known. When stage B is worked out, the preview uses three states: affected, not affected, unknown. Draft 7 of the vision names the three states in G5 and J9.