# Move manifest of the onboarding cleanup

4 Dec 2026, written by the coding agent (Claude Code) on the branch `wp/onboarding`, before any file was moved. For every candidate: the old path, the new path, every reference to it, its protection status and the edits a move needs. Only documentation is moved. The last section lists what I would move but did not.

How the references were found: a search of every tracked text file (Markdown, Python, TOML, YAML, JSON, shell, JavaScript, HTML, CSS) for the path and for the file name of each candidate, and a resolution of every relative Markdown link in the repository. No candidate is named by code, a test, the packaging, a workflow, the command line or a script; all references are in Markdown files.

Two kinds of reference are treated differently:

- **A relative Markdown link** is corrected in every file, also in a moved report, so that no link is dead after a move. The unit test `tests/unit/test_references.py` checks it.
- **A path written as text** (in backticks, in a sentence) is corrected in living documents. It is **kept** in records of their time: `docs/ai-use-log.md`, the approved rows of `docs/02-requirements/changes.md`, `docs/releases/`, and the body of a report. Those say where a file was when the row or the report was written. The table at the end of `docs/05-evaluation/reports/README.md` leads from each old path to the new one.

Protection status means: is the file one of the protected files (`approvals.md`, `verification.md`, the acceptance of a decision record), a file shipped to a project, or a file the packaging or the contract refers to. None of the candidates is.

Links from other sites to an old path on GitHub are not redirected by anything in this repository.

## Moves

Four commits, each with its moves and all its edits.

### 1. Reports and their screenshots

A report is the account of one work session. Five of them lie between the specifications, where a reader looks for what holds, not for what happened. New home: `docs/05-evaluation/reports/<yyyy-mm-dd>-<topic>/`, with the report as `report.md` and its screenshots as `screenshots/`. The date is the date in the first line of the report; the report of the stored head says "5 Dec 2026" there and was written on 4 Dec 2026, as its commit shows.

| Old path | New path | Status |
| --- | --- | --- |
| `docs/03-architecture/spec/command-center/report.md` | `docs/05-evaluation/reports/2026-12-03-command-center-contract/report.md` | not protected |
| `docs/03-architecture/spec/command-center/v0-report.md` | `docs/05-evaluation/reports/2026-12-03-command-center-v0/report.md` | not protected |
| `docs/03-architecture/spec/command-center/v0-screenshots/` (15 files) | `docs/05-evaluation/reports/2026-12-03-command-center-v0/screenshots/` | not protected |
| `docs/03-architecture/spec/command-center/night-2-report.md` | `docs/05-evaluation/reports/2026-12-04-night-2/report.md` | not protected |
| `docs/03-architecture/spec/command-center/night-2-screenshots/` (4 files) | `docs/05-evaluation/reports/2026-12-04-night-2/screenshots/` | not protected |
| `docs/03-architecture/spec/command-center/workspace-report.md` | `docs/05-evaluation/reports/2026-12-04-workspace/report.md` | not protected |
| `docs/03-architecture/spec/command-center/workspace-screenshots/` (24 files) | `docs/05-evaluation/reports/2026-12-04-workspace/screenshots/` | not protected |
| `docs/03-architecture/spec/head-store-report.md` | `docs/05-evaluation/reports/2026-12-04-head-store-windows/report.md` | not protected |

References and edits:

| File | Reference | Edit |
| --- | --- | --- |
| the contract report itself | 7 links to `contract.md`, `core-mapping.md`, `decisions-and-risks.md`, `ux-blueprint.md`, `frontend-handoff.md` beside it | links corrected to `../../../03-architecture/spec/command-center/…` |
| the report of v0 itself | 1 link to `v0-screenshots/` | link corrected to `screenshots/` |
| the reports of night 2 and of the workspace | name their screenshot folders as text | kept |
| `docs/README.md` | 5 links to the reports | links corrected |
| `docs/07-optimization/command-center-backlog.md` | names `workspace-screenshots/` in one sentence | sentence corrected by hand |
| `docs/02-requirements/changes.md` | the rows RC-006 and RC-007 name the reports of night 2 and of the workspace as text | kept: approved rows |
| `docs/ai-use-log.md` | the rows 63, 64, 66 and 67 name three reports as text | kept: records of their sessions |

### 2. Drafts of RC-003

The drafts of a change request belong to the requirements, not to the findings of the optimization. The identifier `RC-003` keeps its capitals, as `ADR-…` does.

