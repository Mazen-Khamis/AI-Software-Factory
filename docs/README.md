# Documentation: the map

Where everything is. **Read first** marks what a newcomer reads in the first half hour; the rest is for looking things up.

## Start here

| Document | Content |
| --- | --- |
| [../README.md](../README.md) | **Read first.** What the factory is, why, the quickstart |
| [ARCHITECTURE.md](ARCHITECTURE.md) | **Read first.** The parts and how they fit, on one page |
| [GLOSSARY.md](GLOSSARY.md) | **Read first**, or when a term is unclear. Every term a newcomer meets |
| [../CONTRIBUTING.md](../CONTRIBUTING.md) | **Read first** before a change. Setup, tests, branches, pull requests |
| [../src/factory/center/README.md](../src/factory/center/README.md) | **Read first** before a change of the frontend. The handbook of the command center |
| [../AGENTS.md](../AGENTS.md) | The rules for coding agents that work in this repository |

## The folders

The numbers give the order in which the documents came to be: from why, over what, to how, and to what was learned.

| Folder | Content |
| --- | --- |
| [00-research/](00-research/) | A journal of the literature the project started from |
| [01-vision/](01-vision/) | Why the project exists: goals, principles, stages, non-goals, and the history of the vision |
| [02-requirements/](02-requirements/) | What must be fulfilled, as verifiable requirements with identifiers, and the governance records: approvals, change requests, verification records |
| [03-architecture/](03-architecture/) | How it is built: principles, the system architecture, decision records (ADR), specifications |
| [04-engineering-process/](04-engineering-process/) | How the factory itself is developed and how a project is set up |
| [05-evaluation/](05-evaluation/) | What was tried and measured: experiments, and the reports of work sessions under `reports/` |
| [06-backlog/](06-backlog/) | The plan of a stage as work packages, and the backlog of open items that no stage plan holds yet |
| [07-optimization/](07-optimization/) | What the use of the factory taught: findings, proposals, the backlog of the command center, research for the next stage |
| [90-archive/](90-archive/) | Documents from before version 1.0 of the vision. Superseded; their links may be dead |
| [releases/](releases/) | The report of each release |
| [ai-use-log.md](ai-use-log.md), [ai-use-log/](ai-use-log/) | Every work session in which an AI was used, and how its result was checked: the archive until 13 Dec 2026, then one file per session; `python tools/ai_use_log.py` prints both as one table |

## By question

