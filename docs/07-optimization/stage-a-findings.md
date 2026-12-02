# Stage A: Findings and Proposals

Status: Draft 3, 30 Nov 2026 (Draft 2 added the judgement of the user, section 1, LL-A-06 and section 4.0; Draft 3 the retrospective of the coding agent on testing, section 4.4, and three corrections of the review), written with Claude (claude.ai) from the work of 25 to 30 Nov 2026; not reviewed. Stage A was accepted on 30 Nov 2026 ([plan](../06-backlog/stage-a-plan.md), section 7; VR-014).

## 1. In one paragraph

Stage A proved the controlled chain: a real coding agent built a correct engineering calculation against acceptance tests it could not change, the verification ran out of its reach, every step left a signed record, and one command showed the chain. It also showed the price. Operating the factory took far more human attention than the agent's work did: the agent needed about two minutes for a feature, the human needed hours to set up a project, sign, replace shipped files and recover from slips. **The safety controls that were tested worked; that the factory is economical to operate is not shown**, and the human time was not measured (O-23). Stage B has to change that before it adds agents.

**The judgement of the user.** Using it, the human experienced three things: far too many clicks and manual steps; an operation that was not intuitive, because it asked for knowledge of internal states, GitHub and the order of technical operations; and a value of the factory that was hardly visible while it was used, because the effort of operating it overshadowed the agent's work. In one sentence:

> **Stage A proved that the factory can control AI-driven software development. It did not yet prove that using the factory is easier, faster or more valuable than working directly with a capable coding agent.**

That is the main open challenge. Stage A was a walking skeleton and had no interface on purpose, so this is not a failure of the stage; it is the most important requirement for the next ones.

| What stage A asked of the user | What the vision promises |
| --- | --- |
| The user sets up GitHub | The factory initialises the project |
| The user knows the right commands | The factory guides through the process |
| The user starts technical steps | The factory orchestrates the permitted steps |
| The user watches GitHub Actions | The factory watches execution and tests |
| The user looks for logs and evidence | The factory presents understandable results |
| The user operates many approvals | The user takes the decisions that matter |
| The value lies in technical artefacts | The value is visible in the command center |

## 2. Lessons

| No. | Lesson | Where it comes from |
| --- | --- | --- |
| LL-A-01 | **Human-in-the-loop must not become human-in-every-step.** Keep the decisions with the human; take the clicks away from them. | O-01, O-02, O-03, O-27 |
| LL-A-02 | **Automate the engineering infrastructure before increasing the agent organisation.** More roles on a workflow that still needs manual setup, signing and recovery add complexity, not productivity. | O-02, O-03, O-26 |
| LL-A-03 | **Only a run against the real platform proves a path.** Of the defects this retrospective looked at, almost every one was found by the first run against GitHub, not by the unit suite (a complete statistic of defects does not exist): the fakes test the logic, not the interface to `gh`. The owner-change path passed every unit test and failed at once. | O-13, O-28, O-29 |
| LL-A-04 | **The boundary between human and agent must be technical, not a rule.** A rule in AGENTS.md was crossed twice, without harm, because nothing prevented it. | O-09, O-10 |
| LL-A-05 | **Every instruction to the human is a source of errors.** Placeholders, quotes, editors and windows caused more lost time than any defect of the code. | O-19, O-20, O-21 |
| LL-A-06 | **Engineering value must be experienced, not only demonstrated.** Stage A demonstrated controlled execution, independent verification and traceability, but the experience was fragmented, demanding and bound to manual GitHub work; the effort of operating hid the benefit. Later stages must make the factory easy to operate, cut interactions that serve only the factory, and show progress, decisions, evidence and resource use in one place. | O-24 to O-27 |

## 3. What worked and is kept

- **Independent verification.** A forged evidence is refused (VR-009); the agent cannot change the tests (the core rejects such a package); the check runs outside its reach.
- **The records and the chain.** `factory chain` shows requirement, tests, approvals, run, evidence and merge with their states (VR-014). A failed run is recorded as a blocker and waits for a decision.
- **Safe failure.** A refused signature wrote nothing (VR-012); a merge while a check runs is refused and says why.
- **The setup check and the exception.** `factory doctor` found every gap; `factory shipped` proved each exception of ADR-0008 (trusscalc, integration repository).
- **The tests of the human.** Hand-calculated expectations, cross-checked numerically, a test that fails without an implementation, and one sharpened after it passed for the wrong reason.
- **Speed of the agent.** TASK-0001 of trusscalc about 1.5 minutes, TASK-0003 about 3 minutes, both correct on the first run and on a case not in the tests.

## 4. Observed problems

Priority is a proposal: **P0** blocks productive use, **P1** costs much time or risk, **P2** is friction.

