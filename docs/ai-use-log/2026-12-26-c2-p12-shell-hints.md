# wp/c2-p12-shell-hints, 26 Dec 2026

- **Date:** 26 Dec 2026
- **Tool and model:** Claude Code, Claude Opus 5.6 (claude-opus-5-6)
- **Task:** Work package P12 of C.2 (issue #154): every command the page, the command line or an owner document shows names its shell, with one form for cmd and one for PowerShell where they differ; one place that quotes; a value of a record, of GitHub or of a model never adds a second command.
- **Result and affected files:** src/factory/shell.py (new); the hints of src/factory/application/, cli/, center/, session.py, draft.py, general_manager.py, code_graph.py, project_init.py and project_publish.py; the page (shared.tsx, Confirm.tsx, Plans.tsx, Overview.tsx, Inbox.tsx, Run.tsx, actions.ts, style.css, dist); the filter of folders in application/scrub.py, stops.py, center/export.py and center/assistant.py; the optional field `powershell` in the schemas of the contract and in tools/make_cli_schemas.py with schemas/cli/; contract.md, command-line.md, the fixture plans.states; the guides of docs/04-engineering-process, README.md, CONTRIBUTING.md and four documents of the specification; tests: test_shell.py and test_shells_of_the_guides.py new, others adjusted; the report in docs/05-evaluation/reports/2026-12-26-c2-p12-shell-hints/.
- **Human review:** Open.
