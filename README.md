# AI Software Factory

The AI Software Factory is a command-line tool that puts a coding agent inside an engineering process the agent cannot change. A human writes and approves a requirement, a task and its acceptance tests before any agent runs. The agent then implements on a branch of its own, and the tests run in a CI workflow out of its reach. A change is merged only if the human approved exactly this state and passed evidence exists for exactly this state. Every step leaves a signed record in the project repository, and a local command center shows these records in a browser; inside a session opened in the owner's terminal when its server starts, it is also where the owner approves, merges and starts plans.

> **Status: prototype.** Stage A, the walking skeleton, was released as v0.1.0 (30 Nov 2026); stage A.1, the command center, sessions and `factory init`, as v0.2.0 (8 Dec 2026); stage B, which adds several projects, plans with graded approvals, a team of agent roles and a General Manager, as v0.3.0 (16 Dec 2026); stage C.1, which makes the local command center the owner's working surface with a session opened at the start of the server, as v0.4.0 (26 Dec 2026). This is not a finished engineering organisation, and it is not yet easier to use than a coding agent alone. See [what stage A can and cannot do](#what-stage-a-can-and-cannot-do).

## Why

A coding agent can implement, test and review software. The open question is trust: why should anyone believe that code made by an AI does what was asked? Without a process that is enforced independently of the agent, two things are not guaranteed:

- the acceptance criteria may be defined or changed by the same agent that implements against them;
- approvals and test results may not be kept, so that later nobody can show which state was approved, which was tested and which was merged.

The factory answers with signed evidence, not with a promise. Approvals are signed with a key only the human holds, the test result is attested by the platform, and a gate checks both again before a merge. The whole chain can be shown afterwards with one command.

## What works today

