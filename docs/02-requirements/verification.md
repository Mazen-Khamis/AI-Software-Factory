# Verification Records (VR)

Records for the methods demonstration, inspection and measurement. Records for the method test are produced by the test run and are not entered here. Rules: [overview](README.md), section "Verification", and rule 11.

A record is entered only by the person who performed the verification. A coding agent must not create or change this file.

## Records

| ID | Requirement | Method | Commit | Result | Evidence | Depends on | Date | Person |
| VR-001 | None; interim record of WP01, whose tests are all marked `support` | Test (interim record, development workflow, section 3, step 10) | 747cfb3 | Passed, 28 tests | [CI run 45505589791](https://github.com/Mazen-Khamis/AI-Software-Factory/actions/runs/45505589791) | – | 24 Nov 2026 | Mazen Khamis |
| VR-002 | FR-007, DR-005, DR-006 (named by the tests of WP02) | Test (interim record, development workflow, section 3, step 10) | 9629212 | Passed, 71 tests | [CI run 45506856138](https://github.com/Mazen-Khamis/AI-Software-Factory/actions/runs/45506856138) | – | 25 Nov 2026 | Mazen Khamis |
| VR-003 | DR-001, DR-002, DR-027, DR-042, SR-005, SR-006, SR-024, FR-020, FR-023, FR-007 (named by the tests of WP03) | Test (interim record, development workflow, section 3, step 10) | 4231ebc | Passed, 114 tests | [CI run 45668346199](https://github.com/Mazen-Khamis/AI-Software-Factory/actions/runs/45668346199) | – | 25 Nov 2026 | Mazen Khamis |
| VR-004 | IR-001, IR-002, IR-004, IR-005, IR-006, IR-007, IR-008, CR-023, IR-040, DR-021, FR-066 (named by the tests of WP05) | Test (interim record, development workflow, section 3, step 10) | d7394ca | Passed, 188 tests | [CI run 45673860218](https://github.com/Mazen-Khamis/AI-Software-Factory/actions/runs/45673860218) | – | 25 Nov 2026 | Mazen Khamis |
| VR-005 | FR-028, FR-030, FR-031, FR-082, DR-020, DR-043, SR-040, FR-007, FR-023 (named by the tests of WP04) | Test (interim record, development workflow, section 3, step 10) | 6ef49aa | Passed, 240 tests | [CI run 45678838875](https://github.com/Mazen-Khamis/AI-Software-Factory/actions/runs/45678838875) | – | 25 Nov 2026 | Mazen Khamis |
| VR-006 | FR-060, FR-066, FR-067, CR-024, DR-024, DR-026, DR-021 (named by the tests of WP06) | Test (interim record, development workflow, section 3, step 10) | 1f8c722 | Passed, 275 tests | [CI run 45685227031](https://github.com/Mazen-Khamis/AI-Software-Factory/actions/runs/45685227031) | – | 25 Nov 2026 | Mazen Khamis |
| VR-007 | FR-061, FR-062, SR-001, SR-007, SR-020 (named by the tests of WP07) | Test (interim record, development workflow, section 3, step 10) | eec0400 | Passed, 327 tests | [CI run 45695309689](https://github.com/Mazen-Khamis/AI-Software-Factory/actions/runs/45695309689) | – | 25 Nov 2026 | Mazen Khamis |
| VR-008 | FR-080, FR-081, FR-083, FR-084, SR-021, DR-022, DR-025, IR-042 (named by the tests of WP08, including PRs #10, #11, #12) | Test: unit tests in CI, and integration tests GC-02, GC-03, GC-04, GC-14 against factory-stage-a-integration (run RUN-20261125T234503Z-ed1a72), run by the owner | a5d055f | Passed: CI green; integration 4 passed | [CI run 45770618513](https://github.com/Mazen-Khamis/AI-Software-Factory/actions/runs/45770618513); evidence EV-20261125T231825Z-6f9515 and blocker BLK-20261125T235619Z-f8e271 on factory-records of factory-stage-a-integration | – | 26 Nov 2026 | Mazen Khamis |
| VR-009 | FR-022, FR-032, FR-033, FR-034, FR-081, SR-024 (named by the tests of WP09, including PRs #14, #15, #16) | Test: integration tests of WP09 against factory-stage-a-integration in the order of integration-setup.md section 14 ("second integration run"), run by the owner; A RUN-20261127T092319Z-13cc9b (PR #13), B RUN-20261127T092552Z-1bfb04 (PR #14), C RUN-20261127T092909Z-0ac2cb (PR #15), D RUN-20261127T093149Z-b1889c (PR #16) | 8eeba21 | Passed: full suite 10 passed, 2 skipped; GC-07 and GC-12 passed separately with FACTORY_INTEGRATION_WRITE=1. A merged by the core (main 784d21a); B refused by the core with base_moved and by GitHub (gh: not up to date; REST merge: HTTP 405, required status checks expected); C refused after a cancelled attempt; D with forged evidence refused by the gate and rejected. Note: in the first run (26 Nov) GitHub merged PR #10, whose head had the same tree as main (merge commit ce20a12, tree unchanged); with distinct changes GitHub refuses | approval-gate on PRs #13 to #16; protection rule of main checked by API; blocker base_moved and rejection of D on factory-records of factory-stage-a-integration | – | 27 Nov 2026 | Mazen Khamis |

## Carried Over

A record from an earlier commit may be carried over to a release candidate if what it depends on has not changed since.

| Record | From commit | To commit | Unchanged: checked how | Date | Person |
| --- | --- | --- | --- | --- | --- |
