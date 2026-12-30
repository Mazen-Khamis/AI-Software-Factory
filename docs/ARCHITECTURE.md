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
  session key (what the signed policy lets a                 role run, review, plan-control
              session sign, while one is open)
  ════════════ read-only boundary ═════════════════════
  ┌───────────────────────────────────────┐
  │ COMMAND CENTER SERVER                 │   reads through the operations the CLI calls too
  │                                       │   (src/factory/application, FR-195), or, with `--mock`,
  │   `factory serve`  src/factory/center │   the fixtures of the contract. Signs nothing, decides
  │   127.0.0.1 only; GET, and POST for   │   nothing, calls no GitHub: for every write it starts
  │   a question or a confirmed click     │   the CLI as a process of its own (see "The server and
  └───────────┬───────────────────────────┘   the processes it starts").
              │ GET /v0/…, POST  (JSON of the contract)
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
| CLI | `src/factory/cli/` | Every operation is a command here, also when the command center starts it. Every command ends with an exit code and a line `Next:`; `--json` gives one JSON object | Stores a key: a key is only ever a path the human names |
| Adapters | `src/factory/adapters/` | Reach a coding agent: `claude-code` starts it in a job on GitHub, `scripted` replays a prepared change for tests | Give the agent a key or a writing token |
| Plans and grades | `src/factory/plan.py`, `grades.py` | Read a plan, derive its attempts and the budget used, start the next correction attempt, and sign a change of grade 1 with the session key when every criterion holds | Approve anything of grade 2, a plan or a decision without the human; start or merge anything of a paused plan |
| Roles | `src/factory/roles.py`, `role_runs.py`, `role_output.py` | The catalog with its selection rules, the team of a plan, and a role run: the inputs the catalog names, the model's answer read strictly, the records written by the core with the recording key | Give a role a key, the Implementer's trace or work order; let roles talk to each other; let a verdict approve, start or merge |
| General Manager | `src/factory/general_manager.py` | Reads the portfolio of every registered project, builds candidates with a prepared command each, lets its own model rank and explain them, writes proposals into its own folder in the state of the human | Holds a key, calls GitHub, writes into a project, acts on a proposal |
| Shipped files | `src/factory/project_files/` | The workflows and scripts the factory puts into a project, among them the gate, the verification and the job of the drafting agent; the factory refuses to work while they differ from what it ships | – |
| Verification on GitHub | workflow `verify-trusted` | Runs the acceptance tests taken from `main`, not from the agent's branch; GitHub attests the result | Trusts anything the agent's branch says about the tests |
| Gate on GitHub | workflow `approval-gate` | Checks approval and evidence a second time, independently of the tool, as a required check of the merge; for a change of grade 1, also the plan approval, the grant, the allowed paths and the reviews of the team | Counts what a session signed outside its grant or the signed policy, or an owner change signed in a session, except the commit of an approved draft |
| Application | `src/factory/application/` | One function per operation, shared by the CLI and the command center server (FR-195): typed arguments in, a result or a domain error out; prints nothing, parses no arguments | Imports the CLI or the server |
| Command center server | `src/factory/center/` | Serves the frontend and the answers of the reading commands as resources of the contract, on the loopback address; takes a question for the assistant; starts the core, in a process of its own, for a confirmed click, for a plan in the background, and for what a session carries on ([below](#the-server-and-the-processes-it-starts)) | Holds the human key, signs, decides, writes a record, calls GitHub |
| Frontend | `src/factory/center/next/`, served at `/` | Draws what the server answers, plans with their teams, reviews and proposals included; shows an action as the command to type and, where the contract has a route for it, as a button; one that needs the authority of the human works only while a session is open | Computes a status; sends anything but `GET`, except the question of the assistant and the confirmed clicks of the routes of IR-028 and IR-035 |

## The flow of one task

1. The human writes a requirement, a task and its acceptance tests on `main` and approves their exact states: `factory approve task`. The approval is a record signed with the human key, or in a session with the session key if the policy allows it.
2. `factory run` writes a work order and starts the agent through an adapter. The agent works in a job on GitHub with read rights and hands back a change package; the core checks the package and puts it on a task branch.
3. The workflow `verify-trusted` runs the approved tests against the change. Its attested result becomes an evidence record.
4. The human reads the change and runs `factory approve change` or `factory reject`; within a session (`factory serve --session` or `factory session open`) the session key signs, without a passphrase, and the command center offers the same as a confirmed click.
5. `factory merge` merges only if approval and passed evidence exist for exactly this state. The gate on GitHub checks the same again.
6. Anything that stops the chain is a blocker record, which the human decides with `factory decide`.

Before the first task, `factory init` sets a repository up: the files of the factory, their signed commit, the records branch and the settings of GitHub, each after a confirmation ([RC-010](02-requirements/changes.md)). Instead of writing the three files by hand, the human can type an intent: `factory intent` starts the drafting agent in a job on GitHub, which asks its questions and writes the requirement, the task and the acceptance tests on a branch `draft/TASK-…`; `factory approve task --from` merges and approves them in one step ([ADR-0016](03-architecture/adr/ADR-0016-intent-to-draft.md)).

## The flow of a plan

Since stage B several tasks can go as one plan ([ADR-0019](03-architecture/adr/ADR-0019-plans-and-graded-approvals.md), [ADR-0020](03-architecture/adr/ADR-0020-project-agent-teams.md)).

1. The drafting agent writes a plan: its tasks in order, the correction attempts it allows (at most three), its budget of cost and time, and its team, chosen by fixed rules from the plan alone with the reason of each role. `factory approve plan` shows the summary and signs the plan and every task with one signature.
2. A session that covers the plan lets the core approve its routine changes: `factory serve --session` opens one for every plan the policy allows, `factory session open --plan PLN-…` for the plan named. `factory plan run`, typed or started from the command center, brings the local `main` forward to the one of GitHub and works the plan off: tasks whose allowed paths do not overlap run side by side, each as a run of step 2 above.
3. After a passed verification the Reviewer and the Security Engineer, each a role run on a model other than the Implementer's, read the task, its tests, the diff and the evidence and write a review record. A verdict `changes_requested` makes the change grade 2 and starts a correction attempt on the same branch with the findings in its work order; so does a failed verification with the failed tests.
4. A change of grade 1, within the task's paths and the plan's budget, with no new dependency, no acceptance test, no workflow file and nothing under `.factory/` touched, and `ok` from every reviewing role, is approved by the core with the session key and merged; the record names the plan, the grade and every criterion checked. Everything else is grade 2 and waits for the human, as in stage A. The gate checks the same criteria again.
5. A plan over its budget, or out of attempts, pauses with a blocker. The human decides, raises the budget by changing the plan (which lapses its approval, so one new signature), or pauses and resumes the plan by hand.
6. Above all projects, `factory gm run` lets the General Manager read the portfolio and write proposals: what waits longest, which blocker is open, which plan is over its budget, each with the command the human would run, prepared by the core. The human runs it or dismisses the proposal; the factory never acts on one.

`factory chain REQ-…` shows the whole chain afterwards; the command center shows the same records as stages of a workflow.

## The server and the processes it starts

`factory serve` shows one project, or every registered project if none is named. The server itself only reads. Everything else it leaves to the core: it starts the commands a human would type, each as a process of its own, and returns the answer unchanged.

```text
  PAGE ───── GET, a confirmed click ─────►  SERVER                  ──── starts ────►  CORE  `factory …`
       ◄──── "something changed" ─────────  signs nothing,          ◄─── answer ─────  checks again, signs,
       ───── GET again ──────────────────►  decides nothing                            writes, asks GitHub
```

| Part of the server | What it does | When |
| --- | --- | --- |
| Jobs | Follow an operation that takes minutes, such as a run, a merge or a drafting job. The page gets its answer when it is there. One job at a time per run or task | always |
| Plan service | Starts `factory plan run` in the background, at most one plan per project. It runs on while no page is open | always |
| Watcher, one per project | Starts what a human would type next: `factory pull`, `plan run` of a plan that was started before, `resume` of an open run that belongs to no plan, `intent … --collect` of a drafting job. It never starts a plan for the first time and never lifts a pause | while a session opened with `--session` lasts |
| Look at GitHub | Has the core ask with `factory look` how the open runs stand: job of the agent, pull request, checks. For the eyes only: no record, and no rule reads it | in such a session, while a page is open and a run is open |

A lock on this machine keeps two processes, for example a terminal and the server, from following the runs or plans of one project at the same time.

**Who holds which key.** The human key is used in the human's terminal only; the server and every process it starts run without its path. The session key is a file in the state folder of the human, and only the core signs with it. The recording key is used by the core alone as well. The server reads no private key; what it does hold in memory is the API key of the assistant, if one is set.

**The session.** `factory serve --session`, typed in the human's terminal, takes the port, checks every project (the keys of the configured reviewing roles, the local `main` against GitHub, the shipped files), and only then asks for the passphrase, once per project. The core makes the session key, the human key signs a grant that names it, and the server starts ([ADR-0022](03-architecture/adr/ADR-0022-session-at-server-start.md)). The browser can never open a session.

- *What it covers:* what the signed policy lists, among them the approval of a task, of a plan and of a change, a decision on a blocker, and the pause and resumption of a plan, for the projects and plans it names, at most twelve hours and fifty signatures. (A pause or resumption is signed with the recording key, names the session and counts as one of them.) For routine changes (grade 1) the grant also names the plans: every plan on the local `main` that the policy allows and that has unfinished work. A plan that comes later needs a new session: stop the server and start it again.
- *How it ends:* by its time, its number of signatures, `factory session close`, or the stop of the server. Then nothing more is signed with it. An approval of a change it gave before its end still allows the merge until the time of the grant; the human takes it back by rejecting the change with the human key (RC-023). On Ctrl+C the watcher stops first, then the core closes the sessions and pauses the running plans with a record; `factory plan resume` and `factory plan run` go on from there.
- *Without a session* the page shows the same and can still start what needs no authority of the human: an intent, a run, a verification, the merge of an approved change, an approved plan, and the pause of a plan. For the rest it names the command for the terminal. A passed change waits for the human, no watcher runs, and GitHub is not asked for the page.

**What is remembered, and where.** The state of a plan and the next step of a run come from the records and the default branch alone: they are the same after a restart of the server, and whichever process ran the plan. The server remembers only its own jobs and processes, in memory, until it stops; the page shows them beside the state. A first reading checks every record; the commits that passed are kept on this machine, so that later readings check only new ones, and Git is asked about many commits at once. A command that signs checks every record itself.

**How a change reaches the page.** Every five seconds the server compares the branches of the local clone, the session, the notes on stops, its own jobs and plans, and the last look at GitHub. If something moved, it sends an event without content, and the page reads again. What was merged on GitHub counts once it is fetched: `factory plan run` does that itself, and in a session so does the watcher.

**Why something stopped.** The reason why `factory plan run` ended, or why a run could not go on without a blocker, is kept as a note in the state folder of this machine and shown with its next step. Where the gate shipped to the project knows the kind `stop`, it is also a signed record on the records branch ([ADR-0024](03-architecture/adr/ADR-0024-recorded-reason-of-a-stop.md)); with an older gate it stays on this machine only. No rule reads it.

**The public view.** `factory export --public FOLDER` writes a page that opens without a server, for a project whose confidentiality is `open` only. It holds the overview, the requirements with their chains and runs, the plans with their state, what waits, and the graph of the code. It leaves out every command and next step, the drafts, the proposals, the session, the jobs, what GitHub said, the notes on stops, and paths of this machine; it offers no control. A filter cuts commands and paths out of texts too, but the first protection is the level `open`, which the human sets.

## The boundaries

- **Trust.** The human key signs approvals, rejections, decisions and the grant of a session, and never leaves the human; a session key signs in its place only within the grant and the signed policy; the recording key signs what the factory observes. The agent has none of them, and cannot change the tests, the verification or the gate. Details: [system-architecture.md](03-architecture/system-architecture.md), section 3, and [rights-and-credentials.md](04-engineering-process/rights-and-credentials.md).
- **Roles hold nothing of the human.** A role is given only the inputs its catalog entry names and may write only the records it names; the core writes them with the recording key. A role run refuses an access that names a key of the human or the `gh` login, and the Reviewer and the Security Engineer never see the Implementer's trace, run record or work order. The General Manager writes only into its own folder in the state of the human, and its proposals carry commands the core prepared, never commands a model wrote.
- **Below the double line nothing signs.** The server answers on `127.0.0.1` only and reaches no function that signs, merges or calls GitHub. Its `POST` routes are a closed list: a question to the assistant (RC-009), the decision on a change (IR-028) and the operations of IR-035 ([ADR-0018](03-architecture/adr/ADR-0018-actions-from-the-browser.md), [ADR-0022](03-architecture/adr/ADR-0022-session-at-server-start.md)). Each click is taken only from the server's own page and handed to the core, which checks it again and signs or refuses.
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
| Sessions: a policy, a grant and a session key; the session at the start of the server | [ADR-0013](03-architecture/adr/ADR-0013-session-key.md), [ADR-0022](03-architecture/adr/ADR-0022-session-at-server-start.md) |
| What the browser may start | [ADR-0018](03-architecture/adr/ADR-0018-actions-from-the-browser.md) |
| How a plan ends, what a session carries on, the states of a plan, the next steps | [command-line.md](03-architecture/spec/command-line.md), sections 4.4 to 4.8 |
| Jobs, events and the public view in the contract | [contract.md](03-architecture/spec/command-center/contract.md) |
| Several projects: the registry and the portfolio | [portfolio.md](03-architecture/spec/portfolio.md) |
| From an intent to a draft, and why the drafting agent sees no run | [ADR-0016](03-architecture/adr/ADR-0016-intent-to-draft.md) |
| Plans, correction attempts and graded approvals | [ADR-0019](03-architecture/adr/ADR-0019-plans-and-graded-approvals.md) |
| The catalog of roles, the team of a plan, reviews | [ADR-0020](03-architecture/adr/ADR-0020-project-agent-teams.md) |
| The General Manager and its proposals | [ADR-0021](03-architecture/adr/ADR-0021-general-manager.md) |
| How the coding agent pushes its own branches | [ADR-0015](03-architecture/adr/ADR-0015-agent-push.md), [agent-push-setup.md](04-engineering-process/agent-push-setup.md) |
| The second frontend of the command center, React and TypeScript | [ADR-0017](03-architecture/adr/ADR-0017-frontend-technology.md) |
| Replacing the shipped files, and `factory ship`, one command for it that only the human starts | [ADR-0008](03-architecture/adr/ADR-0008-key-retirement-and-shipped-files.md), [ADR-0023](03-architecture/adr/ADR-0023-ship-command.md) |
| Which checkout may sign, and `factory init` | [ADR-0014](03-architecture/adr/ADR-0014-installed-package-trust.md), [factory-init.md](03-architecture/spec/factory-init.md) |
| The assistant and its key | [ADR-0012](03-architecture/adr/ADR-0012-assistant-access.md) |
| The first technology of the command center (proposed, never accepted; its point 5 superseded by ADR-0017) | [ADR-0010](03-architecture/adr/ADR-0010-command-center-technology.md) |
