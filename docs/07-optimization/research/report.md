# Technology Scouting for Stage A.1: Report

3 Dec 2026, written by the coding agent (Claude Code). Branch `research/technology-scouting`, from `main` at `0380ff0`, one commit. Not pushed. **Research, not reviewed; proposals for the optimization backlog.** Nothing was built, nothing decided and no requirement changed. This text is also meant as the description of the pull request.

## 0. What the human should read first

1. **The scope of this scouting is wider than the draft of RC-003 on `main`.** Draft 3 keeps the graphical command center in stage C, defers the key that is unlocked once (E-1) and excludes approval without a human decision (E-3). The task names a command center, a speaking assistant, approval by signed policy and a public view as scope of A.1, with a Draft 5 and an RC-005 planned. Everything here assumes those and is a proposal until they are written and approved.
2. **The speaking assistant should not be planned on the subscription.** The provider's pages name the subscription login for ordinary use of its own applications and an API key for programs that developers build. That touches ADR-0007, which names subscriptions only. What the pages do not say is listed in section 4.
3. **The unlocked key has an open security question before any design:** on the machine in use the documented time limit of the SSH agent is reported not to work, and an agent holding the key serves every process of the same user. Experiment 1 in [E-experiments.md](E-experiments.md) is the first thing to run.
4. **Two risks for the path that works today**, both from the provider's documentation: an API key present in a job outranks the subscription token and is billed per token; and `--bare`, which reads no subscription login, is announced as the future default of `claude -p`.
5. **The wording of the provider's terms was read through a tool that returns a digest** for the legal pages and the help centre. Before a decision record rests on them, a human has to read the pages themselves.

## 1. What was done

- Public pages were read on 3 Dec 2026 in eight areas (provider terms; agent orchestration; voice and intent; command center interface; cost and model use; memory and knowledge; verification and trust; management by exception), by five research agents working in parallel, each with the same rules: read only, no cloning, installing or running, a marker on every statement, licences read in the repository itself, no personal names.
- From their notes: a landscape of 50 entries, a ranking of 15 candidates, 15 product ideas and five experiments.
- From the repository itself (`schemas/`, `schemas/cli/`, `src/factory/cli/`, `docs/03-architecture/spec/command-line.md`, `record-formats.md`): what a contract between the core and a command center must carry, as 37 needs in seven groups.
- The files are listed in [README.md](README.md). One row was added to `docs/ai-use-log.md`. No other file changed.

## 2. Findings in short

The [executive summary](executive-summary.md) has them on one page. In one line each:

1. The form of access decides what may be built; the path in CI is documented, the assistant needs an API key.
2. A key unlocked once per session has a documented mechanism, a reported gap on Windows and an open security question.
3. The command center can start from five reading commands that already return JSON with schemas; Graphify belongs behind an adapter.
4. Voice is feasible only in its smallest form (push-to-talk, local recognition, closed tool set), and it never carries an approval.
5. Central agent definitions and memory in the repository are supported by the tools; isolation between agents is not and has to come from separate jobs.

## 3. Decisions I made

The human was not there to answer. These are decisions about the work, not about the factory.

1. **Sub-agents did the reading.** Five in parallel for the areas, one to consolidate the landscape table from the notes. I wrote the other documents myself from their notes and from the repository. I did not open the pages again myself; the markers are those of the agent that read the page.
2. **The working notes are part of the delivery**, under `sources/`, although the task lists seven files. Without them a row of the landscape cannot be traced to its page. I changed them in three kinds of places only: a header that states their status, the removal of two personal names of authors of a paper, and two phrases that described the project.
3. **50 entries in the landscape, 15 in the ranking, 15 ideas**: the upper end of each range. Left out of the landscape to stay at 50, but present in the notes: several hosted speech services, gateways for model routing, zizmor and pip-audit (they are in the ranking), hardware keys, a general policy engine.
4. **Scores are without weights and five is always the good end.** A score is my judgement and so an assumption; the facts behind it carry their own marker.
5. **Where the research and I differ, both are written.** The notes on the interface recommend a compiled frontend first and a frontend without a build step as fallback; the ranking puts the second first because of the supply chain. The notes on management by exception recommend starting the command center as a generated file, not a web application; the scope of the task says otherwise, and the idea is kept as the daily digest. Neither is decided here.
6. **No experiment was run.** One of them installs a third-party package; none belongs on the machine that holds keys without a decision.
7. **Row 61 in the AI use log.** Row 60 is the last one on `main`.
8. **No row for this folder in `docs/07-optimization/README.md`**, because the task allows no other changed file. The table of that file therefore does not list `research/`.
9. **The date of every check is 3 Dec 2026**, the day the pages were read, also where the work continued after midnight.

