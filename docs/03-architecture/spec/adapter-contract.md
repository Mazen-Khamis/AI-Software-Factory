# Specification: Adapter Contract

Status: Draft 5, 28 Nov 2026, proposed by the coding agent (Claude Code) on the human's decision about the finding of the same day on re-runs, not reviewed. Draft 4, also of 28 Nov 2026, was the draft before it, proposed with work package 11 and not reviewed either. Defines the contract that [02-interfaces.md](../../02-requirements/02-interfaces.md), "Specifications Required for Stage A", asks for, for IR-001 to IR-008. Adds no scope. Follows [ADR-0002](../adr/ADR-0002-agent-execution-and-change-package.md) and [ADR-0007](../adr/ADR-0007-coding-agents-and-access.md); uses the formats of [record-formats.md](record-formats.md).

Contract version: **1**.

Changes from Draft 4, not reviewed: a re-run does change what the adapter can read, because GitHub no longer hands out the artifacts of the first attempt. A run that needs them and cannot read them has no outcome: `Unresolved`, a blocker `status_unknown`, no run record (4.3, with the finding of 28 Nov 2026; CT-17 and the list of real runs in section 8). The operations of section 2 are unchanged, so the contract version stays 1.

Changes from Draft 3, to say what the [model provider specification](model-provider.md), Draft 3, decides and what work package 11 built: the job compares the access identifier of the repository with the one of the work order before the step that holds the secret, and checks the model name (4.1, 4.2); the job checks the fields of the work order it uses, without a schema library (4.2); the report and the run record hold the new fields of use, the state of the report, and how the agent ended (4.2, 4.3, 5); `model_reported` only if the result names exactly one model (5); what was tried with Claude Code 2.1.330 on 28 Nov 2026 and what is still not tested (9). The operations of section 2 are unchanged, so the contract version stays 1.

Changes from Draft 2: only the first attempt of a platform run may run the agent, and the adapter reads that attempt only (4.1, 4.2, 4.3); Claude Code runs in restricted mode and denies every permission prompt, so project settings and hooks are not loaded (4.2); CT-17 added; the open point on `.claude/` is closed.

Changes from Draft 1: the agent's tools are restricted, not only approved (4.2); the start takes the lock before it checks (4.4); the workflow serialises runs with the same identifier and names one run as authoritative (4.1, 4.2); the end of the platform run and the final outcome are separated (sections 3 and 5); a job that ends without a report has an outcome (4.3); the limits reach the workflow as checked inputs (4.1); the instruction is passed through standard input (4.2); a refused or unresolved start has a defined result (4.4); conformance tests CT-14 to CT-16 added, CT-03 also run for real.

## 1. What the contract is

The core of the factory reaches a coding agent only through this contract (IR-001). An adapter implements it for one agent and one place of execution. Stage A has two adapters:

| Adapter | Agent | Runs the agent in | Model calls |
| --- | --- | --- | --- |
| `claude-code` | Claude Code | a job of GitHub Actions in the project repository | yes, with the human's subscription |
| `test` | none; replays prepared scenarios | the process of the core | none (IR-004) |

The Codex adapter follows after stage A under the same contract (ADR-0007).

The adapter runs in the core, in the human zone. It starts and observes the agent's job and fetches what the job produced; it never writes to a repository. Applying and checking the package and committing it to the task branch are the core's steps (ADR-0002).

Stage A assumes one core per project, on the human's machine.

## 2. Operations

The contract is a Python interface `AgentAdapter` in `src/factory/adapters/`. All operations take the run identifier that the core assigned (IR-008); none invents one.

