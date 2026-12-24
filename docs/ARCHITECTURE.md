# Architecture on one page

How the parts of the factory fit. This page is a summary for orientation; where it and a specification differ, the specification is right. The full text is [system-architecture.md](03-architecture/system-architecture.md), the reasons are in the decision records under [03-architecture/adr/](03-architecture/adr/), and the terms are in the [glossary](GLOSSARY.md).

## The picture

```text
 THE HUMAN'S MACHINE                                   GITHUB (the project repository)
 ───────────────────                                   ───────────────────────────────

  human key ──┐ (approvals of tasks, plans and changes,   default branch `main`
              │  rejections, decisions)                    requirement, task, acceptance tests, plans,
  ┌───────────▼───────────────────────────┐                frame, list of signers, policy, shipped workflows
  │ CLI  `factory …`      src/factory/cli │
  │   writing commands:  init, intent,    │   git, gh     task branch  `factory/TASK-…/RUN-…`
  │   approve, run, plan run, merge,      ├──────────────► one signed commit with the agent's change
  │   decide, session … (a key, or gh)    │                draft branch `draft/TASK-…`: the drafting agent's
  │   reading commands:  inbox, status,   │                requirement, task and tests, in force only once approved
  │   chain, overview, portfolio, plan    │
  │   status, roles, gm, use              │                workflows on GitHub Actions (shipped files)
  └───────────┬───────────────────────────┘                  factory-draft    runs the drafting agent
              │ calls                                        factory-agent    runs the coding agent,
  ┌───────────▼───────────────────────────┐                                   read rights only
  │ CORE                     src/factory/ │                  verify-trusted   runs the acceptance tests
  │   records, records_branch, status,    │                                   from `main`, attests the result
  │   runs, verification, merge,          │                  approval-gate    checks approval, evidence, grade
  │   merge_rule, package_check, adapters,│                                   and reviews again before a merge
  │   plan, grades, roles, role_runs,     │
  │   general_manager                     │
  └───────────┬───────────────────────────┘
              │ signs and reads                           records branch  `factory-records`
  recording key (work orders, run records,   ◄──────────►   one signed record per commit:
              evidence, blockers, role runs,    git push     approval, work order, run, evidence,
              reviews, plan controls)                        blocker, decision, rejection,
  session key (approvals of grade 1 inside                   role run, review, plan-control
              a session opened with --plan)
  ════════════ read-only boundary ═════════════════════
  ┌───────────────────────────────────────┐
  │ COMMAND CENTER SERVER                 │   calls the reading operations the CLI calls too
  │                                       │   (src/factory/application, FR-195),
  │   `factory serve`  src/factory/center │   or, with `--mock`, reads the fixtures of the contract.
  │   127.0.0.1 only; GET, and two POST   │   No key, no GitHub. Two POST routes: a question to the
  │   routes that hold no key             │   assistant; a confirmed click that hands approve or
  └───────────┬───────────────────────────┘   reject to the CLI while a session is open (RC-005).
              │ GET /v0/…  (JSON of the contract)
  ┌───────────▼───────────────────────────┐
  │ FRONTEND  src/factory/center/next/    │   React and TypeScript, built by Vite, the built files
  │   served at /                         │   committed (ADR-0017). Shows what the server answers and
  │   shows; computes no status; an       │   computes no status; an action is a command as text, and
  │   action is a command as text, or a   │   a button only for the routes of IR-028 and IR-035.
  │   button of a route of the contract   │
  └───────────────────────────────────────┘
```

## The parts

