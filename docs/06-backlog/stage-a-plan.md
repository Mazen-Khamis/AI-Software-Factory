# Plan of Stage A: Walking Skeleton

Status: Accepted by Mazen Khamis, 24 Nov 2026. Cuts stage A into work packages, as [development-workflow.md](../04-engineering-process/development-workflow.md), section 2, asks. Adds no scope: every package names the active stage A requirements it fulfils, and the table at the end shows that each of them belongs to at least one package.

## 1. Goal of the stage

From the [vision](../01-vision/vision.md), stage A: one requirement of the truss calculator goes once through the whole chain – frame, requirement, task and acceptance test, approval, work order, the coding agent in the cloud, independent verification, evidence, approval, merge – operated through the command line, with a test adapter that replays prepared behaviour.

**Done when** (vision, stage A; QR-003):

1. With the test adapter, the walking skeleton runs through completely from a fresh clone every time.
2. With Claude Code it is executed twice from a fresh clone; at least one execution reaches the merge, and one that does not ends in a correctly recorded blocker.
3. One command shows the chain from the requirement through the test to the evidence (FR-120).

## 2. Ground rules for every package

- Branch `wp/<NN>-<name>`, tests first, each test with its requirement marker, pull request, review, merge by the owner (development workflow, section 3).
- One row in `docs/ai-use-log.md` per session that changes the repository (CR-005).
- No personal or confidential data in prompts, fixtures or records (CR-003, CR-006).
- A package that grows beyond one pull request is split.
- Where a package meets a point a specification left unclear, the pull request names the reading chosen.

## 3. Packages

| No. | Package | Implements | Depends on |
| --- | --- | --- | --- |
| 01 | Devcontainer and test frame | development workflow | – |
| 02 | Record formats | [record-formats.md](../03-architecture/spec/record-formats.md) | 01 |
| 03 | Records branch and signatures | ADR-0005, ADR-0006, record formats | 02 |
| 04 | Approvals and derived status | record formats, sections 4 and 6 | 03 |
| 05 | Adapter interface and test adapter | [adapter-contract.md](../03-architecture/spec/adapter-contract.md), sections 1–3, 7, 8 | 02 |
| 06 | Work order and run lifecycle | record formats; adapter contract, sections 3–5 | 04, 05 |
| 07 | Change package and task branch | ADR-0002; [github-and-ci.md](../03-architecture/spec/github-and-ci.md), sections 3, 5 | 06 |
| 08 | Verification and evidence | github-and-ci, sections 4, 6.1; ADR-0003, ADR-0004 | 07 |
| 09 | Approval gate and merge | github-and-ci, sections 6.2, 9 | 08 |
| 10 | Project setup and checks | github-and-ci, sections 7, 8 | 09 |
| 11 | Adapter `claude-code` | adapter contract, section 4; ADR-0007; model provider (written in this package) | 06, 10 |
| 12 | Command line | command line (written in this package) | 06 to 10 |
| 13 | Reference project | vision, project type | 10 |
| 14 | Walking skeleton and release of stage A | section 1 of this plan | all |

Packages 05 and 03 can run side by side after 02. Packages 08 to 11 need a public integration repository on GitHub, `factory-stage-a-integration`. `factory-e1-sandbox` stays as the record of experiment E1 and is not used for acceptance tests (decision 1). It is set up in this order (steps of github-and-ci, section 8.1):

| When | What | Who |
| --- | --- | --- |
| before 08 | the repository (step 1); the human key as signing key of the account (step 2); `.factory/frame.yaml` and `.factory/allowed_signers` on `main`, signed with the human key (part of step 3); the orphan branch `factory-records` (step 4); the ruleset on it, the settings of Actions and the event policy (part of step 5) | owner, by hand |
| 08 and 09 | `verify-trusted.yml`, then `approval-gate.yml` and the gate script, each added to `main` by its package | package |
| end of 09 | the protection rule of `main` with both required checks and "up to date" (rest of step 5), once both workflows exist | owner, by hand |
| 10 | the setup made repeatable for a new project, and the checks of github-and-ci, section 8.3 | package |

