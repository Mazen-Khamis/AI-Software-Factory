# Specification: GitHub and CI

Status: Draft 7, 27 Nov 2026, proposed by the coding agent, not reviewed. Draft 6 was reviewed by the human. Defines what [02-interfaces.md](../../02-requirements/02-interfaces.md), "Specifications Required for Stage A", asks of this specification for IR-041, IR-042, FR-032 and FR-081: repository and branch operations, the link between task branch and work order, the identification of a state, the retrieval of verification runs and results, the checks before a merge, and the effect of a changed target branch. Adds no scope. Follows [ADR-0002](../adr/ADR-0002-agent-execution-and-change-package.md) to [ADR-0006](../adr/ADR-0006-records-branch.md) and [ADR-0008](../adr/ADR-0008-key-retirement-and-shipped-files.md); uses [record-formats.md](record-formats.md) and [adapter-contract.md](adapter-contract.md).

Changes from Draft 6: GC-15 showed on 27 Nov 2026 that the event policy of Actions can be read through the API for a personal account. The check of 8.3 now compares it with the table of 7.3 and fails, with a blocker `rule_missing`, if it does not match, is not active or cannot be read; it is no longer a note confirmed by the human (8.3). 7.3 states the form in which the API reports a policy and what follows for the table. GC-15 reworded; the open point on the endpoint removed.

Changes from Draft 5: the human decided the three open points of Draft 5 with ADR-0008, which sections 6.2 and 8.4 now name; a committer time of the records branch must not lie more than 10 minutes after the time of the check, and the core waits instead of dating a record forward (6.2, 8.4); new section 8.6 on replacing shipped files in stage A; the checks of the records branch are point 3 of ADR-0006, not point 2; GC-18 and GC-19 added.

Changes from Draft 4: a key is retired with `valid-before` instead of being removed, and the committer times of the records branch must increase (6.2, 8.4); the local default branch must be the one of the remote before work and before a merge (8.5); what the check of 8.3 does while the event policy cannot be read through the API is stated; GC-16 and GC-17 added. The first point adds a check to those of ADR-0006, point 3, and touches ADR-0005, point 7; both are accepted decision records and are not changed here (see "Open").

Changes from Draft 3: for `pull_request_target`, only `GITHUB_SHA` inside the run is the default branch; the API reports the head of the pull request as `head_sha`, as the first run in the integration repository showed (4.2, 6.1). Matching by run name is unchanged.

Changes from Draft 2: both checkouts of `verify-trusted` are bound to exact commits (4.2); runs are matched by run name and by the pull request named in the attested result file, not by the field `pull_requests` (4.3, 6.1); minimum `gh` raised to 2.102.0, installed in a pinned version in `approval-gate` (6.2, 10); the event policy is read through the API where possible (8.3); integration tests GC-14 and GC-15 added.

Changes from Draft 1: verification runs are found by their run name and pull request, not by `head_sha`, which for `pull_request_target` is the default branch (4.2, 6.1); `approval-gate` and the core apply one and the same rule, including the rule on repeated attempts, with the same code (6.2); where the core runs and where the recording key is kept is stated (1.1); the records branch starts as an orphan branch (8.1); a failed test run still writes and attests its result (4.2); GC-13 added.

It also settles what those documents left to it: the secret scanner, the minimum version of `gh`, the token of `approval-gate` in a private project, how `approval-gate` checks the rule for a merge, the event policy, and how a new project is set up.

## 1. Who acts on GitHub, with which rights

| Actor | Where | Credential | May |
| --- | --- | --- | --- |
| Core | human's machine, or a codespace (1.1) | the human's login of `gh`; the recording key | read and write the repository, open and merge pull requests, read the settings |
| Agent job (`factory-agent.yml`) | GitHub Actions | `GITHUB_TOKEN` with `contents: read`, `actions: read`; secret `CLAUDE_CODE_OAUTH_TOKEN` in one step | read; nothing else (adapter contract, 4.1) |
| Verification job (`verify-trusted.yml`, job `verify-trusted`) | GitHub Actions | `GITHUB_TOKEN` with `contents: read` | read; no secret |
| Attestation job (`verify-trusted.yml`, job `attest`) | GitHub Actions | `contents: read`, `id-token: write`, `attestations: write` | sign the result file; runs no code of the task branch |
| `approval-gate.yml` | GitHub Actions | `contents: read`, `actions: read`, `attestations: read` | read; no secret |

The human signing key is never on GitHub, neither as a secret nor in a job, and never in a codespace (ADR-0005). The recording key is never in a job.

### 1.1 Where the core runs

ADR-0005, point 3, signs approvals and decisions only on the human's own machine and supports a codespace for every other command; IR-043 asks that the walking skeleton can be operated from a codespace once the credentials are supplied. So:

- **On the human's machine:** every command. The human key and the recording key are there.
- **In a codespace:** every command that does not approve or decide. The recording key is supplied as a Codespaces secret of the human, limited to the repository of the factory; this is "the documented way" of IR-043. The human key is never supplied there.
- The core keeps the last head of the records branch it has checked (ADR-0006, point 4) in each place separately; where it has none, it starts from the current head.

A recording key that leaks from a codespace can write false work orders, runs or blockers, but no approval and no evidence that passes `approval-gate` (ADR-0005, remaining risks). The human revokes it by removing it from `allowed_signers`.

The core's login of `gh` is the human's. Everything it could do around the factory is stopped by the rules of section 7, which hold for administrators too (FR-033).

## 2. Identification of states

