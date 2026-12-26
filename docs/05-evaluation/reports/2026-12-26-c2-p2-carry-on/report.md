# C.2-P2: the server carries on

Branch `wp/c2-p2-carry-on`, on P1, P3, P10 and P6. Fixes #139 (W6, W11, W16, W18). Sources: FR-032, FR-060, FR-179, FR-182, FR-183, FR-190, FR-191, SR-006, SR-055, IR-025, IR-035, ADR-0018, ADR-0019, ADR-0022.

## 1. Read first

1. **While a session of `factory serve --session` is open, the server starts by itself the commands you would type next:** `plan run`, `resume`, `intent TASK --collect` and `factory pull` (new). The server itself approves, decides, merges and resumes nothing. The core checks every step again; within `plan run` it merges approved changes and approves grade 1 changes in the session, as before. Without an open session it only reads, as before.
2. **Which plans go on:** a plan of which a task was started before, that is not held by a pause, its budget or a blocker, and that has something to do. A plan never started stays unstarted. A paused plan stays paused, also after the stop of the server. **A plan that ran weeks ago and was never paused may therefore go on when you open a session;** `factory plan pause` holds it.
3. **The local `main` follows GitHub, forward only:** never a merge, a reset or a stash. What stands in the way is named with a code (changed file, held file, commits of its own, another worktree, no answer).
4. **Every end of `plan run` is one value with a code, a text and the next step** (`End` in `application/plan_run.py`). P9 can write it as a record in one place: `_Work.result` in `plan_work.py`.
5. **The wording of IR-025 and FR-191 does not mention a server that starts the core without a click.** I read them as allowing it (section 4); please confirm.

## 2. What was built

- **W18.** `application/default_branch.py` fetches and fast-forwards `main`: before every step of a plan that starts, grades or merges, otherwise at most every 30 seconds; after `factory merge`; and as the command `factory pull`. A failure of the network, of GitHub or of the agent platform is said once and tried again for ten minutes; before, one unanswered question wrote the blocker `status_unknown`. A change you merged on GitHub yourself no longer ends the plan.
- **W16, W6.** `center/carry_on.py`: one watcher per project of the session. It looks at the branches of the clone every 5 seconds, asks the core what goes on when they moved (`application/carry_on.py`, read only), and starts it through the same plan service and the same jobs as a click. So the page sees its jobs (`resumeRun`, `continueDraft`).
- **W11.** "Continue the draft" on the draft page and on the intent page (`POST …/intents/{task}/continue`). `factory intent TASK` now first takes the result of a job that already ran; before, it always started and paid for a new one. A finished job is collected without a click; a **new** job is started by a click only.
- **Never twice.** `application/alone.py`: a lock of the operating system per project, for `run`, `resume`, `verify` and `plan run`, and per draft. A second process is refused with `at_work`. The lock ends with its process.
- **No endless repetition.** A refusal is not tried again until the records or `main` changed. What can pass by itself is tried again after 30 seconds, then growing pauses up to 10 minutes, twelve times.
- **A pause holds at once (follow-up of the review).** A look at a plan may take minutes, because a review or GitHub answers slowly. The records are now asked again directly before each review, approval, merge, start and request for a correction; a pause, a blocker or the budget written meanwhile ends the plan with its reason. The pause is also checked inside the merge of the core (`merge_change`), so `factory merge` and the script `tools/owner/merge.py` are held too.
- **No planted program runs (follow-up of the review).** When `main` is fetched and moved, Git runs no hook and no `core.fsmonitor` command of the clone, and sees no `FACTORY_*` variable and no credential of a role. The same two switches now hold when the records are read or written (`records_branch.py`), because a test showed that such a command ran at every reading of the records, with the variables of the keys in its environment.
- **Stop.** The watcher ends first, then the sessions, then the plans are paused. After that nothing starts.

To see the rule: `docs/03-architecture/spec/command-line.md`, sections 4.4 and 4.5.

## 3. Decisions

