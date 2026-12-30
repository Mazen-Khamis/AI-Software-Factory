<div align="center">

# SYNAPT

**A personal engineering command center where AI agents build software, and an independent process proves that what they built is what you approved.**

[![tests](https://github.com/Mazen-Khamis/AI-Software-Factory/actions/workflows/tests.yml/badge.svg)](https://github.com/Mazen-Khamis/AI-Software-Factory/actions/workflows/tests.yml)
[![release](https://img.shields.io/github/v/release/Mazen-Khamis/AI-Software-Factory)](https://github.com/Mazen-Khamis/AI-Software-Factory/releases)
[![license: MIT](https://img.shields.io/badge/license-MIT-blue)](LICENSE)

![The SYNAPT workspace overview](docs/images/synapt-overview.png)

</div>

> **Status: prototype.** SYNAPT is the product name of the Agentic Software Factory since vision 1.4 (30 Dec 2026); the repository keeps its name. Stages A to C.1 are released (v0.1.0 to v0.4.0); stage C.2 part 3, the SYNAPT command center, is built and in its live acceptance. Nothing here is a finished engineering organisation.

## Why

A coding agent can implement, test and review software. The open question is trust: why should anyone believe that code made by an AI does what was asked? Without a process enforced independently of the agent, two things are not guaranteed:

- the acceptance criteria may be written or changed by the same agent that implements against them;
- approvals and test results may not be kept, so that later nobody can show which state was approved, which was tested and which was merged.

SYNAPT answers with signed evidence, not with a promise. Approvals are signed with a key only the human holds, the test result is attested by the platform, and a gate checks both again before a merge. The whole chain from requirement to merge can be shown afterwards.

## How it works

```mermaid
flowchart TD
    I[You tell the General Manager an idea] --> P[It prepares a project; you approve]
    P --> R[Repository on GitHub, frame signed with your key]
    R --> O[The Operations Manager clarifies requirements and drafts a plan with you]
    O --> A[You approve requirement, tests and plan: one signature]
    A --> W[Agents implement on their own branches]
    W --> V[Tests run in CI, out of the agents' reach]
    V --> X[Reviewer and Security Engineer check every change]
    X --> G{Gate: approved state and passed evidence for exactly this commit?}
    G -- yes --> M[Merge, with a signed record]
    G -- no --> S[Stop, with a recorded reason]
```

Six rules hold the team together (vision, section 3): the roles and their order are given by the factory; roles hand over through artifacts, not chat; whoever writes code does not set what it is measured against; nothing is merged without the human's signature or a plan the human approved; every step leaves a signed record; and a manager's answer is never a source of state: a conversation never approves anything by itself.

## What you see

| | |
| --- | --- |
| ![General Manager](docs/images/synapt-general-manager.png) | ![Engineering network](docs/images/synapt-engineering-network.png) |
| **General Manager.** Ask what waits for you or what to focus on; it answers from the records with sources, and prepares actions, such as a new project, that only your dialog confirms. Every answer shows its tokens and cost. | **Engineering network.** Every record of a project from requirement to release, top to bottom, with the modes overview, focus and impact; selecting a node shows its real content. |

- **Workspace:** overview with projects, decisions due, requirements, cost and the memory as a graph; General Manager; Live Operations; Inbox; Agent Registry; Settings that show every connection and the command that fixes what is missing.
- **Project:** overview with its own Operations Manager, Engineering, Operations, Decisions.
- **Honest states:** a part without a value says whether it has no data, is unavailable, is planned, waits for a decision, or needs an authorisation it does not have. An error is never shown as zero.

## Security model in one paragraph

Three keys, three jobs. The **human key** stays in the owner's terminal and signs what only the owner may decide: the frame of a project, plans, owner changes. The **session key** is unlocked once when the server starts and signs, inside a policy the owner signed, the routine approvals made in the browser; it never signs a frame. The **recording key** writes records that decide nothing. Agents run under their own operating-system account, never see a key or the owner's GitHub login, push only `wp/*` branches and open draft pull requests. The gate in CI re-checks every signature and every piece of evidence before a merge. Details: [ARCHITECTURE.md](docs/ARCHITECTURE.md) and the security requirements in [docs/02-requirements](docs/02-requirements).

## Quickstart: the command center in five minutes

You need Git and Python 3.12 or later. Nothing else: no account, no key, no project.

bash (Linux and macOS):

```bash
git clone https://github.com/Mazen-Khamis/AI-Software-Factory.git synapt
cd synapt
python3 -m venv ../venv
../venv/bin/python -m pip install .
../venv/bin/factory serve --mock
```

cmd and PowerShell (Windows):

```shell
git clone https://github.com/Mazen-Khamis/AI-Software-Factory.git synapt
cd synapt
python -m venv ..\venv
..\venv\Scripts\python -m pip install .
..\venv\Scripts\factory serve --mock
```

Open the address it prints, `http://127.0.0.1:8787/`. Mock mode shows example data from the fixtures of the contract, without GitHub, a key or a network. `Ctrl+C` ends the server.

## Using it with a real project

You need, besides Python and Git: the GitHub CLI `gh` logged in, Gitleaks 8.30.1, two ed25519 SSH keys (a human key with a passphrase and a recording key), and for real agents a Claude subscription token as a secret of the project repository. The managers use an API key of their own, set as the environment variable `FACTORY_ASSISTANT_API_KEY` with a spending limit at the provider, never `ANTHROPIC_API_KEY`.

Check keys, tools and projects; create a project with its repository; start the server with a session (one passphrase, then approve and merge in the browser).

cmd, PowerShell and bash:

```shell
factory doctor
factory project create NAME --confidentiality open --description "…"
factory serve --session
```

Step by step: [integration-setup.md](docs/04-engineering-process/integration-setup.md). To work on the factory itself: `pip install -e ".[dev]"` and [CONTRIBUTING.md](CONTRIBUTING.md).

## Commands

Every command ends with an exit code of a fixed set and a line `Next:` that names the likely next command; `--json` gives one JSON object instead.

| Command | What it does |
| --- | --- |
| `factory doctor` | checks the environment and the project |
| `factory init [--dry-run]` | sets up a clone as a project: the plan, then the missing files, their signed commit, the records branch and the settings of GitHub (human key, `gh` login) |
| `factory intent TASK-… "…"` | drafts a task from your intent with the drafting agent on a branch `draft/TASK-…` (recording key) |
| `factory inbox` | shows everything that waits for the human |
| `factory status [--all]` | shows the table of runs |
| `factory chain REQ-…` | shows the chain of a requirement as a tree |
| `factory approve task TASK-… [--from draft/TASK-…]` | approves the states of a task; with `--from`, merges its draft first (human key) |
| `factory approve plan PLN-…` | approves a plan of several tasks with one signature, its team shown in the summary (human key) |
| `factory plan list\|status\|run\|pause\|resume` | shows the plans with their attempts, grades and budget; works a plan off within its budget (recording key); pauses or resumes it |
| `factory run TASK-… [--no-wait]` | starts a task and follows its run |
| `factory resume RUN-…` | follows a run again |
| `factory verify RUN-…` | follows the verification of a run |
| `factory approve change RUN-… [--session]` | approves the change of a run (human key, or the session key) |
| `factory reject RUN-… --reason "…" [--session]` | rejects the change of a run (human key, or the session key) |
| `factory session open [--plan PLN-…]\|status\|close` | opens a session whose own key approves changes for at most four hours; with `--plan`, the core approves changes of grade 1 of that plan itself |
| `factory decide BLK-… retry --note "…"` | decides a blocker (human key) |
| `factory merge RUN-…` | merges an approved change |
| `factory merge owner owner/…` | merges an owner change, a change by the human outside a task |
| `factory shipped --before … --factory …` | checks a project after its shipped files were replaced |
| `factory use` | shows the use per access and model, as the agent reported it |
| `factory roles` | prints the catalog of roles with their rules and the model the configuration names; reads no project |
| `factory gm run\|proposals\|dismiss` | one run of the General Manager over every registered project; the open proposals, ranked; the dismissal of one |
| `factory overview` | shows the state of the project with a traffic light and its reason |
| `factory workflow [TASK-…]` | shows the stages of each task, with their state and the next command |
| `factory graph` | shows the graph of the code, read from a file the tool Graphify wrote |
| `factory portfolio` | shows every registered project in one answer, with one inbox across them; never calls GitHub |
| `factory projects add\|list\|remove` | keeps the registry of your projects, paths of local clones in `%USERPROFILE%\.factory\projects.toml`; nothing is ever deleted |
| `factory serve [--mock] [--session]` | serves the command center on 127.0.0.1, read-only; with `--session`, opens a session per project in this terminal first, and the browser may then ask the core for the operations of ADR-0022 until the server stops; without a project, every registered project |
| `factory export --public FOLDER` | writes a static snapshot of the command center of an open project |
| `factory project create NAME --confidentiality open --description "…"` | creates a project with its repository on GitHub, its frame and its registration, in five named steps (human key, `gh` login) |
| `factory gm ask "…"` / `factory ops ask "…"` | asks the General Manager, or the Operations Manager of a project, from the terminal; answers come from the records |

The specification is [command-line.md](docs/03-architecture/spec/command-line.md).

## Roadmap

| Stage | State | Content |
| --- | --- | --- |
| A | v0.1.0 | Walking skeleton: one requirement through the whole chain by command line. |
| A.1 | v0.2.0 | Project setup by one command, guided execution, a release of the shipped files. |
| B | v0.3.0 | Several projects, intents, plans with graded approvals, a team with Reviewer and Security Engineer, a General Manager that proposes. |
| C.1 | v0.4.0 | The local command center as the working surface, with a session at the start of the server. |
| C.2 | built; live acceptance | Usable without help (RC-021 to RC-024), then **SYNAPT** (vision 1.4, RC-025, RC-026): workspace and projects, General and Operations Managers, one catalog of actions, projects created from a conversation, the engineering network and memory as graphs, agent registry, settings. |
| C.3 | not started | Hosted, with sign-in for invited users. |
| D | not started | Comparison of "agent alone" against "agent with factory" on prepared changes. |

The [vision](docs/01-vision/vision.md), section 11, is the source of these stages; every change goes through a change request in [changes.md](docs/02-requirements/changes.md).

## Where to go next

| You want to | Read |
| --- | --- |
| understand the idea and its limits | [vision.md](docs/01-vision/vision.md) |
| see how the parts fit | [ARCHITECTURE.md](docs/ARCHITECTURE.md) |
| find any document | [docs/README.md](docs/README.md) |
| look up a term | [GLOSSARY.md](docs/GLOSSARY.md) |
| change the code | [CONTRIBUTING.md](CONTRIBUTING.md), [AGENTS.md](AGENTS.md) |
| change the frontend | [src/factory/center/README.md](src/factory/center/README.md) |

## Repository layout

```text
.
├── src/factory/         the Python package: core, adapters, command line, command center, shipped files
├── tests/               pytest tests; every test names its requirement
├── schemas/             JSON Schemas of the records and of the command line's JSON form
├── tools/               checks, generators, and the earlier scripts under tools/owner/
├── docs/                the documentation; docs/README.md is its map
├── profiles/            reserved for project types; empty today
├── .devcontainer/       development environment with pinned tools
├── .claude/skills/      working rules that coding agents load
└── .github/             CI of this repository
```

Each of these folders, except the three whose name starts with a dot, has a `README.md` that says what is in it and what is not.


## License

MIT, see [LICENSE](LICENSE). Most of this repository, code and documents, was written with AI tools under the review of the human; the [AI use log](docs/ai-use-log.md) says which part by which tool.
