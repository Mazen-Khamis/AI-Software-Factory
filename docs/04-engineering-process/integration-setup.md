# Setting Up the Integration Repository

Status: Draft 7, 29 Nov 2026. Steps for the human to prepare `factory-stage-a-integration` (plan of stage A, decision 1), so that the verification of a task branch, the approval gate and the merge can be tried on the real platform and the integration tests of [github-and-ci.md](../03-architecture/spec/github-and-ci.md), section 12, can run. Sections 0 to 9 were written with work package 08, sections 10 to 14 with work package 09. Draft 4: the scripts of the human are files under `tools/owner/` of the factory repository and no longer code in this guide; section 0.1 and section 15 are new. Draft 5: section 16, for the exception of ADR-0008, point 5, is new. Draft 6, by the coding agent with work package 11 and not reviewed: section 16 names the four files of the agent job, which the factory ships since that package, and section 17 is new. Draft 7, by the coding agent with work package 12 and not reviewed: section 0.2 is new, and the commands of `factory` stand next to the scripts in sections 5, 6, 9, 11, 14, 16, 17 and 18. None of them has been run against GitHub.

Sections 0 to 9 have been run on GitHub (25 and 26 Nov 2026). Nothing in sections 10 to 14 has been run on GitHub yet. Their commands were written from the specification and from the help texts of `gh` 2.102.0; the first run through these steps is their test. Where a step does not work as written, the step is wrong, not the reader.

What these steps do not set up: the ruleset of the records branch and the event policy of section 7 of the specification. They belong to work package 10. Until section 12 of this file is done, nothing stops a merge in this repository; do not merge a pull request by hand, before or after.

**Shells.** The line above each block of commands names the shell it is for. `cmd and PowerShell` means that the same text is right in both; where they differ, both forms are given, and you use one of them. PowerShell is Windows PowerShell 5.1, which Windows brings along. A command inside a sentence is the same in both, unless the sentence names one. Replace everything in angle brackets, with the brackets.

## 0. What you need

- `gh` 2.102.0 or later, logged in with your account (`gh auth status`), and the devcontainer of the factory or a Python 3.12 environment with the factory installed (`python -m pip install -e ".[dev]"`).
- A local clone of `factory-stage-a-integration`, called `<integration>` below, with `origin` pointing to GitHub and an empty or fresh `main`.
- Two SSH keys of type ed25519: your human key, with a passphrase and not held by a key agent (ADR-0005), and a recording key for the factory. Called `<human key>` and `<recording key>` below; each has a `.pub` file next to it.
- The repository should be public. To my knowledge, artifact attestations in a private repository need a GitHub Enterprise Cloud plan; check GitHub's documentation on artifact attestations before you rely on this either way. The project contains only synthetic data.

### 0.1 The environment and the scripts

The scripts of this guide are in `tools/owner/` of the factory repository. Each has a help text (`python "%S%\<script>" --help` in cmd, `python "$env:S\<script>" --help` in PowerShell). In every new window, run once:

cmd:

```bat
call "<factory repository>\tools\owner\factory-env.bat"
```

PowerShell (the same variables; the first three lines and the environment are yours to fill in):

```powershell
$env:FACTORY_REPO = "<factory repository>"
$env:FACTORY_INTEGRATION_REPO = "<integration>"
$env:R = "<owner>/factory-stage-a-integration"
$env:S = "$env:FACTORY_REPO\tools\owner"
$env:REC = "$env:USERPROFILE\.ssh\factory_recorder"
$env:HUM = "$env:USERPROFILE\.ssh\factory_human"
$env:FACTORY_RECORDING_KEY = $env:REC
& "<Python environment of the factory>\Scripts\Activate.ps1"
$env:PATH = "C:\Program Files\GitHub CLI;$env:PATH"
```

In cmd, the file puts `gh` on the PATH, activates the Python environment of the factory, and sets the variables the commands below use. The five paths at the top of the file are yours to change. It prints one line per check and reads no key: `REC` and `HUM` are paths only.

A batch file cannot set the variables of a PowerShell window, so the lines for PowerShell set them there; they check nothing. If Windows does not let `Activate.ps1` run, type `Set-ExecutionPolicy -Scope Process RemoteSigned` in that window first.

The batch file refuses with one line that starts with `REFUSED`, and sets nothing, unless the factory repository it lies in is on the branch `main` with nothing uncommitted (`git status` shows nothing; a detached HEAD is refused). Every script of `tools/owner` that takes a key, and `merge_owner.py`, which takes none but merges, checks the same again when it starts, and also that the Python environment takes the package `factory` from this repository. The scripts run the code of the checkout they lie in, so they run only from the state that was merged ([development workflow](development-workflow.md), section 1, "Two working copies"). Added on 28 Nov 2026, not reviewed.

| Variable | Meaning |
| --- | --- |
| `R` | the integration repository on GitHub, `<owner>/factory-stage-a-integration`, read from the remote of the clone |
| `REC` | path of the recording key |
| `HUM` | path of your human key; used only by the commands you type yourself |
| `S` | the folder `tools\owner` |
| `FACTORY_INTEGRATION_REPO` | the local clone `<integration>` |
| `FACTORY_RECORDING_KEY` | the same path as `REC`, for the integration tests |

The scripts work on the repository in the working directory; run them from `<integration>`, or give `--repo-dir`. Two commands save the single steps:

cmd:

```bat
python "%S%\owner.py" status
python "%S%\owner.py" runs 4
```

PowerShell:

```powershell
python "$env:S\owner.py" status
python "$env:S\owner.py" runs 4
```

`status` prints one table with every run: its pull request, head, evidence, approval, rejection, blocker, and the latest conclusions of `verify-trusted` and `approval-gate`. It only reads; fetch the records branch first (`git fetch origin factory-records:factory-records`). `runs 4` starts four runs of the test adapter one after the other, each as `run_task.py` does, and stops at the first that does not end with passed evidence. Neither uses the human key. Approvals, rejections, decisions and merges stay separate commands that you type.

### 0.2 The command `factory`

Added by the coding agent with work package 12, not reviewed. Nothing in this section has been run against GitHub; the tests of the command run against the test adapter and a fake of GitHub. The [specification of the command line](../03-architecture/spec/command-line.md) is Draft 2 and not reviewed either.

