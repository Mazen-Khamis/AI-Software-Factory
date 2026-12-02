# AI Software Factory

A command-line tool that puts a coding agent inside an engineering process it cannot change: acceptance tests are approved before the agent starts, verification runs out of its reach, and nothing is merged without a human approval and passed evidence.

> **Status: stage A prototype, release v0.1.0 (30 Nov 2026).** This is a walking skeleton that proves one controlled chain for one project type. It is not a finished engineering organisation, and it is not yet easier to use than a coding agent alone. See [what stage A can and cannot do](#what-stage-a-can-and-cannot-do).

## The problem

A coding agent can implement, test and review software. Without an engineering process that is enforced independently of it, two things are not guaranteed:

- the acceptance criteria may be defined or changed by the same agent that implements against them;
- approvals and verification evidence may not be preserved systematically, so that later nobody can show which state was approved, which state was tested, and which state was merged.

## The idea

1. **Tests first, and approved.** A requirement, a task and its acceptance tests are written and approved by a human before any agent runs.
2. **The agent cannot change them.** The agent works on a branch of its own with read rights; a change to an approved test or to the verification itself makes the change unacceptable.
3. **Verification out of the agent's reach.** The acceptance tests run in a CI workflow taken from the default branch, not from the agent's branch, and the result is attested by the platform.
4. **Merge only with approval and passed evidence.** A change reaches the default branch only if a human approved exactly this state and passed evidence exists for exactly this state. A gate on the platform checks both again, independently of the tool.

Every step leaves a signed record on a separate branch of the project repository, so the whole chain can be shown afterwards with one command.

```mermaid
flowchart TD
    A["Requirement, task and acceptance tests<br/>written in the project repository"] --> B{"Human approves<br/>the task"}
    B -->|"approval, signed with the human key"| C["Work order"]
    C --> D["Coding agent implements<br/>on a task branch, read rights only"]
    D --> E["Independent verification in CI<br/>tests from the default branch"]
    E -->|passed| F{"Human reads the change:<br/>approve or reject"}
    E -->|"failed or not executable"| G["Blocker"]
    D -->|"run did not finish"| G
    F -->|approve| H["Merge by the factory<br/>gate checks approval and evidence"]
    F -->|reject| I["Rejection with its reason"]
    G --> J{"Human decides<br/>the blocker"}
    J -->|retry| C
    J -->|abandon| K["Task stays unmerged"]

    R[("Records branch<br/>every record a signed commit")]
    B -.->|approval| R
    C -.->|work order| R
    D -.->|run record| R
    E -.->|evidence| R
    F -.->|approval or rejection| R
    G -.->|blocker| R
    J -.->|decision| R
```

The dotted lines are the point: a record is written at every step, not only after the merge. Approvals, rejections and decisions are signed with the human key; work orders, run records, evidence and blockers with a recording key of the factory. The merge itself is a commit on the default branch that the records point to.

## Terms

- **The human** is the person who approves requirements, tasks and changes and decides blockers. In stage A this is one person, who holds the human key. The documents of this repository say "the human" for this person.
- **Owner** survives in identifiers, because it is part of names that are in use: the principal `owner@role-human` in the list of signers, the branch prefix `owner/`, the command `factory merge owner`, the scripts under `tools/owner/`. In the specifications, "the owner of a project" is the GitHub account that owns the repository.
- **Owner change** (`factory merge owner`): a change by the human outside a task, for example a new requirement, task or test, made on a branch whose name starts with `owner/` and checked by the same gate.
- **Frame**: the file `.factory/frame.yaml` of a project. It names the project, its approvers and the coding agent.
- **Shipped files**: the workflows and scripts the factory puts into a project repository. The factory refuses to work while they differ from the version it ships.

## What stage A can and cannot do

Figures are those of [stage-a-findings.md](docs/07-optimization/stage-a-findings.md) and of the verification records VR-009 to VR-014 in [verification.md](docs/02-requirements/verification.md). They come from a few runs on small repositories and are not a benchmark.

| | Stage A |
| --- | --- |
| **Can: the whole chain with a real agent** | Claude Code implemented tasks of the reference project (a truss calculator in Python) against acceptance tests it could not change; verification, approval and merge followed, each with its record (VR-014). The agent needed about 1.5 and about 3 minutes for two tasks, both correct on the first run. |
| **Can: the same chain without a model** | A test adapter replays a prepared change. Three passes on the same approved states, from two fresh clones, each ended in a merge (VR-014). |
| **Can: stop and ask** | A run with a turn limit of 1 ended in a recorded blocker and no task branch (VR-014). Time limit, unknown model, a revoked credential and a start refused by the platform each ended as the adapter contract says, in an integration suite of 21 passed tests with real runs (VR-011). |
| **Can: refuse a merge** | A change with forged evidence was refused by the gate; a change whose base had moved was refused by the tool and by the platform (VR-009). |
| **Can: show the chain** | `factory chain` shows requirement, tests, approvals, run, evidence and merge with their states (VR-014). |
| **Can: check a project's setup** | `factory doctor` checks the environment and the rules of the project repository in nine lines; it found every gap during the trials. |
| **Cost of operating it** | High. The human needed over an hour to set up one project by hand and hours in all for setup, signatures and replacing shipped files, against minutes of agent work. Every approval, rejection and decision asks for the passphrase of the human key. The human time was not measured. |
| **Not yet: a team of agent roles** | One implementing agent and the verification. Analyst, architect, planner, test designer and reviewer do not exist; the human writes requirement, task and tests. |
| **Not yet: a sandbox in which the agent runs tests** | The agent has no shell. It cannot run a test; a mistake shows only in the verification. |
| **Not yet: correction of its own errors by the agent** | A failed verification is a blocker for the human. A retry is a new run after a human decision; nothing of the failure is fed back automatically. |
| **Not yet: a command center** | No graphical interface. Everything is the command line, Git and, for several steps, the web pages of GitHub. |
| **Not yet: automated project setup** | Repository settings, rules, keys and secrets are set by hand; `factory doctor` only checks them. |
| **Not yet: autonomous orchestration of several tasks** | One task and one run at a time, each started by the human. |
| **Other known limits** | One project type (an engineering tool in Python with a command line). Only GitHub. Only Claude Code as a real agent. Windows was the machine of the trials; the full test suite is slow there. Whether unattended use of a subscription token fits the provider's terms is an open check (VR-014). One finding is open and not reproduced: a right passphrase was refused twice (VR-012). |

Stage A showed that the safety controls that were tested hold. It did not show that using the factory is easier, faster or more valuable than working directly with a capable coding agent; that is the question of the later stages.

## Trying it

Setup is manual and takes over an hour today. There is no installer and no hosted version. The two guides were written for the trials of stage A and name the repositories that were used then; read them as a record of what was done, and replace the repository names with your own.

**What you need**

| Tool | Version | Where it is stated |
| --- | --- | --- |
| Python | 3.12 | [integration-setup.md](docs/04-engineering-process/integration-setup.md), section 0; the devcontainer |
| Git | as in the devcontainer image; no version is pinned | [.devcontainer/Dockerfile](.devcontainer/Dockerfile) |
| GitHub CLI `gh` | 2.102.0 or later, logged in | integration-setup.md, section 0; pinned to 2.102.0 in the devcontainer |
| Gitleaks | 8.30.1 exactly | the devcontainer; `tools/check_devcontainer.sh` |
| actionlint | 1.7.12 exactly, for development only | the devcontainer |
| Two SSH keys of type ed25519 | a human key with a passphrase, not held by a key agent, and a recording key | integration-setup.md, section 0 |
| A GitHub repository for the project | public: the attestation of the verification result was only tried there | integration-setup.md, section 0 |
| For a real agent | Claude Code, pinned to 2.1.330 in the agent job, with a token as a secret of the project repository | [model-provider.md](docs/03-architecture/spec/model-provider.md) |

**Install**

```
git clone <address of this repository> factory
cd factory
python -m venv ../venv
../venv/bin/python -m pip install -e ".[dev]"
../venv/bin/factory --help
```

On Windows the two programs are `..\venv\Scripts\python.exe` and `..\venv\Scripts\factory.exe`. Or open the repository in its devcontainer, which installs the same packages and the pinned tools.

**Run the tests of the factory itself**

```
python -m pytest
```

The unit suite calls neither GitHub nor a model. It takes about ten minutes on Linux.

**Set up a project and run a task**

- [integration-setup.md](docs/04-engineering-process/integration-setup.md): setting up a project repository step by step, including the rules of the repository and the replacement of shipped files.
- [walking-skeleton.md](docs/04-engineering-process/walking-skeleton.md): the walking skeleton from a fresh clone, first with the test adapter, then with Claude Code.

## Commands

Every command ends with an exit code of a fixed set and a line `Next:` that names the likely next command; `--json` gives one JSON object instead.

| Command | What it does |
| --- | --- |
| `factory doctor` | checks the environment and the project |
| `factory inbox` | shows everything that waits for the human |
| `factory status [--all]` | shows the table of runs |
| `factory chain REQ-…` | shows the chain of a requirement as a tree |
| `factory approve task TASK-…` | approves the states of a task (human key) |
| `factory run TASK-… [--no-wait]` | starts a task and follows its run |
| `factory resume RUN-…` | follows a run again |
| `factory verify RUN-…` | follows the verification of a run |
| `factory approve change RUN-…` | approves the change of a run (human key) |
| `factory reject RUN-… --reason "…"` | rejects the change of a run (human key) |
| `factory decide BLK-… retry --note "…"` | decides a blocker (human key) |
| `factory merge RUN-…` | merges an approved change |
| `factory merge owner owner/…` | merges an owner change, a change by the human outside a task |
| `factory shipped --before … --factory …` | checks a project after its shipped files were replaced |
| `factory use` | shows the use per access and model, as the agent reported it |

The specification is [command-line.md](docs/03-architecture/spec/command-line.md).

## Roadmap

| Stage | State | Content |
| --- | --- | --- |
| A | released as v0.1.0 | Walking skeleton: one requirement through the whole chain, by command line, with one agent and a test adapter. |
| A.1 | planned; its change record [RC-003](docs/07-optimization/RC-003-stage-a1-draft.md) is a draft and not approved | Operating the factory with little effort: project setup by one command, guided execution, tests that reach the platform, a release of the shipped files. No new agent roles. |
| B | not started | Roles and approvals: analyst, architect, planner, test designer and reviewer; several tasks; change impact. |
| C | not started | Command center, hosted, with sign-in for invited users. |
| D | not started | Comparison of "agent alone" against "agent with factory" on prepared changes. |

The stages B to D are those of the [vision](docs/01-vision/vision.md), section 11. Their order and content may change with RC-003.

## Documentation

| Document | Content |
| --- | --- |
| [Vision](docs/01-vision/vision.md) and its [change history](docs/01-vision/changes.md) | Why the project exists, its goals, principles, stages and non-goals |
| [Requirements](docs/02-requirements/README.md) | Verifiable requirements by category, with [approvals](docs/02-requirements/approvals.md), [change records](docs/02-requirements/changes.md), [verification records](docs/02-requirements/verification.md) and [coverage](docs/02-requirements/coverage.md) |
| [Architecture principles](docs/03-architecture/principles.md) | The rules every architecture decision refers to |
| [System architecture](docs/03-architecture/system-architecture.md) | Boundaries, components, interfaces and information flows |
| [Decision records](docs/03-architecture/adr/) | ADR-0001 to ADR-0009 |
| Specifications: [record formats](docs/03-architecture/spec/record-formats.md), [adapter contract](docs/03-architecture/spec/adapter-contract.md), [GitHub and CI](docs/03-architecture/spec/github-and-ci.md), [model provider](docs/03-architecture/spec/model-provider.md), [command line](docs/03-architecture/spec/command-line.md) | The contracts and formats the code implements |
| [Development workflow](docs/04-engineering-process/development-workflow.md) and [rules from requirements](docs/04-engineering-process/rules-from-requirements.md) | How the factory itself is developed |
| [Rights and credentials](docs/04-engineering-process/rights-and-credentials.md) | Which key and which token exists where, and what each may do |
| [Integration setup](docs/04-engineering-process/integration-setup.md) and [walking skeleton](docs/04-engineering-process/walking-skeleton.md) | The guides of stage A |
| [Experiment E1](docs/05-evaluation/experiments/E1-agent-execution-and-trust.md) with results [part 1](docs/05-evaluation/experiments/E1-results-part-1.md) and [part 2](docs/05-evaluation/experiments/E1-results-part-2.md) | Whether the platform can enforce the security requirements, and how each agent behaves |
| [Plan of stage A](docs/06-backlog/stage-a-plan.md) | The work packages of the walking skeleton |
| [Optimization](docs/07-optimization/README.md): [findings of stage A](docs/07-optimization/stage-a-findings.md), [draft RC-003](docs/07-optimization/RC-003-stage-a1-draft.md), [proposal for `factory init`](docs/07-optimization/factory-init.md) | What the use of stage A taught, and what is proposed because of it |
| [Research](docs/00-research/Research_Results.md) | A compact journal of the literature |
| [Archive](docs/90-archive/) | Documents from before version 1.0 of the vision, superseded; their links may point to files that no longer exist |
| [AI use log](docs/ai-use-log.md) | Every work session in which an AI was used, and how its result was checked |
| [Release v0.1.0](docs/releases/v0.1.0-report.md) and [CHANGELOG](CHANGELOG.md) | What this release contains and what was changed for it |

Most of this repository, code and documents, was written with AI tools under the review of the human; the AI use log says which part by which tool. [AGENTS.md](AGENTS.md) holds the rules for coding agents that work in this repository.

### Repository layout

```text
.
├── src/factory/         the Python package: core, adapters, command line, shipped files
├── tests/               pytest tests; every test names its requirement
├── schemas/             JSON Schemas of the records and of the command line's JSON form
├── tools/               checks, generators, and the earlier scripts under tools/owner/
├── docs/                the documents listed above
├── .devcontainer/       development environment with pinned tools
└── .github/             CI of this repository
```

## License

MIT, see [LICENSE](LICENSE).
