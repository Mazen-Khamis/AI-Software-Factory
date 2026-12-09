# Report: wp/adr-agent-push

8 Dec 2026, coding agent (Claude Code), branch `wp/adr-agent-push` from `origin/main` `6e03be5`. Documents only: no code, no setting, no account, no token. Nothing pushed; the owner pushes.

## 1. Read this first

1. **Recommendation, in five lines.** Let the agent push its own `wp/*` branches and open draft pull requests with a credential of its own: a personal access token (classic) of a machine account of the owner, collaborator with the write role, scope `public_repo` only and no `workflow`, expiring within a year, kept in the Windows credential store of the user `factory-agent`. Before the token exists, two rulesets with the repository admin as the only bypass: `main` (restrict updates and deletions, block force pushes, pull request and the checks `tests` and `protected-files` required) and `agent-branches` (every branch except `wp/**`: restrict creations, updates and deletions). GitHub then refuses, not `AGENTS.md`: a push to `main`, a merge, a branch outside `wp/`, a force push, a deletion, a changed workflow file, an approval of the agent's own pull request. The bundle stays for workflow changes and as fallback. Nothing is built; the owner spends about an hour once and about two minutes per package instead of ten to fifteen.
2. **Two facts from the documentation changed the brief's option B.** A fine-grained token cannot be used by a collaborator "to contribute to repositories where the user is an outside or repository collaborator", so a fine-grained token of a separate account does not reach the owner's repository; a classic token of narrow scope does. And "Pull request authors cannot approve their own pull requests", which is why a separate identity is worth more than a token of the owner's account (option C).
3. **`main` of this repository is protected by nothing today.** The repository has been public since v0.1.0, so rulesets and protection are available for it, but none is set; `development-workflow.md`, sections 5 and 7, still describe it as private and unprotectable. The ADR names this as context 4 and leaves the text change to the owner (it is a document of the workflow, not of this package).
4. **Option C (a token of the owner's account) is argued against**, because GitHub cannot stop the repository admin from merging or pushing `main`, and every action of the agent would appear as the owner's. Option D (a GitHub App) is the stronger form for stage B, when the factory itself pushes on behalf of its runs and a tested tool mints the one-hour tokens; option E (deploy key) saves the push but not the pull request and has no expiry.
5. **Eleven acceptance tests** for the owner (ADR-0015, "Acceptance tests"), each a refusal that must be seen before the first real push; AT-5 (workflow file refused by scope) is the one whose behaviour the documentation describes in one sentence only.

## 2. What was written

| File | Content |
| --- | --- |
| `docs/03-architecture/adr/ADR-0015-agent-push.md` | Status proposed. Threat model T1 to T10 with the existing control and the one the recommendation adds; options A to E and B2 with what GitHub enforces (quoted from its documentation, with the page), cost to the owner, revocation, where the credential lives on the agent's Windows user, what still needs the owner; the two rulesets; decision in eight points, with the proposed wording of rule 5 of `AGENTS.md` and the invariants that hold whatever is chosen; reasons; remaining risks; acceptance tests AT-1 to AT-11; five open points; "Accepted by: Open" |
| `docs/02-requirements/change-requests/RC-011-agent-push-draft.md` | The row for `changes.md` (for the owner to enter), the proposed requirement row SR-049 (stage B, or A if the owner wants it sooner), what the change does not do, the order of the steps if approved, the open points, an empty approval table |
| `docs/05-evaluation/reports/README.md` | one row for this report |
| `docs/ai-use-log.md` | row 84 |

## 3. Decisions taken

- **The ADR is about the repository of the factory only.** The projects keep the owner's `gh` login in the core and `contents: read` in the agent job; the brief's "never pushes factory-records" is met by the agent having no credential for any project at all (T2), not by a rule on a branch the factory repository does not have.
- **RC-011 is the next free number**; the brief named it. The requirement row is SR-049, the next free security row after SR-048.
- **The documentation was read on 8 Dec 2026** from docs.github.com through a fetch of the pages; quotations are under 125 characters and the page is named at each. Where a page does not state a thing (rulesets on public repositories of personal accounts, attribution of deploy-key pushes, the exact refusal of a workflow file without the scope), the ADR says "not stated" and sends it to an acceptance test. That rulesets work on a public repository of a personal account is shown by `trusscalc` (VR-013, VR-016), not by a page.
- **The bundle count is 11**, from the files in `C:\factory-handover` (5 to 8 Dec 2026); 10 of them are named in reports. The minutes per bundle are the owner's estimate from the brief, not a measurement; the ADR says so (context 2, open point 5).
- **No change to `development-workflow.md`** although its sections 5 and 7 are stale: the brief says documents of the package only, and the stale text is a finding for the owner, listed in section 1, point 3.

## 4. Open for the owner

The five open points of ADR-0015: machine account or an organization together with ADR-0011; whether the owner's own direct pushes to `main` are refused as well; the expiry of the token; whether the agent may mark a pull request ready; whether the time per package is measured for the KPI baseline (package 3 of tonight leaves the blank for it).

## 5. Checks

| Check | Output |
| --- | --- |
| `pytest tests/unit/test_references.py tests/unit/test_protected_files.py` (container, the document tests: every relative link and anchor resolves; the protected-files rule) | `28 passed in 41.12s` |
| whole unit suite (container) | `1574 passed, 15 skipped in 932.66s`, exit 0 |
| `actionlint .github/workflows/*.yml src/factory/project_files/.github/workflows/*.yml` (container) | exit 0 |
| `tools/make_gate_script.py --check`; `tools/check_packages.py` (container) | `ok`, exit 0; `ok`, exit 0 |
| `python -I tools/check_protected_files.py origin/main HEAD` (Windows, after the commit) | no finding, exit 0; the new ADR adds the one line `Open` under "Accepted by", which the check allows |

## 6. Diff size

Two new documents and two rows: about 260 added lines, no deletion. Over 400 lines is not reached.
