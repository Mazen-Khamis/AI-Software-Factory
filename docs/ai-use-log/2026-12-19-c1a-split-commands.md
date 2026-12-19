# wp/c1a-split-commands, 19 Dec 2026

- **Date:** 19 Dec 2026
- **Tool and model:** Claude Code, Claude Opus 5.5
- **Task:** Turn src/factory/cli/commands.py into the package src/factory/cli/commands/, one module per group of subcommands, as a pure restructuring without a change of behaviour (C.1a).
- **Result and affected files:** src/factory/cli/commands/ (nine modules and __init__.py) in place of commands.py; pyproject.toml (the package); one path in tests/unit/test_cli.py; the report in docs/05-evaluation/reports/2026-12-19-c1a-split-commands/. Help, CLI schemas and the suite unchanged.
- **Human review:** Open.
