# wp/gate-own-lookup, 29 Dec 2026

- **Date:** 29 Dec 2026
- **Tool and model:** Claude Code, Claude Opus 5.6 (claude-opus-5-6)
- **Task:** Question 8 of the night run (issue #184): `merge_rule.py` finds `git`, `ssh-keygen` and `gh` itself, by the rule of `factory.programs` and without importing the factory; on top of wp/rc-023-approvals-stand.
- **Result and affected files:** src/factory/merge_rule.py and its generated copy project_files/.factory/gate/approval_gate.py; comments in src/factory/programs.py and src/factory/__init__.py; docs/03-architecture/spec/command-line.md and github-and-ci.md; tests/unit/test_programs.py; the report in docs/05-evaluation/reports/2026-12-29-gate-own-lookup/. Tried on Windows with harmless planted programs in a temporary folder.
- **Human review:** Open.
