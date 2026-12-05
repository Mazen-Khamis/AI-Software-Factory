# ADR-0013: A Session Key of Its Own Signs the Approvals of a Session, under a Signed Policy and a Signed Grant

Status: proposed, 5 Dec 2026. Draft of a coding agent from the decisions of the human on [RC-005](../../02-requirements/change-requests/RC-005-session-key-draft.md), Draft 2, section 7; not accepted and not in force. Adds to [ADR-0005](ADR-0005-approvals-and-merge.md), decision points 1, 2 and 4, and to [ADR-0006](ADR-0006-records-branch.md), decision point 6, and changes the wording of neither. Belongs to the change record RC-005, which is not approved. Follows the [architecture principles](../principles.md). To be specified in [record-formats.md](../spec/record-formats.md), [github-and-ci.md](../spec/github-and-ci.md), section 6.2, and [command-line.md](../spec/command-line.md).

## Requirements served

FR-022, FR-023 and FR-033 (no merge without the approval of an authorised human and passed evidence), FR-031 (an approval holds for exactly one state), SR-005 (approvers per project), SR-006 (the means of approval is out of reach of every automatic step), SR-024 (origin and integrity of a record can be verified); and the rows proposed with RC-005: FR-171 (the policy), FR-172 (the session), FR-173 (an approval in a session), SR-047 (what the gate requires of such an approval).

## Context

1. Every approval is signed with the human key and needs the passphrase (ADR-0005, point 2). The human decided on 5 Dec 2026 (RC-005, O-1, variant B) that a session key of its own signs the approvals of a session, and that the human key is never unlocked: not held by a key agent, not kept decrypted. ADR-0005 therefore keeps its wording.
2. The threat model of RC-005, section 2: whatever can sign without a passphrase can be used by every program of the human's Windows user while a session is open. The limit of the harm must therefore lie on GitHub, in `approval-gate`, and not in the machine of the human.
3. The findings on OpenSSH for Windows (RC-005, section 3): a key agent has no reliable lifetime of a key. The end of a session must not depend on an agent.
4. The coding agent runs under a Windows user of its own since 5 Dec 2026 (D-5 of RC-003); the session key is a file of the human's user, which that user cannot read.

## Alternatives considered

| Alternative | Why not chosen |
| --- | --- |
| The human key in a key agent for the session (variant A) | the key that signs the frame, the policy and the list of signers would be usable without a passphrase; nobody could check "this always needs the passphrase"; no reliable end on Windows; ADR-0005 would have to change |
| A hardware key with a touch per signature (variant C) | not available on the machine; may replace this decision later without a change to the policy or the gate |
| One session key kept for ever, unlocked per session | the same key would sign in every session; a grant per session with a fresh key makes every session a record of its own and ends with the deletion of a file |
| The end of a session only by its time | a session that is no longer needed would stay usable for hours; a signed end record lets the human end it at once |
| The policy in the records branch | the records branch is written by the factory without a human; the policy is protected content like the frame and changes only through an owner change (ADR-0009) |

## Decision (proposed)

