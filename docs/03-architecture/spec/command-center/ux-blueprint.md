# Command Center: UX Blueprint

Status: **proposal, not approved.** Draft 1, 3 Dec 2026. Describes what each screen shows and which resource of the [contract](contract.md) feeds it. It fixes no layout, no colours beyond the four of the traffic light, and no framework. Statuses of the data (Implemented, Approved, Proposed, Future) are those of the contract; a screen built today against the mocks shows Proposed data as if it existed.

## 1. Principles of the interface

1. **Open on what waits.** The first screen answers "does anything need me?" in under ten seconds (QR-021).
2. **Every value can be traced.** A colour names its rule and its records; a number names what it counts; a click leads to the record (FR-161).
3. **Nothing on a screen signs.** Where a decision is needed, the screen shows the command and a control that copies it. There is no approve button (contract, hard limits).
4. **Say how old the picture is.** Every screen shows the time of derivation and marks stale and partial data.
5. **Colour never alone.** Each state has a word and a glyph next to its colour.
6. **Empty is a state with a sentence**, never a blank area.

## 2. Screens and their resources

| Screen | Purpose | Resources | Events that refresh it |
| --- | --- | --- | --- |
| Overview | all projects at a glance, exceptions first | `overview` | `light.changed`, `inbox.item_added`, `inbox.item_resolved` |
| Project view (HUD) | one project: requirements, tasks, runs, graph | `project`, `graph`, `activity`, `environment` | `record.added`, `run.phase_changed`, `task.status_changed`, `check.changed`, `graph.updated` |
| Inbox | everything that waits, across projects | `inbox`, `commands` | `inbox.item_added`, `inbox.item_resolved` |
| Chain | the chain of a requirement, to the record | `chain`, `verification` | `record.added`, `check.changed` |
| Cloud panel | the assistant: text, voice, proposals | `utterance`, `proposals`, `session` | `utterance.changed`, `proposal.changed`, `session.changed` |
| Public view | read-only, static | `public` | none; it is exported |

Cost has no screen of its own in this draft: it is a panel of the overview and of the project view, fed by `cost`. FR-160 names cost as one of five views of stage C; whether it becomes a screen is a decision for then.

## 3. Overview

**Shows.** A header line with the counts per colour and the total of waiting items. Below it the exceptions, most urgent first: red before yellow, then the oldest first. Each exception is one line: project, the rule in words, since when, and the command. Below that one row per project: colour with its word, the rule, waiting items, runs (open, merged, total), the newest record with its time, the estimated cost with the label "estimate".

**From.** `overview.exceptions`, `overview.projects`, `overview.totals`.

| State | What the screen says | Fixture |
| --- | --- | --- |
| Normal, nothing waits | "Nothing waits for you." and the rows, all green | `overview.normal.json` |
| Something waits | the exceptions on top | `overview.warning.json` |
| No project | "No project is known." with the action of `next` | `overview.empty.json` |
| Platform did not answer | grey light with its rule; a banner "from local records only" | `overview.partial.json` |
| Error | the text of `error`, the command of `next`; nothing else | `overview.error.json` |

## 4. Project view (HUD)

**Shows.** The identity of the project (name, repository, confidentiality, approvers). Its traffic light with the rule. The requirements, each with its tasks and their derived status (`not approved`, `approved`, `implemented`, `verified`, `stale`). The table of runs as `factory status` shows it. A summary of what the factory did: changes merged and verified, approvals, rejections, decisions, steps done by the factory. A panel of agent activity: for each open run its phase, the time since the start against its limit, and for ended runs the reason. A panel of the environment: the failed checks of `doctor`, or one line when none failed.

**The graph.** Two graphs can be shown, never mixed: the chain of records (section 6) and the graph of the code from `graph`. The graph of the code is drawn by the command center's own component from nodes and links; links marked `INFERRED` or `AMBIGUOUS` are drawn differently from `EXTRACTED`. The panel names the tool, its version, the commit and when it was generated; when the commit is not the head of the default branch it says "made from an older state".

