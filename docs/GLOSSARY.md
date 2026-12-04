# Glossary

The terms a newcomer meets, each in one or two sentences, with the place that defines it. In alphabetical order. Where this page and a specification differ, the specification is right.

| Term | Meaning | Defined in |
| --- | --- | --- |
| Acceptance test | A test that says when a task is fulfilled. It is written and approved before the agent runs, and the agent cannot change it. | [record-formats.md](03-architecture/spec/record-formats.md) |
| Adapter | The part of the core that reaches a coding agent. `claude-code` runs Claude Code in a job on GitHub; `scripted` replays a prepared change for tests. | [adapter-contract.md](03-architecture/spec/adapter-contract.md) |
| ADR | Architecture decision record: one decision with its reasons and its status. Only the human sets a record to "accepted". | [03-architecture/adr/](03-architecture/adr/) |
| Approval | A record signed with the human key: of the states of a task and its tests, or of the change of a run. A review on GitHub is not an approval. | [ADR-0005](03-architecture/adr/ADR-0005-approvals-and-merge.md) |
| Attestation | A statement signed by GitHub that a workflow produced a file. The verification result is attested, so the factory need not trust the agent about it. | [ADR-0004](03-architecture/adr/ADR-0004-evidence-by-attestation.md) |
| Blocker | A record that says why a run stopped and waits for the human. The human decides it with `factory decide`: retry or abandon. | [record-formats.md](03-architecture/spec/record-formats.md) |
| Chain | Everything that belongs to one requirement: tasks, tests, approvals, runs, evidence, merge. `factory chain REQ-…` shows it as a tree. | [command-line.md](03-architecture/spec/command-line.md) |
| Change package | What the agent hands back: the changed files of one run. The core checks it before it becomes a commit on a task branch. | [ADR-0002](03-architecture/adr/ADR-0002-agent-execution-and-change-package.md) |
| Change request (RC) | A recorded change of approved requirements: a row `RC-…` in the change records, in force only when the human has approved it. | [changes.md](02-requirements/changes.md) |
| CLI | The command line `factory`, the only way to operate the factory. | [command-line.md](03-architecture/spec/command-line.md) |
| Coding agent | The AI program that writes the change, for example Claude Code. The factory contains none; it reaches one through an adapter. | [ADR-0007](03-architecture/adr/ADR-0007-coding-agents-and-access.md) |
| Command center | The view of the factory in a browser, served by `factory serve` on the own machine. It only reads; an action is shown as the command to type. | [contract.md](03-architecture/spec/command-center/contract.md) |
| Confidentiality | A field of the frame: `open`, `restricted` or `local only`. Only an open project can be exported publicly. | [record-formats.md](03-architecture/spec/record-formats.md) |
| Contract | The agreement between server and frontend, `factory/command-center/0`: resources, fields, schemas, fixtures. The frontend depends on nothing else. | [contract.md](03-architecture/spec/command-center/contract.md) |
| Core | The Python code that checks records, derives every status and decides whether a merge is allowed: `src/factory/` without `cli/`, `center/` and `adapters/`. | [ARCHITECTURE.md](ARCHITECTURE.md) |
| Decision | A record signed with the human key that answers a blocker. Not the same as a decision record (ADR). | [record-formats.md](03-architecture/spec/record-formats.md) |
| Default branch | The branch `main` of a project. Requirements, tasks, tests, the frame and the shipped files count only as they are there. | [system-architecture.md](03-architecture/system-architecture.md) |
| Evidence | The record of a verification: which state was tested, with which tests, with which result, and the attestation of it. | [ADR-0004](03-architecture/adr/ADR-0004-evidence-by-attestation.md) |
| Fixture | An example answer of the contract as a JSON file, one per resource and case (normal, warning, empty, error). The mock mode answers with fixtures. | [frontend-handoff.md](03-architecture/spec/command-center/frontend-handoff.md) |
| Frame | The file `.factory/frame.yaml` of a project: its name, its approvers, its coding agent, its confidentiality. | [record-formats.md](03-architecture/spec/record-formats.md) |
| Gate | The workflow `approval-gate` in a project. It checks approval and evidence again before a merge, independently of the tool. | [github-and-ci.md](03-architecture/spec/github-and-ci.md) |
| Human, the | The person who approves requirements, tasks and changes and decides blockers, and who holds the human key. Today one person, the owner of this repository. | [development-workflow.md](04-engineering-process/development-workflow.md) |
| Human key | The SSH key that signs approvals, rejections and decisions. It has a passphrase, is held by no key agent, and the factory stores no path to it. | [rights-and-credentials.md](04-engineering-process/rights-and-credentials.md) |
| Inbox | Everything that waits for the human: tasks to approve, changes to approve, blockers to decide. `factory inbox`, and "Needs you" in the command center. | [command-line.md](03-architecture/spec/command-line.md) |
| Mission Control | The first screen of the command center: what waits for the human, whether a run is open, the latest merged change, the sums. | [contract.md](03-architecture/spec/command-center/contract.md) |
| Mock mode | `factory serve --mock`: the command center with the fixtures as its data. Needs no project, no key and no network. | [frontend-handoff.md](03-architecture/spec/command-center/frontend-handoff.md) |
| Owner | In identifiers, the human: the principal `owner@role-human`, the branch prefix `owner/`, the scripts under `tools/owner/`. In a specification, "the owner of a project" is the GitHub account that owns the repository. | [development-workflow.md](04-engineering-process/development-workflow.md) |
| Owner change | A change by the human outside a task, for example a new requirement or test, on a branch that starts with `owner/`, merged with `factory merge owner`. | [ADR-0009](03-architecture/adr/ADR-0009-owner-changes.md) |
| Principal | The name a key has in the list of signers, with its role as suffix: `…@role-human` or `…@role-factory`. | [ADR-0005](03-architecture/adr/ADR-0005-approvals-and-merge.md) |
| Project | A repository on GitHub that the factory works on. The factory itself is not a project of the factory. | [integration-setup.md](04-engineering-process/integration-setup.md) |
| Protected files | Files a pull request may not change: `approvals.md`, `verification.md`, and the acceptance of a decision record. CI checks it. | [development-workflow.md](04-engineering-process/development-workflow.md) |
| Public export | `factory export --public FOLDER`: a static snapshot of the command center of an open project, without any command. | [command-line.md](03-architecture/spec/command-line.md) |
| Read-only boundary | The rule that the command center server and the frontend only read: `GET` only, no signing, no record, no merge, no call of GitHub. | [ARCHITECTURE.md](ARCHITECTURE.md) |
| Record | One signed fact of the process, as a YAML file in one commit of the records branch: approval, work order, run, evidence, blocker, decision, rejection. | [record-formats.md](03-architecture/spec/record-formats.md) |
| Recording key | The SSH key of the factory. It signs what the factory observes: work orders, run records, evidence, blockers. It cannot sign an approval. | [rights-and-credentials.md](04-engineering-process/rights-and-credentials.md) |
| Records branch | The branch `factory-records` of a project, which holds only records. Every commit is signed, and the core refuses a branch that was set back. | [ADR-0006](03-architecture/adr/ADR-0006-records-branch.md) |
| Rejection | A record signed with the human key that refuses the change of a run, with a reason. | [record-formats.md](03-architecture/spec/record-formats.md) |
| Requirement | In this repository: a verifiable statement with an identifier (`FR-…`, `IR-…`, `DR-…`, `QR-…`, `SR-…`, `CR-…`). In a project: the file `REQ-…` that tasks refer to. | [02-requirements/README.md](02-requirements/README.md) |
| Resource | One kind of answer of the contract, for example `overview`, `inbox`, `workflow`, each at a path under `/v0/`. | [contract.md](03-architecture/spec/command-center/contract.md) |
| Run | One attempt of an agent at one task, `RUN-…`, from its work order to its run record. | [record-formats.md](03-architecture/spec/record-formats.md) |
| Shipped files | The workflows and scripts the factory puts into a project. The factory refuses to work while they differ from the version it ships. | [ADR-0008](03-architecture/adr/ADR-0008-key-retirement-and-shipped-files.md) |
| Stage | Of the roadmap: A, A.1, B, C, D. Of a task in the command center: one of seven steps from requirement to merge, each with a state the core derives. | [vision.md](01-vision/vision.md), [command-line.md](03-architecture/spec/command-line.md) |
| State | The exact content of a file, named by its hash. An approval names states, so a file changed after the approval is no longer approved. | [record-formats.md](03-architecture/spec/record-formats.md) |
| Status | What the core derives from the records at the moment it is asked. No status is stored anywhere. | [system-architecture.md](03-architecture/system-architecture.md) |
| Stored head | The last commit of the records branch that the core checked, kept on the human's machine. A branch that no longer descends from it is refused. | [ADR-0006](03-architecture/adr/ADR-0006-records-branch.md) |
| Task | One piece of work for an agent, `TASK-…`, with its acceptance tests, belonging to one requirement. | [record-formats.md](03-architecture/spec/record-formats.md) |
| Task branch | The branch `factory/TASK-…/RUN-…` that holds the checked change of one run as one signed commit. | [ADR-0002](03-architecture/adr/ADR-0002-agent-execution-and-change-package.md) |
| Traffic light | The state of a project in the overview: ok, attention, blocked or unknown, always with its reason. The core computes it. | [command-line.md](03-architecture/spec/command-line.md) |
| Verification | The run of the acceptance tests in the workflow `verify-trusted`, with the tests taken from the default branch. | [ADR-0003](03-architecture/adr/ADR-0003-independent-verification.md) |
| Verification record (VR) | A row in `verification.md`: the human's record that a requirement was verified by inspection, demonstration or measurement. | [verification.md](02-requirements/verification.md) |
| Work order | The record that starts a run: which task, which states, which agent, which limits. Signed with the recording key. | [record-formats.md](03-architecture/spec/record-formats.md) |
| Work package | A unit of development work on the factory itself, small enough for one pull request, on a branch `wp/…`. | [development-workflow.md](04-engineering-process/development-workflow.md) |
| Zone | An area of trust: the human zone (the human's machine and keys), the agent zone (the job the agent runs in), the verification zone (the job that runs the tests). | [system-architecture.md](03-architecture/system-architecture.md) |
