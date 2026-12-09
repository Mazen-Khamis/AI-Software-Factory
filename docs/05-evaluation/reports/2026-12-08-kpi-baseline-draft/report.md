# Report: wp/kpi-baseline-draft

8 Dec 2026, coding agent (Claude Code), branch `wp/kpi-baseline-draft` from `origin/main` `6e03be5`. Documents only. Every number was read from the repository, from the records of `trusscalc` (a public clone, no login) or from the verification records; no minute was estimated. Nothing pushed; the owner pushes.

## 1. Read this first

1. **The counts found.** K1, interventions per accepted change: 7 steps for the one change made in a session (TASK-0004: approve the states, run, read the diff, open the session, approve by click or command, merge, close), 4 steps and a reading for a change of stage A without a session (TASK-0001, TASK-0003); for a work package of the factory itself at least 8 steps of the owner from the bundle to the merge, before any owner text. K4, autonomous share in `trusscalc`: 4 tasks, 5 runs, 3 runs completed with passed evidence and merged, 2 runs failed at the turn limit, both of TASK-0002, the task written to fail; 3 of 3 real tasks completed in one run with no human step between the start and the evidence; 0 rejections, 0 failed evidence.
2. **December in numbers.** 11 bundles in `C:\factory-handover` from 5 to 8 Dec (10 named in reports); 25 merges into `main` from 1 to 8 Dec, 17 from `wp/*` branches, 3 from `owner/*` branches (owner texts), 5 others; 7 direct commits of the owner on `main`; 35 commits by the agent's own Windows user since it exists (5 Dec 22:18), 8 by the owner in the same time.
3. **Elapsed times from the records**, which bound the active time from above: TASK-0004 14 min 31 s from the approval of its states to the merge (15 min 16 s to the close of the session), TASK-0001 6 min 24 s, TASK-0003 7 min 15 s; a run to its passed evidence 2 to 3 minutes each; the work package `wp/a1-init-polish` 61 minutes from the bundle to the merge, about 15 of them CI.
4. **The blanks the owner fills** (section 7 of the baseline): active minutes per change and per step for the first ten changes of stage B and, from memory, for the three of `trusscalc`; minutes per bundle for the next three packages (today only the owner's estimate of 10 to 15 minutes from the brief); minutes of the setup of `trusscalc` by hand and of `factory-init-test` with `factory init`; whether the two other repositories of stage A are read for K4 or `trusscalc` is the reference alone; the rules of counting of section 1, confirmed or changed.
5. **The setup, in steps:** 12 by hand over 18 sections of the guide (VR-013: 2 signed commits with 2 keys, 4 groups of settings in the browser) against 3 steps by hand, 2 runs of one command with about 9 confirmations and 2 readings (VR-016).

## 2. What was written

| File | Content |
| --- | --- |
| `docs/05-evaluation/kpi-baseline-v0.2.md` | Draft: the four indicators with the value found and the blanks; the rules of counting proposed; K1 with the step lists of TASK-0004, of TASK-0001 and TASK-0003, and of the work package `wp/a1-init-polish`, and the counts of December; K2 with the elapsed times and the blanks; K3 with the step lists of the setup by hand and with `factory init`, and their comparison; K4 with the table of the tasks and runs of `trusscalc` and what the rows of VR-012 and VR-014 say of the two other repositories; what the repository cannot give and how stage B gets it; the list of blanks; the sources |
| `docs/05-evaluation/reports/README.md` | one row for this report |
| `docs/ai-use-log.md` | row 86 |

## 3. Decisions taken

- **The rules of counting are proposed, not taken from the owner**, who named the indicators and not their units; a command that asks a passphrase counts as two interventions, because the passphrase is what a session removes. The counts change with the rules; the owner confirms or changes them (blank 5).
- **The step lists are built from the records and the verification rows**, not from memory: the times are the `created` fields of the records and the committer times of `trusscalc`; a step without a record (reading the diff) is counted because VR-015 names it, with no time.
- **The two other repositories of stage A were not cloned** (`factory-stage-a-agent`, `factory-stage-a-integration`): the brief named the records the reports name, and `trusscalc` is the reference project of CR-020; what VR-012 and VR-014 say of them is quoted, and reading them is a blank for the owner.
- **The owner's estimate of 10 to 15 minutes per bundle** (brief of 8 Dec 2026) is the one estimate in the document and is marked as the owner's, not as a measurement.
- **The bundles are counted from the files of the handover folder** (11), which the agent reads and does not change; reports name 10 of them (`wp-a1-init-fresh-fix` was carried into `wp/a1-init-polish` and has no report of its own).
- **VR-017's "HASH (factory)" and VR-016's "FACTORYHASH"**: the two placeholders of the commit cell were left as they are in the owner's verification record; the baseline cites the rows by number.

## 4. Open for the owner

The five blanks of section 7 of the baseline. Beyond them: whether FR-145 (active human time and lead time per change, approved for stage D) moves forward into stage B so that K2 is measured by the factory and not by hand; and whether the ADR-0015 proposal of this night (the agent pushes its own branches) is to be read as a K1 measure for the factory itself, because it would shrink the owner's steps per package to reading and merging.

## 5. Checks

| Check | Output |
| --- | --- |
| `pytest tests/unit/test_references.py tests/unit/test_protected_files.py` (container, the document tests) | `28 passed in 9.42s` |
| whole unit suite (container) | `1574 passed, 15 skipped in 947.35s`, exit 0 |
| `actionlint .github/workflows/*.yml src/factory/project_files/.github/workflows/*.yml` (container) | exit 0 |
| `tools/make_gate_script.py --check`; `tools/check_packages.py` (container) | `ok`, exit 0; `ok`, exit 0 |
| `python -I tools/check_protected_files.py origin/main HEAD` (Windows, after the commit) | `protected-files: no finding.`, exit 0 |

## 6. Diff size

One new document, one new report and two rows: about 200 added lines, no deletion.
