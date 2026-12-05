# RC-005 (draft 1): Approval by a Signed Policy and a Key Unlocked Once per Session

Status: **proposed, not approved.** Draft 1, 5 Dec 2026, written by a coding agent from a task of the human. No row for it is in `changes.md`, nothing of it is built, and nothing may be built from it before it is approved.

**Two preconditions are not met.** [RC-003, Draft 5](RC-003-stage-a1-draft-5.md) says this change request is written only after the development agent runs under its own Windows user (item 3, P-2); the [guide](../../04-engineering-process/agent-windows-user.md) for that exists and is not carried out. Experiment 1 of the [research](../../07-optimization/research/E-experiments.md) (can a key be unlocked for a session on the real machine?) is not run. This draft is written ahead of both so that the human can decide with the threat model in hand; it cannot be approved before both are done, and section 4 may change with the result of the experiment.

## 1. The change

**Today.** Every approval is signed with the human key, and the passphrase is typed for each one (ADR-0005, point 2; SR-006). The command center only reads (FR-164).

**Proposed.** Three parts.

1. **A policy.** A file of the project on the default branch that says which approvals may be given in a session: which kind, for which tasks, how many, and for how long a session may last. It is signed with the human key and the passphrase, in a signature namespace of its own, and changes only by a pull request like every protected file.
2. **A session.** The human opens it in a terminal and types the passphrase once. From then until its end, an approval the policy covers needs no passphrase. It still needs one explicit act of the human per decision, and the core shows what is signed before it signs.
3. **A check on GitHub.** `approval-gate` reads the policy from the default branch and lets an approval given in a session count only if the policy covers it, the session was open, and the evidence passed. An approval given in a session is marked as such in its record and names the hash of the policy.

**What does not change.** An approval is a decision of a human (E-3 of RC-003 stays excluded: no approval without a human decision). The agent, a verification run and every automatic step of the factory hold no means to approve (SR-006). Evidence counts only with the attestation of `verify-trusted` (ADR-0004).

**What it touches.** None of these is changed by this draft:

| Place | Why |
| --- | --- |
| ADR-0005, point 2 (accepted) | it says the human key is "not held unlocked by a key agent". With variant A of section 4 it must change; with variant B it can stay. An accepted record is changed by the human |
| SR-006, FR-162, FR-164, IR-021 | the means to approve, approvals in the command center, the read-only screens, the equivalent command; new wording is needed and not written here |
| `rights-and-credentials.md`, sections 1 and 5 (points 3 and 5); `tests/security/test_rights.py` | "nothing starts or asks a key agent" and "no key agent holds the human key" |
| the gate script and the shipped files (ADR-0008) | the gate learns the policy; projects get a new shipped version |
| the contract of the command center, hard limits 1 to 4 and the resource `session` | reopened by this change request only (RC-003 Draft 5, section 3) |

## 2. Threat model: who can use an unlocked key

A key that needs no passphrase is used by whoever can reach it. "The human" below is the Windows user of the human.

| Who | Can it obtain a signature while a session is open? | What limits the harm |
| --- | --- | --- |
| Any other program of the human's user: an editor extension, a build script, a dependency of a tool | **Yes.** A key agent serves every process of the same user, and no limit on what is signed or in which namespace is documented (research; assumption). A key file without passphrase is readable in the same way | only what GitHub checks: the policy, the end of the session, the evidence. A signature made in a session therefore proves "a program of the human's user, during a session", not "the human decided" |
| The coding agent **before** it has its own Windows user | **Yes**, as any program of that user. It writes the change and could sign its approval | nothing acceptable. This is why the separate user is a precondition |
| The coding agent **after** it has its own Windows user | Expected: no. That the key agent of Windows refuses another user is **not verified** (experiment 1). Paths that remain: Docker (guide, step 7), an administrator password typed in its session, a file it writes that a program of the human later runs | the guide's checks; the guard of the checkout; the human reads a branch before fetching and running it |
| Code of a task branch that the human runs locally (tests, a script) | **Yes**, it runs as the human | verification runs on GitHub, not locally; a session should not be open while foreign code is run |
| The local server of the command center and its dependencies | **Yes** if it runs as the human, which it does (risk R-15 of the contract) | section 6: the server never signs and passes no free text to the signer |
| A web page in the browser of the human | It cannot reach the key, but it can send a request to a local port | section 6: only requests of the command center's own page, with a token of this start of the server |
| A person at the unlocked machine | **Yes**, by the same click as the human | the end of the session; the screen lock (open decision O-7) |
| A job on GitHub, the verification run | No. No key is there | unchanged |

Two things follow. First, with a session open, **the passphrase no longer separates the human from the programs of their user**; the separation that is left is the policy checked on GitHub. Second, the agent still chooses what is put before the human. A click is cheaper than a passphrase; what makes it safe is that the click can only approve what has passed evidence.

## 3. The findings of the research on OpenSSH for Windows

From `docs/07-optimization/research/` (3 Dec 2026, not reviewed) and from the machine (5 Dec 2026, read only):

