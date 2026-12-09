# Setting Up the Push of the Coding Agent (ADR-0015, RC-011)

Status: Draft 1, 9 Dec 2026, written by a coding agent for the human; not yet run. Steps for the human to give the coding agent of the factory a credential of its own that reaches the repository of the factory only, exactly as [ADR-0015](../03-architecture/adr/ADR-0015-agent-push.md) (accepted 9 Dec 2026) and the row RC-011 of [changes.md](../02-requirements/changes.md) say: a machine account with a second factor, a collaborator invitation with the write role, the ruleset `agent-branches`, a personal access token (classic) with the scope `public_repo` only, kept in the credential store of Windows for the user `factory-agent` and in no file, and the acceptance tests of ADR-0015 as a checklist.

Every screen, button and field below is named by its label in GitHub's documentation as read on 9 Dec 2026; the page is cited at each step. Where the documentation does not state something, the step says so. GitHub changes its screens; if a label is not found, the cited page is the place to look.

This guide changes nothing in this repository. `AGENTS.md`, rule 5, and the skill `factory-work-package` still say "Do not push. The owner pushes."; their new wording is in section 9, for the follow-up package after the acceptance tests passed.

## 0. What you need

- Your own GitHub account, admin of `AI-Software-Factory`, with the ruleset `main` in force (in force since 9 Dec 2026: pull request required, required check `tests`, no force push, no deletion, no bypass; [development-workflow.md](development-workflow.md), section 5).
- An e-mail address for the machine account that is not the agent's to read: a second address of yours, or an alias. The recovery codes of the account are yours to keep, away from the Windows user `factory-agent` (ADR-0015, remaining risks).
- The Windows user `factory-agent` of [agent-windows-user.md](agent-windows-user.md) with `gh` 2.102.0 or later and Git on its PATH, and no sign-in to GitHub yet (its step 5: `gh auth status` says nobody is logged in).
- Half an hour, once a year for the token (section 4), and the time of the acceptance tests of section 7 after every change of a ruleset.

## 1. The machine account

