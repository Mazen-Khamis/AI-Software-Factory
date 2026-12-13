# wp/fix-ai-use-log, 13 Dec 2026

- **Date:** 13 Dec 2026
- **Tool and model:** Claude Code, Claude Fable 5.1
- **Task:** Fix the red `main` of the factory, from a brief of the owner, on the branch `wp/fix-ai-use-log` from `main` (rules 5, 7 and 11 of `AGENTS.md`: the agent's own branch pushed with the agent's own credential, a draft pull request opened, nothing marked ready or merged; in the agent's own clone; the whole suite in a container of the agent's own as CI runs it). Cause: `tests/unit/test_ai_use_log.py` failed on `main` because the archive `docs/ai-use-log.md`, frozen at entry 95, got a row 96 from `wp/ui0-next` (PR #88) under the old rule 7.
- **Result and affected files:** Row 96 removed from `docs/ai-use-log.md`, so that the archive ends at entry 95 again, nothing else changed there; its content moved to `docs/ai-use-log/2026-12-13-ui0-next.md`; in `docs/ai-use-log/2026-12-13-backend-night-1.md` the handover path, written with a form feed in place of the backslash and the f, corrected to `C:\factory-handover` (the only control character found in `docs/`, the tool and its test); this entry. `tools/ai_use_log.py` reports no problem; the whole suite green in the container.
- **Human review:** Open
