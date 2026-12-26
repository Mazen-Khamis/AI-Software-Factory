# C.2-P6: browser actions and the wording of the public view

Branch `wp/c2-p6-actions-wording`, from `5fb62b1` (v0.4.0). Fixes #150 (W9, W10, W12). Sources: FR-166, FR-174, FR-181, FR-190, FR-192, FR-194, IR-035, SR-055, SR-056, ADR-0018, ADR-0022.

## 1. Read first

1. **Approving a plan draft in a session needs two words in the policy: `plan` and `states`.** The gate counts the owner commit of a draft only if the policy lists `states` (ADR-0022, decision 1). Before this package the core signed, pushed and opened the pull request under a policy with `plan` alone, and only the merge was refused. The core now refuses first, with `outside_policy`, and nothing is signed. `merge_rule.py` did not change.
2. **A plan without an estimable cost cannot be approved in a session.** While no earlier run of the project reported a cost, the core writes `cost_usd: null`, and the policy rule of SR-056 refuses it. See the question in section 4.
3. **The new route names both the draft and the plan:** `POST /v0/projects/{project}/drafts/{task}/plans/{plan}/approve` (`approvePlanDraft`). The server chooses nothing; the core refuses a draft that holds another plan. The answer is a job (202), because the core waits for the checks on GitHub.
4. **Which control applies to a change comes from the inbox of the core**, not from a rule of the page.
5. **Found, not fixed:** an event of the server closes an open confirmation dialog (section 5).

## 2. What was built

- **W9.** `Change.tsx` (`ChangeActions`): approve, reject and merge side by side, used by the inbox (Overview and Decisions) and by "Act on the run" of a project. A control that does not apply is disabled with its reason, tied to the button for screen readers. The dialog names task, run, head, evidence, approval, session, policy clause and command. Approve and merge stay two operations with a dialog each. `Act` has a new property `blocked` for such a reason; other packages can use it.
- **W10.** The read-only page shows no command, action, folder, registry path or word about the terminal; empty and error states are worded for a visitor. The export already removed `command`, `commands` and `next`; the fields stay, null, so the answers conform to the contract. New: a command or a local path inside a text of the project becomes `[a command]` or `[a local path]`.
- **W12.** The resource `draft` has a new field `plan` (goal, tasks with their allowed paths, budget, attempts, team; null for a single task). `PlanDraft.tsx` shows it and approves it. The intent screen leads there and no longer offers a plan as one task. If the policy names plans and not this one, the refusal reads "the policy does not list the plan PLN-… in plans; nothing was signed"; the dialog also shows the plans the policy covers.
- Contract: openapi.json, contract.md, the schemas `draft` and `job`, the fixtures `draft.plan` and `action.*.approvePlanDraft`; the mock answers the plan draft for `TASK-0008`.

To try it: `factory serve --mock`, then `#/projects/trusscalc/drafts/tasks/TASK-0008` and `#/projects/trusscalc`.

## 3. Decisions

- Outside the owned files, kept small: `application/plan.py` (the check of point 1), `application/drafts.py` (the field `plan`), `jobs.py` (the seventh long operation), `server.py` (one word of a comment), and Draft, Plans, Project, Session, Overview, Intent, App, shared and drafts of the page.
- The export prefers to remove too much: "the factory run ended" in a text of the project also becomes "the [a command] ended".
- A test compares the subcommands the export knows with those of the command line. A new subcommand (P11, `factory ship`) must be added to `SUBCOMMANDS` in `export.py`, or that test fails.

## 4. Questions for the owner

- **May a session approve a plan whose cost is not estimable?** Today it may not: the first plans of a new project need the terminal. Options: (a) keep it; (b) let the policy allow such plans, bounded by minutes. (b) changes the policy format, the core and the gate, and needs a decision record. Recommendation: (a) for now, because the budget per plan is the bound the owner signed.

## 5. Uncertain or not done

- **An event of the server closes an open dialog.** `useResource` goes back to "loading" on every refresh, so the screen is drawn anew and the dialog, with a typed reason or the answer of the core, is gone. A probe in the DOM tests confirmed it. It is older than this package, it affects every dialog, and it will happen more often once P5 sends more events. Proposal for P5: keep the data shown while it is read again, and do not refresh while a dialog is open.
- `approveDraft` waits for GitHub as well but still answers without a job, as C.1d built it.
- The approval names the draft and the plan, not the head commit the page showed. A redraft between reading and clicking would be approved as it then stands; this holds for `approveDraft` too.
- After the approval the draft branch is deleted, so the draft page then says that there is no such draft.
- The approve, pause and resume buttons of a plan in Plans are not yet disabled by the state of the plan (Plans.tsx belongs to P4).
- The script inside the exported `index.html` still holds the texts of the actions as code. They are not rendered; the tests check the answers, the markup and the rendered page.
- No screenshots: the container has no browser, and nothing was to be installed. The states are covered by DOM tests only.
- The end-to-end test uses the fake of GitHub and runs the core in the process of the test; the live run is VR-023.

## 6. Checks

All in the agent's own container.

| Check | Result |
| --- | --- |
| `python -m pytest -q -n 6` | 2284 passed, 15 skipped, exit 0 (main: 2262 passed, 15 skipped). Afterwards only the docstring of jobs.py and this report changed; test_jobs.py and test_plan_draft_approval.py were run again: 18 passed |
| `npm run build`, `npm test` | built; 245 passed in 7 files (main: 106 in 6). A second build leaves dist unchanged |
| `actionlint` | exit 0 |
| `tools/make_gate_script.py --check` | ok, exit 0 |
| `tools/check_packages.py` | ok, exit 0 |
| `tools/check_protected_files.py origin/main HEAD` | no finding, exit 0 |

Shown red first: with `application/plan.py` of main, the case "policy without `states`" of test_plan_draft_approval.py fails with `merge_refused` instead of `outside_policy`. The other tests were written with the code and not run against main.

## 7. Diff size

About 1,180 lines added and 100 removed in 47 files. The source without tests and dist is about 220 added and 70 removed; the rest is tests, the contract with its fixtures, and this report. It is over 400 lines because the issue holds three points and a new route needs its schema, OpenAPI entry and fixtures.
