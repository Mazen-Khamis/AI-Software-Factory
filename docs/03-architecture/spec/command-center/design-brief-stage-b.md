# Command Center: Design Brief for the Mockups of Stage B

Status: draft of a coding agent, 12 Dec 2026, for the owner's decision. Not reviewed. A brief for mockups, not a mockup: five views, each with its layout, its hierarchy of information, its primary interactions and what it must never do; then the proposal that extends `tokens.css`. The rules of the skill `command-center-ui` hold throughout: data first, decoration never; colour never alone; every screen with its five states; keyboard first; `prefers-reduced-motion` respected. The vision's look (section 5: dark anthracite, subtle neon accents, grid patterns, node graphs, "clear, professional and functional") is read through QR-024: a dark, readable design.

## 1. The grid every view shares

```text
┌──────────────────────────────────────────────────────────────────┬──────────────┐
│ top bar: factory ▸ project ▸ object   lights   session   source  │  assistant   │
├──────┬───────────────────────────────────────────────────────────┤  (always     │
│ nav  │  main: the view                                           │   present:   │
│ 8    │                                                           │   reads,     │
│ keys │                                                           │   conversa-  │
│      ├───────────────────────────────────────────────────────────┤   tion,      │
│      │  bottom: timeline · verification history · counts · cost  │   proposal)  │
└──────┴───────────────────────────────────────────────────────────┴──────────────┘
```

Density: 13 px base in the main area (14 px today), line height 1.45, rows of 28 px in tables, 4 px spacing scale, panels without padding beyond 8 px. The inspector of today becomes the right third of the main area when an object is selected; the assistant keeps the right edge. One grid pattern under the HUD canvas only (the graph), 1 px lines of `--rule` at 32 px, never under text.

## 2. The five views

### 2.1 Factory overview

| | |
| --- | --- |
| Layout | the inbox across projects as the first band (decisions first, each row with its light, its kind, the project, since when, the decision it needs); below, one tile per project in a grid of 3 to 4 per row; a thin band of sums at the bottom (open runs, waiting items, estimated cost, "estimated, not billed") |
| Hierarchy | 1 what waits for the human (coral), 2 what is blocked (red), 3 what moves (blue), 4 what is quiet (dim); a tile shows light, name, waiting count, open runs, last activity, session (open until), setup state |
| Primary interactions | open a project (tile); open an inbox item on its screen; filter the inbox by kind; switch the sort of tiles (attention first, name) |
| Must never | start anything; show a count the core did not deliver; hide a blocked project below the fold |

### 2.2 Project workspace

| | |
| --- | --- |
| Layout | top left (half the width, a third of the height): the graph of the project, requirement → task → run → evidence → decision, drafts as dashed nodes, the selected object lit; top right: the facts (light, reason, repository, confidentiality, agent, session) and the sums; below: the requirements with their tasks and states, the latest runs, the code graph as a tab |
| Hierarchy | 1 the graph with what is lit (blocked, waiting), 2 the facts, 3 the lists |
| Primary interactions | select a node (the inspector follows; the lists scroll to it); zoom, pan, fit on the graph; open a draft node (Intent and draft review); in UI.2 a field "intent for TASK-…" that opens the dialog of ADR-0018 |
| Must never | compute a node's state in the page; draw a node the core did not deliver; let a node act (a click selects, never approves or starts) |

### 2.3 Intent and draft review

| | |
| --- | --- |
| Layout | left column: the intent as typed, the questions with their assumptions, the answers, the reasons of rejections (a timeline of the branch); right, wide: the draft as three panes with tabs, requirement, task, acceptance tests, each shown against its form; after a rejection a fourth tab "changes against draft N" with the diff file by file and the notes of the agent; at the bottom the one step that follows (answer, reject with reason, approve) with its command |
| Hierarchy | 1 what the human must decide now (answer, reject, approve), 2 the draft, 3 the history |
| Primary interactions | read; copy the command; in UI.2 the dialogs "answer", "reject with reason" of ADR-0018; the approval always as a prepared command for the terminal, with the states it will sign listed |
| Must never | edit a draft file; approve; show a draft the core refused (a refused patch is not on the branch); hide an assumption |

