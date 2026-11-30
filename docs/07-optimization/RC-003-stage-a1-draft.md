# RC-003 (draft): Stage A.1, operating the factory with little effort

Status: **draft for the owner's decision, not approved.** 30 Nov 2026, written with Claude (claude.ai) from [stage-a-findings.md](../07-optimization/stage-a-findings.md) (Draft 3) and [factory-init.md](../07-optimization/factory-init.md) (proposal). To be decided after the one-slide pitch of 4 Dec 2026. If approved, the row below goes into [changes.md](../02-requirements/changes.md) and the approval column is filled in by the approver only.

## 1. The row for `changes.md`

| ID | Date | Affected IDs | What changed | Reason | Effects on requirements, tests, architecture, effort | Approved by, date |
| --- | --- | --- | --- | --- | --- | --- |
| RC-003 | (date of decision) | Stage plan (`docs/06-backlog/`); QR-001, QR-003; IR-043; findings O-01, O-02, O-03, O-07, O-23, O-24 to O-28, O-30 | A stage A.1 is added between stage A and stage B. It adds no agent role and no new capability of the product. It makes the chain of stage A cheap to operate: one command sets up a project, one task goes from approval to merge with at most two human decisions and without the browser, every failure names its cause and the next command, and the human time is measured from the first day. | Stage A proved control but not value: the agent needed about two minutes for a feature, the owner hours for setup, signatures, shipped files and recovery (findings, section 1; LL-A-01, LL-A-02). Adding agents on this workflow adds complexity, not productivity. | New requirements for `factory init`, a guided next step and a time log are written before work starts (section 5). QR-001 gets a command. One bundled release of the shipped files (section 3, item 6). ADRs: a key agent for the passphrase (O-01) and the project reset (O-07). Effort: see section 6. Stage B starts after A.1 is accepted. | |

## 2. The question A.1 answers

Can the owner run the chain of stage A without knowing its internals: no GitHub page in the browser, no order of technical steps to remember, no placeholders to replace, and a decision asked of him only where it is his?

A.1 does not answer whether the factory is worth more than a coding agent alone. That is stage D. A.1 makes the comparison fair: without it, stage D would measure the effort of a walking skeleton.

## 3. Scope

| No. | Item | From | Kind |
| --- | --- | --- | --- |
| 1 | `factory init <owner>/<name>`: the steps of factory-init.md that are local or confirmed through the API; the manual steps printed with their exact values; ends with `check_project` | O-02, QR-001 | code |
| 2 | Confirm each "API, confirm" step of factory-init.md once against a test repository, before item 1 is built on it | factory-init.md, section 3 | test run |
| 3 | `factory next`: says for the current project what is waiting, whose decision it is, and the one command to run; `factory inbox` and `status` lead to it | O-24 to O-27 | code |
| 4 | Fewer passphrase prompts: the human key is unlocked once per working session (key agent), never available to an agent process | O-01 | ADR, then code |
| 5 | The integration run of O-28: every reading call of `gh` sent once against a test repository, in CI, with its own token | O-28, LL-A-03 | test |
| 6 | One bundled release of the shipped files: the gate names method, endpoint and exit status (O-30); `GhCommand` names GET everywhere; the gate reads "404" only from what `gh` said. One exception of ADR-0008 per project, once | O-30, report of `wp/a1-prep` | shipped files |
| 7 | Project reset to an initial state, and `factory reproduce <commit>` for QR-001 | O-07, QR-003 | ADR, then code |
| 8 | Time log from the first day: active human minutes and interventions per accepted change, decisions and administration apart; setup time per project | O-23 | process, small tool |

## 4. Not in A.1

- New agent roles, the requirements analyst, architect and planner as agents (stage B).
- The command center as a graphical interface (stage C). `factory next` is its command-line forerunner, not a replacement.
- The comparison against a coding agent alone and against combined tools (stage D).
- A sandbox in which the coding agent runs tests (O-08): it needs its own ADR on the token next to a shell; stage B.

## 5. Acceptance criteria (proposal)

Each is shown from a fresh clone and recorded in a verification row, as in stage A.

| No. | Criterion | Measured by |
| --- | --- | --- |
| AC-1 | A new integration project is set up from an empty repository with `factory init` and the manual steps it prints; `check_project` finds nothing. No GitHub page is opened apart from the steps factory-init.md lists as manual. | the run, its output, the time log |
| AC-2 | One task goes from approved states to a merged change with at most two human decisions (approve task, approve change) and one passphrase entry, without the browser. | the time log: interventions per accepted change |
| AC-3 | Every failure met on the path of AC-1 and AC-2 names its cause and the next command. Checked by provoking at least: missing secret, missing event policy, check still running, rejected change. | the outputs, kept in the verification row |
| AC-4 | The controls of stage A still hold: a forged evidence is refused, the agent cannot change the tests, every step leaves a signed record, `factory chain` shows the chain. | the checks of VR-009, VR-012 and VR-014 run again |
| AC-5 | The time log has numbers for AC-1 and AC-2: setup minutes, active minutes and interventions per accepted change. Target values are set before the run, not after it. | the time log |

