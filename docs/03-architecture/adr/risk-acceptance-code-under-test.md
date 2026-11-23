# Decision: The MVP does not isolate the code under test from the test harness

Status: proposed, 23 Nov 2026. Not yet accepted. To be accepted by the approvers of the project before the requirements of stage A are approved. The capstone is a team project; the team decides who accepts.

## Context

The factory verifies a change by running approved acceptance tests against code that a coding agent wrote. This code is untrusted, and it is executed inside the verification run.

The security requirements protect against an agent that changes files in order to pass: acceptance tests, the definition of the verification run, approvals, evidence and other records (SR-006, SR-007, SR-020, SR-021, SR-024). They also make sure that code written by the agent reaches no credential with which it could change protected content or the target branch (SR-007).

They do not protect against code that influences the outcome of its own test while it is being executed, or that behaves differently when it is being tested. Preventing this needs an isolation of the code under test from the test harness.

## Decision

In the MVP, the code under test is not isolated from the test harness.

## What "verified" therefore means

The approved acceptance tests passed, in a run whose definition and rights the agent could not change, for exactly the state named in the evidence.

It does not mean that the code could not influence its own test at run time. It is not a statement about the security of the code. No output of the factory may present it as either.

## Remaining dangers

- Code that detects the test situation and returns expected values only then.
- Code that changes the test harness or its results in memory or in the working directory of the verification run.
- A human who reads "verified" as more than it says.

## Why this is accepted

- The realistic failure of coding agents is changing files to pass. This is covered.
- Isolating arbitrary code from its harness is a project of its own. It would multiply the scope of the walking skeleton without serving its purpose, which is to prove the chain once from requirement to merge.
- Every change is reviewed by a human before it is approved (FR-022). In the comparison of stage D, a hidden evaluation test set gives a second view that the agent has never seen.
- The limit is stated openly in the threat model, and "verified" is defined so that it does not claim more.

## Conditions

- The binding boundary of the threat model holds: code written by the agent never has privileged access (SR-007). Experiment E1 showed on 23 Nov 2026 that this can be enforced, on the condition that the agent run holds read rights only (`docs/05-evaluation/experiments/E1-results-part-1.md`, tests 1.1, 1.4 and 1.6). If this condition is given up, this decision is void and is taken again.
- The definition of "verified" above is shown wherever the status is shown.

## Open before acceptance

Nothing. Both points that were open are answered:

- Where the coding agent may run: the instructor confirmed on 23 Nov 2026 that it may run unattended outside a codespace, with the team key as a secret of a CI service (see `docs/00-research/course-assignment.md`).
- Whether the platform can enforce the binding boundary of SR-007: yes, see the first condition above.

## Review

This decision is taken again:

- after the MVP, before any further project type is supported;
- before the factory is used for a project that is not open;
- at once, if a verification is found to have been influenced by the code under test.

## Accepted by

Names, date: (open)