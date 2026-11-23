# Requirements – Overview

Status: Draft 8, 23 Nov 2026. Derived from the [vision](../01-vision/vision.md), draft 6. Not yet approved.

This folder contains the verifiable individual requirements for the factory. The vision describes what the factory should be and why. The requirements here state exactly what must be fulfilled. How the system is built to fulfil them is described under [03-architecture](../03-architecture/).

## Files

| File | Prefix | Content |
| --- | --- | --- |
| [01-functional.md](01-functional.md) | FR | What the factory must be able to do: clarification, approvals, planning, implementation, verification, traceability, cost, command center |
| [02-interfaces.md](02-interfaces.md) | IR | External interfaces: coding agent adapter, command line, model provider, GitHub and CI, dashboard |
| [03-data.md](03-data.md) | DR | Project files, operational state, derived verification status, provenance |
| [04-quality.md](04-quality.md) | QR | Reproducibility, traceability, usability, effort and cost, exchangeability |
| [05-security.md](05-security.md) | SR | Secrets, accounts, confidentiality levels, independence of verification, limits for agents |
| [06-constraints.md](06-constraints.md) | CR | Constraints from the course, fixed tools, dates, scope of the MVP, non-goals |
| [approvals.md](approvals.md) | – | Approval history: which requirements were approved in which version, when and by whom |
| [changes.md](changes.md) | RC | Change records for approved requirements |
| [verification.md](verification.md) | VR | Verification records for the methods demonstration, inspection and measurement |
| [coverage.md](coverage.md) | – | Identifiers of the vision and the requirements that refer to them |

## Rules

1. **Every requirement can be traced to the vision.** Its source names at least one goal (G), principle (P) or course constraint (C). A requirement that states what the factory must not be or do may name a non-goal (N) instead. Success criteria (S) and journey steps (J) are added where they apply, but they do not replace that reference.
2. **A requirement may be derived.** If it follows from an approved requirement, a recorded risk or an architecture decision rather than directly from the vision, its source names both: what it is derived from, and the G, P, C or N at the end of that chain. If none can be named, either the requirement does not belong in the factory or the vision has a gap. In the second case the vision is extended first (vision, section 19).
3. **Every requirement is verifiable.** The verification criterion names the method and the condition for passing.
4. **Every requirement is stated exactly once.** If it touches several categories, it is placed in the most fitting one and the others refer to its ID.
5. **A requirement says what must hold, not how it is built.** Exceptions are interface requirements (IR) and constraints (CR), where a named tool or interface is itself the requirement.
6. **IDs stay stable.** An ID is never reassigned. Removed requirements stay in place with the state "removed".
7. **Every requirement belongs to exactly one stage.** The stage is the earliest point at which the requirement must be fulfilled. From then on it stays in force: a requirement of stage A must still be fulfilled in B, C and D. An assignment that is not yet confirmed carries a question mark, for example `B?`.
8. **Approval is per stage and refers to a fixed version.** Before a stage is built, its requirements are approved and none of them carries a question mark. Each approval is an entry in [approvals.md](approvals.md) with date, scope, approver and the commit that contains the approved version. It covers the rows in its scope exactly as they stand in that commit. The entry is added in a later commit that changes nothing but `approvals.md`.
9. **Approval is derived, not written.** A requirement is approved if an entry in `approvals.md` covers its row and the row has not changed since the commit named there. The row itself holds no approval state. If the row changes, no approval covers it until a new entry does. The earlier entry stays in the history.
10. **Changes to approved requirements are recorded.** Adding, changing or removing a requirement in an approved stage gets a change record in [changes.md](changes.md): affected IDs, what changed, the reason, the effects on other requirements, tests and architecture, and the approval. A change to the scope of the MVP is such a change (vision, section 11). Architecture decisions are recorded separately under `docs/03-architecture/adr/`. Where a change involves both, the two entries refer to each other.
11. **Approvals and evidence are protected.** Entries in `approvals.md` are made only by the approver, manual records in `verification.md` only by the person who performed the verification. A coding agent that works in this repository must not create or change either. How this is enforced is described under [04-engineering-process](../04-engineering-process/).

## Structure of a Requirement

| Column | Meaning |
| --- | --- |
| ID | Category prefix and sequence number, for example `FR-020`. The numbers leave gaps for later additions. |
| Requirement | One statement in one sentence. "Must" is binding. |
| Source | At least one G, P or C of the vision, or an N for a requirement that states what the factory must not be or do. For a derived requirement additionally what it is derived from, for example `G3 via FR-081` or `via ADR-003`. S, the journey step (J) or a section of the vision where applicable. |
| Stage | The earliest stage from which the requirement must be fulfilled, see below. |
| State | `active` or `removed`. Whether a requirement is approved is not entered here, see rule 9. |
| Verification criterion | Starts with the method, then the condition for passing. |

## Verification

Whether a requirement is fulfilled is not written in the requirement tables. It follows from verification records.

| Method | Used when |
| --- | --- |
| Test | An automated test can decide pass or fail |
| Demonstration | A defined run-through shows the behaviour, for example a journey step |
| Inspection | A person checks a document, a configuration or the absence of a feature, for example a non-goal |
| Measurement | A value is recorded and compared with a threshold, for example effort or cost |

A verification record states at least: the requirement ID, the method, the commit on which the verification was performed, the result, and a reference to the evidence.

