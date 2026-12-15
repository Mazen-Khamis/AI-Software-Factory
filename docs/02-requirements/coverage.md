# Coverage – Vision and Requirements

Status: Draft 3, 23 Nov 2026. Approvals are recorded in [approvals.md](approvals.md).

This file shows which requirements refer to which identifier of the [vision](../01-vision/vision.md), and where something is missing. It is derived from the six requirement files and is written again whenever they change. It states no requirements of its own.

Basis: vision version 1.1; [overview](README.md) draft 14; [01-functional.md](01-functional.md) draft 13; [02-interfaces.md](02-interfaces.md) draft 9; [03-data.md](03-data.md) draft 12; [04-quality.md](04-quality.md) draft 6; [05-security.md](05-security.md) draft 9; [06-constraints.md](06-constraints.md) draft 7.

Only requirements with the state "active" are counted. A requirement appears under every identifier its source names.

## 1. Numbers

| File | A | B | C | D | later | removed |
| --- | --- | --- | --- | --- | --- | --- |
| 01-functional.md | 33 | 28 | 6 | 1 | 0 | 0 |
| 02-interfaces.md | 16 | 0 | 3 | 0 | 2 | 0 |
| 03-data.md | 15 | 1 | 1 | 0 | 0 | 1 |
| 04-quality.md | 3 | 1 | 5 | 4 | 0 | 3 |
| 05-security.md | 11 | 0 | 4 | 0 | 4 | 1 |
| 06-constraints.md | 9 | 0 | 0 | 1 | 0 | 4 |
| **Total** | **87** | **30** | **19** | **6** | **6** | **9** |

Three of the rows in column A are FR-147, FR-164 and IR-025, added on 3 Dec 2026 for stage A.1 with RC-003 Draft 5. They take effect only with the approval of the RC-003 row in [changes.md](changes.md); no entry in `approvals.md` covers them.

Rows of RC-006 (4 Dec 2026, stage A.1, approved; they take effect only with the approval of the RC-006 row in [changes.md](changes.md)): FR-148, QR-025, IR-026, FR-165, FR-166.

Rows of RC-007 (4 Dec 2026, stage A.1, approved; they take effect only with the approval of the RC-007 row in [changes.md](changes.md)): FR-149, FR-167, FR-150, FR-168, FR-169.

Rows of RC-009 (5 Dec 2026, stage A.1, proposed and not approved; they take effect only with the approval of the RC-009 row in [changes.md](changes.md)): FR-170, IR-027, SR-046.

Rows of RC-005 (5 Dec 2026, stage A.1; approved on 6 Dec 2026, row RC-005 of [changes.md](changes.md)): FR-171, FR-172, FR-173, SR-047; of its second step (6 Dec 2026): FR-174, IR-028. The rewording of SR-006, FR-162, FR-164 and IR-021 that RC-005 decides is not yet in the files: that is an open step of the approver (FR-164 was reworded by RC-008 in the meantime).

Rows of RC-010 (6 Dec 2026, stage A.1; approved on 7 Dec 2026, row RC-010 of [changes.md](changes.md), with ADR-0014): FR-175, FR-176, IR-029, SR-048, added by the work package of the local part of `factory init` to the text of that row.

Rows of RC-012 (9 Dec 2026, stage B, step B.1, approved; they are counted under B and not yet in the table above): FR-177, FR-178, IR-030, SR-050, QR-026. Rows of RC-013 (10 Dec 2026, stage B, step B.2, approved; counted under B and not yet in the table above): FR-179, FR-180, IR-031, SR-051.

Rows of RC-015 (stage B, step B.3). The tests below carry the corresponding requirement marker under `tests/unit/`.

| ID | Tests |
| --- | --- |
| FR-181 | `test_intent.py`, `test_merge_rule_grades.py`, `test_plan.py` |
| FR-182 | `test_agent_job.py`, `test_merge_rule_grades.py`, `test_plan.py`, `test_plan_center.py`, `test_plan_run.py` |
| FR-183 | `test_grades.py`, `test_merge_rule_grades.py`, `test_plan_center.py`, `test_reviewer.py` |
| FR-184 | `test_plan_run.py` |
| SR-052 | `test_grades.py`, `test_merge_rule_grades.py`, `test_reviewer.py`, `test_security_engineer.py` |
| IR-032 | `test_plan_center.py` |

