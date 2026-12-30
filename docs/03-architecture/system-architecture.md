# System Architecture – Stage A

Status: Draft 10, 24 Nov 2026. Not yet accepted. Based on the [requirements](../02-requirements/README.md) of stage A as approved in [approvals.md](../02-requirements/approvals.md), entry 1, and on the [architecture principles](principles.md).

This file describes how the factory is built for stage A, the walking skeleton: one requirement of the reference project goes once through the whole chain. Later stages extend it; they are named at the end.

The decisions D1 to D5 are proposed here, each on the basis of tests in [experiment E1](../05-evaluation/experiments/E1-results-part-1.md). They are recorded as decisions under [adr/](adr/):

| Decision record | Covers |
| --- | --- |
| [ADR-0001](adr/ADR-0001-risk-acceptance-code-under-test.md) | The code under test is not isolated from the test harness (accepted) |
| [ADR-0002](adr/ADR-0002-agent-execution-and-change-package.md) | D1, D1a, D9 |
| [ADR-0003](adr/ADR-0003-independent-verification.md) | D2, D2a |
| [ADR-0004](adr/ADR-0004-evidence-by-attestation.md) | D3 |
| [ADR-0005](adr/ADR-0005-approvals-and-merge.md) | D4, D4a, the place of the human zone and the two signing identities |
| [ADR-0006](adr/ADR-0006-records-branch.md) | D5 |
| [ADR-0007](adr/ADR-0007-coding-agents-and-access.md) | D8: Claude Code and Codex with the human's subscriptions (proposed) |
| [ADR-0008](adr/ADR-0008-key-retirement-and-shipped-files.md) | How a key leaves the list of signers, the committer times of the records branch, and how the shipped files of a project are replaced in stage A; changes ADR-0006, point 3, and adds to ADR-0005, point 7 (accepted) |
| [ADR-0023](adr/ADR-0023-ship-command.md) | The exception of ADR-0008 for the shipped files as one command, `factory ship` (accepted) |
| [ADR-0024](adr/ADR-0024-recorded-reason-of-a-stop.md) | A signed record of why a plan or a run stopped (accepted) |
| [ADR-0025](adr/ADR-0025-action-catalog.md) | One catalog of all actions with three classes: read-only, pre-authorised, approval required (accepted) |
| [ADR-0026](adr/ADR-0026-role-registry.md) | The roles in one registry, as data that grants no right (accepted) |
| [ADR-0027](adr/ADR-0027-prepared-actions.md) | The General Manager prepares actions; the person confirms, the core acts (accepted) |
| [ADR-0028](adr/ADR-0028-frontend-libraries-of-the-v7-concept.md) | The libraries of the frontend for the V7 concept: React Router, TanStack Query, Radix UI, Playwright, Cytoscape.js, ECharts; no Monaco, Storybook or Tailwind yet; the backend unchanged (accepted) |
| [ADR-0029](adr/ADR-0029-project-creation-and-operations-manager.md) | A project is created from the command center with its repository, by the core with the owner's GitHub login; every project has an Operations Manager (accepted) |
| [ADR-0030](adr/ADR-0030-project-grant-at-server-start.md) | A grant signed with the human key at the start of a session lets the browser create a bounded number of open projects from one frame template (accepted) |

The other decisions are listed in section 7.

Two repositories must be told apart. The **repository of the factory** holds the code of the factory. The **repository of a project** holds the code of that project and every record the factory writes for it (P1). In stage A the project is the reference project, a truss calculator.

## 1. What Stage A Must Do

| Step | Requirement |
| --- | --- |
| A human writes frame, requirement, task and acceptance test of a project | FR-007, DR-001 |
| The human approves them | FR-020, FR-023, FR-030, FR-031 |
| The factory writes a work order and starts a coding agent in the cloud | FR-060, FR-061, DR-024, IR-003 |
| The agent implements the task; its changes reach only its own task branch | FR-061, SR-007, SR-020 |
| An independent run executes the approved acceptance tests | FR-080, FR-081, SR-021 |
| The factory records evidence, or a blocker | DR-022, DR-025, DR-027, FR-083, FR-084 |
| The human approves or rejects the change | FR-022, FR-034 |
| The factory merges exactly the verified and approved state | FR-032, FR-033 |
| One command shows the chain, another what is pending or blocked | FR-120, FR-146 |

## 2. What Is Reused and What Is Built

Following [principles.md](principles.md), the factory builds only the layer between existing components.

