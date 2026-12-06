# The Click in the Command Center (RC-005, second step): Report

6 Dec 2026, written by the coding agent (Claude Code). Branch `wp/rc005-click`, made from `wp/rc005-session` at `c287acb` (last night's branch, not merged), four commits (WP-1 to WP-4). Not pushed: the handover is a bundle (section "Handover"). The human was away for WP-1 to WP-3; every decision below was taken by the agent and is open. WP-4 follows the correction of O-8 by the human on 6 Dec 2026.

## What the human should read first

1. **Reject works in a session (WP-4), by your correction of O-8 of 6 Dec 2026**: within an open session a rejection is signed with the session key, like an approval, under the same checks (grant valid, not ended, within the count, policy of the default branch unchanged, task allowed), without the evidence, and it counts toward the same limit. Without a session the core refuses `--session` and names `factory reject RUN --reason "<why>"` for the terminal, with the human key and the passphrase. The reason is the plain text you type, at most 500 characters, a field of the record and nothing else; the dialog shows it before it is signed. The gate patch counts such a rejection like one of the human key, only with a valid grant, inside the policy, committed before `valid_until` and before any end record; once given it stands, also after the session. RC-005 Draft 2 (section 5, 6, 7, 8), the draft ADR-0013 (points 3, 4, 6, the risks), SR-006 (proposed wording), FR-173, FR-174, IR-028, SR-047 and `record-formats.md` say so now; the three WP-1 to WP-3 texts that said "a rejection needs the human key" are gone.
2. **`--session` drops the terminal check.** `factory approve change RUN --session`, what the server sends, signs with the session key only, never asks for the human key, and needs no terminal, because the server has none. ADR-0013 already names the risk this leaves ("every program of the human's user can sign with the key file"); the terminal check never held against such a program, it only stopped an accidental or a prompted non-interactive approval. An automated security review of the commit flagged exactly this. You decide whether it is acceptable; the alternative is a proof that the command center confirmed the click, which no credential the agents lack can give on one machine.
3. **A defect of last night's package is fixed here, and the fix matters beyond the click:** since the grant record exists, `factory overview` and `factory inbox` failed with `KeyError` for every project with an open session, because the activity module had no place for a `grant` or a `session-end` record. They are events of the stage `change_approval` now ("session opened", "session ended"); the contract's two kind lists were extended. Without this fix the command center would show an error for every project with a session, with or without a click.
4. **Nothing accepted, protected or shipped was changed.** FR-164, FR-162 and IR-025 are approved and keep their text; the wordings this package needs are proposals in RC-005 Draft 2, section 8 (FR-164 gets an exception for FR-174; IR-028 amends IR-025 for one route). The hard limits 2 and 3 of the contract of the command center carry a proposed amendment, not a change. `approvals.md`, `verification.md`, every accepted decision record, the workflows, the gate and the shipped files are untouched.
5. **Three places to look at closely:** `_decision_refused` and `_decide` in `server.py` (Host, Origin, the token of this start, no body, five per minute; then the core), `run_decision` in `adapters.py` (the process of the core: the run and the folder, no text of the request, an environment without `FACTORY_HUMAN_KEY` and `FACTORY_RECORDING_KEY`), and `_approving_key(session, session_only=True)` in `cli/commands.py` (the one place where the human key is not asked for).

## What was built

| Package | State | Commit |
| --- | --- | --- |
| WP-1: `--session` on `approve change` and `reject`; the clause of the policy in `session status` and `session open`; the CLI schemas | done | `165dba2` |
| WP-2: the route `POST /v0/changes/{run}/{approve,reject}` and the resource `GET /v0/session`; the contract (`session` rewritten, `decision` new, `decideChange`); the control and the dialog in the frontend; the fix of the events; the handbook | done | `49192a4` |
| WP-3: the browser check with its screenshots, the project with a session for it; RC-005 Draft 2, ADR-0013 draft, the proposed rows FR-174 and IR-028, this report | done | `8e53032` |
| WP-4: a rejection in a session, after the correction of O-8: core, command center, gate patch, tests, browser check, documents | done | this commit |

How to try it, in a container of the agent's own, nothing against GitHub:

```
python -m pytest -q tests/unit/test_decision_route.py tests/unit/test_session.py
sh tests/browser/run.sh /tmp/browser-checks        # needs chromium and websocket-client; screenshots in the folder
```

To see it with a real project: `factory session open` in a terminal, then `factory serve --project <folder>` and the screen Decisions.

### WP-1: the command line

| File | Change |
| --- | --- |
| `src/factory/cli/app.py` | `approve change RUN --session`: sign with the key of an open session only; `reject RUN --session`: always refused; `--reason` no longer required by the parser (checked by the command, `reason_missing`) |
| `src/factory/cli/commands.py` | `_approving_key(session, session_only)`: with `--session` the guard runs, no terminal is needed, no session is `no_session` with `factory session open` as the next step; `_rejecting_key`: `--session` is `rejection_needs_the_human_key` with the command for the terminal (O-8); `_session_data` adds `policy` |
| `src/factory/session.py` | `policy_clause(repo, commit, hash)`: the session clause of the policy at the head of the default branch if its hash is the one of the grant, else null; nothing verified, nothing of the key; `key_state`: whether a key file lies in the state folder, part of what the live adapter derives its answers from |
| `tools/make_cli_schemas.py`, `schemas/cli/session-open.schema.json`, `session-status.schema.json` | the field `policy` |
| `docs/03-architecture/spec/command-line.md` | the rows of `approve change` and `reject` |
| `tests/unit/test_session.py` (+5), `test_cli.py` | see "Checks" |

### WP-2: the server, the contract, the frontend

| File | Change |
| --- | --- |
| `src/factory/center/server.py` | `GET /v0/session` as a route; `POST /v0/changes/(RUN-…)/(approve\|reject)`: refused unless Host and Origin are this server and the header `X-Factory-Token` carries the token the server made at its start (`secrets.token_urlsafe(32)`, compared in constant time), refused with a body, at most 5 per minute; then `adapter.decide(run, decision)` and the outcome of the core as the status; the page `/` is served with the token in `<meta name="factory-token">`; `_from_this_page` and `_rate_reached` shared with `/v0/ask` |
| `src/factory/center/adapters.py` | `run_decision`: `python -m factory.cli approve change RUN --session --json --plain --project FOLDER` (or `reject`) in a process of its own, stdin closed, the environment without `FACTORY_HUMAN_KEY` and `FACTORY_RECORDING_KEY`, 180 s; no answer or no JSON is `core_not_answered` with the exit code and nothing of the output; `LiveAdapter.decide` wraps the answer in the envelope of the resource `decision`; `LiveAdapter.state` includes the key file; `MockAdapter.decide` answers `decision.normal.json` for approve and `decision.refused.json` for reject |
| `src/factory/center/resources.py` | the projection `session` (from `session status`); `COMMAND_WORDS` for a resource whose command is not its name |
| `src/factory/cli/activity.py` | a `grant` is the event "session opened", a `session-end` "session ended", both of the stage `change_approval` (the fix of point 3) |
| `docs/03-architecture/spec/command-center/schemas/session.schema.json` (rewritten), `decision.schema.json` (new), `envelope.schema.json` (`decision`), `overview.schema.json`, `workflow.schema.json` (the kinds `grant`, `session-end`); fixtures `session.*.json` (rewritten), `decision.normal\|refused\|error.json` (new), `mock/cases.json`; `openapi.json` (`getSession` updated, `decideChange` new with `x-writes-records: true`); `contract.md` (hard limits 2 and 3: proposed amendment; section 4, 13), `core-mapping.md` (M-13, the operations, the field rows) | the contract, still a proposal |
| `src/factory/center/static/approve.js` (new) | the control (`Approve`, `Reject` beside the command while `GET /v0/session` says open, for `approve_change` only), the dialog (task, run, head commit from the workflow, evidence, session, valid until, approvals left, policy hash and clause, the equivalent command, what the core does; Cancel has the focus), the one request after the confirmation, the result (the record and the next command, or the refusal in plain words with its text and the command to run); the token from the page's `<meta>`; a public snapshot never loads it |
| `static/shared.js` (`setDecisionControl`, `decide`), `screens/decisions.js`, `inspector.js` (both use `decide(item, picture)`), `index.html` (the `<meta>` and the script line), `app.css` (tokens only) | the wiring |
| `src/factory/center/export.py` | strips the script line of `approve.js` and the `<meta>` of the token |
| `src/factory/center/README.md` | the routes, rule 1, the section "Approve and Reject: a click in a session" |
| `tests/unit/test_decision_route.py` (new, 12 tests), `test_command_center_contract.py` (the one allowed exception), `test_command_center_server.py`, `test_read_only_boundary.py`, `test_workspace.py`, `test_export.py`, `test_session.py` (+1) | see "Checks" |

### WP-3: the browser check and the documents

| File | Change |
| --- | --- |
| `tests/browser/check_approve.py` (new), `make_projects.py` (a third project with an open session; its key files copied to the state folder the server of `run.sh` uses), `run.sh` (a fifth server on 8791; the mock and the server with a session may see `POST /v0/changes/`, nothing else but GET), `README.md` | the browser check; its screenshots are in this folder |
| `docs/02-requirements/change-requests/RC-005-session-key-draft.md` | section 1 (the row of the contract), section 2 (the row of the local server), section 6 (the second step of O-6, Reject, the terminal check), section 7 (the open question to the human), section 8 (FR-174 and IR-028 new; FR-164 reworded with the exception; the notes of FR-162 and IR-021) |
| `docs/03-architecture/adr/ADR-0013-session-key.md` (draft, "Accepted by: Open") | point 6: a proposed amendment of 6 Dec 2026; the remaining risks: the second step |
| `docs/02-requirements/01-functional.md` (FR-174), `02-interfaces.md` (IR-028), `changes.md` (the RC-005 row), `coverage.md` | the proposed rows, marked proposed and not in force |
| `src/factory/center/server.py` | every answer carries `frame-ancestors 'none'` and `X-Frame-Options: DENY` (decision 7); asserted on every request of `test_decision_route.py` |
| `src/factory/center/static/approve.js`, `index.html` | after the first screenshots: an answer of the core without a plain word of its own is "Refused by the core." or "The core could not run.", not "No answer."; the bar says "session open" instead of "read-only" while a session is open |
| `docs/ai-use-log.md` (row 74), `docs/05-evaluation/reports/README.md` | this session |

### WP-4: a rejection in a session (O-8 as corrected)

| File | Change |
| --- | --- |
| `src/factory/merge.py` | `REASON_LENGTH = 500`; `reject_change(…, reason, *, session=None, default_head=None)`: the reason must be non-empty and at most 500 characters (`ChangeRefused`), with a session the same `_session_problems` as an approval, `by` is the principal of the session, the fields `session` and `policy`, signed with the session key; the pull request is closed as before |
| `src/factory/session.py` | `OpenSession.decisions(records)` replaces `approvals()`: approvals and rejections of the session count alike toward `max_approvals`; the messages of `problems()` say "decisions" and "decide on" |
| `src/factory/records_branch.py` | a `rejection` may be signed by the human or a session (`ROLES_OF_KIND`) |
| `src/factory/cli/commands.py`, `app.py` | `_rejecting_key`: the reason is checked first (`reason_missing`, `reason_too_long`, exit 2), then `--session` signs with the key of an open session only (`_session_only`, shared with `approve change`), refused without one (`no_session`, next: the command for the terminal); `session close` and `status` say "decisions"; the help of `reject` |
| `tools/make_schemas.py`, `schemas/factory-rejection-1.schema.json` (generated) | `by` human or `SES-…@role-session`; a session-signed rejection requires `session` and `policy` and a reason of at most 500 characters; a human-signed one has neither field (old records stay valid) |
| `src/factory/center/server.py` | a rejection carries `{"reason": "<why>"}` and nothing else, at most 4 KiB (`REASON_BODY`): a body on approve is `decision_with_body`, none or a wrong one on reject is `decision_without_reason` or `decision_not_understood`, all 400 before the core; the same page, token and rate checks as before |
| `src/factory/center/adapters.py` | `run_decision(…, reason)`: `--reason=<text>` as one argument of the process (a reason that starts with `-` works); the mock answers the new fixture `decision.rejected.json` |
| `src/factory/center/static/approve.js`, `app.css` | the dialog of a rejection asks for the reason (textarea, required, `maxlength` 500) before the confirmation, which stays disabled until a reason is typed; shows "Decisions left" and the equivalent command `factory reject RUN --reason "<why>"`; sends the run and the reason; the result "Rejected: rejection REJ-… written, signed by the core with the session key; the pull request is closed" |
| the contract: `fixtures/decision.rejected.json` (new), `decision.refused.json` (now a refusal beyond the count), `schemas/decision.schema.json`, `openapi.json` (`decideChange` with the request body of a rejection), `contract.md`, `core-mapping.md` | the proposal, amended |
| `docs/05-evaluation/reports/2026-12-05-rc005/gate.patch` (regenerated, not applied) | the patched `merge_rule.py` lets a session sign a rejection; in `check_merge` a rejection of a session counts only if `_session_problems` finds nothing: grant on the branch before it, policy hash the one of the head of the default branch, task allowed, committed before `valid_until`, no end record before it, within the count (approvals and rejections alike); the time of the check is not held against a rejection; one that fails is ignored with the reason, the branch stays valid. `approval_gate.py` = header + module, as `make_gate_script.py` builds it |
| `docs/02-requirements/change-requests/RC-005-session-key-draft.md` | the status line; section 5 (a rejection in a session; the never-list); section 6 (Reject); section 7 (O-6 second step closed, O-8 with the correction and its date); section 8 (SR-006, FR-162, FR-173, FR-174, IR-028, SR-047) |
| `docs/03-architecture/adr/ADR-0013-session-key.md` (draft, "Accepted by: Open") | the status line; point 3 (three kinds of record); point 4 (how a rejection of a session counts); point 6; the remaining risks |
| `docs/02-requirements/01-functional.md` (FR-173, FR-174), `02-interfaces.md` (IR-028), `05-security.md` (SR-047), `changes.md` (the RC-005 row), `coverage.md` (FR-034 among the sources) | the proposed rows, the wording of section 8 of the draft |
| `docs/03-architecture/spec/record-formats.md`, `command-line.md`, `src/factory/center/README.md` | the rejection in a session, marked proposed |
| `tests/unit/test_session.py` (+3), `test_decision_route.py` (+4, and the loops over both decisions), `test_gate_patch.py` (+3, one parametrized over six cases; "never 4" without the rejection), `test_records_branch`-side assertions in `test_session.py`, `test_read_only_boundary.py`, `test_workspace.py`, `test_cli.py` | see "Checks" |
| `tests/browser/check_approve.py`, `README.md` | the reject flow on the mock: the dialog with the field, the disabled confirmation, a typed reason, the result; the screenshots `reject-dialog-*` and `reject-done-*` replace `reject-refused-*` |

## Screenshots

All at 1366x768, headless Chromium in the container, from `tests/browser/check_approve.py`:

| State | Dark | Light |
| --- | --- | --- |
| The dialog before the confirmation (mock) | [approve-dialog-dark](approve-dialog-dark-1366x768.png) | [approve-dialog-light](approve-dialog-light-1366x768.png) |
| A confirmed approval (mock: the fixture `decision.normal`) | [approve-done-dark](approve-done-dark-1366x768.png) | [approve-done-light](approve-done-light-1366x768.png) |
| The dialog of a rejection with its reason typed (mock) | [reject-dialog-dark](reject-dialog-dark-1366x768.png) | [reject-dialog-light](reject-dialog-light-1366x768.png) |
| A confirmed rejection (mock: the fixture `decision.rejected`) | [reject-done-dark](reject-done-dark-1366x768.png) | [reject-done-light](reject-done-light-1366x768.png) |
| No session: the command as text, as before (live project) | [approve-no-session-dark](approve-no-session-dark-1366x768.png) | – |
| A session open on a real project; the real core answers the click, here with an error (no GitHub, no released checkout) | [approve-core-error-dark](approve-core-error-dark-1366x768.png) | – |

The loading state is the one of every screen (the shell's "Loading…"); the empty state is the screen Decisions without items, unchanged.

## Decisions taken

1. **Reject was a button that the core refuses** in WP-1 to WP-3, by the reading of O-8 of 5 Dec 2026; WP-4 replaces this with the correction of the human (point 1 above).
2. **The token of the page, not a nonce per click.** The server makes one token at each start and writes it into `index.html` when it serves `/`; a page of another site cannot read it (same origin) and cannot send the custom header without a preflight, which the server refuses. It is no key and gives no process of the user anything it does not have.
3. **The core runs in a process of its own, with the fake of GitHub in the tests.** The tests give the live adapter a stand-in that runs the same command in-process, where the fake of GitHub is; one test runs the real process and asserts the form of its answer and that it approves nothing without a session; another asserts the words, the closed stdin and the environment of the real process through a spy on `subprocess.run`.
4. **One deliberate exception in the contract test**: `decideChange` is the only operation allowed `x-writes-records: true`; the test lists it by name and keeps every other rule.
5. **`GET /v0/session` delivers what `factory session status --json` delivers**, and the planned form of 3 Dec 2026 (a policy with `allows` and `always_passphrase`) is replaced in the schema, the fixtures and the core mapping: nothing of the planned form exists in the core.
6. **The command stays beside the buttons** (IR-021), and in the dialog.
7. **No page of another site may frame the command center**: every answer carries `frame-ancestors 'none'` and `X-Frame-Options: DENY` (in WP-3, after an automated security review of the WP-2 commit pointed at the page that carries the token and the buttons).
8. **Three commits, not four**, for WP-1 to WP-3: the frontend's text tests and the boundary tests had to know `approve.js` at the same time as the server knew the route, so the server, the contract and the frontend are one commit.
9. **WP-4: a rejection counts toward `max_approvals`**, and the field names of the grant, the end record (`approvals`) and `session status` (`approvals_left`) are kept; only their meaning widens to "decisions", which the texts and the messages say. New field names would change the schema of the grant, the fixtures of `session` and the planned form for nothing the human asked for.
10. **WP-4: the reason travels as a JSON body**, `{"reason": "<why>"}` and nothing else, at most 4 KiB; an approval still has no body. A query parameter or a header would put the text of the human into the access log of the server. The bound of 500 characters is checked by the core (command and `merge.py`) for every rejection, in a session or not, and by the schema only for session-signed records, so that old human-signed records with a longer reason stay valid.
11. **WP-4: what the gate holds against a rejection of a session** is its own committer time against `valid_until`, an end record that lies before it on the branch, the count, the policy and the grant; not the time of the check, because a rejection stands once given, like one of the human key. An approval of a session is still refused when the check runs after `valid_until`, as before.
12. **WP-4: the equivalent command in the dialog of a rejection** is derived in the frontend by replacing `approve change` in the command of the inbox with `reject`; the inbox delivers the command of an approval only. A field of its own in the contract for the command of a rejection was not added for one line of text.

## What is uncertain or not done

- The click was tried with the mock, with a project without a session, and with a project with a session whose real core answers with an error, because the checks run without GitHub and outside a released checkout. A confirmed approval with a real project needs the human: a session, `factory serve`, a change that waits, and a gate that knows sessions (the patch of last night, not applied).
- The real process of the core takes the time of `factory approve change`: it pushes and labels on GitHub. The dialog says nothing while it waits beyond disabling its buttons; `CORE_TIMEOUT` is 180 s.
- The grant and the end of a session appear as events of the stage `change_approval`; the summary of records (`summary.records`) still counts the seven kinds of the contract.
- `make_projects.py` of the browser checks imports a helper from `tests/unit/test_session.py`; the browser checks are not part of the default run.
- Nothing was pushed, nothing was run against GitHub, no key of the human was used: throwaway keys in temporary folders only.
- WP-4: `SR-006` keeps its approved text in `05-security.md`; its proposed wording with the session key as a means for the approval and the rejection of a change is in section 8 of the draft only, as before. The gate patch is still a patch, not applied: the shipped gate and its source are protected.
- WP-4: the fixture `decision.refused.json` of the contract is now a refusal beyond the count of the session, no longer a rejection that the core refuses; the mock answers `decision.rejected.json` to a reject.
- WP-4, seen while testing and not changed (since last night's package): a session that has given all its decisions writes no end record at `factory session close`, because the count is among the reasons the session "cannot decide now"; the key is deleted all the same and the session ends by its time. Whether the end record should still be written then is a question for the human; the gate does not need it.
- WP-4: a request on the reject route whose body has the right size but is not `{"reason": "<why>"}` counts against the five per minute, like a request the core refuses; only a body of the wrong size, a foreign page or a missing token do not count.

## Checks

All in a container of the agent's own, built from `.devcontainer/Dockerfile` (image `factory-agent-own:a1`, Python 3.12.16, the package installed in a virtual environment, Chromium and `websocket-client` installed in the container only). Nothing was installed on the machine of the human.

| Check | Before which commit | Real output |
| --- | --- | --- |
| whole unit suite | WP-1 | `1486 passed, 15 skipped, 42 deselected in 715.65s`, exit 0 |
| whole unit suite | WP-2 | `1503 passed, 15 skipped, 42 deselected in 766.74s`, exit 0 |
| whole unit suite, first run on the tree of WP-3 | WP-3 | `1 failed, 1502 passed, 15 skipped, 42 deselected in 766.87s`: the new header assertion of `test_decision_route.py` on the standard library's `501` answer, which carries no header of the server; the assertion now skips a `501` |
| whole unit suite, final tree | WP-3 | `1503 passed, 15 skipped, 42 deselected in 764.00s`, exit 0 |
| `actionlint` on the workflows | each | `actionlint ok` (no finding) |
| `tools/check_protected_files.py origin/main HEAD` | each | `protected-files: no finding.` |
| `tools/make_gate_script.py --check`, `tools/check_packages.py` | each | `ok`, `ok` |
| browser checks, `sh tests/browser/run.sh` | WP-3 | `66 of 66`, `56 of 56`, `38 of 38`, `6 of 6`, `15 of 15`, `30 of 30 checks ok`; `the servers without a session saw only GET requests (388)`; `the mock and the server with a session saw only GET requests and 5 decisions`; `the server with the assistant saw only GET requests and 5 questions`; exit 0 |
| delete pass over the diff | each | done; the line endings of the files written by a script were set back to LF before WP-2 |
| targeted run on the tree of WP-4 (session, decision route, gate patch, records, contract, server, frontend tests) | WP-4 | `6 failed, 443 passed in 488.59s`: the rejection schema is generated by `tools/make_schemas.py`, which had not been changed (the generator now makes the new schema); three assertions still expected the old message "has given its 1 approvals" and "to approve"; the new test of the reject route hit the rate limit with its four bodies of the right size (the test clears the rate before the reasons); the new session test closed a session that had given all its decisions, which writes no end record (see "uncertain"; the test uses a count of 3). After the fixes the six run green: `4 passed`, `2 passed` |
| whole unit suite, first run on the tree of WP-4 after the fixes (`tests/unit` only) | WP-4 | `1 failed, 1434 passed, 15 skipped in 822.02s`: the link check of the markdown files, because the copy of the tree in the container was made before the browser run wrote the new screenshots this report links to; no change but the copy |
| whole suite, final tree (`python -m pytest -q`, every folder of `tests`, integration deselected) | WP-4 | `1516 passed, 15 skipped, 42 deselected in 820.89s (0:13:40)`, exit 0 |
| `actionlint .github/workflows/*.yml` | WP-4 | `actionlint ok` (no finding), exit 0 |
| `tools/check_protected_files.py origin/main HEAD` | WP-4 | `protected-files: no finding.`, exit 0 (before the commit, on the three commits of WP-1 to WP-3; the files of WP-4 are no protected file: the gate is a patch, `make_gate_script.py --check` passes) |
| `tools/make_gate_script.py --check`, `tools/check_packages.py` | WP-4 | `ok`, `ok`, exit 0 |
| browser checks, `sh tests/browser/run.sh` | WP-4 | exit 0; the end of the output: `6 of 6`, `15 of 15`, `34 of 34 checks ok`; `the servers without a session saw only GET requests (388)`; `the mock and the server with a session saw only GET requests and 5 decisions`; `the server with the assistant saw only GET requests and 5 questions` (the first three scripts ran before the captured tail; the exit code 0 of `run.sh` says that every script passed) |

The new unit tests of WP-4, all under `@pytest.mark.req`: `test_session.py` (+3: a rejection in a session signs with the session key, counts toward the limit and closes the pull request; refused without a session with the command for the terminal, with an empty or a too long reason, with the human key too at 501 characters; beyond the count and after `valid_until`; the signer and the invalid-session cases of the records branch now include a rejection), `test_decision_route.py` (+4: a confirmed reject in a session; refused without a session, without a reason, with a bad body, above the bound of the reason, and none of these reaches the core; beyond the count and after `valid_until`; the mock; the foreign-Origin loop and the spy on the process now cover reject with `--reason=-Not this way.`), `test_gate_patch.py` (+3: a session rejection counts like one of the human key and stands after the session and after an end record that follows it; six cases in which it does not count and the branch stays valid, or is invalid when it names another session; a rejection counts toward the count), the amended text tests of the boundary and the workspace (the one `body:` of `approve.js`), and `test_records.py` through the generated schema.

The new unit tests of WP-1 to WP-3, all under `@pytest.mark.req`: `tests/unit/test_decision_route.py` (12: approve and reject in a session; refused without a session, outside the policy, past `valid_until`, beyond the count, without passed evidence, from a foreign Origin, Host or token, with a body, above the rate; the assistant has no tool that decides and the mock answers fixtures; the token is new at each start; the process of the core gets the run and the folder without the keys; a core that does not answer; the real process), `tests/unit/test_session.py` (+5: `--session` on approve change and reject, the policy clause, the events of a session), the amended tests of the contract, the server, the boundary, the workspace and the export.

## Diff size

Over the first three commits, against `wp/rc005-session` (`git diff --stat`, screenshots excluded): 56 files changed, 1635 insertions(+), 284 deletions(-). More than 400 lines, because the package touches four layers at once: the command line (WP-1), the server and the contract with a rewritten schema, four rewritten fixtures and three new ones, the frontend and its tests (WP-2), the documents and this report (WP-3). The code of the feature is about a quarter of it: `server.py` (+70), `adapters.py` (+50), `approve.js` (+110), `commands.py` (+30), `session.py` (+20); the rest is contract, tests and documents.

WP-4 alone (screenshots excluded): 38 files changed, about 790 insertions(+) and 310 deletions(-), of which 270/110 in code and schemas (`merge.py`, `session.py`, `records_branch.py`, `commands.py`, `app.py`, `server.py`, `adapters.py`, `approve.js`, `app.css`, the generated rejection schema and its generator), 250/65 in tests and 265/130 in documents; the regenerated gate patch is counted among the documents (142/72). Over 400 lines because the correction of O-8 touches every layer that WP-1 to WP-3 built and every text that said "a rejection needs the human key".

## Handover

The branch is `wp/rc005-click`, made from `wp/rc005-session`. The bundle `C:\factory-handover\wp-rc005-click.bundle` holds its four commits (`wp/rc005-session..wp/rc005-click`). In the owner's own clone, where the branch may already exist with the first three commits, and on GitHub:

```
git fetch C:\factory-handover\wp-rc005-click.bundle wp/rc005-click
git switch wp/rc005-click            # or: git switch -c wp/rc005-click FETCH_HEAD, if the branch does not exist yet
git merge --ff-only FETCH_HEAD
git push -u origin wp/rc005-click
```

Then a pull request from `wp/rc005-click` to `wp/rc005-session` (or to `main` once that branch is merged), with this report as its description.
