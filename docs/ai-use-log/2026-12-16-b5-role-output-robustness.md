# wp/b5-role-output-robustness, 16 Dec 2026

- **Date:** 16 Dec 2026
- **Tool and model:** Claude Code, Claude Fable 5.1
- **Task:** The change the owner's review of pull request #116 asked for: `read_document` returns the first candidate object that holds the required field (`verdict` for a review, `ranked` for the General Manager), so that prose before a colon read as YAML and a fence quoting the diff do not win over the answer; both cases as fixtures; the report updated; pushed to the same branch, not marked ready.
- **Result and affected files:** `src/factory/role_output.py`, `src/factory/adapters/http_role.py`, `tests/unit/test_role_output.py`, the report under `docs/05-evaluation/reports/2026-12-15-b5-role-output-robustness/`. No real API call, no key anywhere; `approvals.md`, `verification.md` and every accepted decision record untouched.
- **Human review:** Open
