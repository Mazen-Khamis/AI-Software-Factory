# Quality Requirements (QR)

Status: Draft 1, 23 Nov 2026. Structure, rules, and stages are described in the [overview](README.md). Sources refer to the [vision](../01-vision/vision.md).

The targets from the success criteria S1 to S7 are marked as preliminary assumptions in the vision. The same applies here. How they are measured is described in the [benchmark plan](../05-evaluation/benchmark-plan.md).

## 1. Reproducibility

| ID | Requirement | Source | Stage | Verification criterion |
| --- | --- | --- | --- | --- |
| QR-001 | For every commit, build and verification must be repeatable with the same result: fixed environment, fixed seeds, recorded inputs. | G2 | A | Two verification runs of the same commit give the same result. It is not required that a model produces the same code again. |
| QR-002 | A finished project must be rebuildable and verifiable from a fresh clone with one command, with the same verification result. | G2, S4 | A | One command in a fresh clone ends with the same verification result as the original run. |
| QR-003 | The run of the factory must be repeatable from a fresh clone. | G2, section 11 | A | The walking skeleton succeeds twice in a row from a fresh clone. |

## 2. Traceability and Usability

| ID | Requirement | Source | Stage | Verification criterion |
| --- | --- | --- | --- | --- |
| QR-020 | Someone who did not build a project must be able to trace every requirement to the passed evidence in under one minute. | G1, S3 | C | Measured with a person who does not know the project. |
| QR-021 | In the dashboard, it must be recognisable in under ten seconds which project needs a decision. | G8, S6 | C | Measured from opening the dashboard. |
| QR-022 | An invited person must be able to go through J1 to J9 without help. | G8, section 11 | C | One pass without a question to the operator. |
| QR-023 | Operation must not require configuring agents, writing prompts, mapping tests to requirements, or maintaining documentation. | N6, section 8 | B | None of these manual steps occurs in the pass J1 to J9. |
| QR-024 | In the MVP, the interface must have a calm, dark design. The cinematic design is not required. | P9, section 11 | C | Visual inspection. No element of the interface is pure decoration. |

## 3. Effort and Cost

| ID | Requirement | Source | Stage | Verification criterion |
| --- | --- | --- | --- | --- |
| QR-040 | The cost per accepted change must be at most 1.5 times that of an agent alone. | G7, S5, C4 | D | Comparison on four prepared changes under equal conditions. |
| QR-041 | The active human time and the lead time per accepted change must each be at most 1.5 times. | G7, S7 | D | The same comparison; both values are measured the same way in both conditions. |

## 4. Effectiveness

| ID | Requirement | Source | Stage | Verification criterion |
| --- | --- | --- | --- | --- |
| QR-060 | The change impact preview must identify affected parts better than an agent alone: recall on average at least 0.15 higher. | G5, S1 | D | Measurement according to the vision, section 15; precision is reported alongside. |
| QR-061 | Changes must pass a hidden evaluation test set at the first attempt more often with the factory than without. | G3, S2 | D | Comparison on four prepared changes, three runs per condition each. |

## 5. Exchangeability and Simplicity

| ID | Requirement | Source | Stage | Verification criterion |
| --- | --- | --- | --- | --- |
| QR-080 | It must be possible to exchange a coding agent without changing the core. | G6 | MVP | The run succeeds with the test adapter in place of the OpenCode adapter, without any change outside the adapter. |
| QR-081 | The same core must run locally and hosted. | P6, C1, section 7 | C | The run succeeds locally and hosted with the same state of the code. |
| QR-082 | Every extension beyond the MVP must show its benefit in a measurement. | P8 | later | A measurement result exists for every extension before it stays. |