Proposed targets for AC-5, to be confirmed by the owner before the run: setup of a second project under 20 active minutes; under 10 active minutes per accepted change.

## 6. Effort and order

Proposed order: 2 (confirm the API), 8 (time log, so that everything after it is measured), 6 (one release of the shipped files), 1, 3, 4, 5, 7. Item 7 may move to stage B if A.1 would otherwise not end before the MVP of 15 Jan 2027.

Rough effort, to be checked against the time log of the first items: items 1 to 3 and 8 are about one week of agent work with owner reviews; item 4 and item 7 each need an ADR first.

## 7. Open decisions for the owner

1. A.1 as its own stage, or as the first part of stage B? A stage of its own keeps the acceptance clean; the first part of B is less process.
2. The targets of AC-5.
3. Whether the event policy can be set through the API (factory-init.md, step 13); if not, it stays a printed manual step.
4. Whether the development agent gets its own Windows user before A.1 starts. The findings recommend it (LL-A-04, O-09, O-10); the work of 30 Nov showed the need again.
5. Whether item 7 stays in A.1.
# RC-003 (draft): Stage A.1, operating the factory with little effort

Status: **draft for the owner's decision, not approved.** Draft 3, 30 Nov 2026 (Draft 2 after an external review: the key agent and the project reset moved out of the acceptance into extensions; a project overview, end-to-end smoke tests and the review condition of O-18 added; acceptance criteria made independent of the key agent; operating time and review time measured apart. Draft 3: the planning decisions of section 9, with the targets fixed and the review protection made technical. Draft 4, final: a local command center v0 that shows and steers, a public read-only view for the MVP, installation with one command, a test with a second person, findings O-04, O-05 and O-15, and a time box). Written with Claude (claude.ai) from [stage-a-findings.md](stage-a-findings.md) (Draft 3) and [factory-init.md](factory-init.md) (proposal). To be decided by the owner; no further review round. If approved, the row below goes into [changes.md](../02-requirements/changes.md) and the approval column is filled in by the approver only.

## 1. The row for `changes.md`

| ID | Date | Affected IDs | What changed | Reason | Effects on requirements, tests, architecture, effort | Approved by, date |
| --- | --- | --- | --- | --- | --- | --- |
| RC-003 | (date of decision) | Stage plan (`docs/06-backlog/`); QR-001; IR-043; findings O-01 to O-05, O-15, O-18, O-23 to O-30 | A stage A.1 is added between stage A and stage B. It introduces no additional agent roles and no autonomous engineering authority. It improves the operational usability, reliability and observability of the workflow of stage A: the factory is installed with one command, one command sets up a project, a local command center v0 shows the state and lets the owner take every decision without GitHub or the command line, a public read-only view shows the same state, every defined failure names its cause and the next step, and the human time is measured from the first day. | Stage A proved control but not value: the agent needed about two minutes for a feature, the owner hours for setup, signatures, shipped files and recovery (findings, section 1; LL-A-01, LL-A-02). Adding agents on this workflow adds complexity, not productivity. | New requirements for the installation, `factory init`, the command center v0 (local and public view) and the time log are written before work starts (section 6). The command center v0 moves forward from stage C; stage C keeps the full command center. One release of the shipped files under ADR-0008 (section 3). The key agent and the project reset are extensions with their own ADRs and do not hold up A.1 (section 4). Time box: section 7. Stage B starts after A.1 is accepted. | |

## 2. What A.1 must show

**The factory sets up a project largely by itself, takes an approved engineering task to a merge with minimal operation, and explains its state, without giving up any safety guarantee of stage A.**

**Shown in public, decided locally.** The public view only shows. Every decision is taken on the owner's machine, signed with the owner's key; the local command center calls the same commands as the command line, so every control of stage A stays in force.

A.1 does not answer whether the factory is worth more than a coding agent alone. That is stage D. A.1 makes the comparison fair: without it, stage D would measure the effort of a walking skeleton.

## 3. Scope, in five outcomes