## 4. What is uncertain

About the provider's terms:

- Whether a self-built assistant for one person that drives the unmodified `claude` binary counts as ordinary use of the subscription. Written nowhere; the provider's page refers such questions to its sales contact.
- What "ordinary, individual usage" means in hours or runs; no absolute limit of any plan is published.
- Which regional version of the consumer terms applies, and whether its sentence against commercial or business use touches this project.
- What the change to programmatic use was that the provider announced and then paused in June 2026, and whether it returns.
- The exact wording of the legal pages, the help centre and the pricing page (read as a digest).

About tools:

- The behaviour of the SSH agent of Windows with a time limit and with per-use confirmation: known from an issue report, not tested.
- Whether one touch of a hardware key is needed per signature of a file.
- Whether a headless run of the coding agent can be made to ignore agent definitions in the project folder.
- Whether `uv tool install` verifies hashes or honours a lock; `pipx` was not checked.
- The licence of Graphify in detail (the repository and the registry differ), its full output format, and its dependency tree.
- The year of many releases (the pages showed day and month), and several licences that were read on a registry or not at all; each is marked in the landscape.
- Capacity of the graph component for some thousand nodes; latency of local speech recognition on the real machine (an estimate, not a measurement); quality in German.
- Prices of hosted services are as shown on 3 Dec 2026 and were not cross-checked.

About the method:

- Pages longer than about 100,000 characters were read only up to that point; "not on the page" can mean "not in the part read".
- Statements marked as assumption about projects that were not opened on the day rest on what the model knew from training and may be outdated.
- I compared the counts of the consolidated landscape and the ten entries its author reported as contradictory or unclear; I did not check each of the 50 rows against the notes.

## 5. Checks

- **Whole unit suite**, in a container of my own built from `.devcontainer/Dockerfile` and removed afterwards, on the tree of this branch: **1199 passed, 15 skipped, 42 deselected** (the integration tests), 10 min 12 s. The 15 skipped tests exist on Windows only or need a recorded bundle that does not exist yet. The executive summary was shortened and this section written after the run; no test reads these files.
- **actionlint 1.7.12** on `.github/workflows/tests.yml` and the three shipped workflows: exit code 0, no finding.
- **`tools/check_protected_files.py origin/main HEAD`** (`origin/main` at `0380ff0`): `protected-files: no finding.`, exit code 0.
- `tools/make_gate_script.py --check`: `ok`. `tools/check_packages.py`: `ok`.
- `git diff --name-only origin/main` names only files under `docs/07-optimization/research/` and `docs/ai-use-log.md`.
- Every relative link of the files of this folder resolves (by a script). The landscape has 50 rows with an address, each with six columns (by a script).
- Not done: no integration test, no call of GitHub, no run of `factory` against a project, no push. No address of the research was opened a second time to confirm what an agent reported.

## 6. What should happen next, as proposals

1. Read the provider's legal pages and decide the form of access of the assistant; if an API key, a change to ADR-0007 is needed.
2. Run experiment 1 before RC-005 is written.
3. Decide whether Draft 5 of RC-003 takes the command center into A.1; the contract of phase 2 is written as a proposal either way.
4. Put the two risks of section 0, point 4, into the findings of the optimization backlog with an identifier.

🤖 Generated with [Claude Code](https://claude.com/claude-code)
