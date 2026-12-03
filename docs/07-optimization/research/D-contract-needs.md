# D. What a Contract Between Core and Command Center Must Carry

Status: **research, not reviewed; proposals for the optimization backlog.** 3 Dec 2026. There is no contract between the core of the factory and a command center yet. This file derives what such a contract needs from what exists today in the repository (read on the branch from `main` at `0380ff0`) and from the technologies recommended in [B-ranking.md](B-ranking.md). It is the input of phase 2, which writes the contract. Statements about the repository were read in the files named; statements about tools carry their source in the ranking.

## 1. What exists today

### 1.1 One envelope and five reading commands with schemas

`factory <subcommand> --json` writes exactly one object to standard output (`docs/03-architecture/spec/command-line.md`, section 5; `schemas/cli/envelope.schema.json`):

```json
{"schema": "factory/cli/1", "command": "inbox", "outcome": "done", "data": {}, "next": null, "error": null}
```

- `outcome`: `done`, `nothing_to_do`, `refused`, `usage`, `environment`, `platform`, `interrupted`; it matches the exit codes 0, 1, 2, 3, 4, 130.
- `error`: `{"code", "text"}` with a stable code, or null. `next`: `{"command"}` or `{"action"}`, or null.
- `data` has one schema per subcommand under `schemas/cli/`.

| Command | `data` holds | Reads | Schema |
| --- | --- | --- | --- |
| `inbox` | `project`, `items[]` (`kind`, `task`, `run`, `record`, `reason`, `command`), `count` | the local clone only | `inbox.schema.json` |
| `status [--all]` | `project`, `runs[]` (task, run, outcome, pull request, state, head, evidence, approval, rejection, blocker, the two checks), `total` | records and GitHub | `status.schema.json` |
| `chain REQ-…` | `project`, `requirement`, `commit`, `tasks[]` with states, tests, approvals and `runs[]` (work order, base commit, outcome, phase, evidence, approvals, rejections, blockers, merge commit) | the local clone only | `chain.schema.json` |
| `use` | `project`, `rows[]` per access and model: runs, unknown runs, tokens, estimated cost, runs with unknown cost | the local clone only | `use.schema.json` |
| `doctor` | `project`, `checks[]` (`name`, `ok`, `detail`), `failed` | the environment and the project | `doctor.schema.json` |

The kinds of an inbox item are `approve_states`, `approve_change`, `blocker`, `merge`, `open_run`. The phases of a run are `agent`, `verification`, `ready_for_review`, `needs_decision`, `ready_to_merge`, `merged`, `rejected`, `ended`, `closed`. The status of a task is `not approved`, `approved`, `implemented`, `verified`, `stale`.

### 1.2 Records and artifacts

Twelve schemas under `schemas/` (`docs/03-architecture/spec/record-formats.md`): artifacts on the default branch (frame, requirement, task) and records on the branch `factory-records` (approval, rejection, work order, run, evidence, blocker, decision), plus the two result files of the verification. Rules a contract must keep:

- **No file holds a status.** Status is derived from records (DR-020, DR-043). A resource of the contract is therefore a projection with the commit of the records branch it was derived from.
- **A value a source did not report is the text `not reported`**, never a guess and never zero (DR-021). The `use` command counts such runs apart.
- **One record per commit, signed with the key whose role matches the field `by`.** Records are added once and never changed.
- **Identifiers** are `REQ-0001`, `TASK-0001` and `<KIND>-<time>-<6 hex>`; links between files use identifiers only. Times are UTC in one form.
- A run record holds provenance: adapter, agent, provider, access identifier, requested and reported model, parameters, usage (tokens, estimated cost, billing `subscription`, `api` or `none`), the session and the run of the platform.

### 1.3 Writing commands

`approve task`, `approve change`, `reject` and `decide` use the human key, show what they sign before the passphrase is asked, and refuse when standard input is not a terminal, also with `--json`. `run`, `resume`, `verify` and `merge` use the recording key. Commands are safe to repeat. The human key is used only when the package is loaded from a clean `main` of the factory.