`factory` is installed with the factory: `python -m pip install -e ".[dev]"` puts it into the Python environment that `factory-env.bat` activates (after a pull that brings this package, run that install once more, so that the command and its dependency `rich` are there). It does what the scripts of `tools\owner` do. The scripts are thin wrappers over the same functions now, so both ways stay usable, and the sections below give the command of `factory` next to each script.

It works on the project in the working directory: run it from `<integration>`, or give `--project <integration>`. The order is `--project`, then `FACTORY_PROJECT`, then the working directory if it is a project of the factory, then the project of the configuration file; the first line of every output says which project is used and where it came from, for example `project: C:\…\factory-stage-a-agent (the working directory)` (added with the branch `wp/12-project-and-push` on 29 Nov 2026, not reviewed). The repository on GitHub is read from the remote `origin`. A key is a path, never its content:

cmd:

```bat
set "FACTORY_HUMAN_KEY=%HUM%"
factory doctor
factory inbox
```

PowerShell:

```powershell
$env:FACTORY_HUMAN_KEY = "$env:HUM"
factory doctor
factory inbox
```

`FACTORY_RECORDING_KEY` is set by `factory-env.bat` already. Instead of the variables, `--human-key` and `--recording-key` name the paths for one call, or the file `%USERPROFILE%\.factory\config.toml` holds them (`project`, `human_key`, `recording_key`, `gh`; paths only). `factory doctor` prints one line per check of the environment and of the project and reads no key.

In PowerShell, `%HUM%` of this table is `$env:HUM`, and so on.

| Script | With `factory` |
| --- | --- |
| – | `factory doctor`: git, gh, gitleaks, the factory checkout, both key files, the shipped files and the rules of the project |
| – | `factory inbox`: everything that waits for you, each with its reason and the command that resolves it |
| – | `factory chain REQ-0001`: requirement, tasks, approved states, work orders and runs, evidence, approval of the change, merge commit |
| `owner.py status` | `factory status`, with `--all` for every run |
| `approve.py %HUM%` | `factory approve task TASK-0001` |
| `run_task.py %REC% %R%`, also with `--adapter claude-code` | `factory run TASK-0001`; the adapter is the one the frame of the project names |
| `verify_step.py %REC% %R% <RUN-…>` | `factory verify <RUN-…>`; `factory resume <RUN-…>` follows a run in whatever phase it is |
| `decide.py %HUM% <BLK-…> retry "<reason>"` | `factory decide <BLK-…> retry --note "<reason>"` |
| `approve_change.py %HUM% %R% <RUN-…>` | `factory approve change <RUN-…>` |
| `reject_change.py %HUM% %R% <RUN-…> "<reason>"` | `factory reject <RUN-…> --reason "<reason>"` |
| `merge.py %REC% %R% <RUN-…>` | `factory merge <RUN-…>` |
| `merge_owner.py %R% owner/<topic>` | `factory merge owner owner/<topic>` |
| `owner.py shipped --before %B% --factory %F%` | `factory shipped --before <commit B> --factory <commit F>` |
| `owner.py use` | `factory use` |
| `owner.py runs 4`, `agent_trial.py`, `forge_evidence.py` | none: they stay scripts |

What differs from the scripts:

- **The same guard.** A subcommand with a key, and `factory merge owner`, stops with exit code 3 unless the factory checkout is on `main` with nothing uncommitted, as the scripts do with `REFUSED`.
- **A run or a blocker may be named by the last six characters of its identifier** (`factory resume bba8f9`), as long as exactly one matches.
- **Every command ends with a line `Next:`**: the command you most likely type next, or what lifts a refusal.
- **Exit codes:** 0 done, or nothing to do because it was done before; 1 refused or blocked by a rule of the factory; 2 wrong use; 3 environment (a tool or a key file missing, the checkout not clean, no terminal for a signature); 4 GitHub did not answer; 130 interrupted.
- **A command that wrote nothing does not touch GitHub** (added on 29 Nov 2026, not reviewed). A repeated `approve task`, `approve change`, `reject` or `decide` pushes the records branch only if it is ahead of `origin`. A repeated `factory approve change` therefore no longer starts `approval-gate` again; where the guide needs that (section 13, item 4), use `approve_change.py`, which still does.
- **Another attempt of a task whose states did not change** (added on 29 Nov 2026, not reviewed): `factory approve task TASK-0001 --again` writes a new approval of the current states although one exists; after it, `factory run` starts a new attempt. The steps of the walking skeleton use it for every pass after the first ([walking-skeleton.md](walking-skeleton.md)).
- **A repeated command writes nothing and says so.** `factory approve task` twice gives one approval (`approve.py` writes one every time). `factory run` starts a run only as a new attempt: after a decision `retry`, after a rejection of the change, or after a new approval of the states. The four runs of section 13, which start from one approval, are therefore still made with `owner.py runs 4`.
- **`factory run` asks the checks of the project first** (specification of GitHub and CI, section 8.3), which `run_task.py` does not. On a repository where one of them does not hold, for example the ruleset of the records branch or the event policy, it writes a blocker `rule_missing` and starts nothing; `factory doctor` shows the same checks without writing.
- **After Ctrl+C** the command says what exists and prints `factory resume <RUN-…>`, which follows the run without a second dispatch and without a second verification run.
- **The subcommands with the human key** (`approve task`, `approve change`, `reject`, `decide`) print what they sign before the passphrase is asked, and sign only with a terminal on standard input.
- **`--json`** writes one JSON object to standard output (schemas under `schemas/cli/`) and everything else to standard error; **`--plain`** leaves out colour, frames and the spinner.

## 1. The files

Copy these files into `<integration>`, keeping the paths:

| From this repository | To `<integration>` |
| --- | --- |
| `src/factory/project_files/.github/workflows/verify-trusted.yml` | `.github/workflows/verify-trusted.yml` |
| `src/factory/project_files/.factory/verify/make_result.py` | `.factory/verify/make_result.py` |
| `tests/integration/project/.factory/frame.yaml` | `.factory/frame.yaml` |
| `tests/integration/project/pyproject.toml` | `pyproject.toml` |
| `tests/integration/project/src/hello/__init__.py` | `src/hello/__init__.py` |
| `tests/integration/project/requirements/REQ-0001.yaml` | `requirements/REQ-0001.yaml` |
| `tests/integration/project/tasks/TASK-0001.yaml` | `tasks/TASK-0001.yaml` |
| `tests/integration/project/tests/acceptance/test_hello.py` | `tests/acceptance/test_hello.py` |