| Part | Where | What it does | What it never does |
| --- | --- | --- | --- |
| Core | `src/factory/*.py` | Checks project files and records, derives every status from the records, starts and observes runs, takes the verification result, decides whether a merge is allowed | Keeps a status of its own: there is no database, the records are the state |
| Records branch | branch `factory-records` of the project repository | Holds every record as one signed commit; the core checks every signature and that the branch was not set back | Holds code of the project |
| CLI | `src/factory/cli/` | The only way to operate the factory. Every command ends with an exit code and a line `Next:`; `--json` gives one JSON object | Stores a key: a key is only ever a path the human names |
| Adapters | `src/factory/adapters/` | Reach a coding agent: `claude-code` starts it in a job on GitHub, `scripted` replays a prepared change for tests | Give the agent a key or a writing token |
| Plans and grades | `src/factory/plan.py`, `grades.py` | Read a plan, derive its attempts and the budget used, start the next correction attempt, and sign a change of grade 1 with the session key when every criterion holds | Sign anything of grade 2, a plan, a decision or an owner change; start or merge anything of a paused plan |
| Roles | `src/factory/roles.py`, `role_runs.py`, `role_output.py` | The catalog with its selection rules, the team of a plan, and a role run: the inputs the catalog names, the model's answer read strictly, the records written by the core with the recording key | Give a role a key, the Implementer's trace or work order; let roles talk to each other; let a verdict approve, start or merge |
| General Manager | `src/factory/general_manager.py` | Reads the portfolio of every registered project, builds candidates with a prepared command each, lets its own model rank and explain them, writes proposals into its own folder in the state of the human | Holds a key, calls GitHub, writes into a project, acts on a proposal |
| Shipped files | `src/factory/project_files/` | The workflows and scripts the factory puts into a project, among them the gate, the verification and the job of the drafting agent; the factory refuses to work while they differ from what it ships | – |
| Verification on GitHub | workflow `verify-trusted` | Runs the acceptance tests taken from `main`, not from the agent's branch; GitHub attests the result | Trusts anything the agent's branch says about the tests |
| Gate on GitHub | workflow `approval-gate` | Checks approval and evidence a second time, independently of the tool, as a required check of the merge; for a change of grade 1, also the plan approval, the grant, the allowed paths and the reviews of the team | Counts a session approval of states, of a plan, of a decision or of an owner change |
| Application | `src/factory/application/` | One function per operation, shared by the CLI and the command center server (FR-195): typed arguments in, a result or a domain error out; prints nothing, parses no arguments | Imports the CLI or the server |
| Command center server | `src/factory/center/` | Serves the frontend and the answers of the reading commands as resources of the contract, on the loopback address; takes a question for the assistant, and a confirmed click that it hands to `factory approve change --session` or `factory reject --session` while a session is open; runs a plan in the background as `factory plan run` in a process of the core and has the core pause it when the server stops (FR-191) | Holds a key, computes an approval or a rejection, merges, calls GitHub |
| Frontend | `src/factory/center/next/`, served at `/` | Draws what the server answers, plans with their teams, reviews and proposals included; shows an action as the command to type, and as a button only while a session is open | Computes a status; sends anything but `GET`, except the question of the assistant and the confirmed clicks of the routes of IR-028 and IR-035 |

## The flow of one task

1. The human writes a requirement, a task and its acceptance tests on `main` and approves their exact states: `factory approve task`. The approval is a record signed with the human key.
2. `factory run` writes a work order and starts the agent through an adapter. The agent works in a job on GitHub with read rights and hands back a change package; the core checks the package and puts it on a task branch.
3. The workflow `verify-trusted` runs the approved tests against the change. Its attested result becomes an evidence record.
4. The human reads the change and runs `factory approve change` or `factory reject`; within a session (`factory session open`, [ADR-0013](03-architecture/adr/ADR-0013-session-key.md)) the session key signs, without a passphrase, and the command center offers the same as a confirmed click.
5. `factory merge` merges only if approval and passed evidence exist for exactly this state. The gate on GitHub checks the same again.
6. Anything that stops the chain is a blocker record, which the human decides with `factory decide`.

Before the first task, `factory init` sets a repository up: the files of the factory, their signed commit, the records branch and the settings of GitHub, each after a confirmation ([RC-010](02-requirements/changes.md)). Instead of writing the three files by hand, the human can type an intent: `factory intent` starts the drafting agent in a job on GitHub, which asks its questions and writes the requirement, the task and the acceptance tests on a branch `draft/TASK-…`; `factory approve task --from` merges and approves them in one step ([ADR-0016](03-architecture/adr/ADR-0016-intent-to-draft.md)).

## The flow of a plan

Since stage B several tasks can go as one plan ([ADR-0019](03-architecture/adr/ADR-0019-plans-and-graded-approvals.md), [ADR-0020](03-architecture/adr/ADR-0020-project-agent-teams.md)).