| Reused | For | Shown by |
| --- | --- | --- |
| Git and GitHub | Repository, branches, merge, protection of the default branch | E1, tests 1.6 and 1.11 |
| GitHub Actions | Agent run and verification run, each with its own reduced rights | E1, tests 1.1 to 1.4 and 1.8 |
| Artifact attestations of GitHub | Origin of the result of a verification, checkable later without the platform | E1, test 1.9 |
| SSH signatures of Git | Binding an approval to the human who gave it | E1, tests 1.14 to 1.17 |
| Rulesets of GitHub | Protecting the history of the records branch | E1, tests 1.19 and 1.22 |
| Required status checks of GitHub | Holding the merge to passed tests and a human approval | E1, tests 1.6, 1.21, 1.23 |
| Actions event policies of GitHub | Allowing `pull_request_target` only for the two trusted workflows | E1, test 1.24, in part |
| A coding agent with its own tooling | Implementing a task | Claude Code, then Codex; E1, part 2; ADR-0007 |
| The human's subscriptions of Anthropic and OpenAI | Model requests of the agents | E1, part 2; ADR-0007 |
| pytest | Executing acceptance tests | Established; low risk |

| Built | Why it is not reused |
| --- | --- |
| Records and their formats | They are the product: traceability from requirement to evidence (G1, G2) |
| Gates before a start and before a merge | The rules of the factory, in particular FR-030 to FR-033 |
| Derived status and trace | DR-020, FR-120; no existing tool derives them from these records |
| Adapter interface, test adapter and the adapter of the chosen agent | Replacing the agent is a goal of the product (G6, IR-001) |
| Check of the change package of the agent | Needed because a write token is not limited to one branch (E1, test 1.6). Applying the package is done with Git; only the check of the resulting tree is built. |
| Check that the records branch only grows | A ruleset does not make a branch append only (E1, test 1.19) |
| Check of an approval | Decides whether an approval comes from an authorised human. In stage A it verifies an SSH signature, in the core and in the required check `approval-gate`; a later method, for example an approval in the browser, replaces only this check. |
| Command line | The way to operate stage A (IR-020) |

## 3. Zones of Trust

The architecture follows from one rule of the threat model: code written by the agent never has privileged access (SR-007).

```mermaid
flowchart LR
  subgraph H["Human zone – trusted, the owner's machine"]
    CLI["Command line"]
    CORE["Core: checks, gates, records, status"]
    KEY["Human signing key, with passphrase"]
    FKEY["Recording key of the factory"]
    CLI --> CORE
  end
  subgraph P["Project repository on GitHub"]
    MAIN["Default branch, protected: artifacts, list of signers, workflow definitions"]
    RB["Records branch: records, append only"]
    TB["Task branch"]
  end
  subgraph A["Agent zone – untrusted, a job with read rights"]
    RUN["Agent run through its adapter"]
  end
  subgraph V["Verification zone – runs untrusted code, read rights"]
    VR["Verification job"]
    AT["Attestation job, runs no agent code"]
  end
  MP["Model provider"]
  CORE -->|reads| MAIN
  CORE -->|starts, reads status| RUN
  RUN -->|reads| MAIN
  RUN --> MP
  RUN -->|change package| CORE
  CORE -->|checks package, writes it to| TB
  CORE -->|opens the pull request; the check starts with the definition on the default branch| VR
  VR -->|reads approved tests and task branch| P
  VR -->|result file| AT
  AT -->|signed attestation| CORE
  KEY -->|signs approvals and decisions| CORE
  FKEY -->|signs other records| CORE
  CORE -->|records| RB
  CORE -->|merge| MAIN
```

| Zone | What runs there | May | Must not be able to |
| --- | --- | --- | --- |
| Human zone | Command line and core, in the devcontainer on the human's own machine. Approvals are signed only here. In the hosted mode of stage C the core runs on a server and approvals need another method, see the check of an approval in section 2. | Read the repository; write records; start and stop runs; write the change package to the task branch; merge | – |
| Agent zone | The coding agent in a job of GitHub Actions | Read the project; call the model provider; hand over a change package | Write anything to the repository; reach the signing key or a write credential (SR-006, SR-007) |
| Verification zone | The approved acceptance tests against the code of the task branch, and a separate job that attests the result | Read the repository; report a result; the attestation job also creates an attestation | Write to the repository; reach a credential that permits a change (SR-007) |
| Project repository | Nothing runs here | – | – |

### Where the human zone is