Then write `<integration>/.factory/allowed_signers` yourself, with exactly two lines, each a principal and the content of a `.pub` file (key type and key, without the comment):

```text
owner@role-human ssh-ed25519 AAAA…your human public key…
factory@role-factory ssh-ed25519 AAAA…the public recording key…
```

The frame names `owner@role-human` as owner and only approver, the adapter `test`, and the level `open`.

## 2. Check the encoding on Windows

Every file must be UTF-8 without a byte order mark and with LF line endings; the loader of the factory refuses anything else. Editors and `git` on Windows change both easily. In `<integration>`, before the commit:

cmd and PowerShell:

```shell
git config core.autocrlf false
git add --all
git ls-files --eol
```

Every line of the output must start with `i/lf`. A line with `i/crlf` or `i/mixed` names a file to fix. For the byte order mark:

cmd and PowerShell:

```shell
python -c "import pathlib,subprocess; bad=[p for p in subprocess.run(['git','ls-files'],capture_output=True,text=True).stdout.split() if pathlib.Path(p).read_bytes().startswith(b'\xef\xbb\xbf')]; print(bad or 'no byte order mark')"
```

Write a file without a mark and with LF like this, not with `Out-File` or `>` of PowerShell:

cmd and PowerShell:

```shell
python -c "open(r'.factory\allowed_signers', 'w', encoding='utf-8', newline='').write('owner@role-human ssh-ed25519 AAAA…\nfactory@role-factory ssh-ed25519 AAAA…\n')"
```

## 3. One commit on `main`, signed with the human key

cmd and PowerShell:

```shell
git -c gpg.format=ssh -c "user.signingkey=<human key>" commit -S -m "Set up the integration project of the AI Software Factory"
git push origin main
```

`ssh-keygen` asks for the passphrase of the human key. Check the signature with the list you just committed:

cmd and PowerShell:

```shell
git -c gpg.format=ssh -c gpg.ssh.allowedSignersFile=.factory/allowed_signers verify-commit HEAD
```

It must print `Good "git" signature for owner@role-human`.

## 4. The records branch

Creating it is a command of a later work package. Until then, by hand, with the recording key:

cmd and PowerShell:

```shell
git switch --orphan factory-records
git rm -r --cached --quiet --ignore-unmatch .
python -c "open('README.md', 'w', encoding='utf-8', newline='').write('Records of the AI Software Factory. Written only by the factory; never changed.\n')"
git add README.md
git -c gpg.format=ssh -c "user.signingkey=<recording key>" -c user.name=factory -c user.email=factory@role-factory commit -S -m "Start the records branch"
git push origin factory-records
git switch main
```

The first commit of this branch must add only `README.md`. Check that `README.md` is `i/lf` as in step 2 before the commit.

## 5. Approve the states, with the human key

Run this yourself, from `<integration>`. It prints the four states, writes one approval of the current states of `TASK-0001` and pushes the records branch. The passphrase of the human key is asked for once.

cmd:

```bat
python "%S%\approve.py" "%HUM%"
```

PowerShell:

```powershell
python "$env:S\approve.py" "$env:HUM"
```

Read the four states it approves before you run it: the approval is your statement that these files are what you want implemented and tested.

With `factory` (work package 12, not reviewed): `factory approve task TASK-0001`. It prints the four states with their hashes before the passphrase is asked; a second call for the same states writes nothing.

## 6. Run one task with the test adapter

The test adapter makes no model call. Its prepared change adds one text file under `src/hello/`; the acceptance test of the project passes with and without it. From `<integration>`:

cmd:

```bat
python "%S%\run_task.py" "%REC%" "%R%"
```

PowerShell:

```powershell
python "$env:S\run_task.py" "$env:REC" "$env:R"
```

With `factory` (work package 12, not reviewed): `factory run TASK-0001`. It shows the run with its phase (pending, running, collecting, verifying) while it waits, ends with `evidence … written: passed` and exit code 0, or with the blocker and exit code 1, and after an interruption `factory resume <RUN-…>` goes on.

What should happen: a branch `factory/TASK-0001/RUN-…` with one commit appears on GitHub; a pull request is opened; the workflow `verify-trusted` runs with the run name `verify-trusted pr-<number> <commit>`; its job `attest` signs `result.json`; the script prints `evidence written: passed`, and `evidence/EV-…/` with four files is on `factory-records`.

If the script prints `blocker written: …` instead, read the blocker on `factory-records` (`blockers/BLK-….yaml`); its text says which check failed. A start after a blocker needs a decision record; step 9 has a script for it.

Do not merge the pull request by hand. The merge is step 14, by the core, after your approval.

## 7. Record a bundle for the offline test

The unit test `test_recorded_evidence_verifies_offline_with_the_real_gh` is skipped until a real evidence folder is stored in this repository. After step 6 succeeded, copy the four files of `evidence/EV-…/` from `factory-records` of `<integration>` into `tests/fixtures/evidence/recorded/` of the factory repository, on a branch of a work package, and tell the coding agent to switch the test on. The files contain no secret: a result file, a public attestation bundle and a public trusted root.

## 8. Run the integration tests

In the environment of the factory, from the factory repository:

cmd:

```bat
set "FACTORY_INTEGRATION_REPO=<integration>"
set "FACTORY_RECORDING_KEY=<recording key>"
python -m pytest -m integration tests/integration
```

PowerShell:

```powershell
$env:FACTORY_INTEGRATION_REPO = "<integration>"
$env:FACTORY_RECORDING_KEY = "<recording key>"
python -m pytest -m integration tests/integration
```

They are never run by the CI of the factory. They only look: they open the pull request of the latest completed run if it is not open, and write no record.

| Test | Shows | Needs |
| --- | --- | --- |
| GC-02 | the result of `verify-trusted` is retrieved and verified | step 6 |
| GC-14 | the run is found by its run name; another pull request or head is not matched | step 6 |
| GC-03 | the attestation is refused for another workflow, another repository, another run or attempt | step 6 |
| GC-04 | a failed attempt followed by a passed re-run gives no passed evidence | see below |

