# wp/c1a-split-commands: commands.py Split into One Module per Group

Branch `wp/c1a-split-commands` from `main` at `a26e7af`, independent of `wp/c1-decision-drafts`. This is a pure restructuring with no change of behaviour.

## 1. What to read first

1. The second commit, not the first. The first is cut and paste only. The second is what makes the package run, and section 3 lists it line by line.
2. The ten names the tests replace with `monkeypatch.setattr(commands, …)` are now looked up on the package when they are called. Without this, a test's replacement would no longer reach the module that uses the name.
3. One test changed one line, a file path (section 5).
4. `_shared.py` and `task.py` are still over the 300 lines readable-code aims for (section 6).

## 2. What was built

`src/factory/cli/commands.py` (2535 lines) is now the package `src/factory/cli/commands/`:

| Module | Lines | Holds |
| --- | --- | --- |
| `__init__.py` | 111 | the docstring of the old module and the re-exports |
| `_shared.py` | 648 | what more than one group uses, and what fits no group |
| `setup.py` | 292 | `init`, `doctor`, `shipped` |
| `projects.py` | 59 | `projects add`, `list`, `remove` |
| `intent.py` | 211 | `intent`, `approve task --from` |
| `task.py` | 607 | `approve task`, `run`, `approve change`, `reject`, `decide`, `merge`, `merge owner`, `resume`, `verify` |
| `plan.py` | 433 | `approve plan`, `plan list`, `status`, `run`, `pause`, `resume` |
| `session.py` | 137 | `session open`, `status`, `close` |
| `read.py` | 278 | `inbox`, `status`, `chain`, `overview`, `portfolio`, `workflow`, `graph`, `use`, `roles`, `export`, `serve` |
| `gm.py` | 97 | `gm run`, `proposals`, `dismiss` |

`cli/plan_run.py` is imported unchanged by `plan.py`.

**How each function found its module.** Each subcommand was placed by the group the task names. Each helper went to the one group that uses it, directly or through other helpers. A helper used by more than one group went to `_shared.py`, together with everything it uses. Uses were read with Python's `symtable`, so a local variable never counts as a use of a module-level name; a first attempt that counted them put `run` into `_shared.py`, and it was redone. The only import from one group to another is `task.py` from `intent.py`: `approve task --from` is drafting, so `approve_task` reaches `_approve_draft` there. No import forms a cycle.

**Fits no group, so in `_shared.py`:** `interrupted` (what exists after Ctrl+C, for every subcommand), `READING`, `REGISTRY`, `spans_registry`, `names_a_project` and `registry_line` (which subcommands read which projects; `app.py` uses them).

**Placed by content, because nothing inside the module uses them:** `step_lines`, `follow_agent` and `follow_verification` went to `task.py`; `use_rows` and `collect` went to `read.py`. The owner's tools and the tests use them.

**The 78 names re-exported by `__init__.py`**, each taken from `factory.cli.commands` today by `app.py`, a test or a script of `tools/owner`:

```
_approving_key _role_adapter _with_key API_BILLING_KEY_VARIABLE approve_change approve_change_command approve_plan
approve_states approve_task ASSISTANT_KEY_VARIABLE chain collect confirm controller_of decide decide_blocker DECISIONS
doctor draft_platform export factory follow_agent follow_verification github_of gm_dismiss gm_proposals gm_run graph
inbox init intent interrupted merge merge_change merge_owner_change new_clock overview package_scanner plan_list
plan_pause plan_resume plan_run plan_status portfolio projects_add projects_list projects_remove READING records_of
registry registry_line reject reject_change resolve Result resume roles_catalog run serve Session session_close
session_open session_status shipped shipped_checks shipped_lines sleep spans_registry status STATUS_ROWS
stdin_is_terminal step_lines tool_version unpushed use use_rows verify workflow
```

`factory` (the package, for `commands.factory.adapters`, which a test replaces) and `registry` (the module, which `app.py` reads as `commands.registry`) are module objects. No import outside `cli/` changed.

## 3. The two commits

