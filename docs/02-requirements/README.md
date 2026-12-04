# Requirements – Overview

Status: Draft 14, 24 Nov 2026. Derived from the [vision](../01-vision/vision.md), version 1.1. Approvals are recorded in [approvals.md](approvals.md).

This folder contains the verifiable individual requirements for the factory. The vision describes what the factory should be and why. The requirements here state exactly what must be fulfilled. How the system is built to fulfil them is described under [03-architecture](../03-architecture/).

## Files

| File | Prefix | Content |
| --- | --- | --- |
| [01-functional.md](01-functional.md) | FR | What the factory must be able to do: clarification, approvals, planning, implementation, verification, traceability, cost, command center |
| [02-interfaces.md](02-interfaces.md) | IR | External interfaces: coding agent adapter, command line, model provider, GitHub and CI, dashboard |
| [03-data.md](03-data.md) | DR | Project files, operational state, derived verification status, provenance |
| [04-quality.md](04-quality.md) | QR | Reproducibility, traceability, usability, effort and cost, exchangeability |
| [05-security.md](05-security.md) | SR | Secrets, accounts, confidentiality levels, independence of verification, limits for agents |
| [06-constraints.md](06-constraints.md) | CR | External constraints, fixed tools, dates, scope of the MVP, non-goals |
| [approvals.md](approvals.md) | – | Approval history: which requirements were approved in which version, when and by whom |
| [changes.md](changes.md) | RC | Change records for approved requirements |
| [verification.md](verification.md) | VR | Verification records for the methods demonstration, inspection and measurement |
| [coverage.md](coverage.md) | – | Identifiers of the vision and the requirements that refer to them |
| [change-requests/](change-requests/) | RC | Drafts of change requests, kept as they were written. A draft is not in force; what holds is the row in [changes.md](changes.md) |

## Rules

1. **Every requirement can be traced to the vision.** Its source names at least one goal (G), principle (P), external constraint (C), fixed rule (R) or stop condition (H). A requirement that states what the factory must not be or do may name a non-goal (N) or one of the things the factory never does (X) instead. Success criteria (S), journey steps (J) and sections of the vision are added where they apply, but they do not replace that reference.
2. **A requirement may be derived.** If it follows from an approved requirement, a recorded risk or an architecture decision rather than directly from the vision, its source names both: what it is derived from, and the identifier of the vision at the end of that chain. If none can be named, either the requirement does not belong in the factory or the vision has a gap. In the second case the vision is extended first (vision, section 19).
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
| Source | At least one G, P, C, R or H of the vision, or an N or X for a requirement that states what the factory must not be or do. For a derived requirement additionally what it is derived from, for example `G3 via FR-081` or `via ADR-003`. S, the journey step (J) or a section of the vision where applicable. |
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

[coverage.md](coverage.md) lists, for every goal, principle, external constraint, non-goal, fixed rule, stop condition and X statement of the vision, the requirements that refer to it. An identifier without a requirement is either covered by a requirement of a later stage or named there as a gap.

## Use

- The [system architecture](../03-architecture/system-architecture.md), the decisions under `adr/`, and the specifications under `spec/` refer to requirements through their IDs.
- Tests and manual verifications of the factory itself name the ID of the requirement they prove. This makes the fourth done-criterion of the MVP checkable: every requirement of the MVP can be traced to a passed verification record that counts for the final state.
- Requirements, approvals, change records and verification records are the same kinds of records the factory will manage for its projects. Until it does, the files in this folder are kept by hand, and no tooling is built for them. When the factory later manages its own repository, they are converted into its record formats. The IDs stay.

## Open Points

- **Vision.** Draft 7 of the vision carries out the alignment with this folder; its change history lists every change. Three kinds of statements of the vision are still cited by section because they have no identifier: who decides what and the form of a decision brief (section 9), the inbox (section 9), and the scope and stages of the MVP (section 11). They are supplementary references.
- **Before stage A is approved:** the three conditions are met. Part 1 of experiment E1 is executed and worked in, the risk decision under `docs/03-architecture/adr/` is accepted, and the vision is version 1.0. Part 2 of the experiment belongs to the choice of the coding agent in the architecture.
- **Files of this folder that are still empty:** [verification.md](verification.md) has its column headers and no entries.
- **What the engineering process must take over** under [04-engineering-process](../04-engineering-process/): the enforcement of rule 11 (an instruction to an agent is not enforcement; to be tried together with experiment E1); the rule that a stage begins only when the previous one is complete (moved from CR-021); the change control for the scope of the MVP (moved from CR-022); the rule that every extension shows its benefit in a measurement (moved from QR-082); when the conformance tests against the adapter of IR-003 run; the licence check and generated format definitions under `schemas/` that the structure plan of the repository mentions.
- **Supported environment.** For the MVP, the devcontainer is the supported environment (IR-043). CI on three operating systems, which the structure plan mentions, is not required.
- **Risks.** Threats are listed in the threat model of [05-security.md](05-security.md). A requirement that is derived from a threat names it there. An accepted risk is recorded as a decision under `docs/03-architecture/adr/`.
- **Approvers.** A team of three to four persons was foreseen (C7). Who in the team may approve is an open question of the vision (section 18). Until it is settled, the approvers are named in the frame of each project (SR-005).
- The three process levels (P4) are not described further in the vision and are not planned for the MVP. P4 has no requirement before the stage "later".
- Two further open questions of the vision (section 18) affect the requirements: whether the hosted operating mode satisfies C1, and which licence applies.