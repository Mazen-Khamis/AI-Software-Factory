# Clean-up After the First Live Session of RC-005: Report

6 Dec 2026, written by the coding agent (Claude Code). Branch `wp/a1-cleanup`, from `origin/main` at `d87c8c3`, four commits, one per task of the owner's brief. Not pushed: the handover is a bundle (section "Handover"). Every decision below that the brief did not take is the agent's and open.

## What the human should read first

1. **The session of 6 Dec 2026 ended because the owner closed it.** The end record `END-20261206T215147Z-0b843e` is written by one path only, `factory session close` at a terminal; neither the four hours nor the ten decisions of the grant had run out. The chain grant, approval, end, with what each field proves and what is not yet proven live, is in [2026-12-06-rc005-first-session.md](../2026-12-06-rc005-first-session.md).
2. **The merged tasks that said "needs you" were a bug, now fixed.** The re-keying of the owner (commit `cf4e432` of trusscalc) changed `.factory/allowed_signers`, so the frame state of every task changed and the approvals of 29 Nov cover the current states no more: "stale" is right and stays. The inbox, though, asked a new approval of states for TASK-0001 to TASK-0003, whose changes are on `main`; such an approval permits a new run that nobody waits for. The inbox now skips a task whose latest run is merged, and the workflow shows its state approval as completed, "the states approved for the merged run are no longer current", without a command. TASK-0004 was approved after the re-keying and was never affected.
3. **RC-005 and ADR-0013 are in force; 40 files still said otherwise and are corrected.** What only the owner may change is listed in section "For the owner", each with its line and the suggested text: the RC-005 row of `changes.md`, three lines and the acceptance of ADR-0013, the approval table of the RC-005 draft, a docstring of the rule that the shipped gate copies, the status tags of the command center contract, and the rewording of four requirement rows that RC-005 decides.
4. **ADR-0014 is proposed, not implemented:** why the guard refuses every command with a key from a package installed without `-e`, why it is weak even where it answers, and three options (a released version with a known digest; a release attested on GitHub; keys stay with the checkout), with the recommendation of the first in two steps and the third as the state until then.
5. **Nothing was run against GitHub** beyond a fetch of `origin/main` and a clone of trusscalc without a login, in a temporary folder; no key of the human was used.

## What was built

How to try the fix, in a container of the agent's own:

```
python -m pytest -q tests/unit/test_workspace.py -k merged_task
```

| Commit | Task | Files |
| --- | --- | --- |
| `33a4025` | 1. evaluation report | `docs/05-evaluation/reports/2026-12-06-rc005-first-session.md` (new, a file: the brief named the path), `reports/README.md` |
| `a931838` | 2. merged tasks ask nothing | `src/factory/cli/views.py` (`inbox` skips a task whose latest run is merged), `src/factory/cli/workflow.py` (`stages_of`: the stage of a merged task), `tests/unit/test_workspace.py` (`test_a_merged_task_whose_states_changed_afterwards_is_stale_and_asks_nothing_of_the_owner`, FR-146, FR-150) |
| `ab0a147` | 3. wording | 39 files: `record-formats.md`, `command-line.md`, `rights-and-credentials.md`, the contract, its mapping, `openapi.json` and five schemas (the `x-source` and description strings only), `coverage.md`, the rows FR-171 to FR-174, IR-028 and SR-047, the status line and the decision log of the RC-005 draft, RC-003 Draft 5, `docs/README.md`, the README of the command center, and comments or docstrings in `src/`, `tests/` and `tools/` |
| the last commit | 4. ADR-0014 | `docs/03-architecture/adr/ADR-0014-installed-package-trust.md` (new), `docs/README.md` (the index of decision records), `docs/03-architecture/spec/installed-package-trust.md` (a link to its decision record), one line of `command-line.md` the wording pass missed, this report, `reports/README.md`, `docs/ai-use-log.md` (row 78) |

## Decisions

1. **The fix lives in the derivation, not in the view.** `views.inbox` is the one place that says what waits for the owner (FR-146); `workflow.stages_of` draws from it. Both the command line and the command center take the change from there; the frontend was not touched.
2. **"Merged" is the phase of the latest run of the task.** A task whose latest run is merged waits for nothing, whatever its states do afterwards; a task that was merged once and then run again follows its latest run, as the workflow does already.
3. **The stage of a merged task is "completed", the status stays "stale".** The stage says what happened to that run; the status says that the states have moved since. Both are true, and the owner sees both.
4. **The status tags of the contract were not changed.** "Proposed" in the tables of `contract.md` and `core-mapping.md` and in `x-status` is a tag of the contract with its own rule (a Proposed field is optional in the schemas) and its own counts. Moving the session and decision operations and fields to "Implemented" is a change of the contract; it is listed for the owner. The source strings beside the tags no longer call RC-005 proposed.
5. **The source cells of the requirement rows now say "approved 6 Dec 2026"**, which repeats the row RC-005 of `changes.md` that the owner entered; the rewording of SR-006, FR-162, FR-164 and IR-021 that the row decides was not applied, because FR-164 was reworded by RC-008 in the meantime and the two wordings have to be reconciled by the approver.
6. **The status line of the RC-005 draft points at the row of `changes.md`**; the approval table of its section 9 stays empty for the owner, as the acceptance lines of a decision record do.
7. **The docstring of `merge_rule.py` was not changed**: the shipped gate is its copy (`tools/make_gate_script.py --check`), and a change to the copy is a change to a shipped file (ADR-0008, point 5).
8. **The evaluation report is a file, not a folder**, because the brief named the path; the index of the reports says so.

