# tools

Scripts for developing the factory. None of them is installed with the package.

| File | What it does |
| --- | --- |
| `ai_use_log.py` | Prints the whole AI use log, the frozen archive and the folder of entries, as one table; exit code 1 names an entry file that lacks a field |
| `check_packages.py` | Says whether this Python environment has the packages `pyproject.toml` names. Needs no network. |
| `check_protected_files.py` | The check of CI that a pull request changes no protected file: `python tools/check_protected_files.py origin/main HEAD` |
| `check_devcontainer.sh` | Runs when the dev container starts: no credential of the host is reachable, the tools have their pinned versions |
| `make_schemas.py`, `make_cli_schemas.py` | Generate the files under `schemas/` |
| `make_gate_script.py` | Writes the gate script shipped to a project from `src/factory/merge_rule.py`; `--check` says whether the copy is current |
| `make_page_actions.py` | Writes the list of actions of the page, `src/factory/center/next/src/actions.ts`, from the action catalog `src/factory/application/actions.py` (FR-196); `--check` says whether the file is current |
| `measure_load.py` | Measures the load time of the command center on a throwaway project with many records (cold, second request, after one new record, warm) and counts the processes: `python tools/measure_load.py --records 900`. Runs in the container; `--source before=/old/src --source after=/w/src` compares two checkouts in turn |
| `owner/` | The scripts the owner used before the command line existed. They use the keys of the owner and run only in the owner's clone. Nobody else runs them. |

What is not here: anything a user of the factory needs. That is the command `factory`.