1. **The policy.** A file `.factory/policy.yaml` on the default branch of the project, schema `factory/policy/1`, next to a detached signature `.factory/policy.yaml.sig` made by the human with the human key in the signature namespace `factory-policy`: `ssh-keygen -Y sign -f <human key> -n factory-policy .factory/policy.yaml`. Both reach the default branch only through an owner change (ADR-0009). The policy says what a session may approve: `session.approves`, in stage A.1 only `[change]`; `session.tasks`, `all` or a list of task identifiers; `session.max_hours`, at most 4; `session.max_approvals`, at most 10. The hash of the policy is `sha256:` and the SHA-256 of the bytes of `.factory/policy.yaml` at the head of the default branch. A policy whose signature does not verify, in that namespace, against a key of a human approver on `.factory/allowed_signers` of the same commit, is no policy: a session cannot be opened under it, and no approval given under it counts. The line of the human key on that list must allow the namespace: no `namespaces` option, or one that names `factory-policy`.
2. **The session key and the grant.** `factory session open` asks the passphrase once, makes a new ed25519 key pair without passphrase in the state folder of the factory in the home folder of the human (`<state folder>/session/key` and `key.pub`), and writes a grant record on the records branch, signed with the human key: `sessions/SES-<time>-<6 hex>.yaml`, schema `factory/grant/1`, with the public session key, the hash of the policy, `valid_until` (at most four hours after `created`, and not more than the policy allows) and `max_approvals` (at most 10, and not more than the policy allows). The principal of the session key is `<grant id>@role-session`. The key is never in a repository, a record, a log or an output; the records hold its public half only.
3. **Who may sign what.** A commit of the records branch may be signed by a session key only if a grant that names that public key lies earlier on the branch; the list of signers for the commits after a grant is the list of the default branch plus one line per grant, `<grant id>@role-session namespaces="git" <key type> <public key>`. A session key signs two kinds of record and nothing else: the approval of a change (`approvals/changes/<commit>/APR-….yaml`, with `by: <grant id>@role-session` and the fields `session` and `policy`) and the end record of its own session. The approval of states, a rejection, a decision, a grant, the frame, the policy, the list of signers and every owner change keep the human key and the passphrase; a commit of another kind signed by a session key makes the records invalid, as any commit with a wrong signer does (ADR-0006, point 3). The option `namespaces="git"` means that a session key can sign no file in the namespace `factory-policy`.
4. **How the gate decides** for an approval signed by a session key, in addition to the rule for a merge of record-formats.md, section 6, which stays as it is (passed evidence, attested, for exactly the head, no rejection):
   1. the grant the approval names is on the branch before it, signed by a human approver, and names the key that signed the approval;
   2. the approval names the hash of the policy the grant names, and that hash is the hash of `.factory/policy.yaml` at the head of the default branch, whose signature verifies as in point 1;
   3. the policy allows the kind `change` and the task of the approval; the grant does not exceed the policy or the bounds of four hours and ten approvals;
   4. the committer time of the approval is not after `valid_until`, and the time of the check is before `valid_until`; no end record of the session exists;
   5. the approval is, counted along the branch, at most the `max_approvals`-th approval of its session.
   Any approval of a session that fails one of these is refused with the reason, and only that approval; the branch stays valid. The time of the check is the clock of the runner, as in ADR-0008, point 2.
5. **The end.** `factory session close` writes an end record, `sessions/ends/END-<time>-<6 hex>.yaml`, schema `factory/session-end/1`, signed with the session key, and deletes the key files; the record names the session and how many approvals it gave. After `valid_until` the end record cannot be written any more, and the command deletes the key and says that the session ended by its time. `factory session status` says whether a session is open, until when and how many approvals are left, and nothing of the key. A session that ends by a crash ends by its time.
6. **The command line only.** `factory approve change RUN-…` signs with the session key, without a passphrase, while the key file exists and the core finds the grant valid (time, count), the policy valid at the head of the default branch and with the hash of the grant, and passed evidence for exactly the head commit; it refuses otherwise and signs with nothing. Without a session key file the command works as before, with the human key. The command center stays read-only (FR-164); a click in it is a later change request (O-6).
7. **Not for the factory's own repository** in stage A.1 (O-9): the repository of the factory has no records branch, no gate and no policy.

## Reasons

- The human key is never unlocked, so ADR-0005 keeps its wording and "this always needs the passphrase" can be checked by anyone: a signature of a session key is told apart from one of the human key by its principal.
- A session is a record on the records branch, so its grant, its approvals and its end are verified like every other record, without the platform (SR-024), and the trust chain is one key signature long: human key, grant, session key.
- The end of a session depends on no key agent: the time stands in a signed grant, and the gate reads its own clock.
- Only functions of Git and `ssh-keygen` are used: a list of signers with `namespaces`, a detached signature in a namespace of its own, signed commits (principles, rule 4).

## Remaining risks

- **While a session is open, every program of the human's user can sign an approval** with the session key file, and can push the records branch with the login of `gh`. What limits it: the policy, the count, the time, and that no approval counts without passed evidence for exactly the head of an open pull request. A program of the user can therefore approve what the human would also have been shown with passed evidence, up to ten times in four hours; it cannot approve states, a frame or a policy.
- **The session key is a file without a passphrase** in the home folder of the human. Its rights are those of the user; a second Windows user does not read it (guide of the Windows user, step 2). A copy of the file is as usable as the file until `valid_until`.
- **A session approval on a records branch is refused as a whole by a gate that does not know sessions**: its signer is on no list, so `approval-gate` reads the branch as invalid and refuses every merge of the project. The shipped gate must be replaced (ADR-0008, point 5) before the first session of a project; `factory session open` refuses while the gate of the project does not name the role of a session.
- **The clock of the runner** decides whether a grant is still valid at the check; a clock far wrong accepts or refuses wrongly (ADR-0008, same risk).
- **Nothing in this decision needs the command center**, and nothing of it is tested with a person: the tests use throwaway keys in temporary folders.

## Accepted by

Open
