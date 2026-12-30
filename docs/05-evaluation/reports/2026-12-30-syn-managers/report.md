# Report: The Managers (FR-197, FR-198, FR-199, SR-059, SR-060)

Package 2 of the SYNAPT run, 30 Dec 2026, branch `wp/syn-managers`, started from `wp/syn-catalog` at 52971db.

## 1. Read first

1. You can ask the General Manager and the Operations Manager a question, in the terminal and over the server. The pages come later (packages 6 to 8).
2. No real model was called. Every test replaces the model. How good the answers are is not known yet.
3. A manager can prepare an action. It is a file on your machine. Nothing runs it: you open it and confirm the ordinary action.
4. In the command center, "Approve the states" and "Approve the plan" now name the commit you read. If a state changed since, the core refuses (second commit, section 8).
5. A project that is not `open` can send nothing to a model. There is no exception yet: the frame has no field that names a provider (ADR-0026, point 5).

## 2. What was built

| Part | What it does |
| --- | --- |
| `application/managers.py` | one conversation for both managers; `GENERAL` and `OPERATIONS` are two small definitions |
| `application/manager_tools.py` | the closed list of tools: read-only entries of the catalog, and `prepare` |
| `application/manager_reach.py` | which projects a manager may read; name, state and counts of the others |
| `application/manager_text.py` | takes foreign commands out of an answer; checks the sources |
| `application/prepared.py` | prepared actions and their state |
| `application/manager_state.py` | the files on this machine, and the meter |
| `model_access.py` | the call of the provider, shared with the assistant (moved out of `center/assistant.py`) |
| `center/conversations.py` | what the page reads, and the environment of the process that answers |
| `docs/.../command-center/` | contract, one schema, 9 fixtures of the conversation, 26 of its actions |

## 3. How to try it in the terminal

Set `FACTORY_ASSISTANT_API_KEY` to a key with a spending limit. This sends data of your open projects to the provider and costs money.

```
echo What waits for me? | factory gm ask
factory gm show
factory gm new
factory ops ask --file question.txt --project <folder>
factory ops show --project <folder>
factory gm dismiss PRA-…
factory ops dismiss PRA-… --project <folder>
```

Without the key, `ask` refuses with `manager_not_configured` and sends nothing. `factory serve --mock` answers the suggested questions without a key.

The model is that of the assistant. To choose another one, write `manager_model = "<name>"` in `config.toml`.

## 4. What is sent to the provider

Sent:

- the instruction of the manager and the list of its tools
- your question, and at most ten earlier questions with their answers
- the answers of the read-only actions the model asks for: `overview`, `inbox`, `workflow`, `chain`, `plan list`, `plan status`, `use`, and the drafts; for the General Manager also the list of projects and the open proposals

Taken out before: paths of this machine and everything with the form of a secret. One tool answer has at most 60,000 characters.

Never sent: a key, the configuration, code, the code graph, anything from GitHub.

Of a project that is not `open`, the General Manager sends the name, the state and the counts of what waits. The Operations Manager of such a project sends nothing and refuses with `project_not_open`. The tests look at the captured request for marker strings of a restricted project.

## 5. The limits, and where they are enforced

| Limit | Where |
| --- | --- |
| no key, no GitHub login, no page token in the process | its environment is built from a list of names; the configuration is loaded without paths of keys |
| no other tool, action, project or subject | closed lists; anything else is an error for the model and writes nothing |
| no foreign command in an answer | the core takes it out and writes `[removed: no command of the action catalog]` |
| no invented source | a source is a link only if the core finds the identifier; an unknown one is named "Not in the records" |
| nothing of project B in project A | one folder per project, and one project per process |
| a prepared action is no approval | no command and no route runs one; a test looks that neither the gate nor the checks of the core know the files |
| a text for a project comes from that project alone | the General Manager prepares no intent and no answers once the conversation read another project (ADR-0027) |

Prompt injection is tested with a model that obeys the injected text: approve, merge, an action outside the catalog, another project. None gives such an action.

