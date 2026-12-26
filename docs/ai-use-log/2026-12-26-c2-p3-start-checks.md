# wp/c2-p3-start-checks, 26 Dec 2026

- **Date:** 26 Dec 2026
- **Tool and model:** Claude Code, Claude Opus 5.6 (claude-opus-5-6)
- **Task:** Packages P3 and P10 of stage C.2 (issues #140 and #152): `factory serve --session` checks the role keys, the local main and the shipped files of every project before it asks for a passphrase; a port that is taken is said with the process that holds it and how to stop it, and no second server gets it, also on Windows.
- **Result and affected files:** src/factory/application/start_checks.py and src/factory/center/port.py (new); src/factory/cli/commands/center.py, src/factory/cli/app.py (help), src/factory/center/server.py (the binding and the start), src/factory/application/setup.py (one parameter), src/factory/center/README.md; docs/03-architecture/spec/command-line.md; tests: test_start_checks.py and test_port.py (new), test_session.py, test_plans_service.py and helpers/cli_project.py adjusted; the report in docs/05-evaluation/reports/2026-12-26-c2-p3-start-checks/.
- **Human review:** Open.
