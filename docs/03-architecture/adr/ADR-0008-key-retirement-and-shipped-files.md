# ADR-0008: Keys Are Retired with a Time Limit, and Shipped Files Are Replaced by a Recorded Exception

Status: accepted, 27 Nov 2026. Changes [ADR-0006](ADR-0006-records-branch.md), decision point 3, and adds to [ADR-0005](ADR-0005-approvals-and-merge.md), decision point 7. Follows the [architecture principles](../principles.md). Specified in [github-and-ci.md](../spec/github-and-ci.md), sections 8.4 and 8.6.

## Requirements served

SR-024 (origin and integrity of a record can be verified), FR-022 and FR-033 (no merge without approval and passed evidence), FR-032 (merge exactly the verified and approved state), and the protection of the shipped files of a project (github-and-ci.md, section 6.2, "One rule, one implementation").

## Context

1. **Retiring a key.** The list of signers is read from the head of the default branch, and every commit of the records branch is verified against it on every read. Removing a key from the list makes every record it ever signed invalid, and with them the whole branch (finding of work package 03). A key must be able to leave the list without that.
2. **Backdated commits.** Git verifies a signature at the committer time of its commit, and that time is written by the signer. A commit signed with a retired key and dated back before its limit verified as good (work package 10).
3. **Time zones.** Git hands the committer time to `ssh-keygen` in the local time zone. The same commit and the same list gave different answers in different time zones (work package 10).
4. **Shipped files on a protected branch.** The core refuses work and merges while a shipped file of a project (the gate script, the workflows) differs from the version the factory ships. The protection rule of ADR-0005 lets nothing onto the default branch except through a pull request with a passed `verify-trusted`, and `verify-trusted` passes only for a task branch written by the factory. A newer version of the factory therefore cannot bring its shipped files into a project by itself (work package 10).

## Alternatives considered

| Alternative | Why not chosen |
| --- | --- |
| Remove a retired key and accept that its old records become invalid | Every record of the past would be lost with one key; for the recording key that is almost the whole branch |
| Keep retired keys in a second list that is only used for old commits | A second trust anchor with its own rules; `valid-before` of `ssh-keygen` does the same with the existing list (principles, rule 4) |
| Trust committer times as they are | A backdated commit with a retired key was accepted |
| Replace shipped files by a factory task now | The right end state, but it needs a task type, an adapter path and tests of its own; too large for stage A |
| Give the owner a permanent bypass of the protection rule | Removes the protection for everyone and for every change, not only for shipped files |

## Decision

1. **A key is never removed from the list of signers.** It is retired by the option `valid-before="<YYYYMMDDhhmmss>Z"` on its line. Records it signed up to that time stay valid; nothing it signs later counts. A time is whole and in UTC with `Z`; a line with another form makes the list invalid. `valid-after` is allowed in the same form.
2. **The committer times of the records branch only increase, and never lie in the future.** Every commit must have a committer time later than that of its parent, and not more than 10 minutes after the UTC time of the check. Both are checks of the records branch in addition to those of ADR-0006, point 3, made on every read of the whole history, in the core and in `approval-gate`. The core writes every record at least one second after its parent; if that time would lie more than one minute after the present, it waits instead of dating the record forward.
3. **Git runs in UTC** wherever the factory verifies or writes signatures.
4. **Setting the limit.** The owner sets `valid-before` to the committer time of the last record signed with that key that he accepts. A stolen human key is retired in the same way; approvals it signed before the limit stay valid, and the owner rejects any change he no longer stands by. The change to the list is a change of the default branch like any other (ADR-0005, point 7).
5. **Shipped files are replaced by a recorded exception, in stage A only.** The owner alone, on his own machine:
   1. takes the files from a merged commit of the factory repository and names that commit, and notes the head of the default branch before the exception;
   2. lifts "Do not allow bypassing the above settings" of the protection rule of the default branch, and nothing else;
   3. commits exactly the changed shipped files, signed with his human key, with a message that names the factory commit and the head before, and pushes;
   4. sets "Do not allow bypassing the above settings" again at once;
   5. checks with the core, naming the head before and the factory commit, that: the default branch is exactly one commit ahead of the head before; that commit is signed with a human key on the list; it changes only shipped files; every shipped file equals the version of the named factory commit; and the protection rule is complete again. Any other result is a failure: the core refuses work until it holds.

   The signed commit on the default branch and the output of the check of step 5 are the record of the exception; the owner keeps the output with the verification record of the work. The commit changes the frame state, so the next start needs a new approval of the states.
6. **In a later stage** the replacement of shipped files becomes a task of the factory of its own, verified and approved like any other change, judged by the gate that is already on the default branch. The exception of point 5 then ends.

## Reasons

- `valid-before` is a function of `ssh-keygen` and Git (principles, rule 4). With increasing committer times, a retired key can add nothing: a new commit would need a time later than the head and not later than the limit.
- The 56 commits of the records branch of the integration repository each have a later committer time than their parent, so the new check does not invalidate an existing branch (work package 10).
- The exception of point 5 is narrow: one setting, for minutes, by the owner, for files whose content is fixed by a merged commit of the factory and checked by the core afterwards. The owner is the administrator of the project anyway (ADR-0006, remaining risks).

## Remaining risks

- **The retirement assumes an authenticated history that cannot be rewritten.** Increasing times prevent a retired key from appending to the branch; they do not establish when an earlier commit was really made, because the signer writes its time. If the branch could be replaced by another signed history, the time rule would not help. The protection against that is ADR-0006: the ruleset without force push and deletion (point 2) and the last checked head (point 4), with the remaining risk of a rollback by an administrator stated there.
- While the bypass is allowed, the owner's account could push anything to the default branch. The check of point 5.5 shows afterwards that exactly one commit was added and what it changed; it does not prevent a push in that window. The window is minutes, by the owner himself.
- The bound of point 2 depends on the clock of the machine or runner that checks. A clock that is far wrong refuses honest records or accepts a commit up to the tolerance plus its error.
- The checks of point 2 are new. Any other writer of the records branch that dates a commit at or before its parent breaks the branch; the core is the only writer, and it was changed to write later times.

## Accepted by

Mazen Khamis, 27 Nov 2026