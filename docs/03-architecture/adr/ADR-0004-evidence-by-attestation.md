# ADR-0004: Evidence Is a Result File with a Signed Attestation

Status: proposed, 24 Nov 2026. Decision D3 of the [system architecture](../system-architecture.md). Follows the [architecture principles](../principles.md).

## Requirements served

FR-081 (evidence bound to the exact state and the approved tests), DR-022 (what evidence records), DR-025 (evidence stays valid without the system that produced it), SR-007, SR-024 (origin and integrity of a record can be verified).

## Alternatives considered

| Alternative | Why not chosen |
| --- | --- |
| The result of the run on the platform is the evidence | Runs and logs are gone after 90 days at most (E1, test 1.10), and checking them needs the platform. |
| The verification job writes the evidence record itself | That job runs code of the agent and must hold no write right (SR-007). |
| The core signs the result with the recording key of the factory | Proves only that the core wrote it, not that it came from the trusted run. |

## Decision

1. The verification job writes a result file. It names the state of the approved acceptance tests, the base commit of the work order, the commit of the task branch that was verified, the identity of the run, and the outcome.
2. A separate job, which executes no code of the task branch, creates a signed attestation of this file with `actions/attest-build-provenance`.
3. The core verifies the attestation (`gh attestation verify`) and accepts it only if all of the following hold:
   - the signature and the digest of the result file verify against the trusted root;
   - the attestation comes from the project repository, identified also by its unchanging repository identifier, and from the expected workflow file on the default branch, matched exactly (`--cert-identity`), not as a pattern;
   - the run named in the attestation is the verification run recorded for this task;
   - the result file names the approved acceptance tests, the base commit specified by the work order, and the commit of the task branch that was verified.

   The core does not take these values from the result file alone. It compares them with what it knows from trusted sources: the base commit from the work order, the verified commit from the task branch the core itself wrote (ADR-0002) and the head of the pull request, the run from its own record of the start. Evidence may record a failed outcome; only a passed outcome lets the status become verified.

   The human approval of the change is checked separately, before the merge (ADR-0005).
4. The core writes the evidence record to the records branch, with the result file, the bundle of the attestation and the trusted root. The core takes the trusted root from GitHub itself (`gh attestation trusted-root`), never from the verification run or from the evidence it is about to check. The evidence record is signed with the recording key of the factory (ADR-0006), so a later change to the stored root is noticed.

## Reasons

- The attestation names the workflow file on the default branch, the commit, the trigger and the run. It was verified later with the saved file, bundle and trusted root, and a changed file failed (E1, test 1.9).
- Attestations are a function of the platform. Only the checks of point 3 are built (principles, rule 4).

## Remaining risks

- A valid attestation proves where a result comes from. It does not prove that the tests are correct or complete, and it does not prove that the code under test could not influence the result (see the [risk decision](ADR-0001-risk-acceptance-code-under-test.md)).
- The result file is written in the job that runs the code under test. The attestation proves the origin of the file, not that the code could not change it before it was attested.
- The test of 1.9 ran in a public repository, and the network was not cut during the later verification.
- `gh attestation verify` before version 2.97.0 matched the signer workflow as a pattern without escaping it, so a look-alike name could pass (CVE-2026-64655). The minimum version of `gh` is fixed in the specification of GitHub and CI and raised with every later advisory on this command. E1 used version 2.89.0, but test 1.9 did not rely on the signer workflow.
- The check of the signer workflow and of the run identity was not part of test 1.9. It becomes an acceptance test of stage A: an attestation from another workflow, or of another run, must be rejected.

## Accepted by

Names, date: Mazen Khamis, 24 Nov 2026