### 2.4 Task workspace

| | |
| --- | --- |
| Layout | the task's band: identifier, requirement, states approved (frame, requirement, task, tests with their hashes), limits; below, the seven stages as a horizontal canvas, one row per run (the latest on top), the stage glyphs with their state word; the inspector at the right third follows the selection |
| Hierarchy | 1 the stage that waits or is blocked (lit), 2 the latest run, 3 earlier runs folded |
| Primary interactions | select a stage or a run; open the run (Live run); copy the next command; in UI.2 "start a run" as a dialog if ADR-0018 allows it |
| Must never | start without the dialog; show a stage state not delivered by the core; collapse the blocked stage |

### 2.5 Live run

| | |
| --- | --- |
| Layout | the run's band: identifier, task, agent, model, phase; two gauges as plain bars with numbers: turns used of the limit, minutes used of the limit; the platform run as a link; below, the phases as a vertical list that fills as events arrive (work order, start, agent, package, checks, evidence, decision, merge), each with its time and its record; the change package and the two checks as rows with their results |
| Hierarchy | 1 the phase now, 2 what waits after it (the decision), 3 the record of each step |
| Primary interactions | follow; open a record; open the evidence; the decision dialog of FR-174 when the change waits and a session is open |
| Must never | show progress inside a phase the core does not report (the contract: "progress inside a phase does not exist"); animate anything longer than 200 ms; poll faster than the event stream |

## 3. The tokens: a proposal that extends `tokens.css`

The ten tokens of today stay with their values and names; nothing built breaks. What is added: a second surface level, the meaning of the four accents, status colours as names, a type scale, spacing, borders, the graph, focus and motion. Every colour below is a `light-dark()` pair; the ratios are WCAG contrast of the text colour on the surface, computed for the proposal (dark panel `#12151b`, dark page `#0b0d11`; light panel `#ffffff`, light page `#eef0f3`).

### 3.1 Surfaces and text

| Token | Dark | Light | Use | Ratio of `--ink` on it (dark / light) |
| --- | --- | --- | --- | --- |
| `--bg` (today) | `#0b0d11` | `#eef0f3` | the page | 15.4 / 15.1 |
| `--bar` (today) | `#0f1217` | `#f4f5f7` | top bar, nav | 14.9 / 15.8 |
| `--ed` (today) | `#12151b` | `#ffffff` | panels | 14.5 / 17.3 |
| `--raised` (new) | `#171b22` | `#f7f8fa` | a row on hover, a selected tile, a dialog | 13.7 / 16.3 |
| `--selection` (new) | `#1a2a4a` | `#dfe7fb` | the selected row or node, behind text | 11.3 / 13.9 |
| `--rule` (today) | `#222833` | `#e1e5eb` | borders, grid lines | — |
| `--ink` (today) | `#e1e5ec` | `#171b22` | text | as above |
| `--dim` (today; light value changed) | `#7c8596` | `#5f6878` (today `#687182`, 4.30 on the light page: below 4.5) | secondary text | 4.92 on the dark panel, 5.23 on the dark page / 5.62 on the light panel, 4.92 on the light page |

### 3.2 The four accents and their meaning

| Token | Dark | Light | Meaning (one meaning each, never decoration) | Ratio on panel (dark / light) |
| --- | --- | --- | --- | --- |
| `--fn` blue (today) | `#8ab4ff` | `#2350c4` | **the human moves**: links, selection, focus, the address; the live indicator of the event stream | 8.75 / 6.96 |
| `--act` coral (new; today `--kw` "highlights in code") | `#ff9e7a` | `#b8431b` | **the human must decide**: an inbox item, a draft waiting, the one approval that follows; the kind of the decision in words beside it | 9.07 / 5.44 |
| `--str` amber (today) | `#e8c66f` | `#856000` (today `#8f6200`, 4.70 on the light page) | **attention, but no decision**: stale, waiting for the platform, a run in progress, a limit near | 11.1 / 5.72 |
| `--ok` green (today) | `#86d49b` | `#276e41` (today `#2f7d4a`, 4.43 on the light page) | **proven**: passed evidence, merged, verified signature | 10.4 / 6.19 |

