# The Walking Skeleton, Step by Step

Status: Draft 2, 29 Nov 2026, written by the coding agent (Claude Code) with work package 14, part 1. **Not reviewed.** The coding agent has run no step of it: it is written from the code and the documents on `main`. Draft 2 takes in the human's decisions on the gaps of Draft 1: the repetition with `factory approve task --again`, the reading of "the same initial state", QR-001 left open for stage A, and the order of section 3 as the human ran it on `trusscalc` on 29 Nov 2026. Where a step does not work as written, the step is wrong, not the reader.

The steps the human follows, from a fresh clone of the factory, to meet the three criteria of the [plan of stage A](../06-backlog/stage-a-plan.md), section 1:

1. With the test adapter, the walking skeleton runs through completely from a fresh clone every time (section 2).
2. With Claude Code it is executed twice from a fresh clone; at least one execution reaches the merge, and one that does not ends in a correctly recorded blocker (section 3).
3. One command shows the chain from the requirement through the test to the evidence (section 4).

Every step is a command of `factory` ([command-line.md](../03-architecture/spec/command-line.md)) where one exists. Where none exists, the step says so and names what is used instead: Git and `gh`, for what the factory does not do. No step uses a script.

**Shells.** The line above each block of commands names the shell it is for. `cmd and PowerShell` means that the same text is right in both; where they differ, both forms are given, and you use one of them. PowerShell is Windows PowerShell 5.1, which Windows brings along. A command inside a sentence is the same in both, unless the sentence names one. Replace everything in angle brackets, with the brackets.

## 0. Readings chosen for stage A, and what the code on `main` does not do

**The readings**, decided by the human on 29 Nov 2026:

| Point | Reading for stage A |
| --- | --- |
| "The same initial state" (QR-003) | The same approved states of frame, requirement, task and tests. Code that earlier passes merged is not reset: each pass starts from the `main` the pass before left. Every pass must give the same decisions and the same kinds of records. Resetting a project is open for stage B. |
| "Every time" (criterion 1) | Three passes with the test adapter, one of them from a second fresh clone of the factory. |
| QR-001 | Stays open for stage A. No command on `main` builds a recorded state and verifies it again with one command. The manual check is in section 4.1; it is not the one command QR-001 asks for. |

**What cannot be done as one would expect.** None of these is worked around below; each is named again where it comes up.

| No. | What | Where | What the steps do instead |
| --- | --- | --- | --- |
| G1 | The environment file `factory-env.bat` of the guide cannot serve a fresh clone with an environment of its own. Its five paths are fixed lines at its top, among them `FACTORY_VENV=C:\Mazen\venvs\factory`, and it refuses a checkout with a changed file, so the line cannot be changed for the trial either. | 1 | The environment is activated by hand. `factory` does not need the file (command-line.md, section 3). |
| G2 | The owner change of step 3.2 uses ADR-0009, which is **proposed, not accepted** on `main`. Only the human accepts a decision record. | 3.2 | The step is written as integration-setup.md, section 18, gives it, and as the human ran it on 29 Nov 2026. |
| G3 | Whether `factory-stage-a-integration` passes the checks of the project today is not known to the writer. `factory run` and `factory merge` ask them (github-and-ci.md, section 8.3) and write a blocker `rule_missing` if one fails. The files the factory ships changed after the last replacement that is recorded for that repository (VR-010): the agent job came with package 11, the owner branch with ADR-0009, and the gate script changed again on 29 Nov 2026. | 2.1 | `factory doctor` shows the checks without writing anything. If "shipped files" fails, integration-setup.md, section 16, replaces them. |
| G4 | Finding F1 is open: `factory reject` refused the right passphrase twice on Windows, and the cause was not found (VR-012). | 2, 3 | If a subcommand with the human key refuses a passphrase that is right, note it as a finding; its `Next:` says how to check the key by itself in the same window. |

## 1. A fresh clone of the factory, with its own environment

Nothing is taken from the existing clone of the factory or from its Python environment. Taken from before are only: your two keys, the login of `gh`, and the tools `git`, `gh` and `gitleaks`.

In a new window of cmd or PowerShell. The folder `C:\work\skeleton` stands for any new, empty folder.

cmd:

```bat
mkdir C:\work\skeleton
cd /d C:\work\skeleton
git clone https://github.com/Mazen-Khamis/AI-Software-Factory.git factory
python -m venv venv
call venv\Scripts\activate.bat
cd factory
python -m pip install -e ".[dev]"
cd ..
```

PowerShell:

```powershell
mkdir C:\work\skeleton
cd C:\work\skeleton
git clone https://github.com/Mazen-Khamis/AI-Software-Factory.git factory
python -m venv venv
venv\Scripts\Activate.ps1
cd factory
python -m pip install -e ".[dev]"
cd ..
```

If Windows does not let `Activate.ps1` run, type `Set-ExecutionPolicy -Scope Process RemoteSigned` in the PowerShell window first.

Check: pip ends with `Successfully installed`, and the list after it holds `ai-software-factory` and `rich-15.0.0`; `where.exe factory` prints `C:\work\skeleton\venv\Scripts\factory.exe` first; `git -C factory status` says `On branch main` and `nothing to commit`. A subcommand with a key runs only from a clean checkout of `main` whose package this environment uses.

`factory-env.bat` is not called (G1). What it would set is set by hand, in this window:

cmd:

```bat
set "PATH=C:\Program Files\GitHub CLI;%PATH%"
set "FACTORY_HUMAN_KEY=%USERPROFILE%\.ssh\factory_human"
set "FACTORY_RECORDING_KEY=%USERPROFILE%\.ssh\factory_recorder"
gh auth status
where.exe gitleaks
```

PowerShell:

```powershell
$env:PATH = "C:\Program Files\GitHub CLI;$env:PATH"
$env:FACTORY_HUMAN_KEY = "$env:USERPROFILE\.ssh\factory_human"
$env:FACTORY_RECORDING_KEY = "$env:USERPROFILE\.ssh\factory_recorder"
gh auth status
where.exe gitleaks
```

Both variables are paths, never content. `gitleaks` must be found: until now it lay in the folder `Scripts` of the old environment, which this window does not use; put its folder on the `PATH`, or the run ends with a rejected package.

Your file `%USERPROFILE%\.factory\config.toml` stays where it is. It does not decide the project in the steps below, because every step is typed inside the clone of its project, and the working directory comes before the file. The first line of every output, `project: <folder> (the working directory)`, shows it; if it names another folder or another source, stop.

The clones of the two projects are fresh as well:

cmd and PowerShell:

```shell
git clone https://github.com/Mazen-Khamis/factory-stage-a-integration.git integration
git -C integration fetch origin factory-records:factory-records
git clone https://github.com/Mazen-Khamis/trusscalc.git trusscalc
git -C trusscalc fetch origin factory-records:factory-records
```

The second line of each pair is needed once: a clone has the records branch only as `origin/factory-records`, and the factory reads the local branch. Without it every command stops with exit code 3 and `Next: git fetch origin factory-records:factory-records`.

Then the check of the environment and of each project:

cmd:

```bat
cd /d C:\work\skeleton\integration
factory doctor
cd /d C:\work\skeleton\trusscalc
factory doctor
```

PowerShell:

```powershell
cd C:\work\skeleton\integration
factory doctor
cd C:\work\skeleton\trusscalc
factory doctor
```

Expected, each time: nine lines, each with `ok`, and exit code 0 (`echo %ERRORLEVEL%` in cmd, `echo $LASTEXITCODE` in PowerShell). The lines are: `git`, `gh` (2.102.0 or later), `gitleaks`, `factory checkout clean on main` (it names `C:\work\skeleton\factory`), `human key present (not read)`, `recording key present (not read)`, `project`, `shipped files`, `rules of the project (github-and-ci.md, 8.3)`.

If a line says `MISSING`, repair it before anything else; `doctor` writes nothing. For the integration repository see G3; for `trusscalc` see step 0 of section 3.

## 2. With the test adapter, on `factory-stage-a-integration` (criterion 1)

All commands in `C:\work\skeleton\integration`. The frame of that project names the adapter `test`, so no model is called; the prepared change adds one file under `src/hello/` whose name carries the run identifier.

Three passes, one of them from a second fresh clone of the factory (section 0).

### 2.1 Before the first pass

cmd and PowerShell:

```shell
git pull --ff-only origin main
git fetch origin factory-records:factory-records
factory inbox
factory status
```

