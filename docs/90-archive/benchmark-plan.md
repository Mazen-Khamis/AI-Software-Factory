# Benchmark Plan

> Archived on 24 Nov 2026. Written before the vision reached version 1.0; superseded by the requirements under `docs/02-requirements/` and the architecture under `docs/03-architecture/`. Links in this file may point to documents that no longer exist.

| | |
|---|---|
| **Status** | Draft – no benchmarks have been run |
| **Scope of this document** | How technologies, architectures, and process variants of the Agentic Software Factory are evaluated, measured, and accepted. |
| **Related documents** | [Vision](../01-vision/vision.md) · [Technology Evaluation](../00-research/technology-evaluation.md) · [Architecture Decisions](../03-architecture/architecture-decisions.md) · [Factory Process](../04-engineering-process/factory-process.md) |

Statement labels are defined in the [documentation conventions](../../README.md#documentation-conventions).

> **Important:** This document is a plan. No benchmark has been executed and no results exist. Everything in it is a **Proposal** unless labelled otherwise.

## Evaluation Objectives

1. Provide reproducible evidence for the [architecture decisions](../03-architecture/architecture-decisions.md).
2. Compare candidate technologies identified in the [technology evaluation](../00-research/technology-evaluation.md) under equal conditions.
3. Determine whether, and under which conditions, multi-agent setups outperform single-agent setups.
4. Establish a baseline against which later versions of the factory are measured.
5. Quantify the [success metrics of the vision](../01-vision/vision.md#success-metrics).

## Research Questions and Hypotheses

The following research questions (RQ) and hypotheses (H) are initial proposals. All hypotheses are untested.

| ID | Research question | Hypothesis (to be tested) |
|----|-------------------|---------------------------|
| RQ1 | Does a multi-agent setup achieve higher task success than a single-agent setup? | **H1:** The effect depends on task complexity; a benefit is expected for complex tasks rather than for simple ones. |
| RQ2 | What is the cost of multi-agent coordination? | **H2:** Multi-agent setups consume more resources per task than single-agent setups. |
| RQ3 | Do code intelligence tools improve agent performance? | **H3:** Structured code intelligence improves success on tasks in larger codebases compared to text search alone. |
| RQ4 | Does independent verification improve the quality of results? | **H4:** A separate verification step reduces the share of incorrect results reported as successful. |
| RQ5 | Do persistent context and memory improve performance over repeated work on the same target project? | **H5:** Retained project knowledge reduces the resources needed for later tasks. |

**Open Question:** Which research questions have priority for the first evaluation round?

## Benchmark Methodology

1. **Define** – specify the configurations under comparison, the tasks, and the metrics before any run.
2. **Baseline** – measure a simple reference configuration first.
3. **Execute** – run every configuration on the same tasks under the [experimental controls](#experimental-controls).
4. **Measure** – collect metrics automatically wherever possible.
5. **Analyse** – apply the [statistical analysis](#statistical-analysis) defined in advance.
6. **Decide** – compare the results with the [acceptance and decision criteria](#acceptance-and-decision-criteria).
7. **Report** – publish results, including negative and inconclusive ones.

Task sources under consideration:

- Established public benchmarks for software engineering agents (for example SWE-bench). Suitability is `TBD`.
- Custom tasks derived from the [use cases of the vision](../01-vision/vision.md#use-cases).

**Open Question:** What is the right balance between public benchmarks (comparability) and custom tasks (relevance)? Public tasks may be present in model training data, which must be taken into account.

## Benchmark Task Categories

| Category | Description |
|----------|-------------|
| Feature implementation | Implement specified functionality in an existing codebase. |
| Defect correction | Locate and fix a reported defect. |
| Refactoring | Improve structure without changing behaviour. |
| Test creation | Create or extend automated tests. |
| Documentation | Create or update technical documentation. |
| New project creation | Build a small project from requirements. |

Each task is to be classified by complexity (for example by number of files affected or required steps). The classification scheme, the number of tasks per category, and the task selection are `TBD`.

## Single-Agent vs. Multi-Agent Comparison

This comparison addresses RQ1 and RQ2 and informs the [single-agent vs. multi-agent trade-off](../03-architecture/architecture-decisions.md#key-technical-trade-offs).

| Aspect | Plan |
|--------|------|
| Configurations | One single-agent baseline and one or more multi-agent configurations based on the [candidate roles](../04-engineering-process/factory-process.md#agent-roles-and-responsibilities). Details `TBD`. |
| Held constant | Model, tools, tasks, task descriptions, and resource limits. |
| Varied | Number of agents, role assignment, and coordination pattern. |
| Compared on | Quality, success, cost, and time (see the metrics sections below). |

Fairness requirement: the single-agent baseline must be configured with the same care as the multi-agent configurations so that differences are attributable to the setup and not to tuning effort.

## Engineering Tool Evaluation

This evaluation addresses RQ3 to RQ5 and tests candidates from the [technology evaluation](../00-research/technology-evaluation.md).

Method: ablation. A reference configuration is run with and without the tool or technique under test, with all other factors held constant.

| Subject of evaluation | Compared against | Status |
|-----------------------|------------------|--------|
| Code intelligence tooling | Plain text search | `TBD` |
| Independent verification step | No separate verification | `TBD` |
| Persistent memory | No memory between tasks | `TBD` |
| Further candidates | `TBD` | `TBD` |

## Performance and Quality Metrics

Proposed metrics; exact definitions and measurement procedures are `TBD`.

| Metric | Description |
|--------|-------------|
| Task success rate | Share of tasks whose acceptance criteria are met, verified by objective checks. |
| Functional correctness | Share of predefined tests passed by the result. |
| Regression rate | Share of results that break previously working behaviour. |
| False-success rate | Share of results reported as successful that do not meet the acceptance criteria. |
| Code quality | Static analysis findings and maintainability indicators. |
| Human intervention rate | Number of human interventions required per task. |
| Time to completion | Elapsed time from task start to verified result. |
| Iteration count | Number of implementation–verification cycles per task. |

## Cost and Resource Measurements

| Measurement | Description |
|-------------|-------------|
| Token usage | Input and output tokens per task, per agent where applicable. |
| Monetary cost | Model and infrastructure cost per task. |
| Model calls | Number of model invocations per task. |
| Tool calls | Number of tool invocations per task. |
| Compute time | Execution time of tools and environments. |
| Cost per successful task | Total cost divided by the number of successfully completed tasks. |

Prices and model versions are recorded with each run, as both change over time.

## Experimental Controls

1. **Fixed versions** – models, frameworks, tools, and prompts are pinned and recorded.
2. **Identical inputs** – all configurations receive the same tasks and task descriptions.
3. **Equal limits** – time, iteration, and budget limits are identical or explicitly varied.
4. **Isolated environments** – each run starts from a clean, identical environment.
5. **Repeated runs** – each configuration is run several times per task to account for non-deterministic model behaviour. The number of repetitions is `TBD`.
6. **Automated scoring** – results are scored by predefined, objective checks; any human scoring follows a written rubric.
7. **Pre-specification** – configurations, metrics, and analysis are fixed before the runs.

Known threats to validity to be addressed: training-data contamination of public tasks, limited task sample size, model updates during the evaluation period, and unequal tuning effort between configurations.

## Statistical Analysis

- Report the distribution of results, including variability, and not only averages.
- Report effect sizes with confidence intervals.
- Use paired comparisons where configurations are run on the same tasks.
- Correct for multiple comparisons where several hypotheses are tested.
- State the sample size and justify it.

`TBD` – Specific tests, significance level, and minimum sample size. These are to be chosen once the task set and metrics are final.

## Acceptance and Decision Criteria

Results inform decisions as follows:

1. Decision thresholds are defined before the runs, not afterwards.
2. A more complex configuration is preferred over a simpler one only if it shows a relevant, statistically supported improvement that justifies its additional cost.
3. Inconclusive results do not justify a decision in favour of the more complex option.
4. Results are referenced in the corresponding ADR in the [architecture decision register](../03-architecture/architecture-decisions.md#architecture-decision-register).

`TBD` – Thresholds for a relevant improvement and for acceptable cost per successful task.

## Reporting and Reproducibility

Each evaluation is documented so that it can be repeated by a third party.

A report contains:

- The research questions and hypotheses addressed.
- The configurations, with all versions and settings.
- The task set and scoring procedure.
- Raw results, aggregated results, and the analysis.
- Deviations from this plan, limitations, and threats to validity.
- Conclusions, clearly separated from the measured results.

`TBD` – Storage location and format for reports, raw data, and run logs.
