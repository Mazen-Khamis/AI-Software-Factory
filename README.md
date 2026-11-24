# Agentic Software Factory

> **Current development status:** `Research & Architecture Exploration`
>
> No implementation exists yet. No technology or architecture decisions have been confirmed.

## Vision

The Agentic Software Factory is intended to be a reusable, AI-driven software engineering platform that plans, builds, verifies, and maintains software across multiple independent development projects, with humans retaining oversight of direction and approval.

The full vision is described in [docs/01-vision/vision.md](docs/01-vision/vision.md).

## Primary Objectives

1. **Reusability** – provide one platform that can be applied to many independent software projects rather than a per-project agent setup.
2. **Evidence-based design** – select technologies and architecture on the basis of documented research and reproducible benchmarks.
3. **Verifiable quality** – make verification and quality gates a first-class part of every workflow.
4. **Human oversight** – keep humans in control of goals, approvals, and risk-relevant decisions.
5. **Continuous improvement** – measure the factory's own performance and use the results to improve it.

## Scope

**In scope (current phase)**

- Defining the vision, goals, and success metrics.
- Systematic research and evaluation of relevant technologies.
- Exploring candidate architectures and recording decisions.
- Defining the engineering process the factory is expected to follow.
- Planning the benchmarks used to validate design choices.

**Out of scope (current phase)**

- Implementing the factory or any application code.
- Committing to specific frameworks, models, or vendors.

Detailed scope and non-goals are maintained in the [vision document](docs/01-vision/vision.md#16-non-goals).

## Documentation Overview

| # | Document | Purpose |
|---|----------|---------|
| 00 | [Course Assignment](docs/00-research/course-assignment.md) | What the pages of the course say, so that each course constraint of the vision can be confirmed or corrected. |
| 01 | [Vision](docs/01-vision/vision.md) | Why the project exists, what it aims to achieve, and how success is measured. |
| 02 | [Requirements](docs/02-requirements/README.md) | Verifiable requirements derived from the vision, split by category. |
| 03 | [Architecture Principles](docs/03-architecture/principles.md) | Reuse what works, build only what creates value, validate what is uncertain; every architecture decision refers to these principles. |
| 03 | [System Architecture](docs/03-architecture/system-architecture.md) | System boundaries, components, interfaces, information flows, and the minimal architecture for the first walking skeleton. |
| 03 | [Specifications](docs/03-architecture/spec/) | Contracts and formats that the requirements ask for; written so far: the record formats, the adapter contract, and GitHub and CI. |
| 03 | [Decision Records](docs/03-architecture/adr/) | Full decision records (ADR) for decisions that would be expensive or hard to reverse later. |
| 04 | [Rules from Requirements](docs/04-engineering-process/rules-from-requirements.md) | Rules for the development of the factory that were found while the requirements were reviewed; they are not properties of the system. |
| 04 | [Development Workflow](docs/04-engineering-process/development-workflow.md) | How the factory itself is developed: roles, work packages, pull requests, tests that name their requirement, CI. |
| 05 | [Experiment E1](docs/05-evaluation/experiments/E1-agent-execution-and-trust.md) | Whether GitHub can enforce the security requirements of stage A, and where the coding agent runs. |
| 06 | [Plan of Stage A](docs/06-backlog/stage-a-plan.md) | The work packages of the walking skeleton, with their requirements, tests and order. |

### Repository Layout

```text
.
├── README.md
├── 00-pitch/
├── docs/
│   ├── 00-research/
│   ├── 01-vision/
│   ├── 02-requirements/
│   ├── 03-architecture/
│   │   ├── adr/
│   │   └── spec/
│   ├── 04-engineering-process/
│   ├── 05-evaluation/
│   └── 06-backlog/
├── .devcontainer/   (development environment: Python 3.12, Git, GitHub CLI, Gitleaks)
├── src/             (the Python package `factory`)
├── tests/           (pytest tests; every test names its requirement)
├── tools/           (checks of the environment and of protected files)
└── .github/         (CI workflow `tests` with the jobs `tests` and `protected-files`)
```

### Documentation Conventions

All documents use the following labels to make the epistemic status of each statement explicit:

| Label | Meaning |
|-------|---------|
| **Verified Fact** | Supported by a cited source or a reproducible result. |
| **Assumption** | Taken as true for planning purposes; not yet verified. |
| **Hypothesis** | A testable claim to be confirmed or rejected by evaluation. |
| **Proposal** | A suggested approach that has not been accepted. |
| **Decision** | Confirmed and recorded in an Architecture Decision Record (ADR). |
| **Open Question** / `TBD` | Unresolved; requires research, discussion, or a decision. |

Unless a statement is explicitly labelled otherwise, content in the current phase should be read as a **Proposal**.

Terminology used across documents:

- **Factory** – the Agentic Software Factory platform as a whole.
- **Target project** – an independent software project that the factory works on.
- **Agent** – an AI-driven actor that performs tasks within the factory.
- **Human operator** – a person who directs, supervises, or approves the factory's work.

## Next Steps

1. Review and accept the decision records ADR-0002 to ADR-0006.
2. Confirm test 1.24 of experiment E1 on or after 2 Dec 2026.
3. Choose the coding agent: part 2 of experiment E1 for each candidate, then a decision record.
4. Write the four specifications under `docs/03-architecture/spec/`: adapter contract, command line, GitHub and CI, model provider.
5. Plan and build the walking skeleton of stage A.
