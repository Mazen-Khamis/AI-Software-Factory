# wp/c2-p6-actions-wording, 26 Dec 2026

- **Date:** 26 Dec 2026
- **Tool and model:** Claude Code, Claude Opus 5.6 (claude-opus-5-6)
- **Task:** Package P6 of stage C.2, part 1 (issue #150: W9, W10, W12): approve, reject and merge of a change from one component on every screen that offers one of them; a public view without commands, local paths and words about the terminal; the approval of a draft that is a plan from the browser. Follow-up after a security review: the approval of a draft bound to the head the owner read, and more forms of local paths taken out of the export.
- **Result and affected files:** src/factory/center/ (routes.py, jobs.py, export.py, server.py); src/factory/application/drafts.py, intent.py, plan.py and task.py, src/factory/draft.py and src/factory/cli/ (the option --draft-head); src/factory/center/next/src/ (Change.tsx and PlanDraft.tsx new; Act, App, Draft, Inbox, Intent, Overview, Plans, Project, Session, shared, actions, drafts) and the rebuilt dist; the contract (openapi.json, contract.md, schemas draft and job, fixtures) and command-line.md; tests test_plan_draft_approval.py and change.test.tsx new, test_action_routes.py, test_export.py, drafts.test.tsx and readonly.test.tsx extended; the report in docs/05-evaluation/reports/2026-12-26-c2-p6-actions-wording/.
- **Human review:** Open.
