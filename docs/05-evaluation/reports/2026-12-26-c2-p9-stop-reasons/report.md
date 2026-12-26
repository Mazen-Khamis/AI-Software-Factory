# C.2-P9: every stop has a recorded reason

Branch `wp/c2-p9-stop-reasons`, on P2 (with P1, P3, P10, P6) and P4. For #151; see point 1 for what still has to happen before it is fulfilled. Sources: FR-029, FR-060, FR-066, FR-146, FR-149, FR-150, FR-166, FR-182, DR-001, DR-042, SR-024, ADR-0006, ADR-0008, ADR-0019.

## 1. Read first

1. **This depends on your decision about ADR-0024 (proposed) and on shipping the gate to each project afterwards.** Until then the reason of every stop is kept as a note on the machine that ran it and is shown everywhere below, but it is not a record. After both, the records appear with a change of only two lines of code, named in the ADR.
2. **Why a decision is needed:** a gate that meets a kind of record it does not know refuses every merge of the project. No accepted kind can say "this plan stopped, because". So the core writes the new record only where its own rule and the gate of the project, in the clone and on `origin`, know the kind.
3. **The shipped gate is not changed on this branch.** If it were, every project would refuse to start anything from the merge on until it is shipped.
4. **What you see now:** `factory plan status`, `factory workflow`, and the pages of plans and workflows show "Stopped last" with time, code, reason and next step. A process that was killed is named too.
5. **A stop decides nothing.** The gate lets through exactly the same with and without such records; tests compare it.

## 2. The first question: what do the accepted records allow?

| Question | Answer | Proof |
|---|---|---|
| What does the gate of v0.4.0 (5fb62b1) do with an unknown kind on `factory-records`? | It refuses the whole branch, so every merge of the project | `test_stops.py`, run with the text of that gate |
| And with an unknown field or action in a kind it knows? | The gate ignores it; the core refuses an unknown field by its schemas | the same file |
| Can `plan-control` carry it? | No. ADR-0019, point 3, makes it the owner's word to pause or resume. A third action needs no shipping, but changes that text, and a single run has no place in it | the ADR |
| Can a blocker, a run record or evidence carry it? | No. A blocker holds the task until you decide; the others need a run that ended | FR-066 |

## 3. What was built

- **`application/stops.py`.** Around `plan run`, `run`, `resume` and `verify`: whatever ends them is noted in the state folder, also before a key or the lock is there. With a gate that knows the kind, the core also writes `stops/STP-….yaml`, signed with the recording key.
- **A killed process.** What a process works on is noted while it holds the lock of the project. If the note is there and the lock is free, the process died: every reading command says `ended_without_answer`, and the next process that takes the lock writes it down.
- **Once.** The same reason in the same state gives one record, however often the server tries. The word by which the server sees a change does not depend on stops, so its own record does not start it again.
- **No secret, no path.** Keys are replaced, a text for a record is cut at the first path. The note keeps the full command to copy. The public view shows recorded stops only, without the next step.
- **Shown** as `last_stop` in `plan status`, `plan list`, `workflow` (a single task, until its run goes on), the resources `plans`, `plan-live` and `workflow`, and on the pages. A recorded stop is also an event of the overview and part of the reason of "plan to run" in the inbox.
- `plan run` now prints why it ended also when nothing stopped it, and every end but `finished` names a next step.

## 4. Decisions

- `at_work` (another process works on the project) is noted and never recorded: nothing stopped.
- A start that wrote a blocker gets no stop beside it: the blocker is the reason.
- If the push of the record fails, the record stays in the clone and goes out with the next push. The note then says that GitHub was not reached.
- `last_activity` of a plan does not count a stop; it is shown on a line of its own.
- **Files outside my ownership:** `records.py` and `records_branch.py` (P7; the kind, its path and its role), `alone.py` (P2; whether the lock is free), `center/export.py` and `application/scrub.py` (P6; the filter for paths moved to `scrub.py`, so that the core can use it, rule unchanged), P4's `plan_state.py`, `plan.py`, `overview.py`, `workflow.py`, `plans_service.py`, `Plans.tsx`, and `task.py`, `read.py`, `activity.py`, `views.py`. P4 had left a place inside the text of the state for the reason; it is a field of its own instead, because it has a time and a next step.

## 5. Questions for the owner

1. **Do you accept ADR-0024?** Options: (a) the new kind `stop`: clear, also for single runs, but every project needs the new gate, and every machine that works on it needs this version first, because an older core refuses a branch with an unknown kind; (b) a third action `ended` of `plan-control`: no shipping, but the text of ADR-0019 changes, and single runs stay out; (c) notes on the machine only: nothing to accept, but the reason is lost with the machine, and #151 stays partly open. **Recommendation: (a),** shipped together with the next change of the gate.
2. The two lines for the gate are in the ADR. After an acceptance somebody has to apply them, run `tools/make_gate_script.py`, release and ship.

## 6. Uncertain or not done

- **No record can appear in a real project yet** (point 1). The records were tested with the gate of the ADR in throwaway repositories.
- `factory run --no-wait` holds no lock after it returned, so nobody can tell that its agent was killed; `resume` finds out, as before.
- `factory intent` is not covered: a drafting job has its own answer (P4). `factory merge` alone also leaves no stop; its answer is on the terminal or in the job.
- A `plan run` of a plan that is not on `main` is noted, but no view lists that plan.
- The inbox shows only recorded stops: it is made from the records, not from this machine.
- Writing a record checks the whole records branch again, as every record does (issue #141, P7).
- Nothing was run on Windows. The state of the lock after a process was killed was tested on Linux; P2 tried the lock itself on Windows.
- `docs/README.md` lists the decision records up to ADR-0022; I left the line, because several packages would change it.

## 7. Checks

All in the container.

| Check | Result |
|---|---|
| `python -m pytest -q -n 6` | 2684 passed, 15 skipped in 653.16 s. Of these, `test_stops.py` holds the ways a `plan run` can end (15, each with the gate of v0.4.0 and with the new one), the killed process, single runs, the watcher, secrets and paths, and the gate |
| page: `npm run build`, `npm test` | built; 285 passed; a second build leaves `dist` unchanged |
| `actionlint` on the workflows of the factory and of the project files | no finding |
| `python tools/make_gate_script.py --check` | ok; the gate and `merge_rule.py` are those of v0.4.0 |
| `python tools/check_packages.py` | ok |
| `python tools/check_protected_files.py origin/main HEAD` | protected-files: no finding. |

The suite ran before this table was filled in; nothing but this report changed after it. Size against P4 (47b0332), without the built page: source about 390 lines added and 80 removed, tests about 610 added; the rest is the ADR, the specification, the contract and generated schemas.
