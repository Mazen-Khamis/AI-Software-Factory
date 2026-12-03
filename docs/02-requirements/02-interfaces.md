# Interface Requirements (IR)

Status: Draft 9, 24 Nov 2026. Structure, rules, and stages are described in the [overview](README.md). Sources refer to the [vision](../01-vision/vision.md).

This file states which interfaces must exist and what they provide. What they look like in detail is defined by the specifications under `docs/03-architecture/spec/`.

Stage A is worked out. The requirements of later stages have their stage and method assigned; their wording is worked out when their stage is next.

## 1. Coding Agent

| ID | Requirement | Source | Stage | State | Verification criterion |
| --- | --- | --- | --- | --- | --- |
| IR-001 | Coding agents must be connected through a standardised adapter interface. | G6, N1, R3 | A | active | Inspection: The core contains no call to a coding agent outside the adapter interface. Test: Replacing the adapter of IR-003 by the test adapter requires no change to the core. |
| IR-002 | An agent must count as supported only if its adapter passes the conformance tests of the adapter interface. | G6 | A | active | Test: Every existing adapter passes the same conformance tests on the release candidate of the stage. Passing them does not replace the demonstration of IR-003. |
| IR-003 | There must be an adapter for one coding agent that works with a model, and it must start this agent automatically in a cloud environment. | G6, C2 | A | active | Demonstration: The walking skeleton runs with this agent from the start command to the finished task branch without any manual step on the agent. Which agent it is, is an architecture decision. |
| IR-004 | There must be a test adapter that makes no model call, reproduces prepared behaviour, and passes the same conformance tests as the adapter of IR-003. | G6, C9 | A | active | Test: The test adapter passes the conformance tests without a model call. Test: It reproduces the failure cases that originate from the agent: a run that cannot be started, is interrupted, exceeds its time limit or cannot be found, and prepared changes on the task branch, including changes to protected files. Failure cases that originate elsewhere are tested where they arise. |
| IR-005 | Every agent run must have a unique identifier and, once its end is confirmed, exactly one outcome from a fixed set with the provenance of the run. | G2, G6 | A | active | Test: Every run receives a unique identifier. A run whose end is confirmed has exactly one of the outcomes defined in the specification, at least: completed, failed, interrupted. The outcomes "failed" and "interrupted" carry a machine-readable reason. An end that is not confirmed is not reported as an outcome. The provenance contains the fields defined in [03-data.md](03-data.md). |
| IR-006 | The adapter interface must enforce a configured time limit by requesting the termination of the run and reporting whether the termination was confirmed. | G4 via FR-066 | A | active | Test: A prepared run that exceeds its time limit triggers the termination. If the termination is confirmed, the run ends with the outcome "interrupted" and the reason "time limit". If it cannot be confirmed, the run is reported as unresolved (IR-007). |
| IR-007 | The adapter interface must report the current status of a run by its identifier, independently of the request that started it. | G4 via FR-066 and FR-146 | A | active | Test: For a prepared long-running run, the status can be retrieved while the run continues and after the start request has returned. Test: After a prepared loss of connection, the run is found again by its identifier. Test: If the status cannot be established, the run is reported as unresolved and not as ended. |
| IR-008 | The adapter interface must take the identifier of a run from the factory at the start and must not start a second run for an identifier that already exists. | G4 via FR-067 | A | active | Test: Two start requests with the same identifier lead to one run and name the same run. Test: Start requests with the same identifier that arrive at the same time lead to one run. Test: After a prepared loss of the answer to a start request, the run is found by its identifier (IR-007). |
| IR-010 | The adapter interface must identify its contract version and its capabilities so that the factory can reject an incompatible adapter. | G6 | later | active | Test: An adapter that declares an incompatible contract version or lacks a required capability is rejected with a reason before it executes a task. |

## 2. Operation

| ID | Requirement | Source | Stage | State | Verification criterion |
| --- | --- | --- | --- | --- | --- |
| IR-020 | Everything the factory can do at a stage must be operable through the command line, without the dashboard. | G8, R7, section 11 | A | active | Demonstration: Every operation needed to complete the stage is carried out through the command line, without a graphical interface. |
| IR-021 | Every action in the dashboard that changes state and every query behind a dashboard view must have an equivalent command. | G8, R6 | C | active | Test: Every state-changing action of the dashboard has a command that leads to the same state under the same authorisation. The data behind every view can be retrieved through a command. The presentation need not be the same. |
| IR-022 | The dashboard must be a web interface that is reachable at a public address in the hosted operating mode. | G8, C1 | C | active | Demonstration: An invited person reaches the dashboard in the browser without installing anything. |
| IR-023 | Coding agents must be able to reach the functions of the factory through an interface. | G6, R6 | later | active | Test: An agent connected through this interface can read status and traceability of a project. Inspection: The interface offers no operation that gives an approval or merges. |
| IR-024 | The dashboard must show changes to runs, verification results, costs and pending decisions without a manual reload. | G8, P9, J6 | C | active | Test: Prepared changes to a run, a verification result and a pending approval become visible in an open dashboard session within the documented update interval, without reload. The displayed values match the project files, the evidence or the operational state. |
| IR-025 | The local command center must be served by one command, `factory serve`, that listens on 127.0.0.1 only, answers reading requests (GET) only, and never signs, never writes a record and never calls GitHub. | G8, R7, P9 via RC-003 Draft 5 | A.1? | proposed | Test: The server is bound to 127.0.0.1 and has no option for another address; every route refuses POST, PUT, PATCH and DELETE; after every route was asked against a prepared project, the records branch is unchanged and no call of GitHub was made. |

