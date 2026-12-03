# Command Center v0: Report

3 Dec 2026, written by the coding agent (Claude Code). Branch `wp/command-center-v0`, made from `origin/design/command-center-contract`, three commits on top of it. Not pushed. **Built on proposals:** the contract and Draft 5 of RC-003 are not approved, and no approved requirement names a command center in stage A.1. This text is also meant as the description of the pull request.

## 1. What the human should read first

1. **Mock mode shows the four screens; live mode shows little.** The server may call only reading commands that return JSON and never GitHub. That leaves `factory inbox` and `factory chain`. In live mode the inbox and the chain are complete as far as the command line delivers them; the overview shows one project with its waiting count; the project screen shows only the folder. Section 4 lists every field that is "not available".
2. **`factory serve` is not a subcommand of the specification.** `command-line.md`, section 4, and its test pin the list of subcommands. I left both unchanged and dispatch `serve` before the parser. If the command stays, it needs a row there, by the human's decision.
3. **Draft 5 of RC-003 is next to Draft 3 under `docs/07-optimization/`,** not under `docs/01-vision/` as the task says, because Draft 3 is there.
4. **Live answers do not conform to the contract's schemas in full.** The schemas require fields the core does not deliver (the traffic light, `derived.commits`, the project identifier). The server leaves them out instead of inventing a value. Either those fields become optional in the contract, or the core delivers them.
5. **Not tried against a real project.** Live mode ran against a project made by the test helpers. The screens were looked at as screenshots of the mock mode, in a headless browser, not by hand.

## 2. What was built, and how to run it

```
factory serve --mock          # the fixtures of the contract, no project needed
factory serve                 # the project of FACTORY_PROJECT, --project or the current folder
```

Both print the address, `http://127.0.0.1:8787/` (`--port` changes the port). Ctrl+C ends the server.

| Commit | Content |
| --- | --- |
| 1 | The skills `readable-code`, `factory-work-package` and `command-center-ui` under `.claude/skills/<name>/SKILL.md`, copied unchanged from the files loaded in the session. All three were loaded; none was skipped. |
| 2 | `docs/07-optimization/RC-003-stage-a1-draft-5.md`, one page, status proposed, approval cell empty. |
| 3 | The package `factory.center`, the frontend, the tests, the screenshots, this report, row 63 of the AI use log. |

The parts of step 3:

- `src/factory/center/resources.py`: pure functions from the `data` of a command to the `data` of a resource, and the envelope.
- `src/factory/center/adapters.py`: the mock adapter reads the fixtures; the live adapter starts `python -m factory.cli inbox|chain … --json` and nothing else.
- `src/factory/center/server.py`: the standard library's HTTP server, bound to `127.0.0.1`, with `GET` only. Routes: `/v0/overview`, `/v0/inbox`, `/v0/projects/{project}`, `/v0/projects/{project}/chains/{requirement}`, and the static files.
- `src/factory/center/static/`: `index.html`, `tokens.css` (the tokens of the skill, unchanged), `app.css`, `app.js` (routing and the states every screen shares), `shared.js` (fetch and the few elements), one module per screen.
- States: loading (a line while the resource is fetched), error (a panel with code, text and the next step), empty (each screen says what would appear), stale and partial (words in the top bar). In mock mode a row of links at the bottom opens the other fixtures of the screen (`?case=empty` and so on).
- Screenshots in [`v0-screenshots/`](v0-screenshots/): the four screens in the dark and the light theme, and three states (empty inbox, error, partial overview).

No new dependency. The server holds no key and no token.

## 3. Decisions I took