| No. | Outcome | Item | From | Kind |
| --- | --- | --- | --- | --- |
| 1 | Automated project setup | `factory init <owner>/<name>`: the steps of factory-init.md that are local or confirmed through the API; the remaining manual steps printed with their exact values; ends with `check_project` | O-02, QR-001 | code |
| 1 | | Installation with one command, with the tools it needs (Gitleaks included) found or installed in a known place; no fixed paths of one machine | O-15 | code |
| 1 | | Each "API, confirm" step of factory-init.md tried once against a test repository before `init` is built on it; no automation is claimed for a step until then (event policy included) | factory-init.md, section 3 | test run |
| 2 | Guided execution | The next step: what is waiting, whose decision it is, and the action to take, shown in the command center and by `factory next`. A step is offered only if it can succeed in the current state. The steps between two human decisions that the rules already permit run without being asked for one by one; a stopped step can be resumed | O-03, O-05, O-24, O-26, O-27 | code |
| 2 | | Fewer prompts without a key agent: one command per human decision that does everything this decision needs, with one signature | O-01, O-03 | code |
| 3 | Reliable integration and updates | Contract tests of the `gh` layer (done in `wp/a1-prep`) plus the integration run: every reading call sent once against a test repository, in CI, with its own token | O-28, LL-A-03 | test |
| 3 | | End-to-end smoke test per path before every release of the shipped files: one task merge and one owner change in a test integration repository | O-29 | test |
| 3 | | Review before merge (D-4): in the factory's own repository a required check passes only when a review decision, signed by the owner, exists for the head commit of the pull request; the merge button is refused without it. A required approving review of GitHub does not work here, because the owner cannot approve his own pull request. In a project the factory merges only under the conditions of stage A | O-18 | rule, small code |
| 3 | | One release of the shipped files under ADR-0008: the gate names method, endpoint and exit status (O-30), `GhCommand` names GET everywhere, the gate reads "404" only from what `gh` said. Each project takes it with its own exception of ADR-0008, authorized by the owner for this release; no later update is covered by it | O-30, report of `wp/a1-prep` | shipped files |
| 4 | Command center v0 | One data model, `factory overview --json`: what the agent did, what was verified with which evidence, which decisions wait, what the run used as the agent reports it, and which steps the factory did that the owner did by hand in stage A. Shown in the terminal and in the command center | O-25 | code |
| 4 | | **Local command center v0** (`factory ui`, in the browser on `127.0.0.1` only): the projects, their tasks and the view above; a control for every waiting decision (approve, reject, decide, merge) that calls the same command as the command line; the passphrase asked by a dialog of the operating system that names what is signed, never by the page. Requests only with a token of the session, so that no other page or process can trigger a decision. Signing through the page only after D-5 | O-04, O-24, O-26 | code |
| 4 | | **Public read-only view**: after each merge a workflow publishes a static page of the same data to GitHub Pages; no secret, no write access, nothing that is not already in the public repository | O-25, course MVP | code, workflow |
| 5 | Measurable operational efficiency | Time log from the first day: setup minutes per project; per accepted change the active operating minutes, the review minutes, the administrative interactions and the decisions, each apart; resource use as reported | O-23 | process, small tool |

## 4. Extensions, decided apart and not part of the acceptance of A.1

| No. | Extension | Why apart |
| --- | --- | --- |
| E-1 | Key agent: the human key unlocked once per working session | Security-relevant: an unlocked key must never be usable by an agent process. Needs its own ADR, and is not considered while the development agent shares the owner's operating-system user. |
| E-2 | Project reset and `factory reproduce <commit>` (QR-001, QR-003) | A reset can destroy work. For repeatable runs in A.1 a fresh temporary project from a template is enough; the reset follows with its own ADR. |
| E-3 | Automatic approval or merge without a human decision | Not in A.1 at all. It changes the authority of the factory and needs a change of the vision and a concept of permissions. |

## 5. Not in A.1

- New agent roles; requirements analyst, architect and planner as agents (stage B).
- The full command center (stage C): several projects and agents at once, cost trends and budgets, a polished interface. A.1 builds its first version.
- The comparison against a coding agent alone and against combined tools (stage D).
- A sandbox in which the coding agent runs tests (O-08): it needs its own ADR on the token next to a shell; stage B.

## 6. Acceptance criteria (proposal)

Each is shown from a fresh clone and recorded in a verification row, as in stage A.

