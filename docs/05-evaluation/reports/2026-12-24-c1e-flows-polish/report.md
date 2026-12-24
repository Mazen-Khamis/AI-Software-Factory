# C.1e-3: F2 in the frontend, the session card, layout fixes

Branch `wp/c1e-flows-polish`, from `f5182dd` (the head of pull request #134, merged into `main` as `50dee7c`); it is to be merged after C.1e-1 (`wp/c1e-drafts-backend`), whose drafts resource it reads. Sources: RC-018 to RC-020, ADR-0017, ADR-0018, ADR-0022, FR-166, FR-174, FR-190 to FR-195, IR-035, SR-055, SR-056, the command-center contract, the skills command-center-ui and readable-code. Written by the coding agent of the package (Claude Code, Claude Opus 5.5) and handed back as text; the coordinator of stage C.1e put it into this file unchanged in substance and added the screenshots taken on the integrated tree (section 5).

## 1. Read first

1. **F2 is one module pair:** `src/drafts.ts` (the hand-written types of the two drafts resources of C.1e-1 and the text of the answers) and `src/Draft.tsx` (the list, one draft, the questions with a field each, the content, the decision). Routes `#/drafts`, `#/projects/<id>/drafts`, `#/projects/<id>/drafts/tasks/<TASK>`; a nav entry "Drafts".
2. **Answers are typed on the page, one field per open question**, and sent as one text to `answerQuestions` ("Question n: …\nAnswer: …", blocks separated by a blank line, with the drafter's own numbers). The control appears only when every open question has an answer; the dialog of the second click shows the composed text read-only. This departs from decision 2 of C.1d-1 (text typed in the dialog), as the package asked.
3. **A 404 `route_unknown` is a new `absent` state for every resource**: "<title>: not available · this server has no such resource yet", without an alert. So the page works against a server without C.1e-1.
4. **The "C/op/y" cause** was `body {overflow-wrap: anywhere}`. It is now `break-word`; buttons have `white-space: nowrap`; identifiers get a `<wbr>` after `- / \ _ :`.
5. **Screenshots** of F1 to F4 at 1440 px in the mock lie beside this report (section 5).

## 2. What was built

All under `src/factory/center/next/` plus documents:
- New: `src/drafts.ts`, `src/Draft.tsx`, `src/drafts.test.tsx`, `src/layout.test.tsx`, `src/test-fixtures/{drafts.normal,draft.questions,draft.ready}.json` (test data of the package, not the contract).
- Changed: `src/{App,Act,Confirm,Intent,Session,Project,Plans}.tsx`, `src/{data,route}.ts`, `src/shared.tsx`, `src/style.css`, `src/App.test.tsx`, `src/readonly.test.tsx`, `dist/` rebuilt.
- Not touched: `package.json` and the lock, `tokens.css`, the contract folder, any Python file.

Behaviour: the list shows each draft with its state said (questions, ready, approved, rejected) and each unreadable branch as "▲ Branch X cannot be read: text". A draft shows project, task, branch, state, created, head commit (short), requirement, rejections, the intent, each question with "Assumption if not answered: …" and its answer when given, the whole answers file folded, the content by part (Requirements, Tasks, Tests, Plan; each file with its path above its text; "none" for an empty part; "The branch holds no draft yet." while `content` is null), then reject and approve, which appear only in state `ready`. `not_found` and `draft_unreadable` show as an error with the core's text. The session card shows "Projects" and "Budget per plan (USD)" from the top-level fields; null is "not stated", an absent field "not available". Read-only mode shows no textarea and no button on the new screens.

To run it: `factory serve --mock`, then `http://127.0.0.1:8787/#/projects/trusscalc/drafts`.

## 3. Decisions

- The screen module is `Draft.tsx`, not `Drafts.tsx`: on Windows it would collide with `drafts.ts` (TS1149).
- `Act` and `Confirm` take an optional `text`; the dialog then shows it read-only instead of a textarea.
- The `project` field of the drafts resources is not read, since the page already has it.
- The fallback of the session card to `policy.*` was dropped: the fields come from the top level only.
- Navigation: "010 Costs" is now "10 Costs".
- Screenshots were taken with the system's Edge, headless, because the repository's test browser is happy-dom (Playwright was removed in C.1d-1) and no npm dependency was to be added. Edge's own `--screenshot` captured before the data loaded or hung with `--virtual-time-budget` (the event stream keeps a request open), so a scratch Node script outside the repository drove Edge over its DevTools protocol: load, wait 3.5 s, capture full page.

Layout fixes, checked in the mock at 1440, 1024 and 390 px:
- All screens: `overflow-wrap: break-word` instead of `anywhere`; buttons `white-space: nowrap`; fact lists use a `minmax(0, 1fr)` column, so the policy hash wraps inside its column; below 800 px, tables scroll sideways instead of squeezing.
- Overview, Decisions, Plans: the `.command` block is capped at its column width; commands break only at spaces; the Copy button keeps its size.
- Project: headers and cells no longer split ("Requireme/nt", "Run/s", "evidenc/e", "complete/d", "merge/d", "#/4"); the Act cell was a `td` with `display: flex`, which broke the row, and now holds a `div.controls`.
- Every identifier shown through `Value` (RUN-, PLN-, SES-, APR-, BLK-, paths, dates) gets a `<wbr>` after `- / \ _ :`; in Plans the attempt table uses `Value` too.

## 4. Uncertain or not done

- The draft shape is hand-written in `src/drafts.ts` against the fixtures of C.1e-1 as they stood at integration; a later change of the contract is found by `tsc` in `Draft.tsx`.
- The light theme and the states other than normal were not screenshotted.
- During the session, Node on this machine changed from 24.13.0 to 24.22.3 through an installer that none of the agents started; tests and the final builds ran on 24.22.3, `npm ci` was not rerun. The build in the container of CI (Node 24.14) must reproduce `dist`; the coordinator's build on the integrated tree did.
- The Python suite, actionlint and the repository checks were left to the coordinator.

## 5. Checks

- `npm test`: 106 passed (84 before the package). `tsc`: clean. `npm run build`: no warning (the build of the unchanged tree had none either). Two builds in a row left `git status` clean: `index.html`, `assets/index-C2DvwKJH.js`, `assets/style-y1ad_Hsd.css`.
- Coordinator, on the integrated tree (C.1e-1 at `49a334d` plus this branch at `45b1791`): `npm run build` reproduced the committed `dist` byte for byte; `npm test` 106 passed; `factory serve --mock` answers 200 on `/`, `/v0/portfolio`, `/v0/projects/trusscalc/drafts` and `/v0/projects/trusscalc/drafts/TASK-0003`.
- Screenshots, 1440 px wide, mock, dark theme, full page: `f1-overview-1440.png`, `f2-intent-1440.png`, `f3-plans-1440.png`, `f4-decisions-1440.png` (taken by the package, F2 then said "not available"); `f2-drafts-1440.png`, `f2-draft-1440.png` and `f2-project-session-1440.png` (taken by the coordinator on the integrated tree, with the fixtures of C.1e-1).

## 6. Diff size

Without `dist`: 20 files, +364 −34 (source +156 −31, tests and test JSON +208 −3), plus the alignment to the shape of C.1e-1 and seven PNG files.
