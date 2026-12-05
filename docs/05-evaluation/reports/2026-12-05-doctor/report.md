# Three Lines of `factory doctor`: Report

5 Dec 2026, written by the coding agent (Claude Code). Branch `wp/doctor`, made from `origin/main` at `1f4fbaf`, one commit. Not pushed: the handover is a bundle (section "Handover"). The first session under a Windows user of the agent's own (`factory-agent`, step D-5 of RC-003); the human was not there to answer, and every decision is in the section "Decisions".

## What the human should read first

1. **`factory doctor` has twelve lines now, nine before.** The three new ones: whether `FACTORY_ASSISTANT_API_KEY` is set, whether `ANTHROPIC_API_KEY` is set, and whether an ssh-agent holds keys. Only "set", "not set" and a number of keys are printed; no value, no fingerprint, no comment of a key. Two tests set dummy values and a dummy listing of `ssh-add -l` and search the plain and the JSON output for them.
2. **Two of the three lines can fail the command** (exit code 3, outcome `environment`): a set `ANTHROPIC_API_KEY`, with the warning that Claude Code then bills the API instead of the subscription, and an ssh-agent that holds a key (ADR-0005: the human key is never held unlocked by an agent). The line of `FACTORY_ASSISTANT_API_KEY` only reports. If the human wants the two as warnings that do not fail the command, that is a one-word change each (section "Decisions").
3. **The draft ADR-0012 got one sentence** at point 2 ("The factory neither reads nor sets it"): `factory doctor` says whether the variable is set and reads no value. Without it the check would contradict the decision the day it is accepted. The ADR is a draft; no accepted record was touched.
4. **Under the new user, two things did not work as before**: Docker refuses to mount the agent's clone, so the tree is piped into the container; and the agent's image holds no Python environment, so one is made in the container. Both are in the section "What did not work as before under this user", with what was done instead.
5. **Nothing was run against GitHub, no key of a person was used**, and `ssh-add -l` under this user reports that no agent can be reached, as section 8 of the guide for the Windows user expects.

## What was built

`factory doctor` in a project folder prints, among its twelve lines:

```
FACTORY_ASSISTANT_API_KEY (value not read)  ok       not set: the assistant is off
ANTHROPIC_API_KEY not set                   ok       not set
no key in an ssh-agent                      ok       no ssh-agent can be reached
```

With both variables set and an agent that holds two keys the three lines read `set: the assistant of the command center is on` (ok), `MISSING  set: Claude Code bills the API with it instead of the subscription; remove it, the factory never needs it` and `MISSING  an ssh-agent holds 2 keys; every process of this user could use them`, the command exits with 3 and the line `Next:` says what to repair first. `factory doctor --json` carries the same three checks in `data.checks`; the schema of `doctor` is unchanged (a check is a name, `ok` and a detail).

Files:

| File | Change |
| --- | --- |
| `src/factory/cli/commands.py` | the two names of the variables; `key_variable_checks()` (reads whether each variable is set, never into the detail); three lines in `doctor` |
| `src/factory/cli/key_agent.py` | new: `ask()`, the thin edge that runs `ssh-add -l`; `check()`, the pure reading of its exit code (0 keys listed, 1 agent without keys, 2 no agent, None cannot be run) |
| `tests/security/test_rights.py` | the inspection "nothing in the factory asks a key agent" (SR-006, SR-007) allows `key_agent.py` as its third file, with the reason (point 2 of "Decisions") |
| `tests/unit/test_cli.py` | `test_doctor_says_whether_the_key_variables_are_set_and_never_a_value` (SR-046, IR-020) and `test_doctor_counts_the_keys_an_ssh_agent_holds_and_shows_no_fingerprint` (support, ADR-0005); the two existing tests of `doctor` count twelve lines and know the three names |
| `tests/helpers/cli_project.py` | every test of the command line starts with the two variables unset and with an `ssh-add` that reaches no agent, so the suite does not depend on the machine it runs on |
| `docs/03-architecture/spec/command-line.md` | the row of `factory doctor` names the three checks (not reviewed) |
| `docs/03-architecture/adr/ADR-0012-assistant-access.md` | one sentence at point 2 of the proposed decision (point 3 above) |
| `README.md` | "nine lines" became "twelve lines", with the three named |
| `docs/ai-use-log.md`, `docs/05-evaluation/reports/README.md`, this report | the records of the session |

