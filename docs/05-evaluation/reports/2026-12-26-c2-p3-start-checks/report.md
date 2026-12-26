# C.2 P3 and P10: the checks at the start of the server, and the port in use

Branch `wp/c2-p3-start-checks`, from `5fb62b1` (v0.4.0). Fixes #140, fixes #152.

## 1. Read first

1. **`factory serve --session` now refuses to start** when, in any project, a configured reviewing role has no key, the local `main` is not the one of origin, or a shipped file is not the version of this factory. It lists every problem of every project with what lifts it, exit code 3, `start_checks_failed`.
2. **The order is: port, checks, passphrase, server.** The socket is bound first and held, so there is no gap between a check and the bind. A refusal leaves no session, grant or key.
3. **It pulls nothing.** It names the exact command. At most it fetches `origin/main`, and only when main differs.
4. **A taken port** is said with the PID, whether it is a factory server, Ctrl+C first, the kill command last with what it leaves behind, and `--port`. Nothing is stopped.
5. **Windows:** the server asks for exclusive use of the port. Before, two servers could listen on 8787.

## 2. What was built

- `application/start_checks.py`: when the checks of `factory doctor` refuse the start, and what lifts each. The checks are doctor's own functions (`_role_credential_checks`, `default_branch_problems`, `shipped_problems`).
- `center/port.py`: the socket option, the message, the PID (Windows: `netstat -ano` read by its columns; Linux: `/proc`), and the question whether the holder is a factory server (`GET /`, the page title since v0.2.0, 2 seconds).
- `server.bind(port)`, and `server.start` and `server.serve` take the bound server in place of the port number.

To try it: run `factory serve --mock` in two windows.

## 3. Decisions

- **Main behind origin:** refused, with `git pull --ff-only origin main`, or `git fetch origin main:main` if another branch is checked out. No pull by the start: the folder is the owner's working copy.
- **Main ahead or diverged:** refused; the message lists how to see the commits and never proposes to throw them away.
- **Origin not reachable:** refused with `--session`: nobody knows then whether main is current. The message says that `factory serve` without `--session` still starts.
- **No remote `origin`:** passes, as in `doctor`.
- **Roles:** only the reviewing roles count, not the General Manager. A role on the test adapter needs no key. A role with an incomplete table refuses. A project without `[roles.reviewer]` starts with a warning, because a single task needs no Reviewer; a project of the test adapter hears nothing.
- **Without `--session`:** starts always, does not ask origin, and warns only of a missing role key, because a plan can be started from that page too.
- **A program that is not a factory server:** its PID and a command that names it, but no kill command: the factory does not know what its end would break.
- The error code stays `port_not_usable`, because programs may read it.

## 4. Questions for the owner

None.

## 5. Uncertain or not done

- A factory server that still waits for its passphrase holds the port but answers nothing, so it is not recognised; the message says so.
- On Linux the PID of another user's process cannot be found; the message says so.
- The policy, the gate and the human key are still checked by the opening of each session, so a second project can be refused there after the first passphrase; the sessions opened before are closed, as until now.
- `git ls-remote` has no time limit of its own, as in `doctor`: an origin that swallows packets delays the refusal.
- `factory serve` as a whole was not run on Windows, by the rule of the stage. Only its port module was, see below.

## 6. Seen on Windows (host, throwaway scripts, free high ports, Python 3.14)

| Case | Seen |
| --- | --- |
| two servers in the old way on one port | both bound |
| the new server while an old one listens | refused, 10048 |
| an old server while the new one listens | refused, 10013 (`PermissionError`) |
| the new server at once after a stop, connections in TIME_WAIT | bound |
| the same with a client still connected | bound |
| `holders` with two processes on one port, German Windows | both PIDs |
| the message for a server with the old title | names it a factory server, with `taskkill /PID … /F` |
| the message for a socket that never answers | "did not answer as a factory server", with `tasklist` |

## 7. Checks

All in the agent's own container (Python 3.12).

| Check | Result |
| --- | --- |
| full suite, `python -m pytest -q -n 6` | 2293 passed, 15 skipped in 1369.76s (main: 2262 passed, 15 skipped) |
| `actionlint` on both workflow folders | exit 0 |
| `tools/make_gate_script.py --check` | ok, exit 0 |
| `tools/check_packages.py` | ok, exit 0 |
| `tools/check_protected_files.py origin/main HEAD` | no finding, exit 0 |
| `tools/make_cli_schemas.py schemas/cli` | `schemas/cli/` unchanged |

After the full suite only two line breaks, four assertion lines in `test_start_checks.py` and the documents changed. The files `test_start_checks.py`, `test_port.py`, `test_plans_service.py`, `test_references.py`, `test_ai_use_log.py` and `test_markers.py` were run again on the committed state: 57 passed.

## 8. Files outside the ownership of the package

`application/setup.py` (an optional parameter of `_role_credential_checks`), `cli/app.py` (the help of `--session`), `test_plans_service.py` (one call of `server.serve`), `test_session.py` (`on_main` pushes main to origin, since a main that is not pushed is now refused), `tests/helpers/cli_project.py` (`serve` without `--port` gets a free port, because tests run side by side).

## 9. Diff size

About 840 added and 36 removed lines: about 300 of code, 455 of tests, the rest documents. Two packages share the branch because both change the start of `factory serve`, and their order is part of what they fix.

## Added by the coordinator: merged with P1

The branch contains `wp/c2-p1-session-plans` since 26 Dec 2026, because both change the help of `serve --session` and its row in command-line.md; merge P1 first. The two texts were combined, and one stand-in of `test_start_checks.py` now passes on keyword arguments. On the combination, the tests of sessions, plans in a session, the start checks, the port, the service of plans, the command line and the references ran: 201 passed, 1 failed (that stand-in); after its correction `test_start_checks.py` passed. The whole suite runs in the CI of the pull request.
