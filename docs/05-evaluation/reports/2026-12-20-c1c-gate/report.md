# C.1c-2: the gate and the merge rule accept the session kinds of ADR-0022

Branch `wp/c1c-gate`, 20 Dec 2026. Package 2 of C.1c (RC-018, RC-019, RC-020; ADR-0022 decisions 1 to 3; ADR-0009 point 2 as added to; SR-047, SR-056, FR-173).

## 1. Read first

1. **Shipped file changes**: `.factory/gate/approval_gate.py`. It reaches a project only through shipping under ADR-0008 (section 6). No workflow was changed.
2. **The owner's step: the bundle `C:\factory-handover\c1c-verify-trusted-records.bundle`**, with its README next to it. Until it is applied, `verify-trusted.yml` does not check out `factory-records` for an owner branch, so an owner commit of a draft signed with a session key fails there, by design. The bundle adds that checkout. Apply it after this branch is merged; it changes a shipped workflow, so AGENTS.md rule 5 keeps it off this branch. The core's `Merge.merge_owner_change` must also pass the records branch (open point 2).
3. **Five existing tests were changed** because they checked the old SR-047 rule ("a session approval of states, a plan approval or a decision makes the records invalid"). The reworded SR-047 now allows these. The changed tests are `test_never_3` and `test_never_4[decision]` in `test_merge_rule_sessions.py`, and `test_never_1`, `test_never_2` and `test_never_14` in `test_merge_rule_grades.py`. Their core-side halves are unchanged. All other existing gate tests are unchanged and pass.
4. **Bounds and policy form.** RC-020 (approved 20 Dec 2026, FR-171 reworded) applies to every policy: at most 12 hours and at most 50 approvals. A policy without `max_hours` means 4 hours; one without `max_approvals` means 10. A policy above a bound is no policy, so nothing of a session counts under it. The kinds of ADR-0022 still need `projects` (section 3).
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
  - Every policy: `max_hours` from 1 to 12 (4 if absent) and `max_approvals` from 1 to 50 (10 if absent), per RC-020 (`_is_bounded`; `LONGEST_SESSION_HOURS, MOST_SESSION_APPROVALS = 12, 50`, `DEFAULT_SESSION_HOURS, DEFAULT_SESSION_APPROVALS = 4, 10`). A grant counts only within the policy's own values.
  - A policy with `projects` may also list `states`, `plan`, `decision` and `plan-control`, may leave `tasks` out (meaning all), and may set `budget_per_plan_usd`.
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

1. **The widened form is `projects` present.** The new kinds, `budget_per_plan_usd` and leaving out `tasks` are allowed only in that form. The bounds of RC-020 apply to every policy, with or without `projects`. `SESSION_KINDS` stays `("change", "plan-change")`; the new ones are in `SERVER_SESSION_KINDS`. Package 1 can look for that name in the shipped gate, as it looks for `@role-session` today.
2. **Bounds: RC-020 as written.** This replaces the first version's "any number of approvals" and its 4-hour/10-approval caps for a policy without `projects`. An old-form policy may now set up to 12 hours and 50 approvals, as FR-171 says. One more existing test therefore changed: the case "too long" in `test_a_policy_without_a_valid_signature_of_a_human_approver_is_no_policy` (`test_merge_rule_sessions.py`) used `max_hours: 8` as above the bound and now uses `13`.
3. **The project is the repository `owner/name`.** `check_merge` and `check_owner_merge` take it from `gh.repository()`; `--owner-verify` takes it from `GITHUB_REPOSITORY`. It is checked for every session record under a widened policy, approvals and rejections of a change included.
4. **Tasks are checked for a change and for an approval of states** (every task the approval covers). They are not checked for a plan or a decision. Plans are checked for a plan approval.
5. **Budget, failing closed.** Under a policy without `budget_per_plan_usd`, or for a plan with `cost_usd: null`, a session cannot approve the plan. The plan file must be the one the approval covers.
6. **Records that stand.** An approval of states or of a plan, and a decision, stand once given, like a rejection. Otherwise every change started from a session approval of states could not be merged once the server stopped (stopping writes the end record).
7. **Plan controls are only counted.** They keep the recording key (RC-019), so the gate counts those that name the session and does not judge them.
8. **The owner commit of a draft is judged as new** (ADR-0009, point 2). The grant must be valid at the commit time and at the time of the check, and have no end record. The commit is not counted toward the session's count; the approval of states that follows it is. A draft is recognised by its content (it only adds files under the draft folders), not by its branch name, because the name grants nothing.
9. **`gh.repository()` is asked only when the records hold a session record.** For records without one, `check_merge` behaves exactly as before, including whether GitHub is asked at all.

## 4. Uncertain or not done

