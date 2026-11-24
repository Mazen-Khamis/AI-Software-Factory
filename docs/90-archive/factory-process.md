# Factory Process

> Archived on 24 Nov 2026. Written before the vision reached version 1.0; superseded by the requirements under `docs/02-requirements/` and the architecture under `docs/03-architecture/`. Links in this file may point to documents that no longer exist.

| | |
|---|---|
| **Status** | Draft – conceptual; not validated |
| **Scope of this document** | How the Agentic Software Factory is intended to operate: workflow, agent roles, quality gates, and human oversight. |
| **Related documents** | [Vision](../01-vision/vision.md) · [Technology Evaluation](../00-research/technology-evaluation.md) · [Architecture Decisions](../03-architecture/architecture-decisions.md) · [Benchmark Plan](../05-evaluation/benchmark-plan.md) |

Statement labels are defined in the [documentation conventions](../../README.md#documentation-conventions).

> **Important:** This document describes an intended process at a conceptual level. Everything in it is a **Proposal** unless labelled otherwise. It does not describe an implemented system, and it deliberately avoids prescribing technologies; those are subject to the [architecture decisions](../03-architecture/architecture-decisions.md).

## Software Factory Operating Model

The factory is operated as a platform that serves multiple independent target projects.

- **Platform level** – shared process definitions, agent roles, tooling, and quality standards that apply to all target projects.
- **Project level** – project-specific goals, context, configuration, and constraints for one target project.

Work enters the factory as goals or requirements from a human operator, is processed by agents according to the workflow below, and leaves the factory as verified changes to a target project.

**Open Question:** Which elements are fixed at platform level, and which may be customized per target project?

## End-to-End Development Workflow

The proposed workflow consists of the following phases. Each phase produces a defined output that is the input to the next.

| # | Phase | Purpose | Output |
|---|-------|---------|--------|
| 1 | Intake | Capture and clarify the goal or requirement. | Agreed task definition with acceptance criteria. |
| 2 | Planning | Analyse the target project and decompose the work. | Plan with tasks and dependencies. |
| 3 | Implementation | Produce the changes. | Proposed changes. |
| 4 | Verification | Check the changes against the acceptance criteria and quality gates. | Verification results. |
| 5 | Review and approval | Obtain the required review and approval. | Approved or rejected changes. |
| 6 | Integration | Integrate approved changes into the target project. | Integrated changes. |
| 7 | Retrospective | Record outcomes and lessons learned. | Measurements and improvement input. |

Phases 3 and 4 are expected to iterate until the changes pass verification or an escalation condition is met (see [Error Handling and Iteration](#error-handling-and-iteration)).

## Agent Roles and Responsibilities

The roles below are **candidate roles** that describe responsibilities, not a confirmed set of agents. Whether these responsibilities are best assigned to one agent or to several is an **Open Question** to be answered by the [single-agent vs. multi-agent comparison](../05-evaluation/benchmark-plan.md#single-agent-vs-multi-agent-comparison).

| Candidate role | Responsibility |
|----------------|----------------|
| Coordinator | Manages the workflow, assigns tasks, and tracks progress. |
| Planner | Analyses requirements and decomposes work into tasks. |
| Implementer | Produces code and other changes. |
| Verifier | Tests and checks changes against acceptance criteria. |
| Reviewer | Assesses changes for quality, maintainability, and risk. |
| Integrator | Prepares and performs integration into the target project. |

The human operator is not an agent role; human responsibilities are described under [Human Oversight and Approval](#human-oversight-and-approval).

## Task Decomposition and Delegation

Proposed principles:

1. Each task has a clear objective, defined inputs, and verifiable acceptance criteria.
2. Tasks are sized so that they can be completed and verified independently.
3. Dependencies between tasks are explicit.
4. A delegated task carries the context required to complete it; the receiving agent is not expected to infer missing requirements.
5. Responsibility for the result remains traceable to the delegating party.

`TBD` – Task specification format, sizing guidelines, and the rules for parallel execution.

## Agent Communication

Proposed principles:

1. Agents exchange information through structured, recorded hand-offs rather than through implicit shared state.
2. A hand-off states what was done, what was verified, and what remains open.
3. Communication is traceable so that it can be inspected and evaluated afterwards.

`TBD` – Communication mechanism, message formats, and shared artefacts. These depend on findings on [multi-agent frameworks](../00-research/technology-evaluation.md#multi-agent-frameworks) and [context engineering and memory](../00-research/technology-evaluation.md#context-engineering-and-memory).

## Development and Integration Workflow

Proposed principles:

1. All changes are made under version control and are attributable to a task.
2. Work on a task is isolated from other work until it has passed verification and approval.
3. Integration into a target project's main line happens only through a reviewable change.
4. The target project's existing conventions and tooling take precedence over factory defaults.

`TBD` – Branching model, isolation mechanism, commit and change-request conventions, and integration with CI/CD. These depend on findings on [software engineering tools](../00-research/technology-evaluation.md#software-engineering-tools).

## Verification and Quality Gates

A quality gate is a defined check that must pass before work proceeds to the next phase. Proposed gates:

| Gate | Applied after | Checks (to be specified) |
|------|---------------|--------------------------|
| Task definition gate | Intake | Task is unambiguous and has acceptance criteria. |
| Plan gate | Planning | Plan is complete, feasible, and consistent with the task. |
| Change gate | Implementation | Changes build and pass automated checks. |
| Acceptance gate | Verification | Acceptance criteria are demonstrably met. |
| Approval gate | Review and approval | Required reviews and approvals have been given. |

Proposed principles:

- Verification relies on objective, reproducible signals wherever possible.
- The party that verifies a change is independent of the party that produced it.
- A result is reported as verified only if the verification was actually performed.

`TBD` – Concrete checks, thresholds, and which gates are automated, agent-performed, or human-performed.

## Error Handling and Iteration

Proposed principles:

1. Failed verification returns the work to implementation together with the failure evidence.
2. Iteration is bounded; limits prevent unproductive loops and uncontrolled cost.
3. When a limit is reached, or an agent cannot proceed, the work is escalated to a human operator with a summary of what was attempted.
4. Failures are recorded and classified so that they can be analysed.

`TBD` – Iteration limits, escalation conditions, failure classification, and recovery from interrupted work.

## Human Oversight and Approval

Proposed principles:

1. Human operators set goals and priorities.
2. Human operators can inspect the state and history of any task.
3. Human operators can pause, redirect, or stop work at any time.
4. Defined actions require explicit human approval before they are carried out.

Candidate approval points (to be confirmed):

- Acceptance of the task definition.
- Acceptance of the plan for tasks above a defined risk or size.
- Integration of changes into a target project.
- Any action that is irreversible or affects systems outside the target project.

**Open Question:** Which approval points are mandatory, and which depend on task risk? This relates to the autonomy question in the [vision](../01-vision/vision.md#open-questions).

## Continuous Improvement

The factory's own process is subject to measurement and improvement.

1. Each task produces measurements as defined in the [benchmark plan](../05-evaluation/benchmark-plan.md#performance-and-quality-metrics).
2. Outcomes and failures are reviewed periodically.
3. Process changes are treated as hypotheses and evaluated against a baseline before being adopted.
4. Changes with architectural impact are recorded in the [architecture decision register](../03-architecture/architecture-decisions.md#architecture-decision-register).

`TBD` – Review cadence, responsibilities, and how lessons learned are retained and reused.
