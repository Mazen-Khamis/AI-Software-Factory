# `factory init`: Setting Up a New Project with One Command

Status: **proposal, not reviewed.** Draft 1, 30 Nov 2026, written by the coding agent for the preparation of the stage after stage A. No code exists for it and none is part of this proposal. Nothing here was tried against GitHub: what the API of GitHub allows is written from the specification of the factory, from what the core already reads, and from the agent's knowledge of the REST API; every such statement is marked and has to be confirmed by one call in a test repository before a step is built on it.

Sources: [integration-setup.md](../04-engineering-process/integration-setup.md), sections 0 to 5, 10, 12, 16 and 17; [github-and-ci.md](../03-architecture/spec/github-and-ci.md), sections 7 and 8; [model-provider.md](../03-architecture/spec/model-provider.md), section 3; `src/factory/project_setup.py`.

## 1. Why

Setting up a project today is section 8.1 of the specification, five steps, spread over eighteen sections of the setup guide: files copied by hand, two commits with two keys, an orphan branch made with seven Git commands, and four groups of settings in the browser. Stage A met the cost of this three times: the encoding of copied files on Windows (guide, section 2), a rule that could not name a check before the check had run (section 12), and settings that the check of 8.3 found missing only when work was to start.

Most of it is mechanical and already half built. `project_setup.py` has `project_files` (the files of a new project in the shipped version), `write_project_files`, `create_records_branch` and `check_project` (the checks of 8.3). What is missing is one command that does the steps in the right order, and the half that sets what `check_project` reads.

## 2. What stays true

`factory init` must not weaken what the setup establishes. These hold as before:

- **The core holds no secret and no human key.** The human key signs with the passphrase typed by the human; the token of the model never passes through the factory.
- **Who the owner of a project is does not depend on the repository** (8.2, SR-023): the human key is an SSH signing key of the account that owns the repository. This is worth something only because a process with the human's `gh` login cannot add such a key. So `init` must not add it.
- **The checks only read.** `check_project` stays the judge. `init` sets, then runs `check_project`, and reports its result, not its own belief about what it set.
- **Nothing is forced.** `init` never overwrites a file, a branch or a rule that exists and differs; it names the difference and stops.

## 3. The steps

`factory init <owner>/<name>`, run by the human on their machine, in an empty folder or a fresh clone. Each step first looks whether it is already done, so that the command can be run again after it stopped. "API" in the last column means: possible with the human's `gh` login, to the agent's knowledge; "confirm" means the endpoint is not read by the core today and has to be tried once.

| # | Step | Today | With `factory init` | Kind |
| --- | --- | --- | --- | --- |
| 1 | The environment: `gh` 2.102.0 or later and logged in, Git, `ssh-keygen`, Gitleaks, the factory checkout clean on `main` | `factory doctor`, guide 0 | the same checks, first; stop on any failure | local |
| 2 | Two keys: the human key with a passphrase, the recording key | made by the human | `init` makes neither. It takes the two paths (options, variables or the configuration file) and reads only the `.pub` files | **manual, once per human** |
| 3 | The human key is an SSH signing key of the human's account | browser or `gh ssh-key add --type signing` | `init` reads `GET /users/<owner>/ssh_signing_keys` and stops with the one command to run if the key is not there | **manual, once per human** (section 2) |
| 4 | The repository exists, with the default branch `main`; public, or private on a plan with protection rules (7.4) | browser | `POST /user/repos`, or accept an existing empty repository; the level of the frame decides public or private | API, confirm |
| 5 | The files: frame, list of signers, the eight shipped files | copied by hand (guide 1, 10), encoding checked by hand (guide 2) | `project_files` and `write_project_files`: written as bytes, UTF-8 without a mark, LF. Agent, level and project name are options. Requirements, tasks and code are not part of `init` | local, exists |
| 6 | One commit on `main` with these files, signed with the human key, pushed | guide 3 | `init` stages exactly the files of step 5 and runs the signed commit; `ssh-keygen` asks the human for the passphrase. Then `verify-commit` against the list just written | local; **the passphrase is typed by the human** |
| 7 | The records branch: orphan, first commit only `README.md`, signed with the recording key, pushed | seven commands (guide 4) | `create_records_branch` | local, exists |
| 8 | Workflow permissions: read, and Actions may not approve pull requests (7.3) | browser | `PUT /repos/{o}/{r}/actions/permissions/workflow` | API, confirm |
| 9 | Allowed actions: those of GitHub and the ones the workflows name (7.3) | browser | `PUT …/actions/permissions` with `selected`, then `PUT …/actions/permissions/selected-actions` with the pinned actions read from the shipped workflows | API, confirm |
| 10 | Workflows from forks need approval for all outside collaborators (7.3) | browser | `PUT …/actions/permissions/fork-pr-contributor-approval` | API, confirm; if not available for a personal account, manual |
| 11 | Secret scanning and push protection on (7.3) | browser | `PATCH /repos/{o}/{r}` with `security_and_analysis` | API, confirm |
| 12 | The ruleset `records` of `factory-records`: restrict deletions, block force pushes, linear history, no bypass (7.2) | browser | `POST /repos/{o}/{r}/rulesets` | API, confirm |
| 13 | The event policy of 7.3: one policy per row of its table, active, actor the human | browser | not known. The core reads `GET …/actions/policies`; whether the same path takes a write is not in the specification and not known to the agent | **manual until confirmed** |
| 14 | The label `factory-recheck` | made by the first `gh pr edit --add-label` | `POST /repos/{o}/{r}/labels` | API, confirm |
| 15 | For the adapter `claude-code`: the variable `FACTORY_CREDENTIAL_ID` and the row of the register | by hand | `POST …/actions/variables`; the row of the register is printed for the human to add | API, confirm; the register stays manual |
| 16 | For the adapter `claude-code`: the secret `CLAUDE_CODE_OAUTH_TOKEN` | `gh secret set` | `init` prints the command and waits. It never reads, asks for or passes the token | **manual, by rule** |
| 17 | The protection rule of `main` (7.1), last: pull request required, no review, the checks `verify-trusted` and `approval-gate` from GitHub Actions, up to date, administrators included, no force push, no deletion | browser, after each check has run once (guide 12) | `PUT /repos/{o}/{r}/branches/main/protection`. To the agent's knowledge the API takes the name of a check that has not run yet, which the page in the browser does not; if so, the detour of guide 12 falls away | API, confirm, see 5.1 |
| 18 | The check of 8.3 | `factory doctor`, before every start and merge | `check_project`; `init` ends with 0 only if it finds nothing | exists |
| 19 | Approve the states of the first task | `factory approve task` | not part of `init`: it is a decision about content | manual, by rule |

