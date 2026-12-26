# C.2-P4: every state comes from the records

Branch `wp/c2-p4-status-from-records`, on P2 (with P1, P3, P10, P6), merged up to its commit eaa556e. Fixes #148 (W1, W2, W3, W13, W15, W17). Sources: FR-146, FR-147, FR-164, FR-166, FR-181, FR-182, FR-190, FR-191, FR-194, IR-032.

## 1. Read first

1. **A plan has one state, computed in one place of the core** (`application/plan_state.py`, from the look of P2). The terminal, the inbox, the page and the public view show the same code, text and next step. It is the same after a restart of the server and for a plan another process ran.
2. **"Finished" means: every task is merged, or closed by a decision.** The text names each closed task and its decision. If a task follows an abandoned one, the plan is not finished: it waits.
3. **What the server remembers is shown beside the state, by name:** "A process of this server runs the plan now". It is never the state.
4. **The number of a draft's pull request is on no record.** It is read from the subject of the merge commit on `main` ("Merge pull request #41 from …"). Where the subject does not say it, the page shows "Approved and merged" without a number. GitHub is not asked.
5. **The inbox has two new kinds of items:** a plan to approve (one item for the plan instead of one per task) and a plan to run. Both turn the light of the project to "attention".

## 2. What was built

- **W1.** A draft is "With the drafter" while its questions or its draft are due, and "Questions to answer" only while questions wait for the owner. The states are `drafting`, `questions`, `ready`, `rejected`, `approved`.
- **W2.** An approved draft whose branch is deleted stays in the list and has its page, read from the owner commit on `main`, with a link to its plan or task.
- **W3.** `plan-live` holds the state and the last activity from the records, and separately `process`. An unknown plan answers 404.
- **W13, W15.** `Next:` names an approved plan that was never started, or that has tasks left, with `plan run`. A plan or a change that waits for the owner is said so in the plan list, the plan page and the inbox, with the command.
- **W17.** The server no longer takes the end of `plan run` for the end of the plan. `plan run` itself no longer ends with `finished` when a closed run was decided `retry`.
- **From the earlier packages.** What each task waits for is on the page and in `plan status`. Approve, start, pause and resume are disabled with the reason where the state has no use for them. The intent page reads the state of the draft from its branch instead of keeping the last answer.
- **For P9.** `plan_state.last_recorded_stop(records, plan_id)` returns None today; what it returns is added to the text of the state.

The codes are in `docs/03-architecture/spec/command-line.md`, section 4.6.

## 3. Decisions

- A paused plan is no item of the inbox, because the owner paused it. `plan status` and the page name the resumption.
- "In progress" means that the records show an open run or an open verification. Whether a process follows it is on no record.
- A run whose task the plan will start again (the default branch moved, or a review requests changes) no longer waits in the inbox for an approval.
- The approval of a plan stays possible while its file differs from the approved one, for example after its budget was raised.
- The shape of `plan-live` changed: `state` was a word and is now an object. The page is the only reader in this repository.

## 4. Questions for the owner

None.

## 5. Uncertain or not done

- **No screenshots.** The container has no browser and nothing was installed. The states of the page are checked in vitest only, not by eye.
- "With the drafter" does not say whether a job runs right now; jobs belong to P5.
- One plan file that cannot be read still makes `plan list` and the plans page fail as a whole, as before. The inbox leaves it out and the overview names it.
- A draft merged by squash or rebase has no merge commit. It then shows "Approved" only while its branch exists, and is not listed after that.
- The number comes from text that GitHub writes. A person who merges by hand with another text gets no number.

## 6. Checks

- Each defect was first reproduced on commit 5f9e148 with a throwaway test file (not committed), `6 failed`: W1 `'questions' != 'questions'`; W2 `not_found`; W3 `"not_started"`; W13 `None == {'command': 'factory plan run PLN-…'}`; W15 the list says only `open`; W17 `"finished"`. The same file passed on the new code. The lasting tests are in `tests/unit/test_plan_state.py` and `test_drafts_resource.py`.
- `python -m pytest -q -n 6`, after the merge of P2: `2619 passed, 15 skipped in 579.05s`. One test was added afterwards (a plan that cannot be read) and run on its own with its file: `21 passed` together with `test_ai_use_log.py` and `test_references.py`.
- Page: `npm run build` without an error, a second build leaves `dist` unchanged; `npm test`: `283 passed`.
- `actionlint`: no finding. `make_gate_script.py --check`: `ok`. `check_packages.py`: `ok`.
- `check_protected_files.py origin/main HEAD`: `protected-files: no finding.`, `exit 0`.
- Git processes per command, counted in a small project before and after: `inbox` 16 and 17, `overview` 3 and 3, `workflow` 17 and 18, `plan list` 45 and 44. No process was added per record or per task.

## 7. Diff size

About 3,200 lines added, against P2. About 570 are source, 410 are tests and most of the rest is the contract: schemas, fixtures for every state and the generated schemas of the command line. It is more than 400 lines because one state is shown in four places and each needs its contract, its fixtures and its tests.