The human zone of stage A is the human's own machine. The core runs there in the devcontainer of the repository, which is the same devcontainer that GitHub Codespaces uses (IR-043).

A codespace is a machine in the cloud. It is supported for developing the factory and for every command that does not approve or decide. Approvals and decisions are signed only on the human's own machine, where the human signing key is kept. The key is never stored in a codespace, in a secret of the platform or in a CI job.

### Two signing identities

The core writes records by itself, such as work orders, run records, evidence and blockers, and every commit on the records branch must be signed (D5). The key that signs these must not be able to approve.

| Identity | Signs | Kept | Used |
| --- | --- | --- | --- |
| Human signing key | Approvals, decisions, the frame | On the human's own machine, protected by a passphrase; not held unlocked by a key agent | Interactively, by the human, for each approval |
| Recording key of the factory | Work orders, run records, evidence, blockers | On the machine where the core runs | By the core, without a human |

The list of permitted signers on the default branch names each key together with its role. The core accepts an approval, a decision or a frame only if it is signed by a key with the human role. A record of the factory signed by a valid key with the factory role is still never an approval. If the recording key is stolen, an attacker can write false work orders or blockers, but no approval, and no evidence without a valid attestation (D3).

## 4. Proposed Decisions

| No. | Decision | Proposed | Shown by | Condition |
| --- | --- | --- | --- | --- |
| D1 | Where the agent runs | In a job of GitHub Actions in the project repository, with a token reduced to reading. A fork is not available with one account. | Tests 1.1, 1.4, 1.5, 1.6 | No write token in the agent job, not even for its own branch |
| D1a | How the changes reach the task branch, and in which form (with D9) | In its working tree, the agent job runs `git add -A` and hands over the output of `git diff --cached --binary` against the base commit named in the work order, so that new files are included. The core applies it with `git apply --index` in a clean working tree at that commit, then checks the resulting tree: only paths on the allowlist of the task, only regular files, nothing protected. Only then is it committed to the task branch. | Test 1.6; test 1.20 | The check is made on the resulting tree, not on the text of the package. |
| D2 | How the verification is started | The core opens the pull request of the task branch. This starts the verification through `pull_request_target`, with the workflow definition of the default branch; the approved acceptance tests are copied over those of the task branch. Only the core can open a pull request; the agent holds read rights only. A run started by `pull_request` never counts. | Tests 1.2, 1.3, 1.6, 1.21 | The run started this way is the required check of the merge. A start with `gh workflow run` also uses the right definition (test 1.18) but cannot satisfy a required check; it is kept only for repeating a verification. |
| D3 | How the origin of evidence is proven | A job that runs no code of the agent attests the result file. The result file names the state of the approved acceptance tests, the state of the task branch and the run. The core verifies the attestation and checks these three against the work order and the approval, then keeps file, bundle and trusted root in the record of the evidence. | Tests 1.9, 1.10 | The core writes the record, not a job (SR-007). A valid attestation proves where a result comes from, not that the tests are correct or complete ([ADR-0001](adr/ADR-0001-risk-acceptance-code-under-test.md)). |
| D4 | How an approval is tied to a human in stage A | An approval is a commit signed with the human SSH key, on the human's own machine (section 3). The list of permitted signers is protected content and is read from the default branch. The key has a passphrase. | Tests 1.12 to 1.17 | A key held unlocked by a key agent is not tested. |
| D2a | What the trusted workflows may do | `verify-trusted` and `approval-gate` run with `permissions: contents: read` only: no secret, no `id-token`, no write right. Every checkout sets `persist-credentials: false` and keeps the default `allow-unsafe-pr-checkout: false`. The attestation runs in a job of its own that executes no code of the task branch and alone holds `id-token: write` and `attestations: write`. An Actions event policy allows `pull_request_target` and `workflow_dispatch` only for these two workflow files. | Tests 1.1, 1.4, 1.9, 1.24 | GitHub blocks `pull_request_target` in public repositories by default from 2 Dec 2026; without the policy both checks stop. That the policy keeps them running is shown only from that day (test 1.24). If a check is blocked, its run fails with an annotation; the core treats this as a blocker, never as passed. |
| D4a | What protects the merge | The protection rule of the default branch with two required checks, including administrators: `verify-trusted` for the tests and `approval-gate` for a human approval of exactly the head commit, read from the records branch. Before work on a project starts, the core checks that the rule exists. | Tests 1.6, 1.21, 1.23 | The human's own account cannot merge without both; an approval names its commit, so a new commit needs a new approval (test 1.23); a valid signature of the recording key does not count. The core checks itself that the default branch is unchanged since the verification (FR-032). After an approval, the core starts `approval-gate` again by adding a label to the pull request. |

