# ADR-0020: Project Agent Teams: a Catalog of Roles, Chosen by Rules, Working Through Records (Step B.5)

Status: accepted, 15 Dec 2026, Mazen Khamis; in force with RC-016, approved 15 Dec 2026. Written by a coding agent from the owner's six decisions of 14 Dec 2026 for the owner's decision; the six open points were decided by the owner on 15 Dec 2026, each as the record recommended. Step B.5 was built on it as a proposal (pull requests #97 and #106 to #109 of 14 Dec 2026); nothing of it reaches a project before the owner ships the changed gate file (ADR-0008). Belongs to the change record RC-016 in [changes.md](../../02-requirements/changes.md). Builds on [ADR-0016](ADR-0016-intent-to-draft.md) (the drafting agent, independence I1 to I3), [ADR-0019](ADR-0019-plans-and-graded-approvals.md) (plans, correction attempts, grade 1) and [ADR-0013](ADR-0013-session-key.md) (the session key). Follows the [architecture principles](../principles.md). The General Manager of step B.4 is one more role of this framework, above all projects ([ADR-0021](ADR-0021-general-manager.md), accepted 15 Dec 2026).

## Requirements served

FR-029 (routine decisions within an approved plan are the factory's alone and logged), FR-041 and FR-042 (the roles of the plan), FR-181 to FR-184 (plans, attempts, grades, several agents), SR-051 (no agent checks its own work; the one who writes the tests never sees the code), SR-052 (the gate's conditions for grade 1), SR-006 (the means of approval stays out of every automatic step), SR-008 (limits of every run), CR-005 (AI use is recorded), vision sections 3 (R1 to R5), 9 (roles and handovers) and 11 (the roles of the MVP), N6 (no freely configurable teams, no agents that converse). The rows this record would add or reword are proposed in RC-016, not here.

## Context

| What holds today (B.3) | Where | What B.5 asks |
| --- | --- | --- |
| Two agents exist: the drafting agent of B.2 (one job, in which the Analyst, the Planner and the Test Designer of the vision act as one: questions, requirement, task, tests, plan) and the coding agent (the Implementer); the Verifier is CI | ADR-0016, FR-179, FR-180, IR-031; ADR-0003, the adapters | a full team of roles (decision 1 of the owner), the Verifier staying CI and no agent |
| What the drafting agent and the coding agent may see is fixed by their jobs: the drafting job reads two commits and never a diff, trace or run; the coding agent reads its checkout and its work order | SR-051, I1 to I3; `draft_job.py`, `agent_job.py` | the same for every role: named inputs, named outputs, and who never sees whose work |
| A plan is approved once, run by `plan run`, merged by the core at grade 1 inside a session; a failed verification starts a correction attempt within `attempts.max` on the same branch | ADR-0019, FR-182, FR-183 | a Reviewer and a Security Engineer before any merge of a plan task, able to make a change grade 2 or to start a correction attempt, never to approve |
| The budget of a plan counts the runs of the coding agent | `plan.used_budget` | every role run counts (decision 6) |
| Model access: the coding agent's credential is the repository variable `FACTORY_CREDENTIAL_ID` on GitHub; the drafting agent uses the same; the owner's own keys are never used by an agent | model-provider.md, rights-and-credentials.md | every role with a model access of its own; the Reviewer with a different model from the Implementer of the same task (decision 5) |
| The vision: the roles and their order are given by the factory (R1), roles hand over through artifacts (R2), no team the human configures and no agents that converse (N6) | vision, sections 3 and 16 | the factory picks the roles of each plan by fixed rules; roles never talk to each other (decisions 2 and 3) |

## The owner's decisions of 14 Dec 2026

1. **A full software team, not a minimal one**: Analyst, Architect, Planner, UX/UI Designer, Test Designer, Implementer (specialised by paths: backend, frontend, data), Reviewer, Security Engineer, DevOps/Release, Performance Engineer, Accessibility Reviewer, Technical Writer; the Verifier stays CI and no agent; the General Manager (B.4) fits the same framework.
2. **Dynamic, within R1**: the factory picks the roles of each plan by fixed rules from the plan (paths touched, kinds of change, dependencies, UI, authentication or input handling, stated performance goals). The plan summary shows the chosen roles and why; the owner signs them with the plan. The owner never configures a team.
3. **Within N6**: roles never talk to each other. Each role reads named records and artifacts and writes records of its own; they work together only through records.
4. **No role approves, signs, starts or merges anything.** The Reviewer and the Security Engineer may block grade 1: a finding of the kind "changes requested" makes the change grade 2 or, within `attempts.max`, starts a correction attempt that carries the findings; it never approves.
5. **The Reviewer uses a different model from the Implementer** of the same task (configurable per role in the factory's settings, defaulting to a different provider); every role has a model access of its own, never the owner's.
6. **Every role run counts toward the plan's budget.**

## Options considered

### A. Where a role runs

| | A1. In the core's process, one request to the model's provider | A2. A job of GitHub Actions per role run, as the coding agent and the drafting agent | A3. Inside the coding agent's job, as a second turn |
| --- | --- | --- | --- |
| What it is | the core builds the inputs of the role from the records it holds, sends one request with the role's own credential, parses one answer, writes the records | a shipped workflow `factory-role.yml`, a checkout, a job script, an artifact the core collects | the Implementer's job reviews its own change |
| What the role can see | exactly what the core hands it: text of records and diffs, no file system, no tools | a checkout at a commit; the job script cuts what it may read | everything the Implementer saw |
| Who holds the credential | the owner's machine, in the human's configuration, one credential per role (never the owner's own) | a repository variable and a secret per role on GitHub | the Implementer's |
| Cost and time | seconds; no runner; the usage the provider reports | a runner per run; minutes of setup | nothing extra |
| Independence (R4, R5, SR-051) | by the inputs: the core lists them in the role run record, and nothing else reaches the model | by the job: the same scheme as the drafting job | none: SR-051 forbids it |
| Shipped files | none | one workflow and one script per project, under ADR-0008 | none |

### B. How a blocking finding acts

| | B1. Grade 2 only: the change waits for the human with the findings | B2. A correction attempt within `attempts.max`, then grade 2 | B3. A rejection record signed by the role |
| --- | --- | --- | --- |
| Who acts | the human reads the findings and decides | the Implementer corrects on the same branch, as after a failed verification (FR-182); the human reads only what the attempts did not resolve | a record of the kind the human writes |
| Cost | one human decision per finding | one more run per round, bounded by `attempts.max` and the budget | none |
| Fit with decision 4 | yes | yes, "or, within attempts.max, starts a correction attempt that carries the findings" | no: a role signs nothing |

### C. The model of a role

| | C1. Configured per role in the human's settings, with shipped defaults | C2. Named in the plan by the drafting agent | C3. One model for every role |
| --- | --- | --- | --- |
| Who decides | the owner once, in `config.toml`; the factory's defaults where the owner says nothing | the agent | nobody |
| Different model for the Reviewer | the default of the Reviewer is another provider than the Implementer's; the core refuses a review whose model equals the model the Implementer reported for that task | not enforceable | impossible |
| Fit with decision 5 | yes | no | no |

## Decision

1. **The catalog is data of the factory** (decision 1): one module `factory.roles` holds every role with its purpose, what it reads, what it writes, who may never see whose work, and the rule that selects it. The roles, in the order they work a plan:

   | Role | Purpose | Reads | Writes | Never sees |
   | --- | --- | --- | --- | --- |
   | Analyst | from the intent and the answers: the requirement with verifiable criteria | the intent folder, the default branch at one commit | the requirement on the draft branch | any task branch, diff, trace, run, evidence |
   | Architect | components, interfaces and the decision briefs a plan needs | the intent, the requirement, the default branch | a decision brief in the draft folder | diffs, traces, runs |
   | Planner | the tasks of the plan, their order, allowed paths and test obligations | the requirement, the architecture, the default branch | the plan and the tasks on the draft branch | diffs, traces, runs |
   | UX/UI Designer | the screens, states and words of a change of the user interface | the requirement, the tasks, the files of the interface at one commit | a design note in the draft folder | diffs, traces, runs |
   | Test Designer | the acceptance tests before the implementation | the requirement, the tasks | the acceptance tests on the draft branch | any code of the implementation, any task branch (SR-051) |
   | Implementer (backend, frontend, data) | the change of one task on its branch | its checkout, its work order; the findings of the reviewing roles in a correction attempt | the package the core commits | the acceptance tests with effect (SR-020), the records branch |
   | Reviewer | correctness, clarity and fit of one change with its task | the task, the acceptance tests, the diff from the base to the head, the evidence of the head | a review record: findings and a verdict | the Implementer's trace, run record, usage, instruction and work order; the policy; any key |
   | Security Engineer | secrets, injection, authentication, input handling, network, dependencies of one change | as the Reviewer, plus the dependency files of the head | a review record | as the Reviewer |
   | DevOps/Release | the build, the workflows, the versioning of a release change | the tasks, the diff, the files under `.github/` and the build files at the head | a review record | as the Reviewer |
   | Performance Engineer | whether a stated performance goal is met and measured | the requirement, the diff, the evidence, the result file | a review record | as the Reviewer |
   | Accessibility Reviewer | the accessibility of a change of the user interface | the tasks, the diff of the interface files, the evidence | a review record | as the Reviewer |
   | Technical Writer | the documentation of a change | the requirement, the tasks, the diff of the documentation | a review record, or a documentation patch in a correction attempt (later) | traces, runs |
   | Verifier | the acceptance tests in an independent run | — | the evidence | — (CI, no agent: `verify-trusted` as since stage A) |
   | General Manager (B.4) | proposals across projects | the portfolio and the records of every registered project | proposal records | any key, any credential, the intent of the human |

   The Analyst, the Planner and the Test Designer act today as the one drafting job of ADR-0016 and stay so in B.5: the catalog names them with the inputs that job gives them. The Implementer is the coding agent of ADR-0003. B.5 builds the framework, the Reviewer and the Security Engineer; the other reviewing roles are entries of the catalog with their rules and scopes, selected and shown, and refuse to run until they are built (the report of the step lists them).

2. **The team of a plan is chosen by fixed rules from the plan and signed with it** (decision 2; A1 of ADR-0019). When the core commits a drafted plan to the draft branch (where it derives the budget today) it derives `team`: one entry per role with the rule that selected it, in words. The rules of `factory.roles.select`, each decided from the tasks' allowed paths, acceptance tests and texts and from the plan's goal, nothing else:

   | Role | Selected when |
   | --- | --- |
   | Analyst, Planner, Test Designer | always: they drafted the plan |
   | Implementer | always; specialised per task: `frontend` if the allowed paths of the task hold interface files (`static/`, `frontend/`, `ui/`, `templates/`, `.html`, `.css`, `.js`, `.ts`, `.tsx`, `.vue`), `data` if they hold `data/`, `migrations/`, `.sql`, or the task speaks of a schema, a database or a migration, else `backend` |
   | Reviewer | always: every change of a plan task is reviewed before any merge |
   | Security Engineer | a task or its paths speak of authentication, a password, a session, a token, a secret, a credential, a permission, the network, HTTP, a request, a socket, an upload, parsing or validating input, a dependency, or a dependency file lies within the allowed paths |
   | Architect | the plan has three or more tasks, or a task adds a module, a component or an interface, or speaks of the architecture |
   | UX/UI Designer, Accessibility Reviewer | a task's allowed paths hold interface files, or a task speaks of a screen, a page, a form, a button or the user interface |
   | DevOps/Release | the allowed paths hold `.github/`, a `Dockerfile`, a build or packaging file, or a task speaks of a release, a deployment, a version or CI |
   | Performance Engineer | a task states a performance goal: a time, a size or a throughput it must meet, or speaks of performance, latency, memory or speed |
   | Technical Writer | the allowed paths hold `docs/` or a README, or a task speaks of documentation |

   `approve plan` prints the team with its reasons in the summary before the signature, and refuses a plan whose `team` is not what the rules give for its tasks (so that neither the drafting agent nor a hand edit chooses the team: R1). The owner signs the plan; the team is covered by the plan's state. The owner never configures a team: the human's configuration holds no roles and no team, only the model access of each role (point 5).

3. **Roles work together through records only** (decision 3; N6). A role run is a record of its own, `role-runs/RR-<time>-<6 hex>.yaml` (schema `factory/role-run/1`, written by the core with the recording key): the role, the plan and the task, the run of the Implementer it looks at, the model requested and reported, the provider and the credential identifier (never the credential), **the inputs it was given**, each by kind and reference and state or commit, the records it wrote, its usage and cost, when it started and ended, and how it ended. The core builds the inputs from the records and the default branch, in the scope the catalog gives the role, hands them to the role's adapter as text, and takes back one answer; the answer reaches the records branch only as the records the catalog lets the role write, after the core checked their form and their scope (a review names only paths of the diff it was given). No record kind carries a message from one role to another, and no role's inputs name another role's run but the Implementer's change under review: a role that wants to know what another role found reads its review record, as the human does.

4. **No role approves, signs, starts or merges anything** (decision 4). A role holds no key: the core writes its records with the recording key, as it writes work orders and run records, and the role's adapter returns data, never a signature. The Reviewer and the Security Engineer run **after a passed verification and before any merge** of a plan task, in `plan run`; each writes a review record `reviews/REV-<time>-<6 hex>.yaml` (schema `factory/review/1`) with its role, its role run, the task, the run and the head it reviewed, the evidence, its findings (each with a severity `blocking`, `should`, `note`, the path and the text) and a verdict `ok` or `changes_requested`. A verdict `changes_requested` (B2):
   - makes the change grade 2 while it stands: one more criterion of grade 1, `no_blocking_finding` (every reviewing role of the team has a review for exactly this head, and none says `changes_requested`), checked by the core before it signs and by the gate before it counts a grade 1 approval (SR-052 as RC-016 rewords it; whatever the policy says);
   - starts a correction attempt within `attempts.max` and `limits.runs` on the same task branch, whose work order carries the findings in its instruction, as the failed acceptance tests are carried today (FR-182); the next head is reviewed again; when no attempt is left, the change waits for the human with the findings, who approves or rejects it as today. The human's approval is never blocked by a role: a finding informs the human, it decides nothing.
   - A verdict `ok` approves nothing: it is one criterion of grade 1 among ten, and a change with every criterion still needs the session that covers the plan (FR-183). Outside a session, every change waits for the human, with the reviews shown.

5. **Models and access** (decision 5; C1). The human's configuration (`config.toml`) gains one table per role, `[roles.<role>]`, with `model`, `provider` and `credential`: the credential is the name of an environment variable or the path of a file that holds the key of that role, and never the key itself; the configuration names no key of the owner, and a role run refuses a credential whose name is the owner's human key, recording key or `gh` login. The factory ships defaults: the Implementer's model is the adapter's, as today; the Reviewer and the Security Engineer default to another provider than the Implementer's (`openai` where the Implementer runs on `anthropic`, and the other way round), with the model the shipped default names; the owner may name any model, but the core refuses a review whose model equals the model the Implementer reported for the same task (`model_reported` of its run record), whatever the configuration says. A role runs in the core's process on the owner's machine (A1): one request to the provider, no tools, no checkout, no file system; the model sees the text the core sends and nothing else. The GitHub job of A2 stays the way of the agents that need a checkout and tools (the Implementer, the drafting roles) and of nothing else, so no shipped file changes for a reviewing role.

6. **Every role run counts toward the budget** (decision 6): `used_budget` sums the minutes and the reported cost of the role runs of a plan with those of the Implementer's runs; the estimate of the budget (ADR-0019, point 1) adds one run of every reviewing role of the team per expected run of a task, with the median duration and cost of the earlier role runs of the project, or two minutes and no estimable cost without one. A plan over its budget pauses as today, also when a role run took it over.

7. **What is never automated**, whatever the plan, the team or the policy says, each with one test in step B.5: (1) a role signs nothing: no role holds a key, and the records of a role are written by the core with the recording key, never with a session or human key; (2) a role writes nothing but its own role run and review records: no approval, rejection, decision, grant, plan control, work order, run record or evidence comes from a role; (3) a verdict `ok` is no approval: a change with `ok` from every reviewing role and no open session waits for the human; (4) a role never starts, merges, pauses or resumes anything: the core starts a correction attempt from a review as from a failed verification, within the limits, and nothing else moves; (5) the owner configures no team: a plan whose `team` differs from the rules is refused by `approve plan`, and the configuration holds no team; (6) roles never talk: no record carries a message between roles, and the inputs of a role are only the records and artifacts the catalog names; (7) the Reviewer and the Security Engineer never see the Implementer's trace, run record, usage, instruction or work order; (8) the Test Designer never sees code: the drafting job is unchanged (SR-051); (9) a role never sees a key or a credential: the inputs are scanned for the forms of a secret as a package is, and a credential name of the owner's own keys is refused; (10) a review whose model equals the Implementer's reported model is refused before it runs; (11) the gate counts no grade 1 approval for a head with a review `changes_requested` or without the reviews the team requires, whatever the policy says, and the core signs none; (12) a role run never exceeds the plan's budget unnoticed: its usage is recorded and counted, and a plan over its budget starts no role run.

## What it means

| For | Change |
| --- | --- |
| Records | new `role-runs/RR-….yaml` (schema `factory/role-run/1`) and `reviews/REV-….yaml` (schema `factory/review/1`), both by the factory with the recording key; the plan gains `team` (role, specialisation, reason); the work order of a correction attempt gains `after_review` (the review it corrects) beside `after`; the approval of grade 1 names ten criteria |
| The gate (SR-052) | one more condition for grade 1: for the head of the pull request every reviewing role of the plan's team has a review record on the branch before the approval, with the verdict `ok`, written by the factory; a review `changes_requested` for that head refuses the approval. The gate reads `team` from the plan at the head of the default branch |
| The core | `factory.roles` (catalog, rules, scopes), `factory.role_runs` (the role run: inputs, adapter, records), a `RoleAdapter` with a test adapter that needs no model and an adapter that calls a provider's messages API; `plan run` reviews a passed change before it grades it; `approve plan` shows and checks the team; `plan status` and `plan list` show the team and the reviews |
| The command line | `factory roles` (the catalog and the rules; reads nothing of a project), `factory plan status` and `plan list` with the team, the role runs and the reviews; no new signing command |
| The configuration | `[roles.<role>]` tables with `model`, `provider`, `credential` in `config.toml`; paths and names only |
| The command center | read-only: the team of a plan with the reason of each role, the role runs under the task's attempts, each review with its findings and its verdict; the inbox shows a change with `changes_requested` as what the human must decide once the attempts are used |
| The drafting job | unchanged; the core adds `team` when it commits the plan, as it adds the budget |
| Shipped files | the gate script, for the condition above; nothing else |

## Remaining risks

- **A second model reads the diff.** The Reviewer sees the code of the project; for a project that is not `open`, its provider sees it too. Mitigation: the frame of the project may forbid providers (allowed agents and models are the frame's, vision section 9); B.5 refuses a role run for a project whose confidentiality is not `open` unless the frame names the provider.
- **Findings cost runs.** Each `changes_requested` within `attempts.max` costs one more run of the Implementer and one more review. Mitigation: the budget counts them, `attempts.max` bounds them, and a finding of severity `should` or `note` never requests changes.
- **The rules are words.** The selection reads the tasks' texts and paths; a task that says nothing of authentication gets no Security Engineer. Mitigation: the owner reads the team in the summary before the signature and may reject the draft; the rules are data the owner can change by a change record.
- **The Reviewer's model may share a mistake with the Implementer's** when the owner configures the same provider. Mitigation: the default differs, and a review with the same model is refused.
- **The owner's machine runs the roles.** A role run needs the machine on and the credential present; a long plan waits while it is off. Mitigation: `plan run` tells what it waits for; A2 stays open for later.

## Acceptance tests

Unit tests with temporary repositories, the test adapters and the fake of GitHub; one demonstration of the human (section 9 of the report).

| No. | What | Expected |
| --- | --- | --- |
| AT-1 | the catalog | every role of decision 1 is in `factory roles` with purpose, reads, writes and the rule; the Verifier is marked CI |
| AT-2 | a drafted plan of two tasks with `src/` paths | the core writes `team` with Analyst, Planner, Test Designer, Implementer (backend), Reviewer and the reason of each; the summary shows them; `approve plan` signs them with the plan |
| AT-3 | a plan whose task speaks of a password, one with interface files, one with `docs/` | the Security Engineer, the UX/UI Designer and the Accessibility Reviewer, the Technical Writer are selected with their reasons |
| AT-4 | a plan whose `team` was edited by hand | `approve plan` refuses and names the role that differs |
| AT-5 | a passed change of a plan task in a session that covers the plan | a role run and a review of the Reviewer exist before the approval; the role run names its inputs (task, tests, diff, evidence) and none of the Implementer's trace or work order; the approval names `no_blocking_finding` as checked; the merge follows |
| AT-6 | the Reviewer says `changes_requested` | no approval; a correction attempt starts on the same branch, its work order names the findings; after its passed verification the new head is reviewed again |
| AT-7 | `changes_requested` when no attempt is left | the change waits for the human as grade 2 with the findings; the human's approval merges it |
| AT-8 | a review record forged with the verdict `ok` by a holder of the session key, or a grade 1 approval without the reviews of the team | the records branch is invalid, or the gate refuses the approval and only it |
| AT-9 | a role configured with the Implementer's model | the role run is refused before any request; the change waits |
| AT-10 | the role runs of a plan | their minutes and cost are in `used` of `plan status`; a plan over its budget by a role run pauses |
| AT-11 | the role adapter of a test | needs no model and no network; answers prepared verdicts; the records it yields pass the schemas |
| AT-12 | the command center | the team, the role runs and the reviews of a plan are shown read-only in both frontends, from the contract's resources |

## Decided by the owner, 15 Dec 2026

The six points that were open for the human; the owner took the recommendation of this record on each, and step B.5 is built to them.

1. **The model of the second provider**: the factory ships `openai` as the provider and no model name; the owner sets the model name once in `config.toml`, and until then the Reviewer refuses to run and says what to set.
2. **The Security Engineer is selected by the rules** of point 2, not for every plan; the owner may widen a rule by a change record.
3. **Only a finding of severity `blocking` requests changes** and starts a correction attempt; `should` and `note` inform.
4. **The reviewing roles run on the owner's machine in the core's process** (A1); a GitHub job (A2) when a role needs a checkout.
5. **Role runs do not count toward the ten approvals of a session**: a role approves nothing.
6. **The reviews are not shown to the Implementer of the next task** of the plan; it gets only the findings of its own change in a correction attempt.

## Accepted by

Mazen Khamis, 15 Dec 2026