## For the owner

Places that say RC-005 or ADR-0013 is proposed or not in force and that only the owner changes:

| Where | Line | Says | Suggested text |
| --- | --- | --- | --- |
| `docs/02-requirements/changes.md`, row RC-005 | 13 | "Proposed, not in force: approval by a signed policy and a session key of its own" and "they take effect only with the approval of this row and are covered by no entry in `approvals.md`" | "Approved on 6 Dec 2026, in force: approval by a signed policy and a session key of its own" and "they took effect with the approval of this row on 6 Dec 2026" |
| `docs/03-architecture/adr/ADR-0013-session-key.md` | 3 | "Draft 2, section 7; not accepted and not in force." and "Belongs to the change record RC-005, which is not approved." | "Draft 2, section 7." and "Belongs to the change record RC-005, approved on 6 Dec 2026." |
| the same | 7 | "and the rows proposed with RC-005" | "and the rows of RC-005" |
| the same | 26 | "## Decision (proposed)" | "## Decision" |
| the same | 57 to 59 | "## Accepted by" followed by "Open" | the name and date of the acceptance, as the status line already says |
| `docs/02-requirements/change-requests/RC-005-session-key-draft.md`, section 9 | 142 | an empty approval cell | the approver and the date of the row in `changes.md` |
| `src/factory/merge_rule.py` and its shipped copy `src/factory/project_files/.factory/gate/approval_gate.py` | 35 and 42 | "Sessions (ADR-0013, proposed with RC-005)" | "Sessions (ADR-0013, RC-005)"; a docstring only, best taken with the next change of the gate (ADR-0008, point 5) |
| `docs/03-architecture/spec/command-center/contract.md` and `core-mapping.md`, `openapi.json`, `session.schema.json`, `decision.schema.json`, `event.schema.json` | contract.md 83 and 84; core-mapping.md 58, 59, 81 and 424 to 440; the `x-status` of the same operations and fields | "Proposed" for `getSession`, `decideChange`, the event `session.changed`, the fields `session.*` and `decision.*` | "Implemented": the core delivers the data today. This moves the counts in `contract.md` line 47 and `core-mapping.md` line 7 and makes the fields required in the schemas (a Proposed field is optional): a change of the contract, not of wording |
| `docs/02-requirements/05-security.md` SR-006, `01-functional.md` FR-162 and FR-164, `02-interfaces.md` IR-021 | 22; 116 and 118; 28 | the wording before RC-005 | the wording of section 8 of the RC-005 draft, which the approved row decides; FR-164 was reworded by RC-008 in the meantime and needs both |

Other to-dos of the owner that this work found:

- Confirm the motive of the close at 21:51 and the check run of pull request 8 of trusscalc (the report of the session, sections 3 and 1).
- Decide ADR-0014 (A, B or C) before `factory init` is built; its section "Open for the human" has four questions.
- The pull request of this branch; the owner merges.

## What is uncertain or not done

- **The check run of `approval-gate` for the merge of 6 Dec 2026** was not read; the brief says it passed, the clone shows the merge.
- **Whether trusscalc shows the three tasks right now** needs the owner's `factory workflow` or the command center after the merge of this branch; the test reproduces the case with a changed test support file, not with a changed list of signers, because the derivation does not care which of the four states moved.
- **The research notes** under `docs/07-optimization/research/` still say "planned RC-005" in two places; they are dated snapshots and were left as they are.
- **The integration tests** are deselected by default and were not run.

## Checks

All in a container of the agent's own, built from `.devcontainer/Dockerfile` (image `factory-agent-own:a1`, Python 3.12.16). Nothing was installed on the machine of the human.

| Check | Real output |
| --- | --- |
| targeted after task 2 (`test_workspace.py`, `test_cli.py`) | `113 passed in 261.77s (0:04:21)`, exit 0 |
| targeted after task 3 (`test_command_center_contract.py`, `test_records.py`, `test_decision_route.py`) | `152 passed in 73.08s (0:01:13)`, exit 0 |
| whole suite, final tree (`python -m pytest -q`, every folder of `tests`, integration deselected) | `1520 passed, 15 skipped, 42 deselected in 889.01s (0:14:49)`, exit 0 |
| `actionlint .github/workflows/*.yml` | `actionlint ok` (no finding), exit 0 |
| `tools/check_protected_files.py origin/main HEAD` | `protected-files: no finding.`, exit 0, on the final commit |
| `tools/make_gate_script.py --check`, `tools/check_packages.py` | `ok`, `ok`, exit 0 |
| delete pass over the diff of each commit | done |

## Diff size

Against `origin/main` (`git diff --stat`): 48 files changed, about 380 insertions(+) and 120 deletions(-). About 120 lines are the wording pass (one line changed per place in 39 files), about 150 the two reports and the ADR; the code of the fix is 7 lines in two modules and one test of 17 lines.

## Handover

The branch is `wp/a1-cleanup`, from `origin/main` (`d87c8c3`). The bundle `C:\factory-handover\wp-a1-cleanup.bundle` holds the four commits. In the owner's own clone:

```
git fetch C:\factory-handover\wp-a1-cleanup.bundle wp/a1-cleanup:wp/a1-cleanup
git switch wp/a1-cleanup
git push -u origin wp/a1-cleanup
```

Then a pull request from `wp/a1-cleanup` to `main`, with this report as its description.