- The server starts `plan run` again when the records show what the plan waited for. A `plan run` that waits on would hold a process for days and would not survive a restart.
- `factory pull` is a command of its own, because the server itself must not call GitHub (IR-025).
- A run of a plan task that you started alone counts as the start of its plan: the records do not tell the two apart. In a session the plan then goes on.
- A session that ends stops new steps. A step that already runs ends by itself, as after a click.
- Files outside my ownership: `runs.py` (a patient `advance`), `application/task.py`, `intent.py`, `change.py`, `recording.py`, `context.py` (small), `records_branch.py` (two switches for Git), `routes.py`, `jobs.py` (the operation `continueDraft`), `adapters.py`, `server.py`, `export.py` (the word `pull`), `cli/app.py`, `Draft.tsx`, `Intent.tsx`, `actions.ts`, `drafts.ts`.

## 4. Questions for the owner

1. **May the server start the core without a click?** IR-025 says the server never signs, never writes a record and never calls GitHub itself; that holds. No approved text says that it may start the core on its own. Options: (a) add a sentence to FR-191, for example "While a session is open, the server continues a started plan, an open run and a finished drafting job without a click; it never approves, decides or resumes a paused plan."; (b) no automatic step. Recommendation: (a).
2. **Should an approved change of a single task outside a plan also merge by itself in a session?** Not built, as asked. Today it needs the click on Merge.

## 5. Uncertain or not done

- **The suite and the server did not run on Windows.** The coordinator ran two parts there afterwards with a throwaway script and throwaway repositories: the lock (a second process is refused with `at_work`, also for a draft; free again after the release and after the holder was killed), and the held file (`main_held`, no file of the clone changed, moved forward once the file was free). Please try once: `factory serve --session`, and in a second terminal `factory run` of the same project; it must say `at_work`.
- **A planted `core.fsmonitor` command still runs in one place:** the rule of the gate (`merge_rule.py`, `_git`) reads diffs without the switch when the core grades or merges a change. I left it, because this package changes neither the rule nor the gate. Other Git calls of the core that do not read the index were not examined one by one. It needs somebody who can write into `.git` of the clone. Proposal: a small package that gives every Git call of the core one hardened way, the gate included.
- **A pause that is only on GitHub does not hold yet.** The core reads the records branch of this clone and does not fetch it before each act. A pause written in another clone and pushed counts here once somebody fetched the records branch.
- A pause written in the moment between the last question and the act itself, some milliseconds to the length of one call of GitHub, is seen at the next look; an act that has begun is finished.
- No test against the real GitHub; the scenario uses the simulated GitHub and the test adapter.
- `factory pull` starts one process every 30 seconds while a session is open and no plan runs. The cost on Windows was not measured.
- A server that stops ends a running `resume` or `intent --collect` at once. The records keep what was written; the next start goes on from there.
- After a restart of the server, a plan that waits for your approval is looked at once more; if a review of it had failed, that costs one more try of the review.
- No screenshots of the button were made.
- The state "running" for plans and runs on the page is unchanged (P4, P5).

## 6. Checks

All in the container.

| Check | Result |
|---|---|
| The defect on the code before (98b702a): the owner merges the change of a plan on GitHub, then `plan run` | fails: `refused`, "the task branch … has no open pull request"; the second task never starts. With this package it starts |
| `python -m pytest -q -n 6` | first delivery: 2582 passed, 15 skipped; with the follow-up of the review: 2598 passed, 15 skipped in 838.61 s |
| page: `npm run build`, `npm test` | built; 246 passed; a second build leaves `dist` unchanged |
| `actionlint`, `make_gate_script.py --check`, `check_packages.py` | exit code 0 each |
| `check_protected_files.py origin/main HEAD` | "no finding", exit code 0 |

## 7. Diff size

Against the merge of P6: 935 lines added and 145 removed in `src` without `dist`, 702 added in the tests; the rest is the contract, the schemas, the specification and this report. It is over 400 lines because the watcher, the forward move of `main` and the single end of a plan depend on each other.
