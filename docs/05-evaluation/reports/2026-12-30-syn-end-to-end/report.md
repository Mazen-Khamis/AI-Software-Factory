# SYNAPT, end-to-end check: from a question to an approved plan, 30 Dec 2026

Package 11 of the SYNAPT run. A report only: no product code was changed. Checked at commit `7163003`, the head of the page chain.

## Read this first

1. **The page works with the answers of the real core.** The whole way was walked on the real local server and core: question, prepared project, command, project in the workspace, intent, questions, plan draft, approved plan. GitHub, the model and the drafting agent were replaced by programs of this check. Nothing here shows how the real ones behave.
2. **The first plan of a new project cannot be approved in the command center** (fault 1). The plan has no cost estimate yet, and the budget rule of the session refuses that. The printed terminal command works, with the human key.
3. **After you create a project, `factory serve --session` does not start until its policy is signed and merged** (fault 2). This also stops the sessions of your other projects. Nothing in the answer of `project create` names this step.
4. **Do the policy before the first intent.** In the other order the draft is refused, and the printed commands lead in a circle (fault 3).
5. **Put `recording_key` into `config.toml`.** The variable `FACTORY_RECORDING_KEY` alone, which `tools/owner/factory-env.bat` sets, is not enough for the page, although Settings says "ok" (fault 5).

## What was real and what was replaced

| Part | On the mock | On the real server |
| --- | --- | --- |
| Page and browser | real, Chromium with Playwright | the same |
| Server and core | the mock server with fixtures | real: `factory serve`, `factory serve --session`, the terminal commands, the guard of the checkout |
| Keys | none | real Ed25519 test keys without a passphrase, made for this check |
| Git | none | real Git over HTTPS, to a bare repository in the container that answered as `github.com` |
| GitHub API (repository, rules, pull requests, workflow runs) | fixtures | **replaced** by the test class `WorkingGitHub`; no workflow ran |
| Drafting agent | fixtures | **replaced** by `FakeDraftPlatform` with two fixed questions and a fixed plan |
| Model of the managers | fixtures | **replaced** by a local HTTPS server with fixed answers. The client and the tool calls of the core were real |

The container had no network. The names, token counts and costs under the answers in the pictures come from the replaced model.

The way was walked twice on the real server. In the first walk the intent came before the policy: this found fault 3. In the second walk the policy came first, and the way went through without the circle. Pictures 10 and 11 are from the first walk, the other real-server pictures from the second.

## The steps

| Step | On the mock | On the real server, GitHub and model replaced | Picture | Result there |
| --- | --- | --- | --- | --- |
| 1. Open the empty workspace | not possible: the mock always has projects | "No data" with a reason in each place | [05](screenshots/05-real-empty-workspace-dark.png) | works |
| 2. Ask the General Manager for a project | works, a fixed answer | asks back, then prepares `project-create` | [01 mock](screenshots/01-mock-general-manager-dark.png), [06](screenshots/06-real-general-manager-dark.png) | works; fault 9 |
| 3. Open the prepared action, confirm the dialog | works | the form is filled; the core refuses as planned and gives the command | [02 mock](screenshots/02-mock-command-dark.png), [07](screenshots/07-real-command-dark.png) | works; fault 8 |
| 4. Run the command exactly as printed | not possible | five questions answered with `y`, exit 0, "SETUP INCOMPLETE": the protection of `main` waits for a first pull request | none, terminal | works with a limit |
| 5. The project appears | not possible: the mock creates nothing | in the open page, without a reload | [08](screenshots/08-real-project-appears-dark.png) | works; fault 10 |
| 6. `factory serve --session` on the new project | not possible | refused, `policy_invalid`; the server does not start | none, terminal | **breaks**; fault 2 |
| 7. Sign and merge the policy, `factory init` again | not possible | "Result: READY"; then the session opens | none, terminal | works |
| 8. Describe a task to the Operations Manager, confirm the intent | works; the answer names another task than the dialog, because the fixture is fixed | the draft branch is written, with two questions | [03 mock](screenshots/03-mock-intent-dark.png), [09](screenshots/09-real-operations-manager-dark.png) | works with a limit; faults 4, 5 |
| 9. The page while the questions wait | the mock shows other work | "Nothing waits for you", status OK | [10](screenshots/10-real-nothing-waits-dark.png) | **breaks**; fault 4 |
| 10. Answer after `main` moved | not possible | refused, `base_moved`; the printed way out is a circle | [11](screenshots/11-real-base-moved-dark.png) | **breaks**; fault 3 |
| 11. Answer, policy merged before | the form is shown | the draft is a plan with two tasks | [04 mock](screenshots/04-mock-plan-draft-light.png), [12](screenshots/12-real-plan-draft-dark.png) | works |
| 12. Approve the plan in the page, session open | not tried | refused, `outside_policy` | [13](screenshots/13-real-plan-refused-dark.png) | **breaks**; fault 1 |
| 13. Approve the plan with the printed command | not possible | approved and merged; the page shows "Plan to run" | [14](screenshots/14-real-project-dark.png), [15](screenshots/15-real-workspace-light.png) | works; faults 6, 7 |
| 14. All 16 screens after that, dark and light | not part of this check | no page error, no refusal by the CSP | [16](screenshots/16-real-network-light.png) | works |