1. The drafting agent writes a plan: its tasks in order, the correction attempts it allows (at most three), its budget of cost and time, and its team, chosen by fixed rules from the plan alone with the reason of each role. `factory approve plan` shows the summary and signs the plan and every task with one signature of the human key.
2. `factory session open --plan PLN-…` opens a session whose policy allows changes of a plan. `factory plan run` works the plan off: tasks whose allowed paths do not overlap run side by side, each as a run of step 2 above.
3. After a passed verification the Reviewer and the Security Engineer, each a role run on a model other than the Implementer's, read the task, its tests, the diff and the evidence and write a review record. A verdict `changes_requested` makes the change grade 2 and starts a correction attempt on the same branch with the findings in its work order; so does a failed verification with the failed tests.
4. A change of grade 1, within the task's paths and the plan's budget, with no new dependency, no acceptance test, no workflow file and nothing under `.factory/` touched, and `ok` from every reviewing role, is approved by the core with the session key and merged; the record names the plan, the grade and every criterion checked. Everything else is grade 2 and waits for the human, as in stage A. The gate checks the same criteria again.
5. A plan over its budget, or out of attempts, pauses with a blocker. The human decides, raises the budget by changing the plan (which lapses its approval, so one new signature), or pauses and resumes the plan by hand.
6. Above all projects, `factory gm run` lets the General Manager read the portfolio and write proposals: what waits longest, which blocker is open, which plan is over its budget, each with the command the human would run, prepared by the core. The human runs it or dismisses the proposal; the factory never acts on one.

`factory chain REQ-…` shows the whole chain afterwards; the command center shows the same records as stages of a workflow.

## The boundaries

- **Trust.** The human key signs approvals, rejections and decisions and never leaves the human; the recording key signs what the factory observes. The agent has neither, and cannot change the tests, the verification or the gate. Details: [system-architecture.md](03-architecture/system-architecture.md), section 3, and [rights-and-credentials.md](04-engineering-process/rights-and-credentials.md).
- **Roles hold nothing of the human.** A role is given only the inputs its catalog entry names and may write only the records it names; the core writes them with the recording key. A role run refuses an access that names a key of the human or the `gh` login, and the Reviewer and the Security Engineer never see the Implementer's trace, run record or work order. The General Manager writes only into its own folder in the state of the human, and its proposals carry commands the core prepared, never commands a model wrote.
- **Read-only, with two named exceptions.** Everything below the double line in the picture reads. The server answers on `127.0.0.1` only and reaches no function that signs, merges or calls GitHub. Two `POST` routes exist and are not to be extended: `/v0/ask` sends a question to the assistant (RC-009), and `/v0/changes/{run}/approve` or `/reject` hands a confirmed click to the command line while a session is open (RC-005); the server holds no key for either. The frontend shows a command as text and the human types it in a terminal. A public export (`factory export --public`) holds no command at all.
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
| Sessions: a policy, a grant and a session key | [ADR-0013](03-architecture/adr/ADR-0013-session-key.md) |
| Several projects: the registry and the portfolio | [portfolio.md](03-architecture/spec/portfolio.md) |
| From an intent to a draft, and why the drafting agent sees no run | [ADR-0016](03-architecture/adr/ADR-0016-intent-to-draft.md) |
| Plans, correction attempts and graded approvals | [ADR-0019](03-architecture/adr/ADR-0019-plans-and-graded-approvals.md) |
| The catalog of roles, the team of a plan, reviews | [ADR-0020](03-architecture/adr/ADR-0020-project-agent-teams.md) |
| The General Manager and its proposals | [ADR-0021](03-architecture/adr/ADR-0021-general-manager.md) |
| How the coding agent pushes its own branches | [ADR-0015](03-architecture/adr/ADR-0015-agent-push.md), [agent-push-setup.md](04-engineering-process/agent-push-setup.md) |
| The second frontend of the command center, React and TypeScript | [ADR-0017](03-architecture/adr/ADR-0017-frontend-technology.md) |
| Which checkout may sign, and `factory init` | [ADR-0014](03-architecture/adr/ADR-0014-installed-package-trust.md), [factory-init.md](03-architecture/spec/factory-init.md) |
| The assistant and its key | [ADR-0012](03-architecture/adr/ADR-0012-assistant-access.md) |
| The first technology of the command center (proposed, never accepted; its point 5 superseded by ADR-0017) | [ADR-0010](03-architecture/adr/ADR-0010-command-center-technology.md) |
