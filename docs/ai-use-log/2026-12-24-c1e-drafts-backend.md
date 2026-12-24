# wp/c1e-drafts-backend, 24 Dec 2026

- **Date:** 24 Dec 2026
- **Tool and model:** Claude Code, Claude Opus 5.5 (claude-opus-5-5)
- **Task:** Work package 1 of C.1e: the read-only resources `drafts` (`GET /v0/projects/{project}/drafts`) and `draft` (`GET /v0/projects/{project}/drafts/{task}`), read from the branches `draft/TASK-NNNN` with `git show`, `git ls-tree` and `git for-each-ref`; `projects` and `budget_per_plan_usd` of the policy in `factory session status --json` and in the resource `session`.
- **Result and affected files:** src/factory/application/drafts.py (new), src/factory/session.py (`policy_clause`), src/factory/center/ (adapters.py, resources.py, server.py, README.md); tools/make_cli_schemas.py and schemas/cli/session-open.schema.json, session-status.schema.json; the contract (openapi.json, contract.md, schemas drafts/draft new, envelope and session, fixtures drafts.* and draft.* new, mock/cases.json); tests: test_drafts_resource.py new; test_session.py, test_session_resource.py, test_command_center_server.py, test_read_only_boundary.py adjusted; the report in docs/05-evaluation/reports/2026-12-24-c1e-drafts-backend/.
- **Human review:** Open.