## 4. The packages

### 01 Devcontainer and test frame

- **Requirements:** IR-043 (development part), CR-005, CR-008.
- **Content:** `.devcontainer/` with Python, Git, `gh` (pinned, at least 2.102.0) and Gitleaks 8.30.1; no forwarding of the SSH agent or of Git credentials; `pyproject.toml`; the markers `req` and `support` and the collection hook in `tests/conftest.py`; the CI workflow `tests` (JUnit report) and the job `protected-files`, with actions pinned to commit SHAs.
- **Tests:** a test without a marker fails the collection; a `req` with a malformed ID fails; demonstration: a new codespace builds and passes the tests without manual installation (IR-043).
- **Out:** command-line operation in a codespace (package 12); the recording key in a codespace (package 10).

### 02 Record formats

- **Requirements:** FR-007, DR-003, DR-004, DR-005, DR-006, CR-007.
- **Content:** JSON Schemas under `schemas/` for every kind, including `factory/result/1`; `load_record`; `state_id` and `state_of`; `new_record_id`. The existing branch `feature/record-formats` (commit `d6a5841`) is the starting point: rebased on 01, markers added, its log row renumbered.
- **Tests:** the valid and invalid fixtures; the known vectors of the state identifier; a file with a BOM or CR is refused with file and reason.
- **Out:** reading and writing the records branch (03).

### 03 Records branch and signatures

- **Requirements:** DR-001, DR-002, DR-027, DR-042, SR-005, SR-006, SR-024, FR-020, FR-023.
- **Content:** write one record per commit to `factory-records`, signed with the key of the role that matches `by`; read the branch with the checks of ADR-0006 (one parent, only added files, rename detection off, last head kept); check signature and role against `allowed_signers` of the default branch; invalid records are reported, never written. The human key is used only by a command the owner runs on his machine; no automatic step can call it.
- **Tests:** the forged approvals of E1 (no signature, other key, key added on a task branch, copied signature) are refused; a modified or deleted record and a merge commit make the branch invalid; a rollback below the last head is noticed; after deleting the operational state everything is read again from the repository (DR-042).
- **Out:** the rule for a merge (09).

### 04 Approvals and derived status

- **Requirements:** FR-028, FR-030, FR-031, FR-082, DR-020, DR-043, SR-040.
- **Content:** approval of states and of a change; validity only for the exact states; derivation of approved, implemented, verified and stale from records; refusal of a project whose confidentiality level is `local only` or missing.
- **Tests:** a start is refused if frame, requirement, task or tests are not covered in their current state; a changed file invalidates the approval; a pending approval stays pending after every automatic step; "verified" never without passed evidence for the current state.
- **Out:** evidence itself (08).

### 05 Adapter interface and test adapter

- **Requirements:** IR-001, IR-002, IR-004, IR-005, IR-006, IR-007, IR-008, CR-023.
- **Content:** `AgentAdapter`, the statuses and results of the contract, the test adapter with its eleven scenarios and a controllable clock, the conformance tests CT-01 to CT-17 parameterised by adapter.
- **Tests:** CT-01 to CT-17 against the test adapter; an inspection that the core calls no agent outside the interface (IR-001).
- **Out:** the adapter `claude-code` (11).

### 06 Work order and run lifecycle

- **Requirements:** FR-060 (core part), FR-066, FR-067, CR-024, DR-024, DR-026, DR-021.
- **Content:** create and write the work order before the start; start through the adapter; at most one open run per task and one executing run overall; run record after the confirmed end for every outcome other than `completed`; blockers for those outcomes and for `status_unknown`; a start again only after the end is confirmed and a decision is recorded. A run that ends `completed` is collected but not yet recorded: its final outcome needs the check of the package (adapter contract, section 5), which package 07 adds.
- **Tests:** with the test adapter, every row of the run lifecycle table of the record formats; two starts at the same time give one run; a lost status gives a blocker and no new start.
- **Out:** the change package (07).

### 07 Change package and task branch