### 1.4 What does not exist

- `factory overview` and `factory next`: named in the draft of RC-003, not built.
- Anything across several projects: every command works on one project.
- A stream of changes: a caller must ask again.
- Agent activity while a run is in progress beyond the phase that `status` and `resume` show.
- A cost per change: `use` sums per access and model, not per task or merge.
- Limits and their state, anomalies, a digest.
- A public projection.
- A graph: `chain` is a tree in JSON; no node and link form, and no graph of the code.

## 2. What the contract must carry

Each need names where it comes from. "Core" means it is derived from 1.1 to 1.3; "research" means it follows from a recommendation of the scouting and falls with it.

### 2.1 Structure

| No. | Need | From |
| --- | --- | --- |
| N-1 | One envelope for every answer, the one of the command line, so that a resource and a command output are the same thing in two transports. | core, 1.1 |
| N-2 | Every resource states what it was derived from: the commit of the records branch, the commit of the default branch, and the time of derivation. A screen can then say how old its picture is. | core, 1.2 |
| N-3 | A version of the contract of its own, apart from `factory/cli/1` and from the record schemas, with a rule for additions (new optional fields) and for breaking changes (new version). | core, 1.1 |
| N-4 | The contract's schemas live outside `schemas/` at the root, which holds the record schemas and their tests, and they refer to the existing `schemas/cli/*.schema.json` where a resource is the output of a command, not copy them. | core |
| N-5 | A list of projects with a stable identifier per project that is not a folder path. Today a project is named by its folder and its source; a path of one machine must not become the identifier, and must not reach a public view. | core, 1.4 |
| N-6 | `not reported` and "unknown" stay distinct from zero and from empty in every number the contract carries. | core, 1.2 |

### 2.2 Resources

| No. | Resource | Built from | Missing in the core |
| --- | --- | --- | --- |
| N-10 | Overview across projects: per project a traffic light, the count of waiting items, the latest activity, the rule behind the colour. | `inbox` and `status` per project | iteration over projects; the rules; `factory overview` |
| N-11 | Inbox across projects, each item with its reason, its age, whose decision it is and the command. | `inbox` | the age of an item; a merged order across projects |
| N-12 | Project view: frame, requirements and tasks with derived status, runs with phase, checks of the platform. | `chain`, `status`, `doctor` | one call that returns all requirements; today `chain` takes one |
| N-13 | Chain of records as nodes and links, each node with kind, identifier, who signed, and whether the signature was verified by the core in this derivation. | `chain`; the signature check of the records branch | the node and link form; the verification result per record |
| N-14 | Graph of the code: nodes and links from an external tool, with the tool, its version and the commit it was made from, validated against an own schema. | research (Graphify) | everything; the core has no such data |
| N-15 | Verification state per run: the two checks, the evidence, the attested fields that were compared. | `status`, evidence records | the attested fields as data |
| N-16 | Agent activity: for a run in progress its phase, the time since the start and its limits; for a finished run its outcome and reason. | `status`, `resume`, run records | progress inside a phase; none is planned |
| N-17 | Cost: per run, per task and per merged change, tokens per model and the estimate, with its label (`estimate`, `billing`). | `use`, run records | grouping by task and change; minutes of jobs |
| N-18 | Environment: the checks of `doctor`, the version of the factory, the hash of the shipped files of a project. | `doctor`, `shipped` | the hash as data |
| N-19 | Policy and session: which policy is in force (hash, signer), whether a session key is open and until when. Read-only. | research; planned RC-005 | everything |
| N-20 | Public projection: a subset with an allow-list of fields, with its own schema that forbids additional properties. | research | everything |

### 2.3 Commands