1. **`verify-trusted.yml` (shipped workflow): the owner's step, the bundle.** `C:\factory-handover\c1c-verify-trusted-records.bundle` holds one commit on `origin/main` 268af3f. It adds a checkout of `factory-records` into `records/` for an owner branch only (`fetch-depth: 0`, `persist-credentials: false`) and `--records records` for the gate script. To keep the suite green it also updates the `verify-trusted` row of `rights-and-credentials.md` and the tests that pin the workflow (`tests/security/test_rights.py`, `tests/unit/test_project_files.py`); that goes beyond "only the workflow". The commit is `953c68c`: 4 files, +21 −7. Checked on it: `actionlint` exit 0; 416 passed and 1 skipped in the tests of workflows, shipped files, setup, merge, verification and owner change. `C:\factory-handover\c1c-verify-trusted-records-README.md` gives the commands to apply it. Apply it after this branch is merged. Until then, the owner commit of a draft signed in a session gets `result: failed` in `verify-trusted`.
6. **Changed existing tests, for the owner to accept.** These test the old rule: `test_never_3` and `test_never_4[decision]` and the "too long" case (RC-020) in `test_merge_rule_sessions.py`; `test_never_1`, `test_never_2` and `test_never_14` in `test_merge_rule_grades.py`.
2. **Core changes for package 1 or a later package.** `src/factory/merge.py` (`merge_owner_change`) must call `check_owner_change` with `records_dir`, `records_ref` and `project`. `records_branch.py` (`_session_problem`, `ROLES_OF_KIND`) and the record schemas must accept a session approval of states, a session decision, and `session`/`policy` on plan controls. As it stands, the core's reader refuses these records even though the gate accepts them.
3. **Text package 1 owns.** `record-formats.md` still says "An approval of states never has them: the format refuses one that does" in the session-approval paragraph. That section belongs to package 1.
4. **Not in the brief.** Whether `tasks` stays required in the widened policy. The gate accepts both, and absent means all.
5. **Test names.** The core halves of the five adapted tests (`no_terminal`) may change with package 1, so a merge conflict in `test_merge_rule_grades.py` is possible.

## 5. Checks

- Gate tests after the rebase on origin/main 268af3f (RC-020): `test_merge_rule_server_sessions.py`, `test_merge_rule_sessions.py`, `test_merge_rule.py`, `test_owner_change.py`, `test_grades.py`, `test_approval_gate_files.py` and `test_merge_rule_grades.py`: 272 passed. The new file has 66 tests: 48 from the first version, after three of its policy-form cases moved into the RC-020 tests, and 18 for RC-020. The RC-020 tests are 12/13 hours and 50/51 approvals in old and new form, invalid values, both fields left out, a policy above a bound counting nothing, a grant at 12 hours or 50 approvals counting and at 13 or 51 not, and without the fields 4 hours and 10 approvals counting and 5 or 11 not. Before the first adaptation, the five old-rule tests failed: 201 passed, 5 failed.
- Whole suite (`-n auto`, after `sync-wt.sh 2`, on HEAD of the rebased branch): **2038 passed, 15 skipped** (11 min 48 s).
- `python tools/make_gate_script.py --check`: `ok`
- `python tools/check_protected_files.py origin/main HEAD`: `protected-files: no finding.` (exit 0)
- `actionlint` (both workflow folders): exit 0. `tools/check_packages.py`: `ok`.
- Help output against `/home/vscode/help-main.txt`: no difference. `make_cli_schemas.py` against `schemas/cli` and the `cli` schemas of main: no difference.
- `factory serve --mock`: `/` 200, `/next/` 200, `/v0/portfolio` 200.

## 6. Diff size

Nine files, +1155 −142 against origin/main 268af3f (report and AI use log included). Most of it is the gate copy (+266 −62, generated) and the new test file (+476). The module itself is +266 −62. The handover bundle is outside this diff: 4 files, +21 −7.

## 7. Shipped files and the owner's ADR-0008 commands

Changed: `.factory/gate/approval_gate.py` only. Unchanged: `verify-trusted.yml`, `approval-gate.yml`, `.factory/verify/make_result.py`. A project receives the new gate only through the recorded exception (github-and-ci.md, 8.6), by the owner, on the owner's machine, after the merge:

1. Note the factory commit of the merge, and the head of the project's default branch.
2. On GitHub, for the rule of `main`: untick "Do not allow bypassing the above settings".
3. Copy `src/factory/project_files/.factory/gate/approval_gate.py` of that commit to `.factory/gate/approval_gate.py` of the project. Commit it alone, signed with the human key, with a message naming the factory commit and the head before. Push.
4. Tick the setting again.
5. `python tools/owner/owner.py shipped --before <head before> --factory <factory commit>` must end with 0.

Nothing was shipped and nothing was pushed to a project by this package.
