# Repairs after the end-to-end check of SYNAPT, 30 Dec 2026

Branch `wp/syn-fixes`, on `9194e4e`. The faults are those of `docs/05-evaluation/reports/2026-12-30-syn-end-to-end/report.md`.

## Read this first

1. **A draft that waits for you now waits everywhere** (fault 4): inbox, count, status, overview, portfolio, managers and `factory inbox` say the same.
2. **The six figures of a project are real** (fault 6). A new test compares real answers with the fixtures; it found no second gap of this size.
3. **Fault 5 is open** (which key signs): your decision. Nothing of signing, the gate, sessions or the policy changed.
4. **The words of FR-146 and FR-147 do not name drafts.** The core now counts them. If you agree, add "drafts that wait for the owner" there; an agent may not change that file.
5. **One new fault, not repaired:** answers that are refused because `main` moved are still written to the draft branch (below).

## What changed

| Fault | Before | Now |
|---|---|---|
| 1 | The click on "Approve the plan" was refused afterwards | With a session open, the page says before the click why a session cannot approve this plan (no cost estimate, above the budget per plan, or no budget in the policy) and shows the command for the terminal |
| 2 | Nothing named the policy as the next step | The answer of `project create` names it first in `waiting` and in "Next", with the signing command; the page says it after the five steps |
| 3 | One command, which did not lead out | Three commands in their order: delete the branch on GitHub, delete it here, write the intent again. A test runs them in this order |
| 4 | "Nothing waits for you", status OK | Three kinds of item: `answer_draft`, `approve_draft`, `renew_draft`. They belong to the rule `decision_waiting` |
| 6 | Six dashes | `summary` of the resource `project`, counted from the records and runs |
| 7 | An old refusal stayed | It goes once the draft has a later commit or is approved, or once the task has a later run |
| 8 | "not listed in the configuration" came first | The real reason comes first: only the human key may sign the first commit |
| 9 | The answer and "reads and answers" stood together | The question is shown once, also if the answer arrives before the job ends |
| 10 | "3 runs" for answers of a manager | "3 uses of a model" |
| 11 | Settings asked to set a projects folder that was there | No step is shown while the folder is there |
| 12 | The answer in a long dialog was below the edge | The dialog scrolls to the answer |

**Why fault 4 is repaired in the core.** It is cheap: two short calls of Git where nothing is drafted, no question to GitHub, and a draft is read once per state of its branch. The page alone could not repair the terminal, the portfolio or the managers. The rules for runs and plans are unchanged. The public export holds no draft, because a draft that is not approved is not public.

**The test of the shapes** (`tests/unit/test_real_answers.py`) covers 14 resources. It lists what the core does not deliver: "since" and "decision by" of an inbox item and the cost of a project in `overview` (the page says "not available"), and Proposed fields that the page does not read. `settings` is not covered, because the server answers it in another way. `plan-live`, `network-node`, `conversation` and `job` are not covered either.

## Walked again on the real server

GitHub, the drafting agent and the model were replaced, the keys were throwaway keys. The way: create the project, intent, questions, policy merged after the intent, answers refused, the three commands, intent, answers, plan, approval in the terminal. The overview, the project page, the inbox and the terminal agreed at every stop. The last words of fault 2 and the options in the brief of a drafted plan were changed after the walk; tests cover them.

| Picture | Shows |
|---|---|
| 01, 02 | the project page while questions wait, before and after |
| 03, 04 | the overview, before (at the end of the way, light) and after (while questions wait, dark) |
| 05, 06 | the figures of the project after the approval, before and after |
| 07 | the command for a new project, with the real reason and the policy |
| 08 | the three commands after `main` moved |
| 09 | a drafted plan in the inbox |

## How to try

`factory serve --mock`, then open `http://127.0.0.1:8765/#/projects/trusscalc/decisions?case=drafts`. Only the inbox has this case; other parts of the page may say that the case does not exist.

## Left out

- **Fault 5**: waits for your decision.
- **New: refused answers are kept.** The answers are committed to the draft branch before the core sees that `main` moved. The draft then reads "With the drafter", so it is not in the inbox, and only the refusal on its page names the way out. The refusal is lost when the server restarts. A repair means to check first and write after; this changes the order of Git steps, which this package may not.
- **"Since" and "Decision by"** of an inbox item are "not available" for every kind. The core has never delivered them.

## Checks

All in the container, on the code of the commit. The whole test suite was not run.

```
tsc                              no error
vitest                           710 passed
smoke tests (Playwright)         70 passed
checks.sh, Python                591 passed, with the build of the page byte for byte
related core tests               957 passed, test_measure_load included
protected files, gate, packages  no finding, ok, ok
```

Speed, `tools/measure_load.py`, 900 records, 5 rounds, median in seconds, before and after:

| Resource | cold | second | after a new record | warm |
|---|---|---|---|---|
| overview | 3.352, 3.314 | 0.004, 0.004 | 0.129, 0.151 | 0.010, 0.009 |
| inbox | 3.481, 3.376 | 0.004, 0.004 | 0.138, 0.136 | 0.011, 0.010 |
| project | 3.394, 3.420 | 0.004, 0.005 | 0.135, 0.141 | 0.010, 0.009 |
| portfolio | 3.320, 3.428 | 0.063, 0.060 | 0.130, 0.138 | 0.067, 0.062 |

The differences lie within the spread of the rounds. The project measured has no draft. `lifecycle` was measured too, without a clear difference; `network` was not finished.
