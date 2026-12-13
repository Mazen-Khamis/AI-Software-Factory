# Development Workflow

Status: Version 1.0, 24 Nov 2026. How the factory itself is developed in this repository. The rules that must hold are in [rules-from-requirements.md](rules-from-requirements.md); this file says how the work is done. Coding agents read it through [AGENTS.md](../../AGENTS.md).

## 1. Who does what

| Role | Who | Does | Never |
| --- | --- | --- | --- |
| Human | the one person who approves and decides | Decides; approves requirements, changes and decision records; records manual verifications; merges every pull request; the human's own changes reach `main` through pull requests too | – |
| Coding agent | Claude Code, Codex or any later tool, as the Windows user `factory-agent` on the human's machine, with its tests in a container of its own | Writes code, tests and documents from a prompt, on a branch `wp/<topic>` of a work package; pushes that branch with the credential of the machine account and opens a draft pull request (ADR-0015; since 13 Dec 2026) | Pushes `main`, `factory-records`, an `owner/*` branch or a workflow file; approves, marks ready or merges a pull request; changes `approvals.md` or `verification.md`; accepts a decision |
| Assistant | Claude in claude.ai | Writes specifications, plans and prompts; reviews pull requests (section 3, step 8); writes parts of the code when the human asks | The same as the coding agent |
| Second reviewer | another AI tool, chosen by the human | Reviews documents and decisions on request | – |

Everything any AI writes reaches the default branch through a pull request that the human merges.

**Credentials.** A coding agent works in the devcontainer without access to the human signing key, the recording key of the factory, or any credential that permits privileged operations on a repository. The devcontainer mounts no SSH keys, and forwarding of the SSH agent and of Git credentials from the host is switched off. The agent commits on its branch without signing. Since 13 Dec 2026 (ADR-0015, VR-019) it holds one credential of its own: the OAuth token of `gh` of the machine account, kept in the credential store of Windows of the user `factory-agent`, scopes `gist`, `read:org` and `repo`, without `workflow`, a collaborator of the repository of the factory only; with it the agent pushes its `wp/*` branches and opens draft pull requests, and nothing else. What it must not do, GitHub refuses by the rulesets of section 5 where it can; the rest, approving, marking ready and merging, rules 5 and 11 of `AGENTS.md` forbid. Signing, approving and merging are done by the human outside the agent's session (ADR-0005). Every session in which an AI changes the repository gets an entry of the AI use log: since 13 Dec 2026 one file under [docs/ai-use-log/](../ai-use-log/), named by date and branch, with the five fields rule 7 of `AGENTS.md` names; [docs/ai-use-log.md](../ai-use-log.md) is the frozen archive of the entries before, and `python tools/ai_use_log.py` prints both as one table. One file per branch, and no index of the reports, so that parallel branches never have to change the same file (two agents work in parallel since 13 Dec 2026).