| State | What the screen says | Fixture |
| --- | --- | --- |
| Normal with an open decision | as above | `project.warning.json` |
| New project | "No requirement yet." with the action of `next` | `project.empty.json` |
| No graph | "No graph of the code. The command center does not run the tool." | `graph.empty.json` |
| Graph refused by the adapter | the text of `error`; the rest of the screen stays | `graph.error.json` |
| Run without a run record yet | phase `agent`, started "not yet" | `activity.warning.json` |
| Unknown project | the text of `error` | `project.error.json` |

## 5. Inbox

**Shows.** One list across projects. Each item: the kind in words (states to approve, change to approve, blocker, ready to merge, open run), project, task, run, the reason, since when, and the command with a control that copies it. Items a human decides come first; an open run, which waits for no decision, is listed below and marked so. Filters: project, kind.

**From.** `inbox.items`; the words of the kinds are those of the command line; `commands` tells which key a command needs, shown as "human key" or "recording key".

| State | What the screen says | Fixture |
| --- | --- | --- |
| Items | the list | `inbox.normal.json` |
| Empty | "Nothing waits for you." | `inbox.empty.json` |
| Stale | the list and "the clone was last fetched at …" | `inbox.warning.json` |
| Platform error | the text of `error` and "try again; nothing was changed" | `inbox.error.json` |

What the inbox must not become: a second backlog. It lists only what the core says is waiting. Snoozing or reordering by hand is not in this draft.

## 6. Chain

**Shows.** For one requirement a layered graph from left to right: requirement, tasks, tests, approval of the states, work order, run, evidence, approval of the change, merge commit; rejections, blockers and decisions where they exist. A node of a record shows its kind, its time, who signed it and the signature state as a word: verified, invalid, not checked. A click opens a side panel with the fields of the record and, for a run, its verification: the two checks, each evidence with result, test state, attestation and the link to the run of the platform.

**From.** `chain.graph` for the picture, `chain.tasks` for the side panel, `verification` for a run.

| State | What the screen says | Fixture |
| --- | --- | --- |
| A merged chain | the full graph | `chain.normal.json` |
| A requirement without a task | one node and "No task for this requirement." | `chain.empty.json` |
| A signature is invalid or was not checked | the node marked; a banner "do not approve or merge" with the action of `next` | `chain.warning.json` |
| Verification failed | check `failure`, evidence `failed`, the command to decide the blocker | `verification.warning.json` |
| Unknown requirement | the text of `error` | `chain.error.json` |

## 7. Cloud panel (the assistant)

Proposed extension; the rest of the command center works without it.

**Shows.** A text field and a push-to-talk control. The current utterance with its state as a word: provisional (grey, still changing), corrected (the earlier text struck through), abandoned (removed after a moment), committed. Below it the answer of the assistant, and its proposals, each with what it is grounded in and, if it has one, the command to copy. A line that is always visible: "The assistant reads, summarises, navigates and proposes. It cannot approve." A small read-only card of the session: which policy is in force, whether a session of the human key is open and until when.

**From.** `utterance`, `proposals`, `session`.

| State | What the screen says | Fixture |
| --- | --- | --- |
| Speaking | the provisional text | `utterance.provisional.json` |
| Corrected | old text struck, new text | `utterance.corrected.json` |
| Committed with a navigation | the screen changes; the proposal is marked "shown" | `utterance.committed.json`, `proposals.normal.json` |
| Abandoned | nothing happens | `utterance.abandoned.json` |
| Asked to approve | "An utterance is never an approval." and the command for the terminal | `utterance.error.json` |
| No policy | "No policy is in force; every approval asks for the passphrase." | `session.empty.json` |
| Policy not validly signed | a warning; "no session can be opened" | `session.warning.json` |

Rules of the panel: only a committed utterance reaches a model. A navigation happens at once, because it can be undone by navigating back. Nothing else happens without a click on a proposal, and a click on a proposal only shows or copies.