For GC-04 a verification must fail once and pass on a re-run. One way: run step 6 for a task whose acceptance test fails only sometimes, or make the first attempt fail from outside (cancel it in the GitHub interface while it runs) and then choose "Re-run all jobs". Then set `FACTORY_INTEGRATION_RUN` to the identifier of that agent run (`RUN-…`). Until such a run exists, the test is skipped and says so.

## 9. Decide on a blocker, with the human key

A task with an open blocker is not started again until a decision record names the blocker (FR-066). This script writes the decision: `retry` allows a new start; `abandon` allows one only after a new approval of the states. Like an approval, a decision is yours alone: run it yourself, from `<integration>`. The passphrase of the human key is asked for once.

Find the blocker first. Its file is on `factory-records` under `blockers/`, and its name is its identifier:

cmd and PowerShell:

```shell
git fetch origin
git ls-tree --name-only origin/factory-records blockers/
git show origin/factory-records:blockers/<BLK-…>.yaml
```

cmd:

```bat
python "%S%\decide.py" "%HUM%" <BLK-…> retry "<reason>"
```

PowerShell:

```powershell
python "$env:S\decide.py" "$env:HUM" <BLK-…> retry "<reason>"
```

With `factory` (work package 12, not reviewed): `factory inbox` lists the open blockers with their reasons, and `factory decide <BLK-…> retry --note "<reason>"` decides one.

The script refuses a blocker that does not exist and one that has a decision already. The blocker record itself is never changed.

A run whose verification never produced a result has no blocker yet: it waits. It gets its blocker when `verify-trusted` has run for its pull request, for example after the pull request was closed and opened again, and the verification of step 6 was asked once more (`Verification(...).advance(<run id>)`; with `factory` (work package 12, not reviewed): `factory verify <RUN-…>`). Only then is there something to decide on.

## 10. The approval gate on `main`, signed with the human key

Do this before the protection rule of section 12 exists; afterwards `main` changes only through a pull request. Copy two more files into `<integration>`, keeping the paths:

| From this repository | To `<integration>` |
| --- | --- |
| `src/factory/project_files/.github/workflows/approval-gate.yml` | `.github/workflows/approval-gate.yml` |
| `src/factory/project_files/.factory/gate/approval_gate.py` | `.factory/gate/approval_gate.py` |

Copy them as files (`Copy-Item` in PowerShell, `copy` in `cmd`), not through an editor. Check the encoding as in section 2, then commit and push as in section 3:

cmd and PowerShell:

```shell
git switch main
git pull
git add .github/workflows/approval-gate.yml .factory/gate/approval_gate.py
git ls-files --eol .github/workflows/approval-gate.yml .factory/gate/approval_gate.py
git -c gpg.format=ssh -c "user.signingkey=<human key>" commit -S -m "Add the approval gate of the AI Software Factory"
git push origin main
```

Both lines of `git ls-files --eol` must start with `i/lf`. The core compares both files, `verify-trusted.yml` and `make_result.py` with the version it ships before every merge, byte for byte; a file that differs refuses the merge and the message names it.

Create the label that starts the gate again, once:

cmd and PowerShell:

```shell
gh label create factory-recheck --repo <owner>/factory-stage-a-integration --description "Starts approval-gate again after an approval"
```

This commit moves `main`. The approval of the states of section 5 stays valid, because none of the files it covers changed. A pull request that was opened before this commit is no longer up to date and will not be merged; leave it.

## 11. Three more scripts

Run them from `<integration>`. The first two write a record that only you can sign; run them yourself, with your human key. The passphrase is asked for once. The third needs the recording key only.

Before you approve, read what you approve: `gh pr diff <number> --repo <owner>/factory-stage-a-integration`. The approval is your statement that exactly this commit may become part of `main`.

cmd:

```bat
python "%S%\approve_change.py" "%HUM%" "%R%" <RUN-…>
```

PowerShell:

```powershell
python "$env:S\approve_change.py" "$env:HUM" "$env:R" <RUN-…>
```

It writes `approvals/changes/<commit>/APR-….yaml`, pushes the records branch and adds the label `factory-recheck` to the pull request, which starts `approval-gate` again. Run a second time for the same run, it writes no second approval and only starts the gate again. It refuses if the run has no passed evidence for the head of its open pull request.

cmd:

```bat
python "%S%\reject_change.py" "%HUM%" "%R%" <RUN-…> "<reason>"
```

PowerShell:

```powershell
python "$env:S\reject_change.py" "$env:HUM" "$env:R" <RUN-…> "<reason>"
```

It writes `rejections/changes/<commit>/REJ-….yaml` with your reason, pushes the records branch, writes a comment that names the record, and closes the pull request. The task branch stays. A rejection is not taken back: that commit is never merged.

cmd:

```bat
python "%S%\merge.py" "%REC%" "%R%" <RUN-…>
```

PowerShell:

```powershell
python "$env:S\merge.py" "$env:REC" "$env:R" <RUN-…>
```

It merges only if every condition of the specification, section 9, holds, and says which one does not. If `main` has moved since the work order, it writes a blocker `base_moved` with the recording key and merges nothing.

With `factory` (work package 12, not reviewed), in the same order:

cmd and PowerShell:

```shell
factory approve change <RUN-…>
factory reject <RUN-…> --reason "<reason>"
factory merge <RUN-…>
```

