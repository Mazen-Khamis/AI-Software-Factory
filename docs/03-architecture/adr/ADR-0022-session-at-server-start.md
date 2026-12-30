# ADR-0022: A Session Opened When the Server Starts Signs the Owner's Operations of the Day

Status: accepted, 20 Dec 2026, Mazen Khamis; in force with RC-018, approved 20 Dec 2026 (proposed 19 Dec 2026, draft of a coding agent). The open points were decided by the owner on 20 Dec 2026, each as recommended: (1) the approval of a draft by option 1, the session key signs the owner commit, and ADR-0009 point 2 is added to accordingly; (2) at most twelve hours, and the session ends when the server stops; (3) one grant per project, opened when the server starts. The core signs in a process of its own, as for IR-028. Added on 20 Dec 2026 with RC-019: while a session is open, the command center may also ask the core to pause or resume a plan the policy lists (ADR-0019, point 3, as added to); those records keep the recording key and count toward the count of the session. Adds to [ADR-0005](ADR-0005-approvals-and-merge.md), [ADR-0013](ADR-0013-session-key.md) and [ADR-0018](ADR-0018-actions-from-the-browser.md), and changes the wording of none of them: where an accepted record or a requirement would change, this record says so and the change record [RC-018](../../02-requirements/change-requests/RC-018-stage-c1-draft.md) proposes the wording. Follows the [architecture principles](../principles.md). Added to on 30 Dec 2026 by [ADR-0030](ADR-0030-project-grant-at-server-start.md) with RC-026: the start of a session may also sign, with the human key, a grant to create a bounded number of `open` projects from one frame template.

## Requirements served

FR-190 and FR-192 (RC-018, proposed: the flows in the browser, signing outside it), SR-055 and SR-056 (RC-018, proposed), FR-174 and IR-028 (the pattern of a decision from the browser), FR-173 and SR-047 (what a session key may sign and what the gate counts), SR-006 (the means of approval out of reach of every automatic step), ADR-0005 point 2 (the human key never unlocked).

## Context

1. The owner wants one click in the browser to take effect at once: approve a plan, approve or reject a change, decide a blocker, merge, start or pause a plan.
2. The human key must never reach the browser or the server (SR-006, ADR-0005).
3. Today a session (ADR-0013) lets the session key sign the approval and the rejection of a change, the approval of a change of grade 1 under a plan, and the end record of its own session; nothing else (ADR-0013, point 3). The approval of states, the approval of a plan, a decision and every owner change keep the human key and the passphrase, and the gate refuses them from a session whatever the policy says (SR-047).
4. A session is opened in the terminal (`factory session open`) and lasts at most four hours and ten decisions (ADR-0013, points 1 and 2; `LONGEST_HOURS` in `session.py`).
5. ADR-0018 lets the browser start what the recording key can do, and keeps everything of the owner's authority in the terminal (its point 4).

## Decision

**(a) The session opens before the server starts.** `factory serve --session` opens a session in the owner's terminal exactly as `factory session open` does today: the passphrase is asked once, the grant is signed with the human key, the session key is created, the passphrase is not kept. Then the server starts. The server process holds neither the path of the human key nor the passphrase; it reaches signing only through the core, which signs with the session key.

**(b) The policy widens the scope.** Besides the approval and the rejection of a change, a session may sign: the approval of a task's states, the approval of a plan, a decision on a blocker, and the closing of the session. Each kind must be listed in the policy's `approves`. The policy also sets the projects, the plans, a maximum budget per plan, `max_hours` (up to 12) and `max_approvals`. A kind not listed is refused by the core and by the gate.

**(c) The browser can never open a session.** FR-174 is reworded accordingly: the session is opened only when the server starts, in the owner's terminal.

**(d) Every record signed in a session names the session.** The merge rule and the gate (`merge_rule.py`, `approval_gate.py`) accept a session-signed approval of states, of a plan, and a session-signed decision only under a valid grant and the policy. This changes shipped files and needs shipping under ADR-0008.

**(e) The end.** When the session ends (its time, its count, a close, or the server stops), the session key is deleted, and the page disables every action that needs signing and says why. The end stops the signing, not what was signed (RC-023, 29 Dec 2026): an approval written to the records branch before the end record still counts until the time of the grant, so that a close, a stop of the server or the last signature of the count before the merge loses nothing. To take such an approval back, the owner rejects the change with the human key.

