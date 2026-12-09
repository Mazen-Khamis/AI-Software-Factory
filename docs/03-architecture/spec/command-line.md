# Specification: Command Line

Status: Draft 2, 29 Nov 2026, written by Claude (claude.ai), not yet reviewed by the human. Work package 12 of the plan of stage A. Works with the [record formats](record-formats.md), the [adapter contract](adapter-contract.md), [github-and-ci.md](github-and-ci.md) and the [model provider specification](model-provider.md).

Changes from Draft 1, after an external review: what "can be repeated" means (2); one life of a run for `run`, `resume` and `verify` (4.1); the JSON form and the channels of output, and no signature without a terminal (5); which checkout the guard checks (2); "Next:" may be an action outside the command line (5); CL-03 sharpened, CL-11 to CL-13 added (6).

## 1. What this covers

One command, `factory`, through which the human does everything stage A needs, without a graphical interface. It replaces the scripts under `tools/owner/` for daily work. It adds no new rule of the factory: every subcommand calls the core that exists, and every check of the core still applies.

Requirements: IR-020 (everything through the command line), FR-060 (one command starts a task), FR-120 (one command shows the chain), FR-146 (one command shows what waits for the human). It also takes up what the trials of packages 08 to 11 showed was missing: following a run again after an interruption, one view of everything open, fewer typed identifiers, and output a person reads at a glance.

## 2. Principles

1. **The core decides, the command line shows.** No subcommand checks less than the core; none writes a record the core would not write.
2. **Commands are safe to repeat.** Repeating an operation that was already done creates no second record, approval, dispatch or merge, and says so ("approval exists already"; `session open` twice gives one grant, `session close` twice one end record, RC-005). A new attempt needs a transition the human authorised (a decision `retry`, a new approval) and gets a new identity. A rejection of the change of a run is such a transition as well: after it, `run` starts a new attempt of the task (added on 29 Nov 2026, not reviewed). Reading commands show the state as it is now, which may have changed. A command that wrote nothing does not touch GitHub: `approve task`, `approve change`, `reject` and `decide` push the records branch only when the local branch is ahead of `origin`, so a repeat pushes only a record that an earlier call wrote and could not push (added on 29 Nov 2026, not reviewed).
3. **A refused or blocked command says why, and what to do next**, as the exact command to type.
4. **Nothing secret is ever printed**: no token, no key, no passphrase, no text of the model.
5. **The human key is used only by the subcommands that need it**, each shows what it signs before it asks for the passphrase, and none of them runs unless the package `factory` is loaded from a checkout of the factory that is a clean `main` (the guard of `tools/owner/common.py`, reused, not rewritten). The project repository is checked by the core as before (local `main` equals the remote, github-and-ci.md 8.5).
6. **Readable by people, readable by programs.** Tables, colour and progress in a terminal; plain text when the output is not a terminal; JSON on request.

## 3. Installation and configuration

- `factory` is a console script of the package (`[project.scripts]` in `pyproject.toml`), installed with the factory into the human's environment.
- New dependency: `rich`, pinned to one exact version in `pyproject.toml`. Nothing else.
- Configuration, none of it secret, from (first found wins): command options; environment variables `FACTORY_PROJECT`, `FACTORY_HUMAN_KEY`, `FACTORY_RECORDING_KEY`, `FACTORY_GH`; the file `%USERPROFILE%\.factory\config.toml` (paths only; proposed with RC-009, also the list `assistant_projects` of project identifiers, which names no path and nothing secret). The registry of projects, `%USERPROFILE%\.factory\projects.toml` (RC-012, FR-177), holds the paths of local clones and nothing else; `factory projects` keeps it, `factory portfolio` and `factory serve` without a project read it. The repository on GitHub is read from the remote `origin` of the project.
- Which project is used, first found wins: `--project`; `FACTORY_PROJECT`; the working directory, if it is a project of the factory, that is, a repository with a branch `factory-records`, local or on `origin`; the project of the file `config.toml`. The file therefore never moves a command that is typed inside one project to another one. If none of them names a project, it is the working directory, and the command says what it lacks (added on 29 Nov 2026, not reviewed).
- `factory-env.bat` stays for the integration tests; the command line does not need it.

