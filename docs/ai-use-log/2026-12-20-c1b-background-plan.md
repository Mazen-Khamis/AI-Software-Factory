# wp/c1b-background-plan, 20 Dec 2026

- **Date:** 20 Dec 2026
- **Tool and model:** Claude Code, Claude Opus 5.5
- **Task:** Work package C.1b-2: a service of plans in the local server that runs `plan run` in a process of the core and has the core pause it when the server stops (FR-191, SR-055), with the read-only resource `plan-live`; a read model of the records branch for a fast first load, measured; the split of application/views.py.
- **Result and affected files:** src/factory/center/plans_service.py (new) and server.py; the contract (schema, four fixtures, envelope, OpenAPI, mock cases, contract.md); application/views.py split into views.py, status_table.py and overview.py with their callers, tools/owner/owner.py and three tests; new tests test_plans_service.py and test_records_cache_reads.py; one stand-in in test_command_center_server.py; ARCHITECTURE.md; the report in docs/05-evaluation/reports/2026-12-20-c1b-background-plan/. The read model was built, measured and not kept: it gave no measurable gain over the existing cache.
- **Human review:** Open.