| Question | Document |
| --- | --- |
| Why does this exist, and what is it not? | [vision.md](01-vision/vision.md) |
| What exactly must the factory do? | [02-requirements/README.md](02-requirements/README.md), then the file of the category |
| What was approved, changed, verified? | [approvals.md](02-requirements/approvals.md), [changes.md](02-requirements/changes.md), [verification.md](02-requirements/verification.md) |
| Which rules does every design decision follow? | [principles.md](03-architecture/principles.md) |
| Where are the boundaries of trust? | [system-architecture.md](03-architecture/system-architecture.md), section 3 |
| Why was it decided this way? | the decision records in [03-architecture/adr/](03-architecture/adr/), ADR-0001 to ADR-0028; ADR-0010, ADR-0011, ADR-0025 (the action catalog), ADR-0026 (the role registry) and ADR-0027 (prepared actions) are proposed, not accepted; ADR-0018 is accepted for its points 2 and 3 |
| What does a record look like? | [record-formats.md](03-architecture/spec/record-formats.md) |
| What does a command do, and what does it answer? | [command-line.md](03-architecture/spec/command-line.md) |
| What do the workflows on GitHub do? | [github-and-ci.md](03-architecture/spec/github-and-ci.md) |
| How does the core reach a coding agent? | [adapter-contract.md](03-architecture/spec/adapter-contract.md), [model-provider.md](03-architecture/spec/model-provider.md) |
| What may the command center show, and in which form? | [contract.md](03-architecture/spec/command-center/contract.md), with schemas, fixtures and [openapi.json](03-architecture/spec/command-center/openapi.json) beside it |
| How is a change of the factory made? | [development-workflow.md](04-engineering-process/development-workflow.md), [rules-from-requirements.md](04-engineering-process/rules-from-requirements.md) |
| Who may do what when a second person joins? | the draft [ADR-0011](03-architecture/adr/ADR-0011-second-human-contributor.md) and the [proposal for a CODEOWNERS file](04-engineering-process/codeowners-proposal.md); both are proposals |
| Which key and which token exists where? | [rights-and-credentials.md](04-engineering-process/rights-and-credentials.md) |
| How does the coding agent get a Windows user of its own? | [agent-windows-user.md](04-engineering-process/agent-windows-user.md), a guide the owner followed (VR-017); its status line still says "not tried" |
| How does the coding agent get a push credential of its own, and what may it push? | [agent-push-setup.md](04-engineering-process/agent-push-setup.md), run by the owner on 13 Dec 2026 (VR-019); the rules are RC-014 in [changes.md](02-requirements/changes.md) and rules 5 and 11 of [AGENTS.md](../AGENTS.md) |
| How do several projects, plans, roles and the General Manager work? | [portfolio.md](03-architecture/spec/portfolio.md) (the registry and the portfolio), [ADR-0016](03-architecture/adr/ADR-0016-intent-to-draft.md) (from an intent to a draft), [ADR-0019](03-architecture/adr/ADR-0019-plans-and-graded-approvals.md) (plans, attempts, grades), [ADR-0020](03-architecture/adr/ADR-0020-project-agent-teams.md) (the catalog of roles, teams, reviews), [ADR-0021](03-architecture/adr/ADR-0021-general-manager.md) (the General Manager); the commands in [command-line.md](03-architecture/spec/command-line.md), the records in [record-formats.md](03-architecture/spec/record-formats.md) |
| How is the frontend of the command center built, and what may it do? | [ADR-0017](03-architecture/adr/ADR-0017-frontend-technology.md) (React and TypeScript, the one frontend at `/` since C.1), the [roadmap UI.0 to UI.4](03-architecture/spec/command-center/roadmap-ui.md) (draft), [ADR-0018](03-architecture/adr/ADR-0018-actions-from-the-browser.md) (points 2 and 3 accepted) and [ADR-0022](03-architecture/adr/ADR-0022-session-at-server-start.md) (a session opened when the server starts) |
| How is a project set up and a task run? | [integration-setup.md](04-engineering-process/integration-setup.md), [walking-skeleton.md](04-engineering-process/walking-skeleton.md) |
| How does an open project get its public read-only view? | [public-view-setup.md](04-engineering-process/public-view-setup.md), a guide the owner followed for the reference project (FR-194, RC-018; VR-022) |
| What did stage A show, and what not? | [stage-a-findings.md](07-optimization/stage-a-findings.md), [v0.1.0-report.md](releases/v0.1.0-report.md) |
| What does release v0.4.0 hold, and what is open? | [v0.4.0-report.md](releases/v0.4.0-report.md), [CHANGELOG.md](../CHANGELOG.md); the earlier releases in [v0.3.0-report.md](releases/v0.3.0-report.md), [v0.2.0-report.md](releases/v0.2.0-report.md) and [v0.1.0-report.md](releases/v0.1.0-report.md) |
| How is stage B measured, and where did stage A.1 stand? | [kpi-baseline-v0.2.md](05-evaluation/kpi-baseline-v0.2.md) (draft: the four indicators, the counts found, the blanks the human fills) |
| What is planned or left out? | [stage-a-plan.md](06-backlog/stage-a-plan.md), [backlog.md](06-backlog/backlog.md), [command-center-backlog.md](07-optimization/command-center-backlog.md), [draft 3 of RC-003](02-requirements/change-requests/RC-003-stage-a1-draft.md) and [draft 5](02-requirements/change-requests/RC-003-stage-a1-draft-5.md), [the proposal for `factory init`](03-architecture/spec/factory-init.md), the [RC-005](02-requirements/change-requests/RC-005-session-key-draft.md) (approved) (approval in a session) and the [proposal for keys and an installed package](03-architecture/spec/installed-package-trust.md) |
| What did a work session deliver? | the reports under [05-evaluation/reports/](05-evaluation/reports/README.md), one folder per session, named by date; among them [contract](05-evaluation/reports/2026-12-03-command-center-contract/report.md), [command center v0](05-evaluation/reports/2026-12-03-command-center-v0/report.md), [night 2](05-evaluation/reports/2026-12-04-night-2/report.md), [workspace](05-evaluation/reports/2026-12-04-workspace/report.md), [stored head on Windows](05-evaluation/reports/2026-12-04-head-store-windows/report.md) |
| Can the platform enforce the separation at all? | [experiment E1](05-evaluation/experiments/E1-agent-execution-and-trust.md), results [part 1](05-evaluation/experiments/E1-results-part-1.md) and [part 2](05-evaluation/experiments/E1-results-part-2.md) |
| What does the literature say? | [research-results.md](00-research/research-results.md) |

## How to read a status

Many documents carry a status line. **Approved** or **accepted** means the owner decided it, and the record of that is in [approvals.md](02-requirements/approvals.md), in a row of [changes.md](02-requirements/changes.md), or in the section "Accepted by" of a decision record. **Proposed**, **draft** and **not reviewed** mean exactly that: the text may be built on only after the owner has decided. A report says what a session did and found at its date; it is not updated afterwards, so it can name paths and states that have changed since.