## 4. Subcommands

The project is the current folder unless `--project` names another; section 3 gives the whole order (added on 29 Nov 2026, not reviewed). Identifiers may be shortened to their last six characters when exactly one record matches (`factory resume 003f81`).

| Subcommand | Key | What it does | Requirement |
| --- | --- | --- | --- |
| `factory doctor` | – | checks the environment and the project: git, gh, gitleaks and their versions, the factory checkout clean on `main`, both keys present (not read), whether `FACTORY_ASSISTANT_API_KEY` and `ANTHROPIC_API_KEY` are set (only "set" or "not set", the value is not read; a set `ANTHROPIC_API_KEY` is a warning, because Claude Code would bill the API with it), whether an ssh-agent holds keys (the number only, from `ssh-add -l`; a key held is a warning, ADR-0005; both warnings leave the exit code at 0, decided by the human on 5 Dec 2026), the project's rules of github-and-ci.md 8.3 and the shipped files, and whether the local `main` is the one of `origin` (8.5); one line per check (the three checks of the variables and the agent added on 5 Dec 2026, the line of 8.5 and, in the rule of 7.1, the binding of the checks to the app GitHub Actions and the count of required reviews added on 8 Dec 2026 with RC-010, not reviewed) | IR-020 |
| `factory init [--dry-run] [--agent NAME]` | – (the guard of ADR-0014 applies; `--dry-run` reads only and runs from any install) | sets up the clone of a repository on GitHub as a project (RC-010): a plan of every step, with what was observed, what is desired, the work needed, whether it is blocked or waiting, whose authority it needs (none, owner-confirm, owner-github) and a diagnosis; then every open step in order, each after a confirmation at the terminal, planning again after each: the missing files of the factory (`.factory/frame.yaml`, `.factory/allowed_signers` from the `.pub` files of the two keys, a policy template, the shipped files), the commit of exactly these files with `git commit -S` and the human key (`ssh-keygen` asks the passphrase; the factory reads no key), the push of `main`, or on a protected `main` the branch `owner/factory-init` and its pull request (ADR-0009; a shipped file reaches a protected `main` only by the exception of ADR-0008); the records branch, created with the recording key, pushed or fetched; and every item of github-and-ci.md 7 and 8 through the owner's `gh` login, the change shown in full before each confirmation. A file that exists is never replaced, a setting never lowered: what is stricter stays and what would have to be lowered is named and left to the owner; a change GitHub refuses makes the item BLOCKED; a change GitHub did not keep is reported after reading it back. The protection rule of `main` waits until the gate workflows are on `main` and have run once. The signing key of the account is the owner's. The project is the working directory or `--project`, never the configuration file. The result is READY (every item read back and the check of 8.3 passed), SETUP INCOMPLETE or BLOCKED (exit 1); a run stopped at any step is continued by the next. `--dry-run` shows the plan and changes nothing; an item GitHub does not answer is "unavailable" and blocks (added on 8 Dec 2026, not reviewed) | FR-175, FR-176, IR-029, SR-048 (RC-010) |
| `factory inbox` | – | everything that waits for the human, each with its reason and the command that resolves it: states to approve, changes with passed evidence and no approval, open blockers, changes approved and ready to merge, open runs | FR-146 |
| `factory status` | – | the table of runs of today's `owner.py status`, shorter by default, `--all` for every run | – |
| `factory chain REQ-…` | – | the chain of a requirement: requirement → tasks → approved states → work orders and runs → evidence → approval of the change → merge commit, each with the state or commit it refers to, as a tree | FR-120 |
| `factory overview` | – | the state of the project in one answer: requirements with their tasks and derived states, the latest runs with evidence and approval, what waits for the human, and a traffic light with its reason (section 4.2). Reads the local clone only and never calls GitHub (proposed with RC-003 Draft 5, added on 3 Dec 2026, not reviewed) | FR-147 (RC-005) |
| `factory portfolio` | – | every registered project in one answer, from the local clones only and without a call of GitHub: per project the traffic light with its rule, what waits with the command for each item, the open blockers, the session, the last result of `factory doctor` and of `factory init` with the time each stored it in the state of the human, and the last activity; across projects one inbox whose items name their project, the totals, and the newest records as events with their project. A registered folder that cannot be read is reported under `errors` while the others answer. `Next:` is the first item of the inbox across projects, in the order of `factory inbox`. (RC-012) | FR-178 |
| `factory workflow [TASK-…]` | – | the stages of the work on each task, from its requirement to its merge: per stage the state the core derived, the records it was derived from and, where the human can act, the command and the key it needs; every run of the task with what its records say (section 4.3). Reads the local clone only and never calls GitHub (proposed with RC-007, added on 4 Dec 2026, not reviewed) | FR-150 |
| `factory graph` | – | the graph of the code of the project, read from `graphify-out/graph.json` in the project folder: nodes, links with their provenance, the version of the tool and the commit a human recorded next to it. The file is written by Graphify (PyPI package `graphifyy`, tried with 0.9.125) with `--code-only`, which calls no model; the factory never runs that tool. A file of another schema version, or with a part that does not come from the code parser, is refused (proposed with RC-006, added on 4 Dec 2026, not reviewed) | FR-165 |
| `factory approve task TASK-…` | human | approves the states of a task (today `approve.py`); with `--again` it writes a new approval of the current states even if one exists (added on 29 Nov 2026, not reviewed) | FR-030 |
| `factory run TASK-…` | recording | writes the work order, starts the agent and follows the run to its evidence or blocker (today `run_task.py`); `--no-wait` returns after the start | FR-060 |
| `factory resume RUN-…` | recording | follows a run that was started and not followed to its end, to its evidence or blocker (new) | – |
| `factory verify RUN-…` | recording | follows the verification of a completed run to its evidence (today `verify_step.py`) | – |
| `factory approve change RUN-…` | human, or the session key | approves the change of a run with its evidence (today `approve_change.py`). While a session is open (a session key file lies in the state folder and a grant on the records branch names it), it signs with the session key, without the passphrase, after the core found the session valid: before `valid_until`, within its count, no end record, the policy at the head of the default branch signed and equal to the one of the grant and allowing the task, and passed evidence for exactly the head; otherwise it refuses and signs with nothing. The record then names the session and the policy. Without a session key file it works as before (RC-005 and ADR-0013, added on 5 Dec 2026, not reviewed). With `--session` it signs with the session key only: without an open session it is refused (`no_session`) and the human key is not asked for; no terminal is needed, because no passphrase is. This is what the command center sends after the human confirmed the dialog of a click (FR-174; added on 6 Dec 2026, not reviewed) | FR-033, FR-173, FR-174 (RC-005) |
| `factory reject RUN-… --reason "…"` | human, or the session key | rejects the change of a run (today `reject_change.py`). The reason is plain text, not empty and at most 500 characters, stored in the record as typed. With `--session` it signs with the session key only, under the same checks as `approve change --session` (the session valid, within its count, the policy of the default branch the one of the grant and allowing the task), and the rejection counts toward the count of the session; without an open session it is refused (`no_session`) with the command for the terminal, and the human key is not asked for. This is what the command center sends for a confirmed click on Reject (FR-174; O-8 as the human corrected it on 6 Dec 2026; added on 6 Dec 2026, not reviewed) | FR-034, FR-174 (RC-005) |
| `factory decide BLK-… retry\|… --note "…"` | human | decides a blocker, with the decisions the record formats allow (today `decide.py`) | FR-066 |
| `factory merge RUN-…` | recording | merges an approved change (today `merge.py`) | FR-032 |
| `factory merge owner owner/…` | – | merges an owner change (ADR-0009; today `merge_owner.py`) | – |
| `factory shipped --before … --factory …` | – | the check after replacing shipped files (ADR-0008) | – |
| `factory use` | – | use per access and model: reported tokens, estimated cost, runs with usage `not reported` counted as unknown | CR-009 |
| `factory serve` | – | serves the command center on `http://127.0.0.1:8787/` until Ctrl+C: a read-only workspace from `factory overview` and `factory chain` (navigation, Mission Control, an inspector that follows the selection, a bottom panel; FR-167, proposed with RC-007); `--mock` serves the fixtures of the contract instead of a project, `--port` names another port. An open screen follows the branches of the local clone within 5 seconds, through `GET /v0/events` (IR-026). It listens on 127.0.0.1 only, answers GET only, and never signs, never writes a record and never calls GitHub (proposed with RC-003 Draft 5, added on 3 Dec 2026, not reviewed) | IR-025, FR-164 (RC-005) |
| `factory export --public FOLDER` | – | writes a static, read-only snapshot of the command center into the folder: one page, its style, one script and the answers it shows, also as JSON files. It opens from the folder without a server and can be hosted anywhere. Only for a project whose confidentiality is `open`; any other is refused and nothing is written. The snapshot holds no folder of this machine, no key and no configuration; it shows no command and no next step (FR-166 as reworded with RC-007, added on 4 Dec 2026, not reviewed; before, a command was shown as text). The folder must be empty, new, or written by an export before (proposed with RC-006, added on 4 Dec 2026, not reviewed) | FR-166 |
| `factory session open` | human | opens a session: makes an ed25519 key pair without passphrase in the state folder of the factory (`<state folder>/session/key`), and writes its grant on the records branch, signed with the human key: the public session key, the hash of the signed policy `.factory/policy.yaml` at the head of the default branch, `valid_until` (the hours of the policy, at most four) and `max_approvals` (of the policy, at most ten). Refused without a policy, with a policy whose signature verifies for no human approver, or while the gate of the project does not name the role of a session; then no key is made. A second `open` while the session is valid writes nothing; one after the session ended deletes the old key and opens a new session (RC-005 and ADR-0013, added on 5 Dec 2026, not reviewed) | FR-172 (RC-005) |
| `factory session status` | – | whether a session is open, until when and how many approvals are left; after its end, why it ended. Never anything of the key. Reads the local clone only | FR-172 (RC-005) |
| `factory session close` | session key | writes the end record of the session, signed with the session key, and deletes the key files, also when the session has given all its decisions (the end record does not count toward the limit); after `valid_until` it deletes the key and writes nothing. A key file no grant names is deleted as well. A person at standard input is needed, as for every signing subcommand | FR-172 (RC-005) |
| `factory projects add FOLDER` | – | registers a local clone in the registry of your projects, `%USERPROFILE%\.factory\projects.toml` beside `config.toml`: the file holds paths and nothing else, `config.toml` keeps keys and settings. The folder is accepted if the local part of `factory doctor` accepts it (a Git repository with the branch `factory-records` and a frame that conforms at the head of the default branch), if no registered project has its identifier or its path, and if it is not the clone of the factory. Nothing of the clone is changed and nothing on GitHub is asked. Repeating it for a registered folder does nothing (`nothing_to_do`). (RC-012) | FR-177, SR-050 |
| `factory projects list` | – | every registered project with what its clone says now: identifier, folder, repository, confidentiality, and whether the clone can be read. A folder that cannot be read is listed with its reason; the others answer. | FR-177 |
| `factory projects remove ID\|FOLDER` | – | forgets a registered project, named by its identifier or its folder. Nothing on disk and nothing on GitHub is deleted: the clone, its state folder and its repository are as they were; if a session key of the project lies in its state folder, the output says so and names `factory session close`. | FR-177 |

