# Architecture on one page

How the parts of the factory fit. This page is a summary for orientation; where it and a specification differ, the specification is right. The full text is [system-architecture.md](03-architecture/system-architecture.md), the reasons are in the decision records under [03-architecture/adr/](03-architecture/adr/), and the terms are in the [glossary](GLOSSARY.md).

## The picture

```text
 THE HUMAN'S MACHINE                                   GITHUB (the project repository)
 ───────────────────                                   ───────────────────────────────

  human key ──┐ (approvals, rejections, decisions)       default branch `main`
              │                                            requirement, task, acceptance tests,
  ┌───────────▼───────────────────────────┐                frame, list of signers, shipped workflows
  │ CLI  `factory …`      src/factory/cli │
  │   writing commands:  approve, run,    │   git, gh     task branch  `factory/TASK-…/RUN-…`
  │   merge, decide …  (need a key)       ├──────────────► one signed commit with the agent's change
  │   reading commands:  inbox, status,   │
  │   chain, overview, workflow, use      │                workflows on GitHub Actions (shipped files)
  └───────────┬───────────────────────────┘                  factory-agent    runs the coding agent,
              │ calls                                                         read rights only
  ┌───────────▼───────────────────────────┐                  verify-trusted   runs the acceptance tests
  │ CORE                     src/factory/ │                                   from `main`, attests the result
  │   records, records_branch, status,    │                  approval-gate    checks approval and evidence
  │   runs, verification, merge,          │                                   again before a merge
  │   merge_rule, package_check, adapters │
  └───────────┬───────────────────────────┘
              │ signs and reads                           records branch  `factory-records`
  recording key (work orders, run records,   ◄──────────►   one signed record per commit:
              evidence, blockers)               git push     approval, work order, run, evidence,
                                                             blocker, decision, rejection
  ════════════ read-only boundary ═════════════════════
  ┌───────────────────────────────────────┐
  │ COMMAND CENTER SERVER                 │   asks only the reading commands of the CLI (`--json`),
  │   `factory serve`  src/factory/center │   or, with `--mock`, reads the fixtures of the contract.
  │   127.0.0.1 only, GET only            │   No key, no GitHub, no record written.
  └───────────┬───────────────────────────┘
              │ GET /v0/…  (JSON of the contract)
  ┌───────────▼───────────────────────────┐
  │ FRONTEND  src/factory/center/static/  │   plain HTML, CSS, JavaScript modules in the browser.
  │   shows; computes no status; an       │   Shows an action as the command to type.
  │   action is a command as text         │
  └───────────────────────────────────────┘
```

## The parts

| Part | Where | What it does | What it never does |
| --- | --- | --- | --- |
| Core | `src/factory/*.py` | Checks project files and records, derives every status from the records, starts and observes runs, takes the verification result, decides whether a merge is allowed | Keeps a status of its own: there is no database, the records are the state |
| Records branch | branch `factory-records` of the project repository | Holds every record as one signed commit; the core checks every signature and that the branch was not set back | Holds code of the project |
| CLI | `src/factory/cli/` | The only way to operate the factory. Every command ends with an exit code and a line `Next:`; `--json` gives one JSON object | Stores a key: a key is only ever a path the human names |
| Adapters | `src/factory/adapters/` | Reach a coding agent: `claude-code` starts it in a job on GitHub, `scripted` replays a prepared change for tests | Give the agent a key or a writing token |
| Shipped files | `src/factory/project_files/` | The workflows and scripts the factory puts into a project; the factory refuses to work while they differ from what it ships | – |
| Verification on GitHub | workflow `verify-trusted` | Runs the acceptance tests taken from `main`, not from the agent's branch; GitHub attests the result | Trusts anything the agent's branch says about the tests |
| Gate on GitHub | workflow `approval-gate` | Checks approval and evidence a second time, independently of the tool, as a required check of the merge | – |
| Command center server | `src/factory/center/` | Serves the frontend and the answers of the reading commands as resources of the contract, on the loopback address | Signs, writes a record, merges, approves, calls GitHub |
| Frontend | `src/factory/center/static/` | Draws what the server answers | Computes a status, sends anything but `GET` |

## The flow of one task

1. The human writes a requirement, a task and its acceptance tests on `main` and approves their exact states: `factory approve task`. The approval is a record signed with the human key.
2. `factory run` writes a work order and starts the agent through an adapter. The agent works in a job on GitHub with read rights and hands back a change package; the core checks the package and puts it on a task branch.
3. The workflow `verify-trusted` runs the approved tests against the change. Its attested result becomes an evidence record.
4. The human reads the change and runs `factory approve change` or `factory reject`.
5. `factory merge` merges only if approval and passed evidence exist for exactly this state. The gate on GitHub checks the same again.
6. Anything that stops the chain is a blocker record, which the human decides with `factory decide`.

`factory chain REQ-…` shows the whole chain afterwards; the command center shows the same records as stages of a workflow.

## The boundaries

- **Trust.** The human key signs approvals, rejections and decisions and never leaves the human; the recording key signs what the factory observes. The agent has neither, and cannot change the tests, the verification or the gate. Details: [system-architecture.md](03-architecture/system-architecture.md), section 3, and [rights-and-credentials.md](04-engineering-process/rights-and-credentials.md).
- **Read-only.** Everything below the double line in the picture only reads. The server answers `GET` only, on `127.0.0.1` only, and reaches no function that signs, writes, merges or calls GitHub. The frontend shows a command as text and the human types it in a terminal. A public export (`factory export --public`) holds no command at all.
- **Contract.** The frontend depends on the contract `factory/command-center/0` only: [contract.md](03-architecture/spec/command-center/contract.md), the schemas, the fixtures and [openapi.json](03-architecture/spec/command-center/openapi.json). The mock mode answers with the fixtures, so the frontend can be built and checked without a project.

## Where to read on

| Topic | Document |
| --- | --- |
| The record formats and their checks | [record-formats.md](03-architecture/spec/record-formats.md) |
| Every command, its exit codes and its JSON | [command-line.md](03-architecture/spec/command-line.md) |
| The workflows and the rules of the repository | [github-and-ci.md](03-architecture/spec/github-and-ci.md) |
| The adapter contract | [adapter-contract.md](03-architecture/spec/adapter-contract.md) |
| Why records live on a branch of their own | [ADR-0006](03-architecture/adr/ADR-0006-records-branch.md) |
| Why verification is independent, and how evidence is attested | [ADR-0003](03-architecture/adr/ADR-0003-independent-verification.md), [ADR-0004](03-architecture/adr/ADR-0004-evidence-by-attestation.md) |
| Approvals and the merge | [ADR-0005](03-architecture/adr/ADR-0005-approvals-and-merge.md) |
| The technology of the command center (proposed, not accepted) | [ADR-0010](03-architecture/adr/ADR-0010-command-center-technology.md) |
