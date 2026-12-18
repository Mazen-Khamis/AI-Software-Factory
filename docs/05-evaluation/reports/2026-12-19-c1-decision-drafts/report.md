# wp/c1-decision-drafts: Two Drafts for the Owner's Decision on Stage C.1

Branch `wp/c1-decision-drafts` from `main` at `a26e7af`. Documents only, no code. Nothing is accepted.

## 1. What to read first

1. [RC-018](../../../02-requirements/change-requests/RC-018-stage-c1-draft.md), sections 2 and 3: the four flows and the eight proposed rows. Section 3.4 lists the rows that would need new wording: FR-174, FR-173, SR-047, FR-164 and IR-025.
2. [ADR-0022](../../../03-architecture/adr/ADR-0022-session-at-server-start.md), the open point on `approve task --from`. Neither answer works without a change to the gate. Answer 1 also changes ADR-0009, point 2, which is accepted.
3. The twelve-hour session triples the window of the risk ADR-0013 accepted, and it now covers more kinds of record. ADR-0022 says so plainly.
4. RC-018, section 4: the vision change, ready to copy into `docs/01-vision/changes.md` as version 1.2. `vision.md` itself is unchanged.

## 2. What was written

- `docs/02-requirements/change-requests/RC-018-stage-c1-draft.md`, in the form of the RC-013 draft: the row, the purpose and the flows, the proposed rows, the rewordings, the vision change, the "done when", the order, and the open points.
- `docs/03-architecture/adr/ADR-0022-session-at-server-start.md`, proposed, 19 Dec 2026: context, decision (a) to (e), the open point with its evidence, alternatives, consequences and risk.
- One row RC-018 in `docs/02-requirements/changes.md`, marked "Proposed, not approved (draft)", with the approval cell empty.
- `docs/README.md`: the ADR range now reads ADR-0001 to ADR-0022, and ADR-0022 is named as proposed.
- The log `docs/ai-use-log/2026-12-19-c1-decision-drafts.md` and this report.

## 3. Decisions taken

1. The rows keep the identifiers the task gave. FR-193 stays free, and the draft says so.
2. The new rows carry the stage `C`, because there is no stage label "C.1" in the requirement files; the text of each row names C.1.
3. The rewordings are listed in RC-018, section 3.4, and are not made. FR-173 and SR-047 were not named by the task. They forbid exactly what ADR-0022 (b) allows, so they are listed too.
4. The evidence on the draft's owner commit comes from the code (`draft.py`, `merge_rule.py`, `records_branch.py`) and from github-and-ci.md, sections 7.1 and 7.2. It was not tried against GitHub.
5. On Windows Hello, public reports name `ecdsa-sk`, non-resident, on Windows 11 as the working case. They report that `ed25519-sk` asks for a USB key instead. The ADR states this as not established and to be tried on the owner's machine.

## 4. Uncertain or not done

- Today's policy is one file per project and has no field for projects or for a budget per plan. ADR-0022 (b) needs both. A server for several projects needs one grant per project, or a grant that names several. This is open point 2 of RC-018.
- FR-195 has the server call the application functions. IR-028 today runs the core in a process of its own. Where the session key is used under SR-055 is open point 3 of RC-018.
- Neither draft states how the public view is hosted. This is open point 4 of RC-018.

## 5. Checks

```
tests/unit/test_references.py tests/unit/test_ai_use_log.py: 13 passed
tools/check_protected_files.py origin/main HEAD: protected-files: no finding. (exit 0)
```

## 6. Diff size

6 files changed, all documents: 235 lines added, 1 removed (the ADR range of the map).
