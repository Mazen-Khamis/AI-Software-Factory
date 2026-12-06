# RC-005 Live for the First Time: the Session of 6 Dec 2026 in trusscalc

6 Dec 2026, written by the coding agent (Claude Code) on the branch `wp/a1-cleanup`, from a brief of the owner. Read from a clone of `trusscalc` in a temporary folder, without a login and without a key: the records branch `factory-records`, the default branch `main` and their commits. Nothing was run against GitHub beyond the clone; the check runs of the pull request were not read.

## 1. What was run

All times UTC, from the `created` field of each record and the committer time of each commit. The owner is `owner@role-human`; the session is `SES-20261206T214300Z-e5b023`, its principal `SES-20261206T214300Z-e5b023@role-session`.

| Time | What | Where | Signed by |
| --- | --- | --- | --- |
| 20:31:47 | the human key whose passphrase was lost is retired (`valid-before`), a new one added | `main`, commit `cf4e432` (recorded exception, protection lifted for one push) | the new human key |
| 20:34:00 | the gate of the factory at `29b06c8` shipped: it knows sessions | `main`, commit `7ff71eb` | the human key |
| 21:27:04 | the policy `.factory/policy.yaml` added, signed in the namespace `factory-policy`: `approves: [change]`, `tasks: all`, `max_hours: 4`, `max_approvals: 10` | `main`, commit `5d51b20` | the human key |
| 21:33:36, merged 21:35:26 | REQ-0003, TASK-0004 and its acceptance tests | `main`, pull request 7 | the human key |
| 21:36:31 | approval of the states of TASK-0004, `APR-20261206T213631Z-99f03f` | records | the human key, with the passphrase |
| 21:37:17 to 21:38:29 | work order `WO-20261206T213717Z-b4f704`, run `RUN-20261206T213717Z-6b8a9b` (Claude Code 2.1.330, `claude-sonnet-5-5`, 37 seconds), change commit `c63186e` | records; the branch of the run | the recording key; the agent |
| 21:39:29 | evidence `EV-20261206T213929Z-9c8c9e`: `result: passed`, `attestation.verified: true`, run 47705168045 of `verify-trusted.yml` at the base `dcd5d62` | records | the recording key |
| 21:42:58 | **grant** of the session | records, `sessions/SES-20261206T214300Z-e5b023.yaml` | the human key, with the passphrase, once |
| 21:49:15 | **approval** of the change `c63186e` of TASK-0004, `APR-20261206T214915Z-2d316a` | records, `approvals/changes/c63186e…/` | the session key, no passphrase |
| 21:51:02 | the change merged, commit `5bef5b4`, pull request 8 | `main` | GitHub (the merge of the core) |
| 21:51:47 | **end** of the session, `END-20261206T215147Z-0b843e` | records, `sessions/ends/` | the session key |

The owner's brief says `approval-gate` passed for the merge. The clone shows the merge commit on `main` with the approval before it; the check run itself was not read (no GitHub login in this session).

## 2. The chain of records

**Grant** (`factory/grant/1`), `by: owner@role-human`, commit `03617ed` at 21:43:07.

| Field | Value | What it proves |
| --- | --- | --- |
| `session_key` | the public ed25519 key of the session | which key may sign for this session: the gate and the core accept the session principal only with this key, from the commit after the grant on (ADR-0013, point 3) |
| `policy` | `sha256:8f9cc964…` | under which policy the session runs: the hash of `.factory/policy.yaml` at the head of `main` at that time; an approval that names another hash does not count |
| `valid_until` | `2026-12-07T01:42:58Z` | four hours after `created`: the hours of the policy, which are also the most ADR-0013 allows |
| `max_approvals` | 10 | the count of the policy, which is also the most allowed; approvals and rejections count alike |
| the signature | of the human key, at committer time 21:43:07 | the owner opened the session with the passphrase, once (FR-172) |

**Approval of a change** (`factory/approval/1`), `by: SES-20261206T214300Z-e5b023@role-session`, commit `757dbf8` at 21:49:20.