| No. | Criterion | Measured by |
| --- | --- | --- |
| AC-1 | A new integration project is set up from an empty repository with `factory init` and the one-time manual steps it prints (keys, signing key of the account, secret of the model, and any setting the API refused); `check_project` finds nothing. No other GitHub page is opened. | the run, its output, the time log |
| AC-2 | One task goes from approved states to a merged change with at most two human decisions (approve task, approve change), without the browser. Passphrase entries are counted, not limited. | the time log |
| AC-3 | For a defined list of failure classes, each is provoked once on the path of AC-1 and AC-2 and names its cause and the next command: missing secret, missing event policy, a check still running, a rejected change, a run that ends at its limit, `gh` not logged in. | the outputs, kept in the verification row |
| AC-4 | The controls of stage A still hold: a forged evidence is refused, the agent cannot change the tests, every step leaves a signed record, `factory chain` shows the chain, a merge before the checks is refused, and a merge in the factory's own repository without a review decision is refused without changing the protected state (D-4). | the checks of VR-009, VR-012 and VR-014 run again; one negative test of D-4 |
| AC-5 | The command center v0 shows for the project of AC-2 what was done, verified, decided, used and taken over by the factory, each item traceable to a record, and the two decisions of AC-2 are taken in it without GitHub and without the command line. A request without the token of the session is refused. | the run, the records, one negative test |
| AC-6 | The time log has numbers for AC-1 and AC-2: setup minutes, operating minutes, review minutes, administrative interactions and decisions per accepted change. | the time log |
| AC-7 | After the merge of AC-2 the public view shows the new state at its public URL; it holds no secret and offers no action. | the page, a search of it for secrets |
| AC-8 | A second person, not the owner, installs the factory, sets up a project and takes one task to a merge on their own machine with their own accounts. Every help the owner gives is written down; the help needed is reported as a result, not hidden. | the time log of that person, the list of help |

**Evaluation targets for AC-6** are fixed in D-2 (section 9) and reported against after the run. They are targets of the evaluation, not guarantees, and review time is never shortened to meet them.

## 7. Order and time box

Order: confirm the API (outcome 1), time log (5), the release of the shipped files with its smoke test (3), installation and `factory init` (1), `factory overview --json` and the next step (2, 4), the local command center v0 (4), the public view (4), the integration run and the review condition (3), the test with a second person (AC-8).

**Time box: implementation ends on 22 Dec 2026.** What is not done by then leaves A.1 and goes to the optimization backlog; the time box is not extended. 23 Dec 2026 to 15 Jan 2027 is buffer, the test with a second person and the MVP at its public URL.

## 8. Outside this RC: the boundary between owner and agent

The development agent gets its own operating-system user (or machine) and its own Git identity without push rights **before further privileged local work**, independent of A.1 and of the product roadmap (O-09, O-10, LL-A-04; decision D-5). The boundary was crossed again on 30 Nov 2026, without harm. This is a security measure of the development environment, not a feature of the factory.

## 9. Decisions and final scope

The following planning decisions are fixed for RC-003. No further scope decisions are required before the owner's formal approval.

### D-1: Stage A.1

Stage A.1 is introduced as a separate stage between stage A and stage B. It must pass its own acceptance criteria before stage B starts.

### D-2: Evaluation targets

The following targets are fixed before implementation and must be measured and reported:

- Active setup time for a second project: less than 20 minutes.
- Active operating time per accepted change, excluding engineering review: less than 10 minutes.
- Administrative interactions per accepted change: no more than 3. stage A has no measured baseline for this number; it is a target, and the first measured run shows whether it holds.
- Normal task workflow: no more than 2 human approval decisions, without bypassing required controls.

Engineering review time and administrative time are recorded separately. Safety controls must not be weakened to meet these targets. Missing a productivity target is reported as an evaluation result, not concealed as a successful outcome.

### D-3: Deferred extensions

E-1 (key agent) and E-2 (project reset) are deferred to the optimization backlog (`docs/07-optimization/`). Neither is required for stage A.1 acceptance.

E-3 (delegated approval and automatic merge) is excluded from stage A.1. Any future introduction requires a separate change to the vision and an explicit authorization model.

### D-4: Mandatory review protection

A merge requiring review must be technically blocked until a valid review decision and all required authorization and verification evidence are present.

A negative test must demonstrate that an unauthorized merge is refused without changing the protected state.

In the factory's own repository this is a required check that reads a review decision signed by the owner for the head commit (section 3, outcome 3), not a required approving review of GitHub, which the owner cannot give on his own pull request.

### D-5: Isolation of the development agent

The local development agent must operate under a separate security identity before further privileged local work. It must not inherit the owner's Git credentials or signing authority.

This is a security measure of the development environment, independent of RC-003 (section 8).

### D-6: Scope control

Stage A.1 implements the five outcomes defined in section 3:

1. Automated project setup.
2. Guided execution.
3. Reliable integration and updates.
4. Command center v0, local and public.
5. Measurable operational efficiency.

Additional agent roles, the full command center of stage C, autonomous approval authority and the agent-side test sandbox remain outside stage A.1.

Any further scope change requires the established change-control process. The time box of section 7 is part of the scope.

### D-7: Approval

Draft 4 is the final version for the owner's approval; no further review round is planned.

RC-003 remains formally unapproved until the owner records the approval. No implementation authority is implied by these planning decisions.