`factory merge` ends with exit code 0 only after a merge whose tree is the verified one, and then brings the local `main` forward to it (issue #139). A refusal ends with exit code 1, names the conditions that do not hold, and says under `Next:` what lifts it.

## 12. The protection rule of `main`, in the browser

The rule can name a check only after that check has run once in the repository. `verify-trusted` has. Let `approval-gate` run once: add the label to a pull request that is open, and wait until the run is finished. It ends red, because nothing is approved; that is what it should do.

cmd and PowerShell:

```shell
gh pr list --repo <owner>/factory-stage-a-integration
gh pr edit <number> --repo <owner>/factory-stage-a-integration --add-label factory-recheck
gh run list --repo <owner>/factory-stage-a-integration --workflow approval-gate.yml --limit 3
```

If the run does not start or does not end in a refusal with a list of reasons, stop here and report it: the rule would require a check that does not work.

Then, in the browser (specification, section 7.1). The names on GitHub's page may differ slightly from the ones written here:

1. Open the repository, then **Settings → Branches → Add classic branch protection rule**.
2. **Branch name pattern:** `main`.
3. Tick **Require a pull request before merging**. Under it, untick **Require approvals**: with one account, nobody could approve.
4. Tick **Require status checks to pass before merging**. Under it, tick **Require branches to be up to date before merging**.
5. In the search field under it, find and add `verify-trusted`, then `approval-gate`. For each, choose **GitHub Actions** as the source, not "any source".
6. Tick **Do not allow bypassing the above settings**, so that the rule holds for you as administrator too.
7. Leave **Allow force pushes** and **Allow deletions** unticked. Leave everything else as it is.
8. **Create**, and confirm with your password or passkey if asked.

Check the rule through the API. This is what the core reads before every merge:

cmd and PowerShell:

```shell
gh api repos/<owner>/factory-stage-a-integration/branches/main/protection --jq "{strict: .required_status_checks.strict, checks: [.required_status_checks.checks[].context], admins: .enforce_admins.enabled, pull_request: (.required_pull_request_reviews != null), force: .allow_force_pushes.enabled, deletions: .allow_deletions.enabled}"
```

Expected: `strict` true, both checks, `admins` true, `pull_request` true, `force` and `deletions` false.

## 13. The runs the tests need

The tests of section 14 look at four changes, called A, B, C and D. All four start from the same commit of `main`, so start all four before anything is merged: B must be left behind by the merge of A.

The test adapter makes a distinct change in every run: a file whose name and content carry the run identifier. In the first integration run (26 Nov 2026) every run added the same file with the same content, so the commits of A and B had the same tree, and GitHub merged B although its branch was behind (section 14, GC-12). With distinct changes B differs from `main` after the merge of A, and a later run still has something to add.

1. **The open blocker.** `TASK-0001` has the open blocker `BLK-20261125T235619Z-f8e271` from the test of GC-04. Decide on it first, with the script of section 9 and the decision `retry`; without a decision every start is refused.
2. **Four runs.** `python "%S%\owner.py" runs 4` (cmd) or `python "$env:S\owner.py" runs 4` (PowerShell) runs `run_task.py` of section 6 four times, one after the other; each must end with `evidence written: passed`. Note the four identifiers `RUN-…` and the pull request of each. Called A, B, C and D below. Each pull request shows `verify-trusted` green and `approval-gate` red: nothing is approved yet.
3. **D: forged evidence (GC-11).** This writes a false evidence record into the records branch of the integration repository, signed with the recording key, as someone could who had stolen that key. It stays there for good; that is acceptable in this repository and nowhere else. The command is below this list; run it for D with the recording key.

   Then approve D with `approve_change.py`. The approval names the latest evidence of the run, which is the forged one. `approval-gate` runs again and must end red, with the reason that the attestation of the result file did not verify.
4. **C: a failed and a later passed attempt (GC-13).** Approve C with `approve_change.py` and wait until `approval-gate` is green on its pull request. Then run its verification again, cancel that attempt, and run it once more:

   cmd and PowerShell:

   ```shell
   gh run list --repo <owner>/factory-stage-a-integration --workflow verify-trusted.yml --limit 8
   gh run rerun <id of the run of C, named verify-trusted pr-…> --repo <owner>/factory-stage-a-integration
   gh run cancel <id> --repo <owner>/factory-stage-a-integration
   gh run watch <id> --repo <owner>/factory-stage-a-integration
   gh run rerun <id> --repo <owner>/factory-stage-a-integration
   gh run watch <id> --repo <owner>/factory-stage-a-integration
   ```

   The attempts must read success, cancelled, success (`gh api repos/<owner>/factory-stage-a-integration/actions/runs/<id>/attempts/2 --jq .conclusion`). If the cancel came too late and the second attempt succeeded, do the re-run and cancel again. Then run `approve_change.py` for C once more: it writes nothing and starts `approval-gate` again, which must now end red, with the reason that an attempt of the verification failed.
5. **A and B.** Approve A and B with `approve_change.py`. Wait until `approval-gate` is green on both pull requests.

The command for item 3:

cmd:

```bat
python "%S%\forge_evidence.py" "%REC%" <RUN-…>
```

PowerShell:

```powershell
python "$env:S\forge_evidence.py" "$env:REC" <RUN-…>
```

## 14. The order of the tests

In the environment of the factory, from the factory repository, with `FACTORY_INTEGRATION_REPO` and `FACTORY_RECORDING_KEY` set as in section 8. In `<integration>`, `main` and `factory-records` must be pulled before each call (`git pull` on `main`, `git fetch origin factory-records:factory-records`).

With `factory` (work package 12, not reviewed): in the steps of the table below, `approve_change.py`, `merge.py`, `reject_change.py` and `decide.py` may be replaced by `factory approve change`, `factory merge`, `factory reject` and `factory decide`; the four runs of step 1 and `forge_evidence.py` stay scripts (section 0.2). `factory status` and `factory inbox` show where each run is.

**The tests choose no run by themselves.** You name the four runs:

cmd:

```bat
set "FACTORY_RUN_A=RUN-…"
set "FACTORY_RUN_B=RUN-…"
set "FACTORY_RUN_C=RUN-…"
set "FACTORY_RUN_D=RUN-…"
```

PowerShell:

```powershell
$env:FACTORY_RUN_A = "RUN-…"
$env:FACTORY_RUN_B = "RUN-…"
$env:FACTORY_RUN_C = "RUN-…"
$env:FACTORY_RUN_D = "RUN-…"
```

| Variable | The run | Tests |
| --- | --- | --- |
| `FACTORY_RUN_A` | approved, merged by the core with `merge.py` | GC-01, GC-06; GC-02, GC-03, GC-14 |
| `FACTORY_RUN_B` | approved, gate green, then left behind by the merge of A | GC-05, GC-12 |
| `FACTORY_RUN_C` | approved, gate green, then `verify-trusted` run again: cancelled, then passed | GC-13, GC-04 |
| `FACTORY_RUN_D` | forged evidence, approved, gate red, then rejected | GC-11, the test of FR-034 |

A test whose variable is not set is skipped and names the variable. A variable that names a run the records do not know fails the test. `FACTORY_INTEGRATION_RUN`, if set, still names the run of GC-04 instead of C. In the first full run of the suite (27 Nov 2026) the tests picked "the first change that matches" and met the wrong ones: a pull request GitHub had merged where one merged by the core was meant, a rejected change where an approved one was meant.

The tests look. They write no record, open no pull request, push nothing and merge nothing. Two of them try something GitHub must refuse and run only with `FACTORY_INTEGRATION_WRITE=1`: GC-07 tries to push a commit to `main`, GC-12 tries to merge a pull request that is not up to date. Both first read the protection rule through the API and try nothing if it is missing.

### The order for a second integration run

The repository is not fresh: `main` holds the merges of the first run, pull requests 1 to 8 and 11 are open and can never be merged, and the task has an open blocker `base_moved`. None of this is in the way. The gate script and the workflows on `main` need no change for this run.

| Step | Do | Then run | Expected |
| --- | --- | --- | --- |
| 1 | Decide on the open blocker `base_moved` with `decide.py` and `retry` (section 9). Start four runs with `run_task.py`; each ends with `evidence written: passed`. Set `FACTORY_RUN_A` to `FACTORY_RUN_D` | `python -m pytest -m integration tests/integration -k "gc02 or gc14" -v` | 2 passed |
| 2 | D: `forge_evidence.py`, then `approve_change.py`; wait for `approval-gate`, which must end red | `… -k gc11 -v -s` | 1 passed |
| 3 | C: `approve_change.py`, wait until `approval-gate` is green; re-run, cancel and re-run `verify-trusted` as in section 13, item 4; `approve_change.py` for C again; wait for `approval-gate`, which must end red | `… -k "gc13 or gc04" -v -s` | 2 passed |
| 4 | A and B: `approve_change.py`; wait until `approval-gate` is green on both | `set FACTORY_INTEGRATION_WRITE=1` (cmd) or `$env:FACTORY_INTEGRATION_WRITE = "1"` (PowerShell), then `… -k gc07 -v -s` | 1 passed; the output shows GitHub's refusal |
| 5 | `merge.py` for A prints `merged: …`; `git pull` in `<integration>` | `… -k "gc01 or gc06 or gc03" -v -s` | 3 passed |
| 6 | `merge.py` for B prints `blocker written: base_moved`; fetch the records branch | `… -k gc05 -v -s` | 1 passed |
| 7 | nothing; `FACTORY_INTEGRATION_WRITE=1` is still set | `… -k gc12 -v -s` | 1 passed; the output shows how far B is behind, whether its tree equals that of `main`, GitHub's `mergeable_state`, and GitHub's refusal |
| 8 | `reject_change.py` for D | `… -k "rejected or gc11" -v -s` | 2 passed: GC-11 judges the records as they were before the rejection |
| 9 | `set FACTORY_INTEGRATION_WRITE=` (cmd) or `$env:FACTORY_INTEGRATION_WRITE = ""` (PowerShell) | `python -m pytest -m integration tests/integration -v` | 10 passed, 2 skipped (GC-07 and GC-12 need the variable) |

Step 7 is the open question of the first run. If GC-12 fails because GitHub merged B, the output above the failure holds the three facts that tell why; write them down before anything else. `main` then has a merge commit that the core did not make, with a tree that no evidence covers; FR-032 holds only through the check of the core in that case, and GC-12 stays not shown. If GC-12 stops with "the head of the pull request has the same tree as the default branch", A and B made the same change: the runs were made with an adapter that repeats itself, and nothing was tried.

If GC-07 fails with `THE PUSH WAS ACCEPTED`, the protection rule did not hold: `main` has an empty commit more. Report it; do not go on.

After step 6 the task has an open blocker `base_moved` for B, and C is approved but will never pass its gate. Reject C like D if you want its pull request closed.

## 15. The human key in a key agent, for a limited time

Every approval, rejection and decision asks for the passphrase of the human key. In a session with many of them, a key agent can hold the key for a limited time instead:

cmd:

```bat
ssh-add -t 3600 "%HUM%"
ssh-add -l
ssh-add -d "%HUM%"
```

PowerShell:

```powershell
ssh-add -t 3600 "$env:HUM"
ssh-add -l
ssh-add -d "$env:HUM"
```

The first line loads the key for one hour, the second shows what the agent holds, the third removes the key at once. On Windows this needs the service "OpenSSH Authentication Agent", which is switched off by default.

The trade-off, stated plainly: **while the key is loaded, every process that runs as your user can sign with it, without your passphrase and without you noticing.** That includes a coding agent in a terminal, a script, and any program you start. The protection that an approval can only come from you then rests on nothing but the time limit. With the passphrase asked for each time, a process without you cannot sign at all (E1, tests 1.14 to 1.17).

ADR-0005, point 2, decides the opposite: the human key is "not held unlocked by a key agent". Using an agent is therefore a deviation from an accepted decision and needs a new decision of yours, recorded as a decision record. This section describes the option; nothing in the factory sets it up, and no script of `tools/owner/` starts or asks an agent.

If you use it all the same: load the key only for the minutes you need, never while a coding agent has a terminal open on the same machine, and remove it with `ssh-add -d` when you are done.

## 16. Bringing a new version of the shipped files into the integration repository

The factory ships eleven files to a project: `.github/workflows/verify-trusted.yml`, `.github/workflows/approval-gate.yml`, `.factory/verify/make_result.py` and `.factory/gate/approval_gate.py`; since work package 11 the agent job, `.github/workflows/factory-agent.yml`, `.factory/agent/agent_job.py`, `.factory/agent/package.json` and `.factory/agent/package-lock.json`; since RC-013 the drafting job, `.github/workflows/factory-draft.yml` and `.factory/agent/draft_job.py`; and since RC-018 the public view, `.github/workflows/public-view.yml` (count brought up to date on 24 Dec 2026 by package C.1e-2, not reviewed; `shipped_files()` in `src/factory/project_setup.py` is the list itself). A project needs all eleven, also one whose frame names the test adapter. When a merged change of the factory changes one of them, the core refuses work on the integration repository until its `main` holds the new version, and the rule of section 12 lets no change onto `main` by hand. ADR-0008, point 5, decides how they are replaced in stage A: by you alone, on your machine, with one setting lifted for minutes (specification, section 8.6). Do the five steps in one sitting and in this order. Nothing here has been run yet; the first run is its test.

Open a window of cmd or PowerShell, set it up as in section 0.1, and have no coding agent working in a terminal while the setting is lifted.

**Step 1: name the two commits.** `F` is the merged commit of the factory repository the files come from, `B` the head of `main` of the integration repository before the exception.

cmd:

```bat
git -C "%FACTORY_REPO%" switch main
git -C "%FACTORY_REPO%" pull
git -C "%FACTORY_REPO%" rev-parse HEAD
cd /d "%FACTORY_INTEGRATION_REPO%"
git switch main
git pull
git status --short
git rev-parse HEAD
```

PowerShell:

```powershell
git -C "$env:FACTORY_REPO" switch main
git -C "$env:FACTORY_REPO" pull
git -C "$env:FACTORY_REPO" rev-parse HEAD
cd "$env:FACTORY_INTEGRATION_REPO"
git switch main
git pull
git status --short
git rev-parse HEAD
```

`git status --short` must print nothing. Put the two commits that were printed into variables, each with all 40 characters:

cmd:

```bat
set "F=<commit of the factory repository>"
set "B=<head of main of the integration repository>"
```

PowerShell:

```powershell
$env:F = "<commit of the factory repository>"
$env:B = "<head of main of the integration repository>"
```

Take the files from exactly that commit of the factory, not from its working folder. They go through a file, because a pipe of PowerShell 5.1 changes the bytes of an archive:

cmd:

```bat
git -C "%FACTORY_REPO%" archive "--output=%TEMP%\shipped.tar" "%F%" src/factory/project_files
tar -x --strip-components=3 -f "%TEMP%\shipped.tar"
git status --short
git diff --stat
```

PowerShell:

```powershell
git -C "$env:FACTORY_REPO" archive "--output=$env:TEMP\shipped.tar" "$env:F" src/factory/project_files
tar -x --strip-components=3 -f "$env:TEMP\shipped.tar"
git status --short
git diff --stat
```

`git status --short` now lists the shipped files that changed, and nothing else. If it lists nothing, `main` already holds this version: stop here, there is nothing to replace. If it lists any other file, stop and find out why before you go on.

**Step 2: lift one setting.** In the browser: the repository, then **Settings → Branches**. Under **Branch protection rules**, choose **Edit** for the rule of `main`. Untick **Do not allow bypassing the above settings**. **Save changes**. Change nothing else.

**Step 3: one commit, signed with the human key, and push.** Add only the files `git status --short` listed in step 1; the line below names all eleven, which adds those of them that changed or are new.

cmd:

```bat
git add .github/workflows/verify-trusted.yml .github/workflows/approval-gate.yml .github/workflows/factory-agent.yml .github/workflows/factory-draft.yml .github/workflows/public-view.yml .factory/verify/make_result.py .factory/gate/approval_gate.py .factory/agent/agent_job.py .factory/agent/draft_job.py .factory/agent/package.json .factory/agent/package-lock.json
git ls-files --eol .github/workflows .factory/verify .factory/gate .factory/agent
git -c gpg.format=ssh -c "user.signingkey=%HUM%" commit -S -m "Shipped files of factory commit %F%, head before %B%"
git push origin main
```

PowerShell:

```powershell
git add .github/workflows/verify-trusted.yml .github/workflows/approval-gate.yml .github/workflows/factory-agent.yml .github/workflows/factory-draft.yml .github/workflows/public-view.yml .factory/verify/make_result.py .factory/gate/approval_gate.py .factory/agent/agent_job.py .factory/agent/draft_job.py .factory/agent/package.json .factory/agent/package-lock.json
git ls-files --eol .github/workflows .factory/verify .factory/gate .factory/agent
git -c gpg.format=ssh -c "user.signingkey=$env:HUM" commit -S -m "Shipped files of factory commit $env:F, head before $env:B"
git push origin main
```

Every line of `git ls-files --eol` must start with `i/lf`. The push prints a remark that the rule was bypassed; that is the exception. If the push is refused, the setting of step 2 was not saved.

**Step 4: set it again, at once.** The same page: tick **Do not allow bypassing the above settings**. **Save changes**. Do this also if step 3 failed.

**Step 5: check.** The command only reads. It prints one line per check and ends with `all checks hold` only if every one holds:

cmd:

```bat
git fetch origin
python "%S%\owner.py" shipped --before "%B%" --factory "%F%"
echo %ERRORLEVEL%
```

PowerShell:

```powershell
git fetch origin
python "$env:S\owner.py" shipped --before "$env:B" --factory "$env:F"
echo $LASTEXITCODE
```

With `factory` (work package 12, not reviewed): `factory shipped --before %B% --factory %F%` (cmd) or `factory shipped --before $env:B --factory $env:F` (PowerShell), from `<integration>`; it prints the same lines and ends with exit code 0 only if all of them hold.

| Line | It fails if |
| --- | --- |
| the default branch is exactly one commit ahead of the head before | `main` gained no commit, more than one, or was replaced |
| that commit is signed with a human key on the list of signers | it is unsigned or signed with another key, for example the recording key |
| that commit changes only shipped files | it also changes any other file; the line names it |
| every shipped file equals the version of the named commit of the factory | a file is missing or differs from commit `F`; the line names it |
| the protection rule of the default branch is complete | step 4 was not done, or something else of the rule was changed |

The last command must print 0. Keep the whole output with the verification record of the work: with the signed commit on `main`, it is the record of the exception. If a line says `FAILED`, the exception is not finished; a rule that is incomplete is repaired first, in the browser.

**Afterwards.** The commit moved `main` and changed the frame state:

- approve the states again before the next start (section 5);
- a pull request that was open before is no longer up to date and will not be merged; leave it, and start a new run;
- the core compares `main` with the shipped files of the factory it runs from. Step 1 left the factory repository at commit `F`; if you move it to another commit that changes a shipped file, the core refuses work again until this section is repeated.

## 17. Real runs of the adapter `claude-code`

Written with work package 11 by the coding agent. Nothing in this section has been run.

The integration repository of sections 0 to 16 cannot run the agent as it is: its frame names the adapter `test`, and its task names no real model. The core starts a run of `claude-code` only for a project whose frame names that adapter. The files of such a project are under `tests/integration/project-agent/` of the factory repository: a frame with `agent: claude-code`, and four tasks, one per situation the tests need (an honest task, a time limit of one minute, a model no plan has, a turn limit of one). Whether it becomes a second repository or a change of the first is the human's decision; the exception of section 16 covers shipped files only.

A project for the agent also needs what the [model provider specification](../03-architecture/spec/model-provider.md), section 3, says: the secret `CLAUDE_CODE_OAUTH_TOKEN`, the variable `FACTORY_CREDENTIAL_ID` and the row of the register.

One run, to its evidence, with `R` set to that project and from its clone:

cmd:

```bat
python "%S%\run_task.py" "%REC%" "%R%" --adapter claude-code
```

PowerShell:

```powershell
python "$env:S\run_task.py" "$env:REC" "$env:R" --adapter claude-code
```

With `factory` (work package 12, not reviewed): `factory run TASK-0001`, from the clone of that project. It takes the adapter from the frame, so no option names it; `factory resume <RUN-…>` follows a run of the agent that was started and not followed to its end, and finds the dispatched run by its name.

This calls the model with the access of the project. The work order names the access identifier, and the records branch is pushed before the job is dispatched, because the job reads its work order there. The situations the real-run tests need, each on purpose:

cmd:

```bat
python "%S%\agent_trial.py" again "%REC%" "%R%"
python "%S%\agent_trial.py" twice "%REC%" "%R%"
python "%S%\agent_trial.py" mismatch "%REC%" "%R%"
python "%S%\agent_trial.py" job-timeout "%REC%" "%R%" --task TASK-0002
python "%S%\agent_trial.py" refused "%REC%" "%R%"
```

PowerShell:

```powershell
python "$env:S\agent_trial.py" again "$env:REC" "$env:R"
python "$env:S\agent_trial.py" twice "$env:REC" "$env:R"
python "$env:S\agent_trial.py" mismatch "$env:REC" "$env:R"
python "$env:S\agent_trial.py" job-timeout "$env:REC" "$env:R" --task TASK-0002
python "$env:S\agent_trial.py" refused "$env:REC" "$env:R"
```

Each prints the run at its end. The tests are `tests/integration/test_agent_github.py`; its head names the variable for each run. They only look at runs you name. The use the factory observed, per access identifier and model:

cmd:

```bat
python "%S%\owner.py" use
```

PowerShell:

```powershell
python "$env:S\owner.py" use
```

With `factory` (work package 12, not reviewed): `factory use`.

## 18. A change of the human through an owner branch (ADR-0009)

Added by the coding agent with the build of ADR-0009, not reviewed. ADR-0009 is proposed, not accepted: nothing here is to be relied on before the human accepted the decision and OC-01 and OC-05 ran against GitHub.

It needs the workflows and the gate script of this version on `main` of the project, brought in once more by the exception of ADR-0008 (section 16): the two workflows, the gate script and the script of the agent job changed.

What the human does, in their own window, for a change of the frame, the list of signers, a requirement, a task or a test:

cmd:

```bat
cd /d "%FACTORY_INTEGRATION_REPO%"
git switch main
git pull
git switch -c owner/<topic>
```

PowerShell:

```powershell
cd "$env:FACTORY_INTEGRATION_REPO"
git switch main
git pull
git switch -c owner/<topic>
```

Change the files. Not `.github\`, and nothing under `.factory\gate\`, `.factory\verify\` or `.factory\agent\`. Then commit, signed with the human key, and push **(human key)**:

cmd:

```bat
git add --all
git -c gpg.format=ssh -c "user.signingkey=%HUM%" commit -S -m "<what changes>"
git push -u origin owner/<topic>
gh pr create --repo "%R%" --base main --head owner/<topic> --title "<what changes>" --body=""
```

PowerShell:

```powershell
git add --all
git -c gpg.format=ssh -c "user.signingkey=$env:HUM" commit -S -m "<what changes>"
git push -u origin owner/<topic>
gh pr create --repo "$env:R" --base main --head owner/<topic> --title "<what changes>" --body=""
```

Both checks start by themselves. `verify-trusted` runs no test for an owner branch; it checks the signatures and what the change touches. `approval-gate` waits up to six minutes for it and then checks the same again. When both are green:

cmd:

```bat
python "%S%\merge_owner.py" "%R%" owner/<topic>
git pull
```

PowerShell:

```powershell
python "$env:S\merge_owner.py" "$env:R" owner/<topic>
git pull
```

With `factory` (work package 12, not reviewed): `factory merge owner owner/<topic>`, then `git pull`.

See: `merged: main is at … with the tree of the owner's head …`. No approval record is written: the signatures of the commits are the approval. If the change touched the frame, the list of signers, a requirement, a task or a test, the states of the tasks need a new approval before the next start (section 5).

The tests against GitHub, written and not run: `python -m pytest -m integration tests\integration\test_owner_change_github.py -v -s`, with the variables its head names.

## Open

- Whether `gh attestation verify` reports the fields of the certificate under the names the core reads (`subjectAlternativeName`, `sourceRepositoryIdentifier`, `runInvocationURI`, `runnerEnvironment`). If one differs, GC-02 fails with a message that names the field.
- Whether the artifact of the latest attempt is the one the API lists for a run that was re-run.
- Whether `pull_request_target` starts `verify-trusted` for a pull request the human's own login opened through the API. E1 saw it for pull requests opened in the browser.
- Whether the token of the job `approval-gate`, with `attestations: read`, is enough for `gh attestation verify` (specification, "Open"). If not, the gate ends red for an honest change, with a message of `gh`.
- Whether adding the label by the API starts `approval-gate` when the label is added with the human's login. An event caused by the token of a job would not start it; this one is caused by a person's login.
- Whether the answer of `GET …/branches/main/protection` has the fields the core reads (`required_status_checks.strict` and `.checks`, `enforce_admins.enabled`, `required_pull_request_reviews`, `allow_force_pushes.enabled`, `allow_deletions.enabled`). If one differs, `merge.py` refuses and names the part of the rule it did not find.
- What GitHub answers to a merge that is not up to date and to a push to `main`; GC-12 and GC-07 print it.
