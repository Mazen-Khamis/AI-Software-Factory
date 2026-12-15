# Report: follow-up of steps B.4 and B.5 (wp/b4-b5-followup)

One branch from `main` after the acceptance of ADR-0020, ADR-0021, RC-016 and RC-017 (#114), one draft pull request with the base `main`, one commit per item, each green on the whole suite in the agent's own container started with `docker run --init`. Nothing is marked ready, approved or merged; no accepted record, no workflow file and no project repository was touched.

## 1. Read first

1. **ADR-0021 is accepted and was not changed.** Its decided points 3 and 4 each end with "Decided, not yet built: a follow-up package builds it." Both are built here; the sentence the owner should put in their place is in section 7.
2. **Check the credential names of your role tables** (`[roles.reviewer]`, `[roles.security-engineer]`, `[roles.general-manager]` in `config.toml`). A role run and the General Manager now refuse, before any request, a `credential` that is `FACTORY_HUMAN_KEY`, `FACTORY_RECORDING_KEY`, `GH_TOKEN`, `GITHUB_TOKEN`, `ANTHROPIC_API_KEY` or `FACTORY_ASSISTANT_API_KEY`, or the path of the human key, the recording key, the session key file of a project or the hosts file of `gh`, by any spelling of the path. A role needs a variable or a key file of its own (SR-053).
3. **A budget proposal names `approve plan`, not a raise.** When the runs and the role runs of a plan have used more than its budget, the General Manager proposes the kind `budget` with the command `factory approve plan PLN-… --project "…"`: raising the budget is the owner's change of the plan file on the default branch, which lapses the approval; the prepared command is the one new signature that follows. The core writes no plan file and signs nothing.
4. **A dismissed proposal stays dismissed** for the same item and the same records: the next `gm run` leaves the candidate out and names the dismissed proposal in the run record (`left_out`). A new record for the same item, for example a new approval of the plan or a new run of the task, is a new proposal.
5. **One observation outside the items:** `factory.role_runs` cannot be imported before `factory.cli` (`role_runs` → `cli.output` → `cli/__init__` → `app` → `commands` → `general_manager` → `role_runs`). The suite passes because earlier test modules import the command line first; `python -c "import factory.role_runs"` fails on `main` too. Not changed here; a small package could move `SECRETS` out of `factory.cli.output`.

## 2. What was built and how to run it

| Item | Commit | What | Run |
| --- | --- | --- | --- |
| 1 | `B.4 follow-up 1` | `general_manager.still_dismissed`: before the request, every candidate a dismissed proposal already names for the same project, kind and evidence links is left out, with `why: dismissed as PRP-… on <time>: the same item and the same records` in the run record; when nothing is left no request is sent and the run ends `nothing_to_propose` | `factory gm run`, `factory gm dismiss PRP-…`, `factory gm run` again: the item is not proposed again; `factory gm proposals --all` still shows the dismissed one |
| 2 | `B.4 follow-up 2` | `general_manager._budget_exceeded`: for every plan of a readable project the plan is read at the head of the default branch, `plan.used_budget` (run records and role run records of the plan, ADR-0020 point 6) is compared with its budget by `plan.over_budget`; over it, a candidate of the kind `budget` with the fact (the text of `over_budget`, the count of role runs, that a raise changes the plan file and needs one new signature), `since` the latest role run, the links to the plan and its latest approval, and the command `approve plan PLN-…` | `factory gm run` on a registry with such a plan; `factory plan status PLN-…` shows the same numbers |
| 3 | `B.5 follow-up 3` | `role_runs.forbidden_credentials(*key_files)` and `role_runs.names_the_owner`: the six variables, the hosts file of `gh` (`GH_CONFIG_DIR`, else `%APPDATA%\GitHub CLI` on Windows, else `$XDG_CONFIG_HOME/gh` or `~/.config/gh`) and the key files given, each as written and as the resolved path (`os.path.normcase`); `commands._forbidden_credentials` adds the session key file of the project, and for the General Manager of every registered project | `factory plan run` with such a credential: "no review by the Reviewer: the credential … names the owner's own key or login"; `factory gm run`: refused before any request |
| 4 | `B.4 follow-up 4` | the field `utterance` removed from `proposals.schema.json` and from `core-mapping.md`, with the stale rows of the removed utterance resource (`postUtterance`, `utterance.changed`, `utterance.*`); M-16 reworded | `python -m pytest tests/unit/test_command_center_contract.py tests/unit/test_gm_center.py` |

Tests: `tests/unit/test_general_manager.py` (items 1 to 3: one test for the dismissal, one for the budget proposal with the proof that nothing is signed, one test per forbidden name for the General Manager), `tests/unit/test_roles.py` (item 3: one test per forbidden name for a role run; the names and the helper `owners_name` live there), `tests/unit/test_plan_run.py` (the helper `project_with_plan` takes `cost_usd`).

## 3. Decisions taken

1. **The identity of an item** (item 1) is the project, the kind and the set of evidence links (task, run, record, plan, control, …), not the fact text: the fact of a review may grow with a new finding while the review record is the same, and the age in the request changes every run. Two candidates that differ only in a record are two items, as the owner decided.
2. **Dismissed candidates stay counted.** The run record keeps `candidates` as the number the core found and names every dismissed one under `left_out` with the proposal and the time of its dismissal, so the audit shows why the General Manager was silent on it.
3. **The budget candidate uses `over_budget` as it is** (minutes or cost, FR-182), because the role runs count toward both and the decided point speaks of the cost the role runs used. A plan within its budget is not proposed, also not at 90 per cent: the portfolio does not say what "near" is, and a wrong threshold would be a decision of the agent.
4. **Evidence of the budget candidate: the plan and its latest approval.** With item 1 this gives the owner's rule for free: after the raise and the new `approve plan` the latest approval is a new record, so a dismissed budget proposal does not silence the raised plan.
5. **A plan file that is not a plan stops `gm run`** with the `ArtifactError` of `plan.read_plan`, which names the file, instead of a silent skip: swallowing it would hide a broken plan behind a quiet run.
6. **Paths are compared as written and as resolved** (item 3), case folded on Windows, so `..`, a different drive letter spelling or `~` does not slip a forbidden file past the check; the names of variables are compared as written.
7. **The General Manager forbids the session key files of every registered project**, not of the folder it is called from: it belongs to no project, and the owner's registry is what it reads.
8. **The stale mapping rows went with the field.** `core-mapping.md` still listed `postUtterance`, `utterance.changed` and the fields of `utterance` although #113 removed the resource; a mapping of fields that do not exist maps nothing, so the rows were removed with the field. The design documents `ux-blueprint.md` (the Cloud panel) and `decisions-and-risks.md` (P-8) still describe utterances and were left alone: they are the record of the earlier proposal, not the contract.
9. **One duplicate test row removed:** the General Manager's refusal of `FACTORY_ASSISTANT_API_KEY` moved from the parametrised access test into the new one-test-per-name test.

## 4. Uncertain or not done

- **A proposal whose fact went away is not marked `done`** (the remaining risk "stale advice" of ADR-0021 names it for `gm proposals`); as in the night packages, nothing marks it. Dismissal is the owner's way to silence it.
- **The budget raise itself is by hand:** edit `plans/PLN-….yaml` on the default branch as an owner change, then `factory approve plan PLN-…`. The proposal says so in its fact; the command center shows the same text.
- **`core-mapping.md` still has a row `dismissProposal`** with "no handler in command center v0", although #113 removed the operation from `openapi.json`; not an item of this brief, left for the owner.
- **The import cycle of section 1, point 5** is not fixed here.
- **No live request to a model provider** was made in this package; every test uses the test role adapter.

## 5. Checks (agent's own container from `.devcontainer/Dockerfile`, started with `docker run --init`)

| Commit | Whole suite | actionlint | `make_gate_script.py --check` | `check_packages.py` | `check_protected_files.py origin/main HEAD` |
| --- | --- | --- | --- | --- | --- |
| 1 | `1877 passed, 15 skipped in 477.95s` | ok | ok | ok | no finding |
| 2 | `1878 passed, 15 skipped in 493.96s` | ok | ok | ok | no finding |
| 3 | `1899 passed, 15 skipped in 467.13s` | ok | ok | ok | no finding |
| 4 | `1899 passed, 15 skipped in 478.71s` | ok | ok | ok | no finding |

## 6. Diff size

`git diff origin/main --shortstat` at the commit of item 4: 11 files changed, 264 insertions(+), 49 deletions(-); of them 190 insertions and 49 deletions in the nine files of code, tests and specification, the rest this report and the AI use log. Pull request: https://github.com/Mazen-Khamis/AI-Software-Factory/pull/115 (draft, base `main`).

## 7. The sentence for ADR-0021 (item 5)

ADR-0021 is accepted and was not changed. In "Decided by the owner, 15 Dec 2026", the owner should replace, in point 3 and in point 4, the sentence

> Decided, not yet built: a follow-up package builds it.

with

> Built by #115.