| What | Identified by |
| --- | --- |
| implementation | the commit of the task branch (40 hex) |
| frame, requirement, task, tests | state identifiers of [record-formats.md](record-formats.md), section 4 |
| definition of the verification | the commit of the default branch at which `verify-trusted.yml` ran |
| target branch after a merge | its tree, compared with the tree of the implementation commit |
| repository | its numeric repository identifier, not only its name |
| platform run | run identifier and attempt |

## 3. Branches and the link to the work order

- The task branch is named `factory/<TASK>/<RUN>`, for example `factory/TASK-0001/RUN-20261124T201503Z-a1b2c3` (FR-061). The name links the branch to the run, and through it to the work order on the records branch.
- Only the core creates it, with exactly one commit on top of the base commit of the work order: the checked package (ADR-0002). The commit is signed with the recording key and names task, run and work order in its message.
- Before it pushes, the core checks that the default branch is still at the base commit of the work order. If it is not, it pushes nothing and writes a blocker `base_moved` (section 9).
- The branch is not deleted after a merge or a rejection, so that every commit a record names stays reachable.
- A workflow reads the name only through an environment variable and checks it against `^factory/TASK-[0-9]{4}/RUN-[0-9]{8}T[0-9]{6}Z-[0-9a-f]{6}$` before using it. A name that does not match ends the run as not executable.

## 4. Pull request and verification

### 4.1 Opening

The core opens the pull request with `gh pr create --base <default branch> --head factory/<TASK>/<RUN>`. The title names task and run. This starts `verify-trusted` and `approval-gate` through `pull_request_target` (ADR-0003).

### 4.2 `verify-trusted.yml`

Started by `pull_request_target` (types `opened`, `synchronize`, `reopened`) only, with

```yaml
run-name: verify-trusted pr-${{ github.event.pull_request.number }} ${{ github.event.pull_request.head.sha }}
```

For this event GitHub sets `GITHUB_SHA` inside the run to the latest commit of the default branch, not to the head of the pull request; the API reports the head of the pull request as `head_sha` of the run (seen in the integration repository, 25 Nov 2026). The run name carries number and head of the pull request, taken from the event, and the run is found by this name (6.1), which depends on neither of the two. Workflow-level `permissions: contents: read`. The rules of D2a hold (ADR-0003): no secret, no cache, every checkout with `persist-credentials: false`, `allow-unsafe-pr-checkout` left at `false`.

Job `verify-trusted`:

1. Check the name of the head branch (section 3).
2. Check out exactly `${{ github.sha }}` into `trusted/` and exactly `${{ github.event.pull_request.head.sha }}` into `candidate/`, never a branch name. For this event `github.sha` is the commit of the default branch from which the workflow definition was taken, so definition and approved tests come from the same commit, even if the default branch moves while the run is queued. This commit is the `definition_commit` of the result.
3. Read `tasks/<TASK>.yaml` from `trusted/`. Compute the test state over the files it names in `acceptance_tests` and `test_support`, in `trusted/`, with the algorithm of [record-formats.md](record-formats.md).
4. Scan the commits between the default branch and the head with the secret scanner (section 5). A finding ends the job as failed before any code of the task branch runs.
5. Copy those test files from `trusted/` over `candidate/`. Install the project and run `pytest` on the acceptance tests with a JUnit report, with a pinned Python version. This step may fail (`continue-on-error: true`); its outcome only sets `result`.
6. Write `result.json` (section 4.3) in a step that runs whatever the outcome of steps 4 and 5 (`if: always()` once step 3 has succeeded), upload it as the artifact `result`, and set a job output that it exists. A failed verification is therefore written and attested like a passed one.
7. As the last step, fail the job unless the result is `passed`, so that the required check is red for a failed or not executable verification.

Job `attest`: `needs: verify-trusted`, `if: always()` and the output of step 6 is set. Downloads `result` and attests it with `actions/attest-build-provenance`. It checks out nothing.

### 4.3 `result.json`

```json
{
  "schema": "factory/result/1",
  "repository_id": 123456789,
  "run": {"id": 45456164402, "attempt": 1},
  "task": "TASK-0001",
  "run_ref": "RUN-20261124T201503Z-a1b2c3",
  "pull_request": 7,
  "implementation_commit": "<40 hex, head of the pull request>",
  "definition_commit": "<40 hex, github.sha of the run>",
  "test_state": "sha256:…",
  "result": "passed",
  "environment": {"runner": "ubuntu-24.04", "python": "3.14.0"},
  "tests": {"total": 12, "failed": 0, "errors": 0, "skipped": 0}
}
```

`result` is `passed`, `failed` or `not executable`. Every value comes from the trusted checkout, the event or the run, except `result` and `tests`, which come from the run of the code under test (ADR-0001, ADR-0004). A failed result may name the tests that failed or errored in `failed_tests` (RC-015, proposed; added on 13 Dec 2026, not reviewed): at most fifty names of the form `classname::name` as pytest reports them, printable characters only; the core copies them into the work order of the next correction attempt of a task of a plan. Results written before 13 Dec 2026 have none. `run_ref` is the run in the name of the branch; a correction attempt continues that branch, so its result names the first run of the branch.

## 5. Secret scanner

Gitleaks, version 8.30.1, downloaded from its release with a fixed SHA-256 checksum, used in three places:

| Where | Command | On a finding |
| --- | --- | --- |
| agent job, before the package is handed over | `gitleaks stdin < change.patch` | no package (adapter contract, 4.2) |
| core, while it checks a package | `gitleaks stdin` on the package | `package_rejected`; covers packages of the test adapter (SR-001) |
| `verify-trusted`, step 4 | `gitleaks git` over the commits of the pull request | verification fails |

GitHub's push protection stays on as a further layer for the core's push (E1, test 1.11). A scan that finds nothing does not prove that there is no secret (SR-001).

## 6. Evidence and `approval-gate`

