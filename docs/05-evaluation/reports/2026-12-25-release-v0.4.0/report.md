# Release v0.4.0: Report of the Session

25 and 26 Dec 2026, Claude Code, Claude Opus 5.5. Branch `wp/release-v0.4.0` from `main` at `9b39e2c`, the merge of #138 ("Owner: VR-022"). The release report itself is [docs/releases/v0.4.0-report.md](../../../releases/v0.4.0-report.md); this file is the report of the work package.

## 1. What to read first

1. [v0.4.0-report.md](../../../releases/v0.4.0-report.md), section 0: the owner's steps before the tag, among them the tag command.
2. The vision names C.2 "hosted, with sign-in"; the brief names it "user experience, starting with B1 and B2". The README says both; a change of the vision is the owner's (release report, section 0, row 2).
3. Issues #142 to #144 repeat #139 to #141 word for word.
4. B1 and B2 have no issue of their own.
5. Only the version and the stage were brought up to date; other stale text is listed in section 5, point 6 of the release report.

## 2. What was built

- `pyproject.toml`: version `0.4.0`, the only place the version stands (as at v0.3.0).
- `CHANGELOG.md`: the entry "v0.4.0 – 25 Dec 2026" above v0.3.0, with "What stage C.1 adds", "Where it was shown", "Known limits" and "What this release changed".
- `docs/releases/v0.4.0-report.md`: the owner's steps, the PRs #120 to #137, the records of the stage, VR-022, the owner's steps of the stage, what is missing, the next stage, decisions.
- `README.md`: the status line, two rows of the table of what works, the roadmap with C.1 (released as v0.4.0) and C.2 (not started). `docs/README.md`: the release row.
- The AI use log entry `docs/ai-use-log/2026-12-25-release-v0-4-0.md`.

## 3. Decisions

1. The date of the release is 25 Dec 2026, the day the session started and the day of VR-022; the session ended on 26 Dec. The owner changes it if the tag is later.
2. `ARCHITECTURE.md` and `GLOSSARY.md` were not changed, although #119 changed them: they do not name a version, and the brief limited the README to version and stage.
3. The open issues were read with `gh issue list` and `gh issue view` only; none was changed.
4. The log file is named `2026-12-25-release-v0-4-0.md` without dots, because `test_ai_use_log.py` refuses a dot in the slug (found at v0.3.0); this report's folder keeps the name the brief gave.

## 4. What is uncertain or not done

- The commit of the earlier ship of the gate to `trusscalc` is not named: no record of this repository names it, and the agent does not read a project repository.
- No full suite on this machine; the CI runs it.
- No tag, no release on GitHub.

## 5. Checks

In a container built from `.devcontainer/Dockerfile` and started with `docker run --init`, on a copy of the tree at the release commit `a4c900b`:

| Check | Output |
| --- | --- |
| `pytest tests/unit/test_references.py test_ai_use_log.py test_packaging.py test_package.py test_package_check.py test_protected_files.py` | `68 passed in 12.16s` |
| `pytest tests/unit/test_cli.py test_markers.py test_read_only_boundary.py` | `98 passed in 45.38s` |
| `actionlint` on `.github/workflows/` and the shipped workflows | no output, exit 0 |
| `tools/check_protected_files.py origin/main HEAD` | `protected-files: no finding.`, exit 0 |
| `tools/make_gate_script.py --check`, `tools/check_packages.py` | `ok`, `ok` |
| `tools/ai_use_log.py` | the whole log printed with this entry as row 121, exit 0 |

## 6. Diff size

The release commit: 6 files, 133 lines added, 7 removed; with this report about 190. Documents and the version only, no file under `src/`, `tests/`, `tools/`, `schemas/` or `.github/`.