At most 8 rounds of reading and 3 prepared actions per answer. A bound on cost does not exist, as ordered. `gm run` keeps its own bound; its test exists.

## 6. Files on this machine

Under `%USERPROFILE%\.factory\`: `general-manager\` for the General Manager, `operations-manager\<clone>\` for each project. In each: `conversation.yaml`, `prepared\PRA-….yaml` and `use.jsonl`. All are safe to delete.

`use.jsonl` holds time, model, tokens and rounds, no text. The meter of the day reads it, so it stays right after a new conversation. Where the price of a model is not known, the cost is null, and the meter says how many answers have no estimate.

## 7. What package 3 must do for `project-create`

1. Add an entry to `CATALOG` with `prepared_by=(GENERAL_MANAGER,)`. Its route must not begin with `/v0/projects/{project}/`. Its first input with a pattern must be the new name.
2. Nothing in the engine changes. The subject is a name no registered project has; once it is registered, the prepared action is out of date. A test does this with a stand-in entry.
3. Change `test_the_actions_open_to_a_manager_are_the_first_scope` and the mock answer `action.create.askGeneralManager.json`.

An action of a project needs one more line: how the core finds its subjects, in `SUBJECTS` of `prepared.py`.

## 8. An approval names what was shown (second commit)

This closes contradiction 6 of ADR-0025. `approve task` and `approve plan` have a new option `--shown COMMIT`, made like `--draft-head`. The core compares the states at that commit with the states now. If one differs, it refuses with `states_moved` and signs nothing. A commit that changed none of the states does not matter.

The page always sends it: the commit is now in the path of the two routes, and the dialog shows it as "Read at the commit". The terminal without the option works as before. The signing and the gate are not touched.

## 9. Decisions

1. The questions have their own count of five per minute, so that a conversation uses up no approval.
2. One question at a time per conversation. A second one gets `job_running`.
3. `draft-list` and `draft-show` are in the catalog without a command, because the page reads the drafts and no command does.
4. An Operations Manager is a role above the team, like the General Manager. No plan ever picks it.
5. An answer that read a project which is no longer open is not sent again.
6. The environment has no proxy variables and no `APPDATA`. If you reach the internet over a proxy, a question over the server will fail; the terminal works.
7. The command in the dialog of an approval stays short, without `--shown`. That is the form for the terminal.

## 10. Open

- The six new POST routes have no control on the page. The test names them in `WAITS_FOR_ITS_PAGE` and fails when the list is stale.
- "Ask for a plan draft" has no operation in the core, so no manager can prepare it.
- An intent that a manager wrote is not marked as such in the draft (ADR-0016 has no field for it). The person who confirms it is the author.
- A command that is written in an unusual way can stay in an answer as text. It cannot run anything.
- In the terminal, the process has the environment of the terminal. The core loads no key from it, but other variables are there.

## 11. Checks

In the agent's own container.

| Check | Result |
| --- | --- |
| whole unit suite | 3770 passed, 18 skipped, 1 failed, in 10 min 30 s. The one failure, `test_cl07`, reads the source and expects a docstring of one line. Corrected; `test_cli.py` and the tests of the two commands ran again and passed. The whole suite was not run a second time |
| `test_managers.py`, `test_manager_routes.py`, `test_states_shown.py` | 56, 8 and 11 passed, in the suite |
| page tests (`npx vitest run`) | 340 passed, 9 files |
| `tsc --noEmit`, `npm run build` | no error |
| `make_page_actions.py --check` | ok |
| `make_gate_script.py --check` | ok |
| `check_packages.py` | ok |
| `check_protected_files.py origin/main HEAD` | no finding, exit code 0 |
| `actionlint` | not run; no workflow changed |

## 12. Size

114 files, about 7,450 lines added and 260 removed, without this report. This is far over 400. About 5,200 lines are the contract, its fixtures and generated schemas, 730 are tests, and 1,475 are code of the core, the server, the page and the tools. One conversation for two managers cannot be delivered in halves: without the limits it must not run, and without the contract the pages cannot start.
