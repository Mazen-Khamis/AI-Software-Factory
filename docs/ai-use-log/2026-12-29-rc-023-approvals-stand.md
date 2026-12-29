# wp/rc-023-approvals-stand, 29 Dec 2026

- **Date:** 29 Dec 2026
- **Tool and model:** Claude Code, Claude Opus 5.6 (claude-opus-5-6)
- **Task:** RC-023 (issue #182): an approval signed in a session that lies on the records branch before the end record of the session counts until the time of the grant, in the core and in the gate; on top of wp/c2-stop-records (#199).
- **Result and affected files:** src/factory/merge_rule.py and its generated copy project_files/.factory/gate/approval_gate.py; src/factory/session.py, merge.py, application/session.py, application/change.py, application/overview.py; docs/03-architecture/spec/command-line.md, record-formats.md, github-and-ci.md, docs/ARCHITECTURE.md, docs/GLOSSARY.md; tests: test_merge_rule_sessions.py, test_merge_rule_server_sessions.py, test_merge_rule_grades.py, test_session.py, test_session_plans.py; the report in docs/05-evaluation/reports/2026-12-29-rc-023-approvals-stand/. Tested in a container with throwaway keys only; never run against GitHub or a real project.
- **Human review:** Open.