### 6.1 Retrieval by the core (IR-042)

1. Find the runs of the workflow: `GET /repos/{o}/{r}/actions/workflows/verify-trusted.yml/runs?event=pull_request_target`, and keep those whose run name is `verify-trusted pr-<number> <implementation commit>`. Neither `head_sha` (4.2) nor the field `pull_requests` (not always filled) is used. The match is confirmed only by the attested `result.json`, whose `pull_request` and `implementation_commit` must be this pull request and this commit (step 3). The core starts nothing here; it only looks.
2. **Rule on attempts.** Evidence for a commit is passed only if every completed attempt of every run found in step 1 passed (`GET …/runs/{id}/attempts/{n}` for each attempt). A failed attempt followed by a passed one gives `failed`, so that a test cannot be repeated until it passes. A run that is still in progress means: wait.
3. Download `result.json`. Verify it with

   bash:

   ```bash
   gh attestation verify result.json --repo <owner>/<repo> \
     --cert-identity https://github.com/<owner>/<repo>/.github/workflows/verify-trusted.yml@refs/heads/<default branch> \
     --deny-self-hosted-runners --format json
   ```
   for the result of the latest attempt, and check, from the verified certificate and the file, the conditions of ADR-0004, point 3: repository identifier, run identifier and attempt, `implementation_commit` equal to the head and to the commit the core pushed, `definition_commit` equal to the base commit of the work order, `test_state` equal to the approved test state.
4. Store the bundle (`gh attestation download`) and the trusted root (`gh attestation trusted-root`), and write the evidence record ([record-formats.md](record-formats.md), section 6).

### 6.2 `approval-gate.yml`

Started by `pull_request_target` (types `opened`, `synchronize`, `reopened`, `labeled`), with `run-name: approval-gate pr-${{ github.event.pull_request.number }} ${{ github.event.pull_request.head.sha }}`. Permissions `contents: read`, `actions: read`, `attestations: read`. Runs no code of the task branch.

1. Install `gh` in the pinned version of section 10 from its release, with a fixed SHA-256 checksum, instead of relying on the version of the runner image.
2. Check out the default branch into `trusted/` and `factory-records` into `records/`, both with `actions/checkout`, the job token and `persist-credentials: false`. This works for public and private projects alike (closes the open point of ADR-0005).
3. Check the records branch: one parent per commit, only added files, rename detection off (ADR-0006, point 3), and a committer time later than that of the parent and not more than 10 minutes after the time of the check (ADR-0008, point 2; 8.4). A file of a kind the gate does not know makes the whole branch invalid; the kind `stop` (ADR-0024) is known since 29 Dec 2026, permits nothing and is read by no step below.
4. For each file under `approvals/changes/<head>/`: the commit that added it is signed with a key of role `role-human` on the list `trusted/.factory/allowed_signers`.
5. For such an approval, apply the rule for a merge ([record-formats.md](record-formats.md), section 6): the evidence it names was added in a commit signed with a key of role `role-factory`, has `result: passed`, its `implementation_commit` is the head, its `test_state` is the one approved before the start, reached through its work order. For an approval of a session, the conditions of ADR-0013, point 4, as SR-047 states them since RC-023 (the approval lies before any end record of its session). If the approval of states or of the plan the work order started from was signed in a session, it counts only under the conditions of ADR-0022 (record-formats.md, section 6, "Records of a session opened at the start of the server"); otherwise the change approval is refused alone. For an approval of grade 1 under a plan (RC-015, proposed; SR-052), in addition: the policy allows `plan-change` for the plan and the grant names it; the plan approval the work order started from lies before it, is a human's or counts as a session's (ADR-0022), and covers the task at its current states; and the files the pull request changes, read with `gh api repos/<repo>/pulls/<n>/files`, lie within the allowed paths of the task and include no dependency file, no acceptance test or test setup file (`conftest.py`, `pytest.ini`, …), nothing under `.github/`, `.factory/`, `plans/`, `tasks/` or `requirements/` (record-formats.md, section 6).
6. Verify the stored `result.json` online with the command of 6.1, step 3, and check that it states the same commit, test state and result, and that its `definition_commit` is the current head of the default branch.
7. Apply the rule on attempts of 6.1, step 2, to the runs of `verify-trusted` for this pull request and head, found as in 6.1, step 1.
8. Pass only if one approval satisfies 4 to 7.

