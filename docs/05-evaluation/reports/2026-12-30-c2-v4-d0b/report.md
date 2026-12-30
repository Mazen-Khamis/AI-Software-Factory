# Report: D0b, the shell of the V7 concept on the libraries of ADR-0028, 30 Dec 2026

Branch `wp/c2-v4-d0b`, against `wp/c2-v4`. It contains `wp/c2-v4-sync-3` (#219).

## 1. Read first

1. **Every planned screen names its package**: D5 to D8 and D10, as the brief says. Quick Tasks, Architecture, Knowledge & Memory and Shared Knowledge say "none named yet". What waits for a decision names the RC and, where there is one, the proposed ADR.
2. **The browser tests found a crash the tests in happy-dom had passed.** The first click in the navigation left a blank page: an effect handed the answer of `window.scrollTo` to React as its clean-up. Fixed, with a test on both levels.
3. **The browser tests do not run in CI.** The image of the container has no browser, and a workflow file is not the agent's to change. They ran in the agent's container.
4. **`dist/` grew from 375,728 to 520,796 bytes** (script, compressed: 83.9 to 132.8 kB).
5. The skill `command-center-ui` (as of RC-024) no longer fits in three points: section 7 has the text for them.

## 2. What was built

Try it in the container: `factory serve --mock`, then `http://127.0.0.1:8787/`. Pictures of every route, dark and light: [screenshots/](screenshots/), for example [the overview](screenshots/overview-dark.png), [Engineering](screenshots/projects-trusscalc-engineering-light.png), [a planned screen](screenshots/projects-trusscalc-operations-dark.png) and [the dialog](screenshots/dialog-dark.png).

- **Navigation.** Workspace: Overview, General Manager, Operations, Inbox, Agents, Settings. Each project: Overview, Engineering, Operations, Decisions, Settings. The screens of a section are a strip below the title; the planned ones are folded behind "Planned · n".
- **Addresses.** Every address of before leads to its screen. New are `#/operations`, `#/settings` and the planned screens in their sections. `#/inbox` and `#/live-operations` lead on.
- **Colours.** `tokens.css` and its copy hold the V7 values, with those of "SYNAPT 6" where V7 sets none.
- **Behaviour kept.** Actions send what they sent before. The dialog keeps typed text and focus over a refresh, names what changed, and closes with Escape but not while it sends. New: the focus returns to the button that opened it, and a mark explains its word in a tooltip.

## 3. The libraries

| Library | Need | Licence |
| --- | --- | --- |
| `react-router` 7.18.8 | Address, history and back, in the page and in the export opened from a folder | MIT |
| `@tanstack/react-query` 5.108.9 | One cache: a resource shown by several parts is asked for once, and a screen opened again shows what is known while it reads | MIT |
| `@radix-ui/react-dialog` 1.3.6 | Focus, Escape and the hidden page behind the signing dialog; replaces code of our own | MIT |
| `@radix-ui/react-tooltip` 1.5.1 | The meaning of a mark, by pointer and keyboard | MIT |
| `@playwright/test` 1.66.1 | Browser tests, development only | Apache-2.0 |

- All versions are pinned exactly. The 41 packages of the shipped page are MIT, except `tslib` (0BSD). `npm audit`: 0 vulnerabilities. `npm ci --ignore-scripts` works.
- **Not the newest versions, on purpose:** each is at least a week old, since the newest ones of Radix and TanStack Query were three days old. React Router 8 would also need a newer React.
- **Popover, tabs and dropdown menu are not added.** Nothing uses them yet, and ADR-0028 allows only the packages used.
- **CSP unchanged.** The overlay of the Radix dialog writes a `<style>` element, which `default-src 'self'` refuses. The dialog uses our own backdrop instead. Later packages meet the same with modal menus and popovers (`modal={false}` avoids it) and with the Radix select.

## 4. Colours changed from the concept

At least 4.5:1 for text on all six surfaces and 3:1 for the border of a control; a test checks both. These values were below it and moved just far enough:

| Token | Theme | Concept | Now | Contrast before |
| --- | --- | --- | --- | --- |
| `--faint` | dark | `#8e9dae` | `#909fb0` | 4.43 |
| `--faint` | light | `#65778d` | `#58687b` | 3.65 |
| `--ok` | light | `#21765d` | `#20735b` | 4.38 |
| `--str` | light | `#926011` | `#8c5c10` | 4.28 |
| `--warn` | light | `#b43e53` | `#b23d52` | 4.45 |
| `--plan` | light | `#785db4` | `#7158aa` | 4.15 |
| `--edge` | dark | `#3a4653` | `#6b747e` | 1.52 |
| `--edge` | light | `#c8d3e2` | `#808791` | 1.29 |

`--grid` and `--glow` are gone: V7 has no dotted ground behind a page and no glow.

## 5. Where this differs from the concept, and why

- **The project switcher is gone.** The projects stand in the navigation, so the choice was there twice. The top bar says where one is.
- **A section opens on its first built screen**, not on a planned one. Operations opens Plans; the planned page is one click further.
- **Settings also stands in each project**, as in the V7 file. The addendum names it once.
- "Factory Core" and "Memory" of the V7 file are not in the navigation: the addendum does not list them. "Knowledge & Memory" is a planned screen of Engineering.

## 6. Uncertain or not done

- React Router provides the history and the location; the grammar of FR-167 (`tasks/…/runs/…`) is still read by `route.ts`, because its optional pairs do not fit a route table.
- The public export takes one script (`export.py`) and the build allows no split. **ADR-0028 wants the graph and the charts loaded only by their routes: D4 needs a decision on how the export then gets them.**
- A mark with a tooltip can take the focus, so pages with many marks have more stops for the Tab key.
- FR-167 also asks for the palette (Ctrl+K), an inspector and a bottom panel. They are not in the page today, and this package does not add them.

## 7. Proposed text for the skill `command-center-ui`

- Lines: "`--rule`, `--line`, `--edge` (the border of a control)." Remove `--grid` here and the line on `--glow`.
- The shell: "navigation on the left with the workspace and the projects, the screens of a section as a strip below the title, a top bar that says where one is, a status bar with connection and session, the assistant as a dock on the right."
- "No shadows and no glow." instead of the sentence on the glow.

## 8. Checks

- Tests of the page (vitest): 442 passed. Browser tests (Playwright, `factory serve --mock`): 47 passed, one per route in both themes, plus history and dialog; the browser reported no error and no refusal of the CSP.
- The public export, opened from a folder in the browser: navigation, reload and back work, no request leaves the page. Tried once by hand; there is no test for it.
- `test_next.py` (fresh build equals `dist/` byte for byte), `test_export.py`, `test_packaging.py`, `test_references.py`, `test_ai_use_log.py`, `test_shells_of_the_guides.py`: 279 passed. The whole suite runs in CI.
- `check_protected_files.py origin/main HEAD`: no finding. In CI the job is red until #219 is merged, for the reason named there.

## 9. Size

530 lines added and 335 removed without the build, the lock file, the documents and the pictures. That is over 400: the tokens stand twice, `revision` left every screen, and the shell, its styles and its tests changed together.
