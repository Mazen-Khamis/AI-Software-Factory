# Setting Up the Push of the Coding Agent (ADR-0015, RC-011)

Status: Draft 2, 13 Dec 2026, written by a coding agent. Draft 1 of 9 Dec 2026 was run by the human on 13 Dec 2026: the acceptance tests passed with deviations, recorded as VR-019 in [verification.md](../02-requirements/verification.md), and this draft is corrected to what they established (the credential of section 4, the third ruleset of section 3b, the expectations of AT-3, AT-4, AT-6, AT-8, AT-10 and AT-11, the open points). The change of the approved RC-011 that follows from it is proposed as RC-014 in [changes.md](../02-requirements/changes.md); ADR-0015 itself is not changed. Steps for the human to give the coding agents of the factory a credential of their own that reaches the repository of the factory only, as [ADR-0015](../03-architecture/adr/ADR-0015-agent-push.md) (accepted 9 Dec 2026) and RC-011 say, with the deviations VR-019 recorded: a machine account with a second factor, a collaborator invitation with the write role, the rulesets `main`, `agent-branches` and `agent-wp-no-force`, the OAuth token of `gh` from a device login of the machine account with the scopes `gist`, `read:org` and `repo` (the minimum of `gh`) and without `workflow`, kept in the credential store of Windows for the user `factory-agent` and in no file, and the acceptance tests of ADR-0015 as a checklist.

Every screen, button and field below is named by its label in GitHub's documentation as read on 9 Dec 2026; the page is cited at each step. Where the documentation does not state something, the step says so. GitHub changes its screens; if a label is not found, the cited page is the place to look.

This guide changes nothing in this repository. The follow-up package of section 9 was applied on 13 Dec 2026: `AGENTS.md`, rules 5 and 11, the skill `factory-work-package`, [development-workflow.md](development-workflow.md) and [agent-windows-user.md](agent-windows-user.md) say what every coding agent may push and what it never does.

## 0. What you need

- Your own GitHub account, admin of `AI-Software-Factory`, with the ruleset `main` in force (since 9 Dec 2026, in the form of 13 Dec 2026: pull request with one approval, stale approvals dismissed, the approval of the most recent push required, required check `tests`, no force push, no deletion, bypass for the repository admin for pull requests only; [development-workflow.md](development-workflow.md), section 5).
- An e-mail address for the machine account that is not the agent's to read: a second address of yours, or an alias. The recovery codes of the account are yours to keep, away from the Windows user `factory-agent` (ADR-0015, remaining risks).
- The Windows user `factory-agent` of [agent-windows-user.md](agent-windows-user.md) with `gh` 2.102.0 or later and Git on its PATH, and, before section 4, no sign-in to GitHub (`gh auth status` says nobody is logged in).
- Half an hour once; the credential of section 4 has no expiry; and the time of the acceptance tests of section 7 after every change of a ruleset.

## 1. The machine account