1. **Only `inbox` and `chain` are called.** `status` and `doctor` call GitHub; `use` was left out to keep the step small.
2. **A missing field is left out, and the frontend shows "not available".** A field that says "none" (`null`) is shown as a dash, so the two are told apart.
3. **The one project of a live server is addressed as `local`.** No command returns the identifier of the frame, and the server does not read the frame itself. Mock mode uses the identifiers of the fixtures.
4. **The outcome of a command is passed through.** An empty inbox answers `done`, as the command line does, not `nothing_to_do` as the fixture; the screen shows the empty state for both.
5. **Requests with another `Host` than `127.0.0.1` or `localhost` are answered with 403,** against a page of another site that points a name at the loopback address. Not asked for; three lines.
6. **Write methods are answered with 501 by the standard library,** because no handler for them exists. No code was written to refuse them.
7. **Mock mode needs the checkout:** the fixtures stay under `docs/` and are not copied into the package.
8. **The colour of a status word is chosen in the frontend** from a fixed list, as the terminal output does it; the word is always shown. The traffic light is never computed: it is shown only when the resource carries it.
9. **Support tests,** because no approved requirement names the command center.
10. **A theme can be forced with `?theme=dark` or `?theme=light`;** otherwise the system setting decides. Needed for the screenshots.

## 4. What is "not available" in live mode, and what is not done

| Screen | Not available | What would deliver it |
| --- | --- | --- |
| all | `project.id`, `repository`, `confidentiality` | the frame in the JSON of a command; the data exists in the frame, but no command returns it (not among M-1 to M-17) |
| all | `derived.commits`, `stale`, `partial` | M-10 of `core-mapping.md` |
| overview, project | the traffic light, the exceptions | M-3: the rules as code of the core |
| overview | runs, last activity, estimated cost | a `status` that does not call GitHub; `factory use` (not called in v0) |
| project | frame, requirements and tasks, runs, summary, graph | M-4; a local `status`; `factory overview` |
| inbox | `project`, `since`, `decision_by` per item | M-1, M-2 |
| chain | time and signature of each record; the graph form | M-5, M-6 |

On the project screen a field opens the chain of a requirement the human names, because no command lists the requirements.

Not done:

- No live updates, no graph, no assistant, no public view.
- Numbers are not right-aligned, and the contrast of the tokens was not measured.
- No test runs the JavaScript; the frontend was checked by screenshots only.
- Screenshots of every state in both themes, as the skill asks: eleven were taken, not all combinations.
- `HEAD` requests are answered with 501.

## 5. Checks

- **Whole unit suite** in a container of my own, built from `.devcontainer/Dockerfile` and removed afterwards: **1287 passed, 15 skipped, 42 deselected** (the integration tests), 10 min 40 s. That is the 1266 tests of the base branch and the 21 of `tests/unit/test_command_center_server.py`. The 15 skipped tests exist on Windows only or need a recorded bundle that does not exist yet.
- After the suite one text of the overview screen changed (a sentence of the empty state) and this report was written. The 88 tests of the two command center files were run again in a second container: `88 passed`.
- **The new tests:** each projection against the fixtures; the live adapter through the real command line against a test project, with no key, a `gh` that cannot be run, and the records branch unchanged afterwards; the server bound to `127.0.0.1`; no route accepts `POST`, `PUT`, `PATCH` or `DELETE`; every mock answer conforms to the contract's schemas; nothing outside the static folder is served.
- **actionlint 1.7.12** on `.github/workflows/tests.yml` and the three shipped workflows: exit code 0.
- **`tools/check_protected_files.py origin/main HEAD`:** `protected-files: no finding.`, exit code 0.
- `tools/make_gate_script.py --check`: `ok`. `tools/check_packages.py`: `ok`.
- Screenshots: Chromium 156 headless, installed in my own container only, against `factory serve --mock`.
- Not done: no integration test, no call of GitHub, no run against a real project, no push.

## 6. Diff size

Step 3: 29 files, 1,040 added lines and 1 removed, with this report; 11 of the files are screenshots. About 250 lines of Python, 245 of tests, 460 of frontend, 85 of report. Within the target of 800 to 1,500 lines. It is over the 400 lines of the skill because the task asks for a server, four screens and their tests in one step.

## Push

```
git -C C:\Mazen\Studium\Master\Projects\AI-Software-Factory-agent push -u origin wp/command-center-v0
```

🤖 Generated with [Claude Code](https://claude.com/claude-code)