- **Test:** the record is produced by the test run. The test names the requirement ID, the run names the commit, the test report is the evidence. Nothing is entered by hand.
- **Demonstration, inspection, measurement:** a person enters the record in [verification.md](verification.md), with date and name, and links the evidence: a log, a recording, the measured values or the inspected file. The record also names what it depends on: the files or parts of the system that were looked at.

The commit in a record says where the evidence comes from. It is never changed. Whether the record still counts for a later state of the system is a separate question, answered at the completion of a stage.

A stage is complete when every requirement of this stage and of all earlier stages has a passed record that counts for the release candidate, the commit that completes the stage:

- **Tests** are run again on the release candidate.
- **A manual record** counts if it was produced on the release candidate. A record from an earlier commit may be carried over if what it depends on has not changed since that commit. The carry-over is entered in `verification.md` with both commits, date and name. If what a record depends on cannot be delimited, as with most demonstrations, the verification is repeated.

Later, the impact analysis of the factory is to determine which records a change makes outdated.

The success criteria of the vision are of two kinds. S3, S4 and S6 are properties of the system and can be required. S1, S2, S5 and S7 are outcomes of the comparison with an agent alone; they cannot be required. Requirements that refer to them state what must be measured or recorded. Their targets are thresholds for a decision, not pass conditions.

## Stages

| Value | Meaning |
| --- | --- |
| A | Walking skeleton |
| B | Roles and approvals |
| C | Command center, hosted |
| D | Comparison |
| later | After the MVP |

Stages A to D are described in the vision, section 11. Requirements of stage A are worked out completely and approved first. Requirements of later stages are worked out when their stage is next.

## Coverage

[coverage.md](coverage.md) lists, for every goal, principle, course constraint and non-goal of the vision, the requirements that refer to it. An identifier without a requirement is either covered by a requirement of a later stage or named there as a gap.

## Use

- The [system architecture](../03-architecture/system-architecture.md), the decisions under `adr/`, and the specifications under `spec/` refer to requirements through their IDs.
- Tests and manual verifications of the factory itself name the ID of the requirement they prove. This makes the fourth done-criterion of the MVP checkable: every requirement of the MVP can be traced to a passed verification record that counts for the final state.
- Requirements, approvals, change records and verification records are the same kinds of records the factory will manage for its projects. Until it does, the files in this folder are kept by hand, and no tooling is built for them. When the factory later manages its own repository, they are converted into its record formats. The IDs stay.

## Open Points

- **Vision, places to align.** This is the complete list; the other files refer to it. Next step: change them in one revision of the vision before it is set to version 1.0. The requirements of stage A are not approved before that.
  1. Section 11, done-criterion 4: "passed test" becomes "passed verification record".
  2. Section 19: derived requirements also name what they are derived from; the chain ends at a G, P, C or N; a non-goal is a valid source for a requirement that states what the factory must not be or do.
  3. Header: changes to the vision are recorded in a change history of the vision, not under `adr/`.
  4. Binding statements without an identifier receive one: the fixed rules in section 3, "one core, two operating modes" in section 7, the stop conditions and "what the factory never does" in section 9, and the last paragraph of section 2. Until then they are cited by section, which is a supplementary reference and cannot be tracked in [coverage.md](coverage.md).
  5. P2: only the current status of a run is operational. The status of a task is derived from records. The operational state may hold computed statuses for speed, but never as a truth of its own (DR-027, DR-043).
  6. P1 and section 11: "work orders" under the operational state means running runs. The work order itself is a record in the project repository (DR-024).
  7. J9 and G5: the change impact preview uses three states – affected, not affected, unknown (FR-122).
  8. Section 11, completion of stage A: "succeeds twice in a row" becomes two executions with OpenCode with at least one full success; the binding repeatability is tested with the test adapter (QR-003).
  9. P9: "nothing is only decoration" becomes: no representation shows anything other than real state (FR-161, QR-024).
  10. Section 9, independence of verification: add the second limit and what "verified" means in the MVP – the code under test is not isolated from the test harness (threat model in [05-security.md](05-security.md)).
- **Files of this folder that do not exist yet:** [approvals.md](approvals.md), [changes.md](changes.md), [verification.md](verification.md) and [coverage.md](coverage.md). The first three are created empty, with their column headers, when stage A is approved. `coverage.md` is written once all six requirement files are reviewed.
- **What the engineering process must take over** under [04-engineering-process](../04-engineering-process/): the enforcement of rule 11 (an instruction to an agent is not enforcement; to be tried together with the first experiment of stage A); the rule that every extension shows its benefit in a measurement (moved from QR-082); when the conformance tests against the OpenCode adapter run; the licence check and generated format definitions under `schemas/` that the structure plan of the repository mentions.
- **Supported environment.** For the MVP, the devcontainer is the supported environment (IR-043). CI on three operating systems, which the structure plan mentions, is not required.
- **Risks.** Threats are listed in the threat model of [05-security.md](05-security.md). A requirement that is derived from a threat names it there. An accepted risk is recorded as a decision under `docs/03-architecture/adr/`.
- **Approver.** Who may approve is an open question of the vision (section 18). In stage A the project owner is the only approver (SR-005).
- The three process levels (P4) are not described further in the vision and are not planned for the MVP. P4 has no requirement before the stage "later".
- Two further open questions of the vision (section 18) affect the requirements: whether the hosted operating mode satisfies C1, and which licence applies.
- The language of the documents is not uniform: the vision is in German, this folder in English.