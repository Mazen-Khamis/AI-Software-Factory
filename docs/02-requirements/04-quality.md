# Quality Requirements (QR)

Status: Draft 6, 24 Nov 2026. Structure, rules, and stages are described in the [overview](README.md). Sources refer to the [vision](../01-vision/vision.md).

Stage A is worked out. The requirements of later stages have their stage and method assigned; their wording is worked out when their stage is next.

The success criteria of the vision are treated in two ways:

- **S3, S4 and S6 are properties of the system.** They are required here. Their targets are preliminary assumptions, as in the vision.
- **S1, S2, S5 and S7 are outcomes of the comparison** between "agent alone" and "agent with factory". They are not required here. Required is that they are measured. Their targets are thresholds for the decision whether to continue, not pass conditions. The MVP is complete when the results exist, whatever they are (vision, section 11). How they are measured is described in the [benchmark plan](../90-archive/benchmark-plan.md).

## 1. Reproducibility

| ID | Requirement | Source | Stage | State | Verification criterion |
| --- | --- | --- | --- | --- | --- |
| QR-001 | For every state of a project for which evidence exists, build and verification must be repeatable from a fresh clone with one command and with the same verdict. | G2, S4 | A | active | Test: In a fresh clone of the walking skeleton, in the supported environment (IR-043), one command builds the project and runs the verification; every acceptance test gives the same verdict as in the evidence. It is not required that a model produces the same code again. The items the evidence must record for this are stated in DR-022. |
| QR-002 | A finished project must be rebuildable and verifiable from a fresh clone with one command, with the same verification result. | G2, S4 | A | removed | Covered by QR-001. |
| QR-003 | The run of the factory must be repeatable from a fresh clone and from the same initial state of the project, independently of the variability of the coding agent. | G2, section 11 | A | active | Test: With the test adapter and a fresh clone of the factory, the walking skeleton produces the expected decisions, records and verification results every time, following only the documented steps. Demonstration: With the agent of IR-003, the walking skeleton is executed twice from a fresh clone. Each execution ends either with the merge or with a correctly recorded blocker, and its decisions and records can be traced. At least one execution ends with the merge and thereby shows the complete path with the real agent. What is tested is the factory, not whether the model writes the same code twice. |

## 2. Traceability and Usability

| ID | Requirement | Source | Stage | State | Verification criterion |
| --- | --- | --- | --- | --- | --- |
| QR-020 | Someone who did not build a project must be able to trace a requirement to the passed evidence in under one minute. | G1, S3 | C | active | Measurement: Time taken by a person who does not know the project, for a sample of requirements and from a starting point that are fixed beforehand. Sample, starting point, protocol and the rule for when the measurement counts as passed are defined in the benchmark plan. |
| QR-021 | In the dashboard, it must be recognisable in under ten seconds which project needs a decision. | G8, S6 | C | active | Measurement: With a prepared set of projects of which one needs a decision, time from opening the dashboard until the person names that project. The set and the rule for when the measurement counts as passed are defined in the benchmark plan. |
| QR-022 | An invited person must be able to go through J1 to J9 without help. | G8, section 11 | C | active | Demonstration: One pass without a question to the operator. |
| QR-023 | The standard workflow must not require the human to configure agents, write prompts, map tests to requirements, or keep documentation up to date by hand. | N6, section 8 | B | active | Demonstration: None of these manual steps is needed in the pass J1 to J9. Reviewing and correcting what the factory wrote remains possible. |
| QR-024 | The interface must have a dark design that is readable and operable: sufficient contrast, no status conveyed by colour alone, and basic operation by keyboard. | G8, sections 5 and 11 | C | active | Inspection: Text and status indicators meet a contrast threshold named in the specification; every status has a label or symbol besides its colour; the pass J1 to J9 is possible by keyboard. That every representation shows real state is stated in FR-161. |
| QR-025 | On a project with at least 5 requirements and 50 records, `factory overview` must answer in under 5 seconds the first time and in under 1 second when nothing changed, and a repeated request to the local command center must be answered in under 100 milliseconds. (Stage A.1, RC-006.) | G8 via FR-147 and RC-006 | A | active | Measurement: The three times on the machine of the human, on the project named, recorded with the number of started processes. |
| QR-026 | With five registered projects of the size of QR-025, `factory portfolio` must answer in under 10 seconds the first time and in under 1 second when nothing changed, and the command center must show the registered projects within the update interval of IR-026 after one was added. (Stage B, step B.1, RC-012.) | G8, S6 via QR-021, QR-025 | B | active | Measurement: the three times on the machine of the human, with the projects named, recorded with the number of started processes. |

## 3. Comparison with an Agent Alone

| ID | Requirement | Source | Stage | State | Verification criterion |
| --- | --- | --- | --- | --- | --- |
| QR-040 | The cost must be measured for every attempt of the comparison, in both conditions, together with the outcome of the attempt. | G7, S5, C4 | D | active | Measurement: For every attempt, including unsuccessful ones, cost and outcome exist for both conditions, determined under equal conditions. The cost per accepted change is the cost of all attempts divided by the number of accepted changes. |
| QR-041 | The active human time and the lead time must be measured the same way for every attempt of the comparison, in both conditions. | G7, S7 | D | active | Measurement: For every attempt, including unsuccessful ones, both values exist for both conditions. The values per accepted change are computed as in QR-040. See FR-145. |
| QR-060 | Recall and precision of the change impact preview must be measured against a list of affected artifacts that is fixed before the run. | G5, S1 | D | active | Measurement: According to the vision, section 15: three runs per change and condition; the values per change and their mean are reported. |
| QR-061 | It must be measured, for both conditions, how often a change passes the hidden evaluation test set at the first attempt. | G3, S2 | D | active | Measurement: Four prepared changes, three runs per condition each. The evaluation test set is hidden from both conditions. |

## 4. Exchangeability and Simplicity

| ID | Requirement | Source | Stage | State | Verification criterion |
| --- | --- | --- | --- | --- | --- |
| QR-080 | It must be possible to exchange a coding agent without changing the core. | G6 | A | removed | Covered by IR-001 and IR-004. |
| QR-081 | The same core must run locally and hosted. | P6, C1, R7 | C | active | Test: The run succeeds locally and hosted with the same state of the code. |
| QR-082 | Every extension beyond the MVP must show its benefit in a measurement. | P8 | later | removed | Moved to [04-engineering-process](../04-engineering-process/). It is a rule for the development of the factory, not a property of the system. |

## Open Points

- **Initial state for QR-003.** The run merges a change into the project. A second run needs the same initial state again. How the project is reset – a fixture, a tag, a template repository – is an architecture decision.
- **Benchmark plan.** It must define: what counts as an attempt and as an accepted change; how cost and time of unsuccessful attempts enter the values per accepted change; what is reported if no change is accepted in a condition; sample, starting point and protocol for QR-020; the set of projects for QR-021; and for both, whether the target must hold in every single trial or in a stated share of the trials.
- **Overlap in stage D.** QR-041 and FR-145 say nearly the same. QR-040 depends on FR-143. To be merged when stage D is worked out, without defining the measurement twice.
- **Blockers that can be understood.** For every blocker, the human should see which step is affected, why the work stopped and which decision is needed. Stage A covers step and reason (FR-146, DR-027). Whether the needed decision becomes a requirement of its own or part of QR-022 is settled with the usability specification of stage C.
- **P8 has no requirement in this folder any more.** It is covered by the engineering process. To be noted in [coverage.md](coverage.md).