**D1a.** The alternative is a job that writes the package to the task branch with a write token. It is not proposed: it puts a write token back into the CI service, where E1 showed that it is not limited to one branch, and it is not simpler.

The check of D1a was tried on 24 Nov 2026 with nine prepared packages (test 1.20): the honest one was accepted, every crafted one was rejected, and nothing was written outside the working tree. These cases become acceptance tests of stage A.

### D5 Where records are kept

Records must survive the deletion of a task branch (DR-001) and must be written also when nothing was verified, for example a blocker after a failed run. The default branch is protected: a change reaches it only through a pull request with the trusted check passed (D4a). A record on the default branch would therefore need a pull request and a verification run of its own, every time.

| Option | For | Against |
| --- | --- | --- |
| A folder on the default branch, each record through a pull request | One branch; records are next to the artifacts | A pull request and a verification run for every work order, blocker and approval; a blocker cannot wait for a check |
| A records branch of its own, protected against deletion and force push, to which only the core writes | Records are written at once; failed runs are recorded like any other; the default branch stays as protected as it is | A second protection rule; the core reads two branches |
| Records on the task branch | Nothing new | Lost with the task branch; violates DR-001 |

**Proposed:** a records branch of its own. The agent and the verification hold no write right at all (D1, D2), so the rule of the records branch only has to stop deletion and rewriting, including by the human by mistake. Records refer to the states of the default branch and the task branch by their identifiers (DR-005), so nothing about the default branch changes.

**Tested (tests 1.19, 1.22).** A ruleset with "Restrict deletions", "Block force pushes" and "Require linear history" refused deletion, force push and merge commits, also for the human, while a normal push succeeded. It did not refuse a normal commit that changes or deletes an old record. Two checks of the core therefore belong to D5:

- **Only growth.** Whenever the core reads the records branch, it checks that every commit has one parent and only adds files, and that the branch descends from the head the core saw last ([ADR-0006](adr/ADR-0006-records-branch.md)). Otherwise the records are invalid; the factory stops and reports it without writing to the branch.
- **Origin.** Every commit on the records branch is signed, with the human key for approvals and decisions and with the recording key for everything else (section 3). The core checks signature and role (SR-024).

## 5. The Flow

```mermaid
sequenceDiagram
  actor Human
  participant F as Factory (command line and core)
  participant R as Project repository
  participant A as Agent job
  participant V as Verification and attestation jobs
  Human->>R: writes frame, requirement, task, acceptance test
  Human->>F: check, then approve
  F->>R: signed approval, on the records branch
  Human->>F: start task
  F->>R: work order with run identifier
  F->>A: start run with that identifier
  A-->>F: change package, outcome, provenance
  F->>F: check package
  F->>R: package to task branch; run record
  F->>R: open pull request; the check starts with the definition on the default branch
  V->>R: reads approved tests and task branch
  V-->>F: result and signed attestation
  F->>F: verify attestation
  F->>R: evidence, or blocker
  Human->>F: approve the change, or reject it
  F->>R: signed approval, or decision record
  F->>R: label on the pull request; approval-gate checks the approval
  Human->>F: merge
  F->>F: target unchanged? evidence and approval for exactly this state?
  F->>R: merge into the default branch
```

Four points of this flow carry the weight:

- **The work order is written before the run starts** and names the identifier of the run (DR-024, IR-008). If the answer to the start is lost, the run is found again by its name (E1, test 1.7).
- **A run has an end that is confirmed.** Until then it is open or unresolved and blocks a second start (FR-066, FR-067, IR-006, IR-007). The platform does not prevent a second start; the core does (E1, test 1.7).
- **Nothing that runs code of the agent writes to the repository.** The agent job hands over a package; the verification job hands over a result. Writing is done by the core.
- **Evidence is a file, a bundle and a trusted root,** kept in the project repository. Runs and logs on the platform are gone after 90 days at most (E1, test 1.10).

## 6. What Happens When Something Fails

Every case ends in a safe stop: nothing counts as verified, nothing is merged, and a blocker with its reason is recorded and shown.

