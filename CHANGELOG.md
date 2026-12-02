# Changelog

## v0.1.0 – 30 Nov 2026

The first release: stage A, the walking skeleton. A prototype, not a finished engineering organisation.

### What stage A does

- One requirement goes through the whole chain by command line: frame, requirement, task and acceptance tests; approval of the task; work order; a coding agent in a job of GitHub Actions; independent verification; evidence; approval of the change; merge.
- The acceptance tests are approved before the agent starts. A change that touches them, or what the verification executes, is not accepted.
- The verification runs from the default branch of the project, and its result is attested by the platform. The factory and a gate in the project repository each check approval and evidence before a merge.
- Every step is a signed record on a separate branch of the project repository: approvals, rejections and decisions with the human key; work orders, run records, evidence and blockers with a recording key.
- A run that does not finish, a failed verification and a verification that cannot be executed end in a blocker that the human decides.
- Two adapters behind one contract: Claude Code, and a test adapter that calls no model.
- Fifteen subcommands of `factory`, each with fixed exit codes, a line `Next:` and a JSON form.
- A change by the human outside a task (an owner change) goes through the same gate.

### Where it was shown

The verification records VR-009 to VR-014 in `docs/02-requirements/verification.md` hold the details.

- With the test adapter, three passes on the same approved states, from two fresh clones, each to a merge (VR-014).
- With Claude Code on the reference project, a truss calculator: two tasks merged, one run with a turn limit of 1 ended in a recorded blocker (VR-014).
- Twenty-one integration tests with real runs of the agent, among them a second start, a time limit, an unknown model and a revoked credential (VR-011).
- A change with forged evidence refused by the gate, and a change whose base had moved refused by the tool and by the platform (VR-009).
- The rules of a project repository read and checked through the API of the platform (VR-010, VR-013).

### Known limits

- Operating effort is high: over an hour to set up a project by hand; a passphrase for every approval, rejection and decision; several steps in Git and on the pages of GitHub. The human time was not measured.
- No agent roles besides the implementing agent and the verification. The human writes requirement, task and tests.
- The agent has no shell and cannot run a test. A failed verification is not fed back to it; a retry is a new run after a human decision.
- No graphical interface, no automated project setup, one task and one run at a time.
- One project type, GitHub only, Claude Code as the only real agent.
- Replacing the files the factory ships to a project needs a recorded exception in every project (ADR-0008).
- Open: no single command reproduces a merged state (QR-001); a project cannot be reset; a right passphrase was refused twice and the cause was not found (F1, VR-012); the check of the provider's terms for unattended use of a subscription token (VR-014).
- The gate still reports a failed call of `gh` without its endpoint and method (finding O-30); the tool itself does since this release.
- The specifications are drafts, several of them not reviewed; their status lines say which.

### What this release changed

- Documentation only, besides the version: no change to code, tests, schemas, workflows or shipped files.
- `README.md` rewritten for readers who do not know the project.
- `LICENSE` (MIT) and this file added; version `0.1.0` in `pyproject.toml`.
- Neutral wording in the documents: "the human" for the person who approves and decides. Identifiers that carry the word "owner" are unchanged.
- The constraints C1 to C9 of the vision and the requirements that named their source now say "external constraint"; C2 and C7 say what was suggested and foreseen from outside, not what the project does; the vision records this in its change history.
- Material without a purpose for the public tree was removed.
- Records of approval and verification, change records, accepted decision records and the rows of the AI use log keep their wording.
- `docs/releases/v0.1.0-report.md` lists what was changed, what was left, and why.