## Decisions

- **The warning does not name Claude Code in the code.** The inspection of IR-001 and CR-023 (`tests/conformance/test_core_boundary.py`) fails any module of the core that names an agent executable, also in a string or a comment; the first run of the suite found the word in the detail text. The line now says "the coding agent on this machine bills the API with it instead of the subscription", as the comment in `assistant.py` already does. The documents name Claude Code.
- **`ssh-add` lives in a module of its own, named in the inspection of the rights.** `test_nothing_in_the_factory_holds_a_path_to_a_human_key_or_asks_a_key_agent` (SR-006, SR-007) fails any file under `src` or `tools` that holds the word `ssh-add`, except two files it names with their reason; and the test CL-07 (SR-006) fails the word in `commands.py`. The first run of the suite found both. The check was moved into `key_agent.py`, which does nothing but ask for the count, and that file is now the third one the inspection allows, with its reason in the comment. `check_devcontainer.sh`, already allowed, asks the agent the same way. **This widens a security inspection by one file and is for the human to look at.** The alternative, no call of `ssh-add`, cannot tell whether an agent holds keys.
- **"Set" means not empty.** An empty variable counts as not set, as `factory serve` reads the key of the assistant (`access_from_environment`: an empty value is no key).
- **The value is never in a variable of the program that reaches the output.** `key_variable_checks` keeps only a boolean of each variable; the detail texts are fixed strings. The test proves the output, not the code.
- **A set `ANTHROPIC_API_KEY` fails the check.** The README, the handbook of the command center and the draft ADR-0012 all say "do not set it"; a line that fails and a `Next:` that says "remove it" is the form `doctor` has for every other gap. The task spoke of "a warning": it is in the detail text. To make the check never fail, change `not claude_code` to `True` in `key_variable_checks`.
- **A key in an ssh-agent fails the check**, for the same reason: ADR-0005 forbids the human key in an agent, and the guide of the Windows user (section 8) expects that no agent can be reached. Only the number of keys is told, because the listing of `ssh-add -l` holds fingerprints and the comments of keys, which may name a person or a machine. To make the check never fail, change `False` to `True` in `ssh_agent_check`.
- **An `ssh-add` that cannot be run or reaches no agent is ok**, with a detail that says which of the two it was. Exit code 2 is "no agent" for OpenSSH on Linux and on Windows alike; exit code 1 is an agent that holds no key.
- **The names of the checks say what ok means**: `ANTHROPIC_API_KEY not set` and `no key in an ssh-agent` are ok when true. The first line, `FACTORY_ASSISTANT_API_KEY (value not read)`, is ok in both states, because the assistant may be on or off.
- **The three lines stand between the two key files and the project**, so the environment is read first and the project last, as before.
- **The requirement of the tests.** The test of the variables names SR-046 (the key is never written to a log, a file, a record or a report; `doctor` writes "set") and IR-020 (the command line). The test of the ssh-agent is `support`: no requirement row names the agent; ADR-0005 does.
- **One commit**, as the task asked, with the whole suite before it.

## What is uncertain or not done

- `key_agent.ask`, the edge that runs `ssh-add`, has no test of its own, like `tool_version` in `commands.py`; the reading of its result has four. In the container `ssh-add -l` returned exit code 2, and under the user `factory-agent` on Windows as well.
- The test helper now patches `key_agent.ask` for every test of the command line, so no test runs the real `ssh-add`. A machine with an agent that holds keys is therefore not seen by the suite, only by `factory doctor` itself.
- Whether a set `ANTHROPIC_API_KEY` and a key in an agent should fail the command or only warn is the human's call (points 3 and 4 of "Decisions").
- The sentence added to the draft ADR-0012 is one of a proposed record and has no approval; it should be read with RC-009.
- Not checked by a human. Not run on the human's machine.

## What did not work as before under this user