**Two working copies** (added on 28 Nov 2026 on the human's decision, written by the coding agent, not reviewed). The repository is cloned twice on the human's machine, and each clone has its own Python environment:

| | Human's clone | Agent's clone |
| --- | --- | --- |
| Folder | `AI-Software-Factory` in the home folder of the human | `AI-Software-Factory` in the home folder of the Windows user `factory-agent` (since 5 Dec 2026, D-5 of RC-003; before that `AI-Software-Factory-agent` next to the human's clone) |
| Branch | always `main`; only `git pull` and the human's own commits | the branches of the work packages |
| Python environment | `venvs\factory`, installed from the human's clone | `venvs\factory-agent`, installed from the agent's clone |
| Scripts of `tools\owner`, recording key, human key | here only | never |
| Coding agent | never works here | works here only |

The reason is a finding of 28 Nov 2026: with one working copy, a script of the human ran the uncommitted code of a work branch the agent had checked out, and wrote a record that `main` could not read. Two guards keep the separation from resting on discipline alone. `tools\owner\factory-env.bat` and every script under `tools\owner` that takes a key, and `merge_owner.py`, which takes none but merges, refuse unless the checkout they lie in is on `main` (a detached HEAD is refused) with nothing uncommitted; the scripts also refuse when the Python environment takes the package `factory` from another folder. And rule 9 of `AGENTS.md` binds every coding agent to its own clone. The guards compare with the local `main`; they do not ask GitHub whether `main` is up to date.

## 2. Work packages

The work of a stage is cut into work packages under [docs/06-backlog/](../06-backlog/). Each package names:

- the requirements it fulfils, by ID;
- the specification it implements, if any;
- the tests that show it, and for each the requirement it verifies;
- what is out of the package.

A package is small enough for one pull request. A package that grows is split, not stretched.

## 3. From package to merge

1. **Branch.** One branch per package, named `wp/<NN>-<short-name>`, for example `wp/02-record-formats`, made from the current default branch.
2. **Specification first.** If the package needs a specification that does not exist, it is written and reviewed before code is written.
3. **Tests first.** The tests of the package are written before or together with the code. Each test names the requirement it verifies (section 4).
4. **Code.** Small commits with messages in English that say what changed and why.
5. **Locally green.** All tests pass in the devcontainer before the pull request is opened.
6. **Pull request.** The agent opens it as a draft with its own credential (ADR-0015, point 4); the human marks it ready after reading it. GitHub would let the author mark it ready and, once the human approved it, merge it (AT-4 and AT-6 of VR-019); rule 5 of `AGENTS.md` forbids both. Title: the package. Description: the requirements covered, the tests added, what is open, and every point where the specification was unclear and the reading chosen.
7. **CI.** The workflow `tests` runs on every pull request (section 5).
8. **Review.** The assistant reviews the pull request against the specification and the requirements: it reads the branch when the repository is attached to its session, otherwise the human gives it the diff. The human puts the findings into the pull request and decides. A change that touches only wording of documents, with no requirement, decision or code affected, may be merged without this review.
9. **Merge.** The human merges only a pull request whose checks are green and whose review findings are resolved or accepted.
10. **Verification records.** Requirements verified by inspection, demonstration or measurement are recorded by the human in [verification.md](../02-requirements/verification.md). Until the tool of section 4 exists, the human also records there, for each merged package, the commit, the CI run, its result and the requirement IDs its tests name; this is an interim record, because the report of a CI run is kept by GitHub for a limited time only.

A package is done when it is merged, its tests pass on the default branch, its manual verifications are recorded, and the documents it affects are updated.

## 4. Tests name their requirement

The overview of the requirements says: the test names the requirement ID, the run names the commit, and the test report is the evidence. In this repository:

- A test that verifies a requirement carries the marker `@pytest.mark.req("FR-007")`; one test may name several IDs.
- A test that verifies no requirement by itself, for example of a helper, carries `@pytest.mark.support`.
- A test without either marker fails the run. Both markers are registered in `pyproject.toml`, and a small hook in `tests/conftest.py` checks at collection that every test has one of them and that every ID given to `req` has the form of a requirement ID.
- CI writes a JUnit report. Together with the commit of the run it is the evidence of the requirements the tests name; the tool that turns it into verification records is a later package.

## 5. CI of this repository

- One workflow, `tests`, on every push to a branch and on every pull request: it installs the package with its development dependencies in the image of the devcontainer and runs pytest with the JUnit report.
- A second job, `protected-files`, detects a pull request that changes `docs/02-requirements/approvals.md` or `docs/02-requirements/verification.md`, or sets a decision record to "accepted", and fails. The human makes these changes in pull requests from their own branches `owner/<topic>`, on which `protected-files` is red by design. `protected-files` is informative only: it is not a required check of the ruleset below, so its red does not stop a merge; the human reads it before merging (rule 4 of [rules-from-requirements.md](rules-from-requirements.md); section 7).
- A pull request that changes a file under `.github/workflows/` is marked by `protected-files` for the human's attention, because it could change the checks themselves.
- No secret is used by the CI of this repository.
- **The rulesets** (`main` added on 9 Dec 2026 on the human's finding; `agent-branches` and `agent-wp-no-force` on 13 Dec 2026 with ADR-0015 and VR-019; written by the coding agent, not reviewed). `main`: every change reaches it through a pull request with one approval, stale approvals are dismissed by a new push, the approval of the most recent push is required, the check `tests` must pass, no force push, no deletion; the repository admin may bypass for pull requests only, so the human merges his own pull requests, which nobody else approves, and a direct push to `main` is refused for the human too (AT-11). `agent-branches`: every branch except `wp/**` and `main` is the human's alone (restrict creations, updates and deletions, block force pushes; bypass for the repository admin). `agent-wp-no-force`: on `wp/**` no force push (bypass for the repository admin); the agent may create and delete its own `wp/*` branches (accepted risk, open point 1 of ADR-0015). So `tests` stops a merge and `protected-files` does not; the human's own changes come through pull requests from branches `owner/<topic>`; and an approved pull request of the agent could, as far as GitHub is concerned, be merged by the machine account, which rule 5 of `AGENTS.md` forbids.
- Among the tests that `tests` runs are the document tests: every relative link resolves (`tests/unit/test_references.py`), the protected files are untouched (`tests/unit/test_protected_files.py`), and no tracked text file holds a merge conflict marker (`tests/unit/test_conflict_markers.py`). The last one follows a finding of 9 Dec 2026: the markers of a conflict in the index of the reports reached `main` through a merge of `main` into a work branch, and nothing caught them. A file that quotes markers on purpose is listed in that test with its reason.

## 6. Dependencies and environment

- The supported environment is the devcontainer (IR-043). The coding agent works inside it.
- One command installs the packages everywhere: `python -m pip install -e ".[dev]"`. The devcontainer runs it when it is created, CI builds the same devcontainer, and the human runs it in their own environment after a pull that changes `pyproject.toml`. `python tools/check_packages.py` compares an environment with `pyproject.toml` and names what is missing; it needs no network. The devcontainer runs it at every start and installs again only if it finds a difference, so a start without network works while nothing is missing; a test runs it with the suite.
- A new dependency is added only with a reason in the pull request, with a lower version bound in `pyproject.toml`, and with a licence that allows use in this project.
- Generated files are changed through their source and their generator. Files that are maintained by hand, including a schema that is itself the definition, are edited directly. The schemas under `schemas/` are generated by `tools/make_schemas.py` for now.

## 7. Limits of this workflow

- `protected-files` cannot tell a pull request of the human from one of an agent, and the pull requests it flags are, by design, the human's own, so it cannot be a required check while the ruleset has no bypass; it stays informative (section 5).
- The rulesets are settings on GitHub. No test of this repository reads them back; `factory doctor` checks the rulesets of a project, not of this repository. The acceptance tests of ADR-0015 ([agent-push-setup.md](agent-push-setup.md), section 7) are the check, repeated by the human after every change of a ruleset.
- The agent's credential is a bearer token without expiry: the OAuth token of `gh` of the machine account (ADR-0015 decided a classic token of at most a year; VR-019 recorded the deviation, RC-014 proposes the wording). Whoever reads the credential store of the Windows user `factory-agent` can push `wp/*` branches and open pull requests until the human revokes the token under Authorized OAuth Apps or removes the collaborator. What such a person cannot do is bounded by the rulesets, the scopes and the collaborator role of one repository, and the human reads every pull request before it is merged.
- The devcontainer is not a security boundary against the human's machine. The rule on credentials in section 1 keeps privileged credentials out of the agent's reach; it does not isolate the agent from everything else on the machine.

## Open

- Whether `protected-files` could become a required check after all, which would need a way for the human's own changes of the protected files to pass it.
