# RC-005 (draft 2): Approval by a Signed Policy and a Session Key of Its Own

Status: **proposed, not approved.** Draft 2, 5 Dec 2026, written by a coding agent from the decisions of the human of 5 Dec 2026 on Draft 1 (section 7). Draft 1 was written the same day, before the two preconditions were met; Draft 2 replaces it in full. A row RC-005 is proposed in `changes.md` with an empty approval; the requirement rows of section 8 are proposals and take effect only with the approval of that row. The decision record is the draft [ADR-0013](../../03-architecture/adr/ADR-0013-session-key.md), status proposed. Code for the command line exists on a branch of a work package and is not merged; the change to the gate is prepared as a patch and not applied (report `docs/05-evaluation/reports/2026-12-05-rc005/report.md`).

**The preconditions.** The coding agent runs under a Windows user of its own since 5 Dec 2026 (D-5 of RC-003; decision O-2). Experiment 1 of the [research](../../07-optimization/research/E-experiments.md) concerns a key in a key agent, variant A of section 4; with variant B decided (O-1) nothing of this change request depends on it.

## 1. The change

**Today.** Every approval is signed with the human key, and the passphrase is typed for each one (ADR-0005, point 2; SR-006). The command center only reads (FR-164).

**Decided.** Three parts.

1. **A policy.** A file of the project on the default branch, `.factory/policy.yaml`, that says what a session may approve: which kind (in stage A.1 only the change of a task), for which tasks, how many approvals and for how long. It is signed with the human key and the passphrase as a file, in a signature namespace of its own (`factory-policy`), and changes only through an owner change like every protected file (ADR-0009).
2. **A session with a key of its own.** The human opens it in a terminal and types the passphrase once. The core makes a new key pair for this session and the human signs a grant: the public session key, the hash of the policy, a time until which the session is valid (at most four hours) and a number of approvals (at most ten). From then until its end, the approval of a change the policy covers is signed with the session key and needs no passphrase. It still needs one explicit act of the human per decision, and the core shows what is signed before it signs. The human key is never unlocked: it stays encrypted on disk, and no key agent holds it.
3. **A check on GitHub.** `approval-gate` accepts an approval signed by a session key only with a valid grant, inside the policy as it is on the default branch, before the time of the grant, within its count, and only with passed evidence for exactly the head commit. An approval given in a session is marked as such in its record and names the grant and the hash of the policy.

**What does not change.** An approval is a decision of a human (E-3 of RC-003 stays excluded: no approval without a human decision). The agent, a verification run and every automatic step of the factory hold no means to approve (SR-006). Evidence counts only with the attestation of `verify-trusted` (ADR-0004). ADR-0005 keeps its wording: the human key is not held unlocked by a key agent, and a signature of the human key still means that the passphrase was typed.

**What it touches.**

| Place | How |
| --- | --- |
| ADR-0005, point 2 (accepted) | keeps its wording (variant B); ADR-0013 adds to it |
| SR-006, FR-162, FR-164, IR-021 | reworded as section 8 proposes; the rows in the requirement files change only with the approval of the row RC-005 |
| New requirement rows FR-171, FR-172, FR-173, SR-047 | proposed with this change request (section 8) |
| `rights-and-credentials.md`, section 1 | one row for the session key, added with the code; sections 1 and 5 keep "no key agent holds the human key", which stays true |
| `record-formats.md`, `command-line.md` | the new records, the new subcommands, the new fields of an approval |
| The gate script and the shipped files (ADR-0008) | the gate learns the grant, the policy and the session key; prepared as a patch, applied by the owner through the exception of ADR-0008, point 5, before the first session of a project |
| The contract of the command center, hard limits 1 to 4 and the resource `session` | first step (O-6, 5 Dec 2026): not touched, the command center stays read-only and shows the command to run. Second step (6 Dec 2026, this draft, section 6): the resource `session` is rewritten to what `factory session status` delivers, the resource `decision` and the operation `decideChange` are added, and hard limits 2 and 3 get a proposed amendment for this one operation (contract.md, section 1) |

## 2. Threat model: who can use the session key

A key that needs no passphrase is used by whoever can reach it. "The human" below is the Windows user of the human.

