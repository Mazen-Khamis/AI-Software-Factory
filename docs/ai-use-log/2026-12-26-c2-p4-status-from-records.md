# wp/c2-p4-status-from-records, 26 Dec 2026

- **Date:** 26 Dec 2026
- **Tool and model:** Claude Code, Claude Opus 5.6 (claude-opus-5-6)
- **Task:** Work package P4 of stage C.2 (issue #148; W1, W2, W3, W13, W15, W17): every state of a draft and of a plan that the page and the terminal show comes from the records and the branches, never from the memory of a server.
- **Result and affected files:** new: src/factory/application/plan_state.py, tests/unit/test_plan_state.py; changed: application/plan_run.py, plan_work.py, plan.py, overview.py, workflow.py, context.py, drafts.py, src/factory/plan.py, draft.py, general_manager.py, cli/commands/plan.py and read.py, center/plans_service.py, server.py, adapters.py, export.py; the page (Plans, Draft, Intent, Inbox, drafts.ts, with dist); the contract (plans, plan-live, drafts, draft, inbox, portfolio), command-line.md, ux-blueprint.md, schemas/cli; tests. Report: docs/05-evaluation/reports/2026-12-26-c2-p4-status-from-records/report.md.
- **Human review:** Open.
