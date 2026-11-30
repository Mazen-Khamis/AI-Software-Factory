# Stage A: Findings and Proposals

Status: Draft 1, 30 Nov 2026, written with Claude (claude.ai) from the work of 25 to 30 Nov 2026; not reviewed. Stage A was accepted on 30 Nov 2026 ([plan](../06-backlog/stage-a-plan.md), section 7; VR-014).

## 1. In one paragraph

Stage A proved the controlled chain: a real coding agent built a correct engineering calculation against acceptance tests it could not change, the verification ran out of its reach, every step left a signed record, and one command showed the chain. It also showed the price. Operating the factory took far more human attention than the agent's work did: the agent needed about two minutes for a feature, the owner needed hours to set up a project, sign, replace shipped files and recover from slips. **The factory is safe; it is not yet economical to operate.** Stage B has to change that before it adds agents.

## 2. Lessons

| No. | Lesson | Where it comes from |
| --- | --- | --- |
| LL-A-01 | **Human-in-the-loop must not become human-in-every-step.** Keep the decisions with the owner; take the clicks away from him. | O-01, O-02, O-03, O-10 |
| LL-A-02 | **Automate the engineering infrastructure before increasing the agent organisation.** More roles on a workflow that still needs manual setup, signing and recovery add complexity, not productivity. | O-02, O-03, O-15 |
| LL-A-03 | **Only a run against the real platform proves a path.** The owner-change path passed every unit test and failed at once on GitHub. | O-07 |
| LL-A-04 | **The boundary between owner and agent must be technical, not a rule.** A rule in AGENTS.md was crossed twice, without harm, because nothing prevented it. | O-05, O-06 |
| LL-A-05 | **Every instruction to the human is a source of errors.** Placeholders, quotes, editors and windows caused more lost time than any defect of the code. | O-09, O-10, O-11 |

## 3. What worked and is kept

- **Independent verification.** A forged evidence is refused (VR-009); the agent cannot change the tests (the core rejects such a package); the check runs outside its reach.
- **The records and the chain.** `factory chain` shows requirement, tests, approvals, run, evidence and merge with their states (VR-014). A failed run is recorded as a blocker and waits for a decision.
- **Safe failure.** A refused signature wrote nothing (VR-012); a merge while a check runs is refused and says why.
- **The setup check and the exception.** `factory doctor` found every gap; `factory shipped` proved each exception of ADR-0008 (trusscalc, integration repository).
- **The tests of the owner.** Hand-calculated expectations, cross-checked numerically, a test that fails without an implementation, and one sharpened after it passed for the wrong reason.
- **Speed of the agent.** TASK-0001 of trusscalc about 1.5 minutes, TASK-0003 about 3 minutes, both correct on the first run and on a case not in the tests.

## 4. Observed problems

Priority is a proposal: **P0** blocks productive use, **P1** costs much time or risk, **P2** is friction.

### 4.1 Operating effort of the owner

