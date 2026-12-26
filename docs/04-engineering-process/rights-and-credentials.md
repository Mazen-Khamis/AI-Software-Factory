# Rights and Credentials

Status: Draft 2, 28 Nov 2026, written by the coding agent with work packages 10 and 11 and not yet reviewed by the human. Draft 2 adds the agent job to sections 1, 2 and 5 and the register of accesses, section 6, with empty rows. On 5 Dec 2026 the key of the assistant was added to sections 1 and 5 and got section 1.1; it is proposed with RC-009 and the draft [ADR-0012](../03-architecture/adr/ADR-0012-assistant-access.md), and neither is in force. The document that SR-007 asks to inspect: who acts for the factory, with which credential, and what that credential permits. It restates [github-and-ci.md](../03-architecture/spec/github-and-ci.md), section 1, the [model provider specification](../03-architecture/spec/model-provider.md), sections 2 and 3, [ADR-0005](../03-architecture/adr/ADR-0005-approvals-and-merge.md) and [ADR-0007](../03-architecture/adr/ADR-0007-coding-agents-and-access.md) in one place and adds nothing to them. Where this document and a decision record differ, the decision record holds and this document is wrong.

The test `tests/security/test_rights.py` reads the tables of section 2 and compares them with the workflows the factory ships. It fails if a workflow gains a permission, a secret or a checkout that is not written here.

## 1. Credentials

| Credential | What it is | Where it is kept | Who can use it | What it permits |
| --- | --- | --- | --- | --- |
| Human key | SSH key of the human, role `role-human` | only on the owner's own machine, with a passphrase; never in a codespace, a secret of the platform or a job | the human, by typing the passphrase | sign an approval of states, an approval or a rejection of a change, a decision on a blocker, and the commit that adds or changes the frame |
| Session key (RC-005, ADR-0013) | SSH key of one session, role `role-session`, made by `factory session open` and named in a grant the human key signs | a file without passphrase in the state folder of the factory in the home folder of the human (`<state folder>/session/key`), from `session open` to `session close` or at most four hours; never in a repository, a record, a log or an output; the records hold its public half | the human at the command line, and every program of that Windows user while the file exists | sign the approval of a change with passed evidence for exactly the head of an open pull request, at most ten times, for the tasks the signed policy allows, and the end record of its own session; nothing else: a commit of another kind signed by it makes the records invalid |
| Recording key | SSH key of the factory, role `role-factory` | on the human's machine; in a codespace as a Codespaces secret of the human (section 4); never in a job | the core | sign work orders, run records, evidence records, blockers and the commit of a task branch |
| Login of `gh` | the human's login to GitHub | the credential store of `gh` on the machine where the core runs | the core, and every process of that user | read and write the repository, open and merge pull requests, read the settings; the protection rule of the default branch holds for it as for everyone |
| `GITHUB_TOKEN` of a job | token of one run of a workflow | made by GitHub for the job, gone when it ends | the steps of that job | what the table of section 2 says for the job, and nothing else |
| `CLAUDE_CODE_OAUTH_TOKEN` | credential of the coding agent at its provider: a token of the human's subscription, made with `claude setup-token` for one project repository and for nothing else | secret of the project repository, and nowhere else | the step `Run the agent` of `factory-agent.yml`, and the code the agent runs in that step (ADR-0007) | call the model, anywhere, until it is revoked; it permits nothing in the repository |
| `FACTORY_ASSISTANT_API_KEY` (proposed with RC-009 and the draft ADR-0012; not in force) | API key of the assistant of the command center at its model provider, made by the human in the console of the provider, in a workspace that holds this key only and has a spending limit | an environment variable of the human's user on the machine where `factory serve` runs; from there the memory of the server process and its requests to the provider; never a file of a repository, the configuration of the factory, a secret of the platform, a job, the browser, a log or a record | the human, who makes it and sets the variable; the local server of `factory serve`, which reads it when it starts; and every program of that user, because a variable of a user is readable by all of them | call the model at the provider, at the cost of the human, up to the spending limit and until it is revoked; it permits nothing in a repository, on GitHub or in the records. The factory uses it only to answer a question in the tab `Ask` |