| Operation | Input | Result | Requirements |
| --- | --- | --- | --- |
| `start(work_order)` | the work order record, already written (DR-024) | `Started(run_id)`, `StartRefused(reason)` or `Unresolved(reason)` | IR-008, FR-060 |
| `status(run_id)` | run identifier | one status of section 3 | IR-007 |
| `terminate(run_id)` | run identifier | `TerminationRequested`; whether it took effect is seen through `status` | IR-006 |
| `collect(run_id)` | run identifier of a run whose platform end is confirmed | `Collected` (section 5) | IR-005, IR-040 |
| `describe()` | – | name and version of the adapter, contract version, agent name | IR-002 |

Rules for every operation:

1. **Idempotent start.** `start` with a run identifier that already has a run returns `Started` for that same run and starts nothing (IR-008). This also holds for two requests at the same time (sections 4.1, 4.2 and 4.4).
2. **Independent status.** `status` needs only the run identifier, not anything returned by `start`. A run is found again after the core was restarted or the answer to `start` was lost (IR-007).
3. **No guessing.** If the adapter cannot establish the status, it returns `Unresolved`, never `Ended` (IR-007). `collect` is refused unless the platform end is confirmed.
4. **No writing.** No operation writes to any repository or to the records branch.

## 3. Status of a run

`status` reports the platform run. It does not decide the final outcome; that is fixed only after the package has been checked (section 5).

| Status | Meaning | The core does |
| --- | --- | --- |
| `NotFound` | no run with this identifier exists, and the platform could be asked | may start it |
| `Pending` | requested, not yet running | waits |
| `Running` | the agent works; carries the time of the start | watches the time limit (section 6) |
| `Ended(execution, reason)` | the end of the platform run is confirmed | calls `collect`, then checks the package, then writes the run record |
| `Unresolved(reason)` | the status cannot be established, for example the platform does not answer | writes a blocker `status_unknown`, starts nothing (record formats, section 6) |

`execution` is `completed`, `failed` or `interrupted`, with the reason codes of the run record in [record-formats.md](record-formats.md): `none`, `start_failed`, `time_limit`, `turn_limit`, `agent_error`, `cancelled`. The reason `package_rejected` is never reported by `status`; it arises only in section 5.

## 4. Adapter `claude-code`

### 4.1 Where the agent runs

A workflow `factory-agent.yml` on the default branch of the project repository, started by `workflow_dispatch`. Its inputs:

| Input | Content |
| --- | --- |
| `run_id` | the run identifier |
| `turns` | the turn limit of the work order |
| `agent_minutes` | the time limit of the work order |
| `job_minutes` | `agent_minutes` plus the setup margin, computed by the core (workflow expressions cannot add) |

The workflow has:

- `run-name: agent ${{ inputs.run_id }}`, so the run is found by its identifier (E1, test 1.7);
- `concurrency: group: factory-agent-${{ inputs.run_id }}`, `cancel-in-progress: false`, so two runs with the same identifier never work at the same time;
- `permissions: contents: read, actions: read`; no `id-token`, no write right (ADR-0002, ADR-0003);
- `timeout-minutes` of the job from `job_minutes`, and of the agent step from `agent_minutes`, so the platform ends the job even when the core is away (E1, test 1.8). The workflow refuses `job_minutes` above a fixed ceiling (default 120);
- the secret `CLAUDE_CODE_OAUTH_TOKEN` only in the step that runs the agent (ADR-0007);
- the repository variable `FACTORY_CREDENTIAL_ID` read in the step that reads the work order, which comes before the step that holds the secret: a job whose access identifier differs from the one of its work order ends as `start_failed` and never has the secret in reach (model provider, sections 2 and 3);
- a check that the job runs from the default branch, in the first step;
- a first step that ends the job unless `GITHUB_RUN_ATTEMPT` is `1`. A re-run of a platform run keeps its run number and raises the attempt; it is refused before the secret is in reach and runs nothing. A new execution needs a new run identifier from the core.

The event policy of the repository must allow `workflow_dispatch` for `factory-agent.yml`, started by the human only. The specification of GitHub and CI sets this together with the policy for `verify-trusted.yml` and `approval-gate.yml`.

### 4.2 Steps of the job