| Who | Can it obtain a signature while a session is open? | What limits the harm |
| --- | --- | --- |
| Any other program of the human's user: an editor extension, a build script, a dependency of a tool | **Yes.** The session key is a file of the user without a passphrase | only what GitHub checks: the policy, the grant, its time and count, passed evidence for exactly the head of an open pull request. A signature of a session key proves "a program of the human's user, during a session", not "the human decided"; it can approve only what the human would have been shown with passed evidence, at most ten times in four hours, and nothing else: no states, no frame, no policy, no signers, no decision on a blocker |
| The coding agent, under its own Windows user (since 5 Dec 2026) | No, as long as the home folder of the human is closed to other users (guide of the Windows user, step 2) and Docker does not share it (step 7). Paths that remain: an administrator password typed in its session; a file it writes that a program of the human later runs | the guide's checks; the human reads a branch before fetching and running it |
| Code of a task branch that the human runs locally (tests, a script) | **Yes**, it runs as the human | verification runs on GitHub, not locally; a session should not be open while foreign code is run |
| The local server of the command center and its dependencies | **Yes** if it runs as the human, which it does (risk R-15 of the contract) | the server never signs and holds no key, in both steps of O-6. In the second step it hands a confirmed click to the core in a process of its own, which signs with the session key or refuses; what the server can do is what every program of the human's user can do with the key file (ADR-0013, remaining risks), no more. The token of the page keeps a page of another site from starting it (IR-028) |
| A web page in the browser of the human | It cannot reach the key; it can send a request to a local port | no route of the local server signs (IR-025, IR-027) |
| A person at the unlocked machine | **Yes**, by the same command as the human | the end of the session by time or command; the screen lock does not end it (O-7) |
| A job on GitHub, the verification run | No. No key is there | unchanged |
| A holder of the human key | signs grants and everything else, as today | the passphrase; retirement of the key (ADR-0008) |

Two things follow. First, with a session open, **the passphrase no longer separates the human from the programs of their user for the approval of a change**; the separation that is left is the policy, the grant and the evidence, all checked on GitHub. Second, the agent still chooses what is put before the human. A command without a passphrase is cheaper than one with it; what makes it safe is that it can only approve what has passed evidence.

## 3. The findings of the research on OpenSSH for Windows

From `docs/07-optimization/research/` (3 Dec 2026, not reviewed) and from the machine (5 Dec 2026, read only):

- Upstream OpenSSH documents a lifetime for an added key (`ssh-add -t`) and a confirmation per use (`ssh-add -c`). (verified on the manual page)
- On Windows an issue of the project reports that the agent refuses the lifetime option; it was closed as a duplicate of a request open since 2022. (verified that the issues say so; not tested)
- Any program of the user can ask the agent for a signature while the key is in it. (assumption)
- On the machine of the human the service `ssh-agent` is stopped and disabled, and OpenSSH for Windows is 9.5p1. `ssh-keygen -Y sign` and `-Y verify` with a namespace and a list of signers with `namespaces` and `valid-before` are documented and are what the factory already uses for the records branch (ADR-0008).

**Consequence.** With the key agent of Windows there is **no reliable lifetime of an added key**. Variant B needs no agent: the time of a session stands in the grant, and the gate reads its own clock.

## 4. The three ways, and the decision

| | Variant | End of the session | Human key unlocked? |
| --- | --- | --- | --- |
| A | The human key is added to a key agent for the session | on Windows only by removal; upstream by lifetime | yes |
| **B** | **A session key of its own.** Opening a session makes a new key pair. The human signs, with the passphrase, a grant: the public session key, the hash of the policy, valid until a time, a number of approvals. Approvals of the session are signed with the session key. The gate accepts them only with a valid grant, inside the policy, and only while the grant is valid at the time the gate runs | by the time in the grant, checked on GitHub; earlier by a signed end record | **no** |
| C | A hardware key that needs a touch per signature | there is no session | no; one touch per approval |

**Decided: B** (O-1, 5 Dec 2026). The human key is never unlocked, so ADR-0005 keeps its wording. A signature of the session key can be told apart from one of the human key, which variant A cannot offer. The end of the session does not depend on OpenSSH for Windows. The session key is still usable by every program of the human's user until the grant ends (section 2); the policy, the count and the evidence bound what that is worth. Variant C may replace B later without a change to the policy or the gate. How B is built is the draft [ADR-0013](../../03-architecture/adr/ADR-0013-session-key.md).

## 5. What the policy may and may not allow

**May allow**, each only if written in the policy: the approval of a change of a task whose requirement and acceptance tests were approved with the passphrase, and whose evidence passed for exactly the head commit; for all tasks or for a list of tasks; a number of approvals per session (at most ten) and a longest duration (at most four hours). A rejection is not given in a session (O-8): it is signed with the human key and the passphrase, as every other signed record.

