# Report: the setup guide of ADR-0015, the push of the coding agent

Branch `wp/adr-0015-setup-guide` from `origin/main` (7daeecc), 9 Dec 2026. Documents only. No push. The owner was away; the open points are questions.

## 1. Read this first

1. **One new guide,** [agent-push-setup.md](../../../04-engineering-process/agent-push-setup.md): the machine account with its second factor, the collaborator invitation, the ruleset `agent-branches`, the classic token with `public_repo` only, its storage in the credential store of the Windows user `factory-agent` and in no file, the acceptance tests AT-1 to AT-11 of ADR-0015 as a checklist with the expected refusal of GitHub for each, and revocation. Exactly what RC-011 says, nothing beyond it.
2. **Nothing else changed.** `AGENTS.md`, rule 5, the skill `factory-work-package`, development-workflow.md and agent-windows-user.md are as they were; their new wording is in section 9 of the guide for the follow-up package, rule 5 verbatim from ADR-0015.
3. **Every label comes from a page of GitHub's documentation read on 9 Dec 2026**, cited at the step. Where a page does not state what the step needs, the guide says so (section 3 of this report lists these).
4. **One finding against ADR-0015's acceptance test AT-3:** the ruleset `agent-branches` excludes `wp/**`, so the agent may delete its own `wp/*` branches, while AT-3 expects "Restrict deletions" to refuse `git push origin :wp/at-push`. The guide reads AT-3 as holding for every branch outside `wp/` and asks (question 1).
5. **The guide is marked "not yet run".** Only the owner can run it; its status line changes with the date the tests passed.

## 2. What was written

`docs/04-engineering-process/agent-push-setup.md`, ten sections: 0 what you need; 1 the machine account (Terms of Service B.3 quoted: one free machine account beside the personal account; two-factor authentication with the authenticator app; recovery codes kept away from the agent's user); 2 the collaborator invitation; 3 the ruleset `agent-branches` with the four rules by their labels; 4 the token; 5 storing it with `gh auth login --with-token` from standard input, `gh auth setup-git`, and the two checks that it is in the credential store and in no file; 6 the agent's first push to `wp/at-push`; 7 the checklist AT-1 to AT-11; 8 revocation in three steps; 9 the follow-up wording; open points.

## 3. Decisions I took

- **The "write role" of a personal repository.** The documentation of the invitation screen offers no choice of role and says only "collaborator access". The guide states that this is the write role for a personal repository and sends the owner to AT-1 to AT-4 to see that the rulesets bound it. If the owner's screen does offer a role, the write role is the one to pick.
- **The bypass option.** The documentation does not show the label of the repository admin entry in the bypass dialog; the guide says what the dialog is for and that the admin is the owner alone.
- **The target of the ruleset:** include all branches, exclude by pattern `wp/**`, with the fnmatch note of the documentation; the two menu entries are not named by the documentation and the guide says so.
- **The token's expiry.** The documentation does not list the periods offered for a classic token; the guide says to choose a date at most one year ahead and never "No expiration" if it is offered.
- **Pasting the token from standard input**, never as an argument, because the PowerShell history is a file; and clearing the clipboard afterwards. The second check, that `hosts.yml` holds no `oauth_token`, comes from the manual's sentence that `gh` falls back to a plain-text file when no credential store is found.
- **`cmdkey /list`** as the check that the credential store holds the token: the manual says "system credential store" without naming Windows; AT-10 of ADR-0015 already names `cmdkey`.
- **Rule 5 verbatim from ADR-0015**, decision point 6; three lines of the skill written out; the other three documents named with one sentence each, because the brief asked for the wording of rule 5 and the skill.

## 4. Questions for the owner

1. AT-3: accept that the agent may delete its own `wp/*` branches (the exclusion of `wp/**` from `agent-branches`), or add a third ruleset on `wp/**` with "Restrict deletions" and "Block force pushes" only? RC-011 names no such ruleset, so the guide does not describe it.
2. The three open points of ADR-0015 the guide meets: the owner's own direct pushes to `main` (AT-11), the expiry of the token, and whether the agent may mark a pull request ready (AT-6).
3. Whether the follow-up package may also change development-workflow.md and agent-windows-user.md as section 9 sketches, or rule 5 and the skill only.

## 5. Uncertain or not done

- Not run: no account, token or ruleset was made; the agent has no GitHub login and made none (rule 10 of `AGENTS.md`).
- Two documentation pages returned 404 on 9 Dec 2026 (the page on multiple accounts and the page on permission levels of a personal repository); the Terms of Service and the invitation page were used instead.
- The labels are those of the documentation, not of a screen seen; GitHub changes labels, and the cited page is the place to look when one is not found.

## 6. Checks

Documents only. In the agent's container, `tests/unit/test_references.py` and `tests/unit/test_conflict_markers.py`: `11 passed in 0.52s`. On Windows after the commit, `python -I tools/check_protected_files.py origin/main HEAD`: `protected-files: no finding.` `AGENTS.md`, the skill, `approvals.md`, `verification.md`, `changes.md` and every accepted decision record untouched.

## 7. Diff size

One new guide, this report and three rows (the index of the guides, the index of the reports, the log), 222 lines inserted, all documents.