1. **First attempt only.** If `GITHUB_RUN_ATTEMPT` is not `1`, end at once (4.1).
2. **Claim.** Using `actions: read`, list the other runs named `agent <run_id>` and their steps. If one of them has a successful claim step, this run is a duplicate: it writes `agent-report.json` with `duplicate: true`, runs nothing else and ends. Otherwise this run's claim step succeeds and it is the **authoritative run** for the identifier. Because the concurrency group serialises the runs, no two claims are checked at the same time. A run that the concurrency group cancelled while waiting never claimed and does not count.
3. **Read the work order.** Fetch the records branch read-only and load the entry of `workorders/` whose `run` is `run_id`; check the form of every field the job uses, as the schema of the work order gives it (FR-007). The job has no schema library, so it checks these fields itself; the core has checked the whole work order against its schema before it wrote it. Check that `turns` and `agent_minutes` equal the limits of the work order, that `model_requested` matches the pattern of the model provider specification, section 4, and that `credential` equals the repository variable `FACTORY_CREDENTIAL_ID`; if one of these does not hold, or the variable is missing, end as `start_failed`. The step that runs the agent checks the model name and the turns once more before it puts them on the command line. Check out the commit the work order starts from, with `persist-credentials: false`: `continues.commit` for a correction attempt of a task of a plan (RC-015, proposed; the head of the task branch of the failed attempt), else `base_commit`.
4. **Run the agent.** Write the instruction of the work order to a file and pass it on standard input, never through shell interpolation:

   bash:

   ```bash
   claude -p --restricted --permission-prompts none \
     --output-format json --model <model_requested> --max-turns <turns> \
     --tools "Read,Edit,Write,Glob,Grep" --allowedTools "Read,Edit,Write,Glob,Grep" \
     --strict-mcp-config < instruction.txt
   ```

   `--tools` restricts which built-in tools exist for the agent; `--allowedTools` lets those run without a prompt; `--strict-mcp-config` without `--mcp-config` gives no MCP server. `--restricted` ignores user, project and local settings files, so no settings or hooks from `.claude/` in the checked-out repository are loaded; it also keeps file tools inside the working directory and refuses `bypassPermissions`. `--permission-prompts none` denies anything that would wait for a prompt. Both need Claude Code 2.1.259 or later; the workflow installs a pinned version at or above it and the report records it. `CLAUDE.md` is still read as instruction text; it cannot run anything. No shell tool is available, so the reference task of stage A must be solvable with file tools alone.
5. **Make the package.** Stage only the paths in `allowed_paths`, then `git diff --cached --binary <base_commit>` into `change.patch`. Scan it with the secret scanner named in the specification of GitHub and CI; a finding means no package and `secret_found: true` in the report. Write `manifest.json` with `run_id`, `base_commit` (the commit the agent started from: `continues.commit` or `base_commit` of the work order), the SHA-256 and size of `change.patch`, and the list of changed files.
6. **Write the report.** `agent-report.json`, in a step that runs also after a failure or a step timeout of step 4: exit code, the subtype of Claude Code's result (`success`, `error_max_turns`, `error_during_execution`) and its `is_error`, agent version, the counts of `usage` and `modelUsage` under the names the result gives them, the cost estimate, session, `terminal_reason`, `credential_expires_at`, the names of denied tools, and whether a package was made. No answer text of the model is kept; of an error, the first 500 characters of its text (model provider, section 5). The report also says whether the result could be read. When the whole job is ended by its timeout, this step does not run; section 4.3 covers that case.
7. **Upload.** Two artifacts: `change-package` (`change.patch`, `manifest.json`) and `agent-report`.

### 4.3 How the adapter maps the platform to `status`

