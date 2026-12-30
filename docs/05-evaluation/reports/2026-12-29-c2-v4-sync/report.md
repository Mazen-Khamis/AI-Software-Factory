# Package 5: `main` in `wp/c2-v4`, the fonts, and a public export without planned parts

Branch `wp/c2-v4-sync`, base `wp/c2-v4` (85fe691), 29 Dec 2026. Merged: `main` at a6ce9e0.

## 1. Read first

1. **`wp/c2-v4` now holds everything of `main`**, with the look of D0, the screen "Engineering" of D2 and every behaviour of the D9 findings. Section 2 names a test for each finding.
2. **The three fonts of the reference are part of the page**, each with its licence. Nothing is loaded from another site. The public export grows by about 104 KB, to 411 KB for a small test project.
3. **The public export holds no planned link and no planned part of a link** any more. The script of the page still contains the names of planned screens, because both views share one build. That was not changed.
4. **The skill `command-center-ui` is not changed.** Its proposed text is in section 6; until you take it over, the skill still says "No web fonts".

![Overview, dark](overview-dark.png)

## 2. The merge

Eleven source files and the build conflicted. Both sides stayed in each. Where they met:

| D9 (from `main`) | Now in the V4 page |
| --- | --- |
| An action without a session: the sentence, then two commands alone | inside the state "Restricted · needs an open session" |
| A refusal that stays on the page | a badge on the card, with the reason and the next command |
| A server with one project does not ask for the portfolio | the project switcher of the top bar gets its project from the overview |
| Times with seconds and `UTC` | also in the status bar and in "Engineering" |

**Wrong together, although Git merged it without a conflict, and repaired:**

- The status bar and "Engineering" added `UTC` to a time that now says it already: "UTC UTC".
- The reasons of a chain were drawn as plain text. A command that the core marks inside one would have shown signs that cannot be read, and no command to copy.

**Each finding, by a test that passed after the merge:**

| Finding | Test |
| --- | --- |
| #171 | `findings.test.tsx`, "the shell is a label beside the command"; new: "without a session an action is Restricted …" and "a reason of a chain sets its command apart …" |
| #173 | `findings.test.tsx`, "an approval that was refused says so on the page …" and "a page that shows a job at work follows it …" |
| #174 | `test_approval_continued.py`, all; for the page `test_issue_174_the_approval_of_a_plan_is_continued_from_the_page_in_the_same_session` |
| #176 | `findings.test.tsx`, "the page of a server with one project never asks for the portfolio …", with the new shell |
| #178 | `findings.test.tsx`, "the asking ends when the server answers" and "a server that is silent is named as silent …" |
| #179 | `findings.test.tsx`, "every time on the screen … names its zone", now also for "Engineering" and against "UTC UTC" |
| #183 | `test_closing_through_the_route_ends_the_session_in_a_real_process_without_a_terminal`; new on the page: "the session is closed from its card with one confirmed click …" |

**Changed tests.** None was dropped.

- `shell.test.tsx`: the status bar is expected with seconds, as D9 shows them.
- `findings.test.tsx`: the list of screens is imported from `navigation.ts`, where D0 moved it.
- `readonly.test.tsx`: stricter. The draft in the snapshot now carries a refusal, and the public view may show neither it nor a sign of a marked command.

![A refusal on the card of the draft](refused-dark.png)

The pictures are reduced to a small palette. In this one the accent looks amber; `tokens.css` has only the green one of the other pictures.

## 3. The fonts

Only what the page uses: Latin letters, one file each. A sign that is not in them (arrows, shapes, other scripts) comes from the fonts of the system, which also stay as the fallback.

| Font | Used for | Source (npm, files only) | SHA-256 of the file |
| --- | --- | --- | --- |
| Inter, weights 100 to 900 in one file, 49 KB | text | `@fontsource-variable/inter` 6.0.1 | `547e20084dd8c790810ed9d511253308763e1843eaf701fcb2119e6f317074fc` |
| Space Grotesk 700, 14 KB | headings, large figures | `@fontsource/space-grotesk` 6.0.1 | `33d055773b9cbf6fa9efb87dde5eb1605dcf24de375a1ed578d103219dabd095` |
| DM Mono 400, 14 KB | identifiers, times, labels | `@fontsource/dm-mono` 6.0.0 | `5f0c56ef3ce3252ab021f03d74de7330821aacb9c855b9aac3aff229b88788a7` |