## 2. Findings

**From the requirements to the vision**

- Every active requirement names at least one goal, principle, external constraint, fixed rule or stop condition, or, where it states what the factory must not do, a non-goal or an X statement. No requirement is without a source.

**From the vision to the requirements**

- **Without a requirement, on purpose:** P4, C6, N3, N4, N5, X7. P4 comes after the MVP. The dates of C6 are kept in the vision only. N3, N4 and N5 exclude scope; there is nothing to build or to test. X7 belongs to the knowledge base, which comes after the MVP.
- **Without a requirement in stage A:** G5, C1, N6, R1, R2, R6, H1, H2, H4, H5, H7, X4, X6. This follows from the stages: clarification, roles and change impact come with stage B, the command center and the public address with stage C, the comparison with stage D. For C1, note that a public address is asked for already with the first MVP milestone; how the stages relate to that is a question for the vision.
- **Covered only in part in this folder:** P8 has two requirements here (CR-020, CR-024); its rules for the project were moved to the engineering process.
- **Thin in stage A:** G7 is covered only by SR-008 (a limited key), G8 only by IR-020 (the command line) and the three rows of RC-003 Draft 5, which are not approved, P7 only by CR-020. This fits the stages, but it means stage A proves little about cost, the command center and project profiles.

**Statements of the vision still cited by section**

- 23 references to sections remain in the sources: 2 to section 1, 1 to section 5, 2 to section 6, 1 to section 8, 7 to section 9, 1 to section 10, 9 to section 11. They are supplementary. The statements behind most of them have no identifier: who decides what, the form of a decision brief and the inbox (section 9), and the scope and stages of the MVP (section 11).

**Closed since draft 1 of this file**

- The stop condition "an agent run does not finish" is now H9 in the vision.
- The two candidates for missing requirements of stage A are added: FR-007 (faulty project files) and FR-034 (rejection of a change).
- The external constraints (C) are checked against their source. C7, C8 and C9 are new and are covered by SR-005, CR-007, CR-008, CR-009, SR-008 and IR-004.

**What will change this file**

- Experiment E1 may change the security requirements.
- How the external constraints are assessed in detail is outstanding.

## 3. Goals

| ID | Goal | A | B | C | D | later |
| --- | --- | --- | --- | --- | --- | --- |
| G1 | Traceability | FR-007, FR-061, FR-067, FR-120, DR-006, DR-024 | FR-005, FR-041, FR-100, FR-121 | QR-020 | – | – |
| G2 | Reproducibility | IR-005, IR-040, IR-043, DR-005, DR-021, DR-022, DR-024, DR-026, QR-001, QR-003 | – | – | – | – |
| G3 | Verified instead of claimed | FR-030, FR-032, FR-033, FR-062, FR-066, FR-080, FR-081, FR-082, FR-084, IR-042, DR-020, DR-022, SR-007, SR-020, SR-021, SR-024, FR-148, FR-150, IR-029 | FR-005, FR-042, FR-063 | – | QR-061 | – |
| G4 | Human control | FR-020, FR-022, FR-023, FR-028, FR-030, FR-031, FR-032, FR-034, FR-061, FR-066, FR-083, FR-146, IR-006, IR-007, IR-008, DR-027, SR-005, SR-006, SR-007, SR-008, SR-023, SR-024, FR-147, FR-171, FR-172, FR-173, SR-047, FR-175, FR-176, IR-029, SR-048 | FR-003, FR-004, FR-006, FR-021, FR-024, FR-025, FR-026, FR-027, FR-029, FR-040, FR-063, FR-064, FR-065, FR-100, FR-140, DR-023 | FR-142, FR-162, SR-004 | – | – |
| G5 | Change safety | FR-176 | FR-122, FR-123 | – | QR-060 | – |
| G6 | Independence | FR-060, IR-001, IR-002, IR-003, IR-004, IR-005, DR-001, DR-004, DR-025, DR-026 | – | – | – | IR-010, IR-023 |
| G7 | Transparency of cost and effort | SR-008 | FR-143, FR-144 | – | FR-145, QR-040, QR-041 | – |
| G8 | One command center | IR-020, FR-147, FR-164, IR-025, QR-025, IR-026, FR-165, FR-166, FR-149, FR-167, FR-150, FR-168, FR-169, FR-170, IR-027, FR-174, IR-028 | FR-001, FR-140 | FR-141, FR-160, FR-162, FR-163, IR-021, IR-022, IR-024, QR-021, QR-022, QR-024 | – | – |

