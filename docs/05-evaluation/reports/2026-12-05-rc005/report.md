# A Session Key of Its Own (RC-005): Report

5 and 6 Dec 2026, written by the coding agent (Claude Code). Branch `wp/rc005-session`, made from `origin/main` at `0f9add0`, four commits (WP-0 to WP-3 and this handover). Not pushed: the handover is a bundle (section "Handover"). The human was asleep; every decision below was taken by the agent and is open.

Applied: the owner applied [gate.patch](gate.patch) on 6 Dec 2026 in the commit `16d742c` (branch `wp/gate-sessions`), after ADR-0013 was accepted; the tests of the patch became tests of the rule in the repository, `tests/unit/test_merge_rule_sessions.py` (report [2026-12-06-gate-applied](../2026-12-06-gate-applied/report.md)).

## What the human should read first

1. **Nothing accepted, protected or shipped was changed.** RC-005 and ADR-0013 are proposed; the new and reworded requirement rows name RC-005 and are not in force; `approvals.md`, `verification.md`, every accepted decision record, the workflows, the gate script and the rule module `src/factory/merge_rule.py` are untouched. The change the gate needs lies as a patch under [gate.patch](gate.patch) with the notes of section "WP-3" and the tests of `tests/unit/test_gate_patch.py`, which apply it to a temporary copy.
2. **The core and the command line do sessions now, but no project can use them yet.** `factory session open` refuses while the gate of the project does not name the role of a session: an unpatched gate would read a commit signed with a session key as one without a good signature and call the whole records branch invalid. The order for the human is in section "What the human must change, and in which order".
3. **A session approves changes only, within four hours and ten approvals, under a policy the human signed as a file**, and the records say so: the approval carries `session` and `policy`, the grant names the public session key, and the end record closes the session. Everything else, including the grant itself and every approval of states, still needs the human key and the passphrase.
4. **Three places the human should look at closely**: `with_sessions` in `records_branch.py` (a grant adds a signer line; nothing on the list of signers may name a session), `_session_problems` in the patch (the five conditions of ADR-0013, point 4), and the two `ssh-keygen -Y verify` calls on the policy, one in `session.py`, one in the patch, which both accept any human approver of the frame whose signer line allows the namespace `factory-policy` (one sentence added to the draft ADR-0013 for this).
5. **The command center is not extended** (O-6: later). Its contract keeps the seven kinds of records; the CLI schemas know the two new kinds for events only.

## What was built

| Package | State | Commit |
| --- | --- | --- |
| WP-0: `factory doctor` warns, does not fail, for a set `ANTHROPIC_API_KEY` and keys in an ssh-agent; two rules in the skill `factory-work-package` | done | `22e6d3d` |
| WP-1: RC-005 draft 2 with the decisions O-1 to O-11, the row in `changes.md`, the proposed rows SR-006, FR-162, FR-164, IR-021, FR-171, FR-172, FR-173, SR-047, the draft ADR-0013 | done | `d9ec18f` |
| WP-2: policy, grant, session key, `factory session open|status|close`, `factory approve change` in a session, the records branch and the schemas | done | `01502bc` |
| WP-3: the patch of the gate, its tests, the note in ADR-0013 | done, patch prepared and not applied | this commit |

How to try it, in a container of the agent's own, nothing against GitHub:

```
python -m pytest -q tests/unit/test_session.py tests/unit/test_gate_patch.py
```

### WP-2: the core and the command line