The order matters in two places. Steps 6 and 7 come before step 17: after the rule exists, `main` changes only through a pull request with a passed `verify-trusted`, and a first commit could no longer be pushed. Step 13 comes before any run: without the event policy, `workflow_dispatch` could start a workflow it must not.

### What stays manual, in one list

1. Making the two keys, and the passphrase of the human key at every signature.
2. Adding the human key to the GitHub account as a signing key. Once per human, not per project.
3. The secret of the model. Once per project and at every replacement.
4. The event policy, until a write through the API is confirmed.
5. Whatever of steps 8 to 12 and 17 the API refuses for a personal account on the plan in use. `init` then names the page and the values, as the guide does now, and goes on when `check_project` finds the setting.
6. The row of the register of credentials, and the first approval.

For a second project of the same human, items 1 and 2 are done already. What remains by hand is the secret, possibly the event policy, and one passphrase.

## 4. Drift, and how it is detected before a run

Drift is any difference between what `init` set and what the project is now: a setting changed in the browser, a shipped file of an older factory, a rule edited for the exception of ADR-0008 and not set again.

**What exists.** `check_project` runs before a start and before every merge and refuses with the blocker `rule_missing`, naming every check that failed (8.3). It reads the protection rule, the ruleset, the workflow permissions, secret scanning, the shipped files by content, the owner (the account that owns the repository) and the first frame, the plan, and the event policy. The local default branch is compared with the remote one (8.5). So drift in what 8.3 lists is detected today, at the latest possible moment that still prevents harm.

**Three gaps.**

1. *What is set and what is checked are written twice.* The values of section 7 are in the specification, in the constants of `project_setup.py`, and would be a third time in `init`. Proposal: one table in the code (`REQUIRED_CHECKS`, `EVENT_POLICY`, `RECORDS_RULES` are its beginning) that names for each setting the endpoint, the value, and how to read it back. `init` writes from the table; `check_project` reads from the same table. A setting cannot then be set and not checked, or checked against another value than the one set.
2. *Some of section 7.3 is set and never checked.* The table of 8.3 has no row for the allowed actions and none for the approval of workflows from forks. They are steps of the setup that nothing reads again. With the table of point 1, each gets a check, or the specification says why it needs none.
3. *Drift is found only when work is to start.* The human learns of it as a blocker of a task. Proposal: `factory doctor` prints the same checks as a list of differences, "is" beside "should be", with the step of `init` that sets each; and `factory init --check` is that list alone, reading only. Neither writes a blocker: nothing is being attempted.

**What `init` leaves behind.** One record of kind decision on the records branch, signed with the recording key: the version of the factory (its commit), the blob identifiers of the shipped files, and the result of `check_project` at the end. It is not what the checks trust (they read GitHub and `main`), but it says when the project was last known to be whole and with which factory, which the exception of ADR-0008 otherwise leaves to the human's notes. This needs a decision on the record format and is the most optional part of this proposal.

**Shipped files.** A project falls behind with every change of a shipped file in the factory, by design. `factory init --check` would say which files differ and from which commit of the factory the project's versions are, if that commit is known locally. Bringing them up to date stays the exception of ADR-0008 until the later stage replaces it (8.6, last paragraph); `init` does not touch `main` of a project that is set up.

## 5. Open

1. **A check in the rule before it has run.** Whether `PUT …/branches/main/protection` takes `verify-trusted` and `approval-gate` with the app of GitHub Actions before either has run in the repository. If not, step 17 keeps the detour of guide 12 and `init` has to be run a second time after the first pull request.
2. **The event policy through the API** (step 13). One call in a test repository decides it.
3. **Which settings a personal account on GitHub Free may set through the API.** The guide was written for a public repository on a free plan; rulesets and protection rules there are what stage A used, but each `PUT` of steps 8 to 12 has to be seen once.
4. **Whether `init` makes the first commit itself** (step 6) or only writes the files and prints the command. `project_setup.py` says today that the core signs nothing with a human key; `factory approve` already lets the human sign through the command line under the guard of the factory checkout. The proposal assumes the same guard for `init`. If the human decides otherwise, step 6 becomes two printed commands.
5. **The scopes of the `gh` login.** Steps 8 to 12 and 17 need administration rights on the repository, which the human's login has. Step 3 would need a scope for signing keys, which this proposal keeps out on purpose. Whether the login should be narrower for daily work than for `init` is a question of ADR-0005 and not answered here.
6. **An existing project.** Whether `init` may complete a project that was set up by hand (trusscalc, the integration repository) or only starts new ones. Completing means setting only what `check_project` finds missing; it is the same code and a larger promise.
7. **Tests.** The setting half needs a fake of GitHub that keeps what was set and answers the reads from it, so that "set, then check" is tested as one. Against GitHub it needs a repository that is made and deleted by the test, which the integration tests have avoided so far.
