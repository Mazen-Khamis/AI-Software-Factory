# Requirements – Overview

Status: Draft 6, 23 Nov 2026. Derived from the [vision](../01-vision/vision.md), draft 6. Not yet approved.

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

Success criteria (S1 to S7) are outcomes of the comparison, not properties the system can be required to have. Requirements that refer to them state what the system must record so that the criterion can be measured.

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

- **Vision, three places to align.** Next step: change them in the vision before it is set to version 1.0. The requirements of stage A are not approved before that.
  - Section 11, done-criterion 4: "passed test" becomes "passed verification record".
  - Section 19: add that derived requirements also name what they are derived from, that the chain ends at a G, P, C or N, and that a non-goal is a valid source for a requirement that states what the factory must not be or do.
  - Header: changes to the vision are recorded in a change history of the vision, not under `adr/`.
- **Binding statements of the vision without an identifier.** The fixed rules in section 3, the stop conditions in section 9 and "what the factory never does" in section 9 are cited by section. A section is a supplementary reference, not a source, and [coverage.md](coverage.md) cannot track it. Proposal: give these statements identifiers in the vision.
- **Enforcement of rule 11 is not yet defined.** An instruction to an agent is not enforcement. Next step: describe the mechanism under [04-engineering-process](../04-engineering-process/) and try it out together with the first experiment of stage A.
- **No risk register yet.** Until one exists, a requirement cannot be derived from a risk by reference. A possible place is a threat model under [03-architecture](../03-architecture/).
- **Approver.** Who may approve is an open question of the vision (section 18). Until it is settled, the project owner is the only approver.
- Stage assignments marked with a question mark are assumptions and are to be confirmed.
- The structure plan of the repository mentions CI on three operating systems, a licence check, and generated format definitions under `schemas/`. The vision names no source for these. They are development practices and belong under [04-engineering-process](../04-engineering-process/), unless the vision is extended, for example by a constraint on supported operating systems.
- The three process levels (P4) are not described further in the vision and are not planned for the MVP. P4 is covered only by requirements of the stage "later".
- Two further open questions of the vision (section 18) affect the requirements: whether the hosted operating mode satisfies C1, and which licence applies.
- The language of the documents is not uniform: the vision is in German, this folder in English.