| File | Change |
| --- | --- |
| `src/factory/session.py` | new: the policy (`read_policy` reads `.factory/policy.yaml` and `.factory/policy.yaml.sig` at a commit of the default branch, checks the form against the schema `factory/policy/1`, verifies the signature in the namespace `factory-policy` against every human approver of the frame, `policy_hash` is `sha256:` and the hash of the bytes); the key file `<state folder>/session/key` (`make_key`, `delete_key`, never printed); `OpenSession` with `problems(records, now, policy, task)`: ended, past `valid_until`, count used up, other policy, task not allowed; `grant_record`, `end_record`; `gate_knows_sessions` |
| `src/factory/records_branch.py` | the role `session`; `ROLES_OF_KIND` (an approval by human or session; a grant by a human; an end by its session); the paths `sessions/SES-….yaml`, `sessions/ends/END-….yaml`; `with_sessions`: after each grant one signer line `<grant id>@role-session namespaces="git" <key>`; a session key may sign the approval of a change that names its own grant, and its end record, nothing else |
| `src/factory/merge.py` | `approve_change(…, session=, default_head=)`: with a session the core checks policy, grant, time, count, end and then signs with the session key; the record names `session` and `policy` |
| `src/factory/cli/commands.py`, `app.py` | `session open` (human key, once; makes the key pair, writes the grant, pushes), `session status` (reads only: open, until when, approvals left), `session close` (end record with the session key, key deleted, also a stray key without grant); `approve change` signs with the session key while a session is open, else with the human key as before |
| `src/factory/local_cache.py` | `remove`: deletes a file under the lock of the state folder, tried again on `PermissionError` (Windows) |
| `tools/make_schemas.py`, `schemas/` | `factory/grant/1`, `factory/session-end/1`, `factory/policy/1`; the approval allows `by` of a session with `session` and `policy` |
| `tools/make_cli_schemas.py`, `schemas/cli/` | the three session commands; events of the kinds `grant` and `session-end` |
| `docs/03-architecture/spec/record-formats.md`, `command-line.md`, `docs/04-engineering-process/rights-and-credentials.md` | the four records, the three commands, the session key as a credential (not reviewed, they describe a proposed change) |
| `tests/unit/test_session.py` (20 tests), `tests/unit/test_records_branch.py`, `test_records.py`, `test_cli.py`, `test_local_cache.py`, fixtures under `tests/fixtures/records/` | see "Checks" |

### WP-3: the patch of the gate

[gate.patch](gate.patch) changes two files: `src/factory/merge_rule.py` and its verbatim copy `src/factory/project_files/.factory/gate/approval_gate.py` (regenerated with `tools/make_gate_script.py`; the test checks that the copy is the header plus the patched module). It applies to the head of this branch with `git apply` and uses the standard library and PyYAML only. Its hunks, in the order of the file:

| Hunk (line of the module) | What it does | Why |
| --- | --- | --- |
| docstring, line 31 | one paragraph "Sessions" | the rule says what it checks |
| imports, line 67 | `import hashlib` | the hash of the policy |
| constants, lines 67 to 90 | `ROLE_SESSION`, `@role-session`; `ROLE_OF_KIND` becomes `ROLES_OF_KIND` (a tuple of roles per kind; an approval by human or session, a grant by a human, an end by a session); `POLICY_PATH`, `POLICY_SIGNATURE_PATH`, `POLICY_NAMESPACE`, `LONGEST_SESSION_HOURS, MOST_SESSION_APPROVALS = 4, 10`, `_TASK` | ADR-0013, points 1 and 3; the bounds hold whatever the policy says |
| `_PATHS`, line 82 | `sessions/(SES-…).yaml` is a grant, `sessions/ends/(END-…).yaml` an end | the two new records |
| `Entry`, line 110 | the field `time` (committer time of the commit) | the time of an approval is compared with `valid_until` (4.4) |
| `role_of`, `session_signer_line`, line 174 | the message names three roles; the signer line a grant adds | as `with_sessions` of the core |
| `parse_signers`, line 200 | a line whose principal ends with `@role-session` is refused | a session key is granted on the records branch, never listed (ADR-0013, point 3) |
| `read_records`, line 239 | works on a copy of the list of signers in a temporary folder and appends one line after each grant; passes the committer time | from the commit after the grant on, the session key is a permitted signer |
| `_check_commit`, `_session_problem`, line 321 | role in `ROLES_OF_KIND[kind]`; `by` equals the principal for human and session; a session key signs the approval of a change that names its own grant and its end record only, else the branch is invalid | the "never" cases 3 and 4 of RC-005, section 5 |
| `check_merge`, lines 434 to 492 | the parameter `now` (default: the clock); `_trusted_records` returns the approvers too; `_session_problems` runs before `_approval_problems` for each approval | the time of the check is the one input the rule cannot read from Git |
| `_session_problems`, `_time_of`, `_policy`, line 511 | 4.1 by construction (the signer exists only through its grant); 4.2 and 4.3: the signed policy of the default branch, its hash equals the one of the grant and the approval, it allows `change` and the task, the grant stays within the policy and the bounds; 4.4: the approval was committed before `valid_until`, `now` is before `valid_until`, no end record; 4.5: the approval's number among those of its session is within `max_approvals`. `_policy` checks the form by hand (the gate has no schema file) and verifies with `ssh-keygen -Y verify` for each human approver | ADR-0013, point 4; a failing approval of a session fails alone, the branch stays valid |

The same hunks once more for the copy, under its header.

`tests/unit/test_gate_patch.py` (18 tests) copies the two files to a temporary folder, applies the patch there, loads the patched rule and the patched gate script, and asks both the same question each time (they must answer alike). What they prove, with throwaway keys and a project whose default branch holds a signed policy:

- the patch applies; the copy is the header plus the module; the imports are the standard library and `yaml`; the repository itself is unchanged (SR-047);
- a line of the list of signers that names a session is refused;
- an approval with the human key passes as before (FR-033);
- an approval of a session counts with a grant inside the policy, before `valid_until`, within the count and with passed evidence (FR-173); a second one counts too;
- nine ways it is refused alone, the branch staying valid: no grant, another policy, a task the policy does not allow, a grant longer than four hours, a grant for more than ten approvals, a check after `valid_until` (the same records pass in time), an approval committed after `valid_until`, an end record, the second approval of a grant for one;
- a policy that is unsigned, signed by a guest, changed after the signature, or beyond the bounds, is no policy (FR-171);
- the five "never" cases of RC-005, section 5: no passed evidence for the head (failed or missing); an owner change signed with the session key is no owner change (SR-006); an approval of states, a rejection, a decision or a grant signed with a session key makes the records invalid (FR-030, FR-034, FR-066); one approval covers one change (FR-031).

## What the human must change, and in which order

The rule module and the gate script are protected content; the agent prepared the change and did not make it (AGENTS.md, rule 9 of the brief). In this order:

1. **Review RC-005 draft 2 and the draft ADR-0013**, then decide them (a human alone sets "accepted"). Nothing of WP-2 or WP-3 takes effect without the gate; nothing of the gate is needed if the decision is no.
2. **Apply the patch in the factory repository**, on a branch of its own after this one is merged: `git apply docs/05-evaluation/reports/2026-12-05-rc005/gate.patch`, then `python tools/make_gate_script.py --check` (ok) and `python -m pytest tests/unit/test_merge_rule.py tests/unit/test_gate_patch.py tests/unit/test_owner_change.py`. The test of the patch then fails at its last assertion (the repository is no longer unchanged) and should be turned into tests of the module, or deleted, in that pull request.
3. **Ship the gate to each project** by the recorded exception of ADR-0008, point 5 (`factory shipped --before <head> --factory <commit>`, section 8.6 of `github-and-ci.md`): the one signed commit on the default branch of the project with the new `.factory/gate/approval_gate.py`.
4. **Add the policy to the project**: `.factory/policy.yaml` of the form `factory/policy/1` (`schemas/factory-policy-1.schema.json`) and its signature, made on the human's own machine with `ssh-keygen -Y sign -f <human key> -n factory-policy .factory/policy.yaml`, committed to the default branch as an owner change (the two files are not shipped files and not protected content; the signer line of the human key must allow the namespace). The states change; a new approval of the states follows.
5. **Then `factory session open`** in the project, with the passphrase once. `factory session status` shows the time and the count; `factory approve change <run>` signs without the passphrase; `factory session close` ends it and deletes the key. Without a close, the session ends at `valid_until` and the key file stays until the next `session open` or `session close` deletes it.

## Decisions

- **The gate on the project must know sessions before a session can be opened.** `session open` reads the shipped gate at the head of the default branch and refuses if the text `@role-session` is not in it. Otherwise a session key could write a commit the gate reads as unsigned and so make the whole branch invalid for every merge. The marker is a text, not a version, because the gate has none; it is the word the patch adds.
- **A grant adds a signer line; the list of signers never holds one.** The core and the patch derive `<grant id>@role-session namespaces="git" <key>` from the grant record while reading the branch, so a session key is a signer from the commit after the grant on, and only for that reading. A line of the list that names a session is refused (both in the core and in the patch), so no one can grant a session by editing the list.
- **The policy is verified against every human approver of the frame**, not against one named signer: the policy does not say who signed it, and the frame says who may. The grant and the approval name the policy by its hash, so a changed policy ends every session opened under the old one (`problems` in `session.py`, 4.3 in the patch).
- **The bounds of four hours and ten approvals are constants in the core and in the gate**, and `min(policy, bound)` holds. A policy that asks for more does not fit its schema and is no policy.
- **An approval of a session fails alone; a record a session key may not sign makes the branch invalid.** The first is a condition of the rule (section 6.2, step 7, extended); the second is forgery of the kind the rule already treats as a broken branch. RC-005, section 5, cases 3 and 4, ask for refusal; the invalid branch refuses more than the one merge, which is what a forged record on the branch deserves.
- **`approve change` picks the key by the state of the session**: with an open session the session key, without one the human key with the passphrase, as before. There is no flag. A key file without a grant on the records branch is refused with the advice to run `session close`, which deletes it.
- **`session status` and `session close` ask for a terminal, `session status` keeps the checks of a reading command.** `session close` writes a record and runs under the rules of a writing command, but asks for no passphrase: the end record is signed with the session key.
- **The time of the check is a parameter of the rule** (`now`), filled from the clock by default, so the tests of the patch can look at a session from after its end without waiting.
- **The command center is not extended.** Its contract (`overview.schema.json`) names the seven kinds with `additionalProperties: false`; `activity.RECORD_KINDS` stays at seven, so the sums of the overview do not count grants and ends. The events of the CLI know the two kinds. O-6 puts the click in the command center later; the contract changes then.
- **The requirement markers of the tests of the patch name the proposed rows** (FR-171, FR-172, FR-173, SR-047) and, for the "never" cases, the accepted rows they keep whole (FR-030, FR-031, FR-033, FR-034, FR-066, SR-006).
- **WP-0, `factory doctor`**: the two lines are warnings (outcome ok, text "warning") and no longer fail the command; the tests say so.