**Never, whatever the policy says.** The gate refuses these for a session, so that a wrong policy cannot allow them:

1. **A merge without passed evidence.** No approval of a session counts for a head commit without an attested, passed verification of that commit.
2. The policy itself, the frame, the list of signers, the acceptance tests, the workflows and the gate script, and every change by the human under ADR-0009. These keep the human key and the passphrase; a session key is on no list an owner change is judged by.
3. The approval of states (requirements and their acceptance criteria): they define what "passed" means (O-3).
4. A decision on a blocker that sets a check aside, and a rejection (O-8).
5. Anything from the public view or from the assistant; anything without an explicit act of the human for this one decision; several decisions by one act.

## 6. How the session ends, and what the command center may do

**The end.** A session ends at the first of: the time in the grant (at most four hours, O-4); the command that closes it, which writes an end record signed with the session key and deletes the key; the limit of approvals, after which the key signs nothing more that counts. After the end the gate refuses every approval of that session whose merge has not happened. A session that ended by a crash ends by its time. Locking the screen does not end it (O-7).

**The command line** (O-6): `factory session open`, `factory session status`, `factory session close`, and `factory approve change RUN-…`, which signs with the session key while a session is open and with the human key otherwise. `status` shows whether a session is open, until when and how many approvals are left, never the key.

**The command center, in the first step of O-6** (5 Dec 2026), stays read-only and shows the command to run, with a session open or not (FR-164).

**The command center, in the second step of O-6** (6 Dec 2026, this package; proposed with the rows FR-174 and IR-028 of section 8): while a session is open, the screen Decisions and the inspector offer `Approve` and `Reject` for a change that waits, beside the command (IR-021). One click, one decision: a dialog shows what would be signed, as the answers of the core deliver it (task, run, head commit, evidence, session, the clause of the policy) and the equivalent command, and sends nothing until the human confirms. The request names the run and nothing else; the server holds no key and computes nothing. It hands the run to the core in a process of its own (`factory approve change RUN --session`), whose environment holds no path of a key; the core checks policy, grant, time, count and passed evidence for exactly the head commit again and signs with the session key, or refuses with the reason, which the dialog shows with the command to run. `--session` signs with the session key only and never asks for the human key; it needs no terminal, because it needs no passphrase. Without a session the command center stays as in the first step. Never: a control in the public export, an approval started by the assistant or from a proposal, a control that opens a session (that stays a terminal command with the passphrase). **Reject** is offered so that the two decisions stand together, but by O-8 a rejection is signed with the human key and the passphrase: the core refuses the click in every case and names `factory reject RUN --reason "<why>"`. If the human wants a rejection in a session, O-8, SR-006 (reworded), ADR-0013 and the gate of SR-047 need a decision of the human; this package does not take it.

**The terminal check.** Until this step, `approve change` in a session still needed a terminal on standard input, as every subcommand with the human key does. The server has none, so `--session` drops that check. ADR-0013 already names the risk this leaves: while a session is open, every program of the human's user can sign with the key file; the terminal check never held against such a program, it only stopped an accidental or a prompted non-interactive approval. The human decides whether that is acceptable (section 7, open) or whether `--session` should need a proof that the command center confirmed the click.

**Tests** (each a negative test; written with the code, with throwaway keys only): an approval of a session after the time of the grant, beyond the count, for states, without passed evidence, with a key without a grant, or after the end record is refused by the core and does not pass the gate; the session key file is deleted at the close; nothing of the key appears in an output or a log; an approval with the human key works as before.

## 7. Decisions of the human

Taken on 5 Dec 2026 on Draft 1. O-10 and O-11 were drafted by the coding agent the same day, as decided.

