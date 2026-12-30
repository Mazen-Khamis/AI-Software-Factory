# wp/syn-project-create, 30 Dec 2026

- **Date:** 30 Dec 2026
- **Tool and model:** Claude Code, Claude Opus 5.6 (claude-opus-5-6)
- **Task:** Package 3 of the SYNAPT run: `factory project create`, a project with its repository on GitHub in five steps that can be resumed (FR-200, SR-058, ADR-0029), and the action `project-create` of the catalog, which the command center answers with the command for the terminal.
- **Result and affected files:** src/factory/application (project_create.py and new_project.py new; actions.py, config.py, setup.py, managers.py, manager_tools.py), src/factory/project_init.py, project_publish.py and verification.py, src/factory/center (routes.py, the generated actions.ts and dist), src/factory/cli, schemas/cli, tools/, tests/, the contract and command-line.md; the report in docs/05-evaluation/reports/2026-12-30-syn-project-create/.
- **Human review:** Open.
