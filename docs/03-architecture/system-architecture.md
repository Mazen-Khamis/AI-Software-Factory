# System Architecture

| | |
|---|---|
| **Status** | Draft – skeleton, content `TBD` |
| **Scope of this document** | System boundaries, components, interfaces, and information flows of the factory, and the minimal architecture for the first technical walking skeleton derived from them. |
| **Related documents** | [Vision](../01-vision/vision.md) · [Technology Evaluation](../00-research/technology-evaluation.md) · [Architecture Decisions](architecture-decisions.md) · [Factory Process](../04-engineering-process/factory-process.md) · [Benchmark Plan](../05-evaluation/benchmark-plan.md) |

Statement labels are defined in the [documentation conventions](../../README.md#documentation-conventions). Unless labelled otherwise, the content of this document is a **Proposal**.

This document describes the overall structure of the factory. Individual decisions are recorded as ADRs in [adr/](adr/); detailed formats, commands, and rules are specified in [spec/](spec/). Agent roles and the workflow are described in the [factory process](../04-engineering-process/factory-process.md) and are referenced here, not repeated.

## 1. System Boundaries

### 1.1 System Context

**Proposal:** At the highest level, the factory interacts with the following external parties and systems.

| External element | Interaction with the factory |
|------------------|------------------------------|
| Human operators | Provide goals, review results, and give approvals. |
| Target project repositories | Source of code and destination of changes. |
| Model providers | Supply the models that drive agents. |
| Engineering tools | Version control, CI/CD, issue tracking, testing, and analysis. |
| Knowledge sources | Documentation, specifications, and other project context. |

A system context diagram is `TBD`.

### 1.2 Inside the System

What the factory itself is responsible for. `TBD`

### 1.3 Outside the System

What the factory deliberately does not do or own. `TBD`

### 1.4 Trust Boundaries

Where data or control crosses between trusted and untrusted parts (for example model output, target project content, external tools). `TBD`

## 2. Components

One row per component. Each component has a single responsibility and a defined owner of its data.

| ID | Component | Responsibility | Owns (data / state) | Depends on |
|----|-----------|----------------|---------------------|------------|
| C1 | `TBD` | `TBD` | `TBD` | `TBD` |

A component diagram is `TBD`.

## 3. Interfaces

### 3.1 External Interfaces

Interfaces between the factory and the external elements of section 1.1.

| ID | Between | Direction | Content | Form (CLI, file, API, …) | Specified in |
|----|---------|-----------|---------|--------------------------|--------------|
| X1 | `TBD` | `TBD` | `TBD` | `TBD` | `TBD` |

### 3.2 Internal Interfaces

Interfaces between the components of section 2.

| ID | From | To | Content | Form | Specified in |
|----|------|----|---------|------|--------------|
| I1 | `TBD` | `TBD` | `TBD` | `TBD` | `TBD` |

## 4. Information Flows

### 4.1 Main Flow

The path of one piece of work from human goal to verified result, step by step, naming the components and interfaces involved. `TBD`

### 4.2 Data and Artifacts

| Artifact | Created by | Consumed by | Stored where | Format |
|----------|------------|-------------|--------------|--------|
| `TBD` | `TBD` | `TBD` | `TBD` | `TBD` |

### 4.3 Control and Approval Flow

Where humans decide, approve, or stop, and what happens on failure. `TBD`

## 5. Minimal Architecture for the First Technical Walking Skeleton

Derived from sections 1–4: the smallest subset that runs end to end.

### 5.1 Goal of the Walking Skeleton

What it must demonstrate, and how success is checked. `TBD`

### 5.2 Included Components and Interfaces

| Element (ID) | Included | Simplification for the walking skeleton |
|--------------|----------|------------------------------------------|
| `TBD` | `TBD` | `TBD` |

### 5.3 Deliberately Excluded

What is left out, and at which later stage it is added. `TBD`

### 5.4 End-to-End Scenario

The single concrete scenario the walking skeleton executes. `TBD`

## 6. Open Questions

- `TBD`