`factory plan run` was not started: it needs the real workflows.

### What each picture shows

Pictures 01 to 04 are the mock (the foot says "Source · mock" where it is visible). Pictures 05 to 16 are the real server with GitHub, drafting agent and model replaced. The pictures have 96 colours to keep them small, so some hues differ from the page.

- **01**: the fixed conversation with the prepared project `plates`.
- **02**: the form and the command under it.
- **03**: the intent dialog after the job. The answer says TASK-0003; the dialog asked for TASK-0012.
- **04**: the mock draft TASK-0008 with open questions and its content, light.
- **05**: the workspace without a project.
- **06**: the two questions to the General Manager and the prepared project.
- **07**: the form with the command to run.
- **08**: the workspace a few seconds after the command, with `plates`.
- **09**: the Operations Manager with the prepared intent; the six tiles on top show "–".
- **10**: the project page while two questions of the drafter wait: "Nothing waits for you", status OK.
- **11**: the draft page after the refusal `base_moved`, with the command that is not enough.
- **12**: the plan draft: answers, requirements, tasks and tests.
- **13**: the refusal of the plan because of the budget, with the terminal command.
- **14**: the project after the approval. The old refusal still stands there; the tiles still show "–".
- **15**: the workspace after the approval, light: "Plan to run" and the signature with the human key.
- **16**: the engineering network with the real records, light.

### Real answers against the fixtures

The real answers of 20 resources were checked against their schemas; all fit. Only one difference leaves a hole in the page: the answer for a project has no `summary` (fault 6). The browser console showed one line for each planned refusal (status 409) and one for a draft that no longer exists (404).

## The faults, the heaviest first

