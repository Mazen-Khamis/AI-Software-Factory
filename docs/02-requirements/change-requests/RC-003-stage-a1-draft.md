# RC-003 (draft): Stage A.1, operating the factory with little effort

Status: **draft for the human's decision, not approved.** Draft 3, 30 Nov 2026 (Draft 2 after an external review: the key agent and the project reset moved out of the acceptance into extensions; a project overview, end-to-end smoke tests and the review condition of O-18 added; acceptance criteria made independent of the key agent; operating time and review time measured apart. Draft 3: the planning decisions of section 9, with the targets fixed and the review protection made technical). Written with Claude (claude.ai) from [stage-a-findings.md](../../07-optimization/stage-a-findings.md) (Draft 3) and [factory-init.md](../../03-architecture/spec/factory-init.md) (proposal). To be decided after the one-slide pitch of 4 Dec 2026. If approved, the row below goes into [changes.md](../changes.md) and the approval column is filled in by the approver only.

## 1. The row for `changes.md`

| ID | Date | Affected IDs | What changed | Reason | Effects on requirements, tests, architecture, effort | Approved by, date |
| --- | --- | --- | --- | --- | --- | --- |
| RC-003 | (date of decision) | Stage plan (`docs/06-backlog/`); QR-001; IR-043; findings O-02, O-03, O-18, O-23 to O-30 | A stage A.1 is added between stage A and stage B. It introduces no additional agent roles and no autonomous engineering authority. It improves the operational usability, reliability and observability of the workflow of stage A: one command sets up a project, a task goes from approval to merge with at most two human decisions and without the browser, the factory explains its state and what it did, every defined failure names its cause and the next command, and the human time is measured from the first day. | Stage A proved control but not value: the agent needed about two minutes for a feature, the human hours for setup, signatures, shipped files and recovery (findings, section 1; LL-A-01, LL-A-02). Adding agents on this workflow adds complexity, not productivity. | New requirements for `factory init`, `factory next`, `factory overview` and the time log are written before work starts (section 6). One release of the shipped files under ADR-0008 (section 3). The key agent and the project reset are extensions with their own ADRs and do not hold up A.1 (section 4). Effort: section 7. Stage B starts after A.1 is accepted. | |

## 2. What A.1 must show

**The factory sets up a project largely by itself, takes an approved engineering task to a merge with minimal operation, and explains its state, without giving up any safety guarantee of stage A.**

A.1 does not answer whether the factory is worth more than a coding agent alone. That is stage D. A.1 makes the comparison fair: without it, stage D would measure the effort of a walking skeleton.

## 3. Scope, in five outcomes

| No. | Outcome | Item | From | Kind |
| --- | --- | --- | --- | --- |
| 1 | Automated project setup | `factory init <owner>/<name>`: the steps of factory-init.md that are local or confirmed through the API; the remaining manual steps printed with their exact values; ends with `check_project` | O-02, QR-001 | code |
| 1 | | Each "API, confirm" step of factory-init.md tried once against a test repository before `init` is built on it; no automation is claimed for a step until then (event policy included) | factory-init.md, section 3 | test run |
| 2 | Guided execution | `factory next`: what is waiting, whose decision it is, and the one command to run. The steps between two human decisions that the rules already permit run without being asked for one by one; a stopped step can be resumed | O-03, O-24, O-26, O-27 | code |
| 2 | | Fewer prompts without a key agent: one command per human decision that does everything this decision needs, with one signature | O-01, O-03 | code |
| 3 | Reliable integration and updates | Contract tests of the `gh` layer (done in `wp/a1-prep`) plus the integration run: every reading call sent once against a test repository, in CI, with its own token | O-28, LL-A-03 | test |
| 3 | | End-to-end smoke test per path before every release of the shipped files: one task merge and one owner change in a test integration repository | O-29 | test |
| 3 | | Review before merge (D-4): in the factory's own repository a required check passes only when a review decision, signed by the human, exists for the head commit of the pull request; the merge button is refused without it. A required approving review of GitHub does not work here, because the human cannot approve their own pull request. In a project the factory merges only under the conditions of stage A | O-18 | rule, small code |
| 3 | | One release of the shipped files under ADR-0008: the gate names method, endpoint and exit status (O-30), `GhCommand` names GET everywhere, the gate reads "404" only from what `gh` said. Each project takes it with its own exception of ADR-0008, authorized by the human for this release; no later update is covered by it | O-30, report of `wp/a1-prep` | shipped files |
| 4 | Basic engineering visibility | `factory overview` (terminal, no graphical interface): what the agent did, what was verified with which evidence, which decisions wait, what the run used as the agent reports it, and which steps the factory did that the human did by hand in stage A | O-25 | code |
| 5 | Measurable operational efficiency | Time log from the first day: setup minutes per project; per accepted change the active operating minutes, the review minutes, the administrative interactions and the decisions, each apart; resource use as reported | O-23 | process, small tool |

