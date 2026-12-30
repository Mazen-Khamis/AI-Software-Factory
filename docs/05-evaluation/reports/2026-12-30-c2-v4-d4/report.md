# Report: D4, engineering, 30 Dec 2026

Branch `wp/c2-v4-d4`, against `wp/c2-v4`, on top of D3 (#222).

## 1. Read first

1. **The diff of a change is `Planned`, not built.** No resource delivers the lines of a change, and this run may not change the core. The page names the two commits, the command and a link that compares them on GitHub. The smallest next step is one reading resource, `GET /v0/projects/{project}/runs/{run}/diff`, from the local clone.
2. **The public export changed in one place** (`export.py`). It used to refuse a build with a second script. ADR-0028 wants the graph in a script of its own, so the export now takes the one script the page itself names and leaves the graph out. A visitor sees the table of the graph. The page of the export is still one file and asks for nothing.
3. **Impact is what the records place after a record, not a verdict.** It shows what may have to be made again; it does not know what a change really breaks.
4. The owner's own assessment is `Planned`, as before: no FR yet.

## 2. How to look at it

`factory serve --mock`, then the project trusscalc, Engineering: the tabs Engineering, Traceability and Graph. In the graph choose a record in the table or in the drawing, then Focus or Impact.

## 3. What was built

- **Engineering:** the nine links as before, and in each what it holds: the text of the intent with the drafter's questions, the statement of the requirement, the goal of the plan with the purpose of the task, the two commits of the change, the names of the test files with their text from the approved draft, the findings of the reviews. A task is read when it is opened.
- **Traceability** (new address `#/projects/<id>/traceability`): each requirement with its tasks, their test files, whether the states are approved, and the result of the verification. A requirement without a task stands there as a gap.
- **Graph** (new address `#/projects/<id>/graph`): the records of all chains with Cytoscape.js in three views, overview, focus and impact. The table below holds the same records with what they follow from and lead to, works with the keyboard alone, and stays if the drawing fails.

## 4. Planned, with the reason shown on the page

| Part | Reason |
| --- | --- |
| The diff of the change | no resource delivers it |
| The result of each single test | the evidence holds one result for the whole change |
| The owner's own assessment | no FR, no record |
| Who merged, the result of the gate at the merge | no record holds them |

## 5. Library (ADR-0028)

- **Cytoscape.js 3.35.0**, pinned, MIT, no dependency of its own, `npm audit`: 0 vulnerabilities. Needed for the graph. 3.35.1 (9 Dec 2026) exists and was not tried.
- It writes a `<style>` element, which the CSP refuses. The page gives it a marker under the name it looks for, and its one rule stands in `style.css`. The browser test fails on any refusal of the CSP.
- **Loaded by the graph alone:** a browser test checks that no other screen asks for it.
- **`dist/`:** 526,592 to 991,305 bytes. The first page grows by 12 kB; the graph has 452 kB of its own (compressed 145 kB).
- The build now uses absolute addresses (`/assets/…`), because relative ones put `import.meta` into the script, which the export cannot run.

## 6. Better than the concept

- The concept draws a network without order. Here the columns are the nine links and the rows are the tasks, so the graph reads from left to right.
- The overview shows link and result in large letters; the identifiers come with focus and impact.

## 7. Decisions taken

- The graph is built in the page from the resource `lifecycle`. The live server leaves out the member `graph` of `chain`, which only the mock has.
- An arrow from the tests goes only to the results that count now; an earlier result may be of earlier tests.
- The text of a test is that of the approved draft and is labelled so. The file on the default branch may have changed since.

## 8. Open

- In the mock the runs of `chain` and `lifecycle` have different identifiers, so the comparison on GitHub shows only on a real project. A test covers it.
- The mock names test files for TASK-0001 only; the others say "names not available".

## 9. Checks

- Tests of the page (vitest): 470 passed, 8 of them in the new `graph.test.tsx`. Browser tests (Playwright): 50 passed, among them one that draws the graph under the CSP.
- The public export from the mock's records, opened from a folder in the browser: Engineering, Traceability and Graph show their tables, there is no button and no request, reload and back work. Tried once by hand.
- `test_next.py` (byte for byte), the tests of the export, the package, the contract, the server and the chain: 519 passed. The whole suite runs in CI.
- `check_protected_files.py origin/main HEAD`: no finding. `make_gate_script.py --check`, `check_packages.py`: ok.
- Diff: 491 lines added and 26 removed without the build, the lock file, the documents and the pictures. That is over 400, 129 of them tests; the three screens share the same reading of the chain.

## 10. Pictures

`screenshots/`: Engineering, Traceability, Graph (overview, focus, impact), dark and light, from the mock.
