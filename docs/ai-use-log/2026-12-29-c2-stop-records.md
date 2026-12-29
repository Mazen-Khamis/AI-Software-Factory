# wp/c2-stop-records, 29 Dec 2026

- **Date:** 29 Dec 2026
- **Tool and model:** Claude Code, Claude Opus 5.6 (claude-opus-5-6)
- **Task:** Issue #151 after the acceptance of ADR-0024 with RC-022: the gate and the rule for a merge know the record `stop`; the gate case of SR-052 for a plan approved with a session key whose policy does not list `plan`.
- **Result and affected files:** src/factory/merge_rule.py and its copy src/factory/project_files/.factory/gate/approval_gate.py (the two entries of ADR-0024); the word "proposed" removed beside ADR-0024 in src/factory/records.py, records_branch.py, application/stops.py, activity.py, views.py, tools/make_schemas.py and the four schemas of the command center; docs/03-architecture/spec/record-formats.md, github-and-ci.md, command-line.md, command-center/contract.md, system-architecture.md, docs/ARCHITECTURE.md, docs/GLOSSARY.md, docs/README.md; tests: test_stops.py, test_session_plans.py, test_cli.py, test_plan_state.py, test_plans_service.py, test_roles.py, test_visibility.py, test_records.py (a comment), helpers/stop_gate.py; the report in docs/05-evaluation/reports/2026-12-29-c2-stop-records/. Never run against GitHub or a real project.
- **Human review:** Open.
