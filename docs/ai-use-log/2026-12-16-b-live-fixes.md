# wp/b-live-fixes, 16 Dec 2026

- **Date:** 16 Dec 2026
- **Tool and model:** Claude Code, Claude Fable 5.1
- **Task:** Three defects of the live acceptance on trusscalc of 16 Dec 2026: the shipped workflow `verify-trusted` wrote the exit code of xargs (123), not of pytest, so a failing run was "not executable"; the review schema refused every finding with the path `none` because `oneOf` saw it match both branches; the form check of a review ran after the corrective retry, so a form problem got no retry.
- **Result and affected files:** `src/factory/project_files/.github/workflows/verify-trusted.yml`, `tools/make_schemas.py` and `schemas/factory-review-1.schema.json`, `src/factory/role_runs.py`, tests under `tests/unit/` and a fixture under `tests/fixtures/records/valid/`, the report under `docs/05-evaluation/reports/2026-12-16-b-live-fixes/`. No real API call, no key anywhere; `approvals.md`, `verification.md` and every accepted decision record untouched.
- **Human review:** Open
