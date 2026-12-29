# An approval given in a session outlives the session (RC-023)

Branch `wp/rc-023-approvals-stand`, on `wp/c2-stop-records` (#199) with `main` at a6ce9e0. Fixes #182. Sources: RC-023, SR-047 as reworded, SR-052, SR-056, ADR-0022 (e).

## 1. Read first

1. **An approval of a change signed in a session now counts until the time of the grant**, also after a close, the stop of the server or the last signature, if it lies on the records branch before the end record. Core and gate run the same text.
2. **It takes effect in a project only after `factory ship`.** A gate shipped earlier goes on refusing such an approval, and `factory merge` of this version refuses every project whose shipped files are older and writes the blocker `rule_missing`.
3. **Merge what is approved before you update the factory and ship.** Shipping moves `main`; an open change then no longer lies on its base and its task starts again.
4. An approval stands without the session key. To take it back, reject the change with the human key: `factory reject RUN-… --reason "…"`.
5. Three questions are in section 5. None blocks the merge.

## 2. The rule

One condition changed in `merge_rule.py` (and its copy): only an end record that lies **before** the record on the branch refuses it. Before, any end record refused an approval of a change.

| Kind signed in a session | End record | Time of the grant at the check |
| --- | --- | --- |
| approval of a change, also of grade 1 | changed: refused only if the end lies before it | unchanged: refused from `valid_until` on |
| approval of states, of a plan; decision on a blocker | unchanged: refused only if the end lies before it | unchanged: stands (question 1) |
| rejection of a change | unchanged: ignored only if the end lies before it | unchanged: stands |
| owner commit of a draft | unchanged: refused after any end record | unchanged: refused (question 2) |

- "Before" is the order of the commits. The branch is linear and only grows, and the gate checks that already; no time written in a record is read.
- With several end records the first counts. An approval in one commit with an end record makes the branch invalid, because a commit adds exactly one record.
- Policy at the head of `main`, grant, scope, count, evidence and the human key are judged as before.

## 3. What else changed

- **After the end, the terminal names each approved change that is not merged** and until when it can be merged, at a close, at the stop of the server and after the last signature. On the page, the answer to "Close the session" says the same as its next step, and the item "ready to merge" of the inbox says until when a session's approval counts. The texts come from the core; page and `dist/` are unchanged.
- **After the last signature the next step is `factory merge` again**, and `factory approve change` writes no second approval while the first counts.
- **What stays of #203:** a second approval when the first no longer counts (time over, policy changed), named at the close. A merge refused for that reason now names `factory approve change` as the next step. Removed: the warning before the end and the next step "approve again" after a normal end.
- **No merge is promised** while the shipped files of the project are not the ones of this factory; the next step is then `factory doctor`.
- A closed session gains no right: it signs nothing, and the watcher carries nothing on (tested).
- One older test expected the refusal of the whole change after an end (`test_never_13_…`). It now expects that the approval forged after the end does not count and the honest one before it does.

## 4. Decisions

- `factory approve change` also compares the policy, not only the time, before it says "exists already". It judges the approval more strictly than needed rather than less: the worst case is a second approval the owner signs.
- The end is written first and the changes are named afterwards, so that nothing in the naming can keep a session open.

## 5. Questions for the owner

1. **States, plans and decisions of a session stand after its time.** SR-047 says they count "only under the same conditions", and one of these is that the check runs before the time of the grant. Since C.1c-2 the gate reads it as for a rejection: once given in time, they stand (record-formats.md, section 6, marked not reviewed). RC-023 does not name this, so I left it. Recommended: keep it, since a plan approved in a session would otherwise stop after twelve hours, and say so in SR-047: "a session approval of states or of a plan and a session decision stand once given, as a rejection does".
2. **The owner commit of a draft still dies with its session.** RC-023 speaks of approvals on the records branch; the owner commit is not one. If a session ends between that commit and its merge, #197 withdraws it and a new approval signs a new one. Recommended: keep.
3. **ADR-0013, point 4.4, still says "no end record of the session exists".** Proposed for its status line: "point 4.4 as added to by ADR-0022, (e), with RC-023: an end record refuses only what lies after it on the records branch".

## 6. Open or uncertain

- A change of a plan that the stop of the server paused needs `factory plan resume` before `factory merge` takes it. `factory merge` says so; the text at the stop does not.
- After the time of the grant the inbox still lists the change as ready to merge, with the time that has passed.
- "Not merged" is what the local clone knows.
- A changed policy moves `main`, so the core then refuses an open change for its base as well, whatever approval it has.
- Not run on GitHub, on Windows, in a browser or in a real project.

## 7. Tested

In the agent's own container (Linux), with throwaway keys and repositories. Every case of the rule asks `merge_rule.py` and the shipped gate script, which must agree.

- **Whole unit suite:** `1 failed, 3349 passed, 18 skipped in 587.99s`. The failure was `test_shell.py::test_no_hint_of_the_core_is_written_past_the_one_place`: a new sentence of the core named `factory merge` without its mark. I reworded that sentence; then `test_shell.py` and `test_session.py`: `189 passed, 1 skipped`. The whole suite was not run again after this change of one sentence and its test.
- **On the old code** (`src` of 3a9deca) 14 of the new or changed tests fail, among them every one that lets an approval count after an end. The tests of what stays refused pass on both, as they should.
- References 6 passed; `actionlint`, `make_gate_script.py --check`, `check_packages.py`, `ai_use_log.py`: exit code 0.

| Case of SR-047 | Test |
| --- | --- |
| counts to the last second of the grant, refused from the next on; one and two end records | `test_an_approval_before_the_end_record_counts_until_…` |
| after the end record, also between two; in one commit with it | `test_an_approval_after_the_first_end_record_…`, `test_an_approval_in_one_commit_…` |
| every other condition, with an end record after the approval | `test_every_other_condition_still_holds_…` (5 cases) |
| taken back with the human key; not by the ended session | `test_a_rejection_with_the_human_key_after_the_end_…`, `test_the_owner_takes_an_approval_…` |
| states, plan and decision before and after the end | `test_each_kind_counts_before_the_first_end_record_…` |
| grade 1; the plan run with the last signature | `test_a_grade_1_approval_counts_…`, `test_a_plan_run_merges_…` |
| close, stop of the server, last signature, with records the core wrote, to the merge on the simulated GitHub | `test_a_change_approved_in_a_session_merges_after_its_end` |
| after the time: refused, approved again, merged | `test_after_the_time_of_the_grant_…` |

## 8. Size

Source: 93 lines added and 44 removed in 6 files, and the generated copy of `merge_rule.py`. Tests: 247 added and 49 removed. The rest is specification and this report.
