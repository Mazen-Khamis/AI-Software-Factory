# Reports

One folder per work session of a coding agent: `<yyyy-mm-dd>-<topic>/`, with the account of the session as `report.md` and, where it has any, its screenshots under `screenshots/`. Other files of a session, such as a manifest, lie beside the report.

A report says what was done, decided and checked at its date. It is not updated afterwards: a path or a state it names may have changed since. What holds today is in the specifications and the requirements, not here.

The folders are the index: their names sort by date, and the first heading of each `report.md` says what the session was. There is no table of the reports to keep up to date, because every work package would have to edit it and two packages in parallel always conflicted on it (finding of 13 Dec 2026, decided by the owner; the same change froze [the AI use log](../../ai-use-log.md) and gave every session its own file under `docs/ai-use-log/`). A session's file there names its report. To list the reports with their titles:

```
git ls-files 'docs/05-evaluation/reports/*/report.md' | xargs -I {} head -1 {}
```

The table that stood here until 13 Dec 2026 is in the history of this file.

What is not here: the report of a release ([../../releases/](../../releases/)), the results of an experiment ([../experiments/](../experiments/)), and the findings of a stage ([../../07-optimization/](../../07-optimization/)).

## Where the reports were before

Rows of `docs/ai-use-log.md` and of `docs/02-requirements/changes.md`, and the reports themselves, name the paths of their time. Moved on 4 Dec 2026:

| Old path | New path |
| --- | --- |
| `docs/03-architecture/spec/command-center/report.md` | `2026-12-03-command-center-contract/report.md` |
| `docs/03-architecture/spec/command-center/v0-report.md` | `2026-12-03-command-center-v0/report.md` |
| `docs/03-architecture/spec/command-center/v0-screenshots/` | `2026-12-03-command-center-v0/screenshots/` |
| `docs/03-architecture/spec/command-center/night-2-report.md` | `2026-12-04-night-2/report.md` |
| `docs/03-architecture/spec/command-center/night-2-screenshots/` | `2026-12-04-night-2/screenshots/` |
| `docs/03-architecture/spec/command-center/workspace-report.md` | `2026-12-04-workspace/report.md` |
| `docs/03-architecture/spec/command-center/workspace-screenshots/` | `2026-12-04-workspace/screenshots/` |
| `docs/03-architecture/spec/head-store-report.md` | `2026-12-04-head-store-windows/report.md` |

Links from other sites to the old paths are not redirected.