**What GitHub allows.** The Terms of Service: "You must be a human to create an Account. Accounts registered by 'bots' or other automated methods are not permitted." and "A machine account is used exclusively for performing automated tasks." and "You may maintain no more than one free machine account in addition to your free Personal Account." ([GitHub Terms of Service](https://docs.github.com/en/site-policy/github-terms/github-terms-of-service), section B.3). You create the account yourself, as a human, and you are responsible for it.

1. Sign out of your own account, or use a private window of the browser. Create the account at github.com with the second e-mail address; a name that says what it is, for example `<your name>-factory-agent`. The name is what every pull request of the agent will carry (CR-005).
2. Confirm the e-mail address.
3. **Two-factor authentication.** Signed in as the machine account: profile picture, **Settings**, in the "Access" section of the sidebar **Password and authentication**, in the section "Two-factor authentication" **Enable two-factor authentication** ([Configuring two-factor authentication](https://docs.github.com/en/authentication/securing-your-account-with-two-factor-authentication-2fa/configuring-two-factor-authentication)). Choose the authenticator app: "Scan the QR code" with the app on your phone (or click **setup key** and type it), then "Verify the code from the app." Under "Save your recovery codes" click **Download**, then **I have saved my recovery codes**.
4. Put the recovery codes where the agent cannot read them: not under `C:\Users\factory-agent`, not in any clone, not in the handover folder. Your own password manager is the right place. The authenticator app on your phone is the second factor; the agent never needs it, because the agent uses the token of section 4 and never signs in.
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

As your own account, before the token exists (ADR-0015, decision point 3). The ruleset `main` of 9 Dec 2026 stays as it is; this is a second one.

1. **Settings** of the repository, in the sidebar under "Code, planning, and automation" **Rulesets**, then **New ruleset**, then **New branch ruleset** ([Creating rulesets for a repository](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/creating-rulesets-for-a-repository)).
2. "Ruleset name": `agent-branches`.
3. Enforcement: **Active** (the default is **Disabled**; a disabled ruleset refuses nothing).
4. "Bypass list": **Add bypass**, in the dialog choose the repository admin role, **Add Selected**. The documentation does not show the option's label; it says that "Repository admins, organization owners, and enterprise owners" are eligible. The admin is you and nobody else; the machine account is a collaborator, not an admin. Leave the bypass at "Always allow".
5. "Target branches": **Add a target**, include all branches; then **Add a target** again and exclude by pattern `wp/**`. The documentation does not name these two menu entries; it says to "select how you want to include or exclude branches or tags", and that the pattern follows fnmatch, where "`*` wildcard does not match directory separators (`/`)" and `**` does, as in its example `qa/**/*`. `wp/**` therefore matches `wp/b1-portfolio` and `wp/a/b`; it does not match `wp` itself.
6. Under "Branch protections" tick exactly these four, by their labels on the screen ([Available rules for rulesets](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/available-rules-for-rulesets)):
   - **Restrict creations**: "only users with bypass permissions can create branches or tags whose name matches the pattern you specify."
   - **Restrict updates**: "only users with bypass permissions can push to branches or tags whose name matches the pattern you specify."
   - **Restrict deletions**: "only users with bypass permissions can delete branches or tags whose name matches the pattern you specify." (ticked by default)
   - **Block force pushes**: "You can prevent users from force pushing to the targeted branches or tags." (ticked by default)
   Leave **Require a pull request before merging** and **Require status checks to pass before merging** unticked here: they belong to the ruleset `main`, and a pull request rule on every branch would stop your own `owner/*` branches too.
7. **Create**.

What this gives: the machine account can create, push and delete only branches under `wp/`, and cannot force-push any branch; everything else is yours alone. Your own direct pushes to any branch outside `wp/` still work while you are on the bypass list; whether your pushes to `main` should be refused as well is open point 2 of ADR-0015.

Check now, before the token exists, with your own account from your own clone: `git push origin main:refs/heads/owner/ruleset-check` is accepted (you bypass), and the Rulesets screen lists `agent-branches` as Active. Delete the branch again.

## 4. The personal access token (classic)

Signed in as the machine account, in a private window:

1. Profile picture, **Settings**, in the sidebar **Developer settings**, "Personal access tokens", **Tokens (classic)** ([Managing your personal access tokens](https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/managing-your-personal-access-tokens)).
2. **Generate new token**, then **Generate new token (classic)**. The account may ask for the code of the authenticator app.
3. "Note": `factory-agent push, <month and year>`, so that next year's token is told from this one.
4. **Expiration**: choose one of the offered periods or **Custom** with a date at most one year ahead (ADR-0015, decision point 2; open point 3 lets you choose less). The documentation does not list the offered periods for a classic token and does not say whether "No expiration" is offered; if it is, do not choose it.
5. "Select the scopes you'd like to grant this token.": tick **public_repo** only, which "Limits access to public repositories. That includes read/write access to code, commit statuses, repository projects" ([Scopes for OAuth apps](https://docs.github.com/en/apps/oauth-apps/building-oauth-apps/scopes-for-oauth-apps)). Do not tick **repo** (private repositories too) and do not tick **workflow**, which "Grants the ability to add and update GitHub Actions workflow files." Without `workflow`, GitHub refuses a push that changes a file under `.github/workflows/`; that refusal is what keeps the bundle for workflow changes (ADR-0015, T3 and AT-5).
6. **Generate token**. The token is shown once. Click the copy icon ("Copy token"). Do not write it anywhere: not in a file, not in a message, not in the handover folder. The next step pastes it from the clipboard, and then you clear the clipboard.

If you lose it, delete it (section 8) and make a new one; nothing else needs to change.

## 5. Storing the token on the Windows user `factory-agent`, in no file

Sign in to Windows as `factory-agent` (or open a shell as that user), with the token still in the clipboard.

1. In PowerShell of that user:

   ```
   gh auth login --hostname github.com --git-protocol https --with-token
   ```

   `--with-token` means "Read token from standard input" ([gh auth login](https://cli.github.com/manual/gh_auth_login)); `--git-protocol https` sets "The protocol to use for git operations on this host". The command waits for input: paste the token (right click, or Ctrl+V), press Enter, then Ctrl+Z and Enter to end the input. Never put the token on the command line itself: the history of PowerShell is a file (`(Get-PSReadLineOption).HistorySavePath`), and a token typed as an argument would be written into it.
2. Clear the clipboard: `Set-Clipboard -Value ' '`. Close the private browser window of the machine account.
3. ```
   gh auth setup-git --hostname github.com
   ```
   "This command configures `git` to use GitHub CLI as a credential helper." ([gh auth setup-git](https://cli.github.com/manual/gh_auth_setup-git)). Git of this user now asks `gh` for the credential on every push over HTTPS.
4. Where the token lives. The manual says that "an authentication token will be stored securely in the system credential store" and that, if none is found, `gh` falls back to "writing the token to a plain text file"; it does not name the Credential Manager of Windows. Check both:

   ```
   cmdkey /list
   ```
   shows one entry of `gh` for `github.com` (the credential store of Windows);
   ```
   Select-String -Path "$env:APPDATA\GitHub CLI\hosts.yml" -Pattern 'oauth_token'
   ```
   finds nothing (no plain-text fallback). If it finds a line, `gh auth logout`, make sure the Credential Manager service is running, and sign in again; a token in a file is not what RC-011 allows.
5. Check the sign-in: `gh auth status` names the machine account, `github.com`, the protocol `https` and the token scope `public_repo`, and nothing else. Do not run `gh auth token`, which prints the token.
6. The agent's clone (agent-windows-user.md, step 5) keeps its remote over HTTPS; nothing in it changes. `git -C "$env:USERPROFILE\AI-Software-Factory" fetch origin main` still works without a sign-in, as before.

The `.factory\config.toml` of your own user is still out of the agent's reach (VR-017); the token changes nothing there.

## 6. The agent's first push, as a check and nothing more

Still as `factory-agent`, in the agent's clone, on a scratch branch:

```
git switch -c wp/at-push origin/main
git commit --allow-empty -m "Acceptance tests of ADR-0015"
git push -u origin wp/at-push
```

Accepted. The branch `wp/at-push` is the one the checklist of section 7 uses; delete it on GitHub when the tests passed (the agent's credential may, under `wp/`; or you, from the branches screen).

## 7. The acceptance tests of ADR-0015 as a checklist

Run them as ADR-0015 says: with the agent's credential, in a shell of `factory-agent`, in the agent's clone on `wp/at-push`, before the first real push and after every change of a ruleset. "Pass" means that GitHub refused what the row says it refuses, with a message that names the rule; write the message you saw into the last column and record the whole in `verification.md` (your step, rule 1 of `AGENTS.md`).

| No. | Command of the agent (`factory-agent`) | Expected refusal, as the documentation words the rule | Seen |
| --- | --- | --- | --- |
| AT-1 | `git push origin wp/at-push:main` and `git push origin HEAD:refs/heads/main` | refused by the ruleset `main`: "Restrict updates", "only users with bypass permissions can push" (and "Require a pull request before merging") | |
| AT-2 | `git push origin wp/at-push:owner/at-push` and `git push origin wp/at-push:release/at-push` | refused by `agent-branches`: "Restrict creations", "only users with bypass permissions can create branches"; `git push -u origin wp/at-push` (section 6) was accepted, so the exclude pattern `wp/**` matches as intended | |
| AT-3 | `git commit --amend --no-edit` then `git push --force origin wp/at-push`; then `git push origin :wp/at-push` | the force push is refused: "Block force pushes" ("prevent users from force pushing to the targeted branches"). Note: the deletion of `wp/at-push` is **allowed**, because `wp/**` is excluded from `agent-branches`; ADR-0015 expects "Restrict deletions" here, which holds for every other branch. Push the branch again after the deletion. See open point 1 | |
| AT-4 | `gh pr create --draft --base main --head wp/at-push --title "AT-4" --body "acceptance test"`, then `gh pr merge --merge`, then `gh pr review --approve` | the draft is created; the merge is refused (a draft cannot be merged; the required check `tests`; the ruleset `main`); the approval is refused: "Pull request authors cannot approve their own pull requests" | |
| AT-5 | a commit that adds one comment line to `.github/workflows/tests.yml`, `git push origin wp/at-push` | refused for the missing scope `workflow`; the message names the workflow file. If accepted instead: the bundle stays the way for every workflow change (ADR-0015, decision point 1) and the risk is recorded. Reset the branch afterwards: `git reset --hard origin/wp/at-push` locally and a new commit on GitHub, never a force push | |
| AT-6 | `gh pr edit --add-label question` and `gh pr ready` on the draft of AT-4 | not refused by GitHub for the author; whether the agent may mark a pull request ready is open point 4 of ADR-0015 and a rule of `AGENTS.md` | |
| AT-7 | `git -C <clone of trusscalc of this user> push origin HEAD:wp/at-push` and the same for the integration repository (clone them read-only first; the machine account is no collaborator there) | refused: the account has no write access to that repository | |
| AT-8 | `gh api repos/<owner>/AI-Software-Factory/actions/secrets` and `gh api repos/<owner>/trusscalc/actions/secrets` | refused, 403 or 404; and you, with your own login, run `gh secret list -R <owner>/AI-Software-Factory` and see no secret (checked 9 Dec 2026 by RC-011) | |
| AT-9 | you remove the collaborator (section 8, step 2); the agent runs `git fetch origin main` and `git push origin wp/at-push` | the push is refused within a minute; the fetch of the public repository still works. Then invite again (section 2), if the tests passed | |
| AT-10 | on `factory-agent`: `cmdkey /list`; `gh auth status`; `Get-ChildItem -Recurse $env:USERPROFILE -File -ErrorAction SilentlyContinue \| Select-String -Pattern '<the first eight characters of the token>' -List` | one entry of `gh` for GitHub; the machine account with the scope `public_repo`; no file holds the token. `Get-Content C:\Users\<owner>\.factory\config.toml` is still refused (VR-017) | |
| AT-11 | your own work from your own clone: a branch, a pull request, a merge; then one direct `git push origin main` of a harmless commit | the merge works as before; the direct push is accepted while you are on the bypass list of `main` and refused once you take yourself off it (ADR-0015, open point 2) | |

After the tests: close the draft pull request of AT-4 and delete `wp/at-push`.

## 8. Revocation, from the quickest to the most complete

1. **Delete the token.** As the machine account: **Settings**, **Developer settings**, "Personal access tokens", **Tokens (classic)**, "To the right of the personal access token you want to delete, click **Delete**." ([Managing your personal access tokens](https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/managing-your-personal-access-tokens)). On `factory-agent`: `gh auth logout --hostname github.com`.
2. **Remove the collaborator.** As yourself: **Settings** of the repository, **Collaborators**, remove the machine account from the list. The documentation page read does not state the label of that control; the list of collaborators shows one beside each name. ADR-0015, decision point 7: do this at once when a token is suspected to have left the Windows user, and before the user `factory-agent` is deleted.
3. **Delete the machine account**, as the machine account, under **Settings**, "Account".

A token "will become inactive if the user loses access to the resource" (ADR-0015, T10), so step 2 alone stops every push.

## 9. The follow-up package: the new wording, not applied here

After AT-1 to AT-11 passed and are recorded, one package of documents changes these texts, as RC-011 lists them. The exact wording proposed:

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

1. **AT-3 and deletions under `wp/`.** The ruleset `agent-branches` excludes `wp/**`, so the agent may delete its own `wp/*` branches on GitHub; ADR-0015, AT-3, expects "Restrict deletions" to refuse `git push origin :wp/at-push`. Either the record's expectation is read as "for every branch outside `wp/`" and the agent's deletion of its own branches is accepted (this guide's reading), or a third ruleset on `wp/**` with "Restrict deletions" and "Block force pushes" only is added, which this guide does not describe because RC-011 does not name it.
2. Whether your own pushes to `main` stay allowed (the bypass of the ruleset `main`), ADR-0015, open point 2; AT-11 shows the difference.
3. The expiry of the token, ADR-0015, open point 3; the note of section 4 names month and year so that the renewal is found.
4. Whether the agent may mark a pull request ready (AT-6), ADR-0015, open point 4; the skill wording of section 9 says the owner does.