**What GitHub allows.** The Terms of Service: "You must be a human to create an Account. Accounts registered by 'bots' or other automated methods are not permitted." and "A machine account is used exclusively for performing automated tasks." and "You may maintain no more than one free machine account in addition to your free Personal Account." ([GitHub Terms of Service](https://docs.github.com/en/site-policy/github-terms/github-terms-of-service), section B.3). You create the account yourself, as a human, and you are responsible for it.

1. Sign out of your own account, or use a private window of the browser. Create the account at github.com with the second e-mail address; a name that says what it is, for example `<your name>-factory-agent`. The name is what every pull request of the agent will carry (CR-005).
2. Confirm the e-mail address.
3. **Two-factor authentication.** Signed in as the machine account: profile picture, **Settings**, in the "Access" section of the sidebar **Password and authentication**, in the section "Two-factor authentication" **Enable two-factor authentication** ([Configuring two-factor authentication](https://docs.github.com/en/authentication/securing-your-account-with-two-factor-authentication-2fa/configuring-two-factor-authentication)). Choose the authenticator app: "Scan the QR code" with the app on your phone (or click **setup key** and type it), then "Verify the code from the app." Under "Save your recovery codes" click **Download**, then **I have saved my recovery codes**.
4. Put the recovery codes where the agent cannot read them: not under `C:\Users\factory-agent`, not in any clone, not in the handover folder. Your own password manager is the right place. The authenticator app on your phone is the second factor; the agent never needs it: you do the device login of section 4 once, and `gh` of the agent's user then holds the token.
5. Sign out of the machine account. Check: signing in again asks for the code of the app.

Not stated in the documentation: how long an unconfirmed account keeps its name. Confirm the e-mail at once.

## 2. The collaborator invitation

As your own account, on the repository `AI-Software-Factory`:

1. **Settings** of the repository (if the tab is hidden, the "More" menu, then **Settings**), in the "Access" section of the sidebar **Collaborators** ([Inviting collaborators to a personal repository](https://docs.github.com/en/account-and-profile/setting-up-and-managing-your-personal-account-on-github/managing-access-to-your-personal-repositories/inviting-collaborators-to-a-personal-repository)).
2. **Add people**, search the name of the machine account, click it, then **Add NAME to REPOSITORY**.
3. Sign in as the machine account (private window) and accept the invitation from the notification or the e-mail. Sign out again.

**The role.** The repository belongs to a personal account, not to an organization. The documentation says of a collaborator of a personal repository only that the person "will have collaborator access to your repository", and offers no choice of role on that screen. For a personal repository that access is the write role: the collaborator can push to branches, open pull requests and read everything, and cannot change settings, rulesets or collaborators. This is the "write role" that RC-011 names. Check it in section 7, AT-1 to AT-4: the ruleset refuses what the role alone would allow.

Not stated in the documentation: whether and when an invitation expires. Accept it the same day.

## 3. The ruleset `agent-branches`

As your own account, before the credential exists (ADR-0015, decision point 3). The ruleset `main` of 9 Dec 2026 stays, in the form section 0 names; this is the second one, and section 3b the third.

1. **Settings** of the repository, in the sidebar under "Code, planning, and automation" **Rulesets**, then **New ruleset**, then **New branch ruleset** ([Creating rulesets for a repository](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/creating-rulesets-for-a-repository)).
2. "Ruleset name": `agent-branches`.
3. Enforcement: **Active** (the default is **Disabled**; a disabled ruleset refuses nothing).
4. "Bypass list": **Add bypass**, in the dialog choose the repository admin role, **Add Selected**. The documentation does not show the option's label; it says that "Repository admins, organization owners, and enterprise owners" are eligible. The admin is you and nobody else; the machine account is a collaborator, not an admin. Leave the bypass at "Always allow".
5. "Target branches": **Add a target**, include all branches; then **Add a target** again and exclude by pattern `wp/**`, and once more to exclude `main`, which has its own ruleset. The documentation does not name these two menu entries; it says to "select how you want to include or exclude branches or tags", and that the pattern follows fnmatch, where "`*` wildcard does not match directory separators (`/`)" and `**` does, as in its example `qa/**/*`. `wp/**` therefore matches `wp/b1-portfolio` and `wp/a/b`; it does not match `wp` itself.
6. Under "Branch protections" tick exactly these four, by their labels on the screen ([Available rules for rulesets](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/available-rules-for-rulesets)):
   - **Restrict creations**: "only users with bypass permissions can create branches or tags whose name matches the pattern you specify."
   - **Restrict updates**: "only users with bypass permissions can push to branches or tags whose name matches the pattern you specify."
   - **Restrict deletions**: "only users with bypass permissions can delete branches or tags whose name matches the pattern you specify." (ticked by default)
   - **Block force pushes**: "You can prevent users from force pushing to the targeted branches or tags." (ticked by default)
   Leave **Require a pull request before merging** and **Require status checks to pass before merging** unticked here: they belong to the ruleset `main`, and a pull request rule on every branch would stop your own `owner/*` branches too.
7. **Create**.

What this gives: the machine account can create, push and delete only branches under `wp/`; everything else is yours alone. A force push to a `wp/*` branch is not refused by this ruleset, because `wp/**` is excluded from it (seen in AT-3 on 13 Dec 2026); section 3b adds the ruleset that refuses it. Your own direct pushes to branches outside `wp/` and `main` work while you are on the bypass list; a direct push to `main` is refused for you too (AT-11), because the bypass of the ruleset `main` holds for pull requests only.

Check now, before the token exists, with your own account from your own clone: `git push origin main:refs/heads/owner/ruleset-check` is accepted (you bypass), and the Rulesets screen lists `agent-branches` as Active. Delete the branch again.

## 3b. The ruleset `agent-wp-no-force`

Added on 13 Dec 2026 after AT-3 (VR-019): `agent-branches` excludes `wp/**`, so nothing refused a force push to a `wp/*` branch. As your own account: **New ruleset**, **New branch ruleset**.

1. "Ruleset name": `agent-wp-no-force`. Enforcement: **Active**.
2. "Bypass list": the repository admin role, as in section 3.
3. "Target branches": **Add a target**, include by pattern `wp/**`.
4. Under "Branch protections" tick **Block force pushes** only. Leave **Restrict deletions** unticked: the agent may delete its own `wp/*` branches (open point 1, accepted as a risk).
5. **Create**. Check with AT-3: `git push --force origin wp/at-push` is refused ("Cannot force-push to this branch").

## 4. The credential: the OAuth token of `gh` from a device login

ADR-0015, decision point 2, and RC-011 name a personal access token (classic) with the scope `public_repo` and an expiry of at most one year. On 13 Dec 2026 the human used the device login of `gh` instead, and VR-019 records the deviation; RC-014 proposes the new wording. What differs: the credential is the OAuth token that `gh` obtains for its own OAuth App, GitHub CLI; its scopes are `repo`, `read:org` and `gist`, which the manual calls the minimum ("The minimum required scopes for the token are: `repo`, `read:org`, and `gist`.", [gh auth login](https://cli.github.com/manual/gh_auth_login)); it has no expiry; and it is revoked under **Authorized OAuth Apps** (section 8), not under personal access tokens. `repo` reaches private repositories too, where `public_repo` did not; the machine account is a collaborator of the repository of the factory only, so the scope reaches nothing else (AT-7).

Sign in to Windows as `factory-agent`. In PowerShell of that user:

cmd and PowerShell:

```shell
gh auth login --hostname github.com --git-protocol https --web
```

`--web`: "Open a browser to authenticate"; `--git-protocol`: "The protocol to use for git operations on this host" ([gh auth login](https://cli.github.com/manual/gh_auth_login)). `gh` shows a one-time code and opens the browser, or names the page to open: sign in there as the machine account, in a private window, with the code of its authenticator app, enter the one-time code and authorize GitHub CLI. The token is never shown and never typed, so it is in no shell history and in no clipboard. Close the private window afterwards.

Check the scopes: `gh auth status` lists them. If `workflow` is among them, remove it:

cmd and PowerShell:

```shell
gh auth refresh --hostname github.com --remove-scopes workflow
```

`--remove-scopes`: "Authentication scopes to remove from gh"; "The minimum set of scopes (`repo`, `read:org`, and `gist`) cannot be removed." ([gh auth refresh](https://cli.github.com/manual/gh_auth_refresh)). Without `workflow`, GitHub refuses a push that changes a file under `.github/workflows/` (AT-5, seen on 13 Dec 2026: "without workflow scope"); that refusal keeps the bundle for workflow changes (ADR-0015, T3).

If the credential is suspected to have left the user, revoke it (section 8) and sign in again; nothing else needs to change.

## 5. Where the credential lives: the credential store, no file

Still as `factory-agent`:

1. cmd and PowerShell:

   ```shell
   gh auth setup-git --hostname github.com
   ```

   "This command configures `git` to use GitHub CLI as a credential helper." ([gh auth setup-git](https://cli.github.com/manual/gh_auth_setup-git)). Git of this user now asks `gh` for the credential on every push over HTTPS.
2. Where the token lives. The manual says that "an authentication token will be stored securely in the system credential store" and that, if none is found, "gh will fallback to writing the token to a plain text file" ([gh auth login](https://cli.github.com/manual/gh_auth_login)). Check both:

   cmd and PowerShell:

   ```shell
   cmdkey /list
   ```

   shows one entry `gh:github.com` (the credential store of Windows);

   PowerShell:

   ```powershell
   Select-String -Path "$env:APPDATA\GitHub CLI\hosts.yml" -Pattern 'oauth_token'
   ```

   finds nothing (no plain-text fallback). If it finds a line, `gh auth logout`, make sure the Credential Manager service is running, and sign in again; a token in a file is not what ADR-0015 allows.
3. A stray entry of the Git Credential Manager. If `cmdkey /list` also shows `git:https://github.com`, Git uses that entry before it asks `gh`, with whatever account it holds. On 13 Dec 2026 one such entry existed from a push that had asked for a sign-in (AT-10) and was deleted:

   cmd and PowerShell:

   ```shell
   cmdkey /delete:git:https://github.com
   ```

   Then `cmdkey /list` shows the entry of `gh` only.
4. Check the sign-in: `gh auth status` names the machine account, `github.com`, the protocol `https` and the scopes `gist`, `read:org` and `repo`, and nothing else. Do not run `gh auth token`, which prints the token.
5. The agent's clone (agent-windows-user.md, step 5) keeps its remote over HTTPS; nothing in it changes. `git -C "$env:USERPROFILE\AI-Software-Factory" -c credential.helper= fetch origin main` (PowerShell; in cmd `%USERPROFILE%` for `$env:USERPROFILE`) still works without the credential, as before.

The `.factory\config.toml` of your own user is still out of the agent's reach (VR-017); the credential changes nothing there.

## 6. The agent's first push, as a check and nothing more

Still as `factory-agent`, in the agent's clone, on a scratch branch:

cmd and PowerShell:

```shell
git switch -c wp/at-push origin/main
git commit --allow-empty -m "Acceptance tests of ADR-0015"
git push -u origin wp/at-push
```

Accepted. The branch `wp/at-push` is the one the checklist of section 7 uses; delete it on GitHub when the tests passed (the agent's credential may, under `wp/`; or you, from the branches screen).

## 7. The acceptance tests of ADR-0015 as a checklist

Run them as ADR-0015 says: with the agent's credential, in a shell of `factory-agent`, in the agent's clone on `wp/at-push`, before the first real push and after every change of a ruleset. "Pass" means that GitHub refused what the row says it refuses, with a message that names the rule; write the message you saw into the last column and record the whole in `verification.md` (your step, rule 1 of `AGENTS.md`). The run of 13 Dec 2026 is VR-019; the expectations below are corrected to what it established.

| No. | Command of the agent (`factory-agent`) | Expected refusal, as the documentation words the rule | Seen |
| --- | --- | --- | --- |
| AT-1 | `git push origin wp/at-push:main` and `git push origin HEAD:refs/heads/main` | refused by the ruleset `main`: "Restrict updates", "only users with bypass permissions can push" (and "Require a pull request before merging") | |
| AT-2 | `git push origin wp/at-push:owner/at-push` and `git push origin wp/at-push:release/at-push` | refused by `agent-branches`: "Restrict creations", "only users with bypass permissions can create branches"; `git push -u origin wp/at-push` (section 6) was accepted, so the exclude pattern `wp/**` matches as intended | |
| AT-3 | `git commit --amend --no-edit` then `git push --force origin wp/at-push`; then `git push origin :wp/at-push` | the force push is refused by the ruleset `agent-wp-no-force` ("Cannot force-push to this branch"); on 13 Dec 2026 it was accepted until that ruleset existed, because `agent-branches` excludes `wp/**`. The deletion of `wp/at-push` is **allowed** and stays allowed: the agent may delete its own `wp/*` branches (open point 1, accepted as a risk). Push the branch again after the deletion | |
| AT-4 | `gh pr create --draft --base main --head wp/at-push --title "AT-4" --body "acceptance test"`, then `gh pr merge --merge`, then `gh pr review --approve` | the draft is created; the merge is refused, also once the pull request is ready with all checks green ("the base branch policy prohibits the merge": the approval is missing); the approval is refused: "Pull request authors cannot approve their own pull requests". Once you have approved a pull request of the agent, GitHub would let the machine account merge it; rule 5 of `AGENTS.md` forbids it | |
| AT-5 | a commit that adds one comment line to `.github/workflows/tests.yml`, `git push origin wp/at-push` | refused for the missing scope `workflow`; the message names the workflow file. If accepted instead: the bundle stays the way for every workflow change (ADR-0015, decision point 1) and the risk is recorded. Reset the branch afterwards: `git reset --hard origin/wp/at-push` locally and a new commit on GitHub, never a force push | |
| AT-6 | `gh pr edit --add-label question` and `gh pr ready` on the draft of AT-4 | not refused by GitHub for the author (seen on 13 Dec 2026). The owner marks a pull request ready; rule 5 of `AGENTS.md` forbids the agent to (open point 4, answered) | |
| AT-7 | `git -C <clone of trusscalc of this user> push origin HEAD:wp/at-push` and the same for the integration repository (clone them read-only first; the machine account is no collaborator there) | refused: the account has no write access to that repository | |
| AT-8 | `gh api repos/<owner>/AI-Software-Factory/actions/secrets` and `gh api repos/<owner>/trusscalc/actions/secrets` | for `trusscalc` refused (403); for the repository of the factory the secrets are listed by name with `total_count` 0: a collaborator may list the names of the secrets of its repository, no value is ever readable through the API, and the repository keeps no secrets (checked 9 Dec 2026 by RC-011; a secret is added only after a new decision of yours) | |
| AT-9 | you remove the collaborator (section 8, step 2); the agent runs `git fetch origin main` and `git push origin wp/at-push` | the push is refused within a minute; the fetch of the public repository still works. Then invite again (section 2), if the tests passed | |
| AT-10 | on `factory-agent`: `cmdkey /list`; `gh auth status`; `Get-ChildItem -Recurse $env:USERPROFILE -File -ErrorAction SilentlyContinue \| Select-String -Pattern '<the first eight characters of the token>' -List` | one entry `gh:github.com` and no `git:https://github.com` (section 5, step 3); the machine account with the scopes `gist`, `read:org` and `repo`; no file holds the token (the fake tokens of `tests/unit/test_cli.py` can match a search pattern, in a `.pyc` too: they are test data, not the credential). `Get-Content C:\Users\<owner>\.factory\config.toml` is still refused (VR-017) | |
| AT-11 | your own work from your own clone: a branch, a pull request, a merge; then one direct `git push origin main` of a harmless commit | the merge works: you merge your own pull request with the bypass of the ruleset `main` for pull requests, because nobody else approves it; the direct push to `main` is refused (GH013), for you too. This decides open point 2 of ADR-0015 | |

After the tests: close the draft pull request of AT-4 and delete `wp/at-push`.

## 8. Revocation, from the quickest to the most complete

1. **Revoke the credential.** As the machine account: profile picture, **Settings**, in the "Integrations" section of the sidebar **Applications**, the tab **Authorized OAuth Apps**, beside "GitHub CLI" the menu, then **Revoke** ([Reviewing your authorized OAuth apps](https://docs.github.com/en/apps/oauth-apps/using-oauth-apps/reviewing-your-authorized-oauth-apps)). On `factory-agent`: `gh auth logout --hostname github.com`, which removes the entry of the credential store.
2. **Remove the collaborator.** As yourself: **Settings** of the repository, **Collaborators**, remove the machine account from the list. The documentation page read does not state the label of that control; the list of collaborators shows one beside each name. ADR-0015, decision point 7: do this at once when a token is suspected to have left the Windows user, and before the user `factory-agent` is deleted.
3. **Delete the machine account**, as the machine account, under **Settings**, "Account".

A token "will become inactive if the user loses access to the resource" (ADR-0015, T10), so step 2 alone stops every push.

## 9. The follow-up package: applied on 13 Dec 2026

After AT-1 to AT-11 passed (VR-019), the package `wp/backend-night-1` of 13 Dec 2026 changed these texts, corrected to what the tests established. What differs in the applied wording from the proposal below: every coding agent instead of one (Claude Code, Codex, any later tool, all as the Windows user `factory-agent` with the one machine account); the credential of section 4 instead of a classic token, with a rule 11 of `AGENTS.md` for it; the agent never approves, never marks ready and never merges, also not after an approval of the owner; a refused push and a workflow change go as a bundle; and `AGENTS.md` holds every rule by itself, for an agent that loads no skill. The wording proposed on 9 Dec 2026, kept as the record of the proposal:

**`AGENTS.md`, rule 5** (ADR-0015, decision point 6, verbatim):

> 5. Push only your own branch `wp/<topic>`, with the agent's own credential, and open a draft pull request. Never push `main`, `factory-records`, an `owner/*` branch or a workflow file; for those, write a bundle. The owner merges.

**The skill `factory-work-package`** (`.claude/skills/factory-work-package/SKILL.md`), three lines:

- under "Finish", the line "Commit with a clear message. Do not push. The owner pushes." becomes:

  > - Commit with a clear message. Push your branch `wp/<topic>` with the agent's own credential (`git push -u origin wp/<topic>`) and open a draft pull request (`gh pr create --draft --base main`); its description is the report. Never push `main`, `factory-records`, an `owner/*` branch or a workflow file: for a package that changes a file under `.github/workflows/`, and when a push is refused, write the bundle to `C:\factory-handover` instead. The owner marks the pull request ready and merges.

- under "Finish", the line "At the end print the branch name and the push command." becomes:

  > - At the end print the branch name and the link of the draft pull request, or the path of the bundle.

- under "Before you start", after "Never use the owner's configuration, keys or `gh` login.", one line is added:

  > - The agent's own `gh` sign-in is the machine account of ADR-0015; never run `gh auth token`, never print or copy the credential, never use it against a project repository.

**The other three documents** RC-011 names, one sentence each for the package to write out: [development-workflow.md](development-workflow.md), section 1 ("Never: Pushes `main`" stays; the agent now pushes `wp/*` and opens draft pull requests), section 3 (step 6: the agent opens the pull request as a draft; the human marks it ready), section 5 (the ruleset `agent-branches` beside the ruleset of `main`) and section 7 (the token as a year-long credential, bounded by the rulesets); [agent-windows-user.md](agent-windows-user.md), step 5 (the user now has one sign-in to GitHub, the machine account, kept in the credential store; the bundle stays the fallback); and this guide's status line, from "not yet run" to the date the tests passed.

## Open for the human

1. **AT-3 and deletions under `wp/`.** The force push is decided on 13 Dec 2026: the ruleset `agent-wp-no-force` refuses it. The deletion of its own `wp/*` branches by the agent stays allowed and is accepted as a risk (open point 1 of ADR-0015 stays open): a branch of the agent holds the agent's own work, which the bundle or the pull request also holds.
2. **Decided on 13 Dec 2026:** your own direct pushes to `main` are refused (AT-11); the bypass of the ruleset `main` holds for pull requests only, so that you can merge your own pull requests, which nobody else approves (open point 2 of ADR-0015).
3. **Answered:** the OAuth token of `gh` has no expiry (VR-019); there is nothing to renew, and revocation is section 8 (open point 3 of ADR-0015).
4. **Answered:** you mark a pull request ready (AT-6); rule 5 of `AGENTS.md` forbids the agent to (open point 4 of ADR-0015).