## 4. Principles

| ID | Principle | A | B | C | D | later |
| --- | --- | --- | --- | --- | --- | --- |
| P1 | Engineering artifacts live in the project repository; operational state is separate | FR-007, DR-001, DR-002, DR-003, DR-025, DR-027, DR-042, FR-148 | FR-044 | FR-161, DR-040 | – | – |
| P2 | Status is derived, never set by hand | FR-031, FR-082, DR-002, DR-005, DR-020, DR-043 | FR-025 | – | – | – |
| P3 | Agents propose, humans decide | FR-023, SR-006, FR-171, FR-172, FR-173, SR-047, SR-048 | FR-003, FR-027 | – | – | – |
| P4 | Effort follows the project (three process levels) | None. Not planned for the MVP; no requirement before the stage "later". | | | | |
| P5 | Existing agents, sandboxes and tools are reused | IR-041, IR-042, CR-023 | – | – | – | – |
| P6 | Confidential work stays where its owner allows | SR-040 | – | QR-081, SR-041 | – | SR-042, SR-043, SR-044, SR-045 |
| P7 | Every project type defines what "verified" means | CR-020 | FR-002, FR-085 | – | – | – |
| P8 | Simple before sophisticated | CR-020, CR-024, FR-175 | – | – | – | – |
| P9 | Every visualisation shows real state | FR-147, FR-164, IR-025, IR-026, FR-165, FR-166, FR-149, FR-167, FR-150, FR-168, FR-169, FR-170, FR-174, IR-028, FR-176 | – | FR-161, IR-024 | – | – |
| P10 | Whoever implements does not set the measure | FR-030, FR-062, FR-080, FR-081, SR-020 | FR-042 | – | – | – |

## 5. External Constraints

| ID | External constraint | A | B | C | D | later |
| --- | --- | --- | --- | --- | --- | --- |
| C1 | Publicly reachable MVP | – | – | IR-022, QR-081, SR-002, SR-003, SR-004 | – | – |
| C2 | Standard setup suggested from outside: GitHub, Codespaces, OpenCode, OpenRouter | IR-003, IR-040, IR-041, IR-042, IR-043 | – | – | – | – |
| C3 | Only synthetic or public data; nothing personal or confidential to AI services; handling of the key | SR-001, SR-007, SR-046, CR-003, CR-006 | – | SR-041 | – | – |
| C4 | Evaluation suite and business case with total cost | CR-009 | FR-143 | – | QR-040, CR-004 | – |
| C5 | Log of AI use with every submission | CR-005 | – | – | – | – |
| C6 | Dates | None, on purpose. The dates are kept in the vision only. | | | | |
| C7 | A team of three to four persons, as foreseen | SR-005 | – | – | – | – |
| C8 | Documented specification and clean commit history | CR-007, CR-008 | – | – | – | – |
| C9 | Capped model key of the project; other keys allowed; usage and cost documented | IR-004, SR-008, CR-009 | – | – | – | – |

## 6. Non-Goals

A non-goal is covered by requirements that state what the factory must not be or do.