The identifier of an access, `CRED-<project>-<n>`, is not a credential and not secret. It is kept in the repository variable `FACTORY_CREDENTIAL_ID`, read by the core when it writes a work order, and listed in the register of section 6.

No credential is written into a file of a repository, a commit, a record or a log (AGENTS.md, rule 4). The scripts of the human take a key as a path on the command line and never read its content; `ssh-keygen`, started by Git, reads it.

### 1.1 The key of the assistant (proposed)

Proposed with RC-009 and the draft ADR-0012; it holds only once the human has approved and accepted them.

- **Who holds it.** The human, and nobody else. No coding agent, no job and no codespace gets it; it is not the access of a coding agent and is never a secret of a repository. The variable `ANTHROPIC_API_KEY` is never used for it: the coding agent on the same machine reads that variable and would then bill the API.
- **Where it lives.** At the provider, and in the variable `FACTORY_ASSISTANT_API_KEY` of the terminal or the user that starts `factory serve`. The server reads it once when it starts and keeps it in memory. It is sent to the provider with each question and to nobody else: not to the browser, not into a log, a file, a record or a report, and a message of the provider is scrubbed of it before it is shown.
- **What it can do.** Call the model and spend the human's money up to the limit the human set at the provider. That limit is the only hard stop; the factory cannot set or read it, and limits only what it can: the size of a question, ten questions per minute, five rounds of tools. The key opens nothing of the factory: with it nobody can approve, sign, write a record, merge or reach GitHub.
- **Which projects it is used for.** Only a project whose frame says `open`, or one the human named under `assistant_projects` in the configuration file of the user (`.factory/config.toml` in the home folder; identifiers only, nothing secret). For any other project the server refuses the question and sends nothing. Naming a project there is the human's decision that what the command center shows of it may go to the provider; removing the name and starting the server again takes it back. No coding agent writes that file.
- **How to revoke it.** (1) In the console of the provider, delete the key; this holds at once and needs nothing of the factory. (2) Remove the variable (in PowerShell `Remove-Item Env:FACTORY_ASSISTANT_API_KEY`, and from the variables of the user if it was set there) and start `factory serve` again: the tab `Ask` then says "Not configured" and everything else works as before. (3) If the key may have leaked, read the usage of its workspace in the console. A new key is made as the first one was. Revoking it touches no coding agent and no run.
- **The register.** The key is an access to a model provider, so it belongs in the register of section 6; the human adds the row.

These steps were written from the draft ADR-0012 and the provider's documentation and have not been tried: the assistant was never run with a real key.

## 2. What each job may do

The permissions are those of the `GITHUB_TOKEN`. "Checks out" names what the job reads from the repository.

| Workflow | Job | Permissions | Secrets | Checks out | Runs code of the task branch |
| --- | --- | --- | --- | --- | --- |
| `verify-trusted.yml` | `verify-trusted` | `contents: read` | none | the default branch at the commit of the run; the head of the pull request; for an owner branch only, the records branch, read and never run (ADR-0022, decision 1) | yes |
| `verify-trusted.yml` | `attest` | `contents: read`, `id-token: write`, `attestations: write` | none | nothing | no |
| `approval-gate.yml` | `approval-gate` | `contents: read`, `actions: read`, `attestations: read` | none | the default branch; the records branch; for an owner branch only, the head of the pull request, read and never run | no |
| `factory-agent.yml` | `agent` | `contents: read`, `actions: read` | `CLAUDE_CODE_OAUTH_TOKEN`, in the step `Run the agent` only | the default branch at the commit of the run; the records branch; the commit the work order starts from (its base commit, or the head of the task branch a correction attempt continues) | no |
| `factory-draft.yml` | `draft` | `contents: read`, `actions: read` | `CLAUDE_CODE_OAUTH_TOKEN`, in the step `Run the agent` only | the default branch at the commit of the run; the draft branch at the commit the core named, read and never run | no |
| `public-view.yml` | `export` | `contents: read` | none | the default branch; the records branch; both as data, read and never run | no |
| `public-view.yml` | `deploy` | `pages: write`, `id-token: write` | none | nothing | no |