| What | Found | Done instead |
| --- | --- | --- |
| Docker and the clone | `docker run -v C:\Users\factory-agent\AI-Software-Factory:/w` fails with `CreateFile ...: Access is denied` (Docker Desktop shares files with the rights of the user who runs it, not of `factory-agent`). The daemon itself answers, `docker build` and `docker run` without a mount work. | The working tree is piped into a running container: `git ls-files -co --exclude-standard -z \| tar --null -T - -cf - \| docker exec -i wp-doctor tar -x -C /w`, once per test run; `.git` stays outside, so `tools/check_protected_files.py origin/main HEAD` ran on Windows with the Python of the user |
| The agent's image | the image `factory-agent-own:a1` of 25 Nov is present but holds no `/home/vscode/.venv`: the environment is made by the `postCreateCommand` of the devcontainer, not by the image. A new image `factory-agent-doctor:wp` was built from `.devcontainer/Dockerfile` (about one minute, every layer cached). | `python -m venv /home/vscode/.venv && pip install -e ".[dev]"` once in the container, as the `postCreateCommand` does; `tools/check_packages.py` says `ok`; the suite runs as the user `vscode`, as in CI |
| Git Bash and container paths | `docker exec -w /w` fails with `Cwd must be an absolute path`: Git Bash rewrites `/w` to `W:` before Docker sees it (not the user's fault, but new in this setup) | `MSYS_NO_PATHCONV=1` before every `docker` call |
| Line endings | the clone showed 345 changed files at the start, every one a CRLF copy of an LF file: `core.autocrlf=true` in the Git of `Program Files`, `false` in the clone, and the files were written with the global setting | `git checkout -- .` after the fetch restored every file; `git diff --ignore-all-space` had shown no other change |
| Paths | the agent's clone is `C:\Users\factory-agent\AI-Software-Factory`, not `AI-Software-Factory-agent` next to the human's clone as section 1 of the development workflow and rule 9 of `AGENTS.md` say. The folder lies in the home of `factory-agent` and no other clone was reached. | nothing; the two documents should be brought up to date by the human (both name the folder, neither is a decision record) |
| Python on Windows | Python 3.14 and 3.12 are installed for all users, with no `pytest` and no dependency of the project for this user | nothing new was installed; `py_compile` of the changed files ran with the Python of the user, every test in the container |
| actionlint | not on Windows for this user | ran in the container, on the workflows of this repository and on the shipped ones |
| GitHub | no `gh` login, no credential helper: `git -c credential.helper= fetch origin main` works for this public read | nothing to do |
| ssh-agent | `ssh-add -l` says `Could not open a connection to your authentication agent`, exit code 2 | as section 8 of the guide expects |
| The handover folder | `C:\factory-handover` exists and was empty | the bundle was written there (section "Handover") |

## Checks

Whole suite in a container of the agent's own, image built from `.devcontainer/Dockerfile`, run as the user `vscode` on the tree that was committed:

| Check | Output |
| --- | --- |
| `python -m pytest`, first run (before the two decisions above) | 3 failed, 1427 passed, 15 skipped, 42 deselected in 11:50: the inspection of IR-001 found "Claude" in `commands.py`; the inspection of SR-006 and SR-007 and the test CL-07 found `ssh-add` there |
| `python -m pytest`, second run, on the tree that was committed (run before this cell was filled in) | 1430 passed, 15 skipped, 42 deselected in 11:49, exit 0. A run of this tree before it was stopped by the agent's own tooling for low memory of the host (3.7 GB free of 32); the suite was then started inside the container with its output in a file there and a memory cap of 3 GB for the container |
| `actionlint .github/workflows/*.yml src/factory/project_files/.github/workflows/*.yml` | exit 0, no finding |
| `python tools/check_protected_files.py origin/main HEAD` (on Windows) | `protected-files: no finding.`, exit 0 |
| `python tools/make_gate_script.py --check` | `ok`, exit 0 |
| `python tools/check_packages.py` | `ok`, exit 0 |
| the delete pass | read twice; the `environ` parameter of `key_variable_checks` was taken out before the first run |

## Diff size

11 files, about 230 lines added and 12 removed against `origin/main`, of them about 55 lines of code, 60 of tests and the rest documents and this report.

## Handover

Created in this session:

```
git bundle create C:\factory-handover\wp-doctor.bundle origin/main..wp/doctor
```

The human runs, in the own clone:

```
git fetch C:\factory-handover\wp-doctor.bundle wp/doctor:wp/doctor
git push -u origin wp/doctor
```

Then the pull request from `wp/doctor` to `main`, with this report as its description.
