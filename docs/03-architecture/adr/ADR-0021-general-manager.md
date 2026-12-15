# ADR-0021: The General Manager: a Role Above All Projects That Reads the Portfolio and Proposes (Step B.4)

Status: accepted, 15 Dec 2026, Mazen Khamis; in force with RC-017, approved 15 Dec 2026. Written by a coding agent from the owner's brief of 14 Dec 2026 for the owner's decision; the four open points were decided by the owner on 15 Dec 2026, each as the record recommended. Step B.4 was built on it as a proposal (pull requests #110 to #112 of 15 Dec 2026); it changes no shipped file, and it runs for the owner once `[roles.general-manager]` is set in the owner's configuration. Belongs to the change record RC-017 in [changes.md](../../02-requirements/changes.md). Builds on [ADR-0020](ADR-0020-project-agent-teams.md) (the framework of roles, accepted 15 Dec 2026), on the portfolio of step B.1 ([portfolio.md](../spec/portfolio.md), FR-177, FR-178) and on [ADR-0014](ADR-0014-installed-package-trust.md) (the guard: every key use only from code the guard accepts).

## Requirements served

FR-177 and FR-178 (the registry and the portfolio of every registered project, read from the local clones without GitHub), FR-147 (management by exception: what needs the human first), FR-029 (routine decisions logged, the human decides the rest), SR-006 (the means of approval stays out of every automatic step), SR-050 (the registry holds paths only; a session belongs to one project), SR-008 (limits on time, turns and cost), the proposed SR-053 of RC-016 (a role holds no key). Proposed with RC-017: FR-188, FR-189, SR-054, IR-034.

## Context

| What holds today (B.5) | Where | What B.4 asks |
| --- | --- | --- |
| The portfolio answers, for every registered project, the traffic light, what waits with the command for each item, the blockers, the session, the last results of `doctor` and `init` and the activity; the inbox of the portfolio lists what waits across projects | FR-178, `factory portfolio`, `cli/portfolio.py` | one reader of all of it that proposes what the human should do first, with the reason |
| The catalog of roles has the General Manager as an entry of the stage `portfolio` that refuses to run: "never for a plan: it runs above all projects" | ADR-0020, `roles.py` | the General Manager as a role run of the framework: named inputs, records of its own, a model access of its own, a cost limit |
| A role run belongs to a plan and a task, and its records are written by the core with the recording key to the records branch of that project | ADR-0020, point 3; `role_runs.py` | a role run that belongs to no project, whose records belong to the human's state |
| Everything the human does is a command of `factory` with a key present at the terminal; the command center prepares commands as text and starts nothing | IR-028, ADR-0018 | proposals that name the command the human would run; the General Manager runs none |
| The vision: the factory proposes and the human decides; management by exception | vision, sections 3 and 7; FR-147 | the same, above all projects |

## The brief of the owner, 14 Dec 2026

A General Manager that reads the portfolio of every registered project (portfolio, plans, blockers, costs, evidence, reviews, the age of what waits) and proposes; it decides nothing, signs nothing, starts nothing, never sees a key, never writes an approval, a decision or an intent. Its output: proposals as records of their own, each with reason, links to the evidence and the command the owner would run. When it runs: on demand and on a schedule the owner sets; its model access of its own; its cost limit per run.

## Options considered

### A. Where the General Manager runs

| | A1. On the owner's machine, in the core's process (`factory gm run`), on demand and from the owner's task scheduler | A2. A workflow of GitHub Actions on a schedule | A3. Inside `factory serve`, on a timer |
| --- | --- | --- | --- |
| What it reads | the registry and the local clones, as `factory portfolio` does (FR-178); nothing of GitHub | nothing: GitHub holds no registry and no clone of the owner's projects; every project's records would have to be fetched with a credential of the workflow | the same as A1 |
| The credential | one `[roles.general-manager]` access in the owner's configuration, never the owner's own key | a secret of the factory repository, visible to every workflow run | as A1, but held by a long-running process |
| The schedule | the owner's: Windows Task Scheduler (or `cron`) runs the one command the owner copies from `factory gm run --schedule`; the factory ships no scheduler | GitHub's `schedule:`; a workflow file, which an agent may not change (AGENTS.md, rule 5) | the server's; it would run while the browser is open and nothing else |
| Fit with the vision | the human's machine proposes, the human decides there | a cloud process reads every project of the owner | the command center starts something (against IR-028) |

### B. What the model may do

| | B1. The model ranks and explains facts the core found; the core prepares every command | B2. The model reads the portfolio as text and writes proposals freely, commands included | B3. No model: rules only |
| --- | --- | --- | --- |
| Commands | only those the core prepared from the portfolio (the `command` of an inbox item, `plan resume`, `doctor`, …); the model picks by identifier | written by the model; the human would copy a command an agent made up | prepared by the core |
| Reasons | the model's words, bounded, beside the fact of the core | the model's words | templates |
| Safety | the model can leave a fact out or rank it low, nothing else | a wrong or malicious command as text to copy | nothing to misjudge, nothing to explain |
| Value | an explanation across projects, which rules do not give | the same, at that risk | a sorted inbox, which the portfolio already is |

### C. Where the proposals live

| | C1. In the human's state folder, `%USERPROFILE%\.factory\general-manager\`, as files with the form of records, unsigned | C2. On the records branch of the project each proposal is about, signed with the recording key | C3. On a records branch of the factory repository |
| --- | --- | --- | --- |
| What a proposal is | advice to the human, across projects; nothing checks it, no gate reads it | one more record kind in every project's audit trail | a shared store the owner's machine would push |
| A key | none: the General Manager and the command that writes its files hold none | the recording key of each project, for records that decide nothing | a credential for the factory repository |
| Proposals about the portfolio itself | possible (two projects wait for the same key, a project is unreadable) | impossible: a record belongs to one project | possible |
| Deletion | safe to delete, like every file of the state folder (FR-148) | permanent | permanent |

## Decision

1. **The General Manager is a role of the framework of ADR-0020** (`general-manager`, stage `portfolio`, `built` with B.4): purpose "proposals across projects", reads `portfolio` and `records`, writes `proposal`, never sees any key, any credential or the intent of the human. It is never selected for a plan. Its run is a role run with inputs named by kind and reference, the model requested and reported, the identifier of its access, the records it wrote, its usage and how it ended; the record lies beside its proposals (point 4), because it belongs to no project.

2. **It runs on the owner's machine, in the core's process** (A1): `factory gm run` reads the portfolio as `factory portfolio` does (FR-178: the local clones only, no GitHub) and, for every readable project, the plans with their budgets and reviews, the blockers, the evidence and the age of every item that waits. It runs on demand, and on a schedule the owner sets in the owner's own task scheduler with the command `factory gm run --schedule` prints (one line for the Windows Task Scheduler, one for `cron`); the factory ships no scheduler and no workflow. Justification: the portfolio exists only on the owner's machine (the registry of FR-177 holds local paths), a workflow of GitHub Actions would need a copy of every project's records and a credential of its own in the cloud, and a run inside `factory serve` would make the command center start something (IR-028).

3. **The core finds the facts and prepares every command; the model ranks and explains** (B1). The core builds the candidates from the portfolio: every item that waits for the human with its age and the command the inbox already prepared, every open blocker with its age, every plan over its budget or paused, every change with `changes_requested` whose attempts are used, every project whose `doctor` failed or whose clone cannot be read, every session that is open and idle. Each candidate has an identifier, a fact in one sentence, the links to the records and artifacts it comes from, and the command the human would run (the inbox's command, `plan resume`, `doctor`, `projects list`, or none when only reading helps). The model receives the candidates and the portfolio's totals as text and answers with an order, a reason of at most three sentences per candidate, and the candidates it leaves out with one line why; it may not add a candidate, change a command or name a record the candidates do not name, and the core refuses an answer that does. The test adapter of the General Manager ranks by age and takes the fact as the reason; it needs no model and no network.

4. **Proposals are records of their own, in the human's state** (C1): `%USERPROFILE%\.factory\general-manager\proposals\PRP-<time>-<6 hex>.yaml`, schema `factory/proposal/1`, with `run` (the role run), `project`, `kind` (what waits: `approval`, `decision`, `blocker`, `budget`, `review`, `setup`, `session`, `portfolio`; no kind is named after an action, as the hard limit of the command center contract asks), `rank`, `fact`, `reason`, `evidence` (links: kind, reference, project), `command` (text or null), `created` and `state` (`open` or `dismissed`, with when). The role run lies beside them (`runs/GMR-<time>-<6 hex>.yaml`, the form of `factory/role-run/1` without plan and task), and every file passes its schema. They are not signed: a proposal is advice, it is checked by no gate, it is read by no project, and the General Manager holds no key; the files are safe to delete like everything in the state folder (FR-148). A proposal that is acted on leaves its trace where the action does: the command the human runs writes the signed records as always.

5. **Nothing of the General Manager decides, signs, starts, merges or writes into a project**, whatever its answer says: its only writes are the files of point 4 under the folder of point 4; `factory gm run` holds no key (it is a reading command of the guard, like `portfolio`), and the role adapter returns data, never a signature or a command. `factory gm proposals` lists them, ranked, with the prepared command as text; `factory gm dismiss PRP-…` sets `state: dismissed` in the file and nothing else. The command center shows the proposals read-only and prepares the dismissal as a command (IR-028 allows no new write).

6. **Model access and limits.** `[roles.general-manager]` in `config.toml` with `model`, `provider`, `credential` as for every role (ADR-0020, point 5), plus `limit`: `input_tokens` (default 60 000) and `output_tokens` (default 4 000) per run, and `cost_usd` (default 1.00) compared with the cost the provider reports. The core cuts the candidates to the input limit (the oldest items first, the rest named as left out), asks for at most the output limit, records the reported usage, and marks the run `over_limit` when the reported cost exceeds the limit; the next run then refuses until the owner raises the limit or dismisses the run's proposals. A credential that names the owner's own keys is refused, as for every role (SR-053).

7. **What is never automated**, each with one test in step B.4: (1) the General Manager signs nothing: `gm run` holds no key, and no file it writes carries a signature; (2) it starts nothing: no run, no verification, no session, no `plan run`, no `gh` call; (3) it approves and merges nothing: no approval, rejection, decision, grant, plan control, work order or intent comes from it, and the guard refuses `gm run` a key; (4) it writes nothing outside its folder: no project clone, no records branch, no registry, no configuration changes; (5) the commands of its proposals are the core's: an answer that names a command, a record or a project the candidates do not name is refused and the run ends `refused`; (6) it never sees a key: the candidates are scanned for the forms of a secret before they are sent, and the configuration's `credential` is a name; (7) its cost is bounded per run and recorded.

## What it means

| For | Change |
| --- | --- |
| Records | `factory/proposal/1` (new); the role run of the General Manager in the form of `factory/role-run/1` with `plan: null`, `task: null`; both in the human's state folder, unsigned |
| The core | `factory.general_manager` (candidates from the portfolio, the request, the check of the answer, the files), `gm run`, `gm proposals`, `gm dismiss` in `commands.py`; the role adapters gain `propose` for the General Manager (test and provider adapters) |
| The command line | `factory gm run [--schedule]`, `factory gm proposals [--json]`, `factory gm dismiss PRP-…`; no signing command |
| The configuration | `[roles.general-manager]` with `model`, `provider`, `credential`, `limit` |
| The command center | read-only: the proposals ranked on the Factory overview, each with reason, links and the prepared command; dismissal prepared as a command |
| The registry, the projects, the gate | unchanged; no shipped file changes |

## Remaining risks

- **A model reads the portfolio of every project.** The candidates name tasks, runs, reasons and commands of every registered project; the provider of the General Manager sees them. Mitigation: a project whose frame forbids the provider is left out of the candidates with one line that says so; the owner chooses the provider.
- **Stale advice.** A proposal describes the portfolio at its run; the human may have acted since. Mitigation: every proposal names its run and time, `gm proposals` marks a proposal whose command's item no longer waits as `done` when it lists, and the command center shows the time.
- **The scheduler is the owner's.** A missed run proposes nothing; nothing of the factory notices. Mitigation: `gm proposals` shows when the last run was.
- **Cost without benefit.** A run with an empty portfolio costs a request. Mitigation: no candidates, no request: the run is recorded with `outcome: nothing_to_propose`.

## Acceptance tests

Unit tests with temporary repositories and registries, the test adapter and the fake of GitHub; one demonstration of the human (the report).

| No. | What | Expected |
| --- | --- | --- |
| AT-1 | two registered projects, one with a change that waits for approval since two days, one with an open blocker | `gm run` writes one role run and two proposals, the older first, each with fact, reason, the links and the command of the inbox; `gm proposals` lists them ranked |
| AT-2 | an answer of the model that names a command, a record or a project the candidates do not name | the run ends `refused`, no proposal is written, the reason is in the role run |
| AT-3 | a run over its cost limit | the run is marked `over_limit`; the next `gm run` refuses and says what to raise |
| AT-4 | an empty portfolio, or one whose projects cannot be read | no request; the run says `nothing_to_propose` or names the unreadable project as a proposal of the kind `portfolio` |
| AT-5 | `gm run` with a human key, a recording key or a session key present | the guard gives it none; the records of every project are unchanged after the run |
| AT-6 | the files the General Manager wrote | every file passes its schema; none carries a signature; nothing outside its folder changed |
| AT-7 | `gm dismiss PRP-…` | `state: dismissed` with the time; nothing else changes; `gm proposals` hides it unless asked |
| AT-8 | `[roles.general-manager]` with a credential that names the owner's keys, or without a model | refused before any request |
| AT-9 | the command center | the proposals ranked, read-only, with reason, links and the prepared command, in both frontends; dismissal prepared as a command |

## Decided by the owner, 15 Dec 2026

The four points that were open for the human; the owner took the recommendation of this record on each.

1. **The schedule**: once a day in the morning, from the owner's task scheduler, with the line `factory gm run --schedule` prints.
2. **No proposals about the factory repository itself** (open pull requests of the agent, the age of a draft): the General Manager reads registered projects, and the factory is not one.
3. **A dismissed proposal stays dismissed** when the next run finds the same fact, for the same item and the same record; a new record is a new proposal. Decided, not yet built: a follow-up package builds it.
4. **The General Manager may read the cost of the role runs of every plan** (`used.cost_usd`) and propose a budget change, as a proposal of the kind `budget` with the command `approve plan` of the raised plan; it still signs nothing. Decided, not yet built: a follow-up package builds it.

## Accepted by

Mazen Khamis, 15 Dec 2026
