# Contract Between the Core and the Command Center

Status: **proposal, not approved.** Draft 1, 3 Dec 2026, written by a coding agent. It becomes normative only when the human approves it with the change request of stage A.1. It rests on research that is not reviewed (`docs/07-optimization/research/`), on the draft of RC-003, which is not approved, and on two change requests that were planned and not written when it was drafted (RC-003 Draft 5; RC-005, approval by a signed policy and a session key, approved on 6 Dec 2026). Everything that depends on them is tagged **Proposed**.

The contract is the data that a command center reads from the core of the factory: resources, the list of commands, a stream of events, and how errors look. A frontend built against it works with mock data first and with live data later, without a change to the frontend.

Files of the contract, all in this folder:

| File | Content |
| --- | --- |
| `contract.md` | this text |
| [`schemas/`](schemas/) | one JSON Schema (draft 2020-12) per resource, one for the envelope, one for an event |
| [`openapi.json`](openapi.json) | the operations of the local server (OpenAPI 3.1) |
| [`fixtures/`](fixtures/) | mock data for every schema, with empty, warning and error cases |
| [core-mapping.md](core-mapping.md) | every element against what the core delivers today |
| [ux-blueprint.md](ux-blueprint.md) | the screens and which resources feed them |
| [frontend-handoff.md](frontend-handoff.md) | what a frontend agent needs to start |
| [decisions-and-risks.md](decisions-and-risks.md) | decision register and risk register |
| [audit-stage-b.md](audit-stage-b.md) | the eight screens against stage B and the vision; capability × CLI / backend / browser (draft, 12 Dec 2026) |
| [information-architecture-stage-b.md](information-architecture-stage-b.md) | the spine Factory → Project → Intent and Draft → Task → Run → Evidence and Decision; the screens and the assistant (draft) |
| [design-brief-stage-b.md](design-brief-stage-b.md) | the brief for the mockups of five views and the proposal that extends `tokens.css` (draft) |
| [roadmap-ui.md](roadmap-ui.md) | UI.0 to UI.4 with their prerequisites (draft); the technology is ADR-0017, the actions ADR-0018, both proposed |

## 1. Hard limits

These hold for every version of the contract. A change to one of them is a change to the vision, not to this document.

1. **The core decides; the command center reads.** A resource is a projection of records and artifacts, derived by the core. The command center computes no status of its own (DR-020, DR-043, FR-161).
2. **No operation creates approval evidence.** No operation writes an approval, a rejection, a decision, evidence, a work order, a run record or a blocker. The server never holds the human key, never asks for a passphrase and never calls a command that needs the human key. In `openapi.json` every operation carries `x-writes-records: false`, and a test asserts it.
   *Amendment (RC-005, second step, 6 Dec 2026; RC-005 is approved):* one operation, `decideChange`, carries `x-writes-records: true`. It is a confirmed click of the human while a session of RC-005 is open, `Approve` or `Reject`; the server still holds no key, asks for no passphrase and computes no approval or rejection: it hands the identifier of the run, and the reason of a rejection, to the core in a process of its own, and the core signs with the session key or refuses. The test asserts that this is the only such operation. See section 4, `decision`, and IR-028 (proposed).
   *Amendment (IR-035; RC-018 and RC-019, approved 20 Dec 2026):* the operations of IR-035 are `POST` routes of the same pattern (section 4, `action`; section 13). Those of ADR-0018, points 2 and 3, start what the recording key signs (an intent, its answers, the rejection of a draft, a run, a merge, the resume and the verification of a run); those of ADR-0022 are signed with the session key of the session opened when the server started (the approval of states, of a draft and of a plan, the decision on a blocker, the close of the session) or, for the pause and the resume of a plan, with the recording key counted by the session (RC-019). Each carries `x-writes-records` as it writes; the test asserts that every operation that writes is a `POST` of IR-028 or IR-035 and that every `GET` reads. The server still holds no key, asks for no passphrase and computes nothing: the core decides, in a process of its own.
3. **The interface shows, filters and proposes.** Where a human decision is needed, the command center shows the command to run in a terminal. Approval and verification stay with the human and the signed records.
   *Amendment (RC-005, second step):* while a session is open, the command center also offers `Approve` and `Reject` for a change the policy covers, with a dialog that shows what would be signed; the command stays shown beside them (IR-021). Without a session, nothing changes.
4. **A voice command or a text command is never approval evidence.** Proposals carry the field `is_approval_evidence` with the only value `false`. No intent and no kind of proposal approves, rejects, decides or merges.
5. **Nothing secret leaves the server**, and nothing of a project that is not `open` leaves the machine. Every text passes the removal of token-like text that the command line applies (`factory.cli.output.scrub`, SR-001).

## 2. Classification

Every field, operation and event carries exactly one status, in the schema itself as `x-status`, with `x-source` naming where it comes from. A test asserts that none is missing.

| Status | Meaning | `x-source` names |
| --- | --- | --- |
| **Implemented** | the core delivers the data today | the command, file or schema |
| **Approved** | required by an approved requirement, not built | the requirement and its stage |
| **Proposed** | depends on a draft or planned change request, or on this proposal | the change request, or "this proposal" |
| **Future** | stage B or later, and not needed for a first command center | the stage |