| Old path | New path | Status |
| --- | --- | --- |
| `docs/07-optimization/RC-003-stage-a1-draft.md` | `docs/02-requirements/change-requests/RC-003-stage-a1-draft.md` | not protected |
| `docs/07-optimization/RC-003-stage-a1-draft-5.md` | `docs/02-requirements/change-requests/RC-003-stage-a1-draft-5.md` | not protected |

| File | Reference | Edit |
| --- | --- | --- |
| draft 3 itself | 3 links: `stage-a-findings.md`, `factory-init.md`, `../02-requirements/changes.md` | links corrected |
| draft 5 itself | 2 links: `research/executive-summary.md`, the contract | links corrected |
| `README.md` | 1 link in the roadmap | link corrected |
| `docs/README.md` | 2 links | links corrected |
| `docs/02-requirements/changes.md` | the row RC-003 names draft 5 as text | kept: approved row |
| `docs/ai-use-log.md`, `docs/releases/v0.1.0-report.md` | name the drafts as text | kept |

### 3. The proposal for `factory init`

It describes a command, as the specifications do, and is the only specification outside `spec/`. It stays a proposal; its status line is not changed.

| Old path | New path | Status |
| --- | --- | --- |
| `docs/07-optimization/factory-init.md` | `docs/03-architecture/spec/factory-init.md` | not protected |

| File | Reference | Edit |
| --- | --- | --- |
| the proposal itself | 3 links: `integration-setup.md`, `github-and-ci.md`, `model-provider.md` | links corrected |
| draft 3 of RC-003 | 1 link, and the file name twice in sentences | link corrected; the sentences name the file without a folder and stay right |
| `docs/README.md` | 1 link | link corrected |
| `docs/07-optimization/README.md` | does not list it | nothing |
| `docs/ai-use-log.md`, `docs/releases/v0.1.0-report.md`, the report of night 2 | name it as text | kept |

### 4. The journal of the literature

The only file of `docs/` whose name has capitals and an underscore without being an identifier.

| Old path | New path | Status |
| --- | --- | --- |
| `docs/00-research/Research_Results.md` | `docs/00-research/research-results.md` | not protected |

| File | Reference | Edit |
| --- | --- | --- |
| `docs/README.md` | 1 link | link corrected |
| `docs/releases/v0.1.0-report.md` | names it as text, twice | kept |

## Names that keep their capitals

`README.md`, `AGENTS.md`, `CONTRIBUTING.md`, `CHANGELOG.md`, `LICENSE`, `docs/ARCHITECTURE.md`, `docs/GLOSSARY.md` and `SKILL.md` follow the usual convention for entry files. `ADR-0001-…` to `ADR-0010-…`, `RC-003-…` and `E1-…` start with an identifier that is written in capitals everywhere. The files `A-landscape.md` to `E-experiments.md` under `docs/07-optimization/research/` are named after the questions A to E of that research.

## Proposed, not done

Each of these would help a newcomer. None is done, because it moves something other than documentation, or something the packaging, a contract or an approved row refers to.

| What | From | To | Why not done |
| --- | --- | --- | --- |
| The data of the contract of the command center: fixtures, schemas, `openapi.json` | `docs/03-architecture/spec/command-center/` | a folder of its own beside the code, for example `src/factory/center/contract/` | The task forbids it: the packaging (`pyproject.toml`), the mock adapter, the tests and the contract refer to these paths. Today the package ships a copy of the fixtures from under `docs/`, which works and reads oddly. |
| The schemas of the records and of the command line | `schemas/` | into the package, for example `src/factory/schemas/` | The task forbids it. Consequence today: a package installed without `-e` does not find `schemas/` (`records.py` looks two folders above itself), so it cannot check a record. Mock mode needs no schema and works. This is a finding, entered in the backlog of the command center. |
| The backlog of the command center | `docs/07-optimization/command-center-backlog.md` | `docs/06-backlog/` | The row RC-007 and the task of this work package name the path. Two folders hold backlogs today. |
| The research for stage A.1 | `docs/07-optimization/research/` | `docs/00-research/` | 13 files with links among them, and draft 5 of RC-003 builds on them; the gain is small. |
| The report of the release | `docs/releases/v0.1.0-report.md` | `docs/05-evaluation/reports/2026-11-30-release-v0.1.0/` | It is the document of a release, named by `README.md` and `CHANGELOG.md` as such; left with the releases. |
| The earlier scripts of the owner | `tools/owner/` | an archive, when the command line has replaced them | Code, not documentation, and in use by the owner. |
