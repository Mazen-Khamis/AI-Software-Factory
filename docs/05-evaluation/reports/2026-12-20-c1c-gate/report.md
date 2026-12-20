# C.1c-2: the gate and the merge rule accept the session kinds of ADR-0022

Branch `wp/c1c-gate`, 20 Dec 2026. Package 2 of C.1c (RC-018, RC-019; ADR-0022 decisions 1 to 3; ADR-0009 point 2 as added to; SR-047, SR-056, FR-173).

## 1. Read first

1. **Shipped file changes**: `.factory/gate/approval_gate.py`. It reaches a project only through shipping under ADR-0008 (section 6). No workflow was changed.
2. **The draft path does not work end to end yet** (open point 1). `verify-trusted.yml` does not check out `factory-records` for an owner branch. Because of that, an owner commit of a draft signed with a session key fails there, by design. Making it work needs a change to a shipped workflow, and that change is the owner's. `approval-gate.yml` already checks out the records branch. The core's `Merge.merge_owner_change` must also pass the records branch (open point 2).
3. **Five existing tests were changed** because they checked the old SR-047 rule ("a session approval of states, a plan approval or a decision makes the records invalid"). The reworded SR-047 now allows these. The changed tests are `test_never_3` and `test_never_4[decision]` in `test_merge_rule_sessions.py`, and `test_never_1`, `test_never_2` and `test_never_14` in `test_merge_rule_grades.py`. Their core-side halves are unchanged. All other existing gate tests are unchanged and pass.
4. **How a policy is read** (a decision, section 3). A policy uses the widened form of ADR-0022 exactly when it names `projects`. A policy without `projects` means exactly what it meant before.
5. **A session approval of states, a plan or a decision stands once given**, like a rejection. Only an approval of a change must still be checked before `valid_until`, with no end record.

## 2. What was built, and how to run it

`src/factory/merge_rule.py`:

- **`_check_commit` (records branch)**: a decision may now be signed with a session key. A session approval of states is no longer refused by its structure. A session record must still name its own session.
- **`_session_problems`**: now applies to every kind a session signs, and takes the project into account. It is split into helpers:
  - `_grant_problems`: policy hash, kind in `approves`, project in `projects`, the grant within the policy and within 12 hours (4 for the old form).
  - `_scope_problems`: the tasks an approval of states covers, the plan in `plans`.
  - `_budget_problem`: the plan file at the head of the default branch matches the state the approval covers, and its `budget.cost_usd` is at most `budget_per_plan_usd`.
  - `_time_problems`: committed before `valid_until`, no end record before it. For an approval of a change, the time of the check is also before `valid_until` and no end record exists at all.
  - The count includes approvals, rejections, decisions and plan controls that name the session. The end record is not counted.
- **`_is_well_formed`**:
  - A policy with `projects` may list `states`, `plan`, `decision` and `plan-control`, may set `max_hours` up to 12, may leave `tasks` out (meaning all), has no cap of ten on `max_approvals`, and may set `budget_per_plan_usd`.
  - `plan`, `plan-change` and `plan-control` need `plans`.
- **`check_merge`**:
  - Asks `gh.repository()` for the project, but only when a record signed in a session exists.
  - Checks the approval of states or of the plan that the change's work order started from, when a session signed it (`_started_from`).
  - `_grade_problems` accepts a plan approval given in a session; whether it counts is checked by the step above.
- **`check_owner_change(..., records_dir=, records_ref=, project=)`**:
  - With `records_dir`, a commit may carry the signature `<grant id>@role-session`. It counts only if all of these hold:
    - the policy at the base lists `states` and the project, and its hash is the one the grant names;
    - the grant is within the bounds;
    - the commit's time lies between the grant's commit and `valid_until`;
    - the time of the check is before `valid_until`;
    - there is no end record.
  - Such a change may only add files under `requirements/`, `tasks/`, `tests/acceptance/`, `plans/` and `.factory/intents/`.
  - Without `records_dir`, the owner's principal alone counts, as before.
- **`check_owner_merge(..., records_dir=)`** and **`main()`**: for an owner branch they pass `records/`. `--owner-verify` passes `--records` and `GITHUB_REPOSITORY`.
- **Gate script**: regenerated with `python tools/make_gate_script.py`.

Docs: `github-and-ci.md` 6.2 step 5 and section 14 (point 2 as added to); `record-formats.md`, the rule-for-a-merge paragraph that replaced "the gate never counts…".

Run the gate tests: `PYTHONPATH=src python -m pytest -q tests/unit/test_merge_rule_server_sessions.py tests/unit/test_merge_rule_sessions.py tests/unit/test_merge_rule_grades.py`

## 3. Decisions