Rules of reading: the first that applies wins, from top to bottom. "Implemented" says that the **data** exists in the core; the local server and its operations do not exist, and the server as a whole is Proposed. A container that is Proposed can hold fields that are Implemented (the overview is new, the count of waiting items is not). An approved requirement of stage C that this proposal moves forward stays Approved; that it is moved forward is the proposal.

**A field tagged Proposed is optional in the schemas** (changed on 3 Dec 2026 with command center v0): an answer may leave it out, and a frontend shows a missing field as "not available". The same holds for five fields that are Implemented and that the first live server does not ask for, because they need GitHub or another command: `pr`, `state`, `verify-trusted` and `approval-gate` of a run in `project`, and `estimated_cost_usd` in `overview`. `schema`, `resource` and `derived` of the envelope are Implemented since command center v0 and required: the server sends them on every answer. One Proposed field stays required: `is_approval_evidence`, the constant `false` of a proposal, so that its absence remains a schema error. The rule of the traffic light got one more value, `states_unreadable`, which `factory overview` uses.

See the schemas for the fields and event kinds and OpenAPI for the current operations.

## 3. The envelope

Every answer is one object, modelled on the envelope of the command line (`factory/cli/1`, `schemas/cli/envelope.schema.json`), with `resource` in place of `command` and one added member:

```json
{"schema": "factory/command-center/0", "resource": "inbox", "outcome": "done",
 "data": {}, "next": null, "error": null,
 "derived": {"source": "live", "at": "2026-12-03T09:30:00Z",
             "commits": [{"project": "trusscalc", "records": "…", "default": "…"}],
             "stale": false, "partial": []}}
```