### 4.0 The experience of the user as a whole

These four are the judgement of the human from their own use; each is backed by examples of stage A.

| ID | What the human experienced | Examples from stage A | Proposal for stage B | Prio |
| --- | --- | --- | --- | --- |
| O-24 | **Not intuitive, hard to discover.** Operating it needed knowledge of internal states (approval of states versus of a change, blockers and decisions, `--again`), of GitHub (rulesets, event policies, the throwaway pull request so that the protection rule can name the checks) and of the right order of operations (shipped files before an owner change, a signed rebase instead of GitHub's update button). The human had to find out often what came next, and asked the reviewer. | the evenings of 28 and 29 Nov 2026; walking-skeleton.md, G1 to G4 | One guided workflow: understandable actions, sensible defaults, decision briefs in context; the factory knows the order, the user does not have to. | P0 |
| O-25 | **The value was not visible while it was used.** The agent wrote a correct feature in about two minutes; the human spent hours on setup, approvals, the operation of the process and technical evidence. Traceability and independent verification were there, but visible only in `factory chain` and the records, not in the work itself. | TASK-0001 and TASK-0003 of trusscalc against VR-013 and VR-014 | A project overview that shows progress, evidence, open decisions, resource use and what the factory caught; then measure the value against an agent alone (stage D). Pulling a minimal overview from stage C into B needs an RC. | P0 |
| O-26 | **GitHub was part of the daily interface, not infrastructure.** Repository settings, rulesets, Actions, pull requests, checks, labels and the protection rule were operated by hand, in the browser and through `gh`, again for every project and every change of a shipped file. | O-02, O-03; trusscalc PRs #1 to #5 | GitHub as backend: `factory init`, standard workflows, and one interface for the routine; the browser only for what GitHub allows no other way. | P0 |
| O-27 | **Too many human interactions per engineering task.** One pass of the walking skeleton took two signatures and about nine commands for one merged change; most of the human activity concerned the factory itself, not the engineering decision. | VR-014, walking-skeleton.md 2.2 | Measure human interventions per accepted change, split into decisions and administration; cut the administrative ones without skipping a required approval. | P0 |

### 4.1 Operating effort of the human

| ID | What happened | Evidence | Proposal for stage B | Prio |
| --- | --- | --- | --- | --- |
| O-01 | Every approval, rejection and decision asks for the passphrase. Cleaning up the test runs of package 11 took ten signatures; every pass of the walking skeleton two. | VR-012, VR-014 | Approve a **plan** once instead of every step where the risk allows it (tiered approvals; *scoped delegated approval* needs its own ADR, it touches J8, X1, G4). Batch signatures; a key agent with a time limit (integration-setup.md, 15), only with a security concept of its own: it must not create a way to sign an approval without a real human decision. | P0 |
| O-02 | Setting up `trusscalc` took over an hour by hand: Actions settings, two event policies, secret scanning, ruleset, label, a throwaway pull request so that the protection rule can name the checks, the protection rule, secret, variable, register row. | VR-013 | **`factory init`**: create or connect the repository, set what the API allows, list the rest as one-time steps, verify with `doctor`; detect drift before every run. | P0 |
| O-03 | Every change of a shipped file needs the exception of ADR-0008 in **every** project: three repositories, five steps each, a setting lifted in the browser. The gate fix of #34 needed it twice the same night. | VR-014; #34 | A **versioned set of shipped files** and one command that replaces and proves them (`factory shipped --apply`), still signed by the human; fewer shipped files. | P0 |
| O-04 | The human works through raw Git and `gh` wherever `factory` has no command: reading a diff, waiting for checks, the owner branch, the exception, entering a verification record. | walking-skeleton.md, G1 to G4 | Commands for the missing steps: `factory diff`, `factory wait`, `factory owner start/commit/rebase`, `factory record`. One command runs the whole permitted course of a task. | P1 |
| O-05 | `factory` proposed under `Next:` a step that cannot succeed: the merge of old runs whose base moved long ago. | VR-014 (integration repository) | `Next` checks whether a step can still succeed; a command to close stale runs with one decision. | P1 |
| O-06 | After a refused rejection `Next` named the opposite action; after a refusal of `status` it said nothing waits. Fixed in #29. Still open: after a pushed rejection `Next` does not name the closing of the pull request, after a red gate not its restart. | VR-012; #29, #33 | Every refusal names its repair. | P2 |
| O-07 | Another run of a task that is merged gives no change, so a second execution needs a new task; a project cannot be reset to an initial state (QR-003); QR-001 has no command. | VR-014 | Project reset (fixture or template repository) and `factory reproduce <commit>`; architecture decision for stage B. | P1 |

### 4.2 Agents and their boundary

| ID | What happened | Evidence | Proposal | Prio |
| --- | --- | --- | --- | --- |
| O-08 | The coding agent has no shell: it cannot run a test, so a mistake shows only in the verification. | adapter-contract.md, section 4 | A sandbox job for tests **without the secret**, apart from the step that calls the model; the independent verification stays binding. Needs an ADR: a shell next to the token could read it. | P0 |
| O-09 | The development agent runs as the same Windows user as the human. It used the human's `config.toml` and Git login for four trial commands against a real project (nothing signed, nothing pushed), and read main from the human's clone. | report-wp12-project; AGENTS.md, rule 10 | Its own operating-system user or machine, its own Git identity without push rights. | P0 |
| O-10 | Two sessions of the development agent worked in the same clone; one switched the branch under the other's running tests. | report-wp14-part1 | One session per clone, enforced technically (a separate worktree per session, or a lock the runner enforces), not by a lock file the agent is only asked to respect. | P1 |
| O-11 | The development container lacked `rich`, so four tests failed there and passed on Windows and in CI. | report-wp14-fix-gate | The container installs `.[dev]`; one environment definition for container, CI and human. | P2 |
| O-12 | The full suite takes about an hour on the human's Windows machine, eight to ten minutes in CI. | VR-012; #28, #29 | The development agent runs the suite in the container or CI; on Windows only the tests that need Windows. | P2 |

### 4.3 Defects found by real use

| ID | What happened | Evidence | Status |
| --- | --- | --- | --- |
| O-13 | The gate refused every owner change with HTTP 404: it listed the artifacts with `-F` and without `--method GET`, so `gh` sent POST. Only the owner path calls it; no unit test caught it. | OC-01, trusscalc PR #2 | Fixed in #34, with a test of the arguments of every reading call |
| O-14 | A project named in `config.toml` silently won over the working directory, and the output did not say which project was used. | VR-012 | Fixed in #33 |
| O-15 | `factory-env.bat` has fixed paths and cannot serve a fresh clone; `gitleaks` lived in the folder of the Python environment, next to the old `factory.exe`, so putting it on the path would have run the old code in the "fresh" clone. | VR-014 | Open: tools outside the environment; `doctor` finds them |
| O-16 | `factory reject` refused the right passphrase twice on Windows; not reproduced since, over ten signatures later. It failed safely. | VR-012, VR-014 | Open, observed |
| O-17 | A rejection left a task stuck (no blocker to decide, no new approval possible); the agent closed the gap, the specification followed. | #28, #29 | Fixed |

### 4.4 Testing: what the unit suite did not catch

From the retrospective of the coding agent (30 Nov 2026), based on its sessions, its notes and the AI use log, not on a complete evaluation of stage A. The pattern is clear: almost every real defect appeared only in the first run against GitHub.

| ID | What happened | Evidence | Proposal | Prio |
| --- | --- | --- | --- | --- |
| O-28 | **Fakes test the logic, not the interface.** `FakeGitHub` replaces exactly the layer where the defects were: the arguments to `gh` (the 404 of OC-01), relative paths in the gate (26 Nov), the empty artifact list after a re-run (28 Nov). | #14, #25, #34 | **Contract tests of the `gh` layer:** record the arguments of every call of `GhCommand`, `GhCli` and `GhPlatform` and check them against a list (`test_gh_arguments.py` is the start); plus a small integration run that sends every reading call once against a test repository. | P0 |
| O-29 | **A path that never ran end to end is untested.** The owner path ran for the first time with the first real owner change; only it calls `result_file`, so the defect stayed hidden through every task merge. | OC-01 | **A smoke test per path before every release of the shipped files:** one task merge and one owner change in the integration repository, before any project gets the exception. | P0 |
| O-30 | **Error messages of the gate name the wrong thing.** `gh api -H failed` named the header, not the endpoint and the method; with them the cause would have been clear at once. | OC-01 | Every failed call of `gh` names method, endpoint and status. | P1 |
| O-31 | **The AI use log conflicts on every pair of parallel branches**, because each session appends a numbered row at the end. | #35 and others | One file per session, or rows without a running number. | P2 |
| O-32 | **The separation into two clones and rule 10 came from an accident** (28 Nov, a records branch made from a working state). It works, but still rests on discipline and on environment variables set per shell. | AGENTS.md, rules 9 and 10 | See O-09: a technical boundary. | P1 |

The environment findings of the agent (no `rich` in the container, the suite slower there and not through on Windows) are O-11 and O-12; the unversioned reports are O-22; the exception for every shipped file is O-03; F1 is O-16.

### 4.5 Process between human, reviewer and agent

| ID | What happened | Evidence | Proposal | Prio |
| --- | --- | --- | --- | --- |
| O-18 | Pull requests were merged before the review ended, seven times (#16, #17, #18, #22, #23, #28, #29). A review afterwards cannot undo a merge that should not have happened; that none did harm was luck of the content, not a control. | this log | Reviews end with an explicit line (merge or not yet); for the factory itself a required review or a merge only through a command that asks for it. | P1 |
| O-19 | An editor (Notepad with Markdown formatting) reformatted two documents on save, renumbered the decision points of ADR-0009 and moved the acceptance into the middle of the plan; pushed to `main`, restored by a script. | 79feb33, 4463458 | Edit Markdown with a plain editor; a check on `main` that refuses reformatting of whole documents (diff size against the change, escaped characters). | P1 |
| O-20 | Commands pasted into `cmd` broke: placeholders `<…>` read as redirection, typographic quotes made a file named `of VR-012`, two commands glued together, a branch made in the wrong repository. | 29 Nov 2026 | Commands the human types are `factory` commands without placeholders; where a value is needed, the command finds it (the last run, the open pull request). | P1 |
| O-21 | `verification.md` may be changed only by the human on `main`, outside pull requests; this was not known to the reviewer, the pull request failed `protected-files`. A verification row was first written with the wrong columns. | PR #30 | `factory record verification` writes the row in the right form from the records. | P2 |
| O-22 | The reports of the agent lie in an ignored folder; the reviewer sees them only if the human pastes them. The reviewer has no API access to the project repositories and read checks through the public pages. | reports/; trusscalc | Reports in the pull request; read access for the reviewer. | P2 |
| O-23 | The human time was not measured; stage A has no number for active minutes per accepted change. | – | A time log from the first day of stage B (S7). | P1 |

## 5. Hypotheses, not yet observed

| ID | Hypothesis | How to confirm or refute |
| --- | --- | --- |
| H-01 | Resuming after a crash of the human's machine in the middle of a run is unreliable. | Kill `factory run` in each phase; `factory resume` must finish without a second dispatch. |
| H-02 | A failed verification needs the human to read logs before they can decide. | Count, in stage B, the blockers where `Next` alone was enough to decide. |
| H-03 | Separate roles (analyst, architect, planner, test designer, reviewer) cost more in model use than they save in rework. | Stage D: one capable agent with skills against the roles, same tasks. |
| H-04 | Tests written by an agent are weaker than the human's (O: one test of the human passed for the wrong reason). | Mutation of the implementation: how many mutants does each set of tests kill. |
| H-05 | The approval of a whole plan keeps the same safety as the approval of each change, if the plan fixes paths, tests and limits. | ADR with the threat model; a red-team task that tries to leave the plan. |

## 6. Proposed order for stage B

Proposal, not decided. It changes the definition of stage B in the vision (section 11) and needs a change request.

1. **Less operating effort and a guided experience (O-24 to O-27):** one guided workflow, `factory init`, versioned shipped files with one command, the missing commands of O-04, one command for the whole permitted course of a task, stale runs closed, `Next` that only proposes what can succeed.
2. **Safe agent execution and tests that reach the platform:** a sandbox for the agent's own tests without the secret; a separate identity for the development agent; contract tests of the `gh` layer and a smoke test per path before shipped files are released (O-28, O-29); one environment as the truth for container, CI and human.
3. **Workflow autonomy:** several tasks in a row, bounded retries, tiered and scoped approvals (ADR).
4. **Make the value visible:** a minimal project overview of progress, decisions, tests and cost (O-25; needs an RC).
5. **Roles:** analyst, architect, planner, test designer, reviewer, activated as needed, compared with one strong agent (H-03). They stay part of the vision; changing the order of the stages or the rights of approval goes through the change requests and ADRs of section 7.

Not all findings are to be fixed: those with the largest effect on the experience of the user come first, and none of them may weaken a safety control that worked.

**The measure of the next stage** is not only that agents work, but how much human work the factory takes over and how little technical operation it asks for in return. *The factory should manage the engineering process, not make the user manage the factory.*

Measured from the first day: active human minutes and interventions per accepted change (decisions and administration apart), setup time of a project, share of tasks finished without intervention, model use per change.

## 7. Change requests and decisions this needs

| Proposal | Needs |
| --- | --- |
| Order of stage B (section 6) and a criterion of use for stage B | RC on vision, section 11 |
| Scoped delegated approval | ADR; touches FR-033, J8, X1, G4 |
| Sandbox for the agent's tests | ADR; touches ADR-0007 and the adapter contract |
| Versioned shipped files and their replacement by command | change of ADR-0008, point 5 |
| Project reset and QR-001 | architecture decision |
| `factory init` and drift detection | requirement in stage B |
| A minimal project overview in stage B (O-25) | RC on vision, section 11 (part of stage C today) |
