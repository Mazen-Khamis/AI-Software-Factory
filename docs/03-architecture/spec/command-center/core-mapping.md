# Command Center Contract: Mapping to the Core

Status: **proposal, not approved.** Draft 1, 3 Dec 2026. Every element of the [contract](contract.md) against what the core of the factory delivers today (`main` at `0380ff0`) and what is missing. The three tables of sections 3 to 5 are written from the schemas and the OpenAPI file by the same script that wrote them; the status of an element is the `x-status` in the schema, and the last column is its `x-source`. Where this file and a schema differ, the schema is right and this file is out of date.

## 1. Summary

| | Implemented | Approved | Proposed | Future | Total |
| --- | --- | --- | --- | --- | --- |
| Fields | 334 | 3 | 188 | 12 | 537 |
| Operations | 8 | 1 | 10 | 1 | 20 |
| Kinds of event | 0 | 0 | 12 | 1 | 13 |

Reading: half of the fields exist as data in the core today, mostly through the five reading commands with `--json` and through fields of records. No operation exists as an operation: the status of an operation says whether the **data** it returns exists. No event exists.

## 2. What is missing in the core

Listed by what a first command center with real data needs, most needed first. None of this is built by this proposal.

| No. | Missing | Needed by | Kind |
| --- | --- | --- | --- |
| M-1 | A way to name several projects and to call the reading commands for each | `overview`, `projects`, `inbox` across projects | configuration and a loop; no change to a command |
| M-2 | The time since which an inbox item waits | `inbox.items[].since`, the order of exceptions | one field in `views.inbox`: the field `created` of the record the item comes from |
| M-3 | The rules of the traffic light as code of the core | `overview`, `project.light` | new function; proposed as part of `factory overview` (draft of RC-003, outcome 4) |
| M-4 | One call that returns all requirements of a project with their tasks | `project.requirements` | today `chain` takes one requirement; `views.tasks_of` lists tasks only |
| M-5 | The result of the signature check per record as data | `chain.graph.nodes[].signature`, `signed_by` | the records branch checks signatures when it reads; the result is not returned |
| M-6 | The chain as nodes and links | `chain.graph` | a projection of `views.chain`; can live in the server |
| M-7 | Attestation and the run of the platform of an evidence through a command | `verification.evidence[]` | on the records branch; `chain` returns four fields of an evidence |
| M-8 | Start, end, reason, limits, agent and models of a run through a command | `activity` | in run records and work orders; no command returns them |
| M-9 | Use grouped by task and by merged change | `cost.by_task`, `cost.by_change` | `use.use_by_access` groups by access and model only |
| M-10 | The head of the records branch that a view was derived from | `derived.commits[].records` | `chain` returns the commit of the default branch only |
| M-11 | Version of the factory and hash of the shipped files as data | `projects[].factory`, `environment.factory_version` | `shipped` compares and returns no hash |
| M-12 | A source of events | `GET /v0/events` | nothing emits; the live adapter compares at an interval |
| M-13 | Policy and session of the human key | `session`, `decision` | RC-005: `factory session status --json` delivers `session` (first step, 5 Dec 2026); `factory approve change RUN --session --json` and `factory reject RUN --session --reason … --json` answer a confirmed click (second step, 6 Dec 2026, FR-174, IR-028); RC-005 approved on 6 Dec 2026 |
| M-14 | A graph of the code | `graph` | an external tool and an adapter; nothing exists |
| M-15 | The public projection and its export | `public` | nothing exists |
| M-16 | Proposals and utterances | `proposals`, `utterance` | the proposals of the General Manager exist with RC-017 (proposed): files in the state of the human, `factory gm proposals --json`; the proposals of the interface and of the assistant, and the utterances, are state of the command center, not of the core, and not built |
| M-17 | Budget per project; human time per change | `cost.budget`, `cost.human_time` | approved requirements FR-144 (stage B) and FR-145 (stage D), not built |

M-2, M-4, M-5, M-7, M-8, M-9 and M-10 are additions to reading functions that exist; each is small and each changes the JSON form of a command, which needs the change request of stage A.1. M-1, M-6 and M-12 can live in the server without touching the core.

## 3. Operations

| Operation | Path | Status | Source |
| --- | --- | --- | --- |
| `getOverview` | `GET /v0/overview` | Proposed | draft of RC-003, outcome 4; FR-160 |
| `listProjects` | `GET /v0/projects` | Proposed | this proposal; FR-163 |
| `getProject` | `GET /v0/projects/{project}` | Proposed | this proposal; built from `factory chain`, `factory status` |
| `getInbox` | `GET /v0/inbox` | Approved | FR-141 (all projects, stage C); per project Implemented as `factory inbox --json` |
| `getProjectInbox` | `GET /v0/projects/{project}/inbox` | Implemented | `factory inbox --json` |
| `getChain` | `GET /v0/projects/{project}/chains/{requirement}` | Implemented | `factory chain REQ-… --json`; the member `graph` is Proposed |
| `getGraph` | `GET /v0/projects/{project}/graph` | Proposed | this proposal; research on Graphify |
| `getWorkflow` | `GET /v0/projects/{project}/workflow` | Implemented | `factory workflow --json` (FR-150, proposed with RC-007) |
| `getVerification` | `GET /v0/projects/{project}/runs/{run}/verification` | Implemented | `factory status --json`, `factory chain --json`, evidence records |
| `getActivity` | `GET /v0/activity` | Implemented | run records and work orders; across projects Proposed |
| `getCost` | `GET /v0/cost` | Implemented | `factory use --json`; the groupings are Proposed |
| `getEnvironment` | `GET /v0/projects/{project}/environment` | Implemented | `factory doctor --json` |
| `listCommands` | `GET /v0/commands` | Implemented | the subcommands of `factory` |
| `getSession` | `GET /v0/session` | Proposed | RC-005: FR-172; built in command center v0 from `factory session status --json`; never the key |
| `listPlans` | `GET /v0/projects/{project}/plans` | Proposed | RC-015 (proposed): IR-032; built in command center v0 from `factory plan list --json`; read-only: pause and resume are prepared as commands, the contract starts nothing (IR-028) |
| `decideChange` | `POST /v0/changes/{run}/{decision}` | Proposed | RC-005, second step: FR-174, IR-028; built in command center v0; the one operation with `x-writes-records: true`: the core writes the approval, or the rejection with its reason, with the session key in a process of its own (O-8 as corrected on 6 Dec 2026) |
| `listProposals` | `GET /v0/proposals` | Proposed | RC-017 (proposed): FR-189, IR-034; built in command center v0 from `factory gm proposals --json`, across the registry; read-only; the proposals of the interface and of the assistant: this proposal |
| `dismissProposal` | `POST /v0/proposals/{proposal}/dismiss` | Proposed | this proposal; changes the state of a proposal, writes no record; no handler in command center v0: the page prepares `factory gm dismiss PRP-…` as text (RC-017, IR-034) |
| `postUtterance` | `POST /v0/utterances` | Proposed | this proposal, proposed extension for text and voice; writes no record |
| `askAssistant` | `POST /v0/ask` | Proposed | RC-009 (proposed): FR-170, IR-027, SR-046; built in command center v0; writes no record |
| `getAssistant` | `GET /v0/assistant` | Proposed | RC-009 (proposed): IR-027, SR-046; built in command center v0 |
| `getPublic` | `GET /v0/public` | Proposed | this proposal; the content of the static export |
| `getDigest` | `GET /v0/digest` | Future | stage B or later |
| `streamEvents` | `GET /v0/events` | Proposed | this proposal; IR-024 (stage C) |

## 4. Kinds of event

| Event | Status | When |
| --- | --- | --- |
| `record.added` | Proposed | a new record on `factory-records`, of any kind |
| `check.changed` | Proposed | a required check of the platform changed its state |
| `run.phase_changed` | Proposed | the phase of a run changed (`factory chain --json`, `runs[].phase`) |
| `task.status_changed` | Proposed | the derived status of a task changed |
| `inbox.item_added` | Proposed | something new waits |
| `inbox.item_resolved` | Proposed | something no longer waits |
| `light.changed` | Proposed | the colour or the rule of a project changed |
| `graph.updated` | Proposed | the graph of the code was generated again |
| `session.changed` | Proposed | a session of the human key was opened or closed (RC-005) |
| `proposal.changed` | Proposed | a proposal was made, superseded or dismissed |
| `utterance.changed` | Proposed | an utterance changed its state (proposed extension) |
| `stream.reset` | Proposed | the client must load every resource again |
| `digest.ready` | Future | the digest of a day was written (stage B or later) |

## 5. Fields

One row per field of every schema. `[]` marks the items of a list.