- **Requirements:** FR-061, FR-062, SR-001, SR-007, SR-020.
- **Content:** finish a run that ended `completed`: apply the package with `git apply --index` in a temporary worktree with hooks off; check the tree (allowlist, mode 100644 only, nothing protected); scan with Gitleaks; check that the default branch is still at the base; commit on top of the base, signed with the recording key; push `factory/<TASK>/<RUN>`; tests added by the agent inside its allowed paths are accepted and count as no evidence; then write the run record with the final outcome, `completed` or `failed`, `package_rejected`.
- **Tests:** the nine packages of E1, test 1.20; a package of the test adapter with a secret pattern is rejected before any commit (GC-08); a moved default branch gives `base_moved`.
- **Out:** the pull request (08).

### 08 Verification and evidence

- **Requirements:** FR-080, FR-081, FR-083, FR-084, SR-021, DR-022, DR-025, IR-042.
- **Content:** the workflow `verify-trusted.yml` with its two jobs and `result.json`; the core opens the pull request, finds the run by its run name, applies the rule on attempts, verifies the attestation, stores bundle and trusted root, writes the evidence record; blockers for a failed and for a not executable verification.
- **Tests:** GC-02, GC-03, GC-04, GC-14 in the integration repository; a task branch that changes tests or the workflow has no effect; evidence verified again offline with the stored bundle and root (DR-025).
- **Out:** the merge (09).

### 09 Approval gate and merge

- **Requirements:** FR-022, FR-032, FR-033, FR-034, IR-041.
- **Content:** the module `factory.merge_rule` and its copy `.factory/gate/approval_gate.py`; the workflow `approval-gate.yml`; the label that starts it again; the merge with `--match-head-commit` and the check of the tree afterwards; the rejection of a change with its reason.
- **Tests:** GC-01, GC-05, GC-06, GC-07, GC-11, GC-12, GC-13; the tests 1.21 and 1.23 of E1 again with the real gate.
- **Out:** the checks of the setup (10).

### 10 Project setup and checks

- **Requirements:** SR-023, SR-040, SR-007 (inspection of rights).
- **Content:** the files a new project needs (frame, list of signers, gate script, three workflows) as the version the factory ships; the orphan records branch; the owner check through the SSH signing keys of the account; the check before work and before a merge (github-and-ci, section 8.3); the recording key in a codespace as a Codespaces secret; the document of rights and credentials (SR-007 inspection).
- **Tests:** GC-09, GC-10, GC-15; test 1.24 again on or after 2 Dec 2026.
- **Out:** the commands that call this (12).

### 11 Adapter `claude-code`

- **Requirements:** IR-003, IR-040, SR-008, CR-009, CR-006, DR-021.
- **Content:** first the specification of the model provider; then `factory-agent.yml` and the adapter; first the items of section 9 of the adapter contract (limits, cancel, restricted mode, hook not run, standard input, two dispatches at once, timeout conclusion), then the mapping.
- **Tests:** CT-01 to CT-17 against `claude-code` on the release candidate, as section 8 of the contract says; provenance with model, tokens and estimated cost.
- **Out:** Codex (after stage A, ADR-0007).

### 12 Command line

- **Requirements:** IR-020, FR-120, FR-146, FR-060 (one command).
- **Content:** first the specification of the command line; then the commands of the stage-A run-through, their exit codes, and the behaviour when a command is repeated or blocked; one command that shows the chain; one that shows pending approvals and blockers.
- **Tests:** each command against the test adapter; the chain of the walking skeleton is shown by one command.
- **Out:** the dashboard (stage C).

### 13 Reference project

- **Requirements:** CR-020, CR-003.
- **Content:** the public repository of the truss calculator, set up as in github-and-ci, section 8.1, confidentiality `open`; one requirement, one task and its acceptance tests, **written by the owner** (vision: "I write requirement, plan and acceptance test myself"); synthetic data only.
- **Tests:** the setup check of package 10 passes for it.
- **Out:** further requirements (stage B).

### 14 Walking skeleton and release of stage A

- **Requirements:** QR-001, QR-003.
- **Content:** the documented steps from a fresh clone; the run with the test adapter, repeated; two runs with Claude Code; the conformance tests against `claude-code`; the verification records of the stage in `verification.md` by the owner; the review of `coverage.md`.
- **Tests:** the criteria of section 1 of this plan.
- **Out:** stage B.

