# The Click in the Command Center (RC-005, second step): Report

6 Dec 2026, written by the coding agent (Claude Code). Branch `wp/rc005-click`, made from `wp/rc005-session` at `c287acb` (last night's branch, not merged), three commits (WP-1 to WP-3). Not pushed: the handover is a bundle (section "Handover"). The human was away; every decision below was taken by the agent and is open.

## What the human should read first

1. **Reject cannot be given in a session, by your own decision O-8** ("a rejection is signed with the human key"), which SR-006 (reworded), ADR-0013 and the prepared gate enforce. The button `Reject` exists so that the two decisions stand together, but the core refuses the click in every case and the dialog shows `factory reject RUN --reason "<why>"` with a button that copies it. If you want a rejection in a session, O-8, SR-006, ADR-0013 point 2 and the gate need your decision; this package does not take it (RC-005 Draft 2, section 7, "O-6, second step").
2. **`--session` drops the terminal check.** `factory approve change RUN --session`, what the server sends, signs with the session key only, never asks for the human key, and needs no terminal, because the server has none. ADR-0013 already names the risk this leaves ("every program of the human's user can sign with the key file"); the terminal check never held against such a program, it only stopped an accidental or a prompted non-interactive approval. An automated security review of the commit flagged exactly this. You decide whether it is acceptable; the alternative is a proof that the command center confirmed the click, which no credential the agents lack can give on one machine.
3. **A defect of last night's package is fixed here, and the fix matters beyond the click:** since the grant record exists, `factory overview` and `factory inbox` failed with `KeyError` for every project with an open session, because the activity module had no place for a `grant` or a `session-end` record. They are events of the stage `change_approval` now ("session opened", "session ended"); the contract's two kind lists were extended. Without this fix the command center would show an error for every project with a session, with or without a click.
4. **Nothing accepted, protected or shipped was changed.** FR-164, FR-162 and IR-025 are approved and keep their text; the wordings this package needs are proposals in RC-005 Draft 2, section 8 (FR-164 gets an exception for FR-174; IR-028 amends IR-025 for one route). The hard limits 2 and 3 of the contract of the command center carry a proposed amendment, not a change. `approvals.md`, `verification.md`, every accepted decision record, the workflows, the gate and the shipped files are untouched.
5. **Three places to look at closely:** `_decision_refused` and `_decide` in `server.py` (Host, Origin, the token of this start, no body, five per minute; then the core), `run_decision` in `adapters.py` (the process of the core: the run and the folder, no text of the request, an environment without `FACTORY_HUMAN_KEY` and `FACTORY_RECORDING_KEY`), and `_approving_key(session, session_only=True)` in `cli/commands.py` (the one place where the human key is not asked for).

## What was built

| Package | State | Commit |
| --- | --- | --- |
| WP-1: `--session` on `approve change` and `reject`; the clause of the policy in `session status` and `session open`; the CLI schemas | done | `165dba2` |
| WP-2: the route `POST /v0/changes/{run}/{approve,reject}` and the resource `GET /v0/session`; the contract (`session` rewritten, `decision` new, `decideChange`); the control and the dialog in the frontend; the fix of the events; the handbook | done | `49192a4` |
| WP-3: the browser check with its screenshots, the project with a session for it; RC-005 Draft 2, ADR-0013 draft, the proposed rows FR-174 and IR-028, this report | done | this commit |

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

## Screenshots

All at 1366x768, headless Chromium in the container, from `tests/browser/check_approve.py`:

| State | Dark | Light |
| --- | --- | --- |
| The dialog before the confirmation (mock) | [approve-dialog-dark](approve-dialog-dark-1366x768.png) | [approve-dialog-light](approve-dialog-light-1366x768.png) |
| A confirmed approval (mock: the fixture `decision.normal`) | [approve-done-dark](approve-done-dark-1366x768.png) | [approve-done-light](approve-done-light-1366x768.png) |
| A refused rejection with the command (mock: `decision.refused`) | [reject-refused-dark](reject-refused-dark-1366x768.png) | [reject-refused-light](reject-refused-light-1366x768.png) |
| No session: the command as text, as before (live project) | [approve-no-session-dark](approve-no-session-dark-1366x768.png) | – |
| A session open on a real project; the real core answers the click, here with an error (no GitHub, no released checkout) | [approve-core-error-dark](approve-core-error-dark-1366x768.png) | – |

The loading state is the one of every screen (the shell's "Loading…"); the empty state is the screen Decisions without items, unchanged.

## Decisions taken

1. **Reject is a button that the core refuses** (point 1 above), not a session rejection and not a missing button.
2. **The token of the page, not a nonce per click.** The server makes one token at each start and writes it into `index.html` when it serves `/`; a page of another site cannot read it (same origin) and cannot send the custom header without a preflight, which the server refuses. It is no key and gives no process of the user anything it does not have.
3. **The core runs in a process of its own, with the fake of GitHub in the tests.** The tests give the live adapter a stand-in that runs the same command in-process, where the fake of GitHub is; one test runs the real process and asserts the form of its answer and that it approves nothing without a session; another asserts the words, the closed stdin and the environment of the real process through a spy on `subprocess.run`.
4. **One deliberate exception in the contract test**: `decideChange` is the only operation allowed `x-writes-records: true`; the test lists it by name and keeps every other rule.
5. **`GET /v0/session` delivers what `factory session status --json` delivers**, and the planned form of 3 Dec 2026 (a policy with `allows` and `always_passphrase`) is replaced in the schema, the fixtures and the core mapping: nothing of the planned form exists in the core.
6. **The command stays beside the buttons** (IR-021), and in the dialog.
7. **No page of another site may frame the command center**: every answer carries `frame-ancestors 'none'` and `X-Frame-Options: DENY` (in WP-3, after an automated security review of the WP-2 commit pointed at the page that carries the token and the buttons).
8. **Three commits, not four**: the frontend's text tests and the boundary tests had to know `approve.js` at the same time as the server knew the route, so the server, the contract and the frontend are one commit.

## What is uncertain or not done

- The click was tried with the mock, with a project without a session, and with a project with a session whose real core answers with an error, because the checks run without GitHub and outside a released checkout. A confirmed approval with a real project needs the human: a session, `factory serve`, a change that waits, and a gate that knows sessions (the patch of last night, not applied).
- The real process of the core takes the time of `factory approve change`: it pushes and labels on GitHub. The dialog says nothing while it waits beyond disabling its buttons; `CORE_TIMEOUT` is 180 s.
- The grant and the end of a session appear as events of the stage `change_approval`; the summary of records (`summary.records`) still counts the seven kinds of the contract.
- `make_projects.py` of the browser checks imports a helper from `tests/unit/test_session.py`; the browser checks are not part of the default run.
- Nothing was pushed, nothing was run against GitHub, no key of the human was used: throwaway keys in temporary folders only.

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

The new unit tests, all under `@pytest.mark.req`: `tests/unit/test_decision_route.py` (12: approve and reject in a session; refused without a session, outside the policy, past `valid_until`, beyond the count, without passed evidence, from a foreign Origin, Host or token, with a body, above the rate; the assistant has no tool that decides and the mock answers fixtures; the token is new at each start; the process of the core gets the run and the folder without the keys; a core that does not answer; the real process), `tests/unit/test_session.py` (+5: `--session` on approve change and reject, the policy clause, the events of a session), the amended tests of the contract, the server, the boundary, the workspace and the export.

## Diff size

Over the three commits, against `wp/rc005-session` (`git diff --stat`, screenshots excluded): 56 files changed, 1635 insertions(+), 284 deletions(-). More than 400 lines, because the package touches four layers at once: the command line (WP-1), the server and the contract with a rewritten schema, four rewritten fixtures and three new ones, the frontend and its tests (WP-2), the documents and this report (WP-3). The code of the feature is about a quarter of it: `server.py` (+70), `adapters.py` (+50), `approve.js` (+110), `commands.py` (+30), `session.py` (+20); the rest is contract, tests and documents.

## Handover

The branch is `wp/rc005-click`, made from `wp/rc005-session`. The bundle `C:\factory-handover\wp-rc005-click.bundle` holds its commits. In the owner's own clone:

```
git fetch C:\factory-handover\wp-rc005-click.bundle wp/rc005-click:wp/rc005-click
git switch wp/rc005-click
git push -u origin wp/rc005-click
```

Then a pull request from `wp/rc005-click` to `wp/rc005-session` (or to `main` once that branch is merged), with this report as its description.
