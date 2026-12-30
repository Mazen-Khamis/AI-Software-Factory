# Specification: Record Formats

Status: Draft 6, 28 Nov 2026, proposed by the coding agent with work package 11, not reviewed. Draft 5 was the last draft the human reviewed. Defines the formats that [03-data.md](../../02-requirements/03-data.md), "Record Formats Required for Stage A", asks for. Adds no scope. Follows [ADR-0005](../adr/ADR-0005-approvals-and-merge.md) and [ADR-0006](../adr/ADR-0006-records-branch.md).

Changes from Draft 5, for the [model provider specification](model-provider.md), Draft 3: the work order holds the access identifier `credential`, and for the adapter `claude-code` its model name has a fixed form; the provenance of a run record gains `credential` and `report`; `usage` keeps reported tokens, the estimate of the tool and what was billed apart and names its source. The schemas `factory/workorder/1` and `factory/run/1` keep their version: the new fields are added so that every record written before stays valid (6).

Added to Draft 6 on 28 Nov 2026 by the coding agent, after a finding of the first real runs, not reviewed: the limit `runs` of a task was enforced nowhere. A start beyond it is now refused with a blocker of the new reason `run_limit` and the new event kind `run_limit`; the count runs per approval of the states (5, task; 6, life of a run and blocker). The schema `factory/blocker/1` keeps its version: the two values are added to its lists.

Added to Draft 6 on 28 Nov 2026 by the coding agent, after the first real results of Claude Code, not reviewed: the provenance of a run record gains `credential_expires_at` and `terminal_reason`, both optional in the schema.

Changes from Draft 4: the rejection of a change is a record of its own, `REJ`, written by the human (FR-034); the rule for a merge gains that no rejection exists for the commit (2, 3, 6).

## 1. General rules

1. **Files.** Every artifact and every record lives in the project repository (DR-001) and is written in YAML, so that a person can read it without the factory (DR-004). Each is one file, except evidence: one logical record made of `evidence.yaml` and three files kept unchanged (section 6).
2. **Schemas.** Each kind has a JSON Schema under `schemas/` in the repository of the factory, named by the value of the field `schema`. The factory refuses a file that does not conform and names the file and the reason (FR-007). The schemas hold no project content (DR-003).
3. **No status.** No file holds a status of a requirement, a task or a run. Status is derived from records (DR-020, DR-043).
4. **Not reported.** A value that a source does not report is written as the string `not reported`. It is never guessed (DR-021).
5. **Time.** Every time is UTC in the form `2026-11-24T20:15:03Z`.
6. **Encoding.** UTF-8, line ending LF, no byte order mark.

## 2. Where files live

