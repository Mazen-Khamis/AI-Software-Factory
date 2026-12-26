# C.2 P1: a session of the server covers the plans its policy allows

Branch `wp/c2-p1-session-plans`, from `5fb62b1` (v0.4.0). Fixes #146. Fixes #147 within the accepted records (question 1 is what remains). Written by the coding agent of the package.

## 1. Read first

1. **#146.** The project of a session was filled in by two callers and forgotten by the third, `plan run`. `_open_session` in `application/keys.py` now fills it in for every operation that signs; the two other places are gone.
2. **#147.** `factory serve --session` now names in the grant every plan on the default branch that the policy allows and that has a task not merged yet. It shows each plan in the terminal before the grant is signed.
3. **What this does not reach:** a plan that comes to the default branch while the server runs. FR-171, FR-183, SR-052 and ADR-0019 count a plan only if the grant names it, and SR-056 allows one grant per project, opened at the start. Such a change waits, and the reason says to stop the server and start it again with `--session`. For a plan drafted and approved in the browser on the same day this is the normal case: question 1.
4. **SR-052 and the gate say different things** about a plan approved in a session: question 2.
5. No gate, schema, requirement, decision record or policy was changed.

## 2. What was built

- `application/keys.py`: `_open_session` returns the session with its project, for signing. `_held_session` only reads it, for `session open` and `status`, which work without a GitHub remote as before.
- `application/session.py`: `session_open(..., every_plan=True)` and `_plans_to_cover`. `session open [--plan]` typed by the owner behaves as before.
- `cli/commands/center.py`: one argument. `cli/app.py`: the help of `serve --session`.
- `session.py`: the reason why a session does not cover a plan. The restart is offered only if the policy allows the plan.
- `command-line.md`, `record-formats.md`: the new behaviour.
- `tests/unit/test_session_plans.py`: eight tests through `factory serve --session`, with a stand-in for the HTTP server and `plan run` in the server's environment, without the human key.

Run: `python -m pytest tests/unit/test_session_plans.py`.

## 3. Decisions

- **A plan not yet approved is named too**, and the terminal says so. Naming it approves nothing: a task starts only from an approval of its current states, and the gate asks again for the plan's approval before the change's approval. Without it, a plan whose budget was raised would need a restart after its new approval. `session open --plan` never asked for an approval either.
- A plan whose tasks are all merged or closed by a decision is not named. A plan file that cannot be read is left out and shown; it does not keep the server from starting.
- A session that is open already (for example after the window was closed hard) keeps its grant. The start says which plans it covers, and to run `factory session close` first for a new one.

## 4. Questions for the owner

**1. Should a session cover a plan that is approved after the server started?** Today it needs a stop, a new start and one passphrase; a plan that was running is then paused and needs `plan resume`.

- **A. Keep it.** Nothing changes. Every covered plan was on the default branch when you signed.
- **B. The grant may say `plans: all`.** The signed policy then decides alone, also for plans approved later in the session.
  - FR-171: "A grant covers a plan only if it names it, or if it says `all` and the policy allows the plan."
  - FR-183, SR-052 and ADR-0019 point 4: "whose grant names that plan" becomes "whose grant covers that plan". ADR-0019's mitigation, that a session opened for one task never covers a plan, needs an addition for sessions of the server.
  - Also: the grant schema, `merge_rule.py`, the shipped gate, and one shipping per project (ADR-0008).
- **C. A new grant per plan**, signed in the terminal while the server runs. This changes SR-056 (one grant per project) and asks for a passphrase per plan.

Recommendation: **B, only together with question 2 answered A**, so that `all` reaches only plans signed with the human key. Risk of B: the names in the grant are today the only thing that keeps a new plan out of a running session. If a session may also approve plans, a local program that has the page token could approve a plan on the default branch and have its changes merged with no human signature on that plan, within the policy's budget per plan, count and hours. Until you decide, A holds.

**2. Does grade 1 count under a plan that was itself approved in a session?** SR-052 says the plan's approval is "signed by a human approver" and that a session approval of a plan never counts; `record-formats.md` also says "by a human". SR-047 and ADR-0022, both later, let a session approve a plan if the policy lists `plan`. Core and gate agree with each other and follow SR-047: a test approves a plan with the session key, and the gate accepts the grade 1 approval under it.

- **A. SR-052 holds:** the gate and the core refuse grade 1 under a session-approved plan. Needs a gate change and a shipping. A plan approved in the browser then has each change approved by a click.
- **B. SR-047 holds:** SR-052 is reworded to "signed by a human approver, or in a session where it counts under SR-047".

Recommendation: **A if you choose `plans: all`** in question 1; otherwise B, because the plan is then at least named in a grant you signed.

## 5. Uncertain or not done

- **Found, not fixed: a plan approved in a session, then a changed policy.** The core signs grade 1, but the gate refuses it, because the plan's approval names the old policy. Seen in a one-off test that is not committed. From reading the code only: `approve plan` finds the old approval of the same states and writes no new one, so the way out is a change of the plan's states or your own approval of each change. It needs an issue of its own.
- The reason for waiting is in the answer of `plan run`. Showing it on the page belongs to P4 and P9.
- The start reads the local default branch. If that is behind GitHub, a newer plan is missed; P3 checks this.
- Not run on Windows, and not against a real project; the package adds no file, process or socket handling of its own.

## 6. Checks (own container)

- Full unit suite on the final code, `python -m pytest -q -n 6`: **1 failed, 2269 passed, 15 skipped**. The failure is `test_a_registered_project_is_seen_within_the_update_interval_without_a_restart` (`test_command_center_server.py`). It reads the next four looks of the event stream (0.2 s) after `projects add`, so it fails when that command is slow. Five other suites shared the machine (load about 20). Run alone it passed 5 of 5 times on this branch and 3 of 3 on `5fb62b1`. The coordinator then repeated the full suite on the same commit (50029dd): **2270 passed, 15 skipped** in 1116 s.
- An earlier full run had 7 failures. They were a fault of this package (`session status` needed a GitHub remote) and a source guard in `test_cli.py`; both are fixed in the code, no existing test was changed.
- `actionlint`: exit 0. `tools/make_gate_script.py --check`: ok. `tools/check_packages.py`: ok.
- `tools/check_protected_files.py origin/main HEAD`: no finding, exit 0, run on the commit before this line was added.

Before the fix, seven of the eight new tests failed; the output shows both messages of the issues ("the project None", "was not opened for the plan"); the eighth covers unchanged behaviour.

## 7. Diff size

Source: 5 files, about 70 changed lines. Tests: one new file, about 190 lines. The rest is this report, the AI use log and three lines of the specification.
