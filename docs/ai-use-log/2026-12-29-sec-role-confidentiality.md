# wp/sec-role-confidentiality, 29 Dec 2026

- **Date:** 29 Dec 2026
- **Tool and model:** Claude Code, Claude Opus 5.6 (claude-opus-5-6)
- **Task:** Issue #195 (security), decided by the owner: refuse role runs and `gm run` for every project whose confidentiality is not `open` (ADR-0020), in the core and on the page, with tests.
- **Result and affected files:** src/factory/status.py (`role_refusal`), role_runs.py, plan.py, general_manager.py, application/plan_run.py, plan_work.py, plan_state.py, next_steps.py and gm.py; tools/make_cli_schemas.py, schemas/cli/gm-run.schema.json and plan-run.schema.json; docs/03-architecture/spec/command-line.md, record-formats.md and model-provider.md; tests/unit/test_role_confidentiality.py (new); the report in docs/05-evaluation/reports/2026-12-29-sec-role-confidentiality/. No real request to a provider, no run against a real project.
- **Human review:** Open.