What follows from the table:

- The only job that runs code written by the agent is `verify-trusted`. Its token can read the repository and nothing else: it cannot write to a branch, cannot sign an attestation, cannot reach a secret. It holds neither key.
- The job that signs the result file, `attest`, checks out nothing and runs no command of the repository. It and `deploy` of the public view are the only jobs with `id-token: write`.
- `export` and `deploy` (the public view, FR-194, RC-018; added on 24 Dec 2026 by package C.1e-2, not reviewed) publish the export of the command center with GitHub Pages. `export` installs the factory from one full commit of its public repository, named in the workflow, with its dependencies pinned by hash; it reads the default branch and the records branch as data and runs nothing of the project; the export refuses a project that is not open, and then nothing is uploaded. Its token can only read. `deploy` checks out nothing and runs no command: it hands the uploaded page to Pages, which is what `pages: write` and `id-token: write` are for. Neither job holds a secret or a key path (SR-055).
- `approval-gate` reads; it runs the gate script of the default branch, never anything of the task branch. Proposed with the build of ADR-0009 and not reviewed: for a branch named `owner/…` it fetches the commits of the pull request, so that the gate script can check the signatures of the human and what the change touches. Nothing of that checkout is run or installed. A task branch is still never checked out by this job.
- `draft` (RC-013, ADR-0016, option A; added on 11 Dec 2026, not reviewed) runs the drafting agent as `agent` runs the coding agent, with the same token and the same permissions. It checks out the default branch at the commit of the run and the draft branch `draft/TASK-…` at the commit the core named, and refuses the run unless that commit descends from the first, every commit between them is signed with the recording key, and the difference lies in the intent folder only; nothing of the draft branch is run or installed. Its secret is in the environment of one step, reached only in the first attempt of the run and only after that check. The agent in it has file tools only, no Git folder and no records branch; its patch is cut to the files of the phase before it is uploaded. It never reads a task branch, a diff, a trace or a run.
- `agent` holds its secret in the environment of one step. That step is reached only in the first attempt of the authoritative run, and only if the access identifier of the repository is the one of the work order. The agent in it has file tools only: it reads and writes files of the checked-out base commit and runs no command, so the job runs no code of a task branch. Its token can read the repository and the runs, and nothing else; it has no `id-token`. The runner has network access, which the agent needs to reach its provider; code that reached execution in that step could read the secret and reach the network, a risk that ADR-0007 accepts.
- No job holds the human key or the recording key. A job therefore cannot write a record, and no record a job could forge would carry a signature that counts.

## 3. What code written by the agent can reach

| Protected content | Why the agent's code cannot change it |
| --- | --- |
| The default branch | The protection rule requires a pull request with `verify-trusted` and `approval-gate`, for administrators too. The token of the job that runs the code can only read. |
| Approvals, rejections, decisions | They count only if signed with the human key, which exists only on the human's machine behind a passphrase (ADR-0005). An approval of a change may be signed by a session key the human granted (RC-005): it counts only within the grant and the signed policy, and the agent runs under another Windows user, which cannot read the key file. |
| Evidence | It counts only with an attestation of `verify-trusted` on the default branch, verified again by `approval-gate`; a record signed with a stolen recording key does not pass (record formats, rule for a merge). |
| The records branch | It is written only with a signature of a key on the list of signers of the default branch, and only grows (ADR-0006). |
| The acceptance tests | `verify-trusted` takes them from the default branch and copies them over those of the task branch. |
| The workflows, the gate script, the list of signers, the frame | They are on the default branch and change only as the default branch changes. The core compares the shipped files with its own version before work and before a merge. |

Remaining risks are those of ADR-0001: the code under test runs in the job that writes the result file, and can influence what that file says about the tests.

## 4. The recording key in a codespace

The core can run in a codespace for every command that does not approve or decide (github-and-ci.md, section 1.1). It then needs the recording key there, and only that key:

1. On GitHub, in the settings of your account: **Codespaces → Secrets → New secret**. Name it `FACTORY_RECORDING_KEY_CONTENT`, paste the private part of the recording key as its value, and limit it to the repository of the factory under **Repository access**.
2. In the codespace, write the secret into a file that only you can read, and use the path of that file as the recording key:

   bash:

   ```bash
   install -m 600 /dev/null ~/.ssh/factory_recorder
   printf '%s\n' "$FACTORY_RECORDING_KEY_CONTENT" > ~/.ssh/factory_recorder
   ssh-keygen -y -f ~/.ssh/factory_recorder > ~/.ssh/factory_recorder.pub
   ```

3. Check that the public key is the one on the list of signers of the project: `cat ~/.ssh/factory_recorder.pub`.

The human key is never supplied to a codespace, in no form. A recording key that leaks from a codespace can write false work orders, run records and blockers, but no approval and no evidence that passes `approval-gate`. It is retired as github-and-ci.md, section 8.4, describes: its line in the list of signers gets `valid-before`, and a new recording key is added.

These steps were written from GitHub's documentation of Codespaces secrets and have not been tried.

## 5. The inspection

Inspected for SR-007, each time a workflow or this document changes:

1. Section 2 equals the shipped workflows: permissions, secrets, checkouts. Automated in `tests/security/test_rights.py`.
2. The job that runs the agent's code has no permission but `contents: read` and no secret. Automated in the same test.
3. No file under `src/` or `tools/` holds a path to a human key, and nothing starts or asks a key agent. Automated in the same test.
4. On GitHub, the settings of section 7 of the specification hold for the project. The core reads them before work and before a merge (`factory.project_setup.check_project`); the event policy is read through the API and compared with the table of section 7.3 like the other settings.
5. The human's machine: the human key has a passphrase, and no key agent holds it. Not automated; the human confirms it.
6. The secret of the agent job is named in one step of one workflow, and that step comes after the check of the access identifier. Automated in the same test.
7. The register of section 6 holds a row for every access that was ever made, and no secret. That it holds no secret is automated in the same test; that it is complete is confirmed by the human.
8. Proposed with RC-009: the key of the assistant is in no answer of the server, in no line it prints and in no file of the state folder, and only its own variable configures it; a project that is neither open nor listed is refused and reaches no model. Automated in `tests/unit/test_assistant.py` (SR-046). Which projects are listed in the configuration file is not automated; the human confirms it. That its workspace at the provider has a spending limit and holds no other key is not automated; the human confirms it.

## 6. Register of accesses

Every access to a model provider that the factory uses, as the [model provider specification](../03-architecture/spec/model-provider.md), section 2, asks. The human fills it; a coding agent may add the empty columns and nothing else. It holds identifiers and dates, never a token or a part of one.

| Identifier | Project repository | Provider | Made on | Paid usage beyond the subscription confirmed off (date) | Revoked on | Reason | Revocation tried (MP-07) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| CRED-e1-1 | factory-e1-sandbox | anthropic | E1 | – | 28 Nov 2026 | end of experiment E1 (plan of stage A, decision 3) | not tried |
| CRED-e1-2 | factory-e1-private | openai | E1 | – | 28 Nov 2026 | end of experiment E1; best available way, not verified | not tried |
| CRED-agent-1 | Mazen-Khamis/factory-stage-a-agent | anthropic | 28 Nov 2026 | 28 Nov 2026 (Nutzungsguthaben off) | 29 Nov 2026 | MP-07 | yes: RUN-20261129T082811Z-bba8f9 failed with "OAuth token revoked" |
| CRED-agent-2 | Mazen-Khamis/factory-stage-a-agent | anthropic | 29 Nov 2026 | 28 Nov 2026 (Nutzungsguthaben off) | | | |
| CRED-trusscalc-1 | Mazen-Khamis/trusscalc | anthropic | 29 Nov 2026 | 28 Nov 2026 (Nutzungsguthaben off) | | | |

Terms of use: the human records here the date and the result of their check of Anthropic's terms for unattended use of a subscription token through the factory, before the release of stage A (model provider, section 9). Not recorded yet.