| ID | Not a goal | A | B | C | D | later |
| --- | --- | --- | --- | --- | --- | --- |
| N1 | A new coding agent or editor | IR-001, CR-023 | – | – | – | – |
| N2 | Autonomy in consequential decisions | FR-022, FR-028 | – | – | – | – |
| N3 | An app generator for users without a technical background | None needed. Nothing to build or to test. | | | | |
| N4 | The control of physical devices | None needed. Nothing to build or to test. | | | | |
| N5 | A commercial product in the first phase | None needed. Nothing to build or to test. | | | | |
| N6 | Freely configurable or conversing agent teams | – | FR-043, FR-044, QR-023 | – | – | – |

## 7. Fixed Rules

| ID | Fixed rule | A | B | C | D | later |
| --- | --- | --- | --- | --- | --- | --- |
| R1 | Roles and their sequence are given by the factory | – | FR-043 | – | – | – |
| R2 | Roles hand over through artifacts | – | FR-044 | – | – | – |
| R3 | Exchangeable coding agent through a standardised adapter interface | IR-001 | – | – | – | – |
| R4 | Agents propose, humans decide; verified is what an independent run proves | FR-080 | – | – | – | – |
| R5 | Whoever writes code does not set the measure; criteria and tests exist before | FR-030, SR-020 | – | – | – | – |
| R6 | Everything the dashboard can do is available through command line and agent interface | – | – | IR-021 | – | IR-023 |
| R7 | One core, two operating modes | IR-020, IR-025 | – | QR-081 | – | – |
| R8 | Every project has a confidentiality level | SR-040 | – | – | – | SR-042 |

## 8. Stop Conditions

| ID | The factory stops and asks when | A | B | C | D | later |
| --- | --- | --- | --- | --- | --- | --- |
| H1 | Information is missing | – | FR-006 | – | – | – |
| H2 | Requirements contradict each other | – | FR-006 | – | – | – |
| H3 | A verification has failed | FR-083 | – | – | – | – |
| H4 | An agent has changed something outside its allowed area | – | FR-063 | – | – | – |
| H5 | The budget limit is reached | – | FR-144 | – | – | – |
| H6 | An approval has lapsed through a later change | FR-031 | FR-025 | – | – | – |
| H7 | A new dependency becomes necessary | – | FR-065 | – | – | – |
| H8 | A check cannot be executed | FR-084 | – | – | – | – |
| H9 | An agent run does not finish or its end cannot be confirmed | FR-066 | – | – | – | – |

## 9. What the Factory Never Does

| ID | The factory never does this | A | B | C | D | later |
| --- | --- | --- | --- | --- | --- | --- |
| X1 | Merge without approval | FR-022 | – | – | – | – |
| X2 | Record an approval that no human gave | FR-023 | – | – | – | – |
| X3 | Record evidence that does not come from an executed run | FR-081 | – | – | – | – |
| X4 | Hide assumptions | – | FR-004, DR-023 | – | – | – |
| X5 | Report "works" without executed evidence | FR-082 | – | – | – | – |
| X6 | Circumvent a confidentiality level | – | – | – | – | SR-043 |
| X7 | Adopt what was learned without a check | None. Belongs to the knowledge base, after the MVP. | | | | |

## 10. Success Criteria

Supplementary references. S3, S4 and S6 are required as properties of the system; S1, S2, S5 and S7 are measured, not required (overview, section "Verification").

| ID | Success criterion | A | B | C | D | later |
| --- | --- | --- | --- | --- | --- | --- |
| S1 | Change impact found better than by an agent alone | – | – | – | QR-060 | – |
| S2 | Hidden evaluation test set passed more often at the first attempt | – | – | – | QR-061 | – |
| S3 | Requirement traced to evidence in under one minute | FR-120 | – | QR-020 | – | – |
| S4 | Rebuild and verify from a fresh clone | DR-022, QR-001, FR-175 | – | – | – | – |
| S5 | Cost per accepted change close to an agent alone | – | – | – | QR-040 | – |
| S6 | Project that needs a decision recognisable in under ten seconds | – | – | QR-021 | – | – |
| S7 | Human effort and lead time not much higher | – | – | – | FR-145, QR-041 | – |

## 11. Journey

Supplementary references.