The adapter looks only at the first attempt of each platform run (GitHub's endpoint for a given attempt), so a re-run cannot change what it sees of the run, its job and its steps. The artifacts are the exception; see "After a re-run" below. Of those, it looks at the authoritative run, the one whose claim step succeeded. While no run has claimed, it looks at the earliest run that is still queued or in progress.

| Platform | `status` |
| --- | --- |
| no run named `agent <run_id>` | `NotFound` |
| queued, or in progress before the claim | `Pending` |
| authoritative run in progress | `Running`, with the time the job started |
| completed, report says `success`, without `is_error`, exit code 0 | `Ended(completed, none)` |
| completed, report says `error_max_turns` | `Ended(failed, turn_limit)` |
| completed, report says another error, also subtype `success` with `is_error` (seen for a model name that does not exist) | `Ended(failed, agent_error)` |
| completed, the report or the result in it cannot be read | `Ended(failed, agent_error)`, with `provenance.report: invalid` (section 5) |
| completed, report says `secret_found` | `Ended(completed, none)`; `collect` then finds no package (section 5) |
| conclusion `timed_out`, or `cancelled` with the annotation for the maximum execution time, with or without a report | `Ended(interrupted, time_limit)` |
| cancelled after `terminate` | `Ended(interrupted, cancelled)`, or `time_limit` if `terminate` was sent for the time limit |
| every run ended without a successful claim, or step 3 failed | `Ended(failed, start_failed)` |
| completed or failed, but no report artifact, and no timeout | `Ended(failed, agent_error)` |
| the platform run has an attempt after the first (`run_attempt` above 1), the outcome would be read from an artifact (the six rows from "completed, report says `success`" to "completed, report says `secret_found`", the row "no report artifact", and step 3 failed), and an artifact it needs cannot be read | `Unresolved`, with the reason "a re-run replaced the artifacts of the first attempt" |
| the platform does not answer, or the answer contradicts itself | `Unresolved` |

E1 (test 1.8) saw a job timeout reported as `cancelled` with an annotation; GitHub also documents the conclusion `timed_out`. The adapter accepts both.

**After a re-run** (Draft 5, not reviewed). Finding of 28 Nov 2026, in the project `factory-stage-a-agent`: a platform run of the agent job had ended with success and uploaded `change-package` and `agent-report`. It was re-run once with `gh run rerun`. The second attempt failed in its first step, as 4.1 asks, and ran nothing. After that:

- the first attempt, its job and its steps read as before (`…/attempts/1`, `…/attempts/1/jobs`);
- the list of artifacts of the run was empty (`total_count: 0`);
- both artifacts of the first attempt answered 404 by their own identifiers;
- GitHub has no endpoint for the artifacts of one attempt (`…/attempts/1/artifacts` answered 404).

The answers are recorded in `tests/fixtures/github/agent-runs.json`, "after a re-run". So a re-run, even one that runs nothing, takes away what the outcome of the first attempt is read from. Drafts 3 and 4 said that a re-run cannot change what the adapter sees; for the artifacts that was wrong, and the adapter of Draft 4 reported such a run as `failed`, `agent_error`, which it was not.

The rule, decided by the human on 28 Nov 2026:

1. When the authoritative platform run has `run_attempt` above 1 and an artifact of the first attempt that the outcome needs cannot be read, the adapter reports no outcome. `status` returns `Unresolved` with the reason "a re-run replaced the artifacts of the first attempt", `collect` is refused, and `start` dispatches nothing (4.4, step 2). The artifacts it needs are `agent-report` and, for a run whose report says that a package was made, `change-package`.
2. The core then does what it does for every `Unresolved` (section 3): it writes a blocker `status_unknown` whose text carries that reason, and no run record. The run stays open until the human decides on the blocker.
3. A run record written before the re-run stays. The core does not ask the adapter about a run that has its run record, so nothing is written for it after a re-run.
4. An outcome that needs no artifact is not affected: `interrupted` (`time_limit`, `cancelled`) and "every run ended without a successful claim" are read from the first attempt alone.
5. An adapter that read the artifacts before the re-run may keep what it read; it does not have to ask again.

The direction of the error is safe either way: a run is lost and nothing unverified gets in. What the rule adds is that the records never name an outcome that nobody saw. Who may re-run a workflow of the project is a question of rights on GitHub, not of this contract; the human can, and the event policy does not stop them.

### 4.3a `jobs`, for the eyes only

Added on 26 Dec 2026 with issue #149, not reviewed. `jobs(ordered, repository)` says for runs that are not over whether their job is `queued`, `running`, `finished`, `failed` or `unknown`, since when, and its address, from one list of the newest platform runs of the workflow. An adapter that cannot say it answers nothing. The name of a platform run is free text, so a run counts only if it also is a `workflow_dispatch` in the repository of the project, on its default branch, and at most five minutes (two clocks) older than the work order. The answer is shown and never recorded: outcome and evidence come from `status` and `collect` alone.

### 4.4 `start`

1. Take a local lock for `run_id` in the core's working directory. Only then check `status(run_id)`. Steps 2 to 4 happen under the lock.
2. If the status is `Unresolved`, return `Unresolved` and dispatch nothing. If it is anything but `NotFound`, return `Started(run_id)` and dispatch nothing.
3. Dispatch `factory-agent.yml` with `gh workflow run` and the inputs of 4.1. If the platform refuses, return `StartRefused(start_failed)`.
4. Release the lock and return `Started(run_id)`. Whether the dispatch returns a run number is not relied on (E1, test 1.7).

The lock covers requests from the same core; the claim step of 4.2 covers everything else, such as a dispatch repeated after a lost answer.

What the core does with the results: after `StartRefused`, it writes the run record itself, with outcome `failed`, reason `start_failed`, `started: not started`, package `none` and the provenance it knows from the work order, and a blocker `start_refused` (record formats; FR-066). It does not call `collect`. After `Unresolved`, it writes a blocker `status_unknown` and no run record.

### 4.5 `terminate`

`gh run cancel` for the authoritative run, and for any run of the identifier still queued. The adapter then polls `status`. If the run is not `Ended` within the termination timeout (default 5 minutes), the status is `Unresolved` (IR-006).

### 4.6 `collect`

Download both artifacts of the authoritative run. Refuse the package if it is missing, if the manifest's `run_id` differs from the work order or its `base_commit` from the commit the work order starts from, if its SHA-256 or size does not match the file, or if the patch is larger than the size limit (default 1 MiB). `collect` returns the package or the reason it was refused, and the provenance of section 5.

## 5. Final outcome and run record

The final outcome is fixed only after collection and the core's check of the package:

> An ended platform run permits collection, but the final run outcome is established only after collection and package validation. Missing artifacts, timeouts and rejected packages have explicit failure outcomes.

| `status` | Package | Final outcome |
| --- | --- | --- |
| `Ended(completed, none)` | made, accepted by `collect` and by the core's check (ADR-0002) | `completed`, `none` |
| `Ended(completed, none)` | missing, empty, refused by `collect`, held back by the secret scanner, or refused by the core's check | `failed`, `package_rejected` |
| `Ended(failed or interrupted, reason)` | any; not applied | that outcome and reason |

The core writes the run record once, after this table has been applied. Its fields, for `claude-code`:

| Field | Source |
| --- | --- |
| `outcome`, `reason` | the table above |
| `started`, `ended` | times of the authoritative job on the platform; `not started` for `start_failed` |
| `provenance.adapter` | `describe()` |
| `provenance.agent` | `Claude Code`, version from `claude --version` in the report |
| `provenance.provider` | `anthropic` |
| `provenance.credential` | the work order, where the core wrote it from `FACTORY_CREDENTIAL_ID` at dispatch; never from the job |
| `provenance.credential_expires_at` | `credential_expires_at` of the result, or `not reported` |
| `provenance.model_requested` | the work order |
| `provenance.model_reported` | the model of the result only if the result names exactly one model; otherwise `not reported` |
| `provenance.parameters` | max turns, tools |
| `provenance.usage` | `billing`, `source`, `models`, `tokens`, `estimated_cost_usd`, `billed_cost_usd`, `turns`, as the model provider specification, section 5, defines them; `not reported` as a whole if the run left no result, and `not reported` is never zero |
| `provenance.report` | `ok`, `missing` or `invalid` |
| `provenance.terminal_reason` | `terminal_reason` of the result, or `not reported`; recorded only, the outcome is not taken from it |
| `provenance.session` | `session_id` of the result, or `not reported` |
| `provenance.platform_run` | identifier and address of the authoritative job |
| `package` | SHA-256 and files from the manifest, or `none` |
| `implementation_commit` | the core's commit on the task branch, only for `completed` |

The adapter fills only what the agent or the platform reported. A field it cannot fill is `not reported` (IR-040). Without a report, or with a report that cannot be read, all agent fields are `not reported`. The model provider specification, section 5, is the place where these fields are defined; this table only names them.

## 6. Time limit

Two layers enforce the time limit of the work order (IR-006, SR-008):

1. **The platform:** `timeout-minutes` of the agent step and of the job. This holds even when the core is not running.
2. **The core:** while a run is `Running`, the core compares the time since the start with `job_minutes`. When it is exceeded, the core calls `terminate` and waits for `Ended`; if the end is not confirmed in time, the status is `Unresolved`.

The turn limit is enforced by the agent (`--max-turns`); the number of runs per task by the core (FR-067).

## 7. Adapter `test`

The test adapter implements the same operations in the process of the core, without a model and without a platform (IR-004). It is driven by a scenario per run identifier:

| Scenario | Behaviour |
| --- | --- |
| `success` | runs, ends `completed`, returns a prepared package |
| `start_refused` | `start` returns `StartRefused` |
| `agent_error` | ends `failed`, `agent_error` |
| `turn_limit` | ends `failed`, `turn_limit` |
| `slow` | stays `Running` until terminated; with a fake clock it exceeds its time limit |
| `ignores_terminate` | stays `Running` after `terminate`; its status becomes `Unresolved` |
| `lost` | after `start`, `status` returns `Unresolved` until told otherwise |
| `no_report` | ends without report and package |
| `protected_change` | ends `completed` with a package that changes an acceptance test |
| `outside_paths` | ends `completed` with a package that changes a path outside `allowed_paths` |
| `wrong_manifest` | ends `completed` with a package whose manifest names another run |

It uses a clock that the tests control, so time limits are tested without waiting.

## 8. Conformance tests

Every adapter passes the same tests (IR-002). They live in `tests/conformance/`, take the adapter as a parameter, and each names its requirement (development workflow, section 4).

| No. | Test | Requirement |
| --- | --- | --- |
| CT-01 | `start` then `status` finds the run by its identifier only | IR-007 |
| CT-02 | Two `start` with the same identifier give one run | IR-008 |
| CT-03 | Two `start` with the same identifier at the same time give one run that runs the agent | IR-008 |
| CT-04 | After `start` whose answer is dropped, `status` finds the run | IR-007, IR-008 |
| CT-05 | A completed run gives exactly one final outcome and a run record that conforms to its schema | IR-005, DR-026 |
| CT-06 | `failed` and `interrupted` always carry a reason other than `none` | IR-005 |
| CT-07 | A run that exceeds its time limit ends `interrupted`, `time_limit` | IR-006 |
| CT-08 | A run whose termination is not confirmed is `Unresolved`, never `Ended` | IR-006, IR-007 |
| CT-09 | `collect` is refused while a run is not `Ended` | IR-005 |
| CT-10 | A refused start gives a run record `failed`, `start_failed`, no package, and a blocker | FR-066 |
| CT-11 | A package whose manifest names another run or base is refused | ADR-0002 |
| CT-12 | Every provenance field is filled or `not reported` | IR-040, DR-021 |
| CT-13 | No operation writes to a repository | ADR-0002 |
| CT-14 | A run that ends without a report gets an explicit outcome, and its agent fields are `not reported` | IR-005, IR-040 |
| CT-15 | `start` while the status is `Unresolved` dispatches nothing | IR-007, IR-008 |
| CT-16 | A run that ended `completed` but whose package is refused ends `failed`, `package_rejected` | IR-005, ADR-0002 |
| CT-17 | A re-run of the authoritative platform run does not run the agent again and never gives the run another outcome: the adapter reports the outcome from before, or, when it can no longer read what the first attempt produced, none (`Unresolved`); a run record written before stays | IR-007, IR-008 |

All seventeen run against the test adapter on every pull request.

Against `claude-code` they need model calls and run on the release candidate of the stage (rules from the requirements, section 5), in the integration repository `factory-stage-a-integration` (plan of stage A, decision 1), with what can be caused for real:

- an honest run (CT-01, CT-05, CT-12);
- a second start after the first (CT-02);
- two dispatches with the same identifier sent at once, checking that exactly one run claims and runs the agent (CT-03);
- a run with a time limit of one minute (CT-07, and CT-14 if the job timeout ends it before the report);
- a run cancelled from outside (CT-08 where the platform confirms);
- a re-run of an ended run that has its run record, from the GitHub interface or with `gh run rerun` (CT-17). Use a run of its own for this: the re-run takes the artifacts of the first attempt away, so the same run can no longer serve as the honest run.

CT-04, CT-11, CT-15 and CT-16 are covered for `claude-code` by tests of its mapping with recorded platform answers.

The failure cases that IR-004 names are those of section 7: a start that is refused (`start_refused`), an interrupted run (`slow`, `agent_error`, `no_report`), a run that exceeds its time limit (`slow`), a run that cannot be found (`lost`), and prepared changes including protected files (`protected_change`, `outside_paths`).

## 9. Not tested yet

**Tried on 28 Nov 2026** with Claude Code 2.1.330 and the command of 4.2, on the human's machine (Windows) with their own login and the smallest model, outside the job. Each is to be seen once more in the job, on the runner, by the real-run tests:

- `--max-turns` is accepted, although `claude --help` of this version does not list it;
- the prompt is read from standard input: the file named in the instruction was changed as asked, exit code 0;
- at its turn limit `claude -p` ends with exit code 1 and a result with subtype `error_max_turns`, `is_error: true`, `terminal_reason: max_turns`, and no field `result`; the counts of use are there;
- `--restricted` with `--tools` and `--strict-mcp-config` leaves exactly `Edit`, `Glob`, `Grep`, `Read`, `Write` and no MCP server, read from the first line of the stream output (the result of `--output-format json` holds no tools list);
- a hook placed in `.claude/settings.json` of the working directory did not run; the same hook ran when `--restricted` was left out, so the trial could tell the difference;
- `--permission-prompts none` denies and the run goes on: a write into `.claude/settings.json` was denied and named in `permission_denials`, the file was unchanged, the rest of the instruction was done, subtype `success`, exit code 0;
- a model name that does not exist ends with exit code 1 and a result with subtype `success` and `is_error: true`, `terminal_reason: api_error`, no tokens.

**Not tried yet**, and tried first in the real runs of the package of this adapter:

- what `claude -p` reports when it reaches its step timeout, or is cancelled from outside;
- that the concurrency group and the claim step give one authoritative run for two dispatches sent at once;
- whether a job timeout is reported as `timed_out` or as `cancelled` with an annotation;
- everything above once more in the job: on Linux, with the token of the repository instead of a login.

## Open

- The setup margin, the ceiling of `job_minutes` and the termination timeout are first values, to be set from the first real runs.
- The secret scanner of step 5 of section 4.2 is chosen in the specification of GitHub and CI.