- **Downloads:** the SHA-512 of the three packages is the one the npm registry names. Nothing of them was run, and `package.json` is unchanged.
- **Licence:** each package holds the text of the SIL Open Font License 1.1, and none reserves a font name. I compared it with the text in the repository of Inter, of Space Grotesk, and for DM Mono in the repository of Google Fonts. For the last two it is the same; for Inter only the year of the copyright line and small spellings differ.
- **Place:** `src/factory/center/next/public/fonts/`, each font beside its licence. The build copies the folder to `dist/fonts/`.
- **Server:** it serves them at `/fonts/` as `font/woff2`. The Content-Security-Policy is unchanged: `default-src 'self'` covers them.
- **Export:** the fonts are written into the page, since a browser may refuse a font beside a page opened from a folder. The licences lie in `fonts/` of the export.
- **Wheel:** `pyproject.toml` lists the folder; `test_packaging.py` builds the wheel and finds every file. `tools/check_packages.py` checks only the Python packages and says nothing about these files.
- **Git:** `.gitattributes` marks `*.woff2` as binary. Without that, the rule for `center/next/**` would treat them as text.
- The link of a card in the monospaced font is no longer bold, because DM Mono has no bold weight.

## 4. The public export

`export.py` takes out each link of the state `planned` and empties the list `planned` of every other link. The field itself stays, as the schema requires it. The resource of the local server is unchanged. `test_export_holds_no_planned_link_and_no_planned_part_of_a_link` reads every file of the export of a test project, the data inside the page included, and also searches for the texts of the planned parts. `contract.md` says it.

![The public export of a test project](public-dark.png)

## 5. Open or uncertain

