# wp/c1b-application-layer, 20 Dec 2026

- **Date:** 20 Dec 2026
- **Tool and model:** Claude Code, Claude Opus 5.5
- **Task:** Work package C.1b-1 (FR-195): one layer of application functions in src/factory/application/ for the CLI and the command center server, thin CLI commands, no import between the two interfaces except the server start, _shared.py and task.py split below about 300 lines, the GM test guard of #121 made complete, and an import check test.
- **Result and affected files:** src/factory/application/ (27 modules and __init__.py; 11 of them moved from src/factory/cli/); the thin modules of src/factory/cli/commands/ with the new center.py; src/factory/cli/app.py and output.py; src/factory/center/adapters.py, export.py and server.py; draft.py, general_manager.py and project_init.py (import paths); tools/owner (import paths); 20 test files, with the new tests/unit/test_application_layer.py; ARCHITECTURE.md and three specification notes (paths); the report in docs/05-evaluation/reports/2026-12-20-c1b-application-layer/. Help pages, CLI schemas and the suite counts of main unchanged.
- **Human review:** Open.