## What is uncertain or not done

- The patch is not applied; the gate on `main` and on every project still refuses a session-signed commit. Step 2 of the order above is a pull request of its own.
- No session was opened against GitHub or with a key of a person; every test uses throwaway keys in temporary folders. `tests/unit/test_session.py` runs `ssh-keygen` for real; the tests of the patch too.
- `session open` stores the private session key unencrypted in the state folder of the project, as O-5 says, and relies on the Windows user and the file system for its protection. Four hours is the longest it lives.
- The command center shows nothing of a session (O-6).
- The reading of the policy in the core (`session.read_policy`) uses the schema `factory/policy/1`; the patch checks the same form by hand, because the gate carries no schema file. The two must be kept in step; the test `test_a_policy_without_a_valid_signature…` covers the four cases both refuse.
- The documents that describe sessions (`record-formats.md`, `command-line.md`, `rights-and-credentials.md`) describe a proposed change and are not reviewed.
- Not checked by a human. Not run on the human's machine.

## Checks

Whole suite in a container of the agent's own (image from `.devcontainer/Dockerfile`, user `vscode`, the tree piped in with `tar`, as under this user Docker cannot mount the clone):

| Check | Output |
| --- | --- |
| `python -m pytest`, after WP-0, first run | 1 failed (the test of rule 9 of `AGENTS.md` expected the old folder name of the agent's clone), 1429 passed, 15 skipped, 42 deselected |
| `python -m pytest`, after WP-0, on the tree that was committed | 1429 passed, 15 skipped, 42 deselected in 10:51, exit 0 |
| `python -m pytest`, after WP-2, first run | 1 failed (the list of the reading subcommands in `test_local_cache.py` did not know `session status`), 1460 passed, 15 skipped, 42 deselected in 11:56 |
| `python -m pytest`, after WP-2 and WP-3, on the tree that was committed | 1482 passed, 15 skipped, 42 deselected in 11:58, exit 0 |
| `python -m pytest tests/unit/test_session.py tests/unit/test_gate_patch.py` | 38 passed |
| `actionlint .github/workflows/*.yml` and the shipped workflows | exit 0, no finding |
| `python tools/check_protected_files.py origin/main HEAD` | `protected-files: no finding.`, exit 0 |
| `python tools/make_gate_script.py --check` | `ok`, exit 0 |
| `python tools/check_packages.py` (in the container) | `ok`, exit 0 |
| `git apply --check docs/05-evaluation/reports/2026-12-05-rc005/gate.patch` at the head of this branch | applies |
| the delete pass | read twice; after the first read `session.py` lost a local import and two duplicate reads of the records, `records_branch.py` gained the two walrus checks, the policy-signing helper of the tests moved into `tests/helpers/records_project.py` |

## Diff size

Against `origin/main`: 51 files, 3013 lines added and 155 removed. Of the code about 570 lines added (246 of them the new `session.py`), of the tests about 480 lines in WP-2 and 330 in `test_gate_patch.py`, of the schemas 580 generated lines, and the patch of 698 lines, which counts the same change twice (module and copy). Over 400 lines because the brief asked for four packages on one branch; each is one commit and reviewable alone.

## Handover

Created in this session:

```
git bundle create C:\factory-handover\wp-rc005-session.bundle origin/main..wp/rc005-session
```

The human runs, in the own clone:

```
git fetch C:\factory-handover\wp-rc005-session.bundle wp/rc005-session:wp/rc005-session
git push -u origin wp/rc005-session
```

Then the pull request from `wp/rc005-session` to `main`, with this report as its description.
