# Technology Evaluation

> Archived on 24 Nov 2026. Written before the vision reached version 1.0; superseded by the requirements under `docs/02-requirements/` and the architecture under `docs/03-architecture/`. Links in this file may point to documents that no longer exist.

| | |
|---|---|
| **Status** | Draft – research not yet started |
| **Scope of this document** | Research plan and, once available, sourced findings on technologies relevant to the Agentic Software Factory. |
| **Related documents** | [Vision](../01-vision/vision.md) · [Architecture Decisions](../03-architecture/architecture-decisions.md) · [Factory Process](../04-engineering-process/factory-process.md) · [Benchmark Plan](../05-evaluation/benchmark-plan.md) |

Statement labels are defined in the [documentation conventions](../../README.md#documentation-conventions).

> **Important:** This document currently contains no research findings. Technologies named below are **candidates for evaluation only**. Their inclusion implies neither endorsement nor a verified assessment. Findings must be added with a source in [References](#references) and labelled as **Verified Fact**.

## Research Objectives

1. Establish an overview of the technologies available for building an agentic software engineering platform.
2. Identify which capabilities from the [vision](../01-vision/vision.md#core-platform-capabilities) can be covered by existing technologies.
3. Provide comparable, sourced evidence as input to the [architecture decisions](../03-architecture/architecture-decisions.md).
4. Identify candidates and questions that require empirical evaluation under the [benchmark plan](../05-evaluation/benchmark-plan.md).

## Research Methodology

The following methodology is a **Proposal**.

1. **Scoping** – define the questions to be answered for each technology category.
2. **Candidate identification** – collect candidates from primary sources (official documentation, repositories, papers).
3. **Screening** – apply inclusion criteria (for example maintenance activity, licence, documentation quality). Criteria are `TBD`.
4. **Assessment** – evaluate each remaining candidate against the common criteria in the [Comparative Technology Matrix](#comparative-technology-matrix).
5. **Hands-on verification** – where documentation is insufficient, verify claims through small, documented experiments.
6. **Recording** – record each finding with its source, access date, and the version assessed.

Source quality rules:

- Prefer primary sources over secondary summaries.
- Record the version and date for every assessment; this field changes quickly.
- Treat vendor claims as unverified until reproduced or independently confirmed.

## Technology Landscape

**Proposal:** The landscape is structured into the categories below, each covered by its own section.

| Category | Relevance to the factory |
|----------|--------------------------|
| [Multi-Agent Frameworks](#multi-agent-frameworks) | Orchestration and coordination of multiple agents. |
| [Autonomous Coding Agents](#autonomous-coding-agents) | Agents that perform software development tasks. |
| [Software Engineering Tools](#software-engineering-tools) | Tools that agents use or integrate with. |
| [Code Intelligence and Knowledge Graphs](#code-intelligence-and-knowledge-graphs) | Structured understanding of codebases. |
| [Context Engineering and Memory](#context-engineering-and-memory) | Supplying and retaining relevant information. |
| [Tool Integration and Agent Skills](#tool-integration-and-agent-skills) | Connecting agents to tools and reusable capabilities. |
| [Observability and Evaluation](#observability-and-evaluation) | Tracing, measuring, and assessing agent behaviour. |

Foundation model selection is treated as a cross-cutting concern. **Open Question:** Should model evaluation be a separate category?

## Multi-Agent Frameworks

**Questions to answer**

- Which orchestration patterns are supported (for example hierarchical, graph-based, conversational)?
- How are state, persistence, and recovery handled?
- How are human approval points supported?
- How strongly does the framework couple the factory to a specific model provider?

**Candidates for evaluation (unverified, non-exhaustive):** LangGraph, AutoGen, CrewAI, OpenAI Agents SDK, Claude Agent SDK.

**Findings:** `TBD`

## Autonomous Coding Agents

**Questions to answer**

- Which tasks can the agent complete autonomously, and with what reliability?
- Can the agent be run headlessly and embedded as a component of a larger system?
- How are permissions, sandboxing, and safety handled?
- What extension mechanisms exist?

**Candidates for evaluation (unverified, non-exhaustive):** Claude Code, OpenAI Codex, Aider, OpenHands, SWE-agent.

**Findings:** `TBD`

## Software Engineering Tools

**Questions to answer**

- Which existing engineering tools must the factory integrate with (version control, CI/CD, issue tracking, testing, static analysis, code review)?
- Which of them expose interfaces suitable for agent use?
- Which tools can serve as objective verification signals for quality gates?

**Candidates for evaluation:** `TBD`

**Findings:** `TBD`

## Code Intelligence and Knowledge Graphs

**Questions to answer**

- Which approaches exist for giving agents a structured understanding of a codebase (for example syntax-tree analysis, language servers, semantic indexing, code knowledge graphs)?
- How do they scale with codebase size, and how are they kept up to date?
- Is there evidence that they improve agent task performance compared to plain text search?

**Candidates for evaluation:** `TBD`

**Findings:** `TBD`

## Context Engineering and Memory

**Questions to answer**

- How should relevant context be selected, compressed, and provided to agents?
- Which approaches exist for short-term, long-term, and cross-project memory?
- How is the isolation of knowledge between independent target projects ensured?
- How is stale or incorrect memory detected and corrected?

**Candidates for evaluation:** `TBD`

**Findings:** `TBD`

## Tool Integration and Agent Skills

**Questions to answer**

- Which standards and mechanisms exist for connecting agents to tools?
- How can reusable agent capabilities be packaged, versioned, and shared across target projects?
- How are tool permissions and security boundaries enforced?

**Candidates for evaluation (unverified, non-exhaustive):** Model Context Protocol (MCP), framework-native tool or function calling, packaged agent skills.

**Findings:** `TBD`

## Observability and Evaluation

**Questions to answer**

- How can agent runs be traced, inspected, and replayed?
- How are cost, latency, and token usage recorded?
- Which evaluation tools and public benchmarks are suitable for the [benchmark plan](../05-evaluation/benchmark-plan.md)?

**Candidates for evaluation:** `TBD`

**Findings:** `TBD`

## Comparative Technology Matrix

To be completed per category once assessments are available. Proposed common criteria:

| Criterion | Description |
|-----------|-------------|
| Capability fit | Coverage of the required platform capabilities. |
| Maturity | Stability, release history, and maintenance activity. |
| Extensibility | Ability to adapt and extend for factory needs. |
| Interoperability | Integration with other tools; degree of lock-in. |
| Licence and cost | Licence terms and expected operating cost. |
| Security and control | Permission model, sandboxing, and data handling. |
| Observability | Support for tracing and measurement. |
| Documentation and community | Quality of documentation and available support. |

Matrix template:

| Technology | Version assessed | Capability fit | Maturity | Extensibility | Interoperability | Licence and cost | Security and control | Observability | Sources |
|------------|------------------|----------------|----------|---------------|------------------|------------------|----------------------|---------------|---------|
| `TBD` | `TBD` | `TBD` | `TBD` | `TBD` | `TBD` | `TBD` | `TBD` | `TBD` | `TBD` |

The rating scale is `TBD`. Criteria and their weighting must be aligned with the [technology decision criteria](../03-architecture/architecture-decisions.md#technology-decision-criteria).

## Build vs. Reuse vs. Integrate

For each platform capability, one of the following strategies is to be recommended on the basis of the findings:

- **Build** – develop the capability as part of the factory.
- **Reuse** – adopt an existing technology as-is.
- **Integrate** – combine existing technologies behind a factory-owned interface.

| Platform capability | Recommended strategy | Rationale | Evidence |
|---------------------|----------------------|-----------|----------|
| Project onboarding | `TBD` | `TBD` | `TBD` |
| Task intake and planning | `TBD` | `TBD` | `TBD` |
| Agent orchestration | `TBD` | `TBD` | `TBD` |
| Context and knowledge management | `TBD` | `TBD` | `TBD` |
| Tool integration | `TBD` | `TBD` | `TBD` |
| Verification and quality gates | `TBD` | `TBD` | `TBD` |
| Human oversight | `TBD` | `TBD` | `TBD` |
| Observability and evaluation | `TBD` | `TBD` | `TBD` |

Recommendations made here are **Proposals**. They become **Decisions** only when recorded as ADRs in the [architecture decision register](../03-architecture/architecture-decisions.md#architecture-decision-register).

## Research Gaps and Open Questions

1. Screening criteria and rating scale for candidates are not yet defined.
2. Candidate lists for several categories are not yet compiled.
3. It is open whether foundation model selection is evaluated here or separately.
4. It is open which claims require hands-on verification rather than a documentation review.
5. Constraints from the [vision](../01-vision/vision.md#open-questions) (budget, hosting, licensing) that affect screening are unresolved.

## References

No sources have been recorded yet.

Proposed reference format:

```text
[ID] Author or organization. Title. Version or publication date. URL. Accessed YYYY-MM-DD.
```
