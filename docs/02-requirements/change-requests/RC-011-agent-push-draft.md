# RC-011 (draft): The Coding Agent Pushes Its Own Work-Package Branches and Opens Draft Pull Requests

Status: **proposed, not approved.** Draft 1, 8 Dec 2026, written by a coding agent from a task of the human. Nothing of it is in force: no account, no token, no ruleset and no line of `AGENTS.md` was changed. The decision behind it is [ADR-0015](../../03-architecture/adr/ADR-0015-agent-push.md) (proposed). The row of section 1 is for the human to enter in [changes.md](../changes.md); the requirement row of section 2 is for the human to enter in [05-security.md](../05-security.md) with the approval of the change.

## 1. The row for `changes.md`

| ID | Date | Affected IDs | What changed | Reason | Effects on requirements, tests, architecture, effort | Approved by, date |
| --- | --- | --- | --- | --- | --- | --- |
| RC-011 | 8 Dec 2026 | New: SR-049. Rule 5 of `AGENTS.md`; development-workflow.md, sections 1, 3, 5 and 7; agent-windows-user.md, step 5 | Proposed, not in force: the coding agent may push its own branches `wp/<topic>` to the repository of the factory and open a draft pull request for each, with a credential of its own (ADR-0015, decision points 1 to 4): a personal access token (classic) of a machine account of the human, collaborator with the write role, scope `public_repo` only, no `workflow`, expiry at most one year, kept in the credential store of Windows for the user `factory-agent` and in no file. Before the token exists, two rulesets of the repository are in force: `main` (restrict updates and deletions, block force pushes, pull request required, required checks `tests` and `protected-files`) and `agent-branches` (every branch except `wp/**`: restrict creations, updates and deletions, block force pushes), both with the repository admin as the only bypass. The agent never merges, never approves, never pushes `main`, `factory-records`, an `owner/*` branch or a workflow file, and holds no credential for a project repository; the human merges every pull request. The bundle stays the way for a workflow change and the fallback for a refused push. | Every work package reaches the human as a bundle that the human fetches, pushes and turns into a pull request, 10 to 15 minutes each; 11 bundles from 5 to 8 Dec 2026. Stage B multiplies the runs. Today `main` of the repository of the factory is protected by no rule at all (ADR-0015, context 4). | Requirements: one new row SR-049 (section 2); no approved row changes. Tests: none of code; the eleven acceptance tests of ADR-0015 are run by the human and recorded in `verification.md`; `tests/unit/test_protected_files.py` stays as it is. Architecture: ADR-0015. Documents: rule 5 of `AGENTS.md` as ADR-0015, point 6, words it; development-workflow.md, sections 1 (credentials), 3 (step 6, who opens the pull request), 5 and 7 (the repository is public; `tests` and `protected-files` become required checks); agent-windows-user.md, step 5 (the sign-in of the agent's account, the bundle as fallback); the skill `factory-work-package` ("Do not push. The owner pushes."). Effort: one hour of the human once (ADR-0015, option B); no work package of code. | |

## 2. The requirement row proposed (for `05-security.md`)

Stage `B`, state `active`, to take effect only with the approval of RC-011. If the human wants it in force before stage B starts, the stage is `A` with the same text.

| ID | Requirement | Source | Stage | State | Verification |
| --- | --- | --- | --- | --- | --- |
| SR-049 | A coding agent that pushes to the repository of the factory must do so with a credential of its own that reaches this repository only, that is not the human's login, that cannot change a workflow file, that is kept in the credential store of its own operating-system user and in no file, and that expires. The repository must refuse, by a rule of its own and not by agreement, every update of the default branch, every creation, update or deletion of a branch outside `wp/`, and every merge by that credential; the human merges every pull request. The credential must give no access to any project the factory works on. (Stage B precondition, RC-011, ADR-0015.) | G4, P3 via SR-001, SR-006 and CR-005 | B | active | Inspection: the account, its role, its token scope and expiry, and the two rulesets are read in the settings of the repository; `gh auth status` on the agent's user names the account and the scope. Test (by the human, ADR-0015, AT-1 to AT-11): a push to `main`, to a branch outside `wp/`, a force push, a deletion, a merge, an approval of the agent's own pull request, a push of a changed workflow file, and a push to a project repository are each refused by GitHub; removing the collaborator ends the access within a minute; no file of the agent's user holds the token. |

## 3. What the change does not do

- It changes no approval, no signature and no key of the factory or of a project (SR-005, SR-006, ADR-0005, ADR-0013). A pull request review is not an approval (ADR-0011, point 3).
- It gives the agent nothing for the projects: the core keeps the human's `gh` login for task branches (github-and-ci.md, section 1), and `factory-agent.yml` keeps `contents: read`.
- It builds no code. A tool that mints short-lived tokens (ADR-0015, option D) is a later change, if stage B needs the factory itself to push on behalf of its runs.

## 4. Order of the steps if approved

1. The human enters the row of section 1 and the row of section 2, and words rule 5 of `AGENTS.md` as ADR-0015, point 6.
2. The human creates the two rulesets and makes `tests` and `protected-files` required checks; runs AT-1 to AT-4 and AT-11 with the human's own account first (a push to `main` from the clone of the human is then refused or accepted as open point 2 of ADR-0015 decides).
3. The human creates the machine account, invites it with the write role, makes the token, and signs the agent's Windows user in; the agent never sees the token in clear text except in the one command of the sign-in, which the human types.
4. The human runs AT-5 to AT-10 and records the result in `verification.md`.
5. Only then does a work package of the agent end with a push and a draft pull request instead of a bundle. The first three packages end with both, so that the human can compare the branch on GitHub with the bundle.

## 5. Open before approval

Open points 1 to 5 of ADR-0015: machine account or organization; whether the human's own direct pushes to `main` are refused as well; the expiry of the token; whether the agent may mark a pull request ready; whether the time per package is measured for the KPI baseline.

## 6. Approval

| Approved by, date |
| --- |
| |
