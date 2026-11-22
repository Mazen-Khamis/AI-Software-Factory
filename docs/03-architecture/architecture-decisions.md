# Architecture Decisions

| | |
|---|---|
| **Status** | Draft – no decisions recorded |
| **Scope of this document** | Architecture objectives, principles, candidate architectures, and the register of architecture decisions. |
| **Related documents** | [Vision](../01-vision/vision.md) · [Technology Evaluation](../02-research/technology-evaluation.md) · [Factory Process](../04-engineering-process/factory-process.md) · [Benchmark Plan](../05-evaluation/benchmark-plan.md) |

Statement labels are defined in the [documentation conventions](../../README.md#documentation-conventions).

> **Important:** No architecture or technology decision has been made. Decisions are recorded only after the relevant research in the [technology evaluation](../02-research/technology-evaluation.md) and evaluation under the [benchmark plan](../05-evaluation/benchmark-plan.md) have been completed.

## Architecture Objectives

The architecture must enable the [goals of the vision](../01-vision/vision.md#goals-and-objectives). The following objectives are **Proposals**:

| ID | Objective | Supports goal |
|----|-----------|---------------|
| A1 | Serve multiple independent target projects with strict isolation between them. | G1 |
| A2 | Allow agents, models, and tools to be exchanged without redesigning the platform. | G1, G2 |
| A3 | Make verification an enforced part of the workflow rather than an optional step. | G3 |
| A4 | Provide defined points for human review, approval, and intervention. | G4 |
| A5 | Make all agent activity traceable and measurable. | G5, G6 |

## Architectural Principles

The following principles are **Proposals** and are to be confirmed or revised:

1. **Evidence before commitment** – decisions reference research findings or benchmark results.
2. **Separation of platform and project** – factory logic is independent of any single target project.
3. **Replaceable components** – dependencies on specific frameworks, models, and vendors are kept behind clear interfaces.
4. **Least privilege** – agents receive only the access required for their task.
5. **Observable by default** – actions, decisions, and costs are recorded.
6. **Human authority** – human operators can inspect, override, and stop the factory.
7. **Simplicity first** – additional agents or components are introduced only when a measurable benefit is shown.

## System Context

**Proposal:** At the highest level, the factory interacts with the following external parties and systems. Interfaces and boundaries are `TBD`.

| External element | Interaction with the factory |
|------------------|------------------------------|
| Human operators | Provide goals, review results, and give approvals. |
| Target project repositories | Source of code and destination of changes. |
| Model providers | Supply the models that drive agents. |
| Engineering tools | Version control, CI/CD, issue tracking, testing, and analysis. |
| Knowledge sources | Documentation, specifications, and other project context. |

A system context diagram is `TBD`.

## Candidate Architectures

No candidate architecture has been elaborated yet. Candidates are to be derived from the research findings and described using the following template:

| Field | Content |
|-------|---------|
| Name | Short identifier of the candidate. |
| Description | Structure, main components, and their interaction. |
| Addressed objectives | Which architecture objectives are covered, and how. |
| Strengths | Expected advantages, with evidence where available. |
| Weaknesses and risks | Expected disadvantages and uncertainties. |
| Evidence | References to research findings and benchmark results. |
| Status | Proposed, under evaluation, rejected, or selected. |

**Open Question:** Which architectural dimensions distinguish the candidates? Possible dimensions include single-agent versus multi-agent execution, centralized versus decentralized coordination, and the degree of reuse of existing agents and frameworks.

## Technology Decision Criteria

**Proposal:** Technologies and architectures are assessed against the criteria below. They are aligned with the [comparative technology matrix](../02-research/technology-evaluation.md#comparative-technology-matrix). Weighting is `TBD`.

| Criterion | Guiding question |
|-----------|------------------|
| Capability fit | Does it cover the required platform capabilities? |
| Measured effectiveness | What do benchmark results show for quality and success rate? |
| Cost and resource use | What does it cost to operate at the expected scale? |
| Maturity and maintenance | Is it stable and actively maintained? |
| Extensibility | Can it be adapted to the factory's needs? |
| Interoperability and lock-in | How difficult is it to replace later? |
| Security and control | Does it support least privilege, isolation, and oversight? |
| Observability | Can its behaviour be traced and measured? |
| Licence | Are the licence terms compatible with the project? |

## Architecture Decision Register

Individual decisions are recorded as Architecture Decision Records (ADRs) in the [adr/](adr/) directory.

### ADR Conventions

- **File name:** `ADR-NNNN-short-description.md`, with a four-digit sequential number and a lowercase, hyphenated description (for example `ADR-0001-short-description.md`).
- **Numbering:** numbers are assigned sequentially and never reused.
- **Immutability:** an accepted ADR is not rewritten. A changed decision is recorded in a new ADR that supersedes the earlier one.
- **Status values:** `Proposed`, `Accepted`, `Rejected`, `Deprecated`, `Superseded`.
- **Evidence requirement:** an ADR may only be set to `Accepted` if it references the supporting research findings or benchmark results.

### ADR Template

```markdown
# ADR-NNNN: Title

- **Status:** Proposed | Accepted | Rejected | Deprecated | Superseded by ADR-NNNN
- **Date:** YYYY-MM-DD
- **Deciders:** Names or roles

## Context

The problem, the forces at play, and the relevant constraints.

## Options Considered

The options that were evaluated, including the option of doing nothing.

## Decision

The chosen option.

## Rationale and Evidence

Why this option was chosen, with references to research findings and benchmark results.

## Consequences

Positive and negative effects, follow-up work, and new risks.
```

### Register

| ADR | Title | Status | Date |
|-----|-------|--------|------|
| – | No decisions have been recorded yet. | – | – |

## Key Technical Trade-offs

The trade-offs below are expected to shape the architecture. They are listed as topics for analysis; none has been resolved.

| Trade-off | Question to resolve |
|-----------|---------------------|
| Single-agent vs. multi-agent | Does coordination between several agents justify its additional cost and complexity? |
| Build vs. reuse vs. integrate | Which capabilities are developed, adopted, or wrapped? See the [build vs. reuse vs. integrate analysis](../02-research/technology-evaluation.md#build-vs-reuse-vs-integrate). |
| Autonomy vs. oversight | How much can agents do without human approval? |
| Flexibility vs. simplicity | How much abstraction is justified to keep components replaceable? |
| Quality vs. cost and time | How much verification is appropriate for which kind of task? |
| Shared knowledge vs. project isolation | What may be reused across target projects, and what must remain separate? |

## Open Architecture Questions

1. Which architectural dimensions define the candidate architectures?
2. What are the isolation requirements between target projects?
3. Where do agents execute, and how are their actions sandboxed?
4. How is state persisted, and how does the factory recover from interrupted work?
5. Which interfaces must be factory-owned to keep components replaceable?
6. How are the decision criteria weighted, and who approves an ADR?
7. Which constraints from the [vision](../01-vision/vision.md#open-questions) limit the solution space?