| Field | Value | What it proves |
| --- | --- | --- |
| `covers[0]` | `kind: change`, `ref: TASK-0004`, `commit: c63186e…`, `evidence: EV-20261206T213929Z-9c8c9e` | exactly one change of one commit is approved, with the passed evidence for that commit; a session approves nothing else (states, decisions, grants and owner changes are refused with a session key) |
| `session` | the grant | which grant the gate checks: before this record on the branch, signed by a human approver, not ended, within its time |
| `policy` | `sha256:8f9cc964…` | the same hash as the grant and as the policy at the head of `main` when the merge was checked; the clause `approves: [change]`, `tasks: all` covers TASK-0004 |
| the signature | of the session key, at committer time 21:49:20 | the core signed without a passphrase, after its checks (FR-173); the gate verified the same signature against the session key of the grant (SR-047) |

**End** (`factory/session-end/1`), `by` the session principal, commit `ba63bb4` at 21:51:53.

| Field | Value | What it proves |
| --- | --- | --- |
| `session` | the grant | which session ended |
| `approvals` | 1 | how many decisions the session gave: the one approval above, counted by the core when it wrote the record |
| the signature | of the session key | the end was written by the same key, before `valid_until`; after it no end record is written and the session has ended by its time |

What the chain proves together: one passphrase (the grant) carried one approval that the gate accepted and that led to a merge, and the session was closed with its count on record. The records branch holds the three records in order, each signed, each naming the one before it.

## 3. Why the session ended at 21:51

From the code of the factory at `origin/main` (`d87c8c3`):

1. **Only one path writes an end record**: the subcommand `factory session close`, the function `session_close` in `src/factory/cli/commands.py`. It needs a person at a terminal (`_person_present("session")`: the guard of the checkout and a terminal on standard input), finds the open session by the key file in the state folder and the grant on the records branch, asks `OpenSession.over(records, now)` whether the session has ended already, and if not writes `END-…` with the session key (`session_module.end_record`), with `approvals` set to the count of the decisions of the session. Then it deletes the key file in every case. Nothing else writes one: the local server offers `GET /v0/session` only, `factory merge` and `factory approve change` do not close a session, and the count ends nothing (`over` says so: a session ends by its time or by its end record).
2. **Neither time nor count had run out.** `valid_until` was 01:42:58 of the next day; the session had given one of ten decisions. `factory session status` proposes `session close` as the next step only once a session has ended; after the merge the inbox had nothing left to propose.
3. **So the trigger was the owner**, who typed `factory session close` at 21:51:47, 45 seconds after the merge, as O-7 of RC-005 foresaw: a session ends by its time or by a command. The record is `by` the session principal because the session key signs the end (ADR-0013, point 3), not because the session ended itself.

What the code does not say: why the owner closed at that moment. The records hold the mechanism, not the motive; the motive is the owner's to state. Nothing in the records suggests a refusal or an error before the close.

## 4. What is not yet proven

- **A rejection in a session** (O-8 as corrected on 6 Dec 2026): no `REJ-…` record exists in trusscalc. Tested with throwaway keys only.
- **A session that ends by its time**, and **one that has given all its decisions**: not reached live; the grant allowed four hours and ten decisions, one was used.
- **The gate refusing a bad session approval** (a wrong policy hash, a grant after the approval, a session principal on a state approval): tested in `tests/unit/test_merge_rule_sessions.py` with throwaway keys, not live. Live, the gate accepted one good approval; that it refuses a bad one is proven by the tests of the applied patch only.
- **Whether the approval came from the click in the command center or from the command line**: the record does not say; both call the same core (`factory approve change RUN --session`). The chain proves the record, not the control.
- **That `approval-gate` passed**: taken from the brief; the check run was not read in this session.
- **The whole flow after the re-keying of the owner**: the policy was signed with the new key (commit `5d51b20` after `cf4e432`), so it verifies; a policy signed with the retired key would not (report `2026-12-06-owner-key-rotation`). Not a session matter, but the first live use of a retired line in `allowed_signers`.

## 5. Open for the owner

None that blocks. The report names what the records show; the motive of the close (section 3) and the check run of pull request 8 (section 1) are the owner's to confirm.
