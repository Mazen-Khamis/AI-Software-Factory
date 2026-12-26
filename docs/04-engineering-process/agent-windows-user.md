# A Windows User of Its Own for the Coding Agent

Status: **guide, not tried.** Draft 1, 5 Dec 2026, written by a coding agent from a task of the human. It serves decision D-5 of [RC-003, Draft 3](../02-requirements/change-requests/RC-003-stage-a1-draft.md) (section 8) and P-2 of [Draft 5](../02-requirements/change-requests/RC-003-stage-a1-draft-5.md): the development agent works under its own operating-system user before a key of the human is ever held unlocked ([RC-005, draft](../02-requirements/change-requests/RC-005-session-key-draft.md)).

**No step of this guide was run.** A user account changes the machine of the human, which a coding agent must not do. What was read on the machine, without changing it, is in section 1; every other statement is marked **not verified** in section 12 and has to be confirmed by the human while going through the steps.

Names used: `<owner>` is the Windows user of the human, `factory-agent` the new user, `<work folder>` the folder outside the home folder in which the clones of the human lie. "Elevated" means a PowerShell opened with **Run as administrator**. Groups are named by their identifier, because their names differ with the language of Windows: `S-1-5-32-544` is the group of administrators, `S-1-5-32-545` the group of users, `S-1-5-11` every signed-in user.

**Shells.** The line above each block of commands names its shell. A block for PowerShell alone uses commands cmd does not have, as do the commands inside a sentence that begin with `Get-`, `New-`, `Add-`, `Remove-` or `Test-`: in cmd, type `powershell` first. Every other command inside a sentence is the same in both.

## 1. What was found on the machine (5 Dec 2026, read only)

| Fact | Found | What follows |
| --- | --- | --- |
| Windows | Windows 11 Home, build 22631 | the click paths below are those of this build |
| The human's user | member of the administrators; an ordinary shell runs without that right (the group is "deny only" until elevated) | a folder that only names the administrators is closed to the human's ordinary shell too: step 2 grants `<owner>` by name |
| `Get-LocalUser`, `New-LocalUser`, `Add-LocalGroupMember` | present | the commands of steps 1 and 7 exist |
| The home folder of `<owner>` | access for `<owner>`, the system and the administrators only | a standard user cannot read it; no change needed |
| `<work folder>` (the clones and the Python environments) | **every signed-in user may change it** (inherited from the drive) | a second user could read and change the human's clone; step 2 closes it |
| The service `ssh-agent` | stopped, start type disabled | as ADR-0005 asks; step 8 keeps it so |
| Git 2.47.0, GitHub CLI, Docker Desktop | installed for all users, under `Program Files` | the new user can start them without an install |
| Claude Code | installed in the home folder of `<owner>`, with its sign-in file there | the new user installs and signs in again (steps 4 and 6) |
| The group `docker-users` | exists | step 7 |

## 2. Close the human's folders outside the home folder

Do this first: it is useful even if the rest waits.

1. Elevated, save what is there, then give `<owner>` the folder by name, cut the inheritance and remove the two general entries:

   cmd:

   ```bat
   icacls "<work folder>" /save "%USERPROFILE%\work-folder-acl.txt"
   ```

   PowerShell:

   ```powershell
   icacls "<work folder>" /save "$env:USERPROFILE\work-folder-acl.txt"
   ```

   cmd and PowerShell:

   ```shell
   icacls "<work folder>" /grant "<owner>:(OI)(CI)F"
   icacls "<work folder>" /inheritance:d
   icacls "<work folder>" /remove:g "*S-1-5-11" "*S-1-5-32-545"
   ```

2. Check: `icacls "<work folder>"` lists `<owner>`, the system and the administrators, and nobody else. In an ordinary shell of `<owner>`, `git -C "<the human's clone>" status` still works.
3. Look for other places: the path of the human key and of the recording key (`icacls "<path of the key>"` must list no group of users), and the variables of the machine, by name only:

   PowerShell:

   ```powershell
   [Environment]::GetEnvironmentVariables('Machine').Keys | Where-Object { $_ -match 'FACTORY|KEY|TOKEN|SECRET' }
   ```

   Expected: no line. A variable of the machine is given to every user; a key belongs into the variables of `<owner>` or into no variable.

Undo: `icacls "<work folder>" /reset` (the folder inherits from the drive again), then remove the entry of `<owner>` if it is not wanted.

## 3. Create the user

Click path: **Settings > Accounts > Other users > Add account > "I don't have this person's sign-in information" > "Add a user without a Microsoft account"**; name `factory-agent`, a password of its own. The account type stays **Standard user**.

Or elevated (the password is asked for and not shown):

cmd and PowerShell:

```shell
net user factory-agent * /add
```

Check, elevated:

PowerShell:

```powershell
Get-LocalUser factory-agent
Get-LocalGroupMember -SID S-1-5-32-544
```

The first names the user as enabled; the second does **not** list it. A password of its own matters: the user must not be able to answer a prompt for administrator rights, and nobody types the password of `<owner>` into such a prompt inside the session of `factory-agent`.

Undo: section 11.

## 4. First sign-in, and the tools

1. Sign in as `factory-agent` through **Start > the account picture > factory-agent** (or lock with Win+L and choose the user). Windows creates its home folder. Do not work through `runas` from a window of `<owner>`: the programs then share one desktop, and `runas /env` hands over the variables of `<owner>`.
2. Check in a PowerShell of `factory-agent`:

   PowerShell:

   ```powershell
   whoami
   whoami /groups | Select-String "S-1-5-32-544"
   Get-ChildItem "C:\Users\<owner>"
   Get-ChildItem "<work folder>"
   Get-Content "C:\Users\<owner>\.factory\config.toml"
   Get-ChildItem Env:FACTORY_*
   ```

   Expected: the name of the new user; no line for the administrators; "access denied" for each of the three reads; no variable.
3. Git, the GitHub CLI and Docker are there. Claude Code is installed for this user with the installer of its provider (https://code.claude.com/docs/en/setup). A Python environment, if one is wanted outside the container, is made inside the new home folder; the one in `<work folder>` is no longer reachable, which is intended.

## 5. The agent's own clone

In a shell of `factory-agent`:

cmd:

```bat
git clone <address of the repository> "%USERPROFILE%\AI-Software-Factory-agent"
cd /d "%USERPROFILE%\AI-Software-Factory-agent"
```

PowerShell:

```powershell
git clone <address of the repository> "$env:USERPROFILE\AI-Software-Factory-agent"
cd "$env:USERPROFILE\AI-Software-Factory-agent"
```

cmd and PowerShell:

```shell
git config core.autocrlf false
git config user.name "factory-agent"
git config user.email "factory-agent@invalid"
```

The repository is public, so the clone needs no sign-in. Since 13 Dec 2026 (ADR-0015, VR-019; [agent-push-setup.md](agent-push-setup.md), sections 4 and 5) this user has exactly one sign-in to GitHub: `gh` holds the OAuth token of the machine account of the human in the credential store of Windows and is the credential helper of Git for github.com. It is no key, no token of the human's account and no file; the user still has no key of its own and no sign-in to the account of the human. (Until 13 Dec 2026 the user had no sign-in at all, and `gh auth status` said that nobody was logged in.)

Check: `gh auth status` names the machine account, `github.com`, the protocol `https` and the scopes `gist`, `read:org` and `repo`, and nothing else; `cmdkey /list` shows one entry `gh:github.com` and no `git:https://github.com`; `git push --dry-run origin HEAD:refs/heads/main` is refused by the ruleset `main`.

**How a branch reaches the human.** Since 13 Dec 2026 the agent pushes its own branch `wp/<topic>` and opens a draft pull request (rule 5 of `AGENTS.md`). The bundle in a handover folder stays the way for a package that changes a workflow file and the fallback for a refused push: a bundle is a file of data, while fetching from a clone of another user makes the Git of the human read the configuration of that clone.

- Once, elevated: `New-Item -ItemType Directory C:\factory-handover`, then `icacls C:\factory-handover /grant "factory-agent:(OI)(CI)M" "<owner>:(OI)(CI)M"`.
- The agent, at the end of a session: `git bundle create C:\factory-handover\<branch>.bundle origin/main..<branch>`.
- The human, in their clone: `git fetch C:\factory-handover\<branch>.bundle <branch>:<branch>`, read the difference, push.

The old clone of the agent in `<work folder>` stays with the human. Branches in it that are not pushed are taken over first (`git -C <old clone> branch --no-merged origin/main`); after that it can be deleted.

Undo: delete the folder of the clone and `C:\factory-handover`.

## 6. The agent's own sign-in to Claude Code

In a shell of `factory-agent`, in its clone: start `claude` and sign in (`/login`). The sign-in is stored in the home folder of this user, apart from the one of `<owner>`.

- Whether this is the same subscription of the human or a second account is a decision of the human; the separation between the two Windows users is the same in both cases.
- The settings of the user are new and empty: the notes the agent keeps per project, user-level skills and plugins lie in `C:\Users\<owner>\.claude` and are not seen. What the agent should keep, the human copies once, elevated, into `C:\Users\factory-agent\.claude`. The notes of a project lie in a folder named after the path of the clone, so the folder gets the name of the new path. Copy the notes only, never the sign-in file `.credentials.json`.

Check: `/status` in Claude Code names the account; `Test-Path "$env:USERPROFILE\.claude\.credentials.json"` is true for `factory-agent`; `Get-ChildItem "C:\Users\<owner>\.claude"` is refused.

Undo: `/logout` in the session of `factory-agent`.

## 7. Docker

Elevated:

PowerShell:

```powershell
Add-LocalGroupMember -Group docker-users -Member factory-agent
```

Then sign `factory-agent` out and in. Before the agent's session starts Docker Desktop, quit Docker Desktop in the session of `<owner>`.

Check in a shell of `factory-agent`:

cmd and PowerShell:

```shell
docker version
docker run --rm hello-world
docker run --rm -v "C:\Users\<owner>:/x" alpine ls /x
```

Expected: both versions are shown; the greeting is printed; **the third command fails or lists nothing.** If it lists the home folder of `<owner>`, Docker hands the agent what Windows refuses, and the separation is not reached on this machine: remove the user from the group again and run the agent's containers elsewhere.

Always start the agent's test container with `docker run --init`. Without an init process as PID 1,
orphaned Git processes from the test suite can remain as zombies. The init process reaps them.
For example, after building the image as `factory-agent`, start a disposable container with
`docker run --init --rm -it factory-agent bash`.

The image of the agent's own container (about ten minutes to build) is built again under the new user if the first `docker images` there is empty.

Undo: `Remove-LocalGroupMember -Group docker-users -Member factory-agent`.

## 8. The key agent of Windows, and the keys

Nothing is to be set. Check, in any shell:

PowerShell:

```powershell
Get-Service ssh-agent | Select-Object Status, StartType
```

Expected: `Stopped`, `Disabled`. A standard user cannot change a service. In a shell of `factory-agent`, `ssh-add -l` must report that no agent can be reached, and `Get-Content "<path of the human key>"` must be refused.

If RC-005 is ever approved in a form that starts this service, the check of that change request replaces this one.

## 9. The key of the assistant

`FACTORY_ASSISTANT_API_KEY` is the key the assistant of the command center would use (P-1 of RC-003, Draft 5). It is a credential of the human and must not reach `factory-agent`:

- It is never a variable of the machine (check of step 2.3) and lies in no file outside the home folder of `<owner>`.
- In a shell of `factory-agent`: `Test-Path Env:FACTORY_ASSISTANT_API_KEY` is `False`.
- A program started from a shell of `<owner>` inherits the variable. The agent is therefore started only inside the session of `factory-agent`.

## 10. What the separate user does not give

- It separates files, variables, sign-ins and key agents of two users. It is not a second machine: both share the kernel, the network, the disk and everything installed for all users.
- A member of `docker-users` holds more than a standard user; step 7 checks one path, not all.
- The rules 9 and 10 of `AGENTS.md` stay as they are. After these steps the machine refuses what the rules forbid; before, only the rules did.
- The agent can still write anything into its own clone and into the handover folder. What the human fetches from there is read before it is pushed, as today.

## 11. Undo everything

1. Sign `factory-agent` out. Take over what is wanted from its clone (step 5).
2. Elevated: `Remove-LocalGroupMember -Group docker-users -Member factory-agent`, then `net user factory-agent /delete`.
3. The home folder: **Settings > System > About > Advanced system settings > User Profiles > Settings**, choose the profile of the deleted account, **Delete**.
4. `Remove-Item -Recurse C:\factory-handover`.
5. The rights of `<work folder>` as in step 2, if the old state is wanted.

Check: `Get-LocalUser` no longer lists the user; `C:\Users\factory-agent` does not exist.

## 12. Verified and not verified

Verified, by reading on the machine on 5 Dec 2026: the nine rows of section 1, and that OpenSSH for Windows 9.5p1 is the installed version.

**Not verified**, because no user was created and nothing was changed:

| Step | Statement not verified |
| --- | --- |
| 2 | that the four `icacls` lines leave exactly the three entries, that every subfolder follows, and that `/reset` restores the old state |
| 3 | the wording of the click path on this build; that `net user ... * /add` makes a standard user |
| 4 | each "access denied"; that `runas /env` passes the variables on; that windows of two users on one desktop can influence each other |
| 4, 6 | how Claude Code is installed for a second user; where it stores its sign-in on Windows (the file exists for `<owner>`; its content was not read); that `/status` names the account; that one subscription can be signed in under two Windows users |
| 5 | that the repository can be cloned without a sign-in from the new user; the bundle path, end to end; what Git says when it fetches from a clone that belongs to another user |
| 6 | that the folder of the project notes is named after the path of the clone |
| 7 | that two Windows users can use Docker Desktop one after the other; whose rights a bind mount uses; whether images are kept per user |
| 8 | that the key agent of Windows, once started, keeps the keys of each user apart; this is the question of experiment 1 of the research |
| 11 | the click path to delete a profile |

A row is struck when the human has gone through its step and the check gave the expected result; a different result is written beside it.