**One rule, one implementation.** The checks of steps 3 to 7 are the module `factory.merge_rule` of the factory. The core uses it before a merge (section 9); `approval-gate` runs a copy of it, `.factory/gate/approval_gate.py` on the default branch, which uses the standard library and PyYAML, installed with a pinned version and `--require-hashes`. It starts `git`, `ssh-keygen` and `gh` by their absolute path from `PATH`, never from its working directory, by the rule of `factory.programs` held as a text of its own; if one is missing, the job fails (issue #184; added on 29 Dec 2026, not reviewed). The core checks that the copy equals the version it ships (8.3), so both decide the same way. The copy is protected content: it changes only with a change to the default branch that is itself verified and approved; in stage A, by the recorded exception of 8.6 (ADR-0008, point 5).

After an approval, the core starts the gate again by adding the label `factory-recheck` to the pull request (ADR-0005).

## 7. Rules of the repository

### 7.1 Default branch

A branch protection rule, for everyone including administrators, without bypass:

- pull request required before a merge, with no required review (one account);
- required status checks `verify-trusted` and `approval-gate`, expected from the app GitHub Actions;
- branch must be up to date before a merge;
- no force push, no deletion.

The only exception is the replacement of shipped files in stage A, by the human, for minutes (8.6).

### 7.2 Records branch

Ruleset `records` on `factory-records`, no bypass: restrict deletions, block force pushes, require linear history (ADR-0006).

### 7.3 Actions

- Default workflow permissions: read repository contents. "Allow GitHub Actions to create and approve pull requests" off.
- Workflows from forks need approval for all outside collaborators.
- Allowed actions: those by GitHub and the ones the workflows name; every action is pinned to a full commit SHA.
- Secret scanning and push protection on.
- Event policy (Settings → Actions → Policies), active, events restricted, actor the human's account:

  | Workflow | Allowed events |
  | --- | --- |
  | `.github/workflows/verify-trusted.yml` | `pull_request_target` |
  | `.github/workflows/approval-gate.yml` | `pull_request_target` |
  | `.github/workflows/factory-agent.yml` | `workflow_dispatch` |
  | `.github/workflows/factory-draft.yml` | `workflow_dispatch` (the drafting job, RC-013; added on 11 Dec 2026, not reviewed) |
  | `.github/workflows/public-view.yml` | `push`, `schedule`, `workflow_dispatch` (the public view, FR-194, RC-018; added on 24 Dec 2026, not reviewed; section 15) |

  The API reports a policy with one list of workflow paths and one list of allowed events for all of them (answer recorded on 27 Nov 2026, `tests/fixtures/github/actions-policies.json`). One policy therefore cannot hold different events per workflow: there is one policy per row, or one for the two rows with `pull_request_target` and one for `factory-agent.yml`. A single policy that names all three workflows and allows both events lets `workflow_dispatch` start `verify-trusted` and `approval-gate`, and is not this table.

### 7.4 Private projects

A project with confidentiality `restricted` is a private repository. The rules of 7.1 and 7.2 then need a paid plan (GitHub Pro for a personal account). Without one, the factory refuses the project (section 8). The workflows need no change (6.2, step 2). The walking skeleton is `open` (SR-040).

## 8. Setting up a project and checking it

### 8.1 Setup, once, by the human

1. Create the repository with the default branch `main`.
2. Add the public part of the human key to the human's GitHub account as an SSH signing key.
3. Commit, signed with the human key: `.factory/frame.yaml`, `.factory/allowed_signers` (human and recording key), `.factory/gate/approval_gate.py`, and the three workflows of the version that the factory ships. Push to `main`.
4. Create `factory-records` as an orphan branch (`git switch --orphan factory-records`), whose first commit adds only a file `README.md` and is signed with the recording key. It shares no history with `main`, so the check of ADR-0006 sees only records.
5. Set the rules of section 7 and the secret `CLAUDE_CODE_OAUTH_TOKEN`.

The commands that help with steps 3 and 4 are in the specification of the command line. Steps 2 and 5 are done in the browser or with `gh`; the core does not change settings.

### 8.2 Who the owner is (SR-023)

The owner of a project is the GitHub account that owns the repository. In stage A it is the account of the human, the one person who approves and decides; "owner" is kept in this document where the account is meant, and in the identifiers that carry the word (the principal `owner@role-human`, the placeholder `<owner>`, the branch prefix `owner/`, the scripts under `tools/owner/`). The first frame counts only if:

- `allowed_signers` holds exactly one key of the owner's principal that is valid at the time of the check (a key retired with `valid-before` stays on the list, ADR-0008, point 1, and does not count), and that key is one of the SSH signing keys of that account, as GitHub publishes them (`GET /users/<owner>/ssh_signing_keys`);
- the commit that added the frame verifies as signed by the owner's principal against the list as it is: a retired key still verifies the commit if it lies before the key's limit.

This is established independently of the content of the repository: an agent can write a file that names an owner, but not add a key to the human's account.

### 8.3 Check before work and before a merge

Before work on a project starts and before every merge, the core checks through the API, and refuses with a blocker `rule_missing` if any check fails (ADR-0005, point 6; ADR-0006, point 5):

| Check | Source |
| --- | --- |
| protection rule of 7.1 present and complete | `GET /repos/{o}/{r}/branches/main/protection` |
| ruleset of 7.2 active | `GET /repos/{o}/{r}/rules/branches/factory-records` |
| default workflow permissions read, no approval of pull requests by Actions | `GET /repos/{o}/{r}/actions/permissions/workflow` |
| secret scanning and push protection on | `security_and_analysis` of `GET /repos/{o}/{r}` |
| the three workflows and the gate script on `main` equal the version the factory ships | blob identifiers compared with the factory's copies |
| owner and first frame as in 8.2 | 8.2 |
| a `restricted` project is on a plan with protection rules | the plan of the human |
| event policy of 7.3 active, with the workflows, events and actor of its table | `GET /repos/{o}/{r}/actions/policies`, then `GET /repos/{o}/{r}/actions/policies/{id}` for each policy listed |
| no ruleset that applies to `factory-records` has a bypass actor (7.2) | `GET /repos/{o}/{r}/rulesets/{id}` for each `ruleset_id` the rules name (added 8 Dec 2026 with RC-010, not reviewed) |
| workflows from forks need approval for all outside collaborators (7.3) | `GET /repos/{o}/{r}/actions/permissions/fork-pr-contributor-approval` (added 8 Dec 2026 with RC-010, not reviewed) |
| allowed actions: a selection, the actions of GitHub allowed, no other creator (7.3) | `GET /repos/{o}/{r}/actions/permissions`, then `…/selected-actions` (added 8 Dec 2026 with RC-010, not reviewed) |

Every row of the table is a failure if it does not hold or cannot be read.

**The event policy.** The repository-level endpoint answers for a personal account with the core's token (GC-15, 27 Nov 2026). The list names the policies; `enforcement`, the workflow paths (`conditions.workflow_path`) and the rules (`restrict_action_events` with `allowed_events`, `restrict_actions_actors` with `allowed_actors`) are in the answer for one policy. The check holds if, for every workflow of the table of 7.3:

- at least one policy with `enforcement: active` names the path of the workflow;
- every active policy that names it allows exactly the events of its row, no more and no fewer. How GitHub combines two policies for one workflow is not known to the factory, so none of them may allow more;
- every such policy restricts the actor to exactly one account, the user that owns the repository.

It fails, too, if a policy cannot be read, if its answer has another form than the recorded one, or if an active policy selects workflows by a pattern or an exclusion instead of naming each path: the factory does not judge what it cannot read exactly. A policy with another enforcement than `active` counts as absent. Policies of higher levels than the repository are judged only as far as this endpoint lists them.

A blocker `rule_missing` names every check that failed. Before a start it affects the task and no run; before a merge it affects the task and the run. While one is open for the same task and run, no second one is written.

### 8.4 Retiring a key

`allowed_signers` is read from the head of the default branch, and every commit of the records branch is verified against it on every read. A key that is taken off the list would therefore make every record it ever signed invalid, and with them the whole branch. A key is never removed ([ADR-0008](../adr/ADR-0008-key-retirement-and-shipped-files.md), point 1). Its line gets a limit:

```text
factory@role-factory valid-before="20261127120000Z" ssh-ed25519 AAAA…
```

- Git verifies a signature at the committer time of its commit. Records the key signed up to that time stay valid; nothing it signs later counts.
- The time is whole and in UTC, 14 digits and `Z`. Without the `Z`, `ssh-keygen` reads local time and two readers would judge differently; such a line makes the list invalid. `valid-after` is allowed in the same form. Git is run with the time zone UTC, because it hands the committer time to `ssh-keygen` in local time.
- The committer time is written by whoever makes the commit, so a commit could be dated back to a time at which the key still counted. Therefore **the committer time of every commit of the records branch must be later than that of its parent**. A commit added today cannot carry a time before the head it is added to. The core writes every record with a time at least one second after its parent.
- **A committer time must not lie more than 10 minutes (600 seconds) after the UTC time of the check.** Without this bound, one commit dated far ahead would force every later record to be dated even further ahead, and times would mean nothing. The bound is checked for every commit of the history on every read. When the core writes a record and one second after the parent would lie more than one minute after the present, it waits until it does not, instead of dating the record forward. The bound depends on the clock of the machine or runner that checks.
- Both checks of the committer time are checks of the records branch in addition to those of ADR-0006, point 3 (ADR-0008, point 2), made in the core and in `approval-gate`.
- The human sets `valid-before` to the committer time of the last record the key signed that they accept (ADR-0008, point 4). From that moment no commit signed with the key can be added: it would need a time later than the head and not later than the limit.
- The change to `allowed_signers` is a change to the default branch like any other (ADR-0005, point 7, as ADR-0008 adds to it). It changes the frame state, so the next start needs a new approval of the states.

A stolen human key is retired in the same way. An approval it signed before the limit stays valid; whether the human still stands by it is their decision, made with a rejection of the change.

### 8.5 The local default branch

The core reads the artifacts of a project and the list of signers from the local default branch. Before a start and before a merge it checks that this branch is at the same commit as the default branch of the remote. If it is not, it does nothing and says so; it writes no blocker, because nothing is wrong with the project: the human brings the two together and asks again.

### 8.6 Replacing shipped files (stage A)

The shipped files of a project are the workflows `verify-trusted.yml` and `approval-gate.yml`, `.factory/verify/make_result.py` and the gate script `.factory/gate/approval_gate.py`. The core refuses work and merges while one of them differs from the version it ships (8.3). The rule of 7.1 lets nothing onto the default branch except through a pull request with a passed `verify-trusted`, and `verify-trusted` passes only for a task branch written by the factory. A newer version of the factory therefore cannot bring its shipped files into a project by itself. In stage A they are replaced by a recorded exception ([ADR-0008](../adr/ADR-0008-key-retirement-and-shipped-files.md), point 5). The human alone, on their own machine:

1. **Name the two commits.** Take the files from a merged commit of the factory repository and name that commit. Note the head of the default branch of the project before the exception.
2. **Lift one setting.** On GitHub: **Settings → Branches**, under **Branch protection rules** choose **Edit** for the rule of `main`, untick **Do not allow bypassing the above settings**, **Save changes**. Nothing else of the rule is changed.
3. **One signed commit.** Commit exactly the changed shipped files on the default branch, signed with the human key, with a message that names the commit of the factory and the head before, and push.
4. **Set it again, at once.** The same page: tick **Do not allow bypassing the above settings**, **Save changes**.
5. **Check with the core**, naming the head before and the commit of the factory (`owner.py shipped --before <commit> --factory <commit>`):
   - the default branch is exactly one commit ahead of the head before;
   - that commit is signed with a human key on the list of signers, as the list was at the head before;
   - it changes only shipped files;
   - every shipped file equals the version of the named commit of the factory;
   - the protection rule of 7.1 is complete again.

   The command only reads, prints one line per check and ends with 0 only if all five hold. Any other result is a failure.

The signed commit on the default branch and the output of step 5 are the record of the exception; the human keeps the output with the verification record of the work. The commit changes the frame state, so the next start needs a new approval of the states, and a pull request that was open before it is no longer up to date.

What refuses work if the exception went wrong: the check of 8.3 refuses a start and a merge while a shipped file is not the version the core ships or the protection rule is incomplete. That the default branch gained exactly one commit, signed by a human key, that changed nothing else, is shown by step 5 alone; the check of 8.3 does not know the head before. While the setting is lifted, the human's account could push anything to the default branch; step 5 shows afterwards what was added, it does not prevent it (ADR-0008, remaining risks).

**As one command.** `factory ship` does steps 1 to 5 for the human, who starts it in their own window and confirms the lift ([command-line.md](command-line.md), section 4; SR-057; added on 26 Dec 2026 for issue #153, completed on 29 Dec 2026, not reviewed). It makes and checks the commit before it lifts the setting, so that only the push lies between steps 2 and 4, and it sets the setting again also when the push fails, hangs or the human interrupts: the setting is lifted for at most 120 seconds, of which the push gets at most 80 and each call to GitHub 30, and none of them may ask anything or run a hook. It sends `DELETE` and `POST …/branches/main/protection/enforce_admins`, which change this one setting; the push of a workflow file needs a credential with the scope `workflow`. Only when GitHub does not take the setting back does the window last longer: the command tries five times. If it ends while the setting is lifted, it says so, and a second run offers to set it again. The steps by hand stay valid. It works only while no `factory serve` runs. Which part of the command ADR-0008 allows says [ADR-0023](../adr/ADR-0023-ship-command.md). A file the factory no longer ships is not removed.

In a later stage the replacement becomes a task of the factory of its own, verified and approved like any other change, and this exception ends (ADR-0008, point 6).

## 9. Merge and a changed target branch (FR-032)

The core merges only when all of the following hold, checked by itself, not only by GitHub:

1. the checks of 8.3 pass;
2. the default branch is at the `definition_commit` of the evidence, which is the base commit of the work order;
3. the head of the pull request is the `implementation_commit` of the evidence and of the approval;
4. the rule for a merge holds, checked by the core with the stored bundle and trusted root (offline) and by the result of `approval-gate` (online);
5. both required checks passed on the head.

It merges with `gh pr merge <number> --merge --match-head-commit <implementation commit>`, so that GitHub refuses the merge if the head moved in between. After the merge it checks that the tree of the default branch equals the tree of the implementation commit. A difference is reported as a failure of FR-032; it cannot be undone automatically.

**If the default branch has moved** since the work order, the change is not merged. The core writes a blocker `base_moved`. A task branch is never updated from the default branch: the update would be a commit that no package produced, and the evidence names the old base. The task is started again on the new base, with a new work order and a new run, after the human's decision on the blocker (FR-066).

This is strict on purpose. In stage A the human is the only one who changes the default branch, so the case is rare.

## 10. Versions

| Tool | Minimum | Why |
| --- | --- | --- |
| `gh` | 2.102.0 | CVE-2026-64655 (fixed in 2.97.0: the signer workflow was matched as a pattern, ADR-0004) and GHSA-wjmr-j3rp-mh2g with three further advisories (fixed in 2.102.0). Raised with every later advisory on `gh attestation`. |
| Claude Code | 2.1.259 | `--restricted` and `--permission-prompts none` (adapter contract, 4.2) |
| Gitleaks | 8.30.1, exact | section 5 |
| Actions | pinned to commit SHA | 7.3 |

The core checks its own `gh` at start; `approval-gate` installs the pinned version (6.2, step 1).

## 11. CI of the factory repository

The repository of the factory itself has the workflow of [development-workflow.md](../../04-engineering-process/development-workflow.md), section 5: `tests` and `protected-files`, `permissions: contents: read`, no secret, every action pinned to a commit SHA. It is private on GitHub Free, so its checks are not required (section 7 of that document). The project rules of this specification do not apply to it.

## 12. Acceptance tests from this specification

| No. | Test | Requirement |
| --- | --- | --- |
| GC-01 | The walking skeleton creates `factory/<TASK>/<RUN>` with one commit on the base, opens the pull request and merges it | IR-041, FR-061 |
| GC-02 | `verify-trusted` runs on the pull request and the core retrieves and verifies its result | IR-042 |
| GC-03 | A result whose attestation comes from another workflow, another repository or another run is rejected | FR-081, ADR-0004 |
| GC-04 | A failed attempt followed by a passed re-run of `verify-trusted` gives no passed evidence | FR-081 |
| GC-05 | After the default branch moved, the merge is refused and a blocker `base_moved` is written | FR-032 |
| GC-06 | After a merge, the tree of the default branch equals the tree of the implementation commit | FR-032 |
| GC-07 | A push to the default branch with the human's credentials, around the factory, is refused | FR-033 |
| GC-08 | A package of the test adapter that contains a secret pattern is rejected before any commit | SR-001 |
| GC-09 | A frame whose human key is not a signing key of the human's account is refused | SR-023 |
| GC-10 | A project without one of the rules of section 7 is refused with `rule_missing` | ADR-0005, ADR-0006 |
| GC-11 | `approval-gate` fails for evidence whose online attestation does not match, even when the evidence record is correctly signed | record formats, rule for a merge |
| GC-12 | The rule that a branch must be up to date refuses a merge after the default branch moved, also through the GitHub interface | FR-032 (ADR-0005, untested in E1) |
| GC-13 | For a commit with a failed and a later passed attempt of `verify-trusted`, the core and `approval-gate` both refuse | FR-081, FR-033 |
| GC-14 | Integration: the core finds the run of `verify-trusted` for a pull request by its run name, and the attested result names that pull request and its head; a run for another pull request or head is not matched | IR-042, FR-081 |
| GC-15 | The core reads the event policy of the project through the API and refuses with `rule_missing` unless it is active and holds the workflows, events and actor of 7.3; integration: the answer of GitHub has the form the core reads, and the policy of the project is that of 7.3 | ADR-0003, SR-023 |
| GC-16 | A record signed with a retired key after its limit, or dated back before it, is refused; the records it signed before stay valid | SR-024, ADR-0006 |
| GC-17 | A start and a merge are refused while the local default branch is not the one of the remote | FR-032 |
| GC-18 | A record whose committer time lies more than 10 minutes after the time of the check is refused, by the core and by the rule; the core waits instead of dating a record forward | SR-024, ADR-0008 |
| GC-19 | After shipped files were replaced by hand, the check of 8.6 passes only for exactly one commit on top of the head before, signed with a human key, that changes only shipped files to the version of the named commit of the factory, with the protection rule complete | SR-023, FR-033, ADR-0008 |

## 13. Changes this specification needs elsewhere

- [record-formats.md](record-formats.md): add `base_moved` to the blocker codes and event kinds; add the schema `factory/result/1` of 4.3.
- [ADR-0002](../adr/ADR-0002-agent-execution-and-change-package.md), point 5, assigns the check of the expected base before the write to the adapter contract; it is in section 3 of this specification. No change to the accepted text; noted here.

## 14. Owner changes (ADR-0009)

An owner change is a change by the human outside a task: to the frame, the list of signers, a requirement, a task or a test, on a branch whose name starts with `owner/` (an owner branch), merged with `factory merge owner`. The word is the one of the identifiers and of ADR-0009.

Added by the coding agent with the build of [ADR-0009](../adr/ADR-0009-owner-changes.md), which is proposed and not accepted. **Not reviewed.** It says how the build reads the decision; where the decision left something open, the choice is marked "choice of the build" and is the human's to confirm or change.

**One rule, one implementation.** The checks of decision points 2 and 3 are `check_owner_change` in `factory.merge_rule`, the module whose copy is the gate script. `verify-trusted` runs it from the trusted checkout (`approval_gate.py --owner-verify`), `approval-gate` runs it again (`check_owner_merge`), and the core runs it a third time before it merges (`Merge.merge_owner_change`, `tools/owner/merge_owner.py`).

**Which branch.** `owner/<topic>`, the topic made of letters, digits, `.`, `_` and `-`, at most 100 characters (choice of the build). The name only chooses the rule. A branch of any other name is judged as before: a task branch, or refused.

**Point 2, signatures.** The base is the head of the default branch: `github.sha` for `verify-trusted`, the checked-out default branch for the gate, the branch as GitHub has it for the core. The head must descend from it. The human's principal is the field `owner` of the frame at the base. Every commit from the base to the head must have exactly one parent (no merge commit on an owner branch; choice of the build) and a good signature of a key that the list of signers at the base names for that principal and that is valid at the time of the check. To judge at the time of the check and not at the time the commit claims, the rule verifies each commit against a list that holds only the keys of the human that are valid now, without their time limits.

**Point 2 as added to by ADR-0022, decision 1: the owner commit of a draft in a session** (added on 20 Dec 2026 by package C.1c-2, not reviewed). When the caller gives the records branch, a commit may instead carry a good signature of `<grant id>@role-session`, the key of a grant on the project's records branch, in the namespace `git`. It counts only if the policy at the base, signed by a human approver, lists `states` and the project, and its hash is the one the grant names; the grant is within the policy and twelve hours; the commit's committer time lies between the commit of the grant and `valid_until`; the time of the check lies before `valid_until`; and the records branch holds no end record of the session. A change with such a commit must only add files, and only under `requirements/`, `tasks/`, `tests/acceptance/`, `plans/` and `.factory/intents/`, what the owner commit of a draft adds (choice of the build). Every other owner change keeps the owner's principal alone. The owner commit does not count toward the count of the session; the approval of states that follows it does (choice of the build). `approval-gate` gives the rule its checkout `records/`. `verify-trusted` checks out no records branch today, so for it such a commit fails with the reason that the records branch cannot be read: the owner commit of a draft signed in a session passes `verify-trusted` only after its workflow checks out `factory-records` for an owner branch as well, a change of a shipped workflow that is the owner's (C.1c-2 report). The core's merge (`Merge.merge_owner_change`) must give the records branch too.

**Point 3, content.** Refused: a path under `.github/`, `.factory/gate/`, `.factory/verify/` or `.factory/agent/` (the folders of the shipped files, not only the files that exist today; choice of the build); a file that the change leaves with another mode than 100644 (choice of the build, as for a task); a frame that does not fit its schema; a frame that names another owner (choice of the build: a change of the human is not an owner change in stage A); a list of signers that cannot be read or holds no key of the human that is valid now; a requirement or task that the change adds or changes and that does not fit its schema or whose identifier does not fit its file name. The schemas of frame, requirement and task are carried in the module, because the gate script imports nothing of the factory; a test fails if they differ from `schemas/`, and another test compares the module's own check of a form with the validator of the core on the same documents.

**Result of `verify-trusted`.** For an owner branch the file `result.json` has the schema `factory/owner-result/1` (`schemas/factory-owner-result-1.schema.json`): `kind: owner_change`, `repository_id`, `run`, `pull_request`, `base_commit`, `head_commit`, `definition_commit` (the base), `result`, `problems`. It is its own schema so that it can never be read as the result of a task. `passed` only if the rule found nothing and the secret scanner, which runs for an owner branch too, found nothing. It is attested by the same job `attest`. No acceptance test runs and no code of the pull request is installed or run.

**`approval-gate` for an owner branch.** It checks the head of the owner branch out as data (the one step of the job with a condition), applies the rule, then takes the result file from the latest run of `verify-trusted` named for this pull request and head, with the rule on attempts of section 6.1, verifies its attestation online against the identity of `verify-trusted` on the default branch and the run it names, and compares `schema`, `kind`, `result`, `base_commit`, `definition_commit`, `head_commit`, `repository_id`, `pull_request` and the run. Because both jobs start with the same event, the gate waits up to 360 seconds for a verification that has not ended (choice of the build). The records branch is read for an owner branch only to judge a commit signed in a session (point 2 as added to above).

**Merge by the core.** `merge_owner.py <owner>/<repository> owner/<topic>`: the local default branch must be the one of GitHub; the rule a third time, at the time of the merge; the checks of the project of section 8.3; both required checks passed on the head; `gh pr merge --merge --match-head-commit`; afterwards the tree of the default branch must be the tree of the head. No key is needed and no record is written.

**Not built:** nothing changes the frame state by itself; decision point 7 holds without code, because the state identifiers are computed from the files of the default branch.

**The agent job and the records branch.** Built with the same change, outside ADR-0009: the job takes its work order only from a commit of the records branch that carries a good signature of a key of the role `factory` on the list of signers of the default branch, and reads the content from that commit, not from the checkout (adapter contract, 4.2, step 3). The records branch is fetched with its whole history for this.

## 15. The public view (FR-194)

Added on 24 Dec 2026 by the coding agent with package C.1e-2 of RC-018. **Not reviewed.** A choice marked "choice of the build" is the human's to confirm or change.

**What it is.** The shipped workflow `.github/workflows/public-view.yml` publishes the export of the command center (`factory export --public FOLDER`, FR-166) with GitHub Pages. The page is the same build as the local command center, with the answers written into it and `window.FACTORY_READ_ONLY` set, so it offers no control and asks nothing of a server. The address is the one GitHub gives the Pages site of the repository, `https://<owner>.github.io/<repository>/`.

**What starts it.** A push to `main`, a schedule every 30 minutes (`cron: "*/30 * * * *"`) and a start by hand (`workflow_dispatch`); never a pull request. The row of 7.3 restricts the actor to the owner; a scheduled run has as its actor the account that last committed the workflow file, which in a project is the owner's, who ships the file under ADR-0008 (to be seen in the first runs, VR-022). A push to `factory-records` starts nothing: GitHub runs a workflow for a push from the pushed commit, and a commit of the records branch holds records only, never this file. The schedule therefore brings new records to the page; GitHub may delay a scheduled run under load or drop it, and it switches schedules off after sixty days without a commit to a public repository, which a push to `main` or a start by hand switches on again. Every run publishes the page anew, also when nothing changed (choice of the build; a step that skips an unchanged page would be an addition).

**Two jobs.** `export` has `contents: read` and nothing else. It checks out `main` and `factory-records` with their whole history and without a credential, gives the project its local branch `factory-records`, installs the factory, runs `factory export --public "$WORK/site"` in the checkout of `main` and uploads the folder as the artifact of Pages. `deploy` has `pages: write` and `id-token: write`, checks out nothing and runs no command: it hands the artifact to Pages in the environment `github-pages`. A job of its own, so that the code that writes the page holds no right to publish (choice of the build).

**No code of the project runs.** The two checkouts are data. The export reads the files of `main` and checks the records branch as every reading command does, against the list of signers of `main`; nothing of the project is installed or run.

**The factory is pinned to one commit.** The workflow names the public repository of the factory and one full commit of it (`FACTORY_COMMIT`, 40 hexadecimal digits), installs exactly that commit with `pip install --no-deps --no-build-isolation "git+<repository>@<commit>"`, and refuses to run if the value is not a full commit. Git checks out the commit by its hash, so the code cannot change under the name the way a tag or a branch can. Its dependencies, and setuptools that builds it, are pinned by version and hash. The value is part of the shipped file: it changes only through a change of the factory that is reviewed and merged, and reaches a project only as every shipped file does, by the exception of ADR-0008, point 5 (section 8.6); the check of 8.3 refuses work while the project's copy differs from the one the factory ships. The commit named cannot be the one that adds the file; it is an earlier commit of the history of the factory that holds the export and the frontend as it is built locally, so that the page is the same build as the local command center, and a test checks that it is in that history (choice of the build). It must also know every kind of record the project holds: a commit that does not know the kind `stop` (ADR-0024) refuses the records branch from the first such record on, and then nothing new is published.

**What is not published.** The export refuses a project that is not `open` (SR-040), with exit code 1 and nothing written; the job then fails and neither the upload nor the deployment runs. No step has a condition or `continue-on-error`. The job holds no secret, no token beyond the read-only one of the run and no key path (SR-055).

**Setup by the owner, once.** Under **Settings → Pages**, **Source: GitHub Actions**. The event policy for the row of 7.3 is added by `factory init`, as for the other workflows. Steps: [public-view-setup.md](../../04-engineering-process/public-view-setup.md).

## Open

- Test 1.24 on or after 2 Dec 2026: do `verify-trusted` and `approval-gate` still run with the event policy? Not tested: that GitHub enforces the restriction of the actor and of the events; the check of 8.3 reads what is set, not what GitHub does with it.
- How GitHub combines two active policies that name the same workflow, and whether a policy of a higher level than the repository appears in the list of the repository. Until this is known, the check of 8.3 asks every policy that names a workflow to hold its row exactly.
- The policy `factory-workflows` of the integration repository, as recorded on 27 Nov 2026, names all three workflows and allows both events. With Draft 7 the core refuses work there until the human splits it as 7.3 says.
- Whether the permission `attestations: read` is enough for `gh attestation verify` in `approval-gate`, or the job needs no token at all for a public repository.
- That the run name of a run started by `pull_request_target` carries what 6.1 expects (GC-14); tried first when the workflows are built.
- Until GC-01 to GC-15 have run on GitHub, the enforcement by `verify-trusted`, `approval-gate` and the protection rules is designed, not shown.
