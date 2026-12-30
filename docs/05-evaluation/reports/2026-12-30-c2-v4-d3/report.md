# Report: D3, overview and inbox, 30 Dec 2026

Branch `wp/c2-v4-d3`, against `wp/c2-v4`, on top of D0b (#221).

## 1. Read first

1. **The overview now starts with one next step.** It is the first item of the inbox in the order the core gives, with its controls and its brief. Everything else that waits is one line each. The page ranks nothing itself.
2. **The decision brief has the six parts of the vision (section 9), and only four have a source.** What and why now, the options, the evidence and the cost of the run come from the records and from the operations that exist. The recommendation and the consequences and risks are `Planned`: no record holds them, and the FR is missing (G-12).
3. **Recent signatures are read from the chains**, each with its signer mark. An approval of states that a later change has outdated is in no chain, so it is not listed. A complete list would need a resource of its own.
4. No action, dialog, route, resource or record was added or changed.

## 2. How to look at it

`factory serve --mock`, then Overview, Inbox, and a project's Overview and Decisions. The invented records of the mock are marked as such by the source line of the page ("Source · mock").

## 3. What was built

- **Overview (workspace):** figures; next step; proposals of the General Manager; project lines, with the session in one line that opens to its scope; recent signatures per project; the last eight events, with a link to all.
- **Overview (project):** the summary of the core as figures at the top (a figure the core does not deliver is a dash, never a zero); next step; recent signatures; then the cards of before.
- **Inbox and Decisions:** every item with its brief open, above its buttons; recent signatures; what the plans approved, as before.
- The count on a project's Decisions is now that of the project. It showed the count of all projects.

## 4. Better than the concept

- The concept repeats what waits in several cards. Here it stands once per screen, and the first item is the only large one.
- The evidence stands before the buttons, not on another screen.

## 5. Decisions taken

- The options in a brief are the labels of the operations the page already has, plus "leave it waiting".
- The evidence and the cost are those of the very run the item names. If the chain holds nothing about that run, the brief says so and shows the record of the item alone.
- An answer is taken again for one second (`staleTime`), because the brief is drawn after the inbox and would ask for the same chain twice.
- One fixture changed: in `lifecycle.normal.json` the run and the evidence of TASK-0002 have the identifiers the inbox of the mock names, so that the mock shows a filled brief. No field changed.

## 6. Open

- G-12: an FR for a recommendation and for consequences and risks, and a record that holds them.
- The list of all signatures, outdated ones included.

## 7. Checks

- Tests of the page (vitest): 450 passed, 8 of them new (`overview.test.tsx`). Browser tests (Playwright): 47 passed, no error and no refusal of the CSP.
- `test_next.py` (fresh build equals `dist/` byte for byte), the tests of the export, the package, the contract, the server and the chain: 519 passed. The whole suite runs in CI.
- `check_protected_files.py origin/main HEAD`: no finding. `make_gate_script.py --check`, `check_packages.py`: ok.

## 8. Pictures

`screenshots/`: Overview, Inbox, the project's Overview and its Decisions, dark and light, from the mock.