Coral is reserved for the human's decision so that the eye finds it first on a dense screen; amber stays for the factory's own waiting and running; the two are never on the same row for the same reason. `--kw` keeps its name for code highlights and takes the coral value, so that the old frontend does not change its look.

### 3.3 Status colours

| Token | Light (traffic light) | Word shown | Glyph | Colour |
| --- | --- | --- | --- | --- |
| `--status-ok` | green | ok, passed, merged | ● | `--ok` |
| `--status-attention` | yellow | attention, waiting, running, stale | ▲ | `--str` |
| `--status-decide` | — (new reading of "waiting for you") | needs you | ◆ | `--act` |
| `--status-blocked` | red | blocked, failed, invalid | ✕ | `--warn` (today `#ff8a80` / `#b3261e`; 8.01 / 6.54) |
| `--status-unknown` | grey | unknown, unreachable, not available | ○ | `--dim` |

Each status is word + glyph + colour; the word is the field of the core's answer.

### 3.4 Type scale, spacing, borders

| Token | Value | Use |
| --- | --- | --- |
| `--fs-0` | 11 px | table captions, units, "estimated, not billed" |
| `--fs-1` | 13 px | body in the main area (14 px stays for the old frontend until it is removed) |
| `--fs-2` | 15 px | panel titles |
| `--fs-3` | 20 px | the one number of a tile, the view's title |
| `--lh` | 1.45 | line height |
| `--m`, `--s` | as today | mono for identifiers, hashes, paths, numbers (tabular figures, right-aligned); sans for labels and prose |
| `--sp-1` … `--sp-6` | 4, 8, 12, 16, 24, 32 px | the spacing scale |
| `--radius` | 4 px | panels, dialogs, inputs |
| `--border` | 1 px solid `--rule` | every border; no shadow but the focus glow |

### 3.5 The graph: nodes and edges

| Token | Dark | Light | Node or edge |
| --- | --- | --- | --- |
| `--node-requirement` | `--ink` on `--raised`, rounded rectangle | | a requirement |
| `--node-task` | `--ink` on `--ed`, rectangle | | a task; dashed border `--act` when it is a draft |
| `--node-run` | circle, fill by status | | a run |
| `--node-evidence` | diamond, fill `--ok` or `--warn` | | evidence |
| `--node-decision` | hexagon, fill `--act` while open, `--dim` when taken | | an approval, rejection or decision |
| `--edge` (new) | `#3a4250` | `#aeb6c2` | an edge; 1.5 px; it is a line, not text, so 1.8 : 1 against the panel is the intended quietness (WCAG 1.4.11 asks 3 : 1 for a graphic that carries meaning: the edge's meaning is carried by the node glyphs and words, the lit path below) |
| `--edge-lit` | `--fn` | `--fn` | the path to the selected node, 2 px (8.75 / 6.96 against the panel) |

Shapes carry the kind, colour the status, words the identifier: a graph without colour still reads.

### 3.6 Focus and motion

| Token | Value |
| --- | --- |
| `--focus` | 2 px outline `--fn`, offset 2 px, plus a faint glow `0 0 0 4px color-mix(in srgb, var(--fn) 25%, transparent)`; the only shadow |
| `--motion-fast` | 120 ms, for a light that changes, a row that appears |
| `--motion-slow` | 200 ms, for a node that is lit; nothing longer |
| `prefers-reduced-motion: reduce` | every duration 0 ms; the change is shown by colour and word alone |

## 4. What the mockups must show

For each of the five views: dark and light; the normal, empty, loading, partial and error state; at 1,440 × 900 and at 1,920 × 1,080; the keyboard focus visible on one control. The mockups are static files (SVG or PNG) in `docs/03-architecture/spec/command-center/mockups/`, named view-theme-state; they carry no real project name and no real cost.