### 4.1 The life of a run

| Phase | Entered by | Left when |
| --- | --- | --- |
| agent: pending, running | `run` (writes the work order and dispatches once) | the run has its run record, or a blocker |
| verification | the core, when the run completed with a package | evidence is written, or a blocker |
| ready for review | evidence `passed` | the human approves or rejects the change |
| needs a decision | a blocker | the human decides it |

`resume RUN-…` continues a run in whatever phase it is: it asks the core for the run's state, follows the agent if the run has no run record, then follows the verification if there is no evidence; it never dispatches again and never starts a second verification run (the core finds an existing dispatch by the run's name, adapter contract 4.4, and an existing verification run by its name, github-and-ci.md 4.3). `verify RUN-…` is `resume` limited to the verification phase, kept because the guide uses it. `run` waits by default; `--no-wait` returns after the dispatch with the command to `resume`.

`approve task TASK-… --again` is the human's explicit decision for another attempt of a task whose states did not change, for example another pass of the walking skeleton after a merge: it writes a new approval of the current states even if one exists, and shows what it signs like every subcommand with the human key. It is the "new approval" of principle 2: the next `run` starts a new attempt, because the newest approval of the current states is another one than the one the latest run started from. Without `--again` the command is as before and writes no second approval of unchanged states (added on 29 Nov 2026, not reviewed).