- Upstream OpenSSH documents a lifetime for an added key (`ssh-add -t`) and a confirmation per use (`ssh-add -c`). (verified on the manual page)
- On Windows an issue of the project reports that the agent refuses the lifetime option; it was closed as a duplicate of a request open since 2022. (verified that the issues say so; not tested)
- That an added key stays in the Windows agent across a restart is an assumption; nothing was found on `-c` for Windows; support for hardware keys in the Windows build was not confirmed.
- Any program of the user can ask the agent for a signature while the key is in it. (assumption)
- On the machine of the human the service `ssh-agent` is stopped and disabled, and OpenSSH for Windows is 9.5p1.

**Consequence.** With the key agent of Windows there is **no reliable lifetime of an added key**: a session would end only when a program removes the key, and a program can fail. A design must not depend on the agent for the end of a session.

## 4. Three ways to build the session

| | Variant | End of the session | Human key unlocked? |
| --- | --- | --- | --- |
| A | The human key is added to a key agent for the session | on Windows only by removal; upstream by lifetime | yes |
| B | **A session key of its own.** Opening a session makes a new key pair. The human signs, with the passphrase, a grant: the public session key, the hash of the policy, valid until a time. Approvals of the session are signed with the session key. The gate accepts them only with a valid grant, inside the policy, and only while the grant is valid at the time the gate runs | by the time in the grant, checked on GitHub; earlier by a signed end record | **no** |
| C | A hardware key that needs a touch per signature | there is no session | no; one touch per approval |

**Recommended: B.** The human key is never unlocked, so ADR-0005 keeps its wording. A signature of the session key can be told apart from one of the human key, which variant A cannot offer: an agent that holds the human key signs the policy itself or a frame as readily as an approval, and "this always needs the passphrase" could then not be checked by anyone. The end of the session does not depend on OpenSSH for Windows. The session key is still usable by every program of the human's user until the grant ends (section 2); the policy bounds what that is worth. Variant C is the strongest and may replace B if experiment 1 shows that it works on the machine. Variant B is a proposal of this draft; the research and RC-003 name variant A.

## 5. What the policy may and may not allow

**May allow**, each only if written in the policy: the approval of a change of a task whose requirement and acceptance tests were approved with the passphrase, and whose evidence passed for exactly the head commit; a rejection; a limit per project, per kind of task and per session (number of approvals, longest duration).

**Never, whatever the policy says.** The gate refuses these for a session, so that a wrong policy cannot allow them:

1. **A merge without passed evidence.** No approval of a session counts for a head commit without an attested, passed verification of that commit.
2. The policy itself, the frame, the list of signers, the acceptance tests, the workflows and the gate script, and every change by the human under ADR-0009. These keep the human key and the passphrase.
3. The approval of states (requirements and their acceptance criteria): they define what "passed" means (proposal; open decision O-3).
4. A decision on a blocker that sets a check aside.
5. Anything from the public view or from the assistant; anything without an explicit act of the human for this one decision; several decisions by one act.

## 6. How the session ends, and what the command center may do

**The end.** A session ends at the first of: the time in the grant (proposed: at most four hours); the command that closes it, which writes a signed end record and deletes the session key; the end of the process that holds the key. After the end the gate refuses every approval of that session whose merge has not happened. A session that ended by a crash ends by its time.

**The command center, with a session open,** may show for an item the policy covers one control to approve and one to reject. Then:

- The human clicks; a dialog shows what would be signed (task, head commit, evidence, the clause of the policy) and asks for confirmation. One click, one decision.
- The command center sends the identifier of the item, nothing else. **The core signs.** It reads the records itself, checks policy, session and evidence, and refuses otherwise. The command center and the local server hold no key and compute no approval.
- The signer runs apart from the web server and its dependencies and takes no text from the request into what it signs.
- The request is accepted only from the page of the command center, with a token made at the start of the server, on the loopback address.
- The same decision has a command of the command line (IR-021).
- Without an open session the command center stays as today: it shows the command to run.

**Never:** an approval from the public view; an approval started by the assistant or by a proposal of it; a control to open a session without the passphrase typed in a terminal.

**Tests to be written with the requirements** (each a negative test): an approval of a session outside the policy, after the end, without evidence, or signed by a key without a grant does not pass the gate; a second Windows user cannot use the session; the public export holds no control; the assistant has no tool that approves.

## 7. Open decisions for the human

| No. | Decision | Proposal of this draft |
| --- | --- | --- |
| O-1 | Variant A, B or C (section 4) | B; C if the experiment supports it |
| O-2 | Is this change request decided before the separate Windows user exists and experiment 1 is run? | no |
| O-3 | May a session approve states, or changes only? | changes only |
| O-4 | The longest session, and the number of approvals in one | four hours; no number proposed |
| O-5 | Where the session key lies: a file in the home folder, a process of the core, a key agent | not decided; the experiment informs it |
| O-6 | May the command center offer the click at all in stage A.1, or does the session serve the command line first? | command line first |
| O-7 | Does locking the screen end the session? | yes, if it can be detected; not examined |
| O-8 | May a rejection be given by a click without a session? It is signed too | no: every signed record needs the session or the passphrase |
| O-9 | Does the policy apply to the factory's own repository, where the human reviews code of the agent? | no, not in stage A.1 |
| O-10 | Which requirements are new or reworded (SR-006, FR-162, FR-164), and the row of `changes.md` | written after O-1 |
| O-11 | The decision record for the session (E-1 of RC-003, Draft 3, asks for its own ADR) | a new ADR, drafted after O-1 |

## 8. Approval

| Approved by, date |
| --- |
| |
