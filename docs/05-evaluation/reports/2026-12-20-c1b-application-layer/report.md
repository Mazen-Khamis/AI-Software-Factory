# C.1b-1: one layer of application functions for CLI and server (FR-195)

Branch `wp/c1b-application-layer`, from `main` at 7e96445 (after "Owner: accept RC-018", #122, and #123). Two commits: step 1 moves what CLI and server share; step 2 adds the operations and makes the commands thin.

## 1. Read first

1. **No change of behaviour that a check can see.** All 1050 lines of the help pages and every schema under `schemas/cli/` are as on main. The suite as the CI runs it passes with the counts of main plus the 11 new tests. `factory serve --mock` answers 200 and prints the same start lines as main.
2. **The import cycle is gone, with one deviation from the brief.** `factory.center` imports no `factory.cli`, and `factory.application` imports neither interface. `factory.cli` imports `factory.center` in one module only, `cli/commands/center.py`. That module imports `center.server` for `factory serve` and also `center.export` for `factory export`. The brief allowed the server start only. `export` writes the static snapshot of the center and has always lived there, so I kept it beside `serve` (decision 3). The test of FR-195 allows exactly these two.
3. **The server no longer runs the code of the CLI.** On main, `center/adapters.run_command` called `factory.cli.app.answer` in its own process. Now it calls the same application function the CLI command calls, through the table `OPERATIONS`. A test proves for each entry that the CLI and the server reach the very same function. The two decision routes of IR-028 still start `python -m factory.cli approve change … --session` (or `reject`) in a process of their own, unchanged (RC-018, section 8, point 3).
4. **Tests had to change** (section 3, decision 6), because the seams they patch moved. Tests now patch `factory.application.seams.X` where they patched `factory.cli.commands.X`. No assertion about behaviour was weakened. Two test changes need a look:
   - the stand-in of the decision route in `test_decision_route.py`;
   - the `cl07` scan in `test_cli.py`, which now reads the operations in `factory.application` as well.
5. **Accepted ADR-0014 and ADR-0021 name old paths.** They are not changed, as rule 3 requires (section 4).

## 2. What was built

### The new modules

`src/factory/application/` is one module per group of `cli/commands/`, plus the shared parts. Each operation takes a `Context` and typed arguments and returns a `Result`, or raises a domain error of `application/errors.py`. It prints nothing, parses no argv and knows no output format.

The table gives line counts, then the functions; a name with `_` is private.

| Module | Lines | Functions |
| --- | --- | --- |
| `context.py` | 215 | `Context` (the old CLI `Session` without the output), `Result`, `Silent`, `names_a_project`, `resolve`, `READING`, `NEXT_ORDER`, `_now`, `_time`, `_first_step`, `_task`, `_plan_id`, `_epoch` |
| `seams.py` | 70 | `sleep`, `new_clock`, `stdin_is_terminal`, `package_scanner`, `github_of`, `tool_version`, `_role_adapter`, `draft_platform`, `STATUS_ROWS`, `TEST_ADAPTER` |
| `keys.py` | 92 | `_with_key`, `_person_present`, `_open_session`, `_approving_key`, `_rejecting_key`, `_session_only`, `_forbidden_credentials` |
| `recording.py` | 216 | `records_of`, `unpushed`, `push_if_ahead`, `states_to_approve`, `approve_states`, `approve_change`, `merge_change`, `merge_owner_change`, `controller_of`, `adapter_name`, `_write`, `_human`, `_merged_owner_change`, `_pushed_or_not`, `_decide_command` |
| `answer.py` | 134 | `translate`, `interrupted`, `failed`, `completed`, `as_json`, `project_of`, `answer`, `SCHEMA`, `NEXT_AFTER`, `NOT_SIGNED` |
| `read.py` | 126 | `inbox`, `status`, `workflow`, `overview`, `graph`, `portfolio`, `chain`, `use`, `roles_catalog`, `collect`, `use_rows` |
| `plan.py` | 228 | `approve_plan`, `approve_plan_states`, `plan_status`, `plan_list`, `plan_pause`, `plan_resume`, `plans_data` |
| `plan_work.py` | 226 | `plan_run` and its helpers for grades, reviews and role runs |
| `intent.py` | 268 | `intent`, plus the drafting, merge and signing helpers of a draft |
| `task.py` | 292 | `approve_task`, `run`, `resume`, `verify`, `Follower`, `step_lines`, `follow_agent`, `follow_verification` |
| `change.py` | 255 | `approve_change_command`, `reject`, `decide`, `merge`, `merge_owner`, `decide_blocker`, `reject_change`, `DECISIONS` |
| `session.py` | 119 | `session_open`, `session_status`, `session_close` |
| `gm.py` | 78 | `gm_schedule`, `gm_run`, `gm_proposals`, `gm_dismiss` |
| `projects.py` | 56 | `projects_add`, `projects_list`, `projects_remove` |
| `setup.py` | 255 | `doctor`, `init`, `shipped`, `key_variable_checks`, `shipped_lines`, `shipped_checks` |
| `scrub.py` | | `scrub`, `scrubbed`, `REPLACED`, taken from `cli/output.py` |

These modules moved unchanged from `src/factory/cli/` in step 1: `config`, `guard`, `views`, `activity`, `workflow`, `registry`, `portfolio`, `plan_run`, `init_run`, `key_agent` and `errors`.

- `errors` keeps the domain errors. The exit codes stay in `cli/errors.py` (`EXIT_CODES`), since they are the CLI's business.
- `init_run` now reports through `context.report`.

### What is left in the CLI

`cli/commands/` has 633 lines in all. Its largest module is `read.py`, at 171 lines. It used to hold `_shared.py` (648 lines) and `task.py` (607 lines).

- Each command parses its arguments, calls its operation and formats the result: tables and trees, and closing lines that come only from the result.
- `_shared.py` (31 lines) holds `Session(Context)`. It is a `Context` with `out` and with the `Output` as its report.
- `center.py` holds `serve` and `export`.
- `setup.py` keeps `confirm` and the display of the plan of `init`.

### Running it

```text
python -m pytest -q -n auto tests/unit/test_application_layer.py   # FR-195
factory serve --mock                                               # /, /next/, /v0/portfolio
```

### Import graph between the parts

The graph was computed from every `import` of `src/factory`. Core means the modules directly under `src/factory`.

| Edge | On main (7e96445) | On this branch |
| --- | --- | --- |
| center → cli | `center.adapters` → `cli`, `cli.errors`, `cli.output`; `center.export` → `cli`, `cli.output` | none |
| cli → center | `cli.commands.read` → `center` | `cli.commands.center` → `center` (`server`, `export`) |
| center → application | – | `adapters`, `export`, `server` |
| cli → application | – | 28 imports |
| application → cli or center | – | none |
| core → cli | `draft` → `cli`; `general_manager` → `cli.config`; `project_init` → `cli.config` | none |
| core → application | – | `draft` → `application` (views); `general_manager` and `project_init` → `application.config` |

### Every moved name

A name is listed with its new module. A name the CLI also keeps as a thin command is marked "(thin command kept)". The list was computed by comparing the top-level names of main with those of the branch.

**From `cli/app.py`:**
- To `application/answer.py`: `SCHEMA`, `NEXT_AFTER`, `NOT_SIGNED`, and `_translate`, now `translate`.
- `answer` stays, and uses the module.

**From `cli/commands/_shared.py`:**
- To `context.py`: `_CODE`, `_FULL`, `_SHORT`, `_NAMES`, `_now`, `_time`, `Result`, `NEXT_ORDER`, `READING`, `names_a_project`, `_first_step`, `resolve`, `_task`, `_plan_id`, `_epoch`. `Session` became `Context`; `Session` stays in the CLI as a subclass.
- To `seams.py`: `sleep`, `new_clock`, `stdin_is_terminal`, `package_scanner`, `github_of`, `_role_adapter`, `TEST_ADAPTER`.
- To `keys.py`: `_with_key`, `_person_present`, `_open_session`, `_forbidden_credentials`.
- To `recording.py`: `CREDENTIAL_VARIABLE`, `REMOTE`, `STILL_OPEN`, `records_of`, `unpushed`, `push_if_ahead`, `_write`, `_human`, `states_to_approve`, `approve_states`, `approve_change`, `merge_change`, `merge_owner_change`, `controller_of`, `_decide_command`, `_merged_owner_change`, `_pushed_or_not`, and `_adapter_name`, now `adapter_name`.
- To `intent.py`: `_draft_to_merge`, `_merge_draft`, `_sign_merged_draft`.
- To `plan.py`: `_plan_data`, `_team_rows`, `_review_rows`, `_attempt_row`, and `_plans_data`, now `plans_data`.
- To `answer.py`: `interrupted`.

**From `cli/commands/task.py`:**
- To `application/task.py`: `RUNNING`, `step_lines`, `follow_agent`, `follow_verification`, `_run_of`, `_blocker_text`, `_after_a_refused_start`, `_next_of_phase`, `Follower`, `_follow`, `_followed`, `_earlier_attempt`, `approve_task`, `run`, `resume`, `verify` (thin command kept).
- To `change.py`: `DECISIONS`, `decide_blocker`, `reject_change`, `_after_a_refused_change`, `_change_data`, `_not_paused`, `_is_local`, `_after_refused_merge`, `approve_change_command`, `reject`, `decide`, `merge` (thin command kept), and `_merge_owner`, now `merge_owner`.
- To `keys.py`: `_approving_key`, `_rejecting_key`, `_session_only`.

**From `cli/commands/plan.py`:**
- To `plan.py`: `approve_plan_states`, `_approve_plan_draft`, `_failed_role_runs`, `_plan_control`, `approve_plan`, `plan_status`, `plan_list`, `plan_pause`, `plan_resume` (thin command kept).
- To `plan_work.py`: `_role_credentials_present`, `_grade_one`, `_reviewed`, `_perform_role`, `_role_access`, `_waits`, `plan_run` (thin command kept).

**From `cli/commands/intent.py`:**
- To `intent.py`: `_intent_text`, `_answer`, `_run_draft_job`, `_draft_job_reason`, `_intent_result`, `_show_redraft`, `_approve_draft`, `intent` (thin command kept).
- To `seams.py`: `draft_platform`.

**From `cli/commands/read.py`:**
- To `read.py`: `collect`, `use_rows`, `_kept`, `inbox`, `status`, `workflow`, `overview`, `graph`, `portfolio`, `chain`, `use`, `roles_catalog` (thin command kept).
- To `seams.py`: `STATUS_ROWS`.
- To `cli/commands/center.py`: `export`, `serve`.

**From `cli/commands/session.py`:**
- To `session.py`: `_session_data`, `session_open`, `session_status`, `session_close` (thin command kept).

**From `cli/commands/gm.py`:**
- To `gm.py`: `GM_SCHEDULE`, `gm_run`, `gm_proposals`, `gm_dismiss` (thin command kept).

**From `cli/commands/projects.py`:**
- To `projects.py`: `projects_add`, `projects_list`, `projects_remove` (thin command kept).

**From `cli/commands/setup.py`:**
- To `setup.py`: `WARNING`, `key_variable_checks`, `shipped_lines`, `shipped_checks`, `_role_credential_checks`, `_public_key`, `_github_or_none`, `_perform_steps`, `_init_data`, `doctor`, `init`, `shipped` (thin command kept).
- To `seams.py`: `tool_version`.

**From `cli/output.py`:**
- To `scrub.py`: `REPLACED`, `scrub`, `scrubbed`.
- `output` imports them back, so `output.scrub` and `output.SECRETS` still work.

**Still importable from `factory.cli.commands`:** the names `tools/owner/*.py` use, among them `records_of`, `approve_change`, `step_lines`, `follow_verification`, `github_of`, `shipped_lines` and `controller_of`. Nothing in `tools/owner` had to change in step 2.

## 3. Decisions I took

1. **Reports during an operation.** An operation shows what it does while it runs through the report port of its context: `note`, `show` and `waiting`. Examples are what will be signed, before it is signed, and the waiting line of a run. These messages must appear during the call, not after it, so they cannot be part of the result.
   - The CLI passes its `Output` as the port.
   - The server passes `Silent`.
   - Tables and closing lines made only from the result moved into the CLI formatters.
2. **`Result.shown`.** This is a field for lines that only the CLI prints after the result, such as the review waits of `plan run` and the lines of `shipped`. It is not part of the JSON, so `--json` is unchanged.
3. **`factory export` imports `center.export`** from `cli/commands/center.py`, next to `center.server`. The alternative was to move the snapshot writer to the application. It renders the frontend's files and belongs to the center, so I kept it there. The FR-195 test allows exactly `factory.center.server` and `factory.center.export`, and only in that module.
4. **The core imports the application.** `draft.py` uses `views`, and `general_manager.py` and `project_init.py` use `config`. On main these imported `factory.cli`. The inversion is older than this package and is now smaller: the core no longer reaches the CLI. Moving `config` and `views` into the core would be a larger change than this package, so it is left open.
5. **The server's configuration error.** If `config.load` fails in `run_command`, the server answers with the same JSON error object the CLI writes. Before, it got that object from `app.answer`.
6. **The test changes:**
   - **Seams.** `commands.X` became `seams.X` in 11 files, and the dotted path in `test_plan_run.py` was updated. `confirm` stays a seam of `factory.cli.commands`, because it asks on the terminal.
   - **`translate`.** `test_cli.py` and `test_gh_arguments.py` use `answer.translate` and `answer.NEXT_AFTER` instead of `app._translate` and `app.NEXT_AFTER`.
   - **The GM guard (from #121).** `test_general_manager.py` now replaces `_with_key`, `_person_present`, `_approving_key`, `_rejecting_key` and `_session_only` in every loaded `factory.*` module that holds them, `gm.py` included. On main it patched them on `factory.cli.commands` only.
   - **Decision route stand-in.** The in-process stand-in in `test_decision_route.py` used `adapters.run_command`, which no longer handles approve and reject. It now calls the CLI's `app.answer` with the same words. The route itself, a subprocess, is unchanged and still tested.
   - **`cl07`.** The scan in `test_cli.py` now reads the command modules and the operations of `factory.application`. Like before, it leaves out the support modules (`key_agent` and the others moved in step 1). It still finds exactly the six functions that take the human key.
   - **The boundary guard.** `test_read_only_boundary.py` forbids `seams.github_of`, the one place it is looked up now.
7. **Docs.** `ARCHITECTURE.md` gets one row for the application and two lines in the picture. `core-mapping.md`, `verification.schema.json` (an `x-source` note only) and `installed-package-trust.md` name the new paths. `docs/ai-use-log.md` is not touched.

## 4. Uncertain or not done

- **Accepted ADRs.** ADR-0014 names `src/factory/cli/guard.py` and `commands.py`, and ADR-0021 names `cli/portfolio.py`. Rule 3 forbids me to change them. Suggested wording for the owner:
  - in ADR-0014, "`src/factory/application/guard.py`; the function `_with_key` in `src/factory/application/keys.py`";
  - in ADR-0021, "`src/factory/application/portfolio.py`".
- **`plan_work.py` and `plan.py`** split `plan` into two modules (226 and 228 lines). Without the split, `plan.py` would be about 450 lines.
- **`application/views.py` (505 lines)** is over the 300-line aim. It moved unchanged in step 1 and splitting it was not in the brief. `center/assistant.py` (432 lines) and `cli/app.py` (370 lines) were not in scope either.
- **No linter runs in the CI.** I ran pyflakes by hand. Its only remaining findings are the deliberate re-exports in `cli/commands/__init__.py` and `cli/output.py`.
- **Not split here:** a few application functions are still over 30 lines. The longest are `plan_run`, `init` and `intent`, which were also long before the move.

## 5. Checks

All checks ran in container `fu1` (Python 3.12), from `.devcontainer/Dockerfile`.

| Check | Result |
| --- | --- |
| Suite on main before the package | 1945 passed, 15 skipped |
| Suite on this branch, without the new file | 1945 passed, 15 skipped |
| Suite on this branch, as the CI runs it | 1956 passed, 15 skipped (1945 of main plus 11 new) |
| New tests (`test_application_layer.py`) | 11 passed: 3 import checks and 8 operations of the server |
| `--help` of every subcommand against main | `diff` empty (1050 lines) |
| `tools/make_cli_schemas.py` into a temporary folder against `schemas/cli/` and main | `diff -r` empty for both |
| `factory serve --mock` | `/` 200, `/next/` 200, `/v0/portfolio` 200, `/v0/overview` 200; start lines as on main |
| `actionlint` (both workflow folders) | exit 0 |
| `tools/make_gate_script.py --check` | ok, exit 0 |
| `tools/check_packages.py` | ok, exit 0 |
| `tools/check_protected_files.py origin/main HEAD` | no finding, exit 0 |
| Files with CRLF | 0 |

## 6. Diff size

Against main, with renames detected: 79 files, about 3,300 lines added and 2,780 deleted. Of those, about 1,790 lines have the same text on both sides, so they were moved code.

The new text is mainly:
- the thin CLI commands;
- the server's operation table;
- `answer.py`;
- the tests (about 190 lines).

The package moves most of the CLI into a new layer, which by its nature exceeds 400 lines. I kept it to two commits, so each can be read by itself: step 1 is pure moves and import rewrites, step 2 is the operations.
