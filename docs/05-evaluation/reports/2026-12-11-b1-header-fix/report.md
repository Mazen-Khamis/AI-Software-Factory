# Report: the header line of the commands that span the registry (finding of VR-018, RC-012)

Branch `wp/b1-header-fix` from `origin/main` (f505fda), 11 Dec 2026. One commit. Nothing pushed, nothing called on GitHub; tests only in the agent's container with temporary repositories.

## 1. Read this first

1. **The finding of VR-018:** `factory projects list` and `factory portfolio` printed `project: <the project of config.toml> (the configuration file …)` as their first line although both span every registered project.
2. **Now** a call that spans the registry prints `projects: all registered projects (<registry file>)` as its first line and names no single project. That holds for `projects add|list|remove`, `portfolio`, and `serve` when no project is named by `--project`, `FACTORY_PROJECT` or the working directory. Every command of one project keeps its line unchanged.
3. **With `--json`** the field `project` of `data` holds `{"registry": "<file>"}` for such a call; the envelope schema allows that form beside the form with `folder` and `source`. No other schema of the command line changes in substance (every file under `schemas/cli/` carries the new form of the field `project`).
4. **A test for each:** `projects add|list|remove` (FR-177), `portfolio` (FR-178), `serve` with and without a named project (IR-030). The test of the order of the project sources (`--project`, variable, working directory, file) is unchanged and passing.

## 2. What was built, and how to run it

```
factory projects list        # first line: projects: all registered projects (C:\Users\…\.factory\projects.toml)
factory portfolio            # the same first line
factory serve                # from a folder that is no project: the same first line; inside a project: project: …
factory inbox                # project: <folder> (<where it came from>), as before
```

`commands.spans_registry(label, config, args)` decides, with the tuple `REGISTRY` of the four labels and, for `serve`, the same test the command already used to pick the registry adapter (now `names_a_project`). `app.answer` prints `commands.registry_line()` instead of the project line and writes the field `project` accordingly. The note `serve` printed for the registry case lost its first half, which the first line now says. `command-line.md` names the rule in the paragraph "The project".

## 3. Decisions

- **`projects add` and `projects remove` count as spanning the registry**, although each names one folder: their answer is the registry after the change (`count`), and the project of `config.toml` has nothing to do with them. The brief named `projects list` and `portfolio`; the two are the same kind.
- **`serve --mock` keeps the project line.** The mock has no project either, but the brief is the finding of VR-018, and the mock is for a newcomer without a project at all; a line of its own would be a third case. Noted here, not built.
- **The wording** `projects: all registered projects (<file>)` keeps the shape of the project line (`<what>: <which> (<where from>)`), so a reader and the test helper find it at the same place.

## 4. Uncertain or not done

- The merge of this branch and of `wp/b2-intent` conflicts in `docs/ai-use-log.md` and `docs/05-evaluation/reports/README.md` (both add a row at the same place); keep both rows.

## 5. Checks, with their output

- Full unit suite in the agent's container on this tree: `1610 passed, 15 skipped in 985.42s`.
- `flake8 --select F` on the changed modules and tests: clean but for `tests/unit/test_projects.py:14: F401 'factory.cli.registry' imported but unused`, which is on `main` already and not touched here.
- `python -I tools/check_protected_files.py origin/main HEAD` on Windows after the commit: `protected-files: no finding.`
- `tools/make_gate_script.py --check` and `tools/check_packages.py`: not affected (no shipped file, no package file changed); run anyway: `ok`, `ok`.

## 6. Diff size

35 files changed, 1984 insertions(+), 1000 deletions(-), this report and the log row aside, of which the regenerated schema files are the larger part (every `schemas/cli/*.schema.json` carries the field `project` and gains its second form).