| Case | What the factory does |
| --- | --- |
| A project file is faulty | Refuses the command and names file and reason (FR-007) |
| The default branch of the project is not protected as D4a requires | Refuses to start work on the project |
| A trusted check is blocked by the platform, for example because the event policy of D2a is missing | Blocker; the change counts as not verified and not approved |
| An approval is missing, unsigned, signed by a key not on the list, or no longer matches the state | Refuses the start or the merge (FR-023, FR-030, FR-031) |
| The agent run cannot be started, is interrupted or exceeds its time limit | Blocker; restart only after the end of the run is confirmed (FR-066, IR-006) |
| The status of a run cannot be established | The run stays unresolved and blocks a second start (IR-007, FR-067) |
| The change package touches protected content or a path outside the project | Nothing is written to the task branch; blocker (SR-020) |
| The verification fails | Blocker; no new run starts (FR-083) |
| The verification cannot be executed | Blocker; the result counts neither as passed nor as failed (FR-084) |
| The attestation is missing or does not verify | Not accepted as evidence; blocker (SR-024) |
| A commit on the records branch does anything but add a file, is a merge, is not signed, or the branch no longer descends from the head the core saw last | The records are invalid; the factory stops, reports it and writes nothing more to the branch |
| An approval is signed with the recording key of the factory | Not accepted as an approval (SR-006, FR-023) |
| The target branch has changed since the verification | Refuses the merge until evidence and approval exist for the new state (FR-032) |
| The human rejects the change | Decision record with the reason; nothing is merged (FR-034) |

## 7. Open Decisions

Each goes through the four steps of [principles.md](principles.md): identify, compare, validate, adopt. D5 is in section 4; D9, the form of the change package, is decided together with D1a.

| No. | Decision | Candidates | How it is decided |
| --- | --- | --- | --- |
| D6 | What goes into the identifier of a state | The content of an explicit list of files per kind of state; a tree object of Git | Proposed: an explicit list of files. Small decision, recorded here. |
| D7 | Whether stage A stores any operational state | None, status derived at every command; a small local store | Proposed: none. Small decision, recorded here. |
| D8 | Which coding agent is supported first | Claude Code in stage A, Codex after stage A | Decided in ADR-0007 (proposed), on the basis of part 2 of E1 |

## 8. Technology

| Part | Choice | Status |
| --- | --- | --- |
| Language of the core | Python | Proposed: the reference project is a Python tool; one language for both |
| Environment | The devcontainer of the repository of the factory | Given by IR-043 |
| Project files and records | Plain text files in the project repository | Given by DR-001, DR-004 |
| Platform and CI service | GitHub and GitHub Actions | Given by IR-041, IR-042; tested in E1 |
| Calls to GitHub | The `gh` command line of GitHub | Proposed: established; used in E1 and for the start of test 1.18 |
| Signatures | `git` with SSH signing, `ssh-keygen` | Proposed: tested in E1 |
| Verification of attestations | `gh attestation verify` | Proposed: tested in E1 |
| Tests | pytest | Proposed: established |
| Coding agent | Claude Code in stage A, Codex after it | ADR-0007 |
| Model provider | Anthropic and OpenAI through the human's subscriptions | ADR-0007; IR-040 as changed by RC-001 |

Libraries for the command line and for checking file formats are chosen when the specifications are written. They are established and of low risk, so their documentation suffices (principles.md, section 2).

## 9. Not in Stage A

| Comes with | What |
| --- | --- |
| Stage B | The roles that write requirements, plan and acceptance tests; all three approvals; several tasks; the change impact preview; cost log and budget |
| Stage C | The command center; the hosted operating mode with accounts; a stored operational state |
| Stage D | The comparison with an agent alone |
| After the MVP | Further project types and agents; isolation of the code under test from the test harness; the knowledge base |

Not used in stage A, because the walking skeleton does not need them: a workflow engine such as LangGraph or Temporal; a knowledge graph; a sandbox platform of our own; several agents working in parallel; a database for the operational state; a learning engine or automatic tuning of prompts.

The interfaces of stage A are chosen so that these can be added without replacing them: every record carries identifiers for project, task and run; the core is separate from the command line, so that a dashboard can use the same core; agents are reached only through the adapter interface.

## 10. Next Documents

1. Part 2 of E1 and the decision record for D8.
2. The five specifications under `spec/` that the requirements name: record formats (written), adapter contract (written), [command line](spec/command-line.md) (written, Draft 2, to be reviewed by the human), GitHub and CI (written), [model provider](spec/model-provider.md) (written, Draft 3, to be reviewed by the human).