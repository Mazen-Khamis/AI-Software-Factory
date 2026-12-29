# The package `factory`

Everything that is installed. An overview of how the parts work together is [docs/ARCHITECTURE.md](../../docs/ARCHITECTURE.md).

| Part | Files | What it is |
| --- | --- | --- |
| Core | `records.py`, `records_branch.py`, `records_facts.py`, `status.py`, `runs.py`, `verification.py`, `merge.py`, `merge_rule.py`, `package_check.py`, `task_branch.py`, `project_setup.py`, `use.py`, `code_graph.py`, `local_cache.py`, `gh_call.py`, `programs.py` | Checks records and project files, derives every status, runs the chain of a task. Governance lives here. |
| Adapters | `adapters/` | How the core reaches a coding agent: `claude_code.py`, and `scripted.py` for tests |
| Command line | `cli/` | The command `factory`: arguments, output, the subcommands, and the views they derive from records |
| Command center | `center/` | The server of `factory serve` and the frontend under `center/next/` (ADR-0017). Reads, and hands the confirmed clicks of IR-028 and IR-035 to the core in a process of its own. |
| Shipped files | `project_files/` | The workflows and scripts the factory copies into a project. They run on GitHub, not here. |

Each module starts with a comment that says what it is and which specification it follows.

What is not here:

- No stored status and no database: the records of a project are the state.
- No key and no path to one.
- No coding agent, no sandbox: the factory reaches existing ones.

Who changes what: the core, the adapters, the command line and the shipped files are the owner's part, and a change there needs a requirement. `project_files/.factory/gate/approval_gate.py` is generated from `merge_rule.py` by `tools/make_gate_script.py`; change the source, not the copy. The frontend under `center/next/` is where a new contributor starts; its handbook is [center/README.md](center/README.md).