## 4. Extensions, decided apart and not part of the acceptance of A.1

| No. | Extension | Why apart |
| --- | --- | --- |
| E-1 | Key agent: the human key unlocked once per working session | Security-relevant: an unlocked key must never be usable by an agent process. Needs its own ADR, and is not considered while the development agent shares the human's operating-system user. |
| E-2 | Project reset and `factory reproduce <commit>` (QR-001, QR-003) | A reset can destroy work. For repeatable runs in A.1 a fresh temporary project from a template is enough; the reset follows with its own ADR. |
| E-3 | Automatic approval or merge without a human decision | Not in A.1 at all. It changes the authority of the factory and needs a change of the vision and a concept of permissions. |

## 5. Not in A.1

- New agent roles; requirements analyst, architect and planner as agents (stage B).
- The command center as a graphical interface (stage C). `factory overview` and `factory next` are its command-line forerunners.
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
| AC-5 | `factory overview` shows for the project of AC-2 what was done, verified, decided, used and taken over by the factory, each item traceable to a record. | the output, compared with the records |
| AC-6 | The time log has numbers for AC-1 and AC-2: setup minutes, operating minutes, review minutes, administrative interactions and decisions per accepted change. | the time log |

**Evaluation targets for AC-6** are fixed in D-2 (section 9) and reported against after the run. They are targets of the evaluation, not guarantees, and review time is never shortened to meet them.

## 7. Effort and order

Proposed order: confirm the API (outcome 1), time log (5), the release of the shipped files with its smoke test (3), `factory init` (1), `factory next` and the bundled decisions (2), `factory overview` (4), the integration run and the review condition (3).

Rough effort, to be checked against the time log of the first items: about one to two weeks of agent work with reviews by the human, before the MVP of 15 Jan 2027.

## 8. Outside this RC: the boundary between human and agent

The development agent gets its own operating-system user (or machine) and its own Git identity without push rights **before further privileged local work**, independent of A.1 and of the product roadmap (O-09, O-10, LL-A-04; decision D-5). The boundary was crossed again on 30 Nov 2026, without harm. This is a security measure of the development environment, not a feature of the factory.

## 9. Decisions and final scope

The following planning decisions are fixed for RC-003. No further scope decisions are required before the human's formal approval.

### D-1: stage A.1

stage A.1 is introduced as a separate stage between stage A and stage B. It must pass its own acceptance criteria before stage B starts.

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

In the factory's own repository this is a required check that reads a review decision signed by the human for the head commit (section 3, outcome 3), not a required approving review of GitHub, which the human cannot give on their own pull request.

### D-5: Isolation of the development agent

The local development agent must operate under a separate security identity before further privileged local work. It must not inherit the human's Git credentials or signing authority.

This is a security measure of the development environment, independent of RC-003 (section 8).

### D-6: Scope control

stage A.1 implements the five outcomes defined in section 3:

1. Automated project setup.
2. Guided execution.
3. Reliable integration and updates.
4. Basic engineering visibility.
5. Measurable operational efficiency.

Additional agent roles, graphical command-center features, autonomous approval authority and the agent-side test sandbox remain outside stage A.1.

Any further scope change requires the established change-control process.

### D-7: Approval

The scope and evaluation targets are finalized for the human's approval after the one-slide pitch on 4 December 2026.

RC-003 remains formally unapproved until the human records the approval. No implementation authority is implied by these planning decisions.