- `outcome`, `next` and `error` have the values and forms of the command line. A test asserts that the outcomes are the same list.
- A `command` is text for a shell. On Windows it is the form for cmd, and the optional field `powershell` beside it, in `next` and in `data`, holds the form for PowerShell; it is there only where the two differ ([command line](../command-line.md), section 5, "The shell of a command"; issue #154, added on 26 Dec 2026, not reviewed). The page shows each form with the name of its shell and a copy button of its own. Where there is one form, the page takes the name of the shell from `<meta name="factory-shell">`, which the server writes into the page it serves: `cmd and PowerShell` on Windows, `bash` elsewhere. `commands` of a plan has no second form: the page does not show it.
- `data` has one schema per resource. When the outcome is not `done` or `nothing_to_do`, `data` is empty and `error` is set.
- `derived` says what the picture was made from: per project the head of the records branch and of the default branch, the time, whether the answer came from the mock or the live adapter, whether the clone was not fetched recently (`stale`), and which sources did not answer (`partial`: `platform`, `graph`, `signatures`, `use`).
- A value that a source did not report is the text `not reported`, never zero and never left out (record formats, rule 4).
- Times are UTC in the form of the records. Identifiers are always in full.

## 4. Resources

| Resource | Operation | Status of the data | Built from |
| --- | --- | --- | --- |
| `overview` | `GET /v0/overview` | Implemented per project (`factory overview --json`); across the registered projects with RC-012 (IR-030) | per project: `inbox`, `status`, `use`; the rules of section 8 of the blueprint; one adapter per registered project, the entries side by side |
| `projects` | `GET /v0/projects` | Implemented (RC-012: FR-177, IR-030) | the registry of the human, `%USERPROFILE%\.factory\projects.toml`, with what each clone says: `factory projects list --json`. A server that shows one project lists that project |
| `portfolio` | `GET /v0/portfolio` | Implemented (RC-012: FR-178) | `factory portfolio --json`: every registered project with its light, what waits, blockers, session, the last result of `doctor` and `init`; one inbox across projects; local clones only, never GitHub |
| `project` | `GET /v0/projects/{project}` | Proposed; most fields Implemented | `chain` per requirement, `status --all`, the frame |
| `inbox` | `GET /v0/inbox`, `GET /v0/projects/{project}/inbox` | Implemented per project; across the registered projects with RC-012 (FR-141, IR-030) | `inbox`; every item names its project |
| `chain` | `GET /v0/projects/{project}/chains/{requirement}` | Implemented; the member `graph` Proposed | `chain REQ-…` |
| `graph` | `GET /v0/projects/{project}/graph` | Proposed | a file of an external tool, through an adapter |
| `workflow` | `GET /v0/projects/{project}/workflow` | Implemented (FR-150, proposed with RC-007) | `workflow` |
| `verification` | `GET /v0/projects/{project}/runs/{run}/verification` | Implemented | `status`, `chain`, the evidence record |
| `activity` | `GET /v0/activity` | Implemented | run records and work orders |
| `cost` | `GET /v0/cost` | Implemented per access and model; groupings Proposed | `use`, run records |
| `environment` | `GET /v0/projects/{project}/environment` | Implemented | `doctor` |
| `commands` | `GET /v0/commands` | Implemented | the subcommands of `factory` |
| `session` | `GET /v0/session`, `GET /v0/projects/{project}/session` | Proposed (RC-005); per project with RC-012 (SR-050) | built: `factory session status --json`; a session belongs to one project, so a server of several projects answers `/v0/session` only when it serves one and `/v0/projects/{project}/session` always |
| `plans` | `GET /v0/projects/{project}/plans` | Proposed (RC-015, IR-032; added on 13 Dec 2026, not reviewed) | built: `factory plan list --json`; every plan of the project with the chain of attempts under each task, the grade of every approval, the budget used and the approvals the plan gave by itself; read-only, pause and resume prepared as commands |
| `lifecycle` | `GET /v0/projects/{project}/lifecycle` | Implemented (decision A-4 of `docs/design/vision-1.4-proposal.md`; added on 29 Dec 2026, not reviewed) | built: the records, the default branch and the draft branches, read by the core once for all tasks; no command of its own; read-only. The mock answers `fixtures/lifecycle.<case>.json` |
| `drafts` | `GET /v0/projects/{project}/drafts` | Implemented (C.1e, 24 Dec 2026; RC-013, ADR-0016) | the local branches `draft/TASK-NNNN` of the project, read by the core with `git for-each-ref`, `git ls-tree` and `git show`, and the approved drafts from the history of the default branch (issue #148); no command of its own, nothing checked out, nothing written. The mock answers `fixtures/drafts.<case>.json` |
| `draft` | `GET /v0/projects/{project}/drafts/{task}` | Implemented (C.1e, 24 Dec 2026; RC-013, ADR-0016) | the same branch of one task: intent.md, questions.md, answers.md, rejected.md and the files of the draft at its head. An approved draft, whose branch is deleted, is read at its owner commit on the default branch; a project with neither answers 404 with `not_found`. The mock answers `fixtures/draft.<case>.json`, chosen by the task (`fixtures/mock/cases.json`) |
| `job` | `GET /v0/jobs/{job}` | Implemented (C.1d, 24 Dec 2026) | the memory of the server: one of the eight long operations of IR-035 (`submitIntent`, `answerQuestions`, `startRun`, `mergeChange`, `resumeRun`, `verifyRun`, `approvePlanDraft`, `continueDraft`) the core works on for the page, or for the watcher of a session (`resumeRun`, `continueDraft`; command-line.md, section 4.5); `running`, `done` or `failed`, with the core's answer once it has ended; unknown answers 404 `job_unknown`. The mock answers `fixtures/job.<case>.json` |
| `plan-live` | `GET /v0/plans/{plan}/live` | Implemented (FR-191, C.1b-2) | the state of a plan from the records of its project (the same as in `plans`), its last activity, and beside them `process`: what this server knows of its own process of the plan, null if it started none; an unknown plan answers 404 `plan_unknown`; read-only; the mock answers its fixtures |
| `decision` | `POST /v0/changes/{run}/{approve,reject}` | Proposed (RC-005, second step) | built: the core in a process of its own, FR-174, IR-028. With a registry (RC-012, IR-030) the server finds the project by the run and refuses `run_ambiguous` when two registered projects know it |
| `action` | `POST` of the seventeen operations of IR-035 in `openapi.json` (`submitIntent`, `answerQuestions`, `continueDraft`, `rejectDraft`, `startRun`, `mergeChange`, `resumeRun`, `verifyRun`, `approveStates`, `approveDraft`, `approvePlanDraft`, `approvePlan`, `decideBlocker`, `startPlan`, `pausePlan`, `resumePlan`, `closeSession`) | Implemented (IR-035, RC-018 and RC-019, C.1c) | the answer of the core to the command of the operation, in a process of its own, unchanged: the data is that of the command line (each operation names its schema under `schemas/cli/`; `startPlan` the data of `plan-live`, through the service of plans). An operation of the owner's authority (`x-owner-authority`) is refused with `no_session` and the command for the terminal while no session is open. The eight operations that wait for the core for minutes (with C.1d `submitIntent`, `answerQuestions`, `startRun`, `mergeChange`, `resumeRun`, `verifyRun`; with issue #150 `approvePlanDraft`; with issue #139 `continueDraft`) answer `202 Accepted` with `{"job", "resource"}` as soon as the process of the core is started, and their answer is read at `/v0/jobs/{job}`; one job at a time per run or task (`job_running`, 409). The mock answers `fixtures/action.<case>.<operation>.json`, case `normal`, `refused` or `error`, for the eight as the answer of a job that is done at once |
| `proposals` | `GET /v0/proposals` | Proposed (RC-017, IR-034; added on 15 Dec 2026, not reviewed) | built: `factory gm proposals --json`, the files of the General Manager in the state of the human, across the registry; read-only, dismissing is prepared as the command `factory gm dismiss`; the proposals of the interface and of the assistant remain the server's own memory, not built |
| `ask` | `POST /v0/ask` | Proposed (RC-009) | the model provider of the assistant, which is given the answers of the reading resources; section 9 |
| `assistant` | `GET /v0/assistant` | Proposed (RC-009) | the environment of the server; the log of the assistant's use in the local state folder |
| `public` | `GET /v0/public` | Proposed | section 10 |
| `digest` | `GET /v0/digest` | Future | stage B or later |

What each resource holds:

- **`overview`**: one row per project with its traffic light, the count of waiting items, the oldest of them, counts of runs, the newest record and the estimated cost; totals per colour; and the list of exceptions, each with the rule that fired, the records it was derived from and the command a human runs. Implemented with RC-007 (FR-149, proposed): per project `summary` (decisions waiting, evidence per result, the use with its sum and the runs without estimate) and `latest_completed` (the latest merged change with its evidence), and `activity`, every record as an event with its project, task, run and stage. `summary` also counts the records per kind and sums the durations of the runs. Mission Control, the palette, the inspector and the bottom panel with its timeline are drawn from these fields.
- **`projects`** (built with RC-012): the registry of the human and, per registered project, its reference (identifier, repository, confidentiality, folder, and `registry` as its source) with whether its clone could be read and, if not, why. The frame, the version of the factory and the hash of the shipped files of the first draft are not built; nothing asked for them.
- **`portfolio`** (built with RC-012, FR-178): the data of `factory portfolio --json`: per registered project the traffic light with its rule, what waits, the open blockers, the counts of runs, the last activity, the session, and the last result of `factory doctor` and `factory init` with its time as each stored it in the state of the human; the projects that could not be read under `errors`; one inbox across projects whose items name their project; totals; the newest records as events with their project. From the local clones only; GitHub is never called.
- **`project`** (the HUD): the frame; every requirement with its tasks and their derived status; the rows of `status`; a summary of what the factory did; and whether a graph of the code exists.
- **Runs and tasks while the work goes on** (issue #149, 26 Dec 2026, not reviewed; optional fields): in `project` and `workflow` every run and every task has `next` (section 4.8 of command-line.md) and `job`; every run also has what its work order fixed (`plan`, `attempt`, `ordered`, `limits`, `branch`), `agent_job`, `not_yet` (why its commit, evidence or approval is missing) and `github`. An item of `inbox` and the resource `draft` have `job`.
  - `job` is the job or the process of a plan of this server that works on it now, started by a click or by the server itself, or null: `job`, `operation`, `started`, `plan`, and `blocks`, the operations the server or the core would refuse meanwhile (`job_running`). The page disables these and says why.
  - `github` is what GitHub said last (section 7): the pull request with its state and head, the two required checks, `at`, `stale` with `age_seconds`, and `text`, the reason when something is not shown. A pull request counts only if its head is a branch of the repository of the project itself (a fork may use the same name). Checks are shown only for the commit the run record names; at another head `text` says so and `checks` is null. The job of the agent counts only if the core can have started it: a dispatch in this repository, on the default branch, not before the work order. Every address is one of the project on github.com, or null.
  - It is information. No record holds it and no rule reads it; `phase` and `next` come from the records alone (FR-164). The public view holds none of `next`, `job`, `agent_job` and `github`.
- **`inbox`**: the items of the command line, unchanged (since issue #148 also `approve_plan` and `run_plan`, which name their `plan`), each with the project, the time it started to wait, and whose decision it is.
- **`chain`**: the tree of the command line, unchanged, and the same content as nodes and links. A node of a record says who signed it and whether the core verified the signature in this derivation: `verified`, `invalid`, `not checked`, or `not a record`.
- **`graph`**: nodes and links of the code, with the tool, its version, its options and the commit it was made from. `model_calls` is always `false`: the adapter accepts only a graph made without a model.
- **`workflow`**: every task of a project, grouped by requirement, with the seven stages of the work on it. Each stage has the state the core derived (`completed`, `active`, `waiting`, `blocked`, `failed`, `not yet supported`), a reason, the records it was derived from and, where the human can act, the command and the key it needs. Beside the stages: the blockers of the task with the stage each one stopped, and every run with agent, models, times, duration, use if reported, and its trace of records. `agents` lists the agents the records name: the coding agent of each run record and the verification of each evidence record. The server adds the project and nothing else; the frontend draws the states and makes none (command-line.md, section 4.3).
- **`lifecycle`** (29 Dec 2026, not reviewed; FR-120, FR-161): every task of the default branch, and every draft on its way there, with the nine links of its chain in the order `intent`, `requirement`, `plan`, `code`, `tests`, `results`, `review`, `approval`, `merge`. No new record: each link is read from what `chain`, `plans`, `workflow` and `drafts` are read from. The rules follow the core: the latest run of the task counts.
  - `state` says whether the record of the link is there, and nothing about how it ended: `recorded`; `not_yet` (its record is still to come); `absent` (there is none and none will come: a task written by hand has no intent, a task without a plan has no plan and no review, a change was merged without it); `stale` (it is there and no longer counts); `invalid` (it is there and cannot be read or trusted); `planned` (the product has no source for the link). `reason` says why for every state but `recorded`.
  - How it ended is `result` of an entry, the word of the record: a failed run is `recorded` with the result `failed`. A page shows both and derives none.
  - `current` holds what belongs to the latest run or the current state, for `review` one entry per reviewing role; `history` every other entry, oldest first. A link that is `not_yet`, `stale` or `invalid` can have a `current` entry, as an open run has; the state says that it does not count.
  - `planned` of a link names its parts that no record holds: the owner's own assessment (`review`), who merged and the result of `approval-gate` at the merge (`merge`). Today each of the nine links has a source, so no live answer has the state `planned`; the fixture `lifecycle.warning.json` has one, for the page.
  - `signer.kind` is `human_key`, `session` or `plan_grade_1`, from the grade of the record and the role of the key that signed its commit. The name of the signer is not in the answer. `requirement`, `plan` and `tests` carry the approval of their states with its signer; the link `approval` is the approval or the rejection of the change.
  - `estimated_cost_usd` is there for a run and for a review, whose records hold it; null if none was reported.
  - An invalid records branch is no state of a link: as for every resource the outcome is `environment` or `refused`, with no data.
- **`verification`**: for one run the two required checks, each evidence with its result, test state, attestation and the run of the platform, the approval if there is one, and the phase.
- **`activity`**: for each run its phase, outcome, start and end, the reason of its end, its limits, the agent, the requested and reported model and the run of the platform. Progress inside a phase does not exist and is not planned.
- **`cost`**: the rows of `use`; the same grouped per task and per merged change; always with the label `estimate, not billed`. Budget (FR-144) and human time (FR-145) have their place and are null.
- **`environment`**: the checks of `doctor`.
- **`commands`**: every subcommand with its usage, the key it needs, the kinds of record it writes, and how the command center offers it: as text to copy, never as a call.
- **`session`** (rewritten with the second step of RC-005, 6 Dec 2026): whether a session is open, its identifier, until when, how many approvals are left, why it ended if it did, with C.1d the bounds of the policy flat beside them for the page (`count` as used and max, `approves`, `projects`, `budget_per_plan_usd`, `max_hours`, `max_approvals`; null or empty while no session is open), and the clause of the policy the grant names (hash, tasks, hours, approvals; with RC-015, proposed, also what it approves and for which plans; with RC-018 and RC-020 the kinds `states`, `plan`, `decision` and `plan-control` of ADR-0022, the projects, the budget per plan, and the bounds of FR-171: at most twelve hours and fifty approvals, four and ten when the policy sets none) if the head of the default branch holds that file; with RC-015 the plans the grant names, whose routine changes the core approves by itself in this session. Never the key. Read only: `factory session status --json`.
- **`plans`** (RC-015, proposed; IR-032): every plan of a project as `factory plan list --json` answers it: the goal, the approval of the plan, the attempts allowed per task, the budget and what the runs used of it, whether the plan is paused and by what; per task its purpose, the tasks it follows, its derived status, the phase of its latest run and under it the chain of attempts (run, attempt, the run it followed, outcome, verification, the approval of its change with its grade and whether the core or the human signed it); the approvals the plan gave by itself (grade 1) as an audit list the frontends show after the decisions; and the commands `plan pause` and `plan resume` as text to copy. Since issue #148 also `state` (code, text, next step, whether the owner acts next, whether the plan can run or be approved; the codes are in command-line.md, section 4.6), `last_activity` and per task `waits_for`; since issue #151 also `last_stop`: why the last process that followed the plan stopped (code, text, next step, time, and the record `stop`, null while only this machine knows it; proposed with ADR-0024). The tasks of `workflow` carry the same field for a single run, until the task goes on; the public view carries recorded stops only, without the next step. With RC-016 (proposed; IR-033, added on 15 Dec 2026, not reviewed) also the team of the plan as the rules chose it (each role with its name, its specialisation, the reason and whether the factory runs it), under each attempt the reviews of its head (role, verdict, findings with severity, path and text, the role run and the model it reported) and the count of role runs in `used`; all read-only, the frontends configure no team and write no review. The contract carries no operation that pauses or resumes a plan: IR-028 allows one write, the decision on a change, and nothing that starts or stops a run (section 6).
- **`plan-live`** (FR-191; C.1b-2, 20 Dec 2026; reshaped with issue #148, 26 Dec 2026): `state`, `last_activity` and `last_stop` are those of the plan in `plans`, read from the records (FR-164): the same after a restart of the server, and for a plan the terminal or another server runs. `process` is what the service of plans of this server remembers of the process it started last for the plan, and is never the state: `running`, when it started and ended, why `plan run` stopped, the newest record written since its start, and the error of the core; null if this server started none. The answer of `startPlan` has the same form with `state` null: no record is read for it. Read only. When the server stops, the service asks the core to pause every running plan, with the server's terminal as the terminal of the pause.
- **`drafts`** (C.1e, 24 Dec 2026): every draft of the project, one entry per local branch `draft/TASK-NNNN`, as `{task, branch, state, created}`. `state` is `drafting` while the drafting agent is due (its questions, or the draft after the answers), `questions` while its questions wait for the owner, `ready` while a draft waits for the decision of the owner, `rejected` after a rejection until the next draft (or for good after the third), and `approved` once the task is on the default branch. Since issue #148 also `waits_for` (`drafter`, `owner` or null) and `merged`: the core deletes the branch after the merge, so an approved draft is read from the default branch, from the owner's commit `Draft of TASK-NNNN approved` and its merge commit, as `{commit, pull_request, plan}`. The number of the pull request is the one in the subject GitHub gives the merge commit; no record holds it, GitHub is not asked, and it is null where the subject does not say it. Whether a job of the drafting agent runs right now is on no branch: `drafting` means that it is due or at work. `created` is the line `created` of intent.md. A branch whose intent cannot be read is listed under `unreadable` with the reason. Read only.
- **`draft`** (C.1e, 24 Dec 2026): one draft with the fields of its entry in `drafts` and `head` (the commit read), `requirement` (the one the draft adds), `rejections`, `phase_due` (`questions` or `draft`: what the drafting agent does next; null while it is not due), `intent` (the text the human typed, without the header), `questions` (each numbered question of questions.md as `{number, text, assumption, answer}`: `assumption` is its line `Assumption if not answered:`, `answer` the item of the same number in answers.md, null where the answers are not numbered), `answers` (the whole text of answers.md, or null) and `content` (null while the branch holds no draft; else `{requirements, tasks, tests, plan}`, each file as `{path, text}` at the head of the branch, `plan` null unless the draft is a plan). Since issue #150 (W12) also `plan`: null, or for a draft that is a plan of several tasks what the human approves with it, `{plan, goal, tasks, attempts_max, budget, team}`, each task with its purpose, the tasks it follows and its allowed paths (FR-181). Read only: the answers go through `answerQuestions`, a rejection through `rejectDraft`, the approval through `approveDraft`, and through `approvePlanDraft` if the draft is a plan: `POST /v0/projects/{project}/drafts/{task}/heads/{head}/plans/{plan}/approve` names the draft and the plan the page showed, and the core refuses a draft that holds another plan. Both approvals carry in their path the `head` of this resource, the commit the human read; the core refuses `draft_moved`, with nothing merged, pushed or signed, if the branch is at another commit by then.
- **`job`** (C.1d, 24 Dec 2026): what the server knows of one long operation it started for its page: the job, the operation, `running` while the process of the core lives, `done` once it answered (a refusal of the core is a done job whose answer carries it), `failed` only when the process could not be started or gave no answer; when it started and ended; and the answer, null while it runs, then the envelope of `action` as the route answered it before. Jobs live in the memory of the server and end with it: a job whose process still runs when the server stops is lost to the page, the process of the core runs on and writes its records as it would from the terminal. The page asks every two seconds.
- **`decision`** (the second step of RC-005): the answer of the core to a confirmed click on `Approve` or `Reject` for the change of a run while a session is open: run, task, head commit, the record written (an approval or a rejection), the evidence it covers and the pull request. The only resource behind a `POST` that leads to a record. A rejection carries the reason the human typed, at most 500 characters, and is signed with the session key under the same checks as an approval (RC-005, O-8 as the human corrected it on 6 Dec 2026).
- **`ask`** (Proposed with RC-009): the answer of the assistant to one typed question as plain text, the view it named if the server accepted it, whether the answer was cut at the limit of tokens, the project the answer is about, and the use of the question: model, input and output tokens, rounds of tools, and whether the use was logged.
- **`assistant`** (Proposed with RC-009): whether the assistant is configured, the model it would ask, how to set it up if it is not, and the sums of its use per model, each with an estimate where the list price of the model is known and `null` otherwise. Never the key and never a part of it.
- **`proposals`**: what the General Manager proposed across the registered projects (RC-017, IR-034, proposed): ranked, each with the fact the core found, the reason its model gave, links to the evidence, the command the core prepared, and a state (`open` or `dismissed`); with the last run. The page shows every command as text, `factory gm dismiss PRP-…` included. The same resource is meant for what the interface or the assistant proposed (origin `interface`, `assistant`; not built). A proposal is not a record of the factory, is not stored on the records branch and is never approval evidence.

## 5. The project identifier

A project is named by the field `project` of its frame (pattern `^[a-z0-9][a-z0-9-]*$`). The command center refuses to list two projects with the same identifier. The folder of a project is a field of the local view and is never an identifier and never public.

## 6. Commands

The contract carries no command that changes the state of a project. It carries the **list** of the commands of the core (`commands`), so that an item of the inbox, an exception or a proposal can show the exact command, as the command line does in its line "Next:".

To dismiss a proposal, run the prepared command `factory gm dismiss PRP-…` in a terminal (IR-034).

`POST /v0/ask` (RC-009, section 9) sends a question to the assistant. The core logs one line of usage in the local state folder.

Whether the command center may ever start what the recording key may do today (`run`, `resume`, `verify`, `merge`) is not part of this draft. If it is wanted, it needs its own decision; the place for it would be an operation that calls the same function as the command line and is refused wherever the command line would refuse.

**Conflict with an approved requirement.** FR-162 (stage C) requires that approvals, rejections and answers can be given in the command center, and IR-021 that every such action has an equivalent command. Hard limit 2 excludes this for the command center described here. The contract does not implement FR-162; [decisions-and-risks.md](decisions-and-risks.md), D-4, says what the human has to decide.

**The resource `graph` in command center v0** (FR-165, proposed with RC-006, added on 4 Dec 2026). The core reads `graphify-out/graph.json` in the project folder (`src/factory/code_graph.py`, the subcommand `factory graph`). The file is written by Graphify, PyPI package `graphifyy`, tried with version 0.9.125 and the option `--code-only`; nobody but a human runs it, in a container without a provider key. The reader takes `graph.schema_version` 1 only and refuses a file in which a link has another `_origin` than `ast` or a node has one that is neither `ast` nor absent. The mapping: `file_type` of a node is its `kind`, `source_file` its `file`, `confidence` of a link its `provenance`. `origin.commit` is there only if the human wrote the commit into `graphify-out/commit`; the file of the tool does not name it. An answer carries at most 2,000 nodes and 6,000 links and says `truncated` otherwise.

**The public view in command center v0** (FR-166, proposed with RC-006, added on 4 Dec 2026; FR-194 and ADR-0017 with C.1d) is not the closed projection of section 10 but a static, read-only snapshot of the command center: `factory export --public FOLDER` writes the built page of the one frontend with its script and its stylesheets written into it, `window.FACTORY_READ_ONLY` and, as `window.FACTORY_DATA` keyed by the path of each resource after `/v0/`, the answers of `overview`, `inbox`, `portfolio`, `projects`, `project`, `graph`, `workflow`, `lifecycle` (without the open drafts), `plans`, `session` (closed), `plan-live` per plan (its state from the records, no process), `proposals` (empty) and of the chain of every requirement, with `derived.source` `export`; the same answers lie beside it under `data/`. The page holds no token and loads nothing from a server. The answers are derived without the folder of the project, every command, with its form for PowerShell, and every next step is taken out of them (RC-007, proposed), and everything is scrubbed of what has the form of a secret. It holds more than section 10 allows: reasons, statements of requirements and identifiers of records. That is why it is refused for every project that is not `open`.

## 7. Event stream

`GET /v0/events` is a stream of Server-Sent Events. Each event is one object of `schemas/event.schema.json`, in the form of CloudEvents 1.0: `specversion`, `id`, `source`, `type`, `time`, `subject`, `data`.

- **An event carries no state.** It says what changed (`type`, `subject`) and which resources to fetch again (`data.refetch`). The resources are the only truth; a client that ignores the stream and polls sees the same picture.
- **`id` is a number that only grows.** A client that reconnects sends `Last-Event-ID`; the server sends what was missed, or `stream.reset`, after which the client loads every resource again.
- **One stream per client**, for all projects; `source` names the project.
- The server sends a comment line as keep-alive; `204` ends the stream.

Kinds of event: `record.added`, `check.changed`, `run.phase_changed`, `task.status_changed`, `inbox.item_added`, `inbox.item_resolved`, `light.changed`, `graph.updated`, `session.changed`, `proposal.changed`, `stream.reset` (all Proposed), `digest.ready` (Future).

Where events come from in the live adapter: the server looks at the heads of the local branches, at its own jobs and at what the core last read of the checks of the platform, at an interval, and compares. Nothing in the core emits events. The interval is the "documented update interval" of IR-024.

**What command center v0 does** (IR-026, proposed with RC-006, added on 4 Dec 2026): every 5 seconds the server compares the commits of the local default branch, of the records branch and of `origin/main`. When one moved it sends one event `stream.reset` with `refetch` naming the overview and the inbox; the frontend then fetches again the screen it shows. It sends no finer kind of event and keeps no events, so `Last-Event-ID` is not used: the browser reconnects by itself, and the frontend fetches again when the stream is back. Between events the server sends a comment line.

**Since issue #149** (26 Dec 2026, not reviewed) the same event is also sent when a job or the process of a plan of this server starts or ends, when the reason of a stop is noted on this machine or the process that held the lock of the project died, and when GitHub says something new about an open run. The server itself still never calls GitHub (IR-025): it starts `factory look --json`, a process of the core that only reads, every 25 seconds per project, however many pages are open. It does so only in a server started with `--session` while its session is open, while a page listens to the stream, and `look` asks GitHub nothing while no run is open. When GitHub does not answer, the next looks come after 1, 2, 4, 8 and 10 minutes, after a rate limit after 8 and 10; what was read stays, marked `stale` with its age. Without a session `github` says why nothing was asked.

## 8. Error model

The outcomes of the command line are the classes; the transport status is added.

| `outcome` | Meaning | HTTP status |
| --- | --- | --- |
| `done` | the resource | 200 |
| `nothing_to_do` | the resource, and it is empty for a reason `next` names | 200 |
| `usage` | an identifier matches nothing, or a parameter is malformed | 404 or 400 |
| `refused` | a rule of the factory or a hard limit of this contract | 409 |
| `environment` | the project, a tool or the configuration is not as needed | 503 |
| `platform` | GitHub did not answer or answered in a form the core does not read | 502 |
| `interrupted` | not used by the server | – |

`error.code` is the stable code of the core where the error comes from the core. Three states are not errors and a screen has to tell them apart: **empty** (`nothing_to_do`), **stale** (`derived.stale`), **partial** (`derived.partial` not empty; the data from the sources that answered is still returned).

## 9. Assistant questions

FR-170 and IR-027 cover typed questions. Questions never create approval evidence.

- **`POST /v0/ask`** takes `{question, conversation, view}`: a question of at most 2,000 characters, the earlier questions and answers of the page, and the address of the view on screen. The server answers it only if `Host` is its own loopback address, `Origin` is its own page and the header `X-Factory-Ask: 1` is there, so that no other page can send one (403 otherwise); the body has at most 16 KiB (413), and at most 10 questions per minute are taken (429). The answer is the resource `ask`.
- **The model may call a closed list of eight tools.** Seven read: `overview`, `workflow`, `inbox`, `chain`, `use`, `graph_summary`, `record`, each one answer of the adapter that the screens use. One, `navigate`, names a view, which the server accepts only if it has the form of an address of the frontend. A question ends after at most five rounds of tools. No tool approves, signs, writes a record, merges or calls GitHub, and text of a record is data that can add none (hard limits 2 to 4).
- **A question that asks for an approval** is answered in words by the model, with the outcome `done`.
- **`GET /v0/assistant`** returns the resource `assistant`. Without the key, `configured` is `false`, and `POST /v0/ask` answers with the outcome `environment` and the code `assistant_not_configured`.
- **The form of access** is the draft ADR-0012: an API key of the assistant's own in the variable `FACTORY_ASSISTANT_API_KEY`, read by the server when it starts, never sent to the browser and never written anywhere.
- **What goes to the model is a projection:** the answer of a reading resource, as the screens get it and without a place on this machine: a command is given without the option that names the folder, and without its second form for PowerShell, and any other text, also the key of an entry, is cut at a path, as in the public view; the files of the graph are named from the project on (issue #154); the tool `record` returns only the fields the command center shows of a record (identifier, what, kind, time, project, task, run, stage), never the record itself.
- **Nothing of a project whose frame is not `open` goes to the model**, unless the human listed the project under `assistant_projects` in the configuration file of the user. For any other project `POST /v0/ask` answers with the outcome `refused` and the code `assistant_project_not_open`, names the setting, and sends nothing; if the level cannot be read, the code is `assistant_project_unknown`. The list is the one extension of the point above, proposed with RC-009.
- The use of the assistant is kept apart from the use of the runs, as this section asks: one line per question, with no question, no answer and no key.
- A public export holds neither operation.

## 10. Public projection

`public` is the only data that leaves the machine for a public view. Its schema forbids additional properties at every level and holds per project: name, repository, colour, the code of the rule, the commit of the records branch, five counts and the time of the last merge. It holds no folder, no reason in words, no text of a requirement or task, no identifier of a run, no cost, and no graph of the code. Only projects whose frame says `open` are in it (SR-041). The public view is a static export of this resource; there is no public server.

## 11. Versioning

- The name of the contract is `factory/command-center/0`. The `0` says "proposal"; the first approved version is `1`.
- Within a version only additions are allowed: a new optional field, a new resource, a new kind of event, a new value of `error.code`. A client ignores what it does not know.
- A removed or renamed field, a changed meaning, or a new value in a closed list a client must handle (outcome) is a new version, served under a new path prefix (`/v1/`).
- The contract has its own version, apart from `factory/cli/1` and from the record schemas. A change of the command line's `data` is a change of this contract where a resource takes it over unchanged; the test of the contract fails when the lists differ.
- The schemas of the contract live in this folder and never under `schemas/` at the root, which holds the record schemas and their tests.

## 12. Mock and live

One interface, two adapters behind it.

| | Mock adapter | Live adapter |
| --- | --- | --- |
| Serves | the files of `fixtures/` | projections derived from the core |
| `derived.source` | `mock` | `live` |
| Events | replays `fixtures/events.replay.json` | compares the branches, the jobs and the last look at GitHub at an interval |
| Validated against | the same schemas | the same schemas |

- The frontend knows only the operations of `openapi.json` and the schemas. Which adapter answers is a setting of the server.
- The live adapter calls the functions of the core that the command line calls, or the command line with `--json`; it derives no status of its own. Which of the two is a point of the draft decision record.
- Every fixture is validated against its schema in the unit suite (`tests/unit/test_command_center_contract.py`), so fixtures cannot drift. When the live adapter exists, its answers are validated against the same schemas in its own tests.
- A case selector for the mock (for example a query parameter that picks `warning` or `error`) belongs to the mock server and is not part of the contract.

## 13. The local server

- Listens on the loopback address only. It is for one person on one machine.
- Reads the local clones of the projects with the rights of the human's user. It holds no key and no token of its own; what it reads from the platform it reads through the core.
- Serves the frontend and the operations from the same origin, so that no other page can read the answers; it sends no permissive cross-origin header.
- These points are requirements for the server once it is built; nothing of the server exists.
- Proposed with RC-009 and the draft ADR-0012, as one exception to the second point: the server holds the API key of the assistant in its memory, read from the variable `FACTORY_ASSISTANT_API_KEY` when it starts. It still holds no key of the factory and no token of the platform.
- With the second step of RC-005 (IR-028): the server makes a token of its own at each start and writes it into its page; a decision is taken only with that token, from the Host and the Origin of the server, at most five per minute, and is handed to the core in a process of its own whose environment holds no path of a key. An approval carries no body; a rejection carries the reason and nothing else. The token is no key: it only tells the server that the request came from its own page of this start.
- With C.1d (24 Dec 2026): the server serves the one frontend (ADR-0017, React, built) at `/` and redirects `/next` to it; six long operations of IR-035 (eight with `approvePlanDraft` of issue #150 and `continueDraft` of issue #139) answer `202` with a job and the page reads the answer at `/v0/jobs/{job}` (resource `job`); the jobs live in the memory of the server, which holds at most one per run or task at a time; the process of a job gets the environment of every process of the core, without a key and with `FACTORY_NO_HUMAN_KEY=1`. A browser that closes its connection while the server writes is one line in the log of the server, no traceback.
- With IR-035 (RC-018, RC-019): the operations of section 4, `action`, in the same pattern: the identifiers in the path, a body only for typed text (`text` of an intent or of answers, at most 4,000 characters; `reason` and `note`, at most 500) and nothing else, at most five operations per minute together. The server starts the core with the words of the command line (with `--session` for the operations of the owner's authority) in a process of its own whose environment holds no key variable and sets `FACTORY_NO_HUMAN_KEY=1`; the text of an intent or of answers goes to the core in a temporary file (`--file`, `--answers`), never on the command line (ADR-0018). The core's answer is returned unchanged.

## 14. Open

1. Where the rules of the traffic light live. This draft assumes the core, so that `factory overview` and the command center show the same.
2. Whether the signature state of a record is checked on every derivation or kept with the commit.
3. ~~How the command center learns which projects exist (a configuration file is assumed).~~ Settled with RC-012 (9 Dec 2026): the registry `%USERPROFILE%\.factory\projects.toml` of the human, paths only, kept with `factory projects add|list|remove` (FR-177); `factory serve` without a named project serves it, one adapter per project, and sees a change of it within the update interval (IR-030).
4. One call of the core that returns all requirements of a project; today `chain` takes one.
5. The interval of the live adapter and what "stale" means in minutes.