| No. | Decision | Decided | Date |
| --- | --- | --- | --- |
| O-1 | Variant A, B or C (section 4) | **B**: a session key of its own; the human key is never unlocked | 5 Dec 2026 |
| O-2 | Is this change request decided before the separate Windows user exists and experiment 1 is run? | decided now: the separate Windows user exists (D-5 done); experiment 1 concerns variant A only | 5 Dec 2026 |
| O-3 | May a session approve states, or changes only? | changes only, never states | 5 Dec 2026 |
| O-4 | The longest session, and the number of approvals in one | at most 4 hours and at most 10 approvals per session | 5 Dec 2026 |
| O-5 | Where the session key lies | a file in the home folder of the owner (the state folder of the factory), deleted at the end; never in the repository | 5 Dec 2026 |
| O-6 | May the command center offer the click in stage A.1? | command line first; the click in the command center is a later package | 5 Dec 2026 |
| O-6, second step | The click is built as section 6 describes (FR-174, IR-028, proposed). Is the dropped terminal check of `--session` acceptable, and should `Reject` stay a button that the core refuses, or go? | open: the human decides | 6 Dec 2026 (asked) |
| O-7 | Does locking the screen end the session? | not now; a session ends by its time or by a command | 5 Dec 2026 |
| O-8 | May a rejection be given without a session? | every signed record needs a session or the passphrase; a rejection is signed with the human key | 5 Dec 2026 |
| O-9 | Does the policy apply to the factory's own repository? | not in stage A.1 | 5 Dec 2026 |
| O-10 | Which requirements are new or reworded, and the row of `changes.md` | drafted: section 8 and the row RC-005 (proposed, approval empty) | 5 Dec 2026, draft by the coding agent |
| O-11 | The decision record for the session | drafted: ADR-0013, status proposed | 5 Dec 2026, draft by the coding agent |

## 8. Requirement rows: proposals

The rows in the requirement files change only with the approval of the row RC-005 in `changes.md`, to exactly this wording. New rows are added to the files with the stage `A` and the state `active`, marked with RC-005, and take effect only with that approval.

**Reworded**

| ID | Proposed wording | What changes |
| --- | --- | --- |
| SR-006 | The means by which a human approves or decides must not be available to an agent run, a verification run, or any automatic step of the factory. A session key (FR-172) is such a means for the approval of a change only, for at most four hours and ten approvals, under a policy signed with the human key; it must be a file of the human's user, never a secret of the platform, a job or a repository, and it must sign nothing but the approval of a change and the end of its own session. (Reworded with RC-005.) | the second sentence is new; the verification criterion gains "Test: A record of another kind signed with a session key is not accepted (ADR-0013, point 3)" |
| FR-162 | It must be possible to give approvals, rejections, and answers to questions in the command center. An approval given there must be signed by the core with the session key of an open session (FR-172) or refused; the command center must hold no key and sign nothing. (Stage C; the second sentence added with RC-005. The approval of a change while a session is open is in stage A.1 as FR-174; a rejection stays a terminal command by O-8.) | the second sentence is new; the stage stays C; the note names FR-174 (second step) |
| FR-164 | A local command center must be read-only on every screen it shows, with one exception: the control of FR-174 while a session is open; the screens are those of FR-167. Every screen must show a normal, an empty, a loading and an error state, show a value the core does not deliver as "not available", and compute no status of its own. No control may sign or write a record; the control of FR-174 only asks the core to. (Stage A.1, RC-003 Draft 5; reworded with RC-008; the exception added with RC-005, second step.) | second step: the exception for FR-174 is new; the first step changed the note only. FR-164 is approved: this rewording takes effect only with the approval of the RC-005 row |
| IR-021 | Every action in the dashboard that changes state and every query behind a dashboard view must have an equivalent command. The approval of a change in a session is such an action, and its command is `factory approve change` (FR-173); the control of FR-174 shows it beside the buttons and in its dialog. (Second sentence added with RC-005.) | the second sentence is new; the half-sentence on FR-174 with the second step |

**New**

