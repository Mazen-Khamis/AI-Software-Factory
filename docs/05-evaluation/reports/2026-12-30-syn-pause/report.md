# Report: A Plan Is Paused Without a Session (ADR-0025, Open Point 2)

Small package of the SYNAPT run, 30 Dec 2026, branch `wp/syn-pause`, started from `wp/syn-catalog` at 52971db.

## 1. Read first

1. **The condition for the merge is met:** ADR-0019, point 3, has its addition on `main` since RC-026 (#247), in the words this report had proposed.
2. `main` at 67aa744, with all merged SYNAPT packages (core and page, #248) and RC-026, is merged into this branch. Section 8 says what conflicted, how it was resolved, and what the new page needed beyond the conflicts.
3. The button "Pause the plan" now works without a session. The resumption is unchanged: without a session it is refused.
4. No requirement forbids this. Two sentences could be read against it (section 3).
5. One oddity stays: an open session whose policy does not list the plan still refuses the pause (section 4, number 1).

## 2. What was built

| Part | Change |
| --- | --- |
| `application/actions.py` | `pausePlan` no longer needs a session. The page's `actions.ts` is generated again |
| `center/routes.py` | no change: it reads the rule from the catalog. Page token, origin, body and rate are checked as for every route |
| `application/plan.py`, `keys.py` | `plan pause --session` without an open session writes the record with the recording key. The record then names no session, as the pause by Ctrl+C |
| `Act.tsx`, `dist/` | the button is live without a session. With one, the dialog still names the session and its policy |
| `contract.md`, `openapi.json`, one fixture | the old rule is replaced. The refused case of the pause is now `outside_policy`, because `no_session` cannot happen any more |
| `command-line.md`, `record-formats.md`, `GLOSSARY.md`, `ARCHITECTURE.md` | one sentence each |

The gate, the record format and the policy do not change.

## 3. The requirements

- **IR-032** covers the change: the command center "may pause and resume a plan with the token of IR-028 (the recording key: nothing starts)".
- **FR-182, FR-183, SR-055, IR-035:** no sentence against it. FR-183 asks for the human one by one for "the resumption of a paused plan", not for the pause.
- **SR-056:** "the core and the gate must refuse what lies outside it" speaks of the scope of a session. Without a session there is no scope. With one, the refusal stays.
- **FR-192:** "Every operation that needs the owner's authority must be signed with the human key in the owner's terminal, or with the session key of a session opened there". The pause has always been signed with the recording key, so it is read as no such operation. If the owner reads it otherwise, add: "The pause of a plan needs no such authority: it only stops work and is written with the recording key."
- **FR-174:** "The same pattern applies to every operation of IR-035 that needs the human's authority." The same reading, and the same addition if needed.

## 4. Decisions

1. **With an open session all stays as it was:** the policy must list the plan, and the record names the session and counts. So a session that does not cover a plan blocks a pause that would work without it. This is odd, but SR-056 asks for the refusal. The answer names the terminal command, which still works. To change it, SR-056 would need: "A pause of a plan is never refused for the scope of a session."
2. A session whose time has passed, or that has its end record, is not open. A killed server leaves its key behind; that no longer holds a pause back.
3. No new option. The server still sends `--session`, which for a pause now means "a confirmed click". Without this word, `plan pause` still needs a person at the terminal.

## 5. Remaining risk

A program with access to the recording key can now pause a plan with `--session`, without a terminal and without a session. It can stop work, but start, approve or merge nothing. To go on, the owner resumes the plan.

## 6. Checks

In the agent's own container, on the second merge with `main` (b369edf); after it only this report and the use log changed.

| Check | Result |
| --- | --- |
| whole unit suite | 3970 passed, 18 skipped, in 10 min 57 s |
| page tests (`npx vitest run`) | 711 passed, 20 files |
| browser tests (`npx playwright test`) | 70 passed |
| `tsc --noEmit`, `npm run build` | no error |
| `make_page_actions.py --check` | ok |
| `make_gate_script.py --check` | ok |
| `check_packages.py` | ok |
| `check_protected_files.py origin/main HEAD` | no finding, exit code 0 |
| `actionlint` | not run; no workflow changed |

Tests: two new ones in `test_server_session.py` (the pause without a session is recorded and the resumption refused; a session past its time holds no pause back). The tests over all routes in `test_action_routes.py` now take the pause as an operation without a session; token, origin and rate are tested there. The page test without a session sends a pause and keeps the resumption closed. The tests of the pause inside a session pass unchanged.

## 7. Size

26 files against `main`, about 190 lines added and 50 removed, report, log and the built page included.

## 8. The merge with `main` (30 Dec 2026, evening)

`origin/main` was merged into the branch twice (merge, not rebase): at 921ef8b, and at 67aa744, because the page of SYNAPT (#248) reached `main` while the first merge was being tested. The rule in every conflict: the side of `main` stays, and the pause without a session is added to it.

| Conflict | Resolution |
| --- | --- |
| `contract.md`, row `action` | the row of `main` (with `states_moved` of SR-059) and its new rows (`conversation`, `memory`, `agent-registry`, `settings`, the new project), plus the clause that `pausePlan` needs no session |
| `actions.ts` | not merged by hand: written again by `tools/make_page_actions.py` from the catalog of `main`, in which `pausePlan` alone loses `owner=True` |
| `tests/unit/test_action_routes.py` | the lists of `main` (`OF_THE_WORKSPACE`, `OF_A_MANAGER`), plus the comment on the pause |
| `dist/` | both old builds dropped; built again with `npm ci --ignore-scripts && npm run build` |

`actions.py`, `openapi.json`, `plan.py`, `app.py` and `flows.test.tsx` merged without a conflict.

**What the new page needed beyond the conflicts.** It took every pause for one inside a session. These are changes of this branch, not of `main`:

| File | Change |
| --- | --- |
| `tools/make_page_actions.py` | the page keeps the clause `plan-control` of the pause although it is no operation of the owner's authority any more; no other action changes |
| `Act.tsx`, `Confirm.tsx`, `Dialogs.tsx` | with an open session the dialog of a pause still says that it counts toward the session and which clause the policy must list; without one it says neither (ADR-0019, point 3) |
| `Prepared.tsx` | a pause prepared by a manager (FR-199) opens without a session too, and names an open one |
| `managers.test.tsx`, `flows.test.tsx` | the test "a prepared pause needs an open session as every pause does" contradicted RC-026; it now proves the pause with and without a session |