A rejected change ends the life of its run, and the task is free for a new attempt: `run TASK-…` then writes a new work order with a new run identifier, from the approval of the states that still holds. Without this rule a task would be stuck after a rejection, because a rejection leaves no blocker to decide `retry` on, and `approve task` writes no second approval of unchanged states (added on 29 Nov 2026, not reviewed).

`agent_trial.py` and `forge_evidence.py` stay test tools under `tools/owner/` and are not part of the command line. The other scripts of `tools/owner/` become thin wrappers that call the same functions, so that the guide and the integration tests keep working; they are removed after stage A.

### 4.2 The traffic light of `factory overview`

Proposed with RC-003 Draft 5 (FR-147), not reviewed. The light is computed by the core, in `views.light`, from what `factory inbox` lists and from what could not be read. The first rule that holds decides; the answer names the rule, the reason of the first item it found, and the records of all of them.

| Order | Rule | Light | Holds when |
| --- | --- | --- | --- |
| 1 | `blocker_open` | blocked | a blocker has no decision |
| 2 | `states_unreadable` | unknown | a requirement or a task on the default branch cannot be read or does not conform to its format |
| 3 | `decision_waiting` | attention | the states of a task are not approved, a change has passed evidence and no approval, or an approved change is not merged |
| 4 | `run_in_progress` | attention | a run has no run record yet, or its verification is not recorded |
| 5 | `nothing_waits` | ok | none of the above |

