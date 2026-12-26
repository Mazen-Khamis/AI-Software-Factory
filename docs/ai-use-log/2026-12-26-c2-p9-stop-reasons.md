# wp/c2-p9-stop-reasons, 26 Dec 2026

- **Date:** 26 Dec 2026
- **Tool and model:** Claude Code, Claude Opus 5.6 (claude-opus-5-6)
- **Task:** Work package P9 of C.2 (issue #151): every stop of a plan or a run has a reason that is kept, shown with its next step, and recorded where the gate of the project knows the kind.
- **Result and affected files:** ADR-0024 (new, proposed); src/factory/application/stops.py (new), alone.py, plan_work.py, task.py, plan.py, plan_state.py, overview.py, workflow.py, activity.py, views.py, read.py, scrub.py; records.py, records_branch.py; center/export.py, plans_service.py, the page (Plans.tsx, Work.tsx, shared.tsx, dist); cli/commands/plan.py, read.py, _shared.py; tools/make_schemas.py, make_cli_schemas.py and the generated schemas; the contract (plans, plan-live, workflow, overview, portfolio); record-formats.md, command-line.md; tests: test_stops.py and helpers/stop_gate.py new; the report in docs/05-evaluation/reports/2026-12-26-c2-p9-stop-reasons/.
- **Human review:** Open.
