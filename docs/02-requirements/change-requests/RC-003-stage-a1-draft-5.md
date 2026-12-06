# RC-003 (draft 5): Stage A.1, the Factory Operated from a Command Center

Status: **proposed, not approved.** Draft 5, 3 Dec 2026, written by a coding agent from a task of the human. It replaces sections 3 to 5 and decisions D-3 and D-6 of [Draft 3](RC-003-stage-a1-draft.md); everything else of Draft 3 stands (the row for `changes.md`, the acceptance criteria, D-1, D-2, D-4, D-5, D-7) until a full draft merges the two. No Draft 4 is in the repository. It uses the [research](../../07-optimization/research/executive-summary.md) and the [contract](../../03-architecture/spec/command-center/contract.md), both not reviewed.

## 1. Scope of stage A.1, until 15 Jan 2027

| No. | Item | Limit |
| --- | --- | --- |
| 1 | **Command center v0**, local, read-only: overview, project, inbox, chain. After these: a graph of the code made by Graphify, and live updates | shows what the core delivers; computes no status; writes no record |
| 2 | **Assistant** as a text field: it reads, summarises and navigates | it never approves, never signs and never runs a command |
| 3 | **Approval by a signed policy plus a key unlocked once per session** | its own change request, RC-005, written only after the development agent runs under its own Windows user (D-5 of Draft 3) |
| 4 | **`factory init`** | as in Draft 3, section 3, outcome 1 |
| 5 | **A minimal public view**, read-only | a static export; nothing is decided or approved there |

The other outcomes of Draft 3 (guided execution, reliable integration, the time log) are not changed by this draft.

## 2. Decisions proposed for the human

| No. | Proposed decision | What it changes |
| --- | --- | --- |
| P-1 | The assistant uses an API key with a spending limit, not the subscription login. | ADR-0007 names subscriptions only and must change; an accepted record is changed by the human, not by an agent |
| P-2 | The development agent gets its own Windows user before RC-005 is written. | D-5 of Draft 3 becomes a precondition of item 3; E-1 of Draft 3 is no longer only deferred |
| P-3 | The command center moves from stage C into stage A.1. | section 5 and D-6 of Draft 3; FR-141, FR-160, FR-161, FR-163, IR-024 and QR-021 are approved for stage C and move forward in part, which needs their rows in `changes.md` |

## 3. FR-162

FR-162 (approved, stage C) requires approvals in the command center. Proposed reading for stage A.1 and after:

- An approval in the **local** command center happens only by an explicit action of the human, and the core signs it with the session key (RC-005). The command center itself never signs.
- **Never** from the public view and never from the assistant: neither may create approval evidence.
- Until RC-005 is approved and built, the command center stays read-only and shows the command to run in the terminal (done: RC-005 approved and built on 6 Dec 2026).

The contract (Draft 1) excludes every operation that creates approval evidence. With this reading its hard limit holds for version 0 and is reopened by RC-005 only.

## 4. Open before approval

- New or moved requirements for items 1, 2 and 5 are not written; nothing may be built as accepted work before they are.
- Acceptance criteria for the command center, the assistant and the public view are missing (Draft 3 has AC-1 to AC-6 only).
- Whether six weeks carry five items is not estimated; the contract's risk register names this (R-14).
- E-3 of Draft 3 (approval without a human decision) stays excluded: item 3 unlocks a key, the decision remains the human's.

## 5. Approval

| Approved by, date |
| --- |
| Mazen Khamis, 3 Dec 2026 |