- **A server with one project** shows "Session not available" in the status bar and no number beside "Decisions", because both come from the portfolio it does not have. The card of the session is right. This was so in D0.
- **Two packages change `main` today** (#195 and RC-023). They are not in this merge, and `wp/c2-v4` needs a further one after them.
- **Not tested:** a screen reader, a browser other than Edge, a real project, the live server on Windows.

## 6. Proposed text of the skill `command-center-ui`

For you to take over; I changed no file of the skill. What differs from today: the tokens are named by their file, fonts, radius and glow, the four availability states, the marks of the signer, the public view, and the rule on actions, which still described the time before ADR-0022. Two rules of today are kept although the page does not meet them yet: right-aligned numbers and the list of shortcuts on `?`.

````markdown
---
name: "command-center-ui"
description: "Use when building or changing screens of the factory command center: colours, type, layout, states and accessibility, so every screen looks like one product."
---

# Command center UI

One look across all screens: a calm engineering console, dark by default, light by a button, readable for hours. Data first, decoration never. The model is `docs/design/reference-v4.html`.

## Tokens
The only colours and fonts are those of `src/factory/center/tokens.css`. The build has a copy, `next/src/tokens.css`; both files hold the same bytes, and a test compares them. Read the file for the values; do not repeat them elsewhere.

- Surfaces: `--bg` ground, `--bar` navigation and bars, `--ed` cards, `--soft` on a card, `--raised` hover and counters, `--tint` chosen.
- Lines: `--rule`, `--line`, `--edge` (the border of a control), `--grid`.
- Text: `--ink`, `--dim`, `--faint`; `--fn` accent, links and focus; `--on` on `--button`.
- States: `--ok`, `--info` at work, `--str` attention, `--warn` blocked or failed, `--plan` planned.
- `--glow`: only around the accent.

No other colour, font or inline style in any source file; a test checks it. A new token goes into both files, with a value for each theme.

## Fonts
- `--s` Inter for labels and prose, `--d` Space Grotesk 700 for headings and large figures, `--m` DM Mono 400 for identifiers, hashes, paths, times and record fields.
- They are files of the repository (`next/public/fonts`), each beside its licence, the OFL 1.1. No CDN: everything works offline, also the public export.
- System fonts stay behind them as the fallback. A new font or weight needs its licence file and a reason.

## Type and layout
- Base size 14px, line height 1.5. Numbers right-aligned with tabular figures.
- The shell: navigation on the left, a top bar with the project switcher, a status bar with connection and session, the assistant as a dock on the right.
- Every panel is a `Card`. Spacing on a 4px scale. Borders 1px `--rule`.
- Radius: 8px for cards and dialogs, 6px for controls, 4px for badges.
- No shadows. A glow only on the accent: the chosen entry, the main button, the mark of a card, the signing dialog.

## Status (management by exception)
- Always a word AND a shape AND a colour, never colour alone. Use `Badge`, `Status` or `Light`, never a word coloured by hand.
- Shapes: ● good or at work, ▲ attention, ■ blocked, failed or refused, ◇ unknown.
- Show what needs the human first: blocked, then attention, then the rest folded.
- Every status shows its reason, with a link to the record it comes from.

## Availability
`Availability` draws the four states, and the control it disables names it as the reason:

- **Available.**
- **◌ PLANNED**: no source delivers it yet. No figure and no example.
- **◆ Pending decision**: names the RC or ADR that decides.
- **◈ Restricted**: names the one authorisation that is missing, and how to go on.

Planned and pending things disappear when "Show planned" is off, and are never in the public view.

## Who signed
Exactly three marks, by `SignerMark`: "◉ You · human key", "◐ Session", "▣ Plan · grade 1". In the public view the first is "◉ Owner · human key". Where the contract names no signer there is no mark; never guess one.

## Every screen has all states
Normal, empty, loading, partial, error. Use the matching fixture for each. An empty state says what would appear and why it is empty. An error says what failed and what the human can do. A refusal stays on the page, with its reason and the next step.

## Interaction
- The page signs nothing and decides nothing. An action is a confirmed click that hands identifiers to the core, only for the operations of the contract (ADR-0022). The dialog says what is signed, who signs and which clause of the policy allows it.
- A command is text to copy, alone below its sentence, with its shell as the label (`Command`, `Said`).
- Every time is UTC and says so (`when`).
- Keyboard first: every action reachable by keyboard, visible focus ring in `--fn`, shortcuts listed on `?`.
- Respect `prefers-reduced-motion`; animation only to show change, under 200 ms.

## The public view
The same screens without controls, commands, planned things and local paths. What must not get out is kept out of the export, not only hidden by the page.

## Accessibility
- Text contrast at least 4.5:1 on every surface in both themes; the border of a control 3:1.
- Semantic HTML (header, nav, main, table with headers). Icons have text labels or `aria-label`.

## Done means
Screenshots of each changed screen in dark and light and of the states that matter, one of the public export if it changed, attached to the report.
````

## 7. What was tested

In the container of this package (Linux, Python 3.12, Node 24), on aaa6a40, the last commit that changes code or tests:

| Check | Result |
|---|---|
| Whole unit suite | `3369 passed, 18 skipped in 646.91s` |
| Page tests | 12 files, `435 passed` |
| Clean install and second build in a new folder (`test_next.py`) | `dist/` is the same byte for byte |
| `actionlint`, `make_gate_script.py --check`, `check_packages.py`, `ai_use_log.py` | passed |
| `check_protected_files.py`, against `origin/main` and `origin/wp/c2-v4` | no finding |

Seen in Edge, with the data of the mock and the export of a test project: the pictures here, the overview in light, and the decisions at a width of 480 pixels without sideways scrolling. In both, the browser reported all three fonts as loaded.

| | |
|---|---|
| ![The signing dialog](dialog-dark.png) | ![Decisions, light](decisions-light.png) |
| ![Project](project-dark.png) | ![Plans](plans-dark.png) |
| ![Engineering](engineering-dark.png) | |

## 8. Size and reading order

Without what came from `main`, the build, the fonts, the pictures and the two documents: about 130 lines added, more than half of them tests. Read the three commits one by one; for the merge, `git show --remerge-diff 2ef29c8` shows only what was decided by hand.

1. `Act.tsx`, `App.tsx`, `Shell.tsx`, `Engineering.tsx`: where both sides met.
2. `tokens.css`, `export.py`, `server.py`.
3. `findings.test.tsx`, `test_export.py`, `test_next.py`.