| ID | Journey step | A | B | C | D | later |
| --- | --- | --- | --- | --- | --- | --- |
| J1 | Idea | FR-175 | FR-001, FR-002, FR-003 | – | – | – |
| J2 | Clarification | – | FR-004, FR-005 | – | – | – |
| J3 | Approval 1 | FR-020 | FR-021 | – | – | – |
| J4 | Design | – | FR-040, FR-041, FR-042 | – | – | – |
| J5 | Approval 2 | FR-030 | FR-021 | – | – | – |
| J6 | Implementation | FR-060, FR-061, FR-080, FR-146 | FR-064 | FR-142, IR-024 | – | – |
| J7 | Review | – | FR-100 | – | – | – |
| J8 | Approval 3 | FR-022, FR-032, FR-034 | FR-021, FR-024 | – | – | – |
| J9 | Change | – | FR-122 | – | – | – |
| J10 | Return after a break | None. After the MVP, noted in 01-functional.md, section 10. | | | | |

## 12. Derived Requirements

Requirements whose source names what they are derived from (overview, rule 2).

| ID | Source |
| --- | --- |
| IR-006 | G4 via FR-066 |
| IR-007 | G4 via FR-066 and FR-146 |
| IR-008 | G4 via FR-067 |
| DR-026 | G2, G6 via IR-005 |
| DR-027 | G4, P1 via FR-146 |
| SR-006 | G4, P3 via FR-023 |
| SR-024 | G3, G4 via FR-023 and FR-081 |
| FR-147 | G4, G8, P9 via RC-003 Draft 5 |
| FR-164 | G8, P9 via FR-161, RC-003 Draft 5 and RC-008 |
| IR-025 | G8, R7, P9 via RC-003 Draft 5 |
| FR-148 | G3, P1 via SR-024 and RC-006 |
| QR-025 | G8 via FR-147 and RC-006 |
| IR-026 | G8, P9 via IR-024 and RC-006 |
| FR-165 | G8, P9 via FR-161 and RC-006 |
| FR-166 | G8, P9 via SR-040, FR-164, RC-006, RC-007 and RC-008 |
| FR-149 | G8, P9 via FR-147, CR-009 and RC-007 |
| FR-167 | G8, P9 via FR-164, FR-166 and RC-007 |
| FR-150 | G3, G8, P9 via FR-120, FR-146 and RC-007 |
| FR-168 | G8, P9 via FR-164, FR-165 and RC-007 |
| FR-169 | G8, P9 via FR-164, CR-009 and RC-007 |
| FR-170 | G8, P9 via FR-164, FR-168 and RC-009 |
| IR-027 | G8 via IR-025 and RC-009 |
| SR-046 | C3 via SR-001, SR-008 and RC-009 |
| FR-171 | G4, P3 via FR-023, SR-006 and RC-005 |
| FR-172 | G4, P3 via FR-023, SR-006 and RC-005 |
| FR-173 | G4, P3 via FR-022, FR-033, FR-034 and RC-005 |
| SR-047 | G4, P3 via FR-023, FR-034, SR-006, SR-024 and RC-005 |
| FR-174 | G4, G8, P3, P9 via FR-162, FR-164, FR-173 and RC-005 |
| IR-028 | G8, R7, P9 via IR-025, IR-027 and RC-005 |
| FR-175 | G4, P8 via S4, J1, github-and-ci.md 8.1, ADR-0014 and RC-010 |
| FR-176 | G4, G5, P9 via FR-175 and RC-010 |
| IR-029 | G3, G4 via SR-007, SR-023, github-and-ci.md 7 and RC-010 |
| SR-048 | G4, P3 via SR-001, SR-006, ADR-0014 and RC-010 |

## 13. Removed Requirements

They stay in their files with the state "removed" and are not counted above.

| ID | File |
| --- | --- |
| DR-041 | 03-data.md |
| QR-002 | 04-quality.md |
| QR-080 | 04-quality.md |
| QR-082 | 04-quality.md |
| SR-022 | 05-security.md |
| CR-001 | 06-constraints.md |
| CR-002 | 06-constraints.md |
| CR-021 | 06-constraints.md |
| CR-022 | 06-constraints.md |