| ID | What happened | Evidence | Proposal for stage B | Prio |
| --- | --- | --- | --- | --- |
| O-01 | Every approval, rejection and decision asks for the passphrase. Cleaning up the test runs of package 11 took ten signatures; every pass of the walking skeleton two. | VR-012, VR-014 | Approve a **plan** once instead of every step where the risk allows it (tiered approvals; *scoped delegated approval* needs its own ADR, it touches J8, X1, G4). Batch signatures; a key agent with a time limit (integration-setup.md, 15). | P0 |
| O-02 | Setting up `trusscalc` took over an hour by hand: Actions settings, two event policies, secret scanning, ruleset, label, a throwaway pull request so that the protection rule can name the checks, the protection rule, secret, variable, register row. | VR-013 | **`factory init`**: create or connect the repository, set what the API allows, list the rest as one-time steps, verify with `doctor`; detect drift before every run. | P0 |
| O-03 | Every change of a shipped file needs the exception of ADR-0008 in **every** project: three repositories, five steps each, a setting lifted in the browser. The gate fix of #34 needed it twice the same night. | VR-014; #34 | A **versioned set of shipped files** and one command that replaces and proves them (`factory shipped --apply`), still signed by the owner; fewer shipped files. | P0 |
| O-04 | The owner works through raw Git and `gh` wherever `factory` has no command: reading a diff, waiting for checks, the owner branch, the exception, entering a verification record. | walking-skeleton.md, G1 to G4 | Commands for the missing steps: `factory diff`, `factory wait`, `factory owner start/commit/rebase`, `factory record`. One command runs the whole permitted course of a task. | P1 |
| O-05 | `factory` proposed under `Next:` a step that cannot succeed: the merge of old runs whose base moved long ago. | VR-014 (integration repository) | `Next` checks whether a step can still succeed; a command to close stale runs with one decision. | P1 |
| O-06 | After a refused rejection `Next` named the opposite action; after a refusal of `status` it said nothing waits. Fixed in #29. Still open: after a pushed rejection `Next` does not name the closing of the pull request, after a red gate not its restart. | VR-012; #29, #33 | Every refusal names its repair. | P2 |
| O-07 | Another run of a task that is merged gives no change, so a second execution needs a new task; a project cannot be reset to an initial state (QR-003); QR-001 has no command. | VR-014 | Project reset (fixture or template repository) and `factory reproduce <commit>`; architecture decision for stage B. | P1 |

### 4.2 Agents and their boundary

| ID | What happened | Evidence | Proposal | Prio |
| --- | --- | --- | --- | --- |
| O-08 | The coding agent has no shell: it cannot run a test, so a mistake shows only in the verification. | adapter-contract.md, section 4 | A sandbox job for tests **without the secret**, apart from the step that calls the model; the independent verification stays binding. Needs an ADR: a shell next to the token could read it. | P0 |
| O-09 | The development agent runs as the same Windows user as the owner. It used the owner's `config.toml` and Git login for four trial commands against a real project (nothing signed, nothing pushed), and read main from the owner's clone. | report-wp12-project; AGENTS.md, rule 10 | Its own operating-system user or machine, its own Git identity without push rights. | P0 |
| O-10 | Two sessions of the development agent worked in the same clone; one switched the branch under the other's running tests. | report-wp14-part1 | One session per clone, enforced by a lock file the agent checks. | P1 |
| O-11 | The development container lacked `rich`, so four tests failed there and passed on Windows and in CI. | report-wp14-fix-gate | The container installs `.[dev]`; one environment definition for container, CI and owner. | P2 |
| O-12 | The full suite takes about an hour on the owner's Windows machine, eight to ten minutes in CI. | VR-012; #28, #29 | The development agent runs the suite in the container or CI; on Windows only the tests that need Windows. | P2 |

### 4.3 Defects found by real use

| ID | What happened | Evidence | Status |
| --- | --- | --- | --- |
| O-13 | The gate refused every owner change with HTTP 404: it listed the artifacts with `-F` and without `--method GET`, so `gh` sent POST. Only the owner path calls it; no unit test caught it. | OC-01, trusscalc PR #2 | Fixed in #34, with a test of the arguments of every reading call |
| O-14 | A project named in `config.toml` silently won over the working directory, and the output did not say which project was used. | VR-012 | Fixed in #33 |
| O-15 | `factory-env.bat` has fixed paths and cannot serve a fresh clone; `gitleaks` lived in the folder of the Python environment, next to the old `factory.exe`, so putting it on the path would have run the old code in the "fresh" clone. | VR-014 | Open: tools outside the environment; `doctor` finds them |
| O-16 | `factory reject` refused the right passphrase twice on Windows; not reproduced since, over ten signatures later. It failed safely. | VR-012, VR-014 | Open, observed |
| O-17 | A rejection left a task stuck (no blocker to decide, no new approval possible); the agent closed the gap, the specification followed. | #28, #29 | Fixed |

### 4.4 Process between owner, reviewer and agent

| ID | What happened | Evidence | Proposal | Prio |
| --- | --- | --- | --- | --- |
| O-18 | Pull requests were merged before the review ended, seven times (#16, #17, #18, #22, #23, #28, #29). No harm, because CI and the later review held. | this log | Reviews end with an explicit line (merge or not yet); for the factory itself a required review or a merge only through a command that asks for it. | P1 |
| O-19 | An editor (Notepad with Markdown formatting) reformatted two documents on save, renumbered the decision points of ADR-0009 and moved the acceptance into the middle of the plan; pushed to `main`, restored by a script. | 79feb33, 4463458 | Edit Markdown with a plain editor; a check on `main` that refuses reformatting of whole documents (diff size against the change, escaped characters). | P1 |
| O-20 | Commands pasted into `cmd` broke: placeholders `<…>` read as redirection, typographic quotes made a file named `of VR-012`, two commands glued together, a branch made in the wrong repository. | 29 Nov 2026 | Commands the human types are `factory` commands without placeholders; where a value is needed, the command finds it (the last run, the open pull request). | P1 |
| O-21 | `verification.md` may be changed only by the owner on `main`, outside pull requests; this was not known to the reviewer, the pull request failed `protected-files`. A verification row was first written with the wrong columns. | PR #30 | `factory record verification` writes the row in the right form from the records. | P2 |
| O-22 | The reports of the agent lie in an ignored folder; the reviewer sees them only if the owner pastes them. The reviewer has no API access to the project repositories and read checks through the public pages. | reports/; trusscalc | Reports in the pull request; read access for the reviewer. | P2 |
| O-23 | The human time was not measured; stage A has no number for active minutes per accepted change. | – | A time log from the first day of stage B (S7). | P1 |

## 5. Hypotheses, not yet observed

| ID | Hypothesis | How to confirm or refute |
| --- | --- | --- |
| H-01 | Resuming after a crash of the owner's machine in the middle of a run is unreliable. | Kill `factory run` in each phase; `factory resume` must finish without a second dispatch. |
| H-02 | A failed verification needs the owner to read logs before he can decide. | Count, in stage B, the blockers where `Next` alone was enough to decide. |
| H-03 | Separate roles (analyst, architect, planner, test designer, reviewer) cost more in model use than they save in rework. | Stage D: one capable agent with skills against the roles, same tasks. |
| H-04 | Tests written by an agent are weaker than the owner's (O: one owner test passed for the wrong reason). | Mutation of the implementation: how many mutants does each set of tests kill. |
| H-05 | The approval of a whole plan keeps the same safety as the approval of each change, if the plan fixes paths, tests and limits. | ADR with the threat model; a red-team task that tries to leave the plan. |

## 6. Proposed order for stage B

Proposal, not decided. It changes the definition of stage B in the vision (section 11) and needs a change request.

1. **Less operating effort:** `factory init`, versioned shipped files with one command, the missing commands of O-04, one command for the whole permitted course of a task, stale runs closed, `Next` that only proposes what can succeed.
2. **Safe agent execution:** a sandbox for the agent's own tests without the secret; a separate identity for the development agent.
3. **Workflow autonomy:** several tasks in a row, bounded retries, tiered and scoped approvals (ADR).
4. **Roles:** analyst, architect, planner, test designer, reviewer, activated as needed, compared with one strong agent (H-03).

Measured from the first day: active human minutes and interventions per accepted change, setup time of a project, share of tasks finished without intervention, model use per change.

## 7. Change requests and decisions this needs

| Proposal | Needs |
| --- | --- |
| Order of stage B (section 6) and a criterion of use for stage B | RC on vision, section 11 |
| Scoped delegated approval | ADR; touches FR-033, J8, X1, G4 |
| Sandbox for the agent's tests | ADR; touches ADR-0007 and the adapter contract |
| Versioned shipped files and their replacement by command | change of ADR-0008, point 5 |
| Project reset and QR-001 | architecture decision |
| `factory init` and drift detection | requirement in stage B |