1. **The pure move.** Every top-level statement of the old file, with the blank lines and comments above it, is pasted verbatim and in its order into one module. The head of the old file, its docstring and imports, went to `_shared.py`. A check found the same 2535 lines as a multiset and the same 151,122 characters. The package does not run after this commit.
2. **What makes it run.** 387 lines added and 49 removed, in 12 files:
   - every module gets a one-line docstring and its imports, taken from the old import block, and imports what it uses from `_shared.py`. `_shared.py` loses the old head, and the old docstring moved to `__init__.py` with two words changed: "first half" became "first layer" and "second half" became "second layer";
   - `__init__.py` holds the re-exports of section 2;
   - 19 call sites now read `seams.<name>` instead of `<name>`, where `seams` is the package imported as `from factory.cli import commands as seams`. They are `_shared.py` lines 274, 324, 333, 419 and 614; `gm.py` 51; `intent.py` 118 and 133; `plan.py` 272, 376 and 413; `read.py` 67; `setup.py` 85, 192, 196, 235 and 239; `task.py` 128 and 144. The names are `sleep`, `new_clock`, `confirm`, `stdin_is_terminal`, `package_scanner`, `tool_version`, `STATUS_ROWS`, `github_of`, `_role_adapter` and `draft_platform`. **Why:** the tests replace them on `factory.cli.commands`. Once they live in submodules, a submodule's own global would be what is called, and the replacement would reach nothing. Every such name is used in a function body only, so the lookup happens at call time, after the package is complete;
   - `pyproject.toml` adds `"factory.cli.commands"` to `[tool.setuptools] packages`;
   - one line of `tests/unit/test_cli.py` (section 5).

## 4. Decisions

1. `plan_run.py` stays where it is, imported unchanged. Moving it would change an import of the tests.
2. The tests replace `_with_key` and `_approving_key` too, in `test_general_manager.py`, to fail if `gm run` takes a key. They are not looked up on the package. That lookup would change the text `test_cl07` matches with a regular expression (`key = _with_key(session, "human")`). The test still passes because `gm.py` uses neither name. Its guard is weaker, though: a later use inside `gm.py` would not be caught. Patching the module where a name is used is a test change for C.1b.
3. The import cycle between `cli` and `center` is untouched, as the task says. It belongs to C.1b.
4. The help pages are rendered by the parser itself, `format_help()` with `COLUMNS=120`, for `factory` and every subcommand recursively: 44 pages. That is the text `--help` prints.

## 5. Test changes

One line in `tests/unit/test_cli.py`, in `test_cl07_…`. The test read the source of `src/factory/cli/commands.py` by its path. It now reads the modules of `src/factory/cli/commands/` joined, in name order. The regular expressions and assertions are unchanged. No other test changed, and no import of a test changed.

## 6. Uncertain or not done

- `_shared.py` has 648 lines and `task.py` 607. Section 6 of the readable-code skill aims for under 300. Splitting further would separate code by more than content, so it is left for C.1b, which defines the application functions anyway.
- The `seams.` lookup is a bridge for tests written for one module. With C.1b's application functions, the tests could patch where a name is used, and the lookup could go.

## 7. Checks

| Check | On `a26e7af` | On the branch |
| --- | --- | --- |
| Whole suite as the CI runs it (`python -m pytest`, `-n auto` from pyproject), node_modules removed | 1945 passed, 15 skipped in 411.13s | 1945 passed, 15 skipped in 332.38s |
| Help of `factory` and every subcommand, 44 pages | captured | `diff` exit 0, empty |
| CLI JSON schemas (`tools/make_cli_schemas.py` into a temporary folder, `diff -r` against `schemas/cli`) | same | same |
| `tools/check_packages.py` | | ok |
| `tools/make_gate_script.py --check` | | ok |
| `actionlint .github/workflows/*.yml` | | exit 0 |
| `tools/check_protected_files.py origin/main HEAD` | | no finding |
| AI use log and links (`test_ai_use_log.py`, `test_references.py`) | | in the whole suite, passed |

The attached diff of the help pages is empty:

```
$ diff help-before.txt help-after.txt
$ echo $?
0
```

Before the test's path was changed, the suite on the second commit gave `1 failed, 1944 passed, 15 skipped`. The one failure was `test_cl07`, for the missing file.

## 8. Diff size

Against `main`: 15 files changed, 2,985 lines added, 2,537 removed. Nearly all of it is the move. The code of the second commit adds 387 lines and removes 49 in 12 files: 111 are `__init__.py`, most of the rest are import blocks. The second commit also holds the AI use log and this report.