## 3. External Services

| ID | Requirement | Source | Stage | State | Verification criterion |
| --- | --- | --- | --- | --- | --- |
| IR-040 | Model requests of the coding agent must use the access configured by its user, and provider, requested model, reported model and usage must be recorded for every run as the agent reports them. | C2, G2 | A | active | Test: In a real agent run, the run record names the provider, the requested model, the model the agent reported or "not reported", and the usage the agent reported or "not reported". A value entered by hand without a report of the agent does not count as reported. See RC-001. |
| IR-041 | The factory must support project repositories hosted on GitHub, with branches and merges through GitHub. | C2, P5 | A | active | Test: The walking skeleton creates the task branch and the merge in a repository on GitHub. |
| IR-042 | The verification run must be executable in GitHub Actions as the first verification environment, and the factory must be able to retrieve its result. | G3, C2, P5 | A | active | Test: The verification run of the walking skeleton is executed in GitHub Actions, and the factory retrieves its result. Which result counts as evidence is defined in FR-081. |
| IR-043 | The repository of the factory must provide a devcontainer that allows development and command-line operation of the factory in GitHub Codespaces. | C2, G2 | A | active | Test: A new codespace installs the documented dependencies, builds the factory and passes its tests without manual installation. After the credentials have been supplied in the documented way, the walking skeleton can be operated from its command line. |

## Specifications Required for Stage A

The specifications under `docs/03-architecture/spec/` define the contracts for the requirements above. They add no scope.

| Specification | Must define | For |
| --- | --- | --- |
| Adapter contract | Creation and identifier of a run; repeated start requests; link to the work order; status retrieval; outcomes with reasons; time limit, termination and its confirmation; behaviour when the status cannot be established; provenance; contract version; conformance tests | IR-001 to IR-008 |
| Command line | Commands of the stage-A run-through; inputs and results; error states and exit codes; identifiers of project, task, run, approval and evidence; behaviour when a command is repeated or blocked | IR-020, FR-146 |
| GitHub and CI | Repository and branch operations; link between task branch and work order; identification of a state; retrieval of verification runs and results; checks before a merge; effect of a changed target branch | IR-041, IR-042, FR-032, FR-081 |
| Model provider | Configuration; identification of provider and model; recording of what the agent reports about model and usage; behaviour when the provider is unavailable; usage data available for later cost logging | IR-040 |

## Open Points

- **Rows proposed with RC-003 Draft 5.** IR-025 carry the state `proposed` and the stage `A.1?`. Neither value is in the [overview](README.md) yet: stage A.1 exists only if RC-003 is approved (`docs/07-optimization/RC-003-stage-a1-draft-5.md`). No entry in `approvals.md` covers these rows; they are not in force and not in [coverage.md](coverage.md).
- **Which agent, and where it runs.** Which coding agent IR-003 means and what "cloud environment" is are architecture decisions. It was confirmed on 23 Nov 2026 that an agent may run unattended outside a codespace and that the team key may be a secret of a CI service (external constraint, C2 and C3 of the vision). Part 1 of experiment E1 showed that an agent run can be held to read rights in a job of GitHub Actions; see `docs/05-evaluation/experiments/E1-results-part-1.md`. Part 2 tries one agent at a time: start without interaction, handling of the key, usage data, limits, termination, and what the agent changes. It is run for each candidate when the agent is chosen, and its result is the basis of that decision. OpenCode is a candidate.
- **Development and execution environment are separate questions.** Codespaces is the supported development environment of the MVP (IR-043). It is not thereby the environment in which coding agents run.
- **Usage and model per run (IR-040).** Part 2 of experiment E1 showed that Claude Code reports model, tokens and an estimated cost, and that Codex reports tokens but no model and no cost. With a subscription no cost is billed per run. See `docs/05-evaluation/experiments/E1-results-part-2.md` and ADR-0007.
- **Run data.** [03-data.md](03-data.md) must define the identifiers and the stored data that IR-005, IR-007 and IR-008 need, and must keep the status of a run (running, ended, unresolved) apart from the status of a task (blocked, waiting for verification, waiting for approval). The adapter contract defines how they are exchanged.
- **Security.** Rights of the agent run, handling of credentials, authorisation of approvals and independence of the verification are defined in [05-security.md](05-security.md) and not repeated here. The integration with GitHub must support what FR-023, FR-032, FR-081, SR-007, SR-020, SR-021 and SR-024 require; the mechanism is an architecture decision. What is known about GitHub Actions so far is listed in the open points of [05-security.md](05-security.md).
- **One adapter contract in the MVP.** Stage A defines one versioned contract. Further adapters and the negotiation of capabilities (IR-010) are outside the MVP.
- **Cost of the conformance tests.** Against the adapter of IR-003 they need model calls. They run on the release candidate of a stage, not on every commit.
- **IR-043 and the constraints.** If [06-constraints.md](06-constraints.md) repeats IR-043, the constraint refers to IR-043.