| Branch | Path | Kind | Written by |
| --- | --- | --- | --- |
| default | `.factory/frame.yaml` | frame | human |
| default | `.factory/allowed_signers` | list of permitted signers | human |
| default | `requirements/REQ-NNNN.yaml` | requirement | human |
| default | `tasks/TASK-NNNN.yaml` | task | human |
| default | paths named by a task | acceptance tests | human |
| `factory-records` | `approvals/states/APR-….yaml` | approval of states before a start | human |
| `factory-records` | `approvals/changes/<commit>/APR-….yaml` | approval of a change | human |
| `factory-records` | `rejections/changes/<commit>/REJ-….yaml` | rejection of a change | human, or a session (RC-005) |
| `factory-records` | `workorders/WO-….yaml` | work order | factory |
| `factory-records` | `runs/RUN-….yaml` | run record | factory |
| `factory-records` | `evidence/EV-…/` | evidence (four files, section 7) | factory |
| `factory-records` | `blockers/BLK-….yaml` | blocker | factory |
| `factory-records` | `decisions/DEC-….yaml` | decision that closes a blocker | human |
| default | `.factory/policy.yaml`, `.factory/policy.yaml.sig` | policy of the project for sessions, with its detached signature (RC-005, ADR-0013) | human |
| `factory-records` | `sessions/SES-….yaml` | grant of a session (RC-005) | human |
| `factory-records` | `approvals/changes/<commit>/APR-….yaml` | approval of a change given in a session, `by` the session (RC-005) | session key |
| `factory-records` | `approvals/states/APR-….yaml`, `decisions/DEC-….yaml` | approval of a task's states or of a plan, decision on a blocker, given in a session opened at the start of the server (ADR-0022) | session key |
| `factory-records` | `sessions/ends/END-….yaml` | end of a session (RC-005) | session key |
| `factory-records` | `role-runs/RR-….yaml` | run of a role of the team on one change (RC-016, ADR-0020, proposed) | factory |
| `factory-records` | `reviews/REV-….yaml` | review of a reviewing role: findings and verdict (RC-016, proposed) | factory |
| `factory-records` | `stops/STP-….yaml` | why a plan or the run of a single task stopped (issue #151, [ADR-0024](../adr/ADR-0024-recorded-reason-of-a-stop.md)); written only where the gate of the project knows the kind | factory |
| the human's state, `%USERPROFILE%\.factory\general-manager\` | `runs/GMR-….yaml` | run of the General Manager (RC-017, ADR-0021, proposed); a file, not a record of a project, unsigned | – |
| the human's state, `%USERPROFILE%\.factory\general-manager\` | `proposals/PRP-….yaml` | proposal of the General Manager (RC-017, proposed); a file, unsigned, safe to delete | – |
| the human's state, `%USERPROFILE%\.factory\general-manager\` and `operations-manager\<clone>\` per project | `prepared/PRA-….yaml` | action a manager prepared (`factory/prepared-action/1`; RC-025, [ADR-0027](../adr/ADR-0027-prepared-actions.md)); a file, unsigned, never evidence, safe to delete | – |
| the same folders | `conversation.yaml`, `use.jsonl` | the conversation with the manager, and one line per question with time, model, tokens and rounds; no schema of their own, safe to delete | – |
| `draft/TASK-…` | `.factory/intents/TASK-…/intent.md`, `questions.md`, `answers.md`, `rejected.md` | intent of the human and the questions of the drafting agent (RC-013, section 5.1) | factory, signed with the recording key |
| `draft/TASK-…` | `requirements/REQ-….yaml`, `tasks/TASK-….yaml`, files under `tests/acceptance/` | the draft of a task, in the forms of section 5; in force only after `factory approve task --from` merged it as an owner change (RC-013) | factory, from the patch of the drafting job |

Artifacts on the default branch change only through an approved pull request (ADR-0005). Records on `factory-records` are added once and never changed (ADR-0006): **one record per commit**, and that commit is signed with the key whose role matches the field `by` of the record. The path of a change approval and of a rejection of a change contains the full commit identifier, so that `approval-gate` finds it.

## 3. Identifiers

| Kind | Form | Assigned by |
| --- | --- | --- |
| Requirement, task | `REQ-0001`, `TASK-0001`, numbered in sequence, never reused | human |
| Records | `<KIND>-<time>-<6 hex>`, for example `RUN-20261124T201503Z-3f9a0c` | factory, from the time of creation and 3 random bytes |

`<KIND>` is one of `APR`, `REJ`, `WO`, `RUN`, `EV`, `BLK`, `DEC`, and, with RC-005, `SES` (the grant of a session) and `END` (its end); with RC-015, `PLN` (a plan, an artifact with the form of a record identifier) and `PLC` (a plan control); with RC-016 (proposed), `RR` (a role run) and `REV` (a review); with ADR-0024, `STP` (a stop). Before it writes a record, the core checks that the identifier does not exist yet on the records branch; if it does, it makes a new one. It never overwrites a record. The run identifier is assigned before the start and written into the work order (IR-008, DR-024). Links between files use these identifiers only (DR-006).

## 4. State identifier

A state is identified by `sha256:` followed by the SHA-256, in lower-case hex, of a canonical list (DR-005, D6):

- one line per file of the set: `<Git file mode>` TAB `<path>` TAB `<Git blob identifier of the file>` LF, for example `100644\ttests/acceptance/test_truss_forces.py\t3b18e5…`;
- lines sorted by path, byte by byte;
- the hash is taken over the UTF-8 bytes of the whole list.

| State | Set of files |
| --- | --- |
| frame state | `.factory/frame.yaml` and `.factory/allowed_signers` |
| requirement state | the file of the requirement |
| task state | the file of the task |
| test state | every file that defines the acceptance tests: the test files the task names in `acceptance_tests` and the helpers, fixtures and `conftest.py` files it names in `test_support` |

The state of an implementation is the commit identifier of the task branch (40 hex). Records are never part of a set, so writing a record changes no state.

## 5. Artifacts

**Frame** (`.factory/frame.yaml`)

```yaml
schema: factory/frame/1
project: trusscalc
owner: owner@role-human             # principal in .factory/allowed_signers
approvers: [owner@role-human]       # SR-005; stage A: the owner only
confidentiality: open               # open | restricted | local only (SR-040)
agent: claude-code                  # adapter used for this project (ADR-0007)
```

In stage A the factory works on `open` and `restricted` projects and refuses `local only`, because the agent runs in the cloud. A `restricted` project is a private repository and needs the rules of ADR-0005 and ADR-0006, which on GitHub need a paid plan (ADR-0007).

**Requirement** (`requirements/REQ-NNNN.yaml`)

```yaml
schema: factory/requirement/1
id: REQ-0001
statement: The calculator returns the axial force of every member of a statically determinate plane truss.
acceptance_criteria:
  - For the three-member example truss, the forces match the reference values within 1e-9.
```

**Task** (`tasks/TASK-NNNN.yaml`)

```yaml
schema: factory/task/1
id: TASK-0001
requirement: REQ-0001
acceptance_tests: [tests/acceptance/test_truss_forces.py]
test_support: [tests/acceptance/conftest.py]   # every other file the tests use; may be empty
allowed_paths: [src/trusscalc/]      # allowlist of the change package (ADR-0002)
instruction: Implement the axial-force calculation so that the acceptance tests pass.
limits: {time_minutes: 20, turns: 30, runs: 3}   # SR-008
model: claude-sonnet-5-5             # always set explicitly (ADR-0007)
```

**Limit of runs** (SR-008; added to Draft 6, not reviewed). `limits.runs` is the number of work orders the factory writes for the task from one approval of its states. Before a start the core counts the work orders of the task whose `starts_from.approval` is the approval that permits the start. Every work order counts, whatever became of its run: completed, failed, interrupted, refused by the platform, or still open. A start the core refused before it wrote a work order does not count. If the count has reached `limits.runs`, the core writes no work order and a blocker with the reason `run_limit`. A decision `retry` closes that blocker and leaves the count as it is. **A new approval of the states starts the count again**, also when it approves the same states once more: the human who approves decides that the task gets further runs.

**Plan** (`plans/PLN-<time>-<6 hex>.yaml`; RC-015, [ADR-0019](../adr/ADR-0019-plans-and-graded-approvals.md), proposed; added on 13 Dec 2026, not reviewed). Written by the drafting job when an intent asks for more than one task, under the identifier the core reserved in the intent; merged with the tasks it names as one owner change by `factory approve plan PLN-… --from draft/TASK-…`. Its tasks are task files of their own in the form above; the plan holds the order, the purpose of every task for the human who signs once, the correction attempts it allows and the budget. Two tasks of a plan may run at the same time only if their allowed paths do not overlap and neither names the other in `after` (FR-184).

```yaml
schema: factory/plan/1
id: PLN-20261213T100000Z-1a2b3c
intent: TASK-0003                    # the task the intent was written for; the first task of the plan
goal: Report the axial force of every member as a list and print it as a table.
tasks:                               # in the order they start; each one reviewable change
  - {id: TASK-0003, purpose: Return the forces as a list of (member, force) pairs.}
  - {id: TASK-0004, purpose: Print the list as a table., after: [TASK-0003]}   # after: tasks that must be merged first
attempts: {max: 3}                   # correction attempts per task after a failed verification, 0 to 3 (default 3)
budget: {minutes: 80, cost_usd: 0.42, basis: "3 earlier runs, median 12 minutes and 0.10 USD; 2 runs per task expected"}
team:                                # RC-016 (ADR-0020, proposed): the roles the fixed rules chose, each with its reason; written by the core
  - {role: analyst, reason: "always: it drafted the plan"}
  - {role: planner, reason: "always: it drafted the plan"}
  - {role: test-designer, reason: "always: it drafted the plan"}
  - {role: implementer, specialisation: backend, reason: "the allowed paths of TASK-0003 (no interface and no data files), TASK-0004 (no interface and no data files)"}
  - {role: reviewer, reason: "always: every change of a plan task is reviewed before any merge"}
```

**The team** (RC-016, [ADR-0020](../adr/ADR-0020-project-agent-teams.md), proposed; added on 15 Dec 2026, not reviewed) is derived by the core when it commits the plan to the draft branch, as the budget is, by the fixed rules of `factory.roles` from the plan's goal and the purpose, instruction and allowed paths of its tasks: the Analyst, the Planner, the Test Designer and the Reviewer always, the Implementer per specialisation of its tasks, the other roles when a rule of the catalog fires (`factory roles` lists the rules). Whatever the drafting agent wrote under `team` is replaced. `approve plan` prints the team with its reasons in the summary and refuses a plan whose team is not what the rules give for its tasks; a plan written before RC-016 has no team and is refused the same way until it holds one (FR-185). The human never configures a team.

**The summary the human reads** before the one signature is the goal, every task with its purpose and its allowed paths, and the budget; `approve plan` prints it from the plan and the task files, so that every task is named. There is no limit on the number of tasks.

**The budget** is derived by the core when it commits the plan to the draft branch, never by the drafting agent (what the agent writes under `budget` is replaced): two runs per task are expected (one run and one correction attempt), never more than `attempts.max + 1`; a run is expected to last the median of the completed runs of the project, at most the time limit of its task, or the time limit if the project has no completed run yet; a run is expected to cost the median of the costs the earlier runs reported, and with none the cost is `null`, not estimable, and only the minutes bound the plan. `basis` says in words what the numbers rest on. Before every start of a task of the plan the core sums the minutes (`ended` minus `started`) and the reported `estimated_cost_usd` of the run records of the plan; a sum above the budget writes a blocker `budget_exceeded` (below) and the plan pauses on it: no task of the plan starts while it is open. Raising the budget changes the plan file, which lapses the approval of the plan: one new signature.

### 5.1 Intent and questions (RC-013, ADR-0016; added on 11 Dec 2026, not reviewed)

A draft lives on the branch `draft/TASK-NNNN`, which the core writes and the gate never reads. The core signs every commit of it with the recording key; the drafting agent reaches it only through the patch of its job, cut to the paths of the phase. Nothing on the branch is a record and nothing is in force.

**Intent** (`.factory/intents/TASK-NNNN/intent.md`): a header the core reads back, then the text of the human as typed.

```markdown
# Intent for TASK-0003

created: 2026-12-11T20:15:03Z
base: 9a0b1c2d3e4f5a6b7c8d9e0f1a2b3c4d5e6f7a8b    # the head of the default branch the intent was written at
requirement: REQ-0002                            # the requirement the draft adds: the first free identifier
model: claude-sonnet-5-5                         # the model of the drafting agent
plan: PLN-20261213T100000Z-1a2b3c                # the identifier reserved for a plan, used only if the agent drafts one (RC-015, proposed)

## Intent

Report the axial force of every member as a list, so that a report can be printed from it.
```

**Questions** (`questions.md`): written by the drafting agent in the phase `questions`, at most seven, numbered, each followed by one line `Assumption if not answered: …`. **Answers** (`answers.md`): the file the human named with `--answers`, verbatim. **Rejected drafts** (`rejected.md`): one section `## Rejected N (<time>, draft <commit>)` with the reason per rejection; the files of the rejected draft are taken off the branch in the same commit, and stay in its history. The next draft starts from the rejected one: the job reads its files at that commit and gives them to the agent as the starting point, the reason as the change request, with the rule to keep everything the reason does not name (12 Dec 2026, after the first live use, not reviewed). **Notes** (`notes.md`): written by the drafting agent in a redraft, a section `## Draft N` with one line per change against the rejected draft; `factory intent` shows the notes and every difference of the draft against the rejected one, file by file, for the human to hold against the reason.

The draft itself is the requirement, the task and the acceptance tests in the forms of section 5. Before the job packages them, and again before the core commits them, every YAML and JSON file of the draft must parse and the requirement and the task must fit their forms (the job uses the forms of the gate script, the core those of `schemas/`); a draft that fails is not committed, and `factory intent` names the file and the problem (added on 12 Dec 2026 after the first live use, not reviewed). `factory approve task TASK-NNNN --from draft/TASK-NNNN` merges the tree of the branch as one owner change on top of the default branch and then writes the one approval of the states of section 6.

## 6. Records

Every record starts with these fields, `evidence.yaml` included; all four are required:

```yaml
schema: factory/<kind>/1
id: <identifier>
created: 2026-11-24T20:15:03Z
by: owner@role-human                 # or factory; must match the role of the signing key
```

**Approval of states** (`approvals/states/APR-….yaml`), before a start (FR-020, FR-031, SR-023). It covers the frame, the requirement, the task and the tests; a start needs all four in their current states.

```yaml
covers:
  - {kind: frame, ref: trusscalc, state: "sha256:…"}
  - {kind: requirement, ref: REQ-0001, state: "sha256:…"}
  - {kind: task, ref: TASK-0001, state: "sha256:…"}
  - {kind: tests, ref: TASK-0001, state: "sha256:…"}
note: optional text
```

**Approval of a change** (`approvals/changes/<commit>/APR-….yaml`), before a merge (FR-022)

```yaml
covers:
  - {kind: change, ref: TASK-0001, commit: "<40 hex>", evidence: EV-…}
note: optional text
```

**Approval of a plan** (`approvals/states/APR-….yaml`; RC-015, ADR-0019, proposed; added on 13 Dec 2026, not reviewed). The same record with the field `plan`: it covers the frame, the plan and the requirement, the task and the tests of every task of the plan, a requirement once however many tasks name it. For a start of one task, the frame, the plan and the entries of that task count: a state of a task that changes afterwards lapses the cover of that task only, the rest of the plan stands; a change of the plan file lapses the whole approval. The gate reads it as an approval of states: it looks for the tests of the task of the evidence (FR-181).

```yaml
plan: PLN-20261213T100000Z-1a2b3c
covers:
  - {kind: frame, ref: trusscalc, state: "sha256:…"}
  - {kind: plan, ref: PLN-20261213T100000Z-1a2b3c, state: "sha256:…"}
  - {kind: requirement, ref: REQ-0002, state: "sha256:…"}
  - {kind: task, ref: TASK-0003, state: "sha256:…"}
  - {kind: tests, ref: TASK-0003, state: "sha256:…"}
  - {kind: task, ref: TASK-0004, state: "sha256:…"}
  - {kind: tests, ref: TASK-0004, state: "sha256:…"}
```

An approval is valid only for exactly the states or the commit it names (FR-031).

**Rejection of a change** (`rejections/changes/<commit>/REJ-….yaml`), instead of an approval (FR-034). The schema is `factory/rejection/1`. The reason is required and not empty.

```yaml
covers:
  - {kind: change, ref: TASK-0001, commit: "<40 hex>"}
reason: The change solves the task in a way the owner does not want.
```

A rejection is signed with the human key, like an approval, and holds for exactly the commit it names. It is never taken back: a rejected commit is not merged, also if an approval for it exists. The task is implemented again by a new run, which gives a new commit.

**Rejection of a change in a session** (RC-005, O-8 as the human corrected it on 6 Dec 2026). The same path and form, but `by` is the principal of the session, the commit is signed with the session key, and the fields `session` and `policy` name the session and the policy, as in the approval of a change in a session below. The reason is the plain text the human typed, at most 500 characters. A session rejection counts for the rule for a merge like one of the human key only under the conditions of ADR-0013, point 4, for a rejection; it counts toward the count of the session like an approval.

```yaml
by: SES-20261205T090000Z-5e5510@role-session
session: SES-20261205T090000Z-5e5510
policy: "sha256:…"
covers:
  - {kind: change, ref: TASK-0001, commit: "<40 hex>"}
reason: The change solves the task in a way the owner does not want.
```

**Approval of a change in a session** (RC-005 and [ADR-0013](../adr/ADR-0013-session-key.md), accepted 6 Dec 2026). The same path and form as the approval of a change, but `by` is the principal of the session, `<grant id>@role-session`, the commit is signed with the session key, and two fields name the session and the policy it was given under.

```yaml
by: SES-20261205T090000Z-5e5510@role-session
session: SES-20261205T090000Z-5e5510
policy: "sha256:…"                   # the hash of .factory/policy.yaml the grant names
covers:
  - {kind: change, ref: TASK-0001, commit: "<40 hex>", evidence: EV-…}
```

**Approval of grade 1 under a plan** (RC-015, [ADR-0019](../adr/ADR-0019-plans-and-graded-approvals.md), proposed; added on 13 Dec 2026, not reviewed; FR-183). The same path and form as the approval of a change in a session, written by the core itself, without a click, from `factory plan run`, only inside an open session whose policy allows `plan-change` for the plan and whose grant names it, and only if every criterion of grade 1 holds. Three fields more: the plan, the grade and every criterion as checked. A human never writes a grade; an approval the human gives in a session, by click or command, has none. The gate counts such an approval only under SR-052 (below).

```yaml
by: SES-20261213T130000Z-4d5e6f@role-session
session: SES-20261213T130000Z-4d5e6f
policy: "sha256:…"
plan: PLN-20261213T100000Z-1a2b3c
grade: 1
criteria:                            # every criterion of FR-183, with what was checked; a criterion that fails makes the change grade 2
  evidence_passed_for_head: the evidence EV-… passed for exactly the head <40 hex>
  plan_approval_covers_task: the approval APR-… of the plan PLN-… covers TASK-0001 at its current states
  within_allowed_paths: 1 changed path(s), all within src/trusscalc/
  within_budget: 12 of 80 minutes and 0.10 of 0.42 USD used
  no_dependency: no dependency file changes
  no_acceptance_test: no acceptance test changes
  no_workflow_file: nothing under .github/workflows/ changes
  nothing_under_factory: nothing under .factory/ changes
  no_state_file: nothing under plans/, tasks/ or requirements/ changes
  no_blocking_finding: the review REV-… of the Reviewer is ok with 1 finding(s)   # RC-016, ADR-0020, proposed
covers:
  - {kind: change, ref: TASK-0001, commit: "<40 hex>", evidence: EV-…}
```

**Approval of states, of a plan, and a decision in a session** ([ADR-0022](../adr/ADR-0022-session-at-server-start.md), RC-018; added on 20 Dec 2026, not reviewed). Inside a session, as `factory serve --session` opens it, the core signs with the session key, at a confirmed click (`approve task … --session`, `approve plan … --session`, `decide … --session`), the approval of a task's states (also after the owner commit of a draft, signed with the session key under the principal `<grant id>@role-session`, ADR-0022 decision 1), the approval of a plan and the decision on a blocker; each only if the policy lists its kind and the project, the task or the plan, and for a plan only within `budget_per_plan_usd`. The record has the path and the form of its kind as the human key writes it, with `by` the principal of the session and the two fields `session` and `policy`. A session never decides a blocker `budget_exceeded`. Each counts toward the count of the session.

```yaml
by: SES-20261220T090000Z-5e5511@role-session
session: SES-20261220T090000Z-5e5511
policy: "sha256:…"
blocker: BLK-20261124T204000Z-4a5b6c
decision: retry
reason: Decided in the command center within the session.
```

**Pause and resumption of a plan in a session** (RC-019, ADR-0019 point 3 as added to). `plan pause … --session` and `plan resume … --session` write the record `plan-control` with the recording key, `by: factory`, as before, without a terminal, and only if the policy lists `plan-control` and the plan; the record then names the session and its policy, and counts toward the count of the session. A pause needs no open session (ADR-0025, open point 2): without one, `plan pause … --session` writes the record without the two fields. A pause at the stop of the server by Ctrl+C names no session either.

**Grant of a session** (`sessions/SES-….yaml`, schema `factory/grant/1`; RC-005). Written by `factory session open`, and by `factory serve --session` once per project before the server starts (ADR-0022), signed with the human key. From the commit after it on, the key it names is a permitted signer of the records branch with the principal `<grant id>@role-session`, for the records named above that name this session and the end of this session only (ADR-0013, point 3, as ADR-0022 adds to it).

```yaml
session_key: ssh-ed25519 AAAA…       # the public half; the private half is a file of the human's user, deleted at the close
policy: "sha256:…"                   # the hash of .factory/policy.yaml at the head of the default branch
valid_until: 2026-12-05T13:00:00Z    # at most twelve hours after created (ADR-0022), and not more than the policy allows
max_approvals: 10                    # at most fifty (RC-020), and not more than the policy allows
plans: [PLN-20261213T100000Z-1a2b3c]  # RC-015, proposed: the plans whose routine changes the core approves by itself in this session
                                     # (`factory session open --plan`; `factory serve --session` names every unfinished plan the policy allows); only plans the policy allows; absent for a session of changes only
```

**End of a session** (`sessions/ends/END-….yaml`, schema `factory/session-end/1`; RC-005). Written by `factory session close`, signed with the session key, before `valid_until`; after it the session has ended by its time and no end record is written. Since ADR-0022 also written by the core when the session has given its count, and, through `factory session close`, when `factory serve --session` stops; the key is deleted in each case. It ends the signing: what the session signed counts if it lies on the records branch before the first end record, whatever times the records name, an approval of a change until `valid_until` (SR-047, RC-023). Such an approval is taken back by a rejection with the human key.

```yaml
by: SES-20261205T090000Z-5e5510@role-session
session: SES-20261205T090000Z-5e5510
approvals: 2                         # how many records the session counted: approvals, rejections, decisions, plan controls
```

**Policy of the project** (`.factory/policy.yaml` on the default branch, schema `factory/policy/1`; RC-005). Not a record: a file of the default branch like the frame, changed only through an owner change, signed as a file by the human: `ssh-keygen -Y sign -f <human key> -n factory-policy .factory/policy.yaml` writes `.factory/policy.yaml.sig` next to it. A policy whose signature does not verify in that namespace against a human approver on the list of signers of the same commit is no policy.

```yaml
schema: factory/policy/1
project: trusscalc
session:
  approves: [change]                 # in stage A.1 only change; with RC-015 also plan-change; with ADR-0022 more, see below
  tasks: all                         # or a list of task identifiers
  max_hours: 4                       # at most 12 (FR-171, RC-020); without it: 4
  max_approvals: 10                  # at most 50 (FR-171, RC-020); without it: 10
```

With RC-015 (proposed; FR-171 as it rewords it) `approves` may also hold `plan-change`: the core may then approve routine changes (grade 1) of the plans `plans` names, `all` or a list of plan identifiers, inside a session opened for the plan. A policy that allows `plan-change` must say which plans; one that allows `change` only never lets the core approve anything by itself.

```yaml
session:
  approves: [change, plan-change]
  tasks: all
  plans: [PLN-20261213T100000Z-1a2b3c]   # or all
  max_hours: 4
  max_approvals: 10
```

With ADR-0022 (RC-018; added on 20 Dec 2026, not reviewed) `approves` may also hold the kinds a session opened at the start of the server signs: `states` (the approval of a task's states, also of a draft), `plan` (the approval of a plan), `decision` (the decision on a blocker) and `plan-control` (the pause and the resumption of a plan, written with the recording key). A policy that lists one of them must list `projects`, `all` or a list of repositories `owner/name`, and a session signs those kinds for a listed project only; `plan` and `plan-control` need `plans`; `plan` needs `budget_per_plan_usd`, the most in US dollars the budget of a plan may name to be approved in a session (a plan without a budget in money is not approved in a session). `max_hours` may be up to 12 and `max_approvals` up to 50 (RC-020); a policy without `max_hours` means four hours, one without `max_approvals` ten. A policy without the other new fields means what it meant before: a change of every project, nothing of these kinds. Closing its own session is always allowed. An example, which no project holds by itself:

```yaml
schema: factory/policy/1
project: trusscalc
session:
  approves: [change, states, plan, decision, plan-control]
  tasks: all
  plans: all
  projects: [owner/trusscalc]
  budget_per_plan_usd: 5
  max_hours: 12
  max_approvals: 10
```

**Rule for a merge.** A change approval counts only if all of the following hold:

- the evidence it names exists on the records branch, written by the factory in a commit signed with the recording key;
- its `result` is `passed`, its `implementation_commit` is exactly the commit of the approval, and its `test_state` is the test state approved before the start;
- its `result.json` is verified again by `approval-gate` itself against the attestation of GitHub (ADR-0004), online, with the expected signer workflow and repository, and the verified file states the same commit, test state and result;
- no rejection exists for that commit (a rejection of a session counts only under ADR-0013, point 4; RC-005).

The point on `result.json` does not rely on the records of the factory, so a stolen recording key cannot make a change pass. The stored bundle and trusted root serve later checks without the platform (DR-025). How `approval-gate` does this is defined in the specification of GitHub and CI.

An approval given in a session counts only if, in addition, the five conditions of ADR-0013, point 4, hold: a grant before it, signed by a human approver, that names the key; the hash of the policy of the grant, equal to the hash of the signed policy at the head of the default branch; a policy that allows the kind and the task, and a grant within it and within four hours and ten approvals; a committer time not after `valid_until`, a time of the check before it, and no end record of the session before the approval on the records branch (SR-047 as reworded by RC-023: an approval given before the end counts until `valid_until`); and the approval within the count of the grant. A session approval that fails one of them is refused alone; the branch stays valid (RC-005; the gate that checks this is prepared as a patch with RC-005 and not applied).

An approval of grade 1 under a plan (RC-015, proposed) counts only if, beside those, the conditions of SR-052 hold: it is signed by a session key and names grade 1 and every criterion; the policy allows `plan-change` and names the plan (or `all`), and the grant of the session names the plan; the approval of states the work order started from is the approval of that plan, by a human, lies before it on the branch and covers the requirement, the task and the tests of the task in their current states at the head of the default branch; and the paths the pull request changes (asked from GitHub) lie within the allowed paths of the task and include no dependency file (`pyproject.toml`, lock files, `requirements*`/`constraints*` lists, `.gitmodules`, …), no acceptance test and no file the tests run with (`conftest.py`, `pytest.ini`, `tox.ini`, `noxfile.py`, `.gitattributes`, anywhere), nothing under `.github/` (the workflows and the actions they use), `.factory/`, `plans/`, `tasks/` or `requirements/`. The lists fail closed: a path of a kind they do not know is routine only within the allowed paths of the task.

**Records of a session opened at the start of the server** (ADR-0022, decisions b and d; RC-018, SR-047 and SR-056 as reworded; added on 20 Dec 2026 by package C.1c-2, not reviewed). Under a policy that names `projects`, a session key may also sign an approval of states (also of the states of a draft), an approval of a plan and a decision on a blocker, each with `by: <grant id>@role-session` and the fields `session` and `policy`; a plan control the core writes in the session carries the same two fields (RC-019). Such a record lies on the records branch without making it invalid, and it counts only if: the grant lies before it and was signed by a human approver; the record and the grant name the hash of the signed policy at the head of the default branch; the policy lists its kind in `approves` (`states`, `plan` or `decision`), the project (`owner/name`, or `all`) in `projects`, for an approval of states every task it covers in `tasks` (or `all`), and for a plan the plan in `plans` (or `all`); the grant is within the policy, within twelve hours and within `max_approvals`; for a plan, the approval covers the plan file as it is at the head of the default branch and its `budget.cost_usd` is not more than `budget_per_plan_usd` (a plan without a recorded cost, or a policy without a budget per plan, lets no session approve the plan); the record was committed before `valid_until` and before any end record of the session; and it is within the count, toward which every record that names the session counts, plan controls included, but its end. Like a rejection it then stands, also after the session. The gate reads such a record where the rule for a merge relies on it: the approval of states or of the plan the work order of the change started from. A decision is not read by the rule for a merge. A policy without `projects` means what it meant before: `change` and `plan-change` only, four hours, ten approvals. The gate still refuses, whatever the policy says, a grant signed by a session key, a record of any other kind signed by one, and a record of a session that names another session; such a commit makes the records invalid.

**Work order** (`workorders/WO-….yaml`), written before the start (DR-024). The instruction is copied in, so that a work order can be read on its own.

```yaml
run: RUN-…
task: TASK-0001
base_commit: "<40 hex>"
starts_from:
  approval: APR-…
  states: {frame: "sha256:…", requirement: "sha256:…", task: "sha256:…", tests: "sha256:…"}
instruction: <text of the task>
allowed_paths: [src/trusscalc/]
limits: {time_minutes: 20, turns: 30}
adapter: claude-code
model_requested: claude-sonnet-5-5
credential: CRED-trusscalc-1         # identifier of the access, not a secret; read by the core from the repository variable
```

`credential` is the value of the repository variable `FACTORY_CREDENTIAL_ID` at the moment the core writes the work order (model provider, section 2); its form is `CRED-<project>-<n>`. A work order for the adapter `claude-code` must hold it, and its `model_requested` must match `^claude-[a-z0-9.-]{1,60}$` (model provider, section 4). A work order of the test adapter needs neither, and work orders written before Draft 6 hold no `credential`.

**Correction attempt and restart** (RC-015, ADR-0019, proposed; added on 13 Dec 2026, not reviewed). A work order of a task of a plan may follow an earlier run of the task from the same approval. After a failed verification, the core writes the work order of the next **correction attempt** itself, at most `attempts.max` of the plan and never beyond `limits.runs` of the task (FR-182):

```yaml
attempt: 2                           # the second run of the task from this approval; 2 or more
after: RUN-…                         # the run whose verification failed
continues: {branch: factory/TASK-0001/RUN-…, commit: "<40 hex>"}   # the task branch of the failed attempt and its head
instruction: |
  <text of the task>

  Correction attempt 2. The verification of the run RUN-… failed: tests.acceptance.test_truss_forces::test_forces. You continue the task branch of that run as it is: keep what passes, change what fails, within the allowed paths.
```

A correction attempt may also follow a review whose verdict is `changes_requested` (RC-016, ADR-0020, proposed; added on 15 Dec 2026, not reviewed; FR-187): then the work order names the review in `review: REV-…`, and its instruction carries the blocking findings, each with the path it concerns, instead of the failed tests; the attempts of both kinds together stay within `attempts.max`.

The agent of a correction attempt starts from `continues.commit`, not from `base_commit`; its package is applied there, and the core commits it on top of that head on the same branch, so that the pull request stays and the evidence is for the new head. The instruction names the failed acceptance tests as the result file of the verification reports them (`failed_tests`, [github-and-ci.md](github-and-ci.md), 4.3), or their count if it names none, and nothing of the verifier's environment. `base_commit` stays the commit of the default branch, which must not have moved. A **restart** after the default branch moved has `after` alone (FR-184): the change of the run it names passed its verification on a base the default branch has left, and only a change verified on the current default branch is merged (FR-032, github-and-ci.md, section 9), so the task is done again on a new branch from the new base; its instruction says so. The run record of an attempt or restart repeats `attempt` and `after`. A task that is not in a plan never has these fields.

**Run record** (`runs/RUN-….yaml`), written after the end is confirmed (DR-026, DR-021, IR-005)

```yaml
work_order: WO-…
started: …                         # "not started" when the reason is start_failed
ended: …
outcome: completed                   # completed | failed | interrupted
reason: {code: none, text: ""}       # see the codes below
provenance:
  adapter: {name: claude-code, version: "1"}
  agent: {name: Claude Code, version: "2.1.331"}
  provider: anthropic
  credential: CRED-trusscalc-1       # from the work order, never from the job; "not reported" if the work order names none
  credential_expires_at: "2026-12-01T10:41:40.757Z"   # when the access of the run ends, as the agent reports it, or "not reported"
  model_requested: claude-sonnet-5-5
  model_reported: claude-sonnet-5-5  # only if the result names exactly one model; otherwise "not reported"
  parameters: {max_turns: 30, allowed_tools: [Read, Edit, Write, Glob, Grep], restricted: true, permission_prompts: none}
  usage:                             # "not reported" if the run left no result; then nothing is known, not zero
    billing: subscription            # subscription | api | none (the test adapter)
    source: reported by Claude Code in the job   # not confirmed by the provider
    models:                          # every model the result reports, with its tokens per kind, or "not reported"
      claude-sonnet-5-5: {input: 8, output: 387, cache_creation: 6534, cache_read: 71932}
    tokens: {input: 8, output: 387, cache_creation: 6534, cache_read: 71932}   # the totals; each kind may be "not reported"
    estimated_cost_usd: 0.0372       # the estimate of the agent's tool, or "not reported"; not a price and not a payment
    billed_cost_usd: null            # null: a run under a subscription has no cost of its own
    turns: 3                         # or "not reported"
  report: ok                         # ok | missing (no report artifact) | invalid (a report or result that cannot be read)
  terminal_reason: completed         # why the agent stopped, in the word of the agent, or "not reported"
  session: e6688ffc-…                # identifier the agent reports, or "not reported"
  platform_run: {id: "45472727831", url: "https://github.com/…/actions/runs/45472727831"}
package: {sha256: "…", files: [src/trusscalc/forces.py]}   # or "none"
implementation_commit: "<40 hex>"  # commit the core wrote to the task branch from the package, or "none"
```

A run record of a correction attempt or restart (RC-015, proposed) repeats `attempt` and `after` from its work order.

**Usage.** A value the agent did not report is `not reported`, and `not reported` is never zero: a reported `0` stays `0`, and a run without a result has `usage: not reported` as a whole. A value that cannot be a count (a negative number, a text, a fraction of a token) is `not reported` too. With `report: missing` or `report: invalid`, every field of the agent is `not reported`. `credential_expires_at` and `terminal_reason` are copied from the result if they have the form of a time and of a short name, and are `not reported` otherwise; neither decides the outcome of the run. Run records written before Draft 6 have no `credential`, no `report`, no `credential_expires_at` and no `terminal_reason`, and their `usage` has the fields `tokens`, `cost_usd` and `cost_is_estimate`; they stay valid, and the two forms of `usage` are never mixed in one record.

Reason codes: `none`, `start_failed`, `time_limit`, `turn_limit`, `agent_error`, `package_rejected`, `cancelled`. Outcome `completed` has reason `none`; `failed` and `interrupted` never do (IR-005).

A run record exists only when the end of the run is confirmed. The life of a run in records:

| Situation | Records |
| --- | --- |
| Work order written, run may be active | work order, no run record. The run counts as open; no second run starts for the task (FR-067). |
| Run ended, `completed` | run record |
| Run ended, `failed` or `interrupted` | run record and a blocker |
| Start refused by the platform | run record with outcome `failed`, reason `start_failed`, and a blocker |
| Start refused by the limit of runs of the task (not reviewed) | a blocker with reason `run_limit` and `run: none`; **no work order and no run record** |
| Start refused by the budget of the plan (RC-015, proposed) | a blocker with reason `budget_exceeded` and `run: none`, on which the plan pauses; **no work order and no run record** |
| Verification of a task of a plan failed, attempts left (RC-015, proposed) | an evidence record with `result: failed`, **no blocker**: the next correction attempt follows with its own work order (`attempt`, `after`, `continues`) |
| Verification of a task of a plan failed, no attempt left (RC-015, proposed) | an evidence record with `result: failed` and a blocker `attempts_exhausted` (event `{kind: attempts_exhausted, ref: PLN-…}`), or `run_limit` if the limit of runs of the task ends it first |
| Status of the run cannot be established | a blocker with reason `status_unknown` that names the run and the work order; **no run record**. The run stays open until its end is confirmed. |

**Evidence** (`evidence/EV-…/`), four files (DR-022, DR-025, ADR-0004)

| File | Content |
| --- | --- |
| `evidence.yaml` | the fields below |
| `result.json` | the result file of the verification run, unchanged; schema `factory/result/1`, defined in [github-and-ci.md](github-and-ci.md), section 4.3 |
| `bundle.jsonl` | the bundle of the attestation |
| `trusted_root.jsonl` | the trusted root, taken by the core from GitHub |

```yaml
task: TASK-0001
work_order: WO-…
agent_run: RUN-…
implementation_commit: "<40 hex>"
base_commit: "<40 hex>"
test_state: "sha256:…"
verification:
  run: {id: "…", url: "…"}
  definition: .github/workflows/verify-trusted.yml@<commit of the default branch>
  environment: {runner: ubuntu-24.04, python: "3.14.0"}
  seeds: none                        # or the seeds used
result: passed                       # passed | failed | not executable
attestation: {verified: true, signer_workflow: "…", repository_id: "…"}
```

**Blocker** (`blockers/BLK-….yaml`) (DR-027)

```yaml
reason: {code: time_limit, text: The run ended at its time limit of 20 minutes.}   # codes: the reason codes of a run, status_unknown, verification_failed, verification_not_executable, rule_missing, base_moved, run_limit, budget_exceeded, attempts_exhausted (the last two RC-015, proposed). Invalid records are reported, never recorded as a blocker on the same branch (ADR-0006)
affects: {task: TASK-0001, run: RUN-…}   # run may be "none"
event: {kind: run_ended, ref: RUN-…}   # kinds: run_ended, start_refused, status_unknown, verification_failed, verification_not_executable, rule_missing, base_moved, run_limit, budget_exceeded, attempts_exhausted
```

A blocker `run_limit` (not reviewed) has `run: none`, because no run exists; its text names the task, the limit, the count and the approval, and its event is `{kind: run_limit, ref: APR-…}`, the approval whose count is used up. A blocker `budget_exceeded` (RC-015, proposed) has `run: none` as well; it affects the task that would have started, its text names the budget of the plan and what its runs have used, and its event is `{kind: budget_exceeded, ref: PLN-…}`, the plan that pauses on it: no task of that plan starts until a human decides it (`retry` tries again, against the plan as it then is; `abandon` ends the task).

A blocker `attempts_exhausted` (RC-015, proposed) names the run whose verification failed last; its text names the plan, the attempts it allowed and the run, and its event is `{kind: attempts_exhausted, ref: PLN-…}`. `retry` lets one more attempt start, `abandon` ends the task.

**Plan control** (`plan-controls/PLC-….yaml`; RC-015, ADR-0019, proposed; added on 13 Dec 2026, not reviewed). Written with the recording key by `factory plan pause` and `factory plan resume`, at the word of a person at the terminal. The latest control of a plan says whether it is paused: while it is, nothing of the plan starts and nothing of it is merged. The record makes nothing happen; nothing resumes a plan by itself.

```yaml
plan: PLN-20261213T100000Z-1a2b3c
action: pause                        # pause | resume
reason: The owner wants to read the first change before the rest runs.
```

**Stop** (`stops/STP-….yaml`; issue #151, [ADR-0024](../adr/ADR-0024-recorded-reason-of-a-stop.md); added on 26 Dec 2026, in the shipped gate since 29 Dec 2026, not reviewed). Why a `plan run`, or the run of a single task, stopped, written by the core with the recording key. It names a `plan` or a `task`, never both. `code` is a code of command-line.md, section 4.4, the code of a refusal, or `ended_without_answer` for a process that was killed. `state` is one word for what the next step depends on: a stop with the same reason in the same state as the last one of the plan or task is not written again. The record permits, stops and resumes nothing, and no rule reads it. **A gate that does not know the kind refuses every merge of the branch**, so the core writes it only where its own rule and the gate of the project, in the clone and on `origin`, know it; before that it keeps a note in its state folder (command-line.md, section 4.7). A **core** that does not know the kind (v0.4.0 and older) refuses to read the branch as well, on every machine: so does the core that `public-view.yml` pins (github-and-ci.md, section 15), until the pin names a commit that knows it.

```yaml
plan: PLN-20261213T100000Z-1a2b3c    # or task: TASK-0001
code: main_ahead
text: the local main has 1 commit that origin does not have; it is not moved, and nothing of it is thrown away
next: git log --oneline origin/main..main
state: "sha256:…"
```

**Role run** (`role-runs/RR-….yaml`; RC-016, [ADR-0020](../adr/ADR-0020-project-agent-teams.md), proposed; added on 15 Dec 2026, not reviewed). Written by the core with the recording key when a reviewing role of the plan's team worked on the change of an Implementer's run. It names the inputs the role was given, each by kind, reference and the state of the text, so that what the role saw is on record; the model asked and reported; the credential by its name, never the key; the records it wrote; its usage in the form of a run record; and how it ended. A role run `failed` left no review and names the reason (an answer outside the forms, or a finding on a path the diff does not touch). *Changed on 15 Dec 2026 after the live acceptance, not reviewed:* the answer of the model is read tolerantly in its form (in a code fence, after prose, as JSON or YAML, the verdict in any case, `changes requested` or `changes-requested`, a path with backslashes, with `./`, absolute inside the checkout or with a trailing `:12`, `:12-20` or `#L12-L20`, which is dropped) and strictly in its meaning (any other verdict, any path the diff does not touch and any severity outside the forms still fail); an answer that is no review goes back to the same model once with the problem, and `usage` then holds both calls (`turns: 2`, the tokens and the estimate added), which count toward the budget of the plan; `estimated_cost_usd` is the cost of the reported tokens at the list price of the reported model (`src/factory/model-prices.json`), `not reported` for a model without a price; the raw answers of a failed role run are kept, unsigned and never committed, in `%USERPROFILE%\.factory\role-outputs\RR-….txt`, which the step of `plan run` and `plan status` name.

```yaml
role: reviewer                       # a reviewing role of the catalog
plan: PLN-20261213T100000Z-1a2b3c
task: TASK-0003
run: RUN-20261124T201503Z-3f9a0c     # the Implementer's run whose change was reviewed
head: "9a0b1c2d3e4f5a6b7c8d9e0f1a2b3c4d5e6f7a8b"
adapter: openai-messages
provider: openai
credential: FACTORY_REVIEWER_KEY     # the name of a variable or the path of a file, never the key
model_requested: gpt-5
model_reported: gpt-5
inputs:                              # exactly the scope of the role; never the trace, the run record or the work order
  - {kind: task, ref: TASK-0003, state: "sha256:…"}
  - {kind: tests, ref: TASK-0003, state: "sha256:…"}
  - {kind: diff, ref: "3f2c1a9b…..9a0b1c2d…", state: "sha256:…"}
  - {kind: evidence, ref: EV-20261124T203000Z-0d1e2f, state: "sha256:…"}
outputs: [REV-20261124T204500Z-5e6f7a]
usage: {billing: api, source: reported by the provider, models: not reported, tokens: {input: 5120, output: 310}, estimated_cost_usd: 0.03, billed_cost_usd: null, turns: 1}
started: "2026-11-24T20:44:10Z"
ended: "2026-11-24T20:44:52Z"
outcome: completed                   # completed | failed (then `reason`)
```

**Review** (`reviews/REV-….yaml`; RC-016, ADR-0020, proposed; added on 15 Dec 2026, not reviewed). The findings and the verdict of a reviewing role on the head of a change, written by the core after it checked the answer. A finding names a path of the diff or `none`. The verdict is `changes_requested` exactly when a finding is `blocking`; `should` and `note` inform. A review approves nothing: `ok` is one criterion of grade 1 among ten, `changes_requested` makes the change grade 2 and, within `attempts.max`, starts a correction attempt that carries the findings (FR-187; built with the Reviewer).

```yaml
role: reviewer
role_run: RR-20261124T204410Z-4d5e6f
task: TASK-0003
run: RUN-20261124T201503Z-3f9a0c
head: "9a0b1c2d3e4f5a6b7c8d9e0f1a2b3c4d5e6f7a8b"
evidence: EV-20261124T203000Z-0d1e2f
findings:
  - {severity: should, path: src/trusscalc/forces.py, text: The sign convention is not named in the docstring.}
verdict: ok                          # ok | changes_requested
```

**Run of the General Manager and its proposals** (`runs/GMR-….yaml`, `proposals/PRP-….yaml` under `%USERPROFILE%\.factory\general-manager\`; RC-017, [ADR-0021](../adr/ADR-0021-general-manager.md), proposed; added on 15 Dec 2026, not reviewed). Files of the human's state with the form of records (schemas `factory/gm-run/1` and `factory/proposal/1`), not records of a project: unsigned, read by no gate and no project, safe to delete. The run names the one input the General Manager was given (the candidates the core found in the open projects of the portfolio, as text, by its state; none when nothing was asked), the model asked and reported, the credential by its name, the limits of the run, its usage, the candidates left out and why, among them each project whose confidentiality is not `open` (issue #195), and how it ended (`completed`, `refused` when the answer named what the candidates did not name, `over_limit` when the reported cost exceeded the limit, `nothing_to_propose` when the portfolio held no candidate). A proposal names its run, the project (or none for a fact about the portfolio itself), its kind, its rank (1 first), the fact the core found, the reason of the model, since when the fact holds, the links to the records and the command the core prepared; `state` is `open` or `dismissed` with the time.

```yaml
schema: factory/proposal/1
id: PRP-20261215T080012Z-7a8b9c
created: "2026-12-15T08:00:12Z"
by: factory
run: GMR-20261215T080000Z-6f7a8b
project: trusscalc
kind: approval                       # what waits: approval | decision | blocker | budget | review | setup | session | portfolio
rank: 1
fact: the change 9a0b1c2 of TASK-0003 has the passed evidence EV-20261124T203000Z-0d1e2f and no approval
reason: The oldest item of the portfolio; its verification passed two days ago and nothing else of trusscalc waits.
since: "2026-12-13T10:30:00Z"
evidence:
  - {kind: task, ref: TASK-0003, project: trusscalc}
  - {kind: record, ref: EV-20261124T203000Z-0d1e2f, project: trusscalc}
command: factory approve change RUN-20261124T201503Z-3f9a0c --project "C:\projects\trusscalc"
state: open                          # open | dismissed (then `dismissed: <time>`)
```

**Decision that closes a blocker** (`decisions/DEC-….yaml`) (FR-066, DR-027)

```yaml
blocker: BLK-…
decision: retry                      # retry | abandon
reason: Limit raised in TASK-0001; start once more.
```

## 7. Not defined here

How `approval-gate` checks the rule for a merge, and how a new project is set up once, before its gates are on (frame, list of signers, records branch, rules), are in [github-and-ci.md](github-and-ci.md). How records are signed and checked is decided in ADR-0005 and ADR-0006. The blocker `base_moved` is written when the default branch has moved since the work order ([github-and-ci.md](github-and-ci.md), sections 3 and 9). Commands that create these files are in the specification of the command line. The JSON Schemas themselves are written when the formats are built.

## 8. Open

- The example field values (model, limits, paths) are illustrations; the reference project defines its own.
