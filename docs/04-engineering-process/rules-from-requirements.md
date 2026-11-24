# Process Rules Moved From the Requirements

Status: Draft 1, 23 Nov 2026. How the work is done is in [development-workflow.md](development-workflow.md).

These rules were found while the requirements under [02-requirements](../02-requirements/) were reviewed. They are rules for the development of the factory, not properties of the system. Their former requirement IDs stay in the requirement files with the state "removed" and refer to this folder.

## 1. Stages

**A stage begins only when the previous one is complete.** A stage is complete when every requirement of this stage and of all earlier stages has a passed verification record that counts for the release candidate (overview of the requirements, section "Verification").

Moved from CR-021. Source in the vision: P8, section 11.

## 2. Changes to the Scope of the MVP

**An addition to the scope of the MVP needs a change record.** The record states the reason and the effects on effort, on cost and on existing requirements. If the addition would exceed what was agreed for the MVP, either something else is dropped in return or the larger scope is accepted explicitly in the same record.

A correction that security needs, or a technical precondition without which an approved requirement cannot be met, does not by itself require that something else is dropped.

The record is an entry in `docs/02-requirements/changes.md`.

Moved from CR-022. Source in the vision: P8, section 11. The vision still has the stricter wording; see the list in the overview of the requirements.

## 3. Extensions After the MVP

**Every extension beyond the MVP shows its benefit in a measurement.** A measurement result exists before the extension stays.

Moved from QR-082. Source in the vision: P8.

## 4. Protection of Approvals and Manual Verification Records

**In this repository, a coding agent must not create or change `approvals.md`, `verification.md` or an approval inside `changes.md`.** An instruction to the agent is not enforcement. How this is enforced is open and is tried together with the first experiment of stage A.

From rule 11 of the overview of the requirements.

## 5. Tests

- **Conformance tests against the adapter of IR-003** need model calls. They run on the release candidate of a stage, not on every commit.
- **The supported environment of the MVP is the devcontainer** (IR-043). CI on several operating systems is not required.

## 6. Practices Named in the Structure Plan of the Repository

A licence check and generated format definitions under `schemas/` are named there. The vision gives no source for them. They are practices of this project and are decided here, not in the requirements.

## Open

- How rule 4 is enforced: by the check `protected-files`, as a procedural control on this repository (development-workflow.md, sections 5 and 7).
- Whether the rules 1 to 3 are checked by a person at the completion of a stage or by a tool.