1. **The widened form is `projects` present.** New kinds, more than 4 hours, more than 10 approvals, `budget_per_plan_usd` and leaving out `tasks` are allowed only in that form. Otherwise the old form and old bounds apply unchanged. `SESSION_KINDS` stays `("change", "plan-change")`; the new ones are in `SERVER_SESSION_KINDS`. Package 1 can look for that name in the shipped gate, as it looks for `@role-session` today.
2. **`max_approvals` in the widened form is any integer of 1 or more.** ADR-0022 sets no cap, and SR-047 says "the count the policy sets".
3. **The project is the repository `owner/name`.** `check_merge` and `check_owner_merge` take it from `gh.repository()`; `--owner-verify` takes it from `GITHUB_REPOSITORY`. It is checked for every session record under a widened policy, approvals and rejections of a change included.
4. **Tasks are checked for a change and for an approval of states** (every task the approval covers). They are not checked for a plan or a decision. Plans are checked for a plan approval.
5. **Budget, failing closed.** Under a policy without `budget_per_plan_usd`, or for a plan with `cost_usd: null`, a session cannot approve the plan. The plan file must be the one the approval covers.
6. **Records that stand.** An approval of states or of a plan, and a decision, stand once given, like a rejection. Otherwise every change started from a session approval of states could not be merged once the server stopped (stopping writes the end record).
7. **Plan controls are only counted.** They keep the recording key (RC-019), so the gate counts those that name the session and does not judge them.
8. **The owner commit of a draft is judged as new** (ADR-0009, point 2). The grant must be valid at the commit time and at the time of the check, and have no end record. The commit is not counted toward the session's count; the approval of states that follows it is. A draft is recognised by its content (it only adds files under the draft folders), not by its branch name, because the name grants nothing.
9. **`gh.repository()` is asked only when the records hold a session record.** For records without one, `check_merge` behaves exactly as before, including whether GitHub is asked at all.

## 4. Uncertain or not done

1. **`verify-trusted.yml` (shipped workflow)** needs a step that checks out `factory-records` into `records/` (`fetch-depth: 0`, `persist-credentials: false`) for an owner branch. Until then, the owner commit of a draft signed in a session gets `result: failed` there, with the reason "the records branch cannot be read". This change is the owner's: a workflow file, outside this package.
2. **Core changes for package 1 or a later package.** `src/factory/merge.py` (`merge_owner_change`) must call `check_owner_change` with `records_dir`, `records_ref` and `project`. `records_branch.py` (`_session_problem`, `ROLES_OF_KIND`) and the record schemas must accept a session approval of states, a session decision, and `session`/`policy` on plan controls. As it stands, the core's reader refuses these records even though the gate accepts them.
3. **Text package 1 owns.** `record-formats.md` still says "An approval of states never has them: the format refuses one that does" in the session-approval paragraph. That section belongs to package 1.
4. **Not in the brief.** Whether `tasks` stays required in the widened policy. The gate accepts both, and absent means all.
5. **Test names.** The core halves of the five adapted tests (`no_terminal`) may change with package 1, so a merge conflict in `test_merge_rule_grades.py` is possible.

## 5. Checks

- Gate tests: `test_merge_rule_server_sessions.py` 51 passed. `test_merge_rule_sessions.py` with `test_merge_rule_grades.py`: 54 passed. Before the adaptation, those two files and `test_merge_rule.py`, `test_owner_change.py`, `test_grades.py` and `test_approval_gate_files.py` gave 201 passed and 5 failed: exactly the five old-rule tests.
- Whole suite (`-n auto`, 19 min 35 s on the shared machine): **1 failed, 2022 passed, 15 skipped**. The failure is `tests/conformance/test_contract.py::test_ct12_every_provenance_field_is_filled_or_not_reported[claude-code-wrong_manifest]` (`CollectRefused: run … is NotFound`, in the fake platform of the Claude Code adapter). It is unrelated to this package: run alone, `tests/conformance/test_contract.py` fails a varying number of tests on main as well (8 and 9 of 58 failed on an export of main 0687842; 8 and 11 on this branch, in the same alternating runs), while the other two packages share the machine. Not touched.
- `python tools/make_gate_script.py --check`: `ok`
- `python tools/check_protected_files.py origin/main HEAD`: `protected-files: no finding.` (exit 0)
- `actionlint` (both workflow folders): exit 0. `tools/check_packages.py`: `ok`.
- Help output against `/home/vscode/help-main.txt`: no difference. `make_cli_schemas.py` against `schemas/cli` and the `cli` schemas of main: no difference.
- `factory serve --mock`: `/` 200, `/next/` 200, `/v0/portfolio` 200.

## 6. Diff size

Eight files, +1001 −138. Most of it is the gate copy (+258 −61, generated) and the new test file (+434). The module itself is +258 −61.

## 7. Shipped files and the owner's ADR-0008 commands

Changed: `.factory/gate/approval_gate.py` only. Unchanged: `verify-trusted.yml`, `approval-gate.yml`, `.factory/verify/make_result.py`. A project receives the new gate only through the recorded exception (github-and-ci.md, 8.6), by the owner, on the owner's machine, after the merge:

1. Note the factory commit of the merge, and the head of the project's default branch.
2. On GitHub, for the rule of `main`: untick "Do not allow bypassing the above settings".
3. Copy `src/factory/project_files/.factory/gate/approval_gate.py` of that commit to `.factory/gate/approval_gate.py` of the project. Commit it alone, signed with the human key, with a message naming the factory commit and the head before. Push.
4. Tick the setting again.
5. `python tools/owner/owner.py shipped --before <head before> --factory <factory commit>` must end with 0.

Nothing was shipped and nothing was pushed to a project by this package.