The repository is not fresh: it holds the runs of packages 08 to 10. `inbox` lists what waits. An open blocker of `TASK-0001` refuses every start; decide each one that names `TASK-0001`, with the command its row gives (`factory decide <BLK-…> retry --note "<why>"`). An open run is followed first (`factory resume <RUN-…>`), because only one run executes at a time. Old changes that wait for approval and will never be merged may stay; they do not stand in the way.

### 2.2 One pass

| Step | Command | Key | What to check afterwards |
| --- | --- | --- | --- |
| 1 | first pass: `factory approve task TASK-0001`; every later pass: `factory approve task TASK-0001 --again` | human | Four lines `approves: frame … / requirement … / task … / tests …` with their states stand above the prompt for the passphrase. Then `approval APR-… written in commit …`, exit code 0, `Next: factory run TASK-0001`. In every pass the four states are the same values: that is the initial state of the pass (section 0). With `--again` one line more: `asked for with --again: the next run of TASK-0001 is a new attempt`. |
| 2 | `factory run TASK-0001` | recording | `work order WO-… written; run RUN-… of TASK-0001 dispatched once`; then one line per phase: `collecting` (with `task branch factory/TASK-0001/RUN-… and run record written: completed`) and `verifying`; the run of the test adapter ends at once, so a line `running` need not appear; then `evidence EV-… written: passed`, exit code 0, `Next: factory approve change RUN-…`. On GitHub: a branch `factory/TASK-0001/RUN-…`, a pull request, a run of `verify-trusted` named `verify-trusted pr-<number> <commit>`. The command looks every 30 seconds; the verification takes minutes. After Ctrl+C, `factory resume <RUN-…>` goes on without a second dispatch. |
| 3 | `gh pr diff <number> --repo Mazen-Khamis/factory-stage-a-integration` | – | No command of `factory` shows the change. The diff adds exactly one file, `src/hello/changed_by_RUN-….txt`. The number is in `factory status`, column `pr`. |
| 4 | `factory approve change <RUN-…>` | human | `signs: approval of the change of RUN-…` and `approves: change TASK-0001 commit <head> evidence EV-…` stand above the prompt; the commit is the head of the pull request, the evidence the one of step 2. Then `approval written; approval-gate started again`, `Next: factory merge RUN-…`. |
| 5 | `gh pr checks <number> --repo Mazen-Khamis/factory-stage-a-integration --watch` | – | No command of `factory` waits for the gate. Both `verify-trusted` and `approval-gate` end green. |
| 6 | `factory merge <RUN-…>` | recording | `merged: main is at <commit> with the tree of the implementation commit`, exit code 0; the local `main` moves forward to it (issue #139). If it says `nothing merged`, it lists the conditions that do not hold and names under `Next:` what lifts them; a gate that still runs is the usual one. |
| 7 | `factory pull` | – | nothing to do: `main` is at the commit step 6 named already. |
| 8 | `factory chain REQ-0001` | – | See below. |
| 9 | `factory inbox` | – | No row for the run of this pass. |

`<RUN-…>` may be typed as the last six characters of the identifier.

What `chain` must show for the pass, top to bottom: the line `requirement REQ-0001  state sha256:…`; under it `task TASK-0001  verified`; `acceptance tests  state sha256:…` with the file `tests/acceptance/test_hello.py`; the approval of the states of step 1 marked `current`; `work order WO-…  base <commit>  from APR-…`; `run RUN-…  completed  commit <head>  merged`; `evidence EV-…  passed  test state sha256:…  commit <head>`, where the test state is the one of the line `acceptance tests`; `approval of the change APR-…  commit <head>  evidence EV-…`; `merge commit <commit> on the default branch`, the commit of step 6. After a later pass the earlier passes stand in the tree as well, each with its own approval of the states, all of them `current`.

The pass is complete when all nine steps gave what the table says, without a step outside it.

### 2.3 Every time: the repetition

After a merge, the same commands answer that the pass was done: `factory approve task TASK-0001` says `exists already`, and `factory run TASK-0001` says `the run RUN-… of TASK-0001 exists already (merged); nothing was started`. Both are what the specification asks of a repeated command.

Another pass is your explicit decision, and `--again` is how you give it: `factory approve task TASK-0001 --again` writes a new approval of the same states, although one exists, and shows the four states before the passphrase like every signature. After it `factory run TASK-0001` starts a new attempt, because the newest approval of the current states is another one than the one the merged run started from. The pass is then steps 2 to 9 of the table.

What is the same in every pass, and what is not:

- **The same initial state**, in the reading of section 0: the four states step 1 prints are the same values in every pass, and so are the lines `state sha256:…` of requirement, task and acceptance tests in `chain`.
- **The same decisions and the same kinds of records, in the same order:** an approval of the states, a work order, a run record `completed`, an evidence `passed`, an approval of the change, a merge whose tree is the tree of the implementation commit.
- **Not the same, and meant so:** `main` holds one file more after each pass, because merged code is not reset, and every identifier and commit is new.

The second fresh clone: before one of the three passes, do section 1 again in another new folder (factory, environment and the clone of the integration repository), and run that pass there, with `--again` in step 1.

If a pass ends in a blocker instead of evidence, that is a finding, not a repetition: the output names the blocker and its reason, `factory inbox` lists it, and the next start needs your decision on it.

## 3. With Claude Code, on `Mazen-Khamis/trusscalc` (criterion 2)

All commands in `C:\work\skeleton\trusscalc`. The frame names the adapter of the agent, so `factory run` dispatches the agent job of the project: it calls the model with the access of the project and uses your subscription.

The order is the one the human ran on 29 Nov 2026:

| Order | What | Section |
| --- | --- | --- |
| 0 | the shipped files of the project are current | 3.1 |
| 1 | the owner change that adds `TASK-0002` (on 29 Nov 2026: pull request 2 of `trusscalc`, merged with `factory merge owner`) | 3.2 |
| 2 | `TASK-0001` to its merge | 3.3 |
| 3 | `TASK-0002` to the blocker `turn_limit` | 3.4 |
| 4 | `factory chain REQ-0001` | 4 |

The owner change comes first, while nothing of the factory is open on the project: it moves `main`, and a change of `TASK-0001` that was open at that moment could no longer be merged (its merge would end in a blocker `base_moved`). Adding `TASK-0002` changes no state that the approval of `TASK-0001` covers (frame, requirement, task and tests of `TASK-0001`).

The two executions of criterion 2 are 3.3 and 3.4. Before the first run, in the browser or with `gh`: the repository has the secret `CLAUDE_CODE_OAUTH_TOKEN` and the variable `FACTORY_CREDENTIAL_ID` with the value `CRED-trusscalc-1`, the access of the register (rights-and-credentials.md, section 6; model-provider.md, section 3). `gh variable list --repo Mazen-Khamis/trusscalc` shows the variable; a secret can only be listed by name (`gh secret list --repo Mazen-Khamis/trusscalc`). `factory` checks neither before the dispatch: a missing variable refuses the start, a wrong one makes the job refuse the work order, a missing or revoked token fails the run with a blocker.

### 3.1 Step 0: the shipped files are current

Before the owner change, `main` of the project must hold the files the factory ships in the version of the factory you run from. The owner change is checked by the two workflows and the gate script on `main` of the project, and the core refuses a merge, also `factory merge owner`, while a shipped file differs.

cmd and PowerShell:

```shell
factory doctor
```

The line `shipped files` must say `ok`. If it says `MISSING`, it names each file that differs. They are replaced by you alone, by the exception of ADR-0008, point 5, as integration-setup.md, section 16, gives it step by step; its last step is the check `factory shipped --before <head before> --factory <commit of the factory>`, which must end with `all checks hold` and exit code 0. `factory ship`, started by you in your own window, does the same steps as one command (26 Dec 2026, issue #153): the exception is a signed commit of yours with one setting of the protection rule lifted for the push.

Afterwards `factory doctor` gives nine of nine, and `main` of the project has moved: pull it (`git pull --ff-only origin main`).

### 3.2 Step 1: the owner change that adds `TASK-0002`

No command of `factory` writes a task or opens the pull request of an owner branch; this is Git and `gh`, as integration-setup.md, section 18, gives it, and `factory merge owner` at the end. ADR-0009 is proposed, not accepted (G2).

If `tasks/TASK-0002.yaml` is on `main` of the project already, as it is on `trusscalc` since 29 Nov 2026, this step is done; check with `factory chain REQ-0001`, which lists `task TASK-0002`.

`TASK-0002` is `TASK-0001` with one difference that is meant: a turn limit of 1, so that the agent cannot finish. Its file `tasks/TASK-0002.yaml` is a copy of `tasks/TASK-0001.yaml` with `id: TASK-0002` and `turns: 1` in `limits`; requirement, acceptance tests, allowed paths, model and the other limits stay.

cmd and PowerShell:

```shell
git switch main
git pull --ff-only origin main
git switch -c owner/task-0002
copy tasks\TASK-0001.yaml tasks\TASK-0002.yaml
```

Change the two values in the new file with an editor that writes UTF-8 without a byte order mark and with LF line endings; then check and commit, signed with the human key:

cmd:

```bat
git add tasks/TASK-0002.yaml
git ls-files --eol tasks/TASK-0002.yaml
git -c gpg.format=ssh -c "user.signingkey=%FACTORY_HUMAN_KEY%" commit -S -m "Add TASK-0002: TASK-0001 with a turn limit of 1"
git push -u origin owner/task-0002
gh pr create --repo Mazen-Khamis/trusscalc --base main --head owner/task-0002 --title "Add TASK-0002: TASK-0001 with a turn limit of 1" --body=""
gh pr checks <number> --repo Mazen-Khamis/trusscalc --watch
```

PowerShell:

```powershell
git add tasks/TASK-0002.yaml
git ls-files --eol tasks/TASK-0002.yaml
git -c gpg.format=ssh -c "user.signingkey=$env:FACTORY_HUMAN_KEY" commit -S -m "Add TASK-0002: TASK-0001 with a turn limit of 1"
git push -u origin owner/task-0002
gh pr create --repo Mazen-Khamis/trusscalc --base main --head owner/task-0002 --title "Add TASK-0002: TASK-0001 with a turn limit of 1" --body=""
gh pr checks <number> --repo Mazen-Khamis/trusscalc --watch
```

Check: `git ls-files --eol` starts with `i/lf`. The change holds one file under `tasks/` and nothing else. Both checks start by themselves and end green; `verify-trusted` runs no test for an owner branch, it checks the signature and what the change touches, and `approval-gate` waits for it and checks the same again.

cmd and PowerShell:

```shell
factory merge owner owner/task-0002
git pull --ff-only origin main
```

Check: `merged: main is at <commit> with the tree of the owner's head …`, exit code 0. No approval record is written: the signature of the commit is the approval. `factory chain REQ-0001` now lists `task TASK-0002  not approved` next to `TASK-0001`, and `factory inbox` has the row `states to approve  TASK-0002`.

If a check stays red or the merge is refused, the output of `factory merge owner` lists the conditions that do not hold. Do not merge by hand.

### 3.3 Step 2: `TASK-0001` to the merge

The steps are those of the table in 2.2, with `factory approve task TASK-0001` in step 1 and `Mazen-Khamis/trusscalc` in steps 3 and 5. What differs:

- Step 2, `factory run TASK-0001`: the phases are `pending`, `running`, `collecting`, `verifying`. `pending` lasts until the job has started on GitHub; `running` is the agent, up to the time limit of the task, which the line shows. On GitHub there is one run of the workflow `factory-agent` named `agent RUN-…`. The run record names the access `CRED-trusscalc-1` and the model the agent reported.
- Step 3, the diff: this time it is what the agent wrote. Read it. The approval is your statement that exactly this commit may become part of `main`. It may change only paths the task allows; the core rejects a package that changes an acceptance test or a path outside them before it writes the task branch, and you look again.
- If step 2 ends in a blocker instead of evidence (the agent did not finish, the package was rejected, the tests failed), this execution did not reach the merge. Decide the blocker with `retry` and run again; the run that failed stays on the records branch and counts for what you record.
- If `TASK-0001` was merged on this project before, as on `trusscalc` since 29 Nov 2026, another execution is another attempt: step 1 is then `factory approve task TASK-0001 --again`.

Afterwards `factory use` shows the use the run reported, per access and model.

### 3.4 Step 3: `TASK-0002` to a recorded blocker

| Step | Command | Key | What to check afterwards |
| --- | --- | --- | --- |
| 1 | `factory approve task TASK-0002` | human | The four states above the prompt: frame and requirement and tests as for `TASK-0001`, the task state another one. `approval APR-… written`. |
| 2 | `factory run TASK-0002` | recording | `pending`, `running`, then **no** `collecting`: `blocker BLK-… written: turn_limit` and the sentence of the blocker, `The run ended at its turn limit of 1 turns.` Exit code 1. `Next: factory decide BLK-… retry --note "<why>"`. |
| 3 | `factory inbox` | – | A row `blocker  TASK-0002  RUN…` with `turn_limit: The run ended at its turn limit of 1 turns.` |
| 4 | `factory status` | – | The row of the run: outcome `failed`, no pull request, no head, no evidence, blocker `BLK… turn_limit (open)`. |

Exit code 1 is the right end of step 2: the run is blocked, and the command says so. "Correctly recorded" means, and each can be looked at:

- on `factory-records` there are, for this run, a work order, a run record with `outcome: failed` and `reason.code: turn_limit`, and a blocker with `reason.code: turn_limit` that names the task and the run in `affects` (`git show factory-records:blockers/<BLK-…>.yaml`, `git show factory-records:runs/<RUN-…>.yaml`);
- all three are signed with the recording key, which every command that reads the branch checks; a record that is not would stop `factory inbox` with a refusal;
- there is no task branch and no pull request of this run on GitHub, and `main` did not move;
- a second `factory run TASK-0002` starts nothing: it answers that the run exists already and needs a decision.

If the agent finishes within one turn and the run ends with evidence, the turn limit did not do what the task is for. Then this execution shows no blocker; record what happened, and do not make it fit.

Whether you decide the blocker afterwards is yours. `factory decide <BLK-…> abandon --note "…"` closes it and empties the inbox; the task then starts again only after a new approval. Leaving it open keeps it visible in `inbox` and in `chain`. For criterion 2 the blocker is recorded either way.

## 4. The chain (criterion 3)

In `C:\work\skeleton\trusscalc`, after 3.4:

cmd:

```bat
factory chain REQ-0001
factory chain REQ-0001 --json > chain-REQ-0001.json
```

PowerShell (5.1 writes `>` in UTF-16):

```powershell
factory chain REQ-0001
factory chain REQ-0001 --json | Out-File -Encoding ascii chain-REQ-0001.json
```

It reads the local clone only: pull `main` and fetch the records branch first (`git pull --ff-only origin main`, `git fetch origin factory-records:factory-records`).

The output must show, as one tree under the first line `project: C:\work\skeleton\trusscalc (the working directory)`:

| Line | Must show |
| --- | --- |
| `requirement REQ-0001  state sha256:…  at <commit>` | the state of the requirement at the head of `main` |
| `task TASK-0001  verified  state sha256:…` | the status derived from the records, and the state of the task |
| `acceptance tests  state sha256:…`, and under it each test file and support file | the state of the tests; it is the same value as `test state` in the evidence line |
| `approval of the states APR-…  current  frame … requirement … task … tests …` | the approval of 3.3, with the four states it covers; `current` because the files did not change |
| `work order WO-…  base <commit>  from APR-…` | the commit of `main` the run started from, and the approval it started from |
| `run RUN-…  completed  commit <head>  merged` | the outcome, the commit the core wrote to the task branch, and that it is merged |
| `evidence EV-…  passed  test state sha256:…  commit <head>` | the result of the verification, for exactly that commit and exactly the approved tests |
| `approval of the change APR-…  commit <head>  evidence EV-…` | your approval, for that commit and that evidence |
| `merge commit <commit> on the default branch` | the commit of `factory merge` |
| `task TASK-0002  approved  state sha256:…`, its tests, its approval | the second task; `approved`, because nothing of it is implemented |
| under it `work order WO-…`, `run RUN-…  failed`, `blocker BLK-…  turn_limit  open` (or the decision, if you decided) | the run of 3.4 and its blocker; no evidence, no approval of a change, no merge commit |

The chain of criterion 3, "from the requirement through the test to the evidence", is the first, third and seventh line of the table, joined by the others: the requirement and its state, the acceptance tests and their state, and the evidence that names the same test state and the commit that was merged. If a run of `TASK-0001` failed before the one that was merged (3.3), it stands in the tree as well, with its blocker and your decision.

The JSON form holds the same with every identifier and state in full; `chain-REQ-0001.json` is what to keep with the verification record. Its `data.project` names the folder and `working directory`.

### 4.1 QR-001 is open: the check by hand

QR-001 asks that build and verification of a state with evidence can be repeated from a fresh clone with one command and with the same verdict. No command of `factory` on `main` does that, and stage A leaves it open (section 0). What can be done by hand, for the state the chain shows as merged:

cmd:

```bat
cd /d C:\work\skeleton
git clone https://github.com/Mazen-Khamis/trusscalc.git trusscalc-check
cd trusscalc-check
python -m pip install .
python -m pytest tests/acceptance
```

PowerShell:

```powershell
cd C:\work\skeleton
git clone https://github.com/Mazen-Khamis/trusscalc.git trusscalc-check
cd trusscalc-check
python -m pip install .
python -m pytest tests/acceptance
```

It runs in the environment of section 1, which has `pytest`. Expected: `main` of the clone is at the merge commit of the chain (`git rev-parse HEAD`), and every acceptance test passes, the verdict of the evidence. This is three commands and a check by eye, in an environment of your machine and not in the one of `verify-trusted`; it shows that the merged state can be rebuilt and tested, and it does not meet QR-001.

## 5. What to write into `verification.md` afterwards (VR-014)

Only you write that file. The facts to record, so that the record can be checked later without this window:

**The setting**

- the date, and that the run followed this document, in which draft;
- the commit of `main` of the factory the fresh clone was at (`git -C C:\work\skeleton\factory rev-parse HEAD`), and that the environment was made new (Python version, `pip install -e ".[dev]"`);
- that `factory doctor` gave nine of nine for each project, or which line did not and what repaired it;
- the head of `main` of each project before the first step and after the last.

**Criterion 1, the test adapter, per pass**

- the number of the pass, and whether it started from a fresh clone of the factory (the first pass does, and one later pass from a second fresh clone) or from the clone of the pass before;
- how the pass was started: `factory approve task` (the first) or `factory approve task --again` (every later one);
- the four states the approval names, and that they are the same in every pass: the initial state in the reading of stage A;
- the identifiers: approval of the states, work order and run, pull request, evidence with its result, approval of the change, merge commit; and the line of `factory merge` that says the tree of `main` is the tree of the implementation commit;
- that every pass gave the same decisions and the same kinds of records, or what differed;
- that the code merged by earlier passes was not reset, and that resetting a project is open for stage B.

**Criterion 2, Claude Code**

- step 0: that the shipped files were current before the owner change, by which line of `factory doctor`, and, if they were replaced, the output of `factory shipped` and the signed commit of the exception;
- the owner change: branch, pull request (on 29 Nov 2026: pull request 2 of `trusscalc`), the commit it was merged as, that both checks passed and that `factory merge owner` merged it; and the state of ADR-0009 on the day;
- for the execution that reached the merge: task, run, access (`CRED-trusscalc-1`), the model the run reported, pull request, evidence, approval of the change, merge commit; that you read the diff before the approval; the use `factory use` shows for it;
- every run of `TASK-0001` that did not reach the merge, with its blocker and your decision, if there was one;
- for the execution that ended in a blocker: task, run, the run record's outcome and reason, the blocker with its code `turn_limit` and its text, the exit code of `factory run`, that no task branch and no pull request exist for it, and whether and how you decided it;
- that the order was: owner change, `TASK-0001`, `TASK-0002`, chain.

**Criterion 3, the chain**

- the command, the commit of `main` of `trusscalc` it ran at, and where its output is kept (the file of the JSON form, or the text);
- that the tree shows the requirement, the acceptance tests and the evidence, each with its state, joined as section 4 says; and that the test state of the evidence is the state of the acceptance tests.

**QR-001**

- that it stays open for stage A: no command verifies a recorded state again;
- if you did the check of 4.1: the commit of the clone, the three commands, and the result of `python -m pytest tests/acceptance`, as a manual check that does not meet the requirement.

**The rest**

- the requirements the record is for: QR-003 in the reading of section 0, and FR-120, and IR-020, FR-060, FR-146 as far as the steps used them;
- every step that did not work as written here, with what was done instead;
- every use of a script of `tools/owner`: the steps have none, so each is a finding (G4 among them);
- the findings, and for each whether it is fixed, accepted or open.

## Open

- Resetting a project to an initial state, for stage B (QR-003).
- QR-001: one command that builds a recorded state and verifies it again.
- Whether ADR-0009 is accepted, now that the owner change ran on `trusscalc`.
- Nothing links to this document except integration-setup.md, section 0.2.