The field `exceptions` holds one entry per waiting item and per thing that could not be read, in the order of the rules, each with its rule, its light, its reason, its record and the command that resolves it; the light of the project is the first of them. In every reason a commit is cut to seven characters and a state to `sha256:` and twelve (WP-2 of RC-006, added on 4 Dec 2026).

`overview` is derived from the local records branch and the local clone, like `inbox` and `chain`; a clone that was not fetched shows an old picture. It leaves out what only GitHub knows and names it in the field `needs_github`: the number and the state of the pull request of a run, and the check runs `verify-trusted` and `approval-gate` as GitHub reports them. What is recorded of the verification is in the answer: each evidence record of a run with its result. `factory status` shows the rest. The field `runs` holds the latest ten runs; `run_counts` counts all of them, those in the phases agent and verification as open, and the merged ones. `repository` is read from the address of the remote `origin` and is null if that is no address on GitHub; `last_activity` is the newest record of the records branch.

Proposed with RC-007 (FR-149, added on 4 Dec 2026, not reviewed), three more fields, all counted from the local records. `summary` holds `decisions_waiting` (the waiting items other than open runs), `evidence` (the evidence records per result: passed, failed, not executable), `records` (the number of records per kind), `run_seconds` (how many run records have a start and an end, and the total, the shortest and the longest of their durations in seconds; null where no run has one) and `use`: the rows of `factory use`, the number of run records, the sum of their cost estimates and `runs_without_estimate`, the runs that reported no estimate; such a run is unknown, never zero, and the sum is an estimate of the agent's tool, not a bill. `latest_completed` is the latest run whose change is merged, with its passed evidence, the approval of the change, the merge commit and its cost estimate, or null if no change is merged. `activity` holds every record as an event, in the order of the records branch: its identifier, kind and time, the task and the run it belongs to, the stage of the work (requirement, task_and_tests, approval_of_states, agent_run, verification, change_approval, merge) and a few words; at most the latest 300, with `total` saying how many exist.

### 4.3 The stages of `factory workflow`

