# Command Center: Information Architecture for Stage B

Status: draft of a coding agent, 12 Dec 2026, for the owner's decision. Not reviewed. Follows the [audit](audit-stage-b.md); the technology is [ADR-0017](../../adr/ADR-0017-frontend-technology.md), the actions are [ADR-0018](../../adr/ADR-0018-actions-from-the-browser.md), the look is the [design brief](design-brief-stage-b.md), the order of work is the [roadmap](roadmap-ui.md). Nothing here is built; nothing here changes the contract's hard limits: the core decides, the browser shows, and no control signs (contract, section 1; FR-164 with its two exceptions FR-174 and IR-028).

## 1. The spine

One path, from the whole to the proof, each level a screen or a panel, each item with an address (FR-167):

```text
Factory (portfolio)  →  Project  →  Intent and Draft  →  Task  →  Run  →  Evidence and Decision
```

| Level | What it is in the core | Record or file | Screen |
| --- | --- | --- | --- |
| Factory | the registry and `factory portfolio` (RC-012) | `projects.toml` (paths only) | Factory overview (today: Mission Control + Projects) |
| Project | one clone with its frame | `.factory/frame.yaml`, requirements, tasks | Project workspace (today: Project) |
| Intent and Draft | the branch `draft/TASK-…` (RC-013) | `intent.md`, `questions.md`, `answers.md`, `rejected.md`, `notes.md`; the draft files | Intent and draft review (new) |
| Task | a task with its states and their approval | `tasks/TASK-….yaml`, `approvals/states/APR-…` | Task workspace (today: Workflows + inspector) |
| Run | one attempt: work order, run record, agent, change | `workorders/`, `runs/`, the task branch | Live run (today: Workflows + Activity) |
| Evidence and Decision | the verification and what the human decided | `evidence/EV-…`, `approvals/changes/`, `rejections/`, `decisions/` | Evidence; Decisions |

The eight screens of FR-167 stay as the navigation. The six views of the design brief are the five of the brief plus Decisions, and they sit on this spine: Factory overview = Mission Control with the portfolio folded in; Project workspace = Projects/Project; Intent and draft review = a new view under a project; Task workspace = Workflows with the inspector; Live run = a run opened from Workflows or Activity; Evidence and Decisions keep their screens.

## 2. The screens, what each shows, how one moves

| Screen | Shows | From here one goes to | The assistant on this screen |
| --- | --- | --- | --- |
| **Factory overview** (Mission Control) | every project as a tile with its light, what waits, the open runs, the last activity, the session and setup state (`/v0/portfolio`); above them the inbox across projects, decisions first; the sum of estimated cost | a project (tile), an inbox item (its screen), a run (Live run) | answers "what needs me today" across projects; names the item and offers the address (`navigate`), never the action |
| **Project workspace** (Project) | top left the graph of the project: requirements → tasks → runs → evidence → decisions, with drafts as dashed nodes (ADR-0018 keeps it read-only); right of it the facts and the light; below the requirements with their tasks, the latest runs, the code graph as a tab | a requirement (Chain), a task (Task workspace), a draft (Intent and draft review), the intent field (UI.2, if ADR-0018 allows) | explains a node when asked; summarises the state of the project; in UI.2 drafts the intent text with the human, who submits |
| **Intent and draft review** (new, under Project) | the intent as typed; the questions with their assumptions; the answers; the draft: requirement, task, acceptance tests side by side with the form they must have; after a rejection the diff against the rejected draft file by file and the notes of the agent (RC-013 as built on 12 Dec 2026); the reasons of earlier rejections; the one approval that follows and what it signs | the task once approved (Task workspace); the inbox item of this draft (Decisions) | reads the draft with the human: "which assumptions does it make", "what did the redraft change"; proposes an answer or a reason as text the human edits; never submits |
| **Task workspace** (Workflows) | the task with its seven stages across all its runs; the states, requirement and tests it was approved with; the limits used; the inspector follows the selection (FR-168) | a run (Live run), the requirement (Chain), the evidence of a run (Evidence) | explains a stage and its next command; in UI.2 proposes `run`, which the human confirms (if ADR-0018 allows) |
| **Live run** (a run opened from Workflows or Activity) | the run's phase, agent, model, turns and minutes used of the limits, the platform run with its link, the change package once made, the two checks, the evidence; the event stream shows each change as it comes (UI.1 needs the `activity` and `verification` resources of the contract) | the task, the evidence, the decision of the change (Decisions) | explains what the run is doing and what waits for the human after it |
| **Evidence** | per run the two required checks, each evidence with result, test state, attestation and platform run; the trace from requirement to test to run | the run, the requirement, the task | answers "what is verified, what is only generated" from the records |
| **Decisions** (inbox) | everything that waits for the human across projects, decisions first, each with what it rests on beside it: for a change the evidence, for a draft the draft, for a blocker the reason; the dialog of FR-174 for a change in a session; in UI.2 the dialogs ADR-0018 allows | the item's home screen | never a decision; it may summarise the evidence beside the item |
| **Activity** | every record and, in UI.1, the commits of draft branches as events of their own kind; new ones marked since the last visit | the record's home | — |
| **Agents** | the coding agent and the drafting agent (two roles since ADR-0016) with models, runs, outcomes and time | the runs of an agent | — |
| **Costs** | per project and the sum; the drafting job's use once the core keeps it; the assistant's use (FR-170) | — | — |

Movement: the address bar is the state (FR-167); every object of the spine has an address `#/projects/{p}/…`; the palette (Ctrl+K) jumps to any of them; the inspector shows the selected object on every screen; a breadcrumb at the top of the main area shows the spine from the factory to the selected object, each part a link.

## 3. What the assistant is, on every screen

The assistant (FR-170, ADR-0012) stays what it is: a reader with a closed list of tools, a key of its own, no control that decides. The change proposed here is where it lives: a panel of its own at the right edge, always open, that shows on every screen (a) what it reads right now (the view and the records), (b) the conversation, (c) its last proposal as text with the command to copy. "A visible presence" means the panel, the record of what it read, and the use counter; it does not mean an avatar, an animation or a voice. Its tool list grows with the resources UI.1 adds (drafts, portfolio); its answer may name an address; it never submits a form, never opens a dialog, never holds a token (FR-174).

## 4. What waits for B.3 and B.4

| Marked plainly | Why it waits | Where it will appear |
| --- | --- | --- |
| Plans: an approved plan of several tasks, autonomous runs with graded approvals | B.3 changes what a session may approve (FR-171, SR-047; portfolio.md, section 9) | Project workspace: a plan as a group of tasks; Decisions: an approval of a plan |
| The General Manager: an agent that reads the portfolio and proposes | B.4, its own change record; "decides nothing" | Factory overview: proposals as a list; the assistant panel |
| Project agents (one team per project) | B.5 | Agents as a graph of roles per project |
| Creating a project from the browser | "later" in portfolio.md, section 9: `factory init` stays the owner's command with the owner's `gh` login (SR-048) | Factory overview: only the command as text |
| The hosted mode (IR-022) | stage C | — |

## 5. What this architecture does not do

- It adds no screen to the eight; it adds one view under Project (Intent and draft review) and one opened from Workflows (Live run), both addressable.
- It moves no decision into the browser: what the browser may start is ADR-0018, and until it is accepted, every command stays text to copy.
- It computes no status: every light, count and state is a field of the answer of the core (FR-164); the graph of a project is drawn from the fields the core delivers, not derived in the page.
