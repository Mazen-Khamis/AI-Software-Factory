# ADR-0029: Creating a Project From the Command Center, and the Operations Manager

Status: accepted, 30 Dec 2026, Mazen Khamis, with RC-025 and vision 1.4. Builds on [ADR-0025](ADR-0025-action-catalog.md) (the catalog), [ADR-0027](ADR-0027-prepared-actions.md) (prepared actions) and [ADR-0022](ADR-0022-session-at-server-start.md) (the session). Follows the [architecture principles](../principles.md). Point 2 replaced on 30 Dec 2026 by [ADR-0030](ADR-0030-project-grant-at-server-start.md) with RC-026: the session key cannot sign a frame; a project is created in the browser under a project grant signed with the human key at the start of the session, otherwise in the terminal.

## Requirements served

FR-198, FR-199, FR-200, SR-058, SR-060; vision 1.4, sections 3 and 8 (J1), rule R9.

## Context

1. Vision 1.4 starts a project with a conversation: the owner tells the General Manager an idea, approves the project it prepares, and gets a project in the command center and a repository on GitHub, with an Operations Manager that leads requirements and plan.
2. Today a project is made in the terminal: the owner creates the repository, clones it and runs `factory init` and `factory register`. The frame of a project is signed with the human key (ADR-0009).
3. The local server runs in the owner's own session, with the owner's GitHub login; the agents run under `factory-agent` and never reach it.

## Options considered

| | (a) The page shows a command, the owner types it | (b) The core creates it in the server, after an approval | (c) A GitHub App creates it |
| --- | --- | --- | --- |
| In the browser | no | yes | yes |
| New credentials | none | none | an app, a private key, an installation |
| Who acts on GitHub | the owner | the owner's login, in the owner's process | the app |
| Effort | none | small | large |

## Decision

Option (b), with (a) as the fallback.

1. **One action of the catalog, `project-create`, class `approval required`.** Inputs: name (a repository name), description (at most 2,000 characters), confidentiality (`open`, `restricted`, `local`). The General Manager may prepare it (ADR-0027); only its dialog confirms it.
2. **Who signs.** The human key in the terminal, always possible: the dialog shows the command `factory project create …` with the values. In the browser only for an `open` project, only in a session (ADR-0022), and only where the owner's own configuration (`config.toml`, never a project file) lists `project-create`; then the core signs the frame with the session key and counts the signature in the session. A project that is not `open` is created from the terminal only.
3. **What the core does, in this order, each step named in the answer:** create the repository on GitHub with the owner's login of the server process (private unless `open`), clone it into the owner's projects folder, run what `factory init` runs (shipped files, frame, protection rule of `main`), push, register. A step that fails stops the action; the answer names the step and what exists already, and the next attempt continues from there. Nothing is deleted on GitHub by the factory.
4. **The Operations Manager is the General Manager's pattern, scoped to one project:** the same three parts of ADR-0027, a process of its own without any key, read-only actions of the catalog on that project's clone and records only, `prepare` for the actions of the catalog open to it (submit an intent, answer clarifying questions, start, pause and resume a plan). Its conversation is operational state in the owner's state folder, one file per project, never in a project repository and never read by the gate.
5. **Memory is derived.** What the managers and the overview show as memory is read from the records (vision 1.4; FR-201). No manager writes a memory of its own in this record.
6. **Model and cost.** Both managers use Claude through `FACTORY_ASSISTANT_API_KEY`, as the assistant does; the model is named in the owner's configuration. A conversation started by the human has no limit of its own; every answer carries its tokens and cost, and the page shows them (FR-204). `gm run --schedule` keeps its bound (SR-054).

## Consequences

- J1 works in the browser for open projects; confidential ones keep the terminal.
- The core gains one operation that writes to GitHub outside a project's own repository; it runs only in the owner's process and only through its catalog entry.
- A conversation can cost money without a stop; the meter makes it visible, and the owner can end it at any time.

## Open

1. Whether a project's repository is created in the owner's account or an organisation: the owner's account, until the owner names an organisation in the configuration.

## Accepted by

Mazen Khamis, 30 Dec 2026, with RC-025