Proposed with RC-007 (FR-150, added on 4 Dec 2026, not reviewed). The work on a task has seven stages, in this order: `requirement`, `task_and_tests`, `approval_of_states`, `agent_run`, `verification`, `change_approval`, `merge`. `factory workflow` derives the state of each from the records and from the local clone, with the same rules as `inbox` and `chain`; no view derives a state of its own.

| State | When |
| --- | --- |
| `completed` | the records show the stage as done: the artifact is on the default branch; an approval covers the current states; the run record says `completed`; the latest evidence of the run says `passed`; an approval of the change exists; the change is merged |
| `active` | the factory works on it now: the run has no run record yet, or the run is completed and its verification is not recorded yet |
| `waiting` | the stage is not reached, or it waits for the human; in the second case it carries the command and the key |
| `blocked` | an open blocker of the latest run stops the stage; it carries the command that decides the blocker |
| `failed` | the run ended as `failed` or `interrupted` or was closed by a decision; the latest evidence says `failed` or `not executable`, or a blocker `verification_failed` exists; the change was rejected; or a blocker of the latest run was decided |
| `not yet supported` | reserved for a stage the core cannot derive; today it derives all seven |

The stages after the approval of the states follow the latest run of the task. Each stage names its records; the reason and the command of a stage that waits for the human are those of its item in `factory inbox`, and a stage whose task may be started carries `factory run TASK-…`. `key` is `human` for an approval or a decision and `recording` for a start, a resume or a merge. Beside the stages, `blockers` lists every blocker of the task with its stage and its decision, and `runs` lists every run with its adapter, agent and models as recorded, start, end and duration, the reason of its end, its limits, the tokens and the cost estimate if the run reported them (null if not, never zero), and its trace: its records as events (section 4.2, `activity`). `agents` lists the agents the records name and no others: the coding agent of each run record, by name and version, with its runs, the models as recorded, its outcomes and the time it worked; and the verification of each evidence record, by the file of its definition, with its evidence records and their results. A run without a run record has no recorded agent and counts for none.

## 5. Behaviour

**Exit codes**, the same for every subcommand:

| Code | Meaning |
| --- | --- |
| 0 | done, or nothing to do because it was done before |
| 1 | refused or blocked by a rule of the factory; the output names the rule and the next command |
| 2 | wrong use: unknown subcommand, missing argument, an identifier that matches no record or more than one |
| 3 | environment: a tool missing, the checkout not clean, a key file missing, the project not set up |
| 4 | platform: GitHub did not answer, or answered in a form the core does not read |
| 130 | interrupted by the human (Ctrl+C) |

**Interrupted.** Ctrl+C never leaves a half-written record: the core writes each record in one commit. After an interruption the command says what exists and prints the command that continues, for example `factory resume RUN-20261129T082811Z-bba8f9`.

**Waiting.** `run`, `resume` and `verify` show one line that changes in place: the run identifier, the phase (pending, running, collecting, verifying), the time since the start and the time limit of the task, and a spinner. Every change of phase is written as a line of its own, so that the history stays readable afterwards.

**Next step.** Every command ends with one line "Next:": the command the human most likely types next, or, where no command helps, the action in words (for example "set FACTORY_CREDENTIAL_ID of the project" or "renew the token of the project, model-provider.md section 3"), or "Nothing waits for you." Where the factory refuses, "Next:" names what lifts the refusal.

**Before a signature.** Each subcommand with the human key prints what it signs (states with their hashes, or the change with its head commit and evidence), then asks for the passphrase through `ssh-keygen` as today. There is no option that signs without showing, and a subcommand with the human key refuses with exit 3 when standard input is not a terminal, also with `--json`.

**The project.** Every output names the project in its first line, with where it came from: `project: <folder> (<--project | FACTORY_PROJECT | the working directory | the configuration file …>)`. With `--json` it is the field `project` of `data`, with `folder` and `source` (added on 29 Nov 2026, not reviewed).

