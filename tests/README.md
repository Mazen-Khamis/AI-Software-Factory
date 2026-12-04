# tests

The tests of the factory itself, run with `python -m pytest` from the top of the repository. [CONTRIBUTING.md](../CONTRIBUTING.md) says how to run a part.

| Folder | Content |
| --- | --- |
| `unit/` | The unit suite: one file per module or topic. Needs no network, no GitHub, no model. |
| `conformance/` | Tests that an adapter keeps the adapter contract, and that the core keeps its boundary |
| `security/` | Tests of the rights: who may sign and write what |
| `integration/` | Tests against a repository on GitHub with the owner's access. Deselected by default; a contributor does not run them. The two folders `project/` and `project-agent/` are the project they use, not tests of the factory. |
| `browser/` | Checks that click through the command center in headless Chromium. Not collected by pytest; see [browser/README.md](browser/README.md). |
| `helpers/` | Code the tests share: projects in temporary folders with throwaway keys, a GitHub that is faked |
| `fixtures/` | Files the tests read as data: records, a small project, answers of GitHub |
| `conftest.py` | The rule that every test carries the marker `req` with a requirement, or the marker `support` |

What is not here: the example answers of the command center. They belong to its contract and lie under `docs/03-architecture/spec/command-center/fixtures/`. No test uses a real key or a real repository, except the integration tests.