## Open point: the approval of a draft (`approve task --from draft/…`)

Today the command writes an **owner commit** signed with the human key (`draft.py`, `owner_commit`), pushes it as `owner/draft-TASK-…`, merges it through the gate as an owner change, and then signs the approval of the states. Two ways are possible in a session; this record does not decide between them. The evidence:

| Question | Evidence |
| --- | --- |
| Can a session key sign the commit at all? | Yes, technically: `git commit-tree -S` with `gpg.format=ssh` signs with any SSH key, as `draft.py` does with the human key. |
| Does the gate accept such a commit as an owner change? | No. ADR-0009, point 2: every commit of an owner change must carry a good signature of **the owner's principal**, read from `.factory/allowed_signers` at the base, valid now; "another human principal on the list, the recording key and any key of an agent never authorise an owner change". `check_owner_change` in `merge_rule.py` builds a list of signers with the owner's keys only, in the namespace `git`. |
| Is the session key on that list? | No. The principal `<grant id>@role-session` is added only to the list for the **records branch**, one line per grant, in the namespace `git` (`records_branch.with_sessions`, ADR-0013, point 3). The default branch's `.factory/allowed_signers` never names it. |
| Does GitHub check the signature? | Not as a rule of the factory. The protection rule of `main` (github-and-ci.md, 7.1) requires a pull request and the checks `verify-trusted` and `approval-gate`; it does not require signed commits. GitHub would show the commit as unverified, because the session key is new per session and not registered with an account; nothing of the factory reads that mark. |
| Does a ruleset apply? | The ruleset `records` applies to `factory-records` only (7.2); none applies to `main`. |

So the two answers are:

1. **The session key signs the owner commit.** Needs a change of ADR-0009 point 2 (an accepted record): the owner change of a draft may also carry the signature of a session key whose grant lies on the records branch and whose policy lists the approval of states; `check_owner_change` and the shipped gate must then read the records branch, which they do not today.
2. **The factory merges the draft with the recording key after a session-signed approval.** The session signs an approval record of the draft on the records branch (a new kind, naming the draft's head); the factory makes the commit with the recording key, and the gate accepts it as a change of a new kind against that approval. Needs a new rule in the gate as well; ADR-0009 stays as it is, but a commit of the recording key would then change protected content (requirements, tasks, acceptance tests) under an approval, which today only an owner change may do.

Both change shipped files. Option 1 keeps the one kind of protected-content change and widens who may sign it; option 2 keeps the owner's signature for owner changes and adds a second path into protected content.

## Alternatives considered

| Alternative | Why not chosen |
| --- | --- |
| The terminal for every signature | the owner's main friction in stage B: a command and a passphrase for each approval and decision |
| A separate signer window that asks the passphrase per signature | friction remains; a new process to secure, which holds the human key unlocked while it asks |
| A hardware key or Windows Hello to open the session | later, after 15 Jan 2027. Not established that Win32-OpenSSH can create an `ed25519-sk` key with Windows Hello: reports name `ecdsa-sk`, non-resident, on Windows 11 as the working case, and `ed25519-sk` prompting for a USB key instead; to be tried on the owner's machine before it is proposed |

## Consequences and risk

- The owner signs once a day, when the server starts; the clicks of the day take effect at once.
- **While the server runs with a session, any local program that obtains the page token can make the core sign within the policy's limits.** This is the class of risk ADR-0013 accepted for the approval of a change, now for more kinds of operation: the approval of states, of a plan, a decision. It is bounded by the policy (kinds, projects, plans, budget per plan), by the time (at most twelve hours) and the count of the grant, and by the gate on GitHub, which checks everything again.
- A longer session (twelve hours, not four) widens the window of that risk threefold.
- FR-173, FR-174 and SR-047 must be reworded (RC-018, section 3.4); ADR-0013 keeps its wording and is added to by this record.
- The gate and the merge rule change; projects receive them only through a shipping under ADR-0008.

## Open

1. The approval of a draft (the section above).
2. The bound of hours: twelve, or the four of ADR-0013 with a renewal by the owner in the terminal.
3. Whether one session covers several projects (one grant per project at the start of the server, or one grant naming several).