**Local cache** (proposed with RC-006, FR-148, added on 4 Dec 2026, not reviewed). The reading subcommands (`inbox`, `status`, `chain`, `overview`, `workflow`, `use`, `serve`) keep two things in the state folder of the user, next to the last checked head of the records branch, outside the repository: `passed-checks.json`, the commits of the records branch whose check passed, valid only for the allowed signers and approvers they were checked against; and `overview.json` and `workflow.json`, the last answers of `overview` and `workflow`, valid only for the commits of the default branch, of the records branch and of `origin/main`, the configuration of the clone and the code of the factory it was derived with. Both may be deleted at any time; a missing or broken file is an empty cache. A failed check is never kept, the checks of the history as a whole (one parent, rising times, identifiers used once, no set-back) are made every time, and a subcommand that uses a key checks every record itself. Within one call, what was read at a commit is read once. The files of the state folder, the last checked head among them, are read and written by one thread of a process at a time, and a read or a move that Windows refuses for a moment is tried five times. A last checked head that still cannot be stored is not an invalid records branch: a reading subcommand answers and writes one line that starts with `Warning:` (with `--json` on standard error), and the head stored before stays the reference point; a subcommand that writes a record is refused with `write_refused` and writes nothing (ADR-0006, point 4; added on 4 Dec 2026, not reviewed). Limit: the cache is a file of the same user; a program of that user that can write it can also replace the factory itself, and the checks that count for a merge run on GitHub without it.

**Output.** In a terminal: tables with a frame, colour for outcomes (green completed and passed, yellow open and waiting, red failed and refused), short identifiers. When the output is not a terminal, or `NO_COLOR` is set, or with `--plain`: the same content without colour, frames or spinner. With `--json`: standard output holds exactly one JSON object; progress and hints go to standard error. The object always has this form, and `data` has one schema per subcommand under `schemas/cli/`:

```json
{"schema": "factory/cli/1", "command": "inbox", "outcome": "done", "data": {}, "next": null, "error": null}
```

`outcome` is one of `done`, `nothing_to_do`, `refused`, `usage`, `environment`, `platform`, `interrupted`, matching the exit codes; `error`, when set, is `{"code": "...", "text": "..."}` with a stable code; `next` is `{"command": "..."}` or `{"action": "..."}`. Identifiers are always in full.

## 6. Tests

| No. | Test | Requirement |
| --- | --- | --- |
| CL-01 | The run-through of the walking skeleton with the test adapter, through `factory` only: approve task, run, approve change, merge; then `chain` shows requirement, acceptance test and evidence, each with its state | IR-020, FR-060, FR-120 |
| CL-02 | After a failed verification `inbox` lists the blocker with its reason from its record; after a passed one it lists the change waiting for approval | FR-146 |
| CL-03 | Every writing subcommand run twice on the same state: the second writes no record, dispatches nothing and merges nothing, and exits 0 with "exists already" or "nothing to do"; `run` twice on the same task while its run is open starts no second agent | FR-066 |
| CL-04 | Each exit code of section 5 is produced by at least one case | – |
| CL-05 | `run` interrupted while the run is open; `resume` follows it to its run record; no record is written twice | – |
| CL-06 | A subcommand with a key, started from a checkout on a work branch or with uncommitted changes, stops with exit 3 before it reads a record | – |
| CL-07 | Every subcommand with the human key prints what it signs before the passphrase is asked | FR-030, FR-033 |
| CL-08 | `--json` of every reading subcommand validates against its schema; `--plain` and a pipe give no colour codes | – |
| CL-09 | No output of any subcommand contains a token prefix, a private key header or the text of a model result (recorded results with such text as input) | SR-001 |
| CL-11 | `run` interrupted right after the dispatch, before any answer: `resume` finds the dispatched run and starts no second agent | – |
| CL-12 | With `--json`, standard output is one valid object in every case; a subcommand with the human key and no terminal on standard input signs nothing and exits 3 | – |
| CL-13 | `resume` of a run whose verification is running follows it to its evidence without a second verification run | – |
| CL-10 | A shortened identifier that matches two records is refused with exit 2 and lists both | – |

All tests run against the test adapter and the fake platform; none calls a model. Against GitHub, the human repeats CL-01 and CL-02 once on `factory-stage-a-agent` with the agent and records it in the verification record of the package.

## 7. Out

- The dashboard (stage C).
- A full-screen terminal interface (for example Textual); the output of section 5 is the step before it.
- Codex as a second agent (after stage A, ADR-0007).
