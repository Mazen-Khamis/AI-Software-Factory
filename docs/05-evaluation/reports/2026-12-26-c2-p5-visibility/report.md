# C.2-P5: what works now, what comes next, and a page that keeps up

Branch `wp/c2-p5-visibility`, on P4 (with P1, P2, P3, P6, P10) and P9. Fixes #149. Of #141 it does only the real-time part; the load time is P7. Sources: FR-150, FR-164, FR-166, FR-174, FR-182, IR-024, IR-025, IR-026, SR-024, SR-055.

## 1. Read first

1. **Every run and task says its next step, who has it, and which job of this server works on it.** An action the server would refuse because of that job is disabled and names the job. A job the server started by itself shows like a clicked one.
2. **Changes on GitHub reach the open page by themselves**, but only in a server started with `--session` while the session is open. The core asks, in its own process, every 25 seconds per project; that a change then arrives within about 30 seconds follows from this interval and was not measured against the real GitHub. See the question in section 4.
3. **An open dialog no longer closes at a refresh, and a typed reason stays.** If a fact it shows changed, for example the head commit, it says what changed, and nothing can be sent before you confirm that you have read the new values.
4. **A security review of the first version found a real gap, fixed here:** a pull request was matched by its branch name alone, so one from a fork could have been shown as that of our run (section 3).
5. **Nobody has seen the pages in a browser.** Screenshots are not possible in the container; the page was tested with vitest only.

## 2. What was built

- **Next step** (`application/next_steps.py`): from the records and the state of the plan of P4, with no second state machine. Codes and meaning: command-line.md, section 4.8. A task that stopped shows the reason of P9 beside it.
- **A running run** shows its plan, attempt, time of the order, limits, branch and the job of its agent from the work order on. A missing commit, evidence or approval says why it is missing.
- **`factory look`** (new command, reads only): the job of the agent, the pull request and the two checks of every run that is not over. One list of jobs, one of pull requests, and the checks of at most ten open ones.
- **`center/github_watch.py`**: one look per project and interval, however many pages listen; none without a listener, without an open run or without a session. After a failure it waits 1, 2, 4, 8, then 10 minutes, after a rate limit 8, then 10. The last answer stays, marked as not current with its age.
- **Events** are now also sent when a job or a plan of the server starts or ends, when a stop is noted on this machine, and when the process that held the lock died.
- **The page:** one dialog per screen, outside the rows (`Dialogs.tsx`); data stays while it is read again, also when the server does not answer, then with the reason.

## 3. What GitHub says is information only

No record holds it, no rule reads it, and `phase` and `next` come from the records alone. GitHub also lists things that others may name, so:

| Shown | Only if |
|---|---|
| a pull request | its head is a branch of the repository of the project, compared without regard to case; a deleted fork does not count |
| checks | the head of the pull request is the commit the run record names; otherwise the page says at which commit it is |
| anything of the two | a run record names a commit; before that the page says that none is known yet |
| the job of the agent | it is a dispatch in the repository of the project, on the default branch, not older than the work order (five minutes allowed for two clocks) |
| a link | it is a page of the project on github.com |

The core's own rule for `merge` asks GitHub for the open pull requests of `owner:branch`, which excludes forks. The list used here has no such filter, so the rule is applied to the answer. What stays: somebody who may start workflows in the project can start one with the name of a run. It could be shown as the job of the agent; outcome and evidence do not come from it.

## 4. Questions for the owner

**May the server have GitHub looked at without an open session?** IR-025 says that the server never calls GitHub, tested by asking every route and seeing no call. I read it strictly: a server without a session starts nothing that asks GitHub, and the page says so. With a session the core already works in processes of its own (issue #139), and the look is one more.

- (a) Reword IR-025 and IR-026, so that the read-only server may start this look too.
- (b) Keep it to the session, as built.

I recommend (a): the look reads only and needs no key of the factory, and the page would also be current while you only watch. It needs your change of the requirements.

## 5. Uncertain or not done

- Never run against the real GitHub: jobs, checks, rate limit and outage are simulated.
- `factory look` sees the newest hundred pull requests and one page of jobs. An older one that is still open is shown as not listed.
- The page of an intent cannot show the job of a brand-new task before its draft branch exists.
- Files outside my ownership: recording.py, status_table.py, alone.py, stops.py (P9), read.py, overview.py, workflow.py, plan_state.py, context.py, verification.py, adapters/base.py, adapters/claude_code.py, export.py, routes.py, the CLI; on the page Confirm, App, Change, Draft, PlanDraft, Intent, drafts, shared.

## 6. Checks

| Check | Result |
|---|---|
| `python -m pytest -q -n 6` | 2741 passed, 15 skipped in 821.55 s |
| page: `npm run build`, `npm test` | built; 305 passed; a new build leaves the committed `dist` unchanged |
| `actionlint` on the workflows of the factory and of the project files | no finding |
| `python tools/make_gate_script.py --check` | ok |
| `python tools/check_packages.py` | ok |
| `python tools/check_protected_files.py origin/main HEAD` | protected-files: no finding. |

`test_visibility.py` holds next step, job and agent job, the look with simulated GitHub (a fork with the same branch and a higher number, a deleted fork, a moved head, a foreign job, a foreign address, outage, rate limit) and the events (a change on GitHub, a refused start, a killed process) without a click. `live.test.tsx` holds the dialog and the rows. An earlier full run had 3 failures: lists in `test_gh_arguments.py` and `test_local_cache.py` that must name every new call and reading command. They now do.

Size against P9 (2030149), without the built page: about 5,500 lines added. Most is generated or data: schemas, `schemas/cli` and fixtures are about 3,600 lines, the two new test files about 800. The source of core, server and page is about 1,000 lines. It is over 400 lines because core, server, contract and page have to change together for one visible result.

## 7. After the merge of P7

`wp/c2-p7-load-time` was merged in without a conflict. Checked on that state: whole unit suite `2804 passed, 15 skipped`; page tests `305 passed`; a new build leaves `dist` unchanged; `make_gate_script.py --check` and `check_packages.py` ok.

## 8. A false alarm "set back or replaced", found by CI

The first CI run of this pull request failed in `test_a_plan_started_by_the_service_runs_to_its_end_with_no_client_connected`: the records were called invalid while another process wrote one. A reader took the head of the branch first and the head checked last afterwards; a record written between the two looked like a branch that was set back. The order is the same on `main`; the page only reads more often now, so an owner could have seen the message while a plan runs.

`records_branch.py` now reads the stored head first, and looks again up to four times within 0.23 s before it refuses. A branch that was really set back is refused as before. Two new tests in `test_records_branch.py` fail on the old code and pass on the new; with their neighbours `202 passed`.