| ID | File, section | Requirement | Source | Stage | State | Verification criterion |
| --- | --- | --- | --- | --- | --- | --- |
| FR-171 | 01-functional.md, 2 | A project may hold a policy, `.factory/policy.yaml` on its default branch, signed as a file with the human key in the signature namespace `factory-policy`, that says what a session may approve: only the change of a task, for all or for named tasks, with a longest duration of at most four hours and at most ten approvals per session. A policy whose signature does not verify against a human approver of the project must count as no policy. (Stage A.1, RC-005.) | G4, P3 via FR-023, SR-006 and RC-005 | A | active | Test: A session cannot be opened without a policy, with an unsigned one, with one signed by a key that is not a human approver, or with one that allows more than four hours or ten approvals; the hash of the policy is the one of the file at the head of the default branch. |
| FR-172 | 01-functional.md, 2 | The human must be able to open a session in a terminal with the passphrase typed once: the core makes a new key pair for the session in the state folder of the human, and the human signs a grant record with the human key that names the public session key, the hash of the policy, the time until which the session is valid and the number of approvals it may give. The human must be able to close the session, which writes an end record signed with the session key and deletes the key, and to ask whether a session is open, until when and how many approvals are left, without the key being shown. (Stage A.1, RC-005.) | G4, P3 via FR-023, SR-006 and RC-005 | A | active | Test: open, status and close with throwaway keys; after the close the key files do not exist and the end record is on the records branch; no output and no log holds the key; a second open while one is open is refused. |
| FR-173 | 01-functional.md, 2 | While a session is open, the approval of a change must be signed by the core with the session key and without a passphrase, only after the core has checked the policy at the head of the default branch, the grant, its time, its count and passed evidence for exactly the head commit; the record must say that it was given in a session and name the grant and the hash of the policy. Every other signed record must still need the human key and the passphrase. (Stage A.1, RC-005.) | G4, P3 via FR-022, FR-033 and RC-005 | A | active | Test: An approval after the time of the grant, beyond its count, for states, without passed evidence, with a key without a grant, or after the end record is refused and nothing is signed; one inside all limits is written with the fields `session` and `policy`; an approval with the human key works as before. |
| FR-174 | 01-functional.md, 9 | While a session is open, the local command center must offer `Approve` and `Reject` for a change that waits and that the policy covers, each as one click that opens a dialog showing what would be signed (task, run, head commit, evidence, session, policy clause) and the equivalent command, and that sends nothing until the human confirms. The request must name the run and nothing else; the core must check policy, grant, time, count and passed evidence for exactly the head commit again and sign with the session key in a process of its own, or refuse with the reason; a rejection must be refused with the command for the terminal (O-8). Without a session the command center must stay as FR-164 describes. No such control may exist in the public export (FR-166), be started by the assistant (FR-170) or from a proposal, and no control may open a session. (Stage A.1, RC-005, second step.) | G4, G8, P3, P9 via FR-162, FR-164, FR-173 and RC-005 | A | active | Test: With a session open, a confirmed click approves and the record is signed with the session key; without a session, outside the policy, after `valid_until`, beyond the count and without passed evidence the core refuses and nothing is signed; a click on Reject is refused with the command; the export holds no control and no token; the assistant has no tool that decides; nothing of a key appears in an answer or a log. Browser: the dialog shows what would be signed and sends nothing until confirmed. |
| IR-028 | 02-interfaces.md, 2 | `factory serve` must offer the decision of FR-174 as `POST /v0/changes/{run}/{approve|reject}` with no body, and answer it only for a request whose `Host` is the loopback address of the server, whose `Origin` is the page of the server and which carries the header `X-Factory-Token` with a token the server made at its start and wrote into its page, at most 5 per minute. The server must hold no key, compute no approval and read nothing of the request but the run in its path; it must hand the run to the core in a process of its own whose environment holds no path of a key, and return the answer of the core unchanged. `GET /v0/session` must deliver what `factory session status` delivers, never the key. Every other method on these routes, and every method but GET on every other route except `POST /v0/ask` (IR-027), must be refused. (Stage A.1, RC-005, second step; for this one route it amends "GET only" of IR-025 and the hard limit 2 of the contract of the command center.) | G8, R7, P9 via IR-025, IR-027 and RC-005 | A | active | Test: A request with a foreign `Origin` or `Host`, without the token, with the token of another start, or with a body is refused and reaches no core; the sixth in a minute is refused; the process of the core gets the run and the folder, no text of the request, and an environment without `FACTORY_HUMAN_KEY` and `FACTORY_RECORDING_KEY`; GET on the route is refused; `GET /v0/session` conforms to the contract and holds nothing of the key. |
| SR-047 | 05-security.md, 1 | `approval-gate` must let an approval signed with a session key count only if the grant it names is on the records branch before it and was signed by a human approver, the approval names the hash of the policy of the grant and that is the policy at the head of the default branch with a valid signature, the policy allows the kind and the task, the grant is within the policy and within four hours and ten approvals, the approval was given and the check runs before the time of the grant, no end record of the session exists, the approval is within the count, and passed evidence exists for exactly the head commit. It must refuse, whatever the policy says, a session approval of states, a rejection, a decision, a grant, an owner change, and any record not of the kind approval of a change. (Stage A.1, RC-005.) | G4, P3 via FR-023, SR-006, SR-024 and RC-005 | A | active | Test: Each condition is broken once on a records branch with throwaway keys and the gate refuses that approval while the branch stays valid; an approval with the human key passes as before. |

## 9. Approval

| Approved by, date |
| --- |
| |
