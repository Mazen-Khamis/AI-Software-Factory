# wp/c2-p5-visibility, 26 Dec 2026

- **Date:** 26 Dec 2026
- **Tool and model:** Claude Code, Claude Opus 5.6 (claude-opus-5-6)
- **Task:** Work package P5 of C.2 (issue #149: W4, W5, W7, W8; the real-time part of #141): every run and task says its next step and which job works on it, a running run says what is known, changes on GitHub reach the open page, and an open dialog survives a refresh.
- **Result and affected files:** application/next_steps.py, platform_look.py (new), activity.py, overview.py, workflow.py, read.py, stops.py, alone.py, recording.py, status_table.py, plan_state.py, context.py; adapters/base.py, claude_code.py; verification.py; center/github_watch.py, live_rows.py (new), server.py, adapters.py, jobs.py, resources.py, routes.py, carry_on.py, plans_service.py, export.py; the page (Dialogs.tsx, Run.tsx, live.test.tsx new; Act, Confirm, Project, Work, Inbox, Draft, Intent, PlanDraft, Change, App, data, drafts, shared; dist); the command `factory look` and the generated schemas; the contract with schemas and fixtures, command-line.md, adapter-contract.md; tests/unit/test_visibility.py (new) and helpers; the report in docs/05-evaluation/reports/2026-12-26-c2-p5-visibility/.
- **Human review:** Open.
