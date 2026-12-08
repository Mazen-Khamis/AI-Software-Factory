# Changelog

## v0.2.0 – 8 Dec 2026

Stage A.1: operating the factory with less effort. Still a prototype; the report of the release is [docs/releases/v0.2.0-report.md](docs/releases/v0.2.0-report.md).

### What stage A.1 adds

- **A command center in the browser**, local and read-only: `factory serve` shows what waits for the human, the stages of every task, the records as a timeline, the agents and the costs; a traffic light with its reason; a palette and an address for every selection; a mock mode with example data that needs no project, no key and no network (RC-003, RC-006, RC-007, RC-008). Passed checks of the records are kept in a local cache; a stream of events tells the page to fetch again; `factory graph` reads a graph of the code that Graphify wrote; `factory export --public` writes a static snapshot of an open project.
- **Sessions** (RC-005, ADR-0013): `factory session open` asks the passphrase of the human key once and makes a session key under a signed policy of the project, for at most four hours and ten approvals. The approvals and rejections of the session are signed with that key, the gate checks grant, policy, time and count, and `factory session close` ends it. While a session is open, the command center approves or rejects a change with a confirmed click; without one, every action stays a command as text.
- **An assistant** in the tab `Ask` of the command center (RC-009, ADR-0012): a question is answered by a model of the provider from the factory's own reading functions, with an API key of its own and a spending limit set at the provider. It reads, explains and moves the view; it approves, signs and writes nothing, and works only for a project that is `open` or named by the human.
- **`factory init`** (RC-010, ADR-0014): one command turns a GitHub repository with a local clone into a factory project. It plans every step of `github-and-ci.md` 7 and 8, writes the missing files, commits them signed with the human key, pushes or opens a pull request on a protected `main`, creates the records branch and sets every setting of GitHub through the `gh` login of the human, each change shown and confirmed, read back afterwards and never lowered. `--dry-run` shows the plan and changes nothing.
- **The coding agent under a Windows user of its own** (D-5 of RC-003): the development agent works in a clone of its own without the keys, the configuration or the `gh` login of the human; `AGENTS.md` names the rule.
- **`factory doctor`** says whether the two API key variables are set, whether an ssh-agent holds keys, and reads every setting of the baseline; `factory init` sets the two that are settings.
- **Entry documents** for a newcomer: the README with a quickstart, `ARCHITECTURE.md`, `GLOSSARY.md`, `CONTRIBUTING.md`, the handbook of the command center; the schemas of the records ship with the package.

### Where it was shown

- Sessions, live on the reference project: TASK-0004 of `trusscalc` approved in a session from the command center and merged with the gate passing (VR-015, passed with open points).
- `factory init` on a fresh public repository to READY, and on the reference project with no planned change (VR-016, passed with findings; the four findings are fixed in this release).
- The command center, the assistant and the isolation of the agent have no verification record of their own; their tests are in the unit suite and in the browser checks.

### Known open

- The open points of VR-015: a rejection in a session, an end by time or by count, and the gate refusing a bad session approval were not shown live; the record does not say whether the approval came by click or by command line.
- ADR-0014 keeps variant C: a command that signs runs only from a clean checkout of `main` of the factory; variant A, a release verified against an approved digest, is deferred to a change request of its own.
- ADR-0011, a second human contributor, is proposed and not accepted; the factory is still operated by one person.
- BL-1: no regular procedure for a human key that is lost or stolen; the re-keying of 6 Dec 2026 was a recorded exception.
- The command center shows what the core delivers and nothing more; the deferred views and ideas of [command-center-backlog.md](docs/07-optimization/command-center-backlog.md) are for v0.2.x.
- The rows RC-005 to RC-009 of `changes.md` still carry the words "Proposed, not in force" in their text although each row is approved, and the approval table of the RC-005 draft is empty; only the human changes them.
- The clone of the development agent cannot be mounted into Docker Desktop under the agent's Windows user (the files are shared with the rights of the user who runs Docker Desktop); the agent copies its tree into the container instead.
- Keys, the token of the agent and the secrets of a project repository are still made by hand.

### What this release changed

- Version `0.2.0` in `pyproject.toml`; this entry; the report of the release.
- A task whose latest blocker was decided `abandon` no longer asks a new approval of its states in the inbox and no longer says "needs you" in the workflow (FR-146, FR-150).
- The README, `ARCHITECTURE.md`, `GLOSSARY.md`, the map of the documentation and the handbook of the command center describe v0.2: sessions, the assistant, `factory init`, and the two `POST` routes of the server.
- Records of approval and verification, change records and accepted decision records keep their wording.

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
