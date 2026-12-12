# Report: the basis for the command center of stage B (wp/ui-foundation-draft)

Branch `wp/ui-foundation-draft` from `origin/main` at 375705c. 12 Dec 2026. Documents only: no code, no frontend dependency, nothing under `src/factory/center/static` touched. Nothing pushed, nothing called on GitHub. Two decision records are proposed; neither is a decision, and nothing is built on them (a prototype follows only after the owner accepts ADR-0017).

## 1. Read this first: the recommendation in five lines

1. **Technology (ADR-0017):** React 19 with TypeScript and Vite, in its own folder, served at `/next` beside the old frontend until it replaces it; four libraries at the start (React, React DOM, TypeScript, Vite) plus a schema-to-type generator and Vitest; React Flow, Motion, TanStack Query, React Router, ECharts, Playwright only when a work package names the need; Tailwind, shadcn/ui and Zustand not planned.
2. **The price of (c):** a dependency tree at build time, so the build runs only in CI and the agent's container, with a lock file, `npm ci --ignore-scripts`, pinned versions, and built files committed and checked by reproduction, so that the wheel, the checkout and the guard of ADR-0014 see the same reviewed bytes.
3. **Actions (ADR-0018):** first the four that need the recording key only and take the owner to the terminal most in stage B: submit an intent, answer the questions, reject a draft with a reason, start a run; each a route of the shape of IR-028. Approvals of states and of a draft, decisions of a blocker, and sessions keep the human key and the terminal; the browser prepares the command and follows the result.
4. **Design:** the ten tokens stay; coral gets one meaning ("the human must decide"), amber stays "attention", blue "the human moves", green "proven"; two surfaces, a type scale, the graph's shapes and a focus token are added; three light values are darkened to reach 4.5 : 1 on the page.
5. **Order:** UI.0 foundation (needs ADR-0017) → UI.1 read-only views of B.1 and B.2 (needs a contract change for drafts, verification, activity and the project graph) → UI.2 the four actions (needs ADR-0018 and its change record) → UI.3 decisions prepared in the browser, signed in the terminal (or a trust change with B.3) → UI.4 plans and the General Manager.

## 2. What was written

| File | Content |
| --- | --- |
| `docs/03-architecture/spec/command-center/audit-stage-b.md` | the eight screens, each in one table: purpose, works, missing for B.1 and B.2, command line, short of the vision; the table capability × CLI / backend / browser (28 rows: 12 with a browser view, none of the 8 stage-B capabilities) |
| `docs/03-architecture/spec/command-center/information-architecture-stage-b.md` | the spine Factory → Project → Intent and Draft → Task → Run → Evidence and Decision; the screens, movement, the assistant on each; what waits for B.3 and B.4 |
| `docs/03-architecture/adr/ADR-0017-frontend-technology.md` (proposed) | the three options against the eight criteria; the recommendation; libraries first and later; supply chain rules; shipping of built files; the incremental migration |
| `docs/03-architecture/adr/ADR-0018-actions-from-the-browser.md` (proposed) | twelve operations, one row each: command, authority, interface, signing outside the browser, records, what would change; the rule; what is allowed first, second, not at all |
| `docs/03-architecture/spec/command-center/design-brief-stage-b.md` | the shared grid; five views with layout, hierarchy, interactions, must-never; the token proposal with contrast ratios |
| `docs/03-architecture/spec/command-center/roadmap-ui.md` | UI.0 to UI.4 with their prerequisites (ADR, RC) and checks |

## 3. Decisions the owner must take

Each as one question with its options; the recommendation is the first option.

1. **Frontend technology (ADR-0017).** (c) React and TypeScript with Vite, with the supply chain rules of point 4 of the record; (a) stay with vanilla modules and build the HUD and graph by hand in `viz/`; (b) a small vendored library without a build.
2. **How built files ship (ADR-0017, open 1).** (1) commit `dist/` and let CI fail if a fresh build does not reproduce it; (2) build in CI into the wheel only, `dist/` ignored by Git, a local build before an editable install serves `/next`.
3. **What the browser may start first (ADR-0018, point 2).** The four recording-key actions (intent, answers, reject a draft, start a run); the same without "start a run" (it spends money: open 1 of the record); nothing new (the two actions of today only).
4. **Approvals of states and of a draft in the browser (ADR-0018, point 4).** Prepared in the browser, signed in the terminal (no change of ADR-0013); or a second step that lets a session key sign states under graded approvals, decided with B.3 (changes ADR-0013 point 3 and FR-173).
5. **Coral (design brief, 3.2).** One meaning, "the human must decide", taking the value of today's `--kw`; or keep coral as a code highlight and give decisions amber as today (then "needs you" and "attention" share a colour and differ by word and glyph only).
6. **The three light values** (`--dim`, `--str`, `--ok`) darkened to reach 4.5 : 1 on the light page, which changes the look of the old frontend in light theme slightly; or left as they are (they pass on panels, fail on the page).
7. **The contract change for UI.1** (roadmap): one change record for the resources `drafts`, `verification`, `activity` and the project graph, and for the core keeping the drafting job's use; or UI.1 without drafts until RC-013 is extended.
8. **Where the mockups go** (design brief, section 4): static SVG or PNG files under `spec/command-center/mockups/`, made by hand or by an agent after the brief is accepted; or no mockups, straight to UI.0 against the fixtures.

## 4. Decisions taken in writing these documents

- The audit uses the eight screens of FR-167 as the frame, not the five views of the vision or the six of the blueprint, because they are what is built and named in `state.js`.
- "The browser shows neither intents nor drafts" was checked in the code (nothing of `static/` or `resources.py` reads a draft branch) and is stated as a finding of the audit, not quoted.
- The wording of the brief (HUD, dense, coral, knowledge graph top left, the assistant as a presence) is not in `vision.md`; the documents cite the vision's sections 2, 4 and 5 for what is there and treat the brief's words as the owner's reading of it.
- ADR-0010 (proposed, never accepted) is named as superseded in point 5 only if ADR-0017 is accepted; its other points are left alone.
- No requirement, no ADR in force, no protected file was changed. Where a requirement would have to change, the ADR table names it.

## 5. Checks, with their output

- Documents only: the whole suite as CI runs it was run before the commit nonetheless, in the agent's container: `PATH=/home/vscode/.venv/bin:$PATH python -m pytest --junitxml=reports/junit.xml` (the command of `.github/workflows/tests.yml`, with `pyproject.toml` deselecting the integration tests): `1722 passed, 15 skipped, 42 deselected in 919.34s (0:15:19)`, exit 0.
- `python -I tools/check_protected_files.py origin/main HEAD`: `protected-files: no finding.` (the two new decision records are proposed and carry no acceptance line: the check reads even `Accepted by: Open` as one, so the line was left out; no accepted record changed).
- The internal links of the six documents were checked: every relative link names a file that exists.

## 6. Diff size

`10 files changed, 552 insertions(+)`: six new documents, four index rows in `contract.md`, one row in the reports index, one log row. Documents only; the size is the text, not code.
