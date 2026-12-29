# wp/d9-windows-lookup, 29 Dec 2026

- **Date:** 29 Dec 2026
- **Tool and model:** Claude Code, Claude Opus 5.6 (claude-opus-5-6)
- **Task:** Issue #184 (security): on Windows, `git` and `gh` are looked up in the current folder before `PATH`.
- **Result and affected files:** src/factory/programs.py (new) and src/factory/__init__.py; one word and one import at every start of `git`, `gh`, `ssh-keygen`, `ssh-add` and `gitleaks` in src/factory (25 modules, not merge_rule.py and not project_files/); tools/owner/common.py, agent_trial.py, run_task.py, forge_evidence.py and factory-env.bat, tools/check_protected_files.py; docs/03-architecture/spec/command-line.md, section 3, and src/factory/README.md; tests: test_programs.py (new), test_package_check.py, test_init_github.py, test_merge.py, test_verification.py; the report in docs/05-evaluation/reports/2026-12-29-d9-windows-lookup/. Tried on Windows with harmless planted programs in a temporary folder.
- **Human review:** Open.
