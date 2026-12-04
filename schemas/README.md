# schemas

JSON Schemas that the core and the tests read.

| Files | Content | Made by |
| --- | --- | --- |
| `factory-*.schema.json` | The formats of the project files and of the records: frame, requirement, task, approval, work order, run, evidence, blocker, decision, rejection, results | `python tools/make_schemas.py schemas` |
| `cli/*.schema.json` | The JSON form of the answer of each subcommand with `--json` | `python tools/make_cli_schemas.py` |

Both sets are generated and committed. Change the generator, not a file here; a test compares the files with the output of the generators. The specifications are [record-formats.md](../docs/03-architecture/spec/record-formats.md) and [command-line.md](../docs/03-architecture/spec/command-line.md).

What is not here: the schemas of the command center contract. They lie with the contract under `docs/03-architecture/spec/command-center/schemas/`.