| Element | Status | What the core delivers today, or what is missing |
| --- | --- | --- |
| `envelope.schema` | Implemented | sent by the server of `factory serve` on every answer (`factory.center.resources`); modelled on `factory/cli/1` |
| `envelope.resource` | Implemented | sent by the server of `factory serve` on every answer; takes the place of `command` in the envelope of the command line |
| `envelope.outcome` | Implemented | `outcome` of `schemas/cli/envelope.schema.json`, the same values |
| `envelope.data` | Implemented | `data` of the envelope of the command line; one schema per resource |
| `envelope.next` | Implemented | `next` of the envelope of the command line |
| `envelope.next.command` | Implemented | `next` of the envelope of the command line |
| `envelope.next.action` | Implemented | `next` of the envelope of the command line |
| `envelope.error` | Implemented | `error` of the envelope of the command line, with its stable code |
| `envelope.error.code` | Implemented | `error` of the envelope of the command line |
| `envelope.error.text` | Implemented | `error` of the envelope of the command line |
| `envelope.derived` | Implemented | sent by the server of `factory serve` on every answer, with `source` and `at`; D-contract-needs.md N-2 |
| `envelope.derived.source` | Proposed | this proposal |
| `envelope.derived.at` | Proposed | this proposal |
| `envelope.derived.commits` | Proposed | this proposal |
| `envelope.derived.commits[].project` | Proposed | this proposal |
| `envelope.derived.commits[].records` | Proposed | this proposal; head of the local branch `factory-records` at derivation |
| `envelope.derived.commits[].default` | Implemented | `data.commit` of `factory chain --json`; head of the local default branch |
| `envelope.derived.stale` | Proposed | this proposal; true when the local clone was not fetched within the interval the server names |
| `envelope.derived.partial` | Proposed | this proposal; which sources did not answer |
| `overview.projects` | Proposed | draft of RC-003, outcome 4 (`factory overview`); not built; FR-160 (portfolio, stage C), FR-163, QR-021 |
| `overview.projects[].project` | Implemented | `data.project` of every command, with the identifier of the frame in place of the folder |
| `overview.projects[].project.id` | Implemented | field `project` of the frame; that it is unique across projects is checked by the command center (this proposal) |
| `overview.projects[].project.repository` | Implemented | read from the remote `origin` of the project (command-line.md, section 3) |
| `overview.projects[].project.confidentiality` | Implemented | frame of the project (`schemas/factory-frame-1.schema.json`); SR-040 |
| `overview.projects[].project.folder` | Implemented | `data.project.folder` of every command; local only, never part of the public projection |
| `overview.projects[].project.source` | Implemented | `data.project.source` of every command |
| `overview.projects[].light` | Proposed | draft of RC-003, outcome 4 (`factory overview`); not built; ux-blueprint.md, section 8 |
| `overview.projects[].light.colour` | Proposed | draft of RC-003, outcome 4 (`factory overview`); not built; the terminal colours exist in `factory.cli.output`, not as data |
| `overview.projects[].light.rule` | Proposed | this proposal, ux-blueprint.md section 8; `anomaly` is Future |
| `overview.projects[].light.text` | Proposed | this proposal |
| `overview.projects[].light.since` | Proposed | this proposal; from the time of the record that started the condition |
| `overview.projects[].light.records` | Proposed | this proposal; the records the rule was derived from (FR-161) |
| `overview.projects[].waiting` | Implemented | `data.count` of `factory inbox --json`, per project |
| `overview.projects[].oldest_waiting_since` | Proposed | this proposal |
| `overview.projects[].runs` | Implemented | counted from `factory status --json` and `factory chain --json` |
| `overview.projects[].runs.total` | Implemented | `data.total` of `factory status --json` |
| `overview.projects[].runs.open` | Implemented | runs whose phase is `agent` or `verification` (`factory chain --json`) |
| `overview.projects[].runs.merged` | Implemented | runs whose phase is `merged` |
| `overview.projects[].last_activity` | Implemented | the records branch |
| `overview.projects[].last_activity.at` | Implemented | field `created` of the newest record |
| `overview.projects[].last_activity.record` | Implemented | identifier of the newest record on `factory-records` |
| `overview.projects[].estimated_cost_usd` | Implemented | sum of `estimated_cost_usd` of `factory use --json`; an estimate, not a bill |
| `overview.totals` | Proposed | draft of RC-003, outcome 4 (`factory overview`); not built; FR-160 (portfolio, stage C), FR-163, QR-021 |
| `overview.totals.projects` | Proposed | draft of RC-003, outcome 4 (`factory overview`); not built; FR-160 (portfolio, stage C), FR-163, QR-021 |
| `overview.totals.waiting` | Proposed | draft of RC-003, outcome 4 (`factory overview`); not built; FR-160 (portfolio, stage C), FR-163, QR-021 |
| `overview.totals.green` | Proposed | draft of RC-003, outcome 4 (`factory overview`); not built; FR-160 (portfolio, stage C), FR-163, QR-021 |
| `overview.totals.yellow` | Proposed | draft of RC-003, outcome 4 (`factory overview`); not built; FR-160 (portfolio, stage C), FR-163, QR-021 |
| `overview.totals.red` | Proposed | draft of RC-003, outcome 4 (`factory overview`); not built; FR-160 (portfolio, stage C), FR-163, QR-021 |
| `overview.totals.grey` | Proposed | draft of RC-003, outcome 4 (`factory overview`); not built; FR-160 (portfolio, stage C), FR-163, QR-021 |
| `overview.exceptions` | Proposed | draft of RC-003, outcome 4 (`factory overview`); not built; FR-160 (portfolio, stage C), FR-163, QR-021 |
| `overview.exceptions[].project` | Proposed | this proposal |
| `overview.exceptions[].rule` | Proposed | this proposal |
| `overview.exceptions[].colour` | Proposed | this proposal |
| `overview.exceptions[].text` | Proposed | this proposal |
| `overview.exceptions[].since` | Proposed | this proposal |
| `overview.exceptions[].records` | Proposed | this proposal |
| `overview.exceptions[].command` | Proposed | this proposal; the command a human runs, as in the inbox |
| `projects.projects` | Proposed | this proposal; FR-163 (stage C) |
| `projects.projects[].project` | Implemented | `data.project` of every command, with the identifier of the frame in place of the folder |
| `projects.projects[].project.id` | Implemented | field `project` of the frame; that it is unique across projects is checked by the command center (this proposal) |
| `projects.projects[].project.repository` | Implemented | read from the remote `origin` of the project (command-line.md, section 3) |
| `projects.projects[].project.confidentiality` | Implemented | frame of the project (`schemas/factory-frame-1.schema.json`); SR-040 |
| `projects.projects[].project.folder` | Implemented | `data.project.folder` of every command; local only, never part of the public projection |
| `projects.projects[].project.source` | Implemented | `data.project.source` of every command |
| `projects.projects[].frame` | Implemented | frame of the project (`schemas/factory-frame-1.schema.json`) |
| `projects.projects[].frame.project` | Implemented | frame of the project (`schemas/factory-frame-1.schema.json`) |
| `projects.projects[].frame.owner` | Implemented | frame of the project (`schemas/factory-frame-1.schema.json`) |
| `projects.projects[].frame.approvers` | Implemented | frame of the project (`schemas/factory-frame-1.schema.json`) |
| `projects.projects[].frame.confidentiality` | Implemented | frame of the project (`schemas/factory-frame-1.schema.json`) |
| `projects.projects[].frame.agent` | Implemented | frame of the project (`schemas/factory-frame-1.schema.json`) |
| `projects.projects[].factory` | Proposed | this proposal |
| `projects.projects[].factory.version` | Proposed | this proposal; version of the installed package |
| `projects.projects[].factory.shipped_files` | Proposed | this proposal; hash of the shipped files of the project, `factory shipped` compares them today without returning a hash |
| `project.project` | Implemented | `data.project` of every command, with the identifier of the frame in place of the folder |
| `project.project.id` | Implemented | field `project` of the frame; that it is unique across projects is checked by the command center (this proposal) |
| `project.project.repository` | Implemented | read from the remote `origin` of the project (command-line.md, section 3) |
| `project.project.confidentiality` | Implemented | frame of the project (`schemas/factory-frame-1.schema.json`); SR-040 |
| `project.project.folder` | Implemented | `data.project.folder` of every command; local only, never part of the public projection |
| `project.project.source` | Implemented | `data.project.source` of every command |
| `project.light` | Proposed | draft of RC-003, outcome 4 (`factory overview`); not built; ux-blueprint.md, section 8 |
| `project.light.colour` | Proposed | draft of RC-003, outcome 4 (`factory overview`); not built; the terminal colours exist in `factory.cli.output`, not as data |
| `project.light.rule` | Proposed | this proposal, ux-blueprint.md section 8; `anomaly` is Future |
| `project.light.text` | Proposed | this proposal |
| `project.light.since` | Proposed | this proposal; from the time of the record that started the condition |
| `project.light.records` | Proposed | this proposal; the records the rule was derived from (FR-161) |
| `project.frame` | Implemented | frame of the project (`schemas/factory-frame-1.schema.json`) |
| `project.frame.project` | Proposed | this proposal; FR-160 (workflow of a project, stage C) |
| `project.frame.owner` | Proposed | this proposal; FR-160 (workflow of a project, stage C) |
| `project.frame.approvers` | Proposed | this proposal; FR-160 (workflow of a project, stage C) |
| `project.frame.confidentiality` | Proposed | this proposal; FR-160 (workflow of a project, stage C) |
| `project.frame.agent` | Proposed | this proposal; FR-160 (workflow of a project, stage C) |
| `project.requirements` | Implemented | `factory chain --json`, called once per requirement; one call for all requirements does not exist |
| `project.requirements[].id` | Implemented | `data.requirement.id` of `factory chain --json` |
| `project.requirements[].state` | Implemented | `data.requirement.state` of `factory chain --json` |
| `project.requirements[].statement` | Implemented | field `statement` of the requirement (`schemas/factory-requirement-1.schema.json`) |
| `project.requirements[].tasks` | Implemented | `factory chain --json` |
| `project.requirements[].tasks[].id` | Implemented | `data.tasks[].id` of `factory chain --json` |
| `project.requirements[].tasks[].status` | Implemented | `data.tasks[].status` of `factory chain --json`; derived, never stored (DR-020) |
| `project.requirements[].tasks[].runs` | Implemented | length of `data.tasks[].runs` |
| `project.requirements[].tasks[].latest_run` | Implemented | last entry of `data.tasks[].runs` |
| `project.runs` | Implemented | `factory status --all --json` |
| `project.runs[].task` | Implemented | `data.runs[]` of `factory status --json` (`schemas/cli/status.schema.json`) |
| `project.runs[].run` | Implemented | `data.runs[]` of `factory status --json` (`schemas/cli/status.schema.json`) |
| `project.runs[].outcome` | Implemented | `data.runs[]` of `factory status --json` (`schemas/cli/status.schema.json`) |
| `project.runs[].pr` | Implemented | `data.runs[]` of `factory status --json` (`schemas/cli/status.schema.json`) |
| `project.runs[].state` | Implemented | `data.runs[]` of `factory status --json` (`schemas/cli/status.schema.json`) |
| `project.runs[].head` | Implemented | `data.runs[]` of `factory status --json` (`schemas/cli/status.schema.json`) |
| `project.runs[].evidence` | Implemented | `data.runs[]` of `factory status --json` (`schemas/cli/status.schema.json`) |
| `project.runs[].approval` | Implemented | `data.runs[]` of `factory status --json` (`schemas/cli/status.schema.json`) |
| `project.runs[].rejection` | Implemented | `data.runs[]` of `factory status --json` (`schemas/cli/status.schema.json`) |
| `project.runs[].blocker` | Implemented | `data.runs[]` of `factory status --json` (`schemas/cli/status.schema.json`) |
| `project.runs[].verify-trusted` | Implemented | `data.runs[]` of `factory status --json` (`schemas/cli/status.schema.json`) |
| `project.runs[].approval-gate` | Implemented | `data.runs[]` of `factory status --json` (`schemas/cli/status.schema.json`) |
| `project.summary` | Proposed | draft of RC-003, outcome 4 (`factory overview`); not built, acceptance criterion AC-5 |
| `project.summary.changes_merged` | Proposed | this proposal; FR-160 (workflow of a project, stage C) |
| `project.summary.changes_verified` | Proposed | this proposal; FR-160 (workflow of a project, stage C) |
| `project.summary.approvals` | Proposed | this proposal; FR-160 (workflow of a project, stage C) |
| `project.summary.rejections` | Proposed | this proposal; FR-160 (workflow of a project, stage C) |
| `project.summary.blocker_decisions` | Proposed | this proposal; FR-160 (workflow of a project, stage C) |
| `project.summary.steps_by_factory` | Proposed | this proposal; FR-160 (workflow of a project, stage C) |
| `project.graph` | Proposed | this proposal; research: Graphify behind an adapter (C-product-ideas.md, idea 4) |
| `project.graph.tool` | Proposed | this proposal; FR-160 (workflow of a project, stage C) |
| `project.graph.version` | Proposed | this proposal; FR-160 (workflow of a project, stage C) |
| `project.graph.commit` | Proposed | this proposal; FR-160 (workflow of a project, stage C) |
| `project.graph.generated_at` | Proposed | this proposal; FR-160 (workflow of a project, stage C) |
| `project.graph.nodes` | Proposed | this proposal; FR-160 (workflow of a project, stage C) |
| `project.graph.links` | Proposed | this proposal; FR-160 (workflow of a project, stage C) |
| `inbox.items` | Implemented | `data.items` of `factory inbox --json`, one call per project |
| `inbox.items[].kind` | Implemented | `data.items[]` of `factory inbox --json` (`schemas/cli/inbox.schema.json`); FR-146 |
| `inbox.items[].task` | Implemented | `data.items[]` of `factory inbox --json` (`schemas/cli/inbox.schema.json`); FR-146 |
| `inbox.items[].run` | Implemented | `data.items[]` of `factory inbox --json` (`schemas/cli/inbox.schema.json`); FR-146 |
| `inbox.items[].record` | Implemented | `data.items[]` of `factory inbox --json` (`schemas/cli/inbox.schema.json`); FR-146 |
| `inbox.items[].reason` | Implemented | `data.items[]` of `factory inbox --json` (`schemas/cli/inbox.schema.json`); FR-146 |
| `inbox.items[].command` | Implemented | `data.items[]` of `factory inbox --json` (`schemas/cli/inbox.schema.json`); FR-146 |
| `inbox.items[].project` | Approved | FR-141 (inbox of all projects in one place, stage C) |
| `inbox.items[].since` | Proposed | this proposal; field `created` of the record the item is derived from |
| `inbox.items[].decision_by` | Proposed | this proposal; `none` for `open_run`, which waits for no decision |
| `inbox.count` | Implemented | `data.count` of `factory inbox --json`, summed |
| `chain.project` | Implemented | `data.project` of every command |
| `chain.project.id` | Implemented | field `project` of the frame; that it is unique across projects is checked by the command center (this proposal) |
| `chain.project.repository` | Implemented | read from the remote `origin` of the project (command-line.md, section 3) |
| `chain.project.confidentiality` | Implemented | frame of the project (`schemas/factory-frame-1.schema.json`); SR-040 |
| `chain.project.folder` | Implemented | `data.project.folder` of every command; local only, never part of the public projection |
| `chain.project.source` | Implemented | `data.project.source` of every command |
| `chain.requirement` | Implemented | `data.requirement` of `factory chain --json`; FR-120 |
| `chain.requirement.id` | Implemented | `data.requirement` of `factory chain --json` |
| `chain.requirement.state` | Implemented | `data.requirement` of `factory chain --json` |
| `chain.commit` | Implemented | `data.commit` of `factory chain --json` |
| `chain.tasks` | Implemented | `data.tasks` of `factory chain --json`, unchanged |
| `chain.tasks[].id` | Implemented | `data.tasks[]` of `factory chain --json` (`schemas/cli/chain.schema.json`) |
| `chain.tasks[].state` | Implemented | `data.tasks[]` of `factory chain --json` (`schemas/cli/chain.schema.json`) |
| `chain.tasks[].status` | Implemented | `data.tasks[]` of `factory chain --json` (`schemas/cli/chain.schema.json`) |
| `chain.tasks[].frame_state` | Implemented | `data.tasks[]` of `factory chain --json` (`schemas/cli/chain.schema.json`) |
| `chain.tasks[].tests` | Implemented | `data.tasks[]` of `factory chain --json` (`schemas/cli/chain.schema.json`) |
| `chain.tasks[].tests.state` | Implemented | `data.tasks[]` of `factory chain --json` (`schemas/cli/chain.schema.json`) |
| `chain.tasks[].tests.acceptance_tests` | Implemented | `data.tasks[]` of `factory chain --json` (`schemas/cli/chain.schema.json`) |
| `chain.tasks[].tests.test_support` | Implemented | `data.tasks[]` of `factory chain --json` (`schemas/cli/chain.schema.json`) |
| `chain.tasks[].approvals` | Implemented | `data.tasks[]` of `factory chain --json` (`schemas/cli/chain.schema.json`) |
| `chain.tasks[].approvals[].id` | Implemented | `data.tasks[]` of `factory chain --json` (`schemas/cli/chain.schema.json`) |
| `chain.tasks[].approvals[].states` | Implemented | `data.tasks[]` of `factory chain --json` (`schemas/cli/chain.schema.json`) |
| `chain.tasks[].approvals[].current` | Implemented | `data.tasks[]` of `factory chain --json` (`schemas/cli/chain.schema.json`) |
| `chain.tasks[].runs` | Implemented | `data.tasks[]` of `factory chain --json` (`schemas/cli/chain.schema.json`) |
| `chain.tasks[].runs[].run` | Implemented | `data.tasks[]` of `factory chain --json` (`schemas/cli/chain.schema.json`) |
| `chain.tasks[].runs[].task` | Implemented | `data.tasks[]` of `factory chain --json` (`schemas/cli/chain.schema.json`) |
| `chain.tasks[].runs[].work_order` | Implemented | `data.tasks[]` of `factory chain --json` (`schemas/cli/chain.schema.json`) |
| `chain.tasks[].runs[].base_commit` | Implemented | `data.tasks[]` of `factory chain --json` (`schemas/cli/chain.schema.json`) |
| `chain.tasks[].runs[].approval_of_states` | Implemented | `data.tasks[]` of `factory chain --json` (`schemas/cli/chain.schema.json`) |
| `chain.tasks[].runs[].outcome` | Implemented | `data.tasks[]` of `factory chain --json` (`schemas/cli/chain.schema.json`) |
| `chain.tasks[].runs[].phase` | Implemented | `data.tasks[]` of `factory chain --json` (`schemas/cli/chain.schema.json`) |
| `chain.tasks[].runs[].implementation_commit` | Implemented | `data.tasks[]` of `factory chain --json` (`schemas/cli/chain.schema.json`) |
| `chain.tasks[].runs[].evidence` | Implemented | `data.tasks[]` of `factory chain --json` (`schemas/cli/chain.schema.json`) |
| `chain.tasks[].runs[].evidence[].id` | Implemented | `data.tasks[]` of `factory chain --json` (`schemas/cli/chain.schema.json`) |
| `chain.tasks[].runs[].evidence[].result` | Implemented | `data.tasks[]` of `factory chain --json` (`schemas/cli/chain.schema.json`) |
| `chain.tasks[].runs[].evidence[].test_state` | Implemented | `data.tasks[]` of `factory chain --json` (`schemas/cli/chain.schema.json`) |
| `chain.tasks[].runs[].evidence[].implementation_commit` | Implemented | `data.tasks[]` of `factory chain --json` (`schemas/cli/chain.schema.json`) |
| `chain.tasks[].runs[].approvals` | Implemented | `data.tasks[]` of `factory chain --json` (`schemas/cli/chain.schema.json`) |
| `chain.tasks[].runs[].approvals[].id` | Implemented | `data.tasks[]` of `factory chain --json` (`schemas/cli/chain.schema.json`) |
| `chain.tasks[].runs[].approvals[].commit` | Implemented | `data.tasks[]` of `factory chain --json` (`schemas/cli/chain.schema.json`) |
| `chain.tasks[].runs[].approvals[].evidence` | Implemented | `data.tasks[]` of `factory chain --json` (`schemas/cli/chain.schema.json`) |
| `chain.tasks[].runs[].rejections` | Implemented | `data.tasks[]` of `factory chain --json` (`schemas/cli/chain.schema.json`) |
| `chain.tasks[].runs[].rejections[].id` | Implemented | `data.tasks[]` of `factory chain --json` (`schemas/cli/chain.schema.json`) |
| `chain.tasks[].runs[].rejections[].commit` | Implemented | `data.tasks[]` of `factory chain --json` (`schemas/cli/chain.schema.json`) |
| `chain.tasks[].runs[].blockers` | Implemented | `data.tasks[]` of `factory chain --json` (`schemas/cli/chain.schema.json`) |
| `chain.tasks[].runs[].blockers[].id` | Implemented | `data.tasks[]` of `factory chain --json` (`schemas/cli/chain.schema.json`) |
| `chain.tasks[].runs[].blockers[].code` | Implemented | `data.tasks[]` of `factory chain --json` (`schemas/cli/chain.schema.json`) |
| `chain.tasks[].runs[].blockers[].decision` | Implemented | `data.tasks[]` of `factory chain --json` (`schemas/cli/chain.schema.json`) |
| `chain.tasks[].runs[].merge_commit` | Implemented | `data.tasks[]` of `factory chain --json` (`schemas/cli/chain.schema.json`) |
| `chain.graph` | Proposed | this proposal; FR-160 (traceability and evidence, stage C) |
| `chain.graph.nodes` | Proposed | this proposal; the same content as `tasks`, as nodes and links; the signature state of a record is checked by the core when it reads the records branch but is not returned as data |
| `chain.graph.nodes[].id` | Proposed | this proposal; the same content as `tasks`, as nodes and links; the signature state of a record is checked by the core when it reads the records branch but is not returned as data |
| `chain.graph.nodes[].kind` | Proposed | this proposal; the same content as `tasks`, as nodes and links; the signature state of a record is checked by the core when it reads the records branch but is not returned as data |
| `chain.graph.nodes[].label` | Proposed | this proposal; the same content as `tasks`, as nodes and links; the signature state of a record is checked by the core when it reads the records branch but is not returned as data |
| `chain.graph.nodes[].record` | Proposed | this proposal; the same content as `tasks`, as nodes and links; the signature state of a record is checked by the core when it reads the records branch but is not returned as data |
| `chain.graph.nodes[].at` | Proposed | this proposal; the same content as `tasks`, as nodes and links; the signature state of a record is checked by the core when it reads the records branch but is not returned as data |
| `chain.graph.nodes[].signed_by` | Proposed | this proposal; the same content as `tasks`, as nodes and links; the signature state of a record is checked by the core when it reads the records branch but is not returned as data |
| `chain.graph.nodes[].signature` | Proposed | this proposal; the same content as `tasks`, as nodes and links; the signature state of a record is checked by the core when it reads the records branch but is not returned as data |
| `chain.graph.nodes[].state` | Proposed | this proposal; the same content as `tasks`, as nodes and links; the signature state of a record is checked by the core when it reads the records branch but is not returned as data |
| `chain.graph.links` | Proposed | this proposal; the same content as `tasks`, as nodes and links; the signature state of a record is checked by the core when it reads the records branch but is not returned as data |
| `chain.graph.links[].source` | Proposed | this proposal; the same content as `tasks`, as nodes and links; the signature state of a record is checked by the core when it reads the records branch but is not returned as data |
| `chain.graph.links[].target` | Proposed | this proposal; the same content as `tasks`, as nodes and links; the signature state of a record is checked by the core when it reads the records branch but is not returned as data |
| `chain.graph.links[].relation` | Proposed | this proposal; the same content as `tasks`, as nodes and links; the signature state of a record is checked by the core when it reads the records branch but is not returned as data |
| `graph.project` | Implemented | `data.project` of every command, with the identifier of the frame in place of the folder |
| `graph.project.id` | Implemented | field `project` of the frame; that it is unique across projects is checked by the command center (this proposal) |
| `graph.project.repository` | Implemented | read from the remote `origin` of the project (command-line.md, section 3) |
| `graph.project.confidentiality` | Implemented | frame of the project (`schemas/factory-frame-1.schema.json`); SR-040 |
| `graph.project.folder` | Implemented | `data.project.folder` of every command; local only, never part of the public projection |
| `graph.project.source` | Implemented | `data.project.source` of every command |
| `graph.available` | Proposed | this proposal; research finding on Graphify (sources/C-command-center-ui.md, entry 1); the core has no such data |
| `graph.origin` | Proposed | this proposal; research finding on Graphify (sources/C-command-center-ui.md, entry 1); the core has no such data |
| `graph.origin.tool` | Proposed | this proposal; research finding on Graphify (sources/C-command-center-ui.md, entry 1); the core has no such data |
| `graph.origin.version` | Proposed | this proposal; research finding on Graphify (sources/C-command-center-ui.md, entry 1); the core has no such data |
| `graph.origin.commit` | Proposed | this proposal; research finding on Graphify (sources/C-command-center-ui.md, entry 1); the core has no such data |
| `graph.origin.generated_at` | Proposed | this proposal; research finding on Graphify (sources/C-command-center-ui.md, entry 1); the core has no such data |
| `graph.origin.options` | Proposed | this proposal; research finding on Graphify (sources/C-command-center-ui.md, entry 1); the core has no such data |
| `graph.origin.model_calls` | Proposed | this proposal; research finding on Graphify (sources/C-command-center-ui.md, entry 1); the core has no such data |
| `graph.nodes` | Proposed | this proposal; research finding on Graphify (sources/C-command-center-ui.md, entry 1); the core has no such data |
| `graph.nodes[].id` | Proposed | this proposal; research finding on Graphify (sources/C-command-center-ui.md, entry 1); the core has no such data |
| `graph.nodes[].label` | Proposed | this proposal; research finding on Graphify (sources/C-command-center-ui.md, entry 1); the core has no such data |
| `graph.nodes[].kind` | Proposed | this proposal; research finding on Graphify (sources/C-command-center-ui.md, entry 1); the core has no such data |
| `graph.nodes[].file` | Proposed | this proposal; research finding on Graphify (sources/C-command-center-ui.md, entry 1); the core has no such data |
| `graph.nodes[].community` | Proposed | this proposal; research finding on Graphify (sources/C-command-center-ui.md, entry 1); the core has no such data |
| `graph.links` | Proposed | this proposal; research finding on Graphify (sources/C-command-center-ui.md, entry 1); the core has no such data |
| `graph.links[].source` | Proposed | this proposal; research finding on Graphify (sources/C-command-center-ui.md, entry 1); the core has no such data |
| `graph.links[].target` | Proposed | this proposal; research finding on Graphify (sources/C-command-center-ui.md, entry 1); the core has no such data |
| `graph.links[].relation` | Proposed | this proposal; research finding on Graphify (sources/C-command-center-ui.md, entry 1); the core has no such data |
| `graph.links[].provenance` | Proposed | this proposal; research finding on Graphify (sources/C-command-center-ui.md, entry 1); the core has no such data |
| `graph.truncated` | Proposed | this proposal; research finding on Graphify (sources/C-command-center-ui.md, entry 1); the core has no such data |
| `verification.project` | Implemented | `data.project` of every command, with the identifier of the frame in place of the folder |
| `verification.project.id` | Implemented | field `project` of the frame; that it is unique across projects is checked by the command center (this proposal) |
| `verification.project.repository` | Implemented | read from the remote `origin` of the project (command-line.md, section 3) |
| `verification.project.confidentiality` | Implemented | frame of the project (`schemas/factory-frame-1.schema.json`); SR-040 |
| `verification.project.folder` | Implemented | `data.project.folder` of every command; local only, never part of the public projection |
| `verification.project.source` | Implemented | `data.project.source` of every command |
| `verification.run` | Implemented | `data.runs[].run` of `factory status --json` |
| `verification.task` | Implemented | `data.runs[].task` |
| `verification.implementation_commit` | Implemented | `implementation_commit` of the run in `factory chain --json` |
| `verification.checks` | Implemented | `factory status --json`; read from GitHub, so absent when the platform does not answer |
| `verification.checks[].name` | Implemented | the two required checks (`factory.cli.views.CHECKS`) |
| `verification.checks[].state` | Implemented | the columns `verify-trusted` and `approval-gate` of `factory status --json` |
| `verification.evidence` | Implemented | evidence records; `factory chain --json` returns the first four fields |
| `verification.evidence[].id` | Implemented | `evidence[].id` in `factory chain --json` |
| `verification.evidence[].result` | Implemented | field `result` of the evidence record |
| `verification.evidence[].test_state` | Implemented | `evidence[].test_state` in `factory chain --json` |
| `verification.evidence[].implementation_commit` | Implemented | `evidence[].implementation_commit` |
| `verification.evidence[].attestation` | Implemented | field `attestation` of the evidence record; on the records branch, not returned by a command today |
| `verification.evidence[].attestation.verified` | Implemented | field `attestation` of the evidence record |
| `verification.evidence[].attestation.signer_workflow` | Implemented | field `attestation` of the evidence record |
| `verification.evidence[].attestation.repository_id` | Implemented | field `attestation` of the evidence record |
| `verification.evidence[].verification_run` | Implemented | field `verification.run` of the evidence record |
| `verification.evidence[].verification_run.id` | Implemented | field `verification.run` of the evidence record |
| `verification.evidence[].verification_run.url` | Implemented | field `verification.run` of the evidence record |
| `verification.approval` | Implemented | `approvals[].id` of the run in `factory chain --json` |
| `verification.phase` | Implemented | `runs[].phase` in `factory chain --json` |
| `activity.runs` | Implemented | run records and work orders on `factory-records` |
| `activity.runs[].project` | Proposed | this proposal |
| `activity.runs[].run` | Implemented | `runs[].run` in `factory chain --json` |
| `activity.runs[].task` | Implemented | `runs[].task` |
| `activity.runs[].phase` | Implemented | `runs[].phase` |
| `activity.runs[].outcome` | Implemented | `runs[].outcome` |
| `activity.runs[].started` | Implemented | field `started` of the run record; null while no run record exists |
| `activity.runs[].ended` | Implemented | field `ended` of the run record |
| `activity.runs[].reason` | Implemented | field `reason` of the run record |
| `activity.runs[].reason.code` | Implemented | field `reason` of the run record |
| `activity.runs[].reason.text` | Implemented | field `reason` of the run record |
| `activity.runs[].limits` | Implemented | field `limits` of the work order |
| `activity.runs[].limits.time_minutes` | Implemented | field `limits` of the work order |
| `activity.runs[].limits.turns` | Implemented | field `limits` of the work order |
| `activity.runs[].agent` | Implemented | `provenance.agent` of the run record |
| `activity.runs[].agent.name` | Implemented | `provenance.agent` of the run record |
| `activity.runs[].agent.version` | Implemented | `provenance.agent` of the run record |
| `activity.runs[].model_requested` | Implemented | field `model_requested` of the work order |
| `activity.runs[].model_reported` | Implemented | `provenance.model_reported` of the run record |
| `activity.runs[].platform_run` | Implemented | `provenance.platform_run` of the run record |
| `activity.runs[].platform_run.id` | Implemented | run records |
| `activity.runs[].platform_run.url` | Implemented | run records |
| `activity.runs[].role` | Future | stage B: further agent roles; stage A has the implementing agent only |
| `activity.runs[].definitions` | Proposed | this proposal; hash of the agent definitions handed to the run (research: sources/A-F-orchestration-and-trust.md, A2) |
| `cost.label` | Proposed | this proposal; research: the figure is computed at list price (sources/0-D-provider-terms-and-cost.md, D.2) |
| `cost.rows` | Implemented | `data.rows` of `factory use --json` |
| `cost.rows[].access` | Implemented | `data.rows[]` of `factory use --json` (`schemas/cli/use.schema.json`); CR-009 |
| `cost.rows[].model` | Implemented | `data.rows[]` of `factory use --json` (`schemas/cli/use.schema.json`); CR-009 |
| `cost.rows[].runs` | Implemented | `data.rows[]` of `factory use --json` (`schemas/cli/use.schema.json`); CR-009 |
| `cost.rows[].unknown_runs` | Implemented | `data.rows[]` of `factory use --json` (`schemas/cli/use.schema.json`); CR-009 |
| `cost.rows[].tokens` | Implemented | `data.rows[]` of `factory use --json` (`schemas/cli/use.schema.json`); CR-009 |
| `cost.rows[].tokens.input` | Implemented | `data.rows[]` of `factory use --json` (`schemas/cli/use.schema.json`); CR-009 |
| `cost.rows[].tokens.output` | Implemented | `data.rows[]` of `factory use --json` (`schemas/cli/use.schema.json`); CR-009 |
| `cost.rows[].tokens.cache_creation` | Implemented | `data.rows[]` of `factory use --json` (`schemas/cli/use.schema.json`); CR-009 |
| `cost.rows[].tokens.cache_read` | Implemented | `data.rows[]` of `factory use --json` (`schemas/cli/use.schema.json`); CR-009 |
| `cost.rows[].lower_bound` | Implemented | `data.rows[]` of `factory use --json` (`schemas/cli/use.schema.json`); CR-009 |
| `cost.rows[].estimated_cost_usd` | Implemented | `data.rows[]` of `factory use --json` (`schemas/cli/use.schema.json`); CR-009 |
| `cost.rows[].cost_unknown_runs` | Implemented | `data.rows[]` of `factory use --json` (`schemas/cli/use.schema.json`); CR-009 |
| `cost.by_task` | Proposed | this proposal; grouped from the run records (`provenance.usage`); the grouping does not exist in the core |
| `cost.by_task[].project` | Proposed | this proposal; FR-160 (cost view, stage C) |
| `cost.by_task[].task` | Proposed | this proposal; FR-160 (cost view, stage C) |
| `cost.by_task[].runs` | Proposed | this proposal; FR-160 (cost view, stage C) |
| `cost.by_task[].unknown_runs` | Proposed | this proposal; FR-160 (cost view, stage C) |
| `cost.by_task[].estimated_cost_usd` | Proposed | this proposal; FR-160 (cost view, stage C) |
| `cost.by_task[].billing` | Proposed | this proposal; FR-160 (cost view, stage C) |
| `cost.by_change` | Proposed | this proposal; one row per merged change with all its attempts |
| `cost.by_change[].project` | Proposed | this proposal; FR-160 (cost view, stage C) |
| `cost.by_change[].task` | Proposed | this proposal; FR-160 (cost view, stage C) |
| `cost.by_change[].merge_commit` | Proposed | this proposal; FR-160 (cost view, stage C) |
| `cost.by_change[].runs` | Proposed | this proposal; FR-160 (cost view, stage C) |
| `cost.by_change[].estimated_cost_usd` | Proposed | this proposal; FR-160 (cost view, stage C) |
| `cost.budget` | Approved | FR-144 (a budget per project, stage B); not built |
| `cost.budget.project` | Proposed | this proposal; FR-160 (cost view, stage C) |
| `cost.budget.limit_usd` | Proposed | this proposal; FR-160 (cost view, stage C) |
| `cost.budget.used_usd` | Proposed | this proposal; FR-160 (cost view, stage C) |
| `cost.human_time` | Approved | FR-145 (active human time, stage D); the time log of the draft of RC-003, outcome 5 |
| `cost.human_time.operating_minutes` | Proposed | this proposal; FR-160 (cost view, stage C) |
| `cost.human_time.review_minutes` | Proposed | this proposal; FR-160 (cost view, stage C) |
| `environment.project` | Implemented | `data.project` of every command, with the identifier of the frame in place of the folder |
| `environment.project.id` | Implemented | field `project` of the frame; that it is unique across projects is checked by the command center (this proposal) |
| `environment.project.repository` | Implemented | read from the remote `origin` of the project (command-line.md, section 3) |
| `environment.project.confidentiality` | Implemented | frame of the project (`schemas/factory-frame-1.schema.json`); SR-040 |
| `environment.project.folder` | Implemented | `data.project.folder` of every command; local only, never part of the public projection |
| `environment.project.source` | Implemented | `data.project.source` of every command |
| `environment.checks` | Implemented | `data.checks` of `factory doctor --json` |
| `environment.checks[].name` | Implemented | `data.checks[]` of `factory doctor --json` |
| `environment.checks[].ok` | Implemented | `data.checks[]` of `factory doctor --json` |
| `environment.checks[].detail` | Implemented | `data.checks[]` of `factory doctor --json` |
| `environment.failed` | Implemented | `data.failed` of `factory doctor --json` |
| `environment.factory_version` | Proposed | this proposal |
| `commands.commands` | Implemented | `DESCRIPTION` in `src/factory/cli/app.py`; command-line.md, section 4 |
| `commands.commands[].name` | Implemented | `DESCRIPTION` in `src/factory/cli/app.py`; command-line.md, section 4 |
| `commands.commands[].usage` | Implemented | `DESCRIPTION` in `src/factory/cli/app.py`; command-line.md, section 4 |
| `commands.commands[].summary` | Implemented | `DESCRIPTION` in `src/factory/cli/app.py`; command-line.md, section 4 |
| `commands.commands[].key` | Implemented | `DESCRIPTION` in `src/factory/cli/app.py`; command-line.md, section 4 |
| `commands.commands[].writes` | Implemented | `DESCRIPTION` in `src/factory/cli/app.py`; command-line.md, section 4 |
| `commands.commands[].offered` | Proposed | this proposal; the command center shows a command, it never runs one that signs |
| `commands.commands[].status` | Proposed | this proposal; `factory overview`, `factory next` and `factory init` are Proposed (draft of RC-003) |
| `session.open` | Proposed | RC-005, second step (6 Dec 2026): FR-172, FR-174; `factory session status --json` (`schemas/cli/session-status.schema.json`) |
| `session.session` | Proposed | RC-005, second step (6 Dec 2026): FR-172, FR-174; `factory session status --json` (`schemas/cli/session-status.schema.json`) |
| `session.valid_until` | Proposed | RC-005, second step (6 Dec 2026): FR-172, FR-174; `factory session status --json` (`schemas/cli/session-status.schema.json`) |
| `session.approvals_left` | Proposed | RC-005, second step (6 Dec 2026): FR-172, FR-174; `factory session status --json` (`schemas/cli/session-status.schema.json`) |
| `session.ended` | Proposed | RC-005, second step (6 Dec 2026): FR-172, FR-174; `factory session status --json` (`schemas/cli/session-status.schema.json`) |
| `session.policy` | Proposed | RC-005, second step (6 Dec 2026): FR-172, FR-174; `factory session status --json` (`schemas/cli/session-status.schema.json`) |
| `session.policy.hash` | Proposed | RC-005, second step (6 Dec 2026): FR-172, FR-174; `factory session status --json` (`schemas/cli/session-status.schema.json`) |
| `session.policy.tasks` | Proposed | RC-005, second step (6 Dec 2026): FR-172, FR-174; `factory session status --json` (`schemas/cli/session-status.schema.json`) |
| `session.policy.max_hours` | Proposed | RC-005, second step (6 Dec 2026): FR-172, FR-174; `factory session status --json` (`schemas/cli/session-status.schema.json`) |
| `session.policy.max_approvals` | Proposed | RC-005, second step (6 Dec 2026): FR-172, FR-174; `factory session status --json` (`schemas/cli/session-status.schema.json`) |
| `session.plans` | Proposed | RC-015 (proposed): FR-183; `factory session status --json`; the plans the grant names (`session open --plan`) and what the policy approves |
| `session.policy.approves` | Proposed | RC-015 (proposed): FR-183; `factory session status --json`; the plans the grant names (`session open --plan`) and what the policy approves |
| `session.policy.plans` | Proposed | RC-015 (proposed): FR-183; `factory session status --json`; the plans the grant names (`session open --plan`) and what the policy approves |
| `plans.project` | Implemented | `data.project` of every command, with the identifier of the frame in place of the folder |
| `plans.plans` | Proposed | RC-015 (proposed), IR-032; `factory plan list --json` (`schemas/cli/plan-list.schema.json`) |
| `plans.plans[].plan` | Proposed | RC-015 (proposed), IR-032; `factory plan list --json` (`schemas/cli/plan-list.schema.json`) |
| `plans.plans[].goal` | Proposed | RC-015 (proposed), IR-032; `factory plan list --json` (`schemas/cli/plan-list.schema.json`) |
| `plans.plans[].approval` | Proposed | RC-015 (proposed), IR-032; `factory plan list --json` (`schemas/cli/plan-list.schema.json`) |
| `plans.plans[].attempts_max` | Proposed | RC-015 (proposed), IR-032; `factory plan list --json` (`schemas/cli/plan-list.schema.json`) |
| `plans.plans[].team` | Proposed | RC-016 (proposed), IR-033; `factory plan list --json` (`schemas/cli/plan-list.schema.json`) |
| `plans.plans[].team[].role` | Proposed | RC-016 (proposed), IR-033; `factory plan list --json` (`schemas/cli/plan-list.schema.json`) |
| `plans.plans[].team[].name` | Proposed | RC-016 (proposed), IR-033; `factory plan list --json` (`schemas/cli/plan-list.schema.json`) |
| `plans.plans[].team[].specialisation` | Proposed | RC-016 (proposed), IR-033; `factory plan list --json` (`schemas/cli/plan-list.schema.json`) |
| `plans.plans[].team[].reason` | Proposed | RC-016 (proposed), IR-033; `factory plan list --json` (`schemas/cli/plan-list.schema.json`) |
| `plans.plans[].team[].built` | Proposed | RC-016 (proposed), IR-033; `factory plan list --json` (`schemas/cli/plan-list.schema.json`) |
| `plans.plans[].tasks` | Proposed | RC-015 (proposed), IR-032; `factory plan list --json` (`schemas/cli/plan-list.schema.json`) |
| `plans.plans[].tasks[].id` | Proposed | RC-015 (proposed), IR-032; `factory plan list --json` (`schemas/cli/plan-list.schema.json`) |
| `plans.plans[].tasks[].purpose` | Proposed | RC-015 (proposed), IR-032; `factory plan list --json` (`schemas/cli/plan-list.schema.json`) |
| `plans.plans[].tasks[].after` | Proposed | RC-015 (proposed), IR-032; `factory plan list --json` (`schemas/cli/plan-list.schema.json`) |
| `plans.plans[].tasks[].status` | Proposed | RC-015 (proposed), IR-032; `factory plan list --json` (`schemas/cli/plan-list.schema.json`) |
| `plans.plans[].tasks[].phase` | Proposed | RC-015 (proposed), IR-032; `factory plan list --json` (`schemas/cli/plan-list.schema.json`) |
| `plans.plans[].tasks[].attempts` | Proposed | RC-015 (proposed), IR-032; `factory plan list --json` (`schemas/cli/plan-list.schema.json`) |
| `plans.plans[].tasks[].run` | Proposed | RC-015 (proposed), IR-032; `factory plan list --json` (`schemas/cli/plan-list.schema.json`) |
| `plans.plans[].tasks[].open_blocker` | Proposed | RC-015 (proposed), IR-032; `factory plan list --json` (`schemas/cli/plan-list.schema.json`) |
| `plans.plans[].tasks[].runs` | Proposed | RC-015 (proposed), IR-032; `factory plan list --json` (`schemas/cli/plan-list.schema.json`) |
| `plans.plans[].tasks[].runs[].run` | Proposed | RC-015 (proposed), IR-032; `factory plan list --json` (`schemas/cli/plan-list.schema.json`) |
| `plans.plans[].tasks[].runs[].attempt` | Proposed | RC-015 (proposed), IR-032; `factory plan list --json` (`schemas/cli/plan-list.schema.json`) |
| `plans.plans[].tasks[].runs[].after` | Proposed | RC-015 (proposed), IR-032; `factory plan list --json` (`schemas/cli/plan-list.schema.json`) |
| `plans.plans[].tasks[].runs[].outcome` | Proposed | RC-015 (proposed), IR-032; `factory plan list --json` (`schemas/cli/plan-list.schema.json`) |
| `plans.plans[].tasks[].runs[].phase` | Proposed | RC-015 (proposed), IR-032; `factory plan list --json` (`schemas/cli/plan-list.schema.json`) |
| `plans.plans[].tasks[].runs[].verification` | Proposed | RC-015 (proposed), IR-032; `factory plan list --json` (`schemas/cli/plan-list.schema.json`) |
| `plans.plans[].tasks[].runs[].approval` | Proposed | RC-015 (proposed), IR-032; `factory plan list --json` (`schemas/cli/plan-list.schema.json`) |
| `plans.plans[].tasks[].runs[].grade` | Proposed | RC-015 (proposed), IR-032; `factory plan list --json` (`schemas/cli/plan-list.schema.json`) |
| `plans.plans[].tasks[].runs[].approved_by` | Proposed | RC-015 (proposed), IR-032; `factory plan list --json` (`schemas/cli/plan-list.schema.json`) |
| `plans.plans[].tasks[].runs[].approved_at` | Proposed | RC-015 (proposed), IR-032; `factory plan list --json` (`schemas/cli/plan-list.schema.json`) |
| `plans.plans[].tasks[].runs[].reviews` | Proposed | RC-016 (proposed), IR-033; `factory plan list --json` (`schemas/cli/plan-list.schema.json`) |
| `plans.plans[].tasks[].runs[].reviews[].review` | Proposed | RC-016 (proposed), IR-033; `factory plan list --json` (`schemas/cli/plan-list.schema.json`) |
| `plans.plans[].tasks[].runs[].reviews[].role` | Proposed | RC-016 (proposed), IR-033; `factory plan list --json` (`schemas/cli/plan-list.schema.json`) |
| `plans.plans[].tasks[].runs[].reviews[].verdict` | Proposed | RC-016 (proposed), IR-033; `factory plan list --json` (`schemas/cli/plan-list.schema.json`) |
| `plans.plans[].tasks[].runs[].reviews[].findings` | Proposed | RC-016 (proposed), IR-033; `factory plan list --json` (`schemas/cli/plan-list.schema.json`) |
| `plans.plans[].tasks[].runs[].reviews[].role_run` | Proposed | RC-016 (proposed), IR-033; `factory plan list --json` (`schemas/cli/plan-list.schema.json`) |
| `plans.plans[].tasks[].runs[].reviews[].model` | Proposed | RC-016 (proposed), IR-033; `factory plan list --json` (`schemas/cli/plan-list.schema.json`) |
| `plans.plans[].budget` | Proposed | RC-015 (proposed), IR-032; `factory plan list --json` (`schemas/cli/plan-list.schema.json`) |
| `plans.plans[].used` | Proposed | RC-015 (proposed), IR-032; `factory plan list --json` (`schemas/cli/plan-list.schema.json`) |
| `plans.plans[].used.role_runs` | Proposed | RC-016 (proposed), IR-033; `factory plan list --json` (`schemas/cli/plan-list.schema.json`) |
| `plans.plans[].over_budget` | Proposed | RC-015 (proposed), IR-032; `factory plan list --json` (`schemas/cli/plan-list.schema.json`) |
| `plans.plans[].paused_by` | Proposed | RC-015 (proposed), IR-032; `factory plan list --json` (`schemas/cli/plan-list.schema.json`) |
| `plans.plans[].paused_by_control` | Proposed | RC-015 (proposed), IR-032; `factory plan list --json` (`schemas/cli/plan-list.schema.json`) |
| `plans.plans[].paused` | Proposed | RC-015 (proposed), IR-032; `factory plan list --json` (`schemas/cli/plan-list.schema.json`) |
| `plans.plans[].commands` | Proposed | RC-015 (proposed), IR-032; `factory plan list --json` (`schemas/cli/plan-list.schema.json`) |
| `plans.plans[].approved_by_plan` | Proposed | RC-015 (proposed), IR-032; `factory plan list --json` (`schemas/cli/plan-list.schema.json`) |
| `decision.run` | Proposed | RC-005, second step (6 Dec 2026): FR-174, IR-028; the data `change` of `factory approve change RUN --session --json` or `factory reject RUN --session --reason … --json` (`schemas/cli/approve-change.schema.json`, `reject.schema.json`), made by the core in a process of its own |
| `decision.task` | Proposed | RC-005, second step (6 Dec 2026): FR-174, IR-028; the data `change` of `factory approve change RUN --session --json` or `factory reject RUN --session --reason … --json` (`schemas/cli/approve-change.schema.json`, `reject.schema.json`), made by the core in a process of its own |
| `decision.commit` | Proposed | RC-005, second step (6 Dec 2026): FR-174, IR-028; the data `change` of `factory approve change RUN --session --json` or `factory reject RUN --session --reason … --json` (`schemas/cli/approve-change.schema.json`, `reject.schema.json`), made by the core in a process of its own |
| `decision.record` | Proposed | RC-005, second step (6 Dec 2026): FR-174, IR-028; the data `change` of `factory approve change RUN --session --json` or `factory reject RUN --session --reason … --json` (`schemas/cli/approve-change.schema.json`, `reject.schema.json`), made by the core in a process of its own |
| `decision.written` | Proposed | RC-005, second step (6 Dec 2026): FR-174, IR-028; the data `change` of `factory approve change RUN --session --json` or `factory reject RUN --session --reason … --json` (`schemas/cli/approve-change.schema.json`, `reject.schema.json`), made by the core in a process of its own |
| `decision.evidence` | Proposed | RC-005, second step (6 Dec 2026): FR-174, IR-028; the data `change` of `factory approve change RUN --session --json` or `factory reject RUN --session --reason … --json` (`schemas/cli/approve-change.schema.json`, `reject.schema.json`), made by the core in a process of its own |
| `decision.pull_request` | Proposed | RC-005, second step (6 Dec 2026): FR-174, IR-028; the data `change` of `factory approve change RUN --session --json` or `factory reject RUN --session --reason … --json` (`schemas/cli/approve-change.schema.json`, `reject.schema.json`), made by the core in a process of its own |
| `proposals.proposals` | Proposed | this proposal; D-contract-needs.md N-32; hard limit: a proposal is never approval evidence; for the General Manager: RC-017 (proposed), IR-034; `factory gm proposals --json` (`schemas/cli/gm-proposals.schema.json`) |
| `proposals.proposals[].id` | Proposed | this proposal; D-contract-needs.md N-32; hard limit: a proposal is never approval evidence; for the General Manager: RC-017 (proposed), IR-034; `factory gm proposals --json` (`schemas/cli/gm-proposals.schema.json`) |
| `proposals.proposals[].created` | Proposed | this proposal; D-contract-needs.md N-32; hard limit: a proposal is never approval evidence; for the General Manager: RC-017 (proposed), IR-034; `factory gm proposals --json` (`schemas/cli/gm-proposals.schema.json`) |
| `proposals.proposals[].run` | Proposed | RC-017 (proposed), IR-034; `factory gm proposals --json` (`schemas/cli/gm-proposals.schema.json`) |
| `proposals.proposals[].project` | Proposed | RC-017 (proposed), IR-034; `factory gm proposals --json` (`schemas/cli/gm-proposals.schema.json`) |
| `proposals.proposals[].rank` | Proposed | RC-017 (proposed), IR-034; `factory gm proposals --json` (`schemas/cli/gm-proposals.schema.json`) |
| `proposals.proposals[].origin` | Proposed | this proposal; D-contract-needs.md N-32; hard limit: a proposal is never approval evidence; for the General Manager: RC-017 (proposed), IR-034; `factory gm proposals --json` (`schemas/cli/gm-proposals.schema.json`) |
| `proposals.proposals[].input` | Proposed | this proposal; D-contract-needs.md N-32; hard limit: a proposal is never approval evidence |
| `proposals.proposals[].utterance` | Proposed | this proposal; D-contract-needs.md N-32; hard limit: a proposal is never approval evidence |
| `proposals.proposals[].kind` | Proposed | this proposal; D-contract-needs.md N-32; hard limit: a proposal is never approval evidence; for the General Manager: RC-017 (proposed), IR-034; `factory gm proposals --json` (`schemas/cli/gm-proposals.schema.json`); the kinds of the General Manager name what waits, never an action |
| `proposals.proposals[].fact` | Proposed | RC-017 (proposed), IR-034; `factory gm proposals --json` (`schemas/cli/gm-proposals.schema.json`) |
| `proposals.proposals[].reason` | Proposed | RC-017 (proposed), IR-034; `factory gm proposals --json` (`schemas/cli/gm-proposals.schema.json`) |
| `proposals.proposals[].since` | Proposed | RC-017 (proposed), IR-034; `factory gm proposals --json` (`schemas/cli/gm-proposals.schema.json`) |
| `proposals.proposals[].evidence` | Proposed | RC-017 (proposed), IR-034; `factory gm proposals --json` (`schemas/cli/gm-proposals.schema.json`) |
| `proposals.proposals[].evidence[].kind` | Proposed | RC-017 (proposed), IR-034; `factory gm proposals --json` (`schemas/cli/gm-proposals.schema.json`) |
| `proposals.proposals[].evidence[].ref` | Proposed | RC-017 (proposed), IR-034; `factory gm proposals --json` (`schemas/cli/gm-proposals.schema.json`) |
| `proposals.proposals[].evidence[].project` | Proposed | RC-017 (proposed), IR-034; `factory gm proposals --json` (`schemas/cli/gm-proposals.schema.json`) |
| `proposals.proposals[].summary` | Proposed | this proposal; D-contract-needs.md N-32; hard limit: a proposal is never approval evidence |
| `proposals.proposals[].grounded_in` | Proposed | this proposal; D-contract-needs.md N-32; hard limit: a proposal is never approval evidence |
| `proposals.proposals[].command` | Proposed | this proposal; D-contract-needs.md N-32; hard limit: a proposal is never approval evidence; for the General Manager: RC-017 (proposed), IR-034; `factory gm proposals --json` (`schemas/cli/gm-proposals.schema.json`) |
| `proposals.proposals[].state` | Proposed | this proposal; D-contract-needs.md N-32; hard limit: a proposal is never approval evidence; for the General Manager: RC-017 (proposed), IR-034; `factory gm proposals --json` (`schemas/cli/gm-proposals.schema.json`) |
| `proposals.proposals[].dismissed` | Proposed | RC-017 (proposed), IR-034; `factory gm proposals --json` (`schemas/cli/gm-proposals.schema.json`) |
| `proposals.proposals[].is_approval_evidence` | Proposed | this proposal; D-contract-needs.md N-32; hard limit: a proposal is never approval evidence; for the General Manager: RC-017 (proposed), IR-034; `factory gm proposals --json` (`schemas/cli/gm-proposals.schema.json`) |
| `proposals.last_run` | Proposed | RC-017 (proposed), IR-034; `factory gm proposals --json` (`schemas/cli/gm-proposals.schema.json`) |
| `proposals.last_run.run` | Proposed | RC-017 (proposed), IR-034; `factory gm proposals --json` (`schemas/cli/gm-proposals.schema.json`) |
| `proposals.last_run.created` | Proposed | RC-017 (proposed), IR-034; `factory gm proposals --json` (`schemas/cli/gm-proposals.schema.json`) |
| `proposals.last_run.outcome` | Proposed | RC-017 (proposed), IR-034; `factory gm proposals --json` (`schemas/cli/gm-proposals.schema.json`) |
| `utterance.id` | Proposed | this proposal; proposed extension for voice and natural language; research: sources/B-voice-and-intent.md, B16 |
| `utterance.at` | Proposed | this proposal; proposed extension for voice and natural language; research: sources/B-voice-and-intent.md, B16 |
| `utterance.input` | Proposed | this proposal; proposed extension for voice and natural language; research: sources/B-voice-and-intent.md, B16 |
| `utterance.state` | Proposed | this proposal; proposed extension for voice and natural language; research: sources/B-voice-and-intent.md, B16 |
| `utterance.text` | Proposed | this proposal; proposed extension for voice and natural language; research: sources/B-voice-and-intent.md, B16 |
| `utterance.language` | Proposed | this proposal; proposed extension for voice and natural language; research: sources/B-voice-and-intent.md, B16 |
| `utterance.supersedes` | Proposed | this proposal; proposed extension for voice and natural language; research: sources/B-voice-and-intent.md, B16 |
| `utterance.intent` | Proposed | this proposal; proposed extension for voice and natural language; research: sources/B-voice-and-intent.md, B16 |
| `utterance.intent.name` | Proposed | this proposal; proposed extension for voice and natural language; research: sources/B-voice-and-intent.md, B16 |
| `utterance.intent.target` | Proposed | this proposal; proposed extension for voice and natural language; research: sources/B-voice-and-intent.md, B16 |
| `utterance.proposals` | Proposed | this proposal; proposed extension for voice and natural language; research: sources/B-voice-and-intent.md, B16 |
| `utterance.is_approval_evidence` | Proposed | this proposal; proposed extension for voice and natural language; research: sources/B-voice-and-intent.md, B16 |
| `public.generated_at` | Proposed | this proposal; D-contract-needs.md N-20; only projects whose frame says `open` (SR-041) |
| `public.contract` | Proposed | this proposal; D-contract-needs.md N-20; only projects whose frame says `open` (SR-041) |
| `public.projects` | Proposed | this proposal; D-contract-needs.md N-20; only projects whose frame says `open` (SR-041) |
| `public.projects[].name` | Proposed | this proposal; D-contract-needs.md N-20; only projects whose frame says `open` (SR-041) |
| `public.projects[].repository` | Proposed | this proposal; D-contract-needs.md N-20; only projects whose frame says `open` (SR-041) |
| `public.projects[].colour` | Proposed | this proposal; D-contract-needs.md N-20; only projects whose frame says `open` (SR-041) |
| `public.projects[].rule` | Proposed | this proposal; D-contract-needs.md N-20; only projects whose frame says `open` (SR-041) |
| `public.projects[].records_commit` | Proposed | this proposal; D-contract-needs.md N-20; only projects whose frame says `open` (SR-041) |
| `public.projects[].counts` | Proposed | this proposal; D-contract-needs.md N-20; only projects whose frame says `open` (SR-041) |
| `public.projects[].counts.requirements` | Proposed | this proposal; D-contract-needs.md N-20; only projects whose frame says `open` (SR-041) |
| `public.projects[].counts.tasks` | Proposed | this proposal; D-contract-needs.md N-20; only projects whose frame says `open` (SR-041) |
| `public.projects[].counts.tasks_verified` | Proposed | this proposal; D-contract-needs.md N-20; only projects whose frame says `open` (SR-041) |
| `public.projects[].counts.changes_merged` | Proposed | this proposal; D-contract-needs.md N-20; only projects whose frame says `open` (SR-041) |
| `public.projects[].counts.waiting` | Proposed | this proposal; D-contract-needs.md N-20; only projects whose frame says `open` (SR-041) |
| `public.projects[].last_merge_at` | Proposed | this proposal; D-contract-needs.md N-20; only projects whose frame says `open` (SR-041) |
| `digest.date` | Future | stage B or later (C-product-ideas.md, idea 12); FR-142 (contact only for a question, a blocker or a result, stage C) |
| `digest.merged` | Future | stage B or later (C-product-ideas.md, idea 12); FR-142 (contact only for a question, a blocker or a result, stage C) |
| `digest.merged[].project` | Future | stage B or later (C-product-ideas.md, idea 12); FR-142 (contact only for a question, a blocker or a result, stage C) |
| `digest.merged[].task` | Future | stage B or later (C-product-ideas.md, idea 12); FR-142 (contact only for a question, a blocker or a result, stage C) |
| `digest.merged[].merge_commit` | Future | stage B or later (C-product-ideas.md, idea 12); FR-142 (contact only for a question, a blocker or a result, stage C) |
| `digest.waiting` | Future | stage B or later (C-product-ideas.md, idea 12); FR-142 (contact only for a question, a blocker or a result, stage C) |
| `digest.waiting[].project` | Proposed | this proposal |
| `digest.waiting[].rule` | Proposed | this proposal |
| `digest.waiting[].colour` | Proposed | this proposal |
| `digest.waiting[].text` | Proposed | this proposal |
| `digest.waiting[].since` | Proposed | this proposal |
| `digest.waiting[].records` | Proposed | this proposal |
| `digest.waiting[].command` | Proposed | this proposal; the command a human runs, as in the inbox |
| `digest.limits_hit` | Future | stage B or later (C-product-ideas.md, idea 12); FR-142 (contact only for a question, a blocker or a result, stage C) |
| `digest.limits_hit[].project` | Future | stage B or later (C-product-ideas.md, idea 12); FR-142 (contact only for a question, a blocker or a result, stage C) |
| `digest.limits_hit[].run` | Future | stage B or later (C-product-ideas.md, idea 12); FR-142 (contact only for a question, a blocker or a result, stage C) |
| `digest.limits_hit[].code` | Future | stage B or later (C-product-ideas.md, idea 12); FR-142 (contact only for a question, a blocker or a result, stage C) |
| `digest.estimated_cost_usd` | Future | stage B or later (C-product-ideas.md, idea 12); FR-142 (contact only for a question, a blocker or a result, stage C) |
| `event.specversion` | Proposed | this proposal; IR-024 (changes without reload, stage C); envelope after CloudEvents 1.0 (research: sources/C-command-center-ui.md, entry 9) |
| `event.id` | Proposed | this proposal; IR-024 (changes without reload, stage C); envelope after CloudEvents 1.0 (research: sources/C-command-center-ui.md, entry 9) |
| `event.source` | Proposed | this proposal; IR-024 (changes without reload, stage C); envelope after CloudEvents 1.0 (research: sources/C-command-center-ui.md, entry 9) |
| `event.type` | Proposed | this proposal; IR-024 (changes without reload, stage C); envelope after CloudEvents 1.0 (research: sources/C-command-center-ui.md, entry 9) |
| `event.time` | Proposed | this proposal; IR-024 (changes without reload, stage C); envelope after CloudEvents 1.0 (research: sources/C-command-center-ui.md, entry 9) |
| `event.subject` | Proposed | this proposal; IR-024 (changes without reload, stage C); envelope after CloudEvents 1.0 (research: sources/C-command-center-ui.md, entry 9) |
| `event.data` | Proposed | this proposal; IR-024 (changes without reload, stage C); envelope after CloudEvents 1.0 (research: sources/C-command-center-ui.md, entry 9) |
| `event.data.project` | Proposed | this proposal; IR-024 (changes without reload, stage C); envelope after CloudEvents 1.0 (research: sources/C-command-center-ui.md, entry 9) |
| `event.data.refetch` | Proposed | this proposal; IR-024 (changes without reload, stage C); envelope after CloudEvents 1.0 (research: sources/C-command-center-ui.md, entry 9) |
