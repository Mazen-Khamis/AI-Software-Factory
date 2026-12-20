# wp/c1c-session-core, 20 Dec 2026

- **Date:** 20 Dec 2026
- **Tool and model:** Claude Code, Claude Opus 5.5
- **Task:** Work package C.1c-1: `factory serve --session` opens one session per project before the server starts; the widened policy (kinds states, plan, decision, plan-control; projects, budget per plan, twelve hours); the core signs the approval of states (also of a draft, with the owner commit), of a plan and a decision with the session key and writes plan-control in a session; the end of a session at its count and at the stop of the server; FACTORY_NO_HUMAN_KEY (ADR-0022, RC-018, RC-019; FR-173, FR-192, SR-055, SR-056).
- **Result and affected files:** src/factory/session.py, records_branch.py (outside the listed files, see the report), application/ (config, keys, recording, session, change, task, intent, plan, plan_work), cli/app.py and cli/commands/ (center, plan, task), center/plans_service.py (the session end at the stop), tools/make_schemas.py and tools/make_cli_schemas.py with their generated schemas, the record fixtures, record-formats.md; new tests test_server_session.py, adjusted test_session.py, test_records.py, test_decision_route.py, test_cli.py; the report in docs/05-evaluation/reports/2026-12-20-c1c-session-core/.
- **Human review:** Open.