## 5. Decisions of the owner

| No. | Point | Decision |
| --- | --- | --- |
| 1 | Integration repository | A new public repository `factory-stage-a-integration`, set up by hand by the owner before package 08 (section 3). `factory-e1-sandbox` stays as the record of E1. |
| 2 | Test 1.24 | Repeated on 2 Dec 2026 in `factory-e1-sandbox`, where the policy of E1 exists: open one pull request and check that `verify-trusted` and `approval-gate` actually run. Package 08 does not rely on `pull_request_target` before that. |
| 3 | Test credentials of E1 | Must be removed and revoked before package 11: the secret `CLAUDE_CODE_OAUTH_TOKEN` of `factory-e1-sandbox` and `CODEX_AUTH_JSON` of `factory-e1-private`, and the credentials behind them at the provider, because deleting a secret does not invalidate a copy of it. The owner confirms completion here. Done by the owner on 28 Nov 2026: both secrets deleted; Claude authorization tokens revoked at claude.ai; ChatGPT "Log out all" and password changed, which is the best available way for the Codex login and is not verified. |
| 4 | FR-143, FR-144, stages C and D | Decided at the move to stage B, from the results of the walking skeleton. |

## 6. Coverage of the active stage A requirements

| Requirement | Package |
| --- | --- |
| FR-007 | 02 |
| FR-020 | 03 |
| FR-022 | 09 |
| FR-023 | 03 |
| FR-028 | 04 |
| FR-030 | 04 |
| FR-031 | 04 |
| FR-032 | 09 |
| FR-033 | 09 |
| FR-034 | 09 |
| FR-060 | 06, 12 |
| FR-061 | 07 |
| FR-062 | 07 |
| FR-066 | 06 |
| FR-067 | 06 |
| FR-080 | 08 |
| FR-081 | 08 |
| FR-082 | 04 |
| FR-083 | 08 |
| FR-084 | 08 |
| FR-120 | 12 |
| FR-146 | 12 |
| IR-001 | 05 |
| IR-002 | 05 |
| IR-003 | 11 |
| IR-004 | 05 |
| IR-005 | 05 |
| IR-006 | 05 |
| IR-007 | 05 |
| IR-008 | 05 |
| IR-020 | 12 |
| IR-040 | 11 |
| IR-041 | 09 |
| IR-042 | 08 |
| IR-043 | 01 |
| DR-001 | 03 |
| DR-002 | 03 |
| DR-003 | 02 |
| DR-004 | 02 |
| DR-005 | 02 |
| DR-006 | 02 |
| DR-020 | 04 |
| DR-021 | 06, 11 |
| DR-022 | 08 |
| DR-024 | 06 |
| DR-025 | 08 |
| DR-026 | 06 |
| DR-027 | 03 |
| DR-042 | 03 |
| DR-043 | 04 |
| QR-001 | 14 |
| QR-003 | 14 |
| SR-001 | 07 |
| SR-005 | 03 |
| SR-006 | 03 |
| SR-007 | 07, 10 |
| SR-008 | 11 |
| SR-020 | 07 |
| SR-021 | 08 |
| SR-023 | 10 |
| SR-024 | 03 |
| SR-040 | 04, 10 |
| CR-003 | 13 |
| CR-005 | 01 |
| CR-006 | 11 |
| CR-007 | 02 |
| CR-008 | 01 |
| CR-009 | 11 |
| CR-020 | 13 |
| CR-023 | 05 |
| CR-024 | 06 |

## 7. Acceptance of stage A

Accepted by Mazen Khamis, 30 Nov 2026. The three criteria of section 1 hold from fresh clones of the factory (VR-014); work packages 01 to 14 are verified in VR-001 to VR-014. Open points carried into stage B: QR-001 (one command to rebuild and verify a recorded state), resetting a project to an initial state (QR-003), finding F1 (not reproduced), the shipped gate script of factory-stage-a-agent, and the check of the terms of use of Anthropic for unattended use.