| No. | What happens | Cause and place | Who should repair it |
| --- | --- | --- | --- |
| 1 | The page offers "Approve the plan", then the session refuses it for a plan without a cost estimate. This is so for the first plan of a new project. | `src/factory/session.py`, `Policy.refusals`: a cost of `None` counts as over the budget. | The rule needs an **owner decision**. The page can say it before the click: package 9 |
| 2 | One project without a signed policy stops `factory serve --session` for all. Tried with two projects: the session of `plates` was opened and closed again because the second had no policy. | `src/factory/cli/commands/center.py`, `_open_sessions`, "All or none". The shipped policy (`src/factory/project_init.py`, `wanted_files`) also approves only `change`, not plans or states. | Core 3: name the step in the answer of `project create`. "All or none" is an owner decision |
| 3 | After `main` moved, the answers are refused. The printed command deletes only the remote branch. The new intent says `draft_exists`, and its next command leads back to `base_moved`. | `src/factory/application/intent.py`, the refusal `base_moved`. Deleting the local branch as well ends the circle. | Core, older than SYNAPT; core 3 should name the right order |
| 4 | "Nothing waits for you" and status OK while a draft waits for answers or for approval. Only Drafts and one card of the Inbox show it. | `src/factory/application/overview.py`, `waits`: it does not read drafts. The page repeats the answer. | Core 4, then pages 6 and 9 |
| 5 | With the recording key only in `FACTORY_RECORDING_KEY`, the page refuses the intent (`key_not_configured`) and says to set that same variable. Settings and `factory doctor` say "ok". | `src/factory/center/adapters.py` takes the variable away from the jobs; `src/factory/center/settings.py`, `environment()`, still gives it to the check. | Core 4 |
| 6 | The six tiles of the project page always show "–", also after an approval. | `Project.tsx` reads `summary`; `src/factory/center/resources.py`, `project()`, does not send it. The fixtures have it, so the tests do not see this. | Package 6 with the core |
| 7 | The old refusal and its command stay on the page after the plan was approved in the terminal. | `src/factory/center/live_rows.py`, `refusal`: found by the task, not by the state. | Package 9 |
| 8 | "Why not here: config.toml does not list project-create in session_actions" sounds as if an entry there would help. By the code, the next check would refuse it too. The mock shows another, better reason. | `src/factory/application/project_create.py`, `_refuse_the_page`. | Core 3, with RC-026 |
| 9 | The answered question sometimes stands a second time as "reads and answers", for about one second. Seen in 2 of about 6 questions. | `Conversation.tsx`: the waiting question is not compared with the turns already there. | Package 7 |
| 10 | "Cost today … 2 runs" although no run exists. The number counts answers of managers. | `Workspace.tsx`, `underOf`. | Package 6 |
| 11 | Settings shows a "Next" step beside the folder for projects, although the row is OK. | `src/factory/center/settings.py`, `_projects_folder`. | Core 4 |
| 12 | In a window of 1440 x 900 a part of the command lies below the edge of the dialog. | The dialog of package 8; the same command is whole on the page after closing it. | Package 8 |

## What cannot be shown without the real GitHub and a real model

- If a real model asks the right questions and prepares the right action; its time and its cost.
- If the drafting agent writes a good plan. The plan here was fixed.
- The login of `gh`, its rights, and creating a real repository.
- The rules of a real repository, above all of a private one, where the plan of the account decides what is possible.
- The real workflows, their time, and the first pull request that makes the checks known.
- The gate and `factory plan run`.
- The question for the passphrase: the test keys had none.
- Windows and PowerShell. Everything here ran in bash on Linux.

## What to try first

For the owner, in PowerShell. **These commands were tried in bash with replaced parts, not on Windows and not with the real GitHub.** Names in `<...>` are yours. Choose a small project without confidential data; `open` makes a public repository. The factory checkout must be on `main` without changes.

1. **Settings.** No key is read. Open the file with `notepad "$env:USERPROFILE\.factory\config.toml"` and add these lines at the top, before any `[table]`, with your own paths:

   ```toml
   projects_folder = 'C:\<folder for projects>'
   human_key = 'C:\Users\<you>\.ssh\factory_human'
   recording_key = 'C:\Users\<you>\.ssh\factory_recorder'
   ```

   The folder must exist. A plan also needs a table `[roles.reviewer]` with `model`, `provider` and `credential`.
2. **Start.** Needs an API key of the provider for the managers, with a spending limit. Type it only in this window, never in a file. Use this window only for the server:

   ```powershell
   $env:FACTORY_ASSISTANT_API_KEY = "<key>"
   gh auth status
   factory serve
   ```

   Then look at the page Settings.
3. **Ask.** General Manager: "Create a new project named plates, open. It checks steel plates under a load on their surface." Open the prepared action, read the values, confirm, copy the command.
4. **Create.** Needs your own `gh` login and the human key with its passphrase. In a second window, the command as the page shows it, for example:

   ```powershell
   factory project create plates --confidentiality open --description="Checks steel plates under a load on their surface."
   ```

   "SETUP INCOMPLETE" is right at this point.