- **The whole chain for one project type** (an engineering tool in Python): requirement, approved tests, agent run, independent verification, approval, merge, each with its signed record. Details are in the [table below](#what-stage-a-can-and-cannot-do).
- **A command line**, `factory`; its [commands](#commands) are listed below.
- **Several projects in one factory**: a registry of local clones, a portfolio with one inbox across projects, and a General Manager that reads the portfolio and proposes what to do first, with the command you would run; it decides and signs nothing.
- **From an intent to a task**: you type a few sentences, a drafting agent asks its questions and writes the requirement, the task and the acceptance tests; you approve them with one signature.
- **Plans of several tasks**, approved once, worked off by the factory within a budget: correction attempts after a failed verification, a Reviewer and a Security Engineer on every change before a merge, and routine changes of grade 1 merged by the core inside a session, everything else waits for you.
- **A command center in the browser**, local: what waits for the human, the stages of every task, the records, the agents and the costs. Started without a session it is read-only and an action appears as the command to type; started with `factory serve --session` the owner answers drafts, approves, merges and starts or pauses plans there, each signed by the core with the session key inside the signed policy, never by the browser or the server. A public read-only view of an open project is published by GitHub Pages. An optional [assistant](#the-assistant-optional) answers questions about what it shows.
- **A mock mode** that shows the command center with example data, without a project, a key, GitHub or a network. The quickstart uses it.

## Quickstart: the command center in five minutes

You need Git and Python 3.12 or later. Nothing else: no account, no key, no project.

bash (Linux and macOS):

```bash
git clone https://github.com/Mazen-Khamis/AI-Software-Factory.git factory
cd factory
python3 -m venv ../venv
../venv/bin/python -m pip install .
../venv/bin/factory serve --mock
```

cmd and PowerShell (Windows):

```shell
git clone https://github.com/Mazen-Khamis/AI-Software-Factory.git factory
cd factory
python -m venv ..\venv
..\venv\Scripts\python -m pip install .
..\venv\Scripts\factory serve --mock
```

The last command prints `command center: http://127.0.0.1:8787/`. Open that address in a browser. You see Mission Control with the example project `trusscalc`; `Ctrl+K` opens a palette that jumps anywhere, and `?` lists the keys. `Ctrl+C` in the terminal ends the server. Another port: `factory serve --mock --port 9000`.

Everything you see in mock mode comes from example files, the fixtures of the contract. To work on the code, install with `pip install -e ".[dev]"` instead; [CONTRIBUTING.md](CONTRIBUTING.md) has the steps.

## The assistant (optional)

The inspector of the command center has a tab `Ask`: type a question ("what waits for me?", "why is TASK-0002 blocked?") and get an answer built from the factory's own data, with links, or have the view moved. It reads and explains only; it approves, signs and writes nothing. It came with RC-009, approved on 5 Dec 2026.

- **Switch on:** create an API key for this purpose alone at the model provider, give it a spending limit there, and set it as `FACTORY_ASSISTANT_API_KEY` before `factory serve` (`export FACTORY_ASSISTANT_API_KEY=...` on Linux and macOS; `$env:FACTORY_ASSISTANT_API_KEY = "..."` in PowerShell). Do not use `ANTHROPIC_API_KEY`: Claude Code reads it and would bill the API.
- **What is sent to the provider:** your question, the last entries of the conversation, and the answers of the reading functions needed for it (overview, workflow, inbox, a chain, the use, a summary of the graph, the shown fields of a record). No file of the project and no key.
- **Which projects:** only a project whose frame says `confidentiality: open`. For another project the assistant refuses and sends nothing, unless you name it in `.factory/config.toml` in your home folder: `assistant_projects = ["its-identifier"]`.
- **Switch off:** remove the variable and start the server again. Without it the tab says "Not configured" and everything else works as before.

Details, limits and where the use is shown: [the handbook of the command center](src/factory/center/README.md#the-assistant-the-tab-ask).

## Where to go next

| You want to | Read |
| --- | --- |
| change something and open a pull request | [CONTRIBUTING.md](CONTRIBUTING.md) |
| change the frontend of the command center | [src/factory/center/README.md](src/factory/center/README.md), its handbook |
| find a document | [docs/README.md](docs/README.md), the map of the documentation |
| understand how the parts fit | [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md), one page |
| look up a term | [docs/GLOSSARY.md](docs/GLOSSARY.md) |
| know the rules for coding agents | [AGENTS.md](AGENTS.md) |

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

## What stage A can and cannot do

Figures are those of [stage-a-findings.md](docs/07-optimization/stage-a-findings.md) and of the verification records VR-009 to VR-014 in [verification.md](docs/02-requirements/verification.md). They come from a few runs on small repositories and are not a benchmark.

| | Stage A |
| --- | --- |
| **Can: the whole chain with a real agent** | Claude Code implemented tasks of the reference project (a truss calculator in Python) against acceptance tests it could not change; verification, approval and merge followed, each with its record (VR-014). The agent needed about 1.5 and about 3 minutes for two tasks, both correct on the first run. |
| **Can: the same chain without a model** | A test adapter replays a prepared change. Three passes on the same approved states, from two fresh clones, each ended in a merge (VR-014). |
| **Can: stop and ask** | A run with a turn limit of 1 ended in a recorded blocker and no task branch (VR-014). Time limit, unknown model, a revoked credential and a start refused by the platform each ended as the adapter contract says, in an integration suite of 21 passed tests with real runs (VR-011). |
| **Can: refuse a merge** | A change with forged evidence was refused by the gate; a change whose base had moved was refused by the tool and by the platform (VR-009). |
| **Can: show the chain** | `factory chain` shows requirement, tests, approvals, run, evidence and merge with their states (VR-014). |
| **Can: check a project's setup** | `factory doctor` checks the environment and the rules of the project repository in twelve lines, among them whether the two API key variables are set and whether an ssh-agent holds keys; it found every gap during the trials. |
| **Cost of operating it** | High. The human needed over an hour to set up one project by hand and hours in all for setup, signatures and replacing shipped files, against minutes of agent work. Every approval, rejection and decision asks for the passphrase of the human key. The human time was not measured. |
| **Since stage A: a team of agent roles** | A plan has a team, chosen by fixed rules from the plan alone and signed with it (stage B, ADR-0020). Built: Analyst, Planner and Test Designer (the drafting agent), the Implementer, the Reviewer and the Security Engineer, the Verifier (CI) and the General Manager; `factory roles` lists the catalog. Not yet built: Architect, UX/UI Designer, DevOps/Release, Performance Engineer, Accessibility Reviewer and Technical Writer. |
| **Not yet: a sandbox in which the agent runs tests** | The agent has no shell. It cannot run a test; a mistake shows only in the verification. |
| **Since stage A: correction attempts** | For a task of a plan, a failed verification or a review `changes_requested` starts the next attempt by itself, on the same branch, with the failed tests or the findings in its work order, at most as often as the plan allows (at most three); the last failure is a blocker for the human (ADR-0019). Shown live in VR-021. Outside a plan, a retry is still a new run after a human decision. |
| **Since stage A: a command center** | `factory serve` shows the records in a browser (stage A.1): what waits, the stages of every task, the records, the agents and the costs. Since stage C.1, `factory serve --session` opens a session at the start of the server, and the owner answers the questions of a draft, approves a task draft or a change, merges, and starts, pauses or resumes a plan in the browser, each inside the signed policy; registering a project and approving a plan draft stay in the terminal (ADR-0022, VR-022). |
| **Since stage A: sessions** | `factory session open` asks the passphrase of the human key once and makes a session key under a signed policy of the project, for at most four hours and ten approvals; the approvals of the session are signed with that key and checked by the gate (ADR-0013). Shown live once, on the reference project (VR-015). |
| **Since stage A: project setup by one command** | `factory init` turns a GitHub repository with a local clone into a factory project: the files, a signed commit, the records branch and every setting of `github-and-ci.md` 7 and 8, each after a confirmation, never lowered (RC-010). Shown on a fresh repository and on the reference project (VR-016). |
| **Not yet: keys and secrets by the tool** | `factory init` sets files and repository settings; the two keys, the token of the agent, the accesses of the roles and the secrets of the repository are still made by hand, and `factory doctor` checks them. |
| **Not yet: a plan that carries on by itself in the browser** | In the live demonstration of stage C.1 (VR-022) the plan ran with the browser closed, but stopped for the owner at each change: the grade-1 approval inside the session was refused (defects B1 and B2, issues #146 and #147), and a plan does not continue after the owner's approval or after a merge on GitHub (issue #139). |
| **Since stage A: plans** | `factory approve plan` approves several tasks with one signature; `factory plan run` works them off, side by side where their allowed paths do not overlap, within the plan's budget; a change of grade 1 is approved and merged by the core inside a session opened with `--plan`, every other change and every decision is the human's (ADR-0019). Shown live on the reference project: three tasks merged, a budget pause, a correction attempt (VR-021). |
| **Since stage A: several projects, and a General Manager** | `factory projects` keeps the registry, `factory portfolio` shows every project with one inbox (VR-018); `factory gm run` lets a model of its own rank what waits across projects and writes proposals, each with the command you would run, prepared by the core; `gm proposals` and `gm dismiss` (ADR-0021). |
| **Since stage A: from an intent to a task** | `factory intent` sends a few sentences to a drafting agent in a job on GitHub; it asks at most seven questions and writes the draft; `factory approve task --from` merges and approves it with one signature (ADR-0016). Shown live on the reference project (VR-020). |
| **Other known limits** | One project type (an engineering tool in Python with a command line). Only GitHub. Only Claude Code as a real agent. Windows was the machine of the trials; the full test suite is slow there. Whether unattended use of a subscription token fits the provider's terms is an open check (VR-014). One finding is open and not reproduced: a right passphrase was refused twice (VR-012). |

Stage A showed that the safety controls that were tested hold. It did not show that using the factory is easier, faster or more valuable than working directly with a capable coding agent; that is the question of the later stages.

## Using it with a real project

Since v0.2.0, `factory init` does the setup of the repository: run from the clone, it plans every step, writes the missing files, commits them signed, pushes, creates the records branch and sets the settings of GitHub through your `gh` login, each after a confirmation (`--dry-run` only shows the plan). The keys, the token of the agent and the secrets of the repository are still made by hand. Since v0.3.0, several projects are registered with `factory projects add`, and the roles of a plan's team need an access each: a table `[roles.<role>]` in `.factory/config.toml` in your home folder names the model, the provider and the name of the environment variable that holds the key, never the key itself; the Reviewer must run on another model than the Implementer, and `[roles.general-manager]` carries a cost limit per run. There is no installer and no hosted version. The two guides below were written for the trials of stage A and name the repositories that were used then; read them as a record of what was done by hand, and replace the repository names with your own.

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

bash (Linux and macOS):

```bash
git clone https://github.com/Mazen-Khamis/AI-Software-Factory.git factory
cd factory
python -m venv ../venv
../venv/bin/python -m pip install -e ".[dev]"
../venv/bin/factory --help
```

cmd and PowerShell (Windows):

```shell
git clone https://github.com/Mazen-Khamis/AI-Software-Factory.git factory
cd factory
python -m venv ..\venv
..\venv\Scripts\python -m pip install -e ".[dev]"
..\venv\Scripts\factory --help
```

Or open the repository in its devcontainer, which installs the same packages and the pinned tools.

**Run the tests of the factory itself**

cmd, PowerShell and bash:

```shell
python -m pytest
```

The unit suite calls neither GitHub nor a model. It takes about thirteen minutes on Linux; [CONTRIBUTING.md](CONTRIBUTING.md) says how to run a part of it.

**Set up a project and run a task**

- [integration-setup.md](docs/04-engineering-process/integration-setup.md): setting up a project repository step by step, including the rules of the repository and the replacement of shipped files.
- [walking-skeleton.md](docs/04-engineering-process/walking-skeleton.md): the walking skeleton from a fresh clone, first with the test adapter, then with Claude Code.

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

The specification is [command-line.md](docs/03-architecture/spec/command-line.md).

## Roadmap

| Stage | State | Content |
| --- | --- | --- |
| A | released as v0.1.0 | Walking skeleton: one requirement through the whole chain, by command line, with one agent and a test adapter. |
| A.1 | released as v0.2.0; its change requests RC-003 and RC-005 to RC-010 are rows of [changes.md](docs/02-requirements/changes.md), and [draft 3 of RC-003](docs/02-requirements/change-requests/RC-003-stage-a1-draft.md) is the plan it started from; the report is [v0.2.0-report.md](docs/releases/v0.2.0-report.md) | Operating the factory with little effort: project setup by one command, guided execution, tests that reach the platform, a release of the shipped files. No new agent roles. |
| B | released as v0.3.0; its change requests RC-011 to RC-017 are rows of [changes.md](docs/02-requirements/changes.md); the report is [v0.3.0-report.md](docs/releases/v0.3.0-report.md) | Several projects in one factory; from an intent to a task; plans of several tasks approved once, with correction attempts, a budget and graded approvals; a team of agent roles with a Reviewer and a Security Engineer; a General Manager that proposes. Six roles of the catalog are not yet built. |
| C.1 | released as v0.4.0; its change requests RC-018 to RC-020 are rows of [changes.md](docs/02-requirements/changes.md); the report is [v0.4.0-report.md](docs/releases/v0.4.0-report.md) | The local command center as the owner's working surface: a session at the start of the server, the flows F1 to F4 in one frontend, the plan in the background of the server, a public read-only view. |
| C.2 | in work; RC-021 | The local command center, usable for the owner without help: a plan carries on by itself inside the session, status and next step from the records, approve and merge in one place, a reason for every stop, a faster load, `factory ship`. Live acceptance: VR-023. |
| C.3 | not started | The command center, hosted, with sign-in for invited users (vision, section 11). |
| D | not started | Comparison of "agent alone" against "agent with factory" on prepared changes. |

The stages B to D, with C split into C.1, C.2 and C.3 (RC-018, RC-021), are those of the [vision](docs/01-vision/vision.md), section 11. Their order and content may change with a change request.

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

Most of this repository, code and documents, was written with AI tools under the review of the human; the [AI use log](docs/ai-use-log.md) says which part by which tool.

## License

MIT, see [LICENSE](LICENSE).