## 8. Management by exception

**Traffic light.** One colour per project, derived by rule, never set by a person or an agent. The rule and its records are always shown next to the colour.

| Colour | Rule (code) | Fires when |
| --- | --- | --- |
| red | `blocker_open` | a blocker has no decision |
| red | `check_failed` | a required check of an open change failed |
| red | `signature_invalid` | a record of the project has no valid signature of its role |
| red | `environment_failed` | a check of `doctor` failed |
| red | `limit_hit` | a run ended at its time, turn or run limit and its blocker is open |
| yellow | `decision_waiting` | states, a plan or a change wait for approval, a change is ready to merge, or an approved plan is to be run |
| yellow | `state_stale` | a task is `stale`: its approved states are no longer the current ones |
| yellow | `run_in_progress` | a run is open and within its limits |
| yellow | `anomaly` | Future: a run lies far from the median of the project (section below) |
| grey | `platform_unreachable` | the picture is from local records only |
| green | `nothing_waits` | none of the above |

When several rules fire, the project takes the most severe colour and the rule that fired first in the order of the table; all of them appear as exceptions. All rules are Proposed; each can be computed from what the core delivers today except `anomaly`.

**Hard limits.** The limits of a task (time, turns, runs) exist in the core and end a run with a blocker; the command center shows them in the activity panel as "12 of 30 minutes". A budget per project is an approved requirement of stage B (FR-144) and has its place in `cost.budget`, which is null today.

**Anomalies (Future).** Once about ten runs of a project exist: a run whose duration or estimated cost has a modified z-score above 3.5 against the median of the project is yellow, with both numbers shown. Below ten runs the rule is silent. The research gives the formula and its source (`docs/07-optimization/research/sources/E-G-memory-and-exceptions.md`, G4).

**Digest (Future).** One text per day from `digest`: merged, waiting with age, limits hit, estimated cost. Short enough to be read aloud. It replaces notifications; the command center sends none (FR-142).

**Order across projects.** Fixed, not chosen: red before yellow; within a colour the oldest first; an open run last. A weighting by value or cost of delay is not in this draft.

## 9. Public read-only view

**Shows.** A static page: when it was generated and from which contract version; per open project its name, repository, colour with the word of its rule, five counts (requirements, tasks, tasks verified, changes merged, items waiting) and the time of the last merge. A sentence that says: decisions are made locally; this page is a copy and shows nothing that can be changed.

**From.** `public`, written to a file by an export. No server, no login, no script that loads data from the machine.

| State | What the page says | Fixture |
| --- | --- | --- |
| Projects | the rows | `public.normal.json` |
| None | "No open project." | `public.empty.json` |
| A project is not open | it does not appear; the export says why on the terminal | `public.error.json` |

Never on this page: folders, names of accounts beyond the repository, texts of requirements and tasks, reasons in words, identifiers of runs and records, cost, the graph of the code, anything of a project that is not `open`.

## 10. Common elements

- **Derivation line** on every screen: "live, 09:30, records `a1b2c3d`" or "mock"; "stale" and "partial: platform" as words.
- **Command chip:** a command in fixed-width text with a copy control and the key it needs. It is never a link that runs something.
- **Record link:** every identifier leads to the chain, to the node of that record.
- **Error panel:** the text of `error`, its code in small type, and the content of `next`. The outcome decides the tone: `usage` is a hint, `environment` and `platform` are warnings, `refused` names the rule.
- **Keyboard:** every screen is usable without a pointer; the push-to-talk control has a key.

## 11. Not in this draft

Approving, rejecting and deciding in the interface (FR-162, stage C; see [decisions-and-risks.md](decisions-and-risks.md), D-4). Several users, sign-in and invitations (SR-002 to SR-004, stage C). Starting a run from the interface. Editing requirements and tasks. A three-dimensional view. Notifications. A view per agent role (stage B).
