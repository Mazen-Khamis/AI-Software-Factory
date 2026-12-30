# Report: D5, operations, 30 Dec 2026

Branch `wp/c2-v4-d5`, against `wp/c2-v4`, on top of D4 (#223).

## 1. Read first

1. **The event stream of the server says only that something moved, not what.** Live Operations therefore reads its records again by itself; it has no list of events, because there is none to show.
2. **The chart shows one series: minutes per ended run.** It is the only one over time that the records hold for every run. The estimated cost is missing for runs without a price, so a cost chart would have holes; costs belong to D7.
3. **The mock has no open run.** To see one, look at the two pictures `operations-live-*.png`; they are made from the contract's `live` fixtures.
4. A backlog in the owner's order is `Planned`: no FR yet.

## 2. How to look at it

`factory serve --mock`, then Operations (all projects), or the project trusscalc, Operations: Live Operations, Plans, Tasks & Releases.

## 3. What was built

- **Live Operations** (`#/operations`, `#/projects/<id>/operations`): the open runs with their next step, the job of the agent and what GitHub says; the plans with budget and tasks; the last stops of tasks and plans with their reason; how long the runs took, as a chart and a table.
- **Plans:** the budget as two bars with their numbers in words, and an address for each plan. The actions and dialogs are as before.
- **Tasks & Releases** (`#/projects/<id>/releases`): a board with six columns, one per state the core derives. A card names the next link of its chain and says when the change is merged. Nothing can be dragged, because a state follows from records.

## 4. Library (ADR-0028)

- **Apache ECharts 6.1.0**, pinned, Apache-2.0. It brings `zrender` 6.1.0 (BSD-3-Clause) and `tslib` 2.3.0 (0BSD). `npm audit`: 0 vulnerabilities.
- Only the bar chart, the grid, the tooltip and the canvas renderer are imported.
- **`dist/`:** 991,305 to 1,491,432 bytes. The first page grows by 8 kB; the chart has 492 kB of its own (compressed 168 kB), loaded only by a screen with a chart.
- The tooltip is drawn on the canvas, because its other form writes inline styles, which the CSP refuses. ECharts does not let this form take the font of the page, so the tooltip is in a plain sans-serif.

## 5. Better than the concept

- The concept repeats counts in tiles above the lists. Here each count stands once, in the head of its card.
- The concept's board can be dragged. Here a column is a state of the records.

## 6. Decisions taken

- The graph of D4 and the chart share one frame (`Drawing.tsx`, `colours.ts`): loading, theme change, and the message when a drawing fails. `drawing.ts` became `graph-drawing.ts`.
- The chart shows the last 30 runs, the table all of them.
- The mock now answers `workflow` with its `warning` fixture, which has four ended runs instead of two.
- No file of D7 was touched. Shared files were changed (`App.tsx`, `navigation.ts`, `style.css`, `package.json`), so D7 will meet conflicts there and in `dist/`; `dist/` is to be built again after the merge.

## 7. Open

- "Releases" shows only the merge of each task. No record of a release exists.
- The stops are those this machine knows; the page says so.

## 8. Checks

- Tests of the page (vitest): 486 passed, 6 of them in the new `operations.test.tsx`. Browser tests (Playwright): 52 passed, among them the chart with its tooltip under the CSP and the open runs from the `live` fixtures.
- The public export opened from a folder in the browser: the new screens open, with no button and no request. Tried once by hand.
- The whole unit suite: 3431 passed, 18 skipped, exit code 0, before this report and the AI use log were written; the tests that read documents ran again after them.
- `check_protected_files.py origin/main HEAD`: no finding. `make_gate_script.py --check`, `check_packages.py`: ok.
- Diff: 357 lines added and 60 removed without the build, the lock file, the documents and the pictures.

## 9. Pictures

`screenshots/`: Live Operations (one project, all projects, with open runs), Plans and Tasks & Releases, dark and light, and the tooltip of the chart in dark. All from the mock or the fixtures.