| No. | Need | From |
| --- | --- | --- |
| N-30 | The contract lists the commands of the core as what a human runs in a terminal, with their arguments, so that the interface can show "the command to run". It does not offer them as calls that sign. | core, 1.3 |
| N-31 | No endpoint creates an approval, a rejection, a decision or evidence. The server has no access to the human key and does not accept a passphrase. | core, principle 5 of the command line; hard limit of the task |
| N-32 | A proposal is a type of its own: what is proposed, by whom (interface, assistant), grounded in which records, the command a human would run, and a state. It is not a record of the factory and is not stored on the records branch. | research (product idea 5) |
| N-33 | If any call ever starts something, it is limited to what the recording key may do today (`run`, `resume`, `verify`, `merge`) and goes through the same functions as the command line. Whether the interface may do even that is a decision; the contract should mark it as proposed and work without it. | core, 1.3 |

### 2.4 Events

| No. | Need | From |
| --- | --- | --- |
| N-40 | One stream per client that says "something changed" with the kind and identifier of the record or resource; the client fetches the resource again. The stream carries no state of its own. | research (Server-Sent Events); core: records are the only truth |
| N-41 | Every event has an identifier that orders it, so that a client that reconnects can ask for what it missed (`Last-Event-ID`) or is told to load everything again. | research |
| N-42 | Events for: a new record of each kind; a change of a check of the platform; a change of the derived status of a task or the phase of a run; a new or resolved inbox item; a change of a colour. | core kinds, 1.1 and 1.2 |
| N-43 | Polling of the same resources must give the same picture; the stream is an optimisation. A mock adapter can then replay a file of events. | research |
| N-44 | An envelope for events with type, source, identifier, time and data, close to a published standard, so that the stream can be documented. | research (CloudEvents, AsyncAPI) |

### 2.5 Errors

| No. | Need | From |
| --- | --- | --- |
| N-50 | The outcomes of the command line are the error classes of the contract; the stable `error.code` is kept, and a transport status is added per class. | core, 1.1 |
| N-51 | Three states of a resource that are not errors: empty (nothing waits), stale (derived before the last fetch), partial (the platform did not answer, records only). A screen must be able to tell them apart. | core: `status` reads GitHub, `inbox` does not |
| N-52 | Everything that leaves the server passes the same removal of token-like text that the command line applies. | core, `factory.cli.output.scrub` |

### 2.6 Assistant and voice (proposed extension)

| No. | Need | From |
| --- | --- | --- |
| N-60 | An utterance with a state: `provisional`, `corrected`, `abandoned`, `committed`; every later object names the utterance it is grounded in, so that a correction withdraws what was built on the old text. | research (incremental dialogue model); task |
| N-61 | An intent derived from a committed utterance: one of a closed list (read, summarise, navigate, propose). No intent approves. | research; hard limit of the task |
| N-62 | A voice or text command is never evidence and never an approval; the type of a proposal that came from the assistant says so in a field that cannot be absent. | hard limit of the task |
| N-63 | What goes into a prompt is a projection too: identifiers and the fields needed, not whole records, and nothing from a project whose frame marks it confidential. | research (privacy); frame field `confidentiality` |
| N-64 | The form of access of the assistant (API key in its own workspace) and its use are recorded like the use of an agent run, apart from it. | research (provider terms); CR-009 |

### 2.7 Mock and live

| No. | Need | From |
| --- | --- | --- |
| N-70 | One interface, two adapters: a mock adapter that serves fixture files and a live adapter that calls the core. Both answer with the same envelope and validate against the same schemas. | task; research |
| N-71 | Fixtures for every resource and event, with empty, warning and error cases, validated in the unit suite so that they cannot drift from the schemas. | task |
| N-72 | The live adapter calls the functions of the core that the command line calls, or the command line itself with `--json`; it computes no status of its own. | core, principle 1 of the command line |

## 3. Open points for phase 2

1. Whether the live adapter imports the package or starts `factory … --json`. The second keeps the guard of the command line and one code path; the first is faster.
2. How a project gets an identifier that is not a path (the repository on GitHub as `owner/name` is one candidate; it is public for a public repository and not for a private one).
3. Whether the signature state of a record is checked on every derivation or cached with the commit.
4. Where the rules of the traffic light live: in the core (then `factory overview` can show them) or in the server. This file assumes the core.
5. Which of N-19, N-33 and 2.6 the planned change requests will cover; until then they are proposed.
