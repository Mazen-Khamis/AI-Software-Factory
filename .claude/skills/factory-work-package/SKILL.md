---
name: "factory-work-package"
description: "Use for every coding task in the AI Software Factory repository: branch, tests, checks, AI use log, report and stop rules, so nightly prompts stay short."
---

# Factory work package

The standing rules for any task in this repository. A task prompt only has to say WHAT to build; this skill says HOW. AGENTS.md always wins if the two differ.

## Before you start
- Confirm you are in the agent's own clone, never the owner's clone. If not, stop and report.
- `FACTORY_HUMAN_KEY` stays empty. Never use the owner's configuration, keys or `gh` login.
- The agent's own `gh` sign-in is the machine account of ADR-0015 (rule 11 of AGENTS.md); never run `gh auth token`, never print or copy the credential, never use it against a project repository.
- Fetch with `git -c credential.helper= fetch origin main`. One session per clone.
- Read the requirement or change request the task names. If the task needs something no requirement or proposed change request covers, build nothing for it and report it.
- The human may be asleep: do not wait for answers. Decide, and record each decision in the report.

## While you work
- New branch from `origin/main` (or the base the task names), named `wp/<short-topic>`.
- Follow the readable-code skill. Small steps, each one green.
- Every behaviour change gets a test under `tests/unit/` that names its requirement or change request.
- Never sign with the human key, never create approval or verification evidence, never edit `approvals.md` or `verification.md`, never accept a decision record.
- Never edit an accepted ADR. Where one would have to change, propose the change: a new ADR with status "proposed", or the needed wording in the report.
- Code that writes or replaces files is tested for Windows behaviour: a test simulates the `PermissionError` Windows raises for a file another program holds.
- No secrets in files, commits, prompts or logs. No personal names in repository content.
- Nothing new is installed on the owner's machine. Run things only in your own container.

## Checks before the commit (all must pass)
1. Whole unit suite in your own container built from `.devcontainer/Dockerfile`. Start it with `docker run --init` so PID 1 reaps orphaned Git processes.
2. `actionlint` on the workflows.
3. `tools/check_protected_files.py origin/main HEAD`.
4. `tools/make_gate_script.py --check` and `tools/check_packages.py`.
5. Read your own diff top to bottom (the delete pass of readable-code).

## Finish
- One file `docs/ai-use-log/<yyyy-mm-dd>-<branch slug>.md` with the five fields of rule 7 of AGENTS.md (tool and model as actually used). Never a row in `docs/ai-use-log.md`, the frozen archive. `python tools/ai_use_log.py` prints the whole log and names a file that lacks a field.
- Commit with a clear message. Push your branch `wp/<topic>` with the agent's own credential (`git push -u origin wp/<topic>`) and open a draft pull request (`gh pr create --draft --base main`); its description is the report. Never push `main`, `factory-records`, an `owner/*` branch or a workflow file: for a package that changes a file under `.github/workflows/`, and when a push is refused, write the bundle to `C:\factory-handover` instead. Never approve the pull request, never mark it ready, never merge it, also not after the owner approved it (rule 5 of AGENTS.md). The owner marks it ready and merges.
- Write `report.md` under `docs/05-evaluation/reports/<yyyy-mm-dd>-<topic>/` (or the path the task names); there is no index of the reports to edit. The same text is the pull request description. Keep it short:
  1. What the human should read first (at most 5 points)
  2. What was built, with how to run it (one command if possible)
  3. Decisions you took
  4. What is uncertain or not done
  5. Checks with their real output (counts, exit codes)
  6. Diff size; if over about 400 changed lines, why
- At the end print the branch name and the link of the draft pull request, or the path of the bundle.

## Stop rules
- If a check fails and you cannot fix it within the task's scope, stop, commit what is green on the branch, and say so in the report.
- If the work would need a change to an accepted decision record or an approved requirement, do not make it; describe the needed change in the report.
- Stop before usage limits make the work half-done: a smaller finished package beats a large broken one.