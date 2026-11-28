# Rights and Credentials

Status: Draft 1, 27 Nov 2026, written by the coding agent with work package 10 and not yet reviewed by the owner. The document that SR-007 asks to inspect: who acts for the factory, with which credential, and what that credential permits. It restates [github-and-ci.md](../03-architecture/spec/github-and-ci.md), section 1, [ADR-0005](../03-architecture/adr/ADR-0005-approvals-and-merge.md) and [ADR-0007](../03-architecture/adr/ADR-0007-coding-agents-and-access.md) in one place and adds nothing to them. Where this document and a decision record differ, the decision record holds and this document is wrong.

The test `tests/security/test_rights.py` reads the tables of section 2 and compares them with the workflows the factory ships. It fails if a workflow gains a permission, a secret or a checkout that is not written here.

## 1. Credentials

| Credential | What it is | Where it is kept | Who can use it | What it permits |
| --- | --- | --- | --- | --- |
| Human key | SSH key of the owner, role `role-human` | only on the owner's own machine, with a passphrase; never in a codespace, a secret of the platform or a job | the owner, by typing the passphrase | sign an approval of states, an approval or a rejection of a change, a decision on a blocker, and the commit that adds or changes the frame |
| Recording key | SSH key of the factory, role `role-factory` | on the owner's machine; in a codespace as a Codespaces secret of the owner (section 4); never in a job | the core | sign work orders, run records, evidence records, blockers and the commit of a task branch |
| Login of `gh` | the owner's login to GitHub | the credential store of `gh` on the machine where the core runs | the core, and every process of that user | read and write the repository, open and merge pull requests, read the settings; the protection rule of the default branch holds for it as for everyone |
| `GITHUB_TOKEN` of a job | token of one run of a workflow | made by GitHub for the job, gone when it ends | the steps of that job | what the table of section 2 says for the job, and nothing else |
| `CLAUDE_CODE_OAUTH_TOKEN` | credential of the coding agent at its provider | secret of the repository | one step of the agent job (work package 11) | call the model; it permits nothing in the repository |

No credential is written into a file of a repository, a commit, a record or a log (AGENTS.md, rule 4). The scripts of the owner take a key as a path on the command line and never read its content; `ssh-keygen`, started by Git, reads it.

## 2. What each job may do

The permissions are those of the `GITHUB_TOKEN`. "Checks out" names what the job reads from the repository.

| Workflow | Job | Permissions | Secrets | Checks out | Runs code of the task branch |
| --- | --- | --- | --- | --- | --- |
| `verify-trusted.yml` | `verify-trusted` | `contents: read` | none | the default branch at the commit of the run; the head of the pull request | yes |
| `verify-trusted.yml` | `attest` | `contents: read`, `id-token: write`, `attestations: write` | none | nothing | no |
| `approval-gate.yml` | `approval-gate` | `contents: read`, `actions: read`, `attestations: read` | none | the default branch; the records branch | no |

The workflow of the agent job, `factory-agent.yml`, is written with work package 11 and gets its row then.

What follows from the table:

- The only job that runs code written by the agent is `verify-trusted`. Its token can read the repository and nothing else: it cannot write to a branch, cannot sign an attestation, cannot reach a secret. It holds neither key.
- The job that signs the result file, `attest`, checks out nothing and runs no command of the repository. It is the only one with `id-token: write`.
- `approval-gate` reads; it runs the gate script of the default branch, never anything of the task branch.
- No job holds the human key or the recording key. A job therefore cannot write a record, and no record a job could forge would carry a signature that counts.

## 3. What code written by the agent can reach

| Protected content | Why the agent's code cannot change it |
| --- | --- |
| The default branch | The protection rule requires a pull request with `verify-trusted` and `approval-gate`, for administrators too. The token of the job that runs the code can only read. |
| Approvals, rejections, decisions | They count only if signed with the human key, which exists only on the owner's machine behind a passphrase (ADR-0005). |
| Evidence | It counts only with an attestation of `verify-trusted` on the default branch, verified again by `approval-gate`; a record signed with a stolen recording key does not pass (record formats, rule for a merge). |
| The records branch | It is written only with a signature of a key on the list of signers of the default branch, and only grows (ADR-0006). |
| The acceptance tests | `verify-trusted` takes them from the default branch and copies them over those of the task branch. |
| The workflows, the gate script, the list of signers, the frame | They are on the default branch and change only as the default branch changes. The core compares the shipped files with its own version before work and before a merge. |

Remaining risks are those of ADR-0001: the code under test runs in the job that writes the result file, and can influence what that file says about the tests.

## 4. The recording key in a codespace

The core can run in a codespace for every command that does not approve or decide (github-and-ci.md, section 1.1). It then needs the recording key there, and only that key:

1. On GitHub, in the settings of your account: **Codespaces → Secrets → New secret**. Name it `FACTORY_RECORDING_KEY_CONTENT`, paste the private part of the recording key as its value, and limit it to the repository of the factory under **Repository access**.
2. In the codespace, write the secret into a file that only you can read, and use the path of that file as the recording key:

   ```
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
5. The owner's machine: the human key has a passphrase, and no key agent holds it. Not automated; the owner confirms it.