5. **Policy, before any intent.** Needs the human key and your `gh` login.

   ```powershell
   cd "C:\<folder for projects>\plates"
   git switch -c owner/policy
   notepad .factory\policy.yaml
   ```

   Set `approves: [change, states, plan, decision, plan-control]` and add `plans: all`, `projects: all` and `budget_per_plan_usd: 5.0` under `session:`. This gives a session more rights than the shipped policy: choose only what you want. Keep the line ends LF (Notepad shows "Unix (LF)" at the foot): the signature covers the bytes of the file. Then:

   ```powershell
   ssh-keygen -Y sign -f "$env:USERPROFILE\.ssh\factory_human" -n factory-policy .factory/policy.yaml
   git add .factory/policy.yaml .factory/policy.yaml.sig
   git commit -S -m "The policy of plates, signed"
   git push origin owner/policy
   git switch main
   gh pr create --head owner/policy --base main --title "The policy of plates" --body "Signed policy"
   gh pr edit owner/policy --add-label factory-recheck
   ```

   Wait until both workflow runs have ended; red is expected. Then:

   ```powershell
   factory init
   factory merge owner owner/policy
   factory doctor
   ```

   `factory init` must say "Result: READY".
6. **Access of the drafting agent.** Needs your Claude subscription and your GitHub login. Make the token with `claude setup-token` and put it straight into the secret `CLAUDE_CODE_OAUTH_TOKEN` of the new repository on GitHub. Then set the identifier, which is not secret, and add the row to the register as `docs/03-architecture/spec/model-provider.md`, section 3, says:

   ```powershell
   gh variable set FACTORY_CREDENTIAL_ID --body "CRED-plates-1"
   ```
7. **Session.** Needs the human key, once per project. Stop the server with Ctrl+C in its window, then run `factory serve --session`. If another project has no signed policy, it refuses; then name only this one: `factory serve --session --project "C:\<folder for projects>\plates"`. Tried here beside a second project without a policy: the session opens.
8. **Intent.** Open the project and tell the Operations Manager what you want. Open the prepared intent and confirm it. It is recorded with the recording key.
9. **Answers.** The project page will say that nothing waits (fault 4). Look at Engineering, Drafts. Answer there or through the Operations Manager, and confirm.
10. **Plan.** Read the draft. Approve the first plan in the terminal, with the human key. The button gives a refusal with the exact command (fault 1):

    ```powershell
    factory approve plan <PLN-...> --from draft/TASK-0001 --draft-head <commit> --project "C:\<folder for projects>\plates"
    ```

    The page then shows "Plan to run". Starting the plan is the next step and was not part of this check.

## How to repeat it

The scripts are not in the repository. They were small and did this:

1. In the container of the work package: a clean clone of this commit on a branch `main`, installed with `pip install -e`; `HOME` and all `FACTORY_*` in a temporary folder; two new test keys; then the network of the container switched off.
2. A module loaded at the start of Python that replaces `factory.verification.GhCli` by `WorkingGitHub` (`tests/helpers`) and the drafting platform by `FakeDraftPlatform` (`tests/helpers/fake_draft.py`), with its state kept in a file between the commands.
3. A local HTTPS server with its own test certificate for `api.anthropic.com` (fixed answers) and `github.com` (`git http-backend` on a bare repository). Do not use Git's `insteadOf` for this: the core then no longer knows the name of the repository.
4. A program with a real terminal that types the printed command and answers `y`.
5. Playwright scripts for each step, which also record console errors, page errors and refused requests. The managers take only a few questions per minute: wait between two walks.
6. For the mock: `factory serve --mock --port 8790` and the same steps.

## Checks

- `python tools/check_protected_files.py origin/main HEAD`: no finding.
- `tests/unit/test_references.py` and `tests/unit/test_ai_use_log.py`: 11 passed.
- The whole Python suite and the tests of the page were not run for this package: it changes no code.
