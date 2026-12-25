# Changelog

## v0.4.0 – 26 Dec 2026

Stage C.1: the command center as the owner's working surface. Still a prototype; the report of the release is [docs/releases/v0.4.0-report.md](docs/releases/v0.4.0-report.md).

### What stage C.1 adds

- **A session at the start of the server** (RC-018, RC-020, ADR-0022): `factory serve --session` asks the passphrase once in the owner's terminal and opens one grant per project under a signed policy that names the operations, projects, plans, budget per plan, hours and count; at most twelve hours and fifty approvals, and the session ends with an end record when the server stops. The core signs the kinds of ADR-0022 in a process of its own; the gate and the merge rule accept them within the same bounds (#128, #129). The human key never reaches the browser or the server (FR-192, SR-055, SR-056).
- **The routes of IR-035** (ADR-0018 points 2 and 3, ADR-0022): `POST` routes of `factory serve` in the pattern of IR-028 for the operations of ADR-0018 points 2 and 3 and of ADR-0022: same origin, loopback, the page token, a rate limit, the core's answer returned unchanged, each operation inside the session and its policy (#130). Registering a project stays in the terminal.
- **Jobs** for the long operations: the server answers at once with a job, and the page follows it (#132).
- **One frontend at `/`**, in React and TypeScript, with the four flows F1 to F4 of RC-018: overview and inbox, from an intent to an approved plan, a plan live, decisions; the old frontend is removed, and the session card shows the bounds of the policy (#132, #133, #134, #136).
- **The plan service** (FR-191, RC-019): a plan started from the browser runs in the background of the local server with the browser closed; Ctrl+C or Ctrl+Break in the server's terminal pauses it with a record, any other end stops it resumable (#125).
- **Drafts in the browser** (F2): the drafts resource reads the draft branches, the questions are answered as one job, and a draft is rejected with a reason or approved with the session key, which signs the owner commit (ADR-0009 point 2 as added to by ADR-0022) (#135, #136).
- **The public read-only view** (FR-194, C1): a shipped workflow `public-view.yml` installs the factory from one pinned commit, runs `factory export --public` and publishes it with GitHub Pages, on a push to `main` and every 30 minutes; no action, no key (#137).
- **The application layer** (FR-195): CLI and server reach every operation through the same functions of `factory.application`; `cli/commands.py` is split into one module per group (#121, #124).

### Where it was shown

- VR-022, 25 Dec 2026: in `trusscalc`, from the browser of the local command center and the public view, a single task from an intent to a merge (TASK-0009) and a plan of two tasks (TASK-0010, TASK-0011) run with the browser closed. Passed with findings; FR-191 passed in part. Two defects stopped the grade-1 approvals inside the session: B1, the grade-1 check of a plan passes the project as None, and B2, `serve --session` opens a grant without plans, so the plan stopped for the owner at each change instead of approving and merging it. Fail-closed held at every stop.

### Known limits

- **The open issues of VR-022:** #146 B1, the grade-1 check of a plan passes the project as None; #147 B2, `serve --session` opens a grant without plans; #139 a plan and its runs do not carry on by themselves (W6, W16, W18, W11: a run is not collected when its job ends, a plan does not continue after the owner's approval, the local main stays behind origin after a merge on GitHub, a draft whose job wrote nothing has no browser action); #140 the server starts without the checks that matter (W14: role keys, local main equals origin, shipped files); #141 the load time and real-time updates of the command center (about 18 s for 900 records, no change from GitHub reaches the page without an action); #148 the status the command center shows is wrong or missing (W1, W2, W3, W13, W15, W17: a plan not started by this server shows not started, a stopped plan with tasks left shows finished, a plan that waits for the owner is not shown as waiting); #149 runs and jobs are not visible while they work (W4, W5, W7, W8: no next step shown, refused actions stay enabled); #150 missing browser actions and wording (W9, W10, W12: approve and merge on different screens, terminal hints on the public view, a plan draft cannot be approved from the browser). B1 and B2 are the first package of C.2.
- **The owner's active time was not measured**, in VR-022 either; six roles of the catalog are still not built; non-Python projects stay a step of their own.

### What this release changed

- Version `0.4.0` in `pyproject.toml`; this entry; the report of the release; the README's status line, its first paragraph and the command center in what works, the rows of the command center, the row of `factory serve` and the roadmap; in the map of the documentation the release row, the row of the frontend and the row of the public view.
- No change to code, tests, schemas, workflows or shipped files. Records of approval and verification, change records and accepted decision records keep their wording.

## v0.3.0 – 16 Dec 2026

Stage B: a factory that plans, reviews and proposes. Still a prototype; the report of the release is [docs/releases/v0.3.0-report.md](docs/releases/v0.3.0-report.md).

### What stage B adds

- **Several projects in one factory** (B.1, RC-012): a registry of local clones in the state of the human, kept with `factory projects add`, `list` and `remove`; `factory portfolio` shows every registered project with one inbox across them, read from the local clones only and never from GitHub; `factory serve` without a project serves every registered one, and the project is switched in the command center.
- **From an intent to a task** (B.2, RC-013, ADR-0016): `factory intent` hands a few sentences to a drafting agent that asks at most seven questions and writes the requirement, the task and the acceptance tests on a branch `draft/TASK-…`; `factory approve task --from` merges the draft as an owner change and approves it with one signature. The drafting agent runs on GitHub in a job of its own, `factory-draft.yml`, and never sees a diff, a trace or a run. Non-Python projects stay a step of their own.
- **The coding agent pushes its own branches** (RC-011, RC-014, ADR-0015): with the OAuth token of `gh` of a machine account, kept in the credential store of Windows, it pushes `wp/*` branches and opens draft pull requests; the rulesets of the repository refuse everything else, and the human merges. Every coding agent of the factory works as the Windows user `factory-agent` under `AGENTS.md`.
- **Plans, grades and correction attempts** (B.3, RC-015, ADR-0019): a plan names several tasks in order, the correction attempts it allows (at most three) and its budget; the human approves it once with `factory approve plan`, and `factory plan run` works it off, tasks with disjoint paths side by side. After a failed verification the next attempt starts by itself on the same branch with the failed tests in its work order. A change of grade 1 (within the task's paths and the plan's budget, no dependency, no acceptance test, no workflow file, nothing under `.factory/`) is approved and merged by the core with the session key of a session opened with `--plan`, and the gate checks the same again; everything else is grade 2 and waits for the human. A plan over its budget pauses; `plan pause` and `plan resume` are the human's.
- **The team of a plan** (B.5, RC-016, ADR-0020): a catalog of roles (`factory roles`), chosen for a plan by fixed rules from the plan alone, written into it with the reason of each and signed with it; roles exchange nothing but records. The Reviewer and the Security Engineer read every passed change before a merge, each on a model other than the Implementer's, each with an access of its own named in `[roles.<role>]` of the configuration, and write a review record; `changes_requested` makes the change grade 2 and starts a correction attempt. No role holds a key of the human, and a role run refuses every name of the human's keys and `gh` login; the minutes and the cost of the role runs count toward the budget.
- **The General Manager** (B.4, RC-017, ADR-0021): `factory gm run` reads the portfolio of every registered project and lets a model of its own, with a cost limit per run, rank what the core found; the result is proposals in the state of the human, each with its fact, reason, links and the command the human would run, prepared by the core and never written by the model. `factory gm proposals` lists them and `factory gm dismiss` dismisses one; a dismissed proposal stays dismissed for the same item and the same records, and a plan over its budget becomes a proposal of the kind `budget`. The General Manager holds no key, writes only into its own folder, and nothing of it is acted on by the factory.
- **A second frontend** of the command center in React and TypeScript, served at `/next` beside the old one (ADR-0017, UI.0); plans, teams, reviews and proposals are read resources of the contract, shown by both frontends.
- **The follow-ups of the live demonstration:** #115 (a dismissed proposal stays dismissed, budget proposals, every name of the owner's keys refused, the field `utterance` removed), #116 (the answer of a role read tolerantly with strict meaning, one corrective retry, failed answers kept, a plan run never aborted by a role, a preflight of the role keys, the cost of role runs) and #117 (pytest's own exit code in the shipped `verify-trusted.yml`, a finding without a path, the retry of a form problem).

### Where it was shown

- VR-017, 8 Dec 2026: the command center, the assistant and the agent's own Windows user, in use against `trusscalc`. Passed with open points: no automated check of the read-only boundary in a browser; the Docker mount of the agent's clone refused.
- VR-018, 10 Dec 2026: the registry and the portfolio with two real projects, `factory serve` over both. Passed with open points: the header line of `projects list` and `portfolio`, the columns doctor and init empty until `doctor` had run (both fixed since), an approval by click while two projects are served not shown.
- VR-019, 13 Dec 2026: the acceptance tests AT-1 to AT-11 of the agent's push credential against the rulesets of the repository. Passed with deviations from RC-011, recorded as RC-014: the OAuth token of `gh` instead of a classic token, a third ruleset; the machine account could merge after an approval of the owner, which `AGENTS.md` forbids and GitHub does not.
- VR-020, 12 Dec 2026: TASK-0005 of `trusscalc` from an intent to a merged change. Passed with findings, all fixed in #80 before the record; the owner's active time per task not measured.
- VR-021, 16 Dec 2026: a plan of three tasks of `trusscalc` from an intent to three merged changes, with grade 1 approvals and merges by the core, six reviews, a budget pause with a proposal of the General Manager, a correction attempt after a failing verification and the owner's decision on a contradiction built in on purpose. Passed with findings: seven defects fixed by #116 and #117 before the record, and the open findings below; fail-closed held at every defect.

### Known open

- **The open findings of VR-021**, for a follow-up package: a run replaced by a restart still waits for approval in the inbox, in `Next:`, in `plan status` and as the top proposal of the General Manager; the reason of an agent that produced no package is not recorded; the budget estimate counts reviews as minutes only, not as cost; the secret filter of the output redacted a branch name; `gm proposals` says nothing waits while a blocker waits; a merged task shows `verified` instead of `approved`; `session status` does not name the plan.
- **Six roles of the catalog are not yet built:** Architect, UX/UI Designer, DevOps/Release, Performance Engineer, Accessibility Reviewer and Technical Writer. The rules that select them exist and `factory roles` marks them "not yet".
- **The command center was not inspected in VR-021** (IR-032 to IR-034): its evidence is the unit suite and the browser checks. The new frontend holds UI.0 only; UI.1 to UI.4 of the roadmap are a draft, and ADR-0018, actions from the browser, is proposed and not accepted.
- **The owner's active time was not measured**, in VR-020 nor in VR-021; the KPI baseline of v0.2 stays a draft with its blanks.
- **Non-Python projects** stay a step of their own (B.2b); CR-020 is unchanged.
- **Still open from v0.2.0, checked against `main`:** the open points of VR-015 (a rejection in a session, an end by time or by count, the gate refusing a bad session approval were not shown live); ADR-0014 keeps variant C, variant A is deferred; ADR-0011 is proposed, one person operates the factory; BL-1, no regular procedure for a lost or stolen human key; keys, the token of the agent and the secrets of a project repository are made by hand; the clone of the development agent cannot be mounted into Docker Desktop, the agent copies its tree into the container; the guides of the setup describe the setup by hand of stage A. Closed since v0.2.0: the cells "Proposed, not in force" of RC-005 to RC-009 and the empty approval table of the RC-005 draft.

### What this release changed

- Version `0.3.0` in `pyproject.toml`; this entry; the report of the release.
- The README, `ARCHITECTURE.md`, `GLOSSARY.md` and the map of the documentation describe v0.3: several projects, intents and drafts, plans and sessions with a plan, grades and correction attempts, roles, role runs and reviews, the General Manager, and the new commands.
- No change to code, tests, schemas, workflows or shipped files. Records of approval and verification, change records and accepted decision records keep their wording.

## v0.2.0 – 8 Dec 2026

Stage A.1: operating the factory with less effort. Still a prototype; the report of the release is [docs/releases/v0.2.0-report.md](docs/releases/v0.2.0-report.md).

### What stage A.1 adds

- **A command center in the browser**, local and read-only: `factory serve` shows what waits for the human, the stages of every task, the records as a timeline, the agents and the costs; a traffic light with its reason; a palette and an address for every selection; a mock mode with example data that needs no project, no key and no network (RC-003, RC-006, RC-007, RC-008). Passed checks of the records are kept in a local cache; a stream of events tells the page to fetch again; `factory graph` reads a graph of the code that Graphify wrote; `factory export --public` writes a static snapshot of an open project.
- **Sessions** (RC-005, ADR-0013): `factory session open` asks the passphrase of the human key once and makes a session key under a signed policy of the project, for at most four hours and ten approvals. The approvals and rejections of the session are signed with that key, the gate checks grant, policy, time and count, and `factory session close` ends it. While a session is open, the command center approves or rejects a change with a confirmed click; without one, every action stays a command as text.
- **An assistant** in the tab `Ask` of the command center (RC-009, ADR-0012): a question is answered by a model of the provider from the factory's own reading functions, with an API key of its own and a spending limit set at the provider. It reads, explains and moves the view; it approves, signs and writes nothing, and works only for a project that is `open` or named by the human.
- **`factory init`** (RC-010, ADR-0014): one command turns a GitHub repository with a local clone into a factory project. It plans every step of `github-and-ci.md` 7 and 8, writes the missing files, commits them signed with the human key, pushes or opens a pull request on a protected `main`, creates the records branch and sets every setting of GitHub through the `gh` login of the human, each change shown and confirmed, read back afterwards and never lowered. `--dry-run` shows the plan and changes nothing.
- **The coding agent under a Windows user of its own** (D-5 of RC-003): the development agent works in a clone of its own without the keys, the configuration or the `gh` login of the human; `AGENTS.md` names the rule.
- **`factory doctor`** says whether the two API key variables are set, whether an ssh-agent holds keys, and reads every setting of the baseline; `factory init` sets the two that are settings.
- **Entry documents** for a newcomer: the README with a quickstart, `ARCHITECTURE.md`, `GLOSSARY.md`, `CONTRIBUTING.md`, the handbook of the command center; the schemas of the records ship with the package.

### Where it was shown

- Sessions, live on the reference project: TASK-0004 of `trusscalc` approved in a session from the command center and merged with the gate passing (VR-015, passed with open points).
- `factory init` on a fresh public repository to READY, and on the reference project with no planned change (VR-016, passed with findings; the four findings are fixed in this release).
- The command center, the assistant and the isolation of the agent have no verification record of their own; their tests are in the unit suite and in the browser checks.

### Known open

- The open points of VR-015: a rejection in a session, an end by time or by count, and the gate refusing a bad session approval were not shown live; the record does not say whether the approval came by click or by command line.
- ADR-0014 keeps variant C: a command that signs runs only from a clean checkout of `main` of the factory; variant A, a release verified against an approved digest, is deferred to a change request of its own.
- ADR-0011, a second human contributor, is proposed and not accepted; the factory is still operated by one person.
- BL-1: no regular procedure for a human key that is lost or stolen; the re-keying of 6 Dec 2026 was a recorded exception.
- The command center shows what the core delivers and nothing more; the deferred views and ideas of [command-center-backlog.md](docs/07-optimization/command-center-backlog.md) are for v0.2.x.
- The rows RC-005 to RC-009 of `changes.md` still carry the words "Proposed, not in force" in their text although each row is approved, and the approval table of the RC-005 draft is empty; only the human changes them.
- The clone of the development agent cannot be mounted into Docker Desktop under the agent's Windows user (the files are shared with the rights of the user who runs Docker Desktop); the agent copies its tree into the container instead.
- Keys, the token of the agent and the secrets of a project repository are still made by hand.

### What this release changed

- Version `0.2.0` in `pyproject.toml`; this entry; the report of the release.
- A task whose latest blocker was decided `abandon` no longer asks a new approval of its states in the inbox and no longer says "needs you" in the workflow (FR-146, FR-150).
- The README, `ARCHITECTURE.md`, `GLOSSARY.md`, the map of the documentation and the handbook of the command center describe v0.2: sessions, the assistant, `factory init`, and the two `POST` routes of the server.
- Records of approval and verification, change records and accepted decision records keep their wording.

## v0.1.0 – 30 Nov 2026

The first release: stage A, the walking skeleton. A prototype, not a finished engineering organisation.

### What stage A does

- One requirement goes through the whole chain by command line: frame, requirement, task and acceptance tests; approval of the task; work order; a coding agent in a job of GitHub Actions; independent verification; evidence; approval of the change; merge.
- The acceptance tests are approved before the agent starts. A change that touches them, or what the verification executes, is not accepted.
- The verification runs from the default branch of the project, and its result is attested by the platform. The factory and a gate in the project repository each check approval and evidence before a merge.
- Every step is a signed record on a separate branch of the project repository: approvals, rejections and decisions with the human key; work orders, run records, evidence and blockers with a recording key.
- A run that does not finish, a failed verification and a verification that cannot be executed end in a blocker that the human decides.
- Two adapters behind one contract: Claude Code, and a test adapter that calls no model.
- Fifteen subcommands of `factory`, each with fixed exit codes, a line `Next:` and a JSON form.
- A change by the human outside a task (an owner change) goes through the same gate.

### Where it was shown

The verification records VR-009 to VR-014 in `docs/02-requirements/verification.md` hold the details.

- With the test adapter, three passes on the same approved states, from two fresh clones, each to a merge (VR-014).
- With Claude Code on the reference project, a truss calculator: two tasks merged, one run with a turn limit of 1 ended in a recorded blocker (VR-014).
- Twenty-one integration tests with real runs of the agent, among them a second start, a time limit, an unknown model and a revoked credential (VR-011).
- A change with forged evidence refused by the gate, and a change whose base had moved refused by the tool and by the platform (VR-009).
- The rules of a project repository read and checked through the API of the platform (VR-010, VR-013).

### Known limits

- Operating effort is high: over an hour to set up a project by hand; a passphrase for every approval, rejection and decision; several steps in Git and on the pages of GitHub. The human time was not measured.
- No agent roles besides the implementing agent and the verification. The human writes requirement, task and tests.
- The agent has no shell and cannot run a test. A failed verification is not fed back to it; a retry is a new run after a human decision.
- No graphical interface, no automated project setup, one task and one run at a time.
- One project type, GitHub only, Claude Code as the only real agent.
- Replacing the files the factory ships to a project needs a recorded exception in every project (ADR-0008).
- Open: no single command reproduces a merged state (QR-001); a project cannot be reset; a right passphrase was refused twice and the cause was not found (F1, VR-012); the check of the provider's terms for unattended use of a subscription token (VR-014).
- The gate still reports a failed call of `gh` without its endpoint and method (finding O-30); the tool itself does since this release.
- The specifications are drafts, several of them not reviewed; their status lines say which.

### What this release changed

- Documentation only, besides the version: no change to code, tests, schemas, workflows or shipped files.
- `README.md` rewritten for readers who do not know the project.
- `LICENSE` (MIT) and this file added; version `0.1.0` in `pyproject.toml`.
- Neutral wording in the documents: "the human" for the person who approves and decides. Identifiers that carry the word "owner" are unchanged.
- The constraints C1 to C9 of the vision and the requirements that named their source now say "external constraint"; C2 and C7 say what was suggested and foreseen from outside, not what the project does; the vision records this in its change history.
- Material without a purpose for the public tree was removed.
- Records of approval and verification, change records, accepted decision records and the rows of the AI use log keep their wording.
- `docs/releases/v0.1.0-report.md` lists what was changed, what was left, and why.
