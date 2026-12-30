# No role reads a project that is not open (issue #195)

Branch `wp/sec-role-confidentiality`, package 1 of the run of 29 Dec 2026, on main a6ce9e0. Fixes #195

## Read first

1. A role run, `factory plan run` and `factory gm run` are refused for every project whose confidentiality is not `open`. A level that is missing or cannot be read counts as not open.
2. **A restricted project can no longer work off a plan.** The rules put the Reviewer in the team of every plan, so every plan there is refused. Its tasks can still be run one by one, without a review by a role.
3. **The whole unit suite ran only in CI**, because this machine was short of memory. Merge only when the CI of the pull request is green.
4. The page needs no new build: it shows the state the core gives. There is no action for the General Manager on the page.
5. The jobs in the project's own CI (the Implementer and the drafting job) are unchanged; see the questions.

## Every way to a model provider

| Way | Now |
| --- | --- |
| Reviewer and Security Engineer in `plan run`: from the terminal, from "Start the plan" on the page, or carried on by the server | refused at the start; ended if the level changes on origin while the plan runs; and refused in `RoleRunner.perform`, which every role run goes through |
| `gm run` | such a project is left out and named; if there is no other, the run is refused |
| Other reviewing roles of the catalog | not built; they run nothing |
| Estimate of the budget, selection of the team | the core computes them, no model |
| Assistant of the page | checked the level before; unchanged |
| Implementer, and the drafting job (Analyst, Planner, Test Designer) | in the project's CI; unchanged |

## What changed

- `status.role_refusal` reads the level from the frame at the head of the local default branch, never from a task branch.
- `plan run` checks it before it takes a key, a credential or the lock, and writes no record. The code is `project_not_open`, exit 1. It checks again after every fetch of `main`.
- The state of such a plan is `waits`, with the reason and `can_run: false`. So the page disables the start, the inbox does not offer it, and the server does not carry the plan on. `approve plan` says before the signature that the plan will not run.
- `gm run --json` has the new field `not_open`; the file of the run names the projects as well.
- Specifications: `command-line.md`, `record-formats.md`, `model-provider.md`; the CLI schemas of `gm run` and `plan run`.

## Decisions

- **The state code `waits` is used again** instead of a new one: no change of the page's contract and no new `dist/`. The button says "Nothing of the plan can run now: see its state", and the reason stands in the state above it.
- **A registered project that cannot be read** still becomes a proposal, as FR-188 asks. The core now writes it itself, after what the model ranked; the model hears nothing of it, neither the folder nor the error. ADR-0021, point 3, lets the model rank these too.
- `approve plan` is not refused, because the approval also covers the single tasks.

## Questions for the owner

1. ADR-0020 speaks of "a role run". This package reads that as the roles the core runs, as the decision says. The catalog of the same record also lists the Implementer and the drafting roles, whose jobs send content of a restricted project to a provider too. Shall they stay allowed?
2. ADR-0020 also names an exception, a frame that names the provider. The frame has no such field, so there is no exception. Is it wanted later?

## Open or uncertain

- The level is the one of the local `main`. `gm run` fetches nothing, so a level changed only on GitHub counts there after `factory pull`. `plan run` fetches before it acts.
- The approval of a draft on the page does not say beforehand that the plan will not run; its state says it once the plan is on `main`.
- In the tests the fake of GitHub refuses the start of any task in a restricted project without the protection rules of a private repository. A single task run in a restricted project was therefore not shown.

## Tested

In the container, with throwaway keys, temporary projects and a provider that only keeps requests:

- `test_role_confidentiality.py` (new, 17 tests) with `test_roles.py`: `42 passed`. Afterwards only docstrings of the new file changed.
- The same new tests on the old code: `16 failed, 1 passed`; the one that passes shows that `open` is unchanged. On the old code the role run on a restricted project was performed (`DID NOT RAISE`). With an unreadable level the old code already refused a role run, because it could not read the records.
- Eleven related files (plan, General Manager, Reviewer, carry-on, state): `12 failed, 183 passed`. Eleven failures were one existing test of `test_roles.py`, because the new check came too early; one was a mistake in a new test. Both were corrected and pass in the `42 passed` above. The other files were not run again after the check moved within `RoleRunner.perform`.
- `pytest -k references`: `6 passed`; `actionlint`: exit 0; `make_gate_script.py --check` and `check_packages.py`: `ok`.
- Whole unit suite on this machine: **no result**, stopped for lack of memory. It runs in the CI of the pull request instead.
- The coordinator then ran the 25 files that touch plans, roles and the General Manager: `2 failed, 848 passed, 1 skipped`, and found a third defect in a trial merge. All three are corrected in the second commit: a plan that is not on `main` left no record of its stop, because the new check read it before the key; the new end code was missing in the list of a test; and one sentence named a command without its mark. Afterwards the six files concerned: `286 passed, 1 skipped`.

## Size

About 140 lines added and 35 removed in 15 files, and 235 lines of new tests, beside this report and the AI use log.
