# Package D0: foundation of the V4 command center

Branch `wp/c2-v4-d0`, base `wp/c2-v4` (a049a41), 29 Dec 2026.

## Read first

1. Every screen now stands in one shell with the look of the reference. The content of the screens is not redesigned; that is D3 to D7.
2. Eighteen screens of the function map have no source yet. The navigation shows them as PLANNED, or with the change record that decides them, and without any figure. The public view renders none of them.
3. The mark of who signed appears only on the runs of a plan. Elsewhere the contract does not say who signed (section 5).
4. No route, no request and no signature changed. The signing dialog only says more.
5. Four questions for the owner are in section 4. The first two concern the skill `command-center-ui`, which this package no longer matches in three points.

![Overview, dark](overview-dark.png)

## 1. What changed

| Part | Where |
|---|---|
| Colours and fonts, dark by default, light by a button | `tokens.css` (the served file and the copy of the build; a test compares them) |
| Navigation, top bar, status bar with connection and session | `Shell.tsx` |
| One table of all screens; each unbuilt one quotes its row of the function map | `navigation.ts`, page in `Unbuilt.tsx` |
| Available, Planned, Pending decision, Restricted | `Availability.tsx`; the cases without a session and without write access use it |
| "You · human key", "Session", "Plan · grade 1" | `Signer.tsx`, used in `Plans.tsx` and in the dialog |
| The dialog says what is signed, who signs and the clause of the policy | `Confirm.tsx` |
| Cards and status badges, each badge with a shape and a word | `Card.tsx`, `shared.tsx`, and the screens that use them |

Two defects of the old page went away with this:

- "not approved" was drawn green, because its class name contained `approved`.
- A plan run approved in a session was labelled "signed by the human". It now says "Session".

![The signing dialog](dialog-dark.png)

## 2. Decisions

- **The names "Projects" and "Decisions" stay.** The function map says "Portfolio" and "Approvals", but FR-167 is approved and the server's refusals name "the screen Decisions".
- **System fonts only.** Headings use Bahnschrift where it exists (Windows), otherwise a system font.
- **The cursor behind a heading does not blink.** The skill allows movement only for a change.
- **The assistant opens as a dock on the right** from a button in the top bar, as in the reference.
- **The theme and "Show planned" are not remembered** after a reload.
- **The public view says "Owner · human key"** instead of "You · human key", because its reader is not the owner.
- **Pause and resume of a plan say "No approval is signed".** They are recorded with the recording key (ADR-0022).
- **Architecture is shown as Planned.** The function map gives it a page today, but no resource of this server delivers it.

## 3. Changed tests

- `App.test.tsx`: one import, because the list of screens moved to `navigation.ts`.
- `readonly.test.tsx`: stricter. No screen, bar or attribute of the public view may hold planned text. Two tests were added.
- No existing assertion was removed or loosened.

## 4. Questions for the owner

1. **May the fonts of the reference be embedded?** Inter, Space Grotesk and DM Mono are under the OFL and could be served from the repository. The skill says "no web fonts", so this package uses system fonts, and headings look different on a computer without Bahnschrift.
2. **May the skill `command-center-ui` be brought in line?** I did not change it. Proposed: replace its list of tokens with "the tokens are those of `src/factory/center/tokens.css`" (`--kw` is gone; `--plan`, `--ok`, `--button` and others are new), its radius of 4 px with "8 px for cards", and "no shadows" with "a glow only on the accent".
3. **Shall "Projects" and "Decisions" become "Portfolio" and "Approvals"?** That needs a change of FR-167 and of one text in `src/factory/center/routes.py`.
4. **Is "Owner · human key" right for the public view**, or shall it use the same three marks word for word?

## 5. Open or uncertain

- **Who signed is missing in the contract** for the approval of a plan itself (`plan.approval`), for `project.runs[].approval`, for the records of the inbox, for merged drafts and for the workflow. `chain.graph.nodes[].signed_by` allows `role-human` and `factory`, but no session. The pages show no mark there and guess none. This is for D2.
- **The script of the public view still contains the names of the planned screens**, because both views share one build. They are never rendered, but a reader of the source can find them.
- **The merge with `wp/d9-page` will conflict** in `App.tsx`, `Plans.tsx`, `Project.tsx`, `Draft.tsx`, `Intent.tsx` and `Overview.tsx`. Most changes there only replace a heading and its section by `Card`.
- **Not tested:** a screen reader, a browser other than Edge, a real project. The pictures come from the mock and from the export of a test project.
- The command palette and the keyboard help of the reference are not built.

## 6. What was tested

In a Linux container of this package, on the committed state of the code:

| Check | Result |
|---|---|
| Full unit suite | 3088 passed, 17 skipped |
| `npm run build`, then all page tests | 10 files, 351 passed |
| Clean install and second build in a new folder (`test_next.py`) | `dist/` is the same byte for byte |
| Contrast, computed in both themes | every text colour at least 4.5:1 on all six surfaces |
| No colour, font name or inline style outside `tokens.css` | passed |
| Every unbuilt screen quotes its row of the function map | 18 of 18 |
| `actionlint`, `make_gate_script.py --check`, `check_packages.py`, `ai_use_log.py` | passed |

Seen in Edge, through a DevTools script, because the plain `--screenshot` of Edge was reported earlier as unreliable with the event stream:

- Overview, project, decisions, plans, workflows, the dialog, the assistant and the planned pages, some in dark and some in light. At a width of 480 pixels the project page does not scroll sideways.
- The exported page of a test project on eight addresses, one of them the address of a planned screen: no planned text in the rendered page, and no button.
- The pictures led to five repairs: the light of a project had no colour, the project switcher forgot the chosen project, the buttons of a long dialog lay below the edge, the stripes ran over the rounded corners, and cards inside cards were badly indented.

| | |
|---|---|
| ![Marks of the signer](marks-dark.png) | ![A planned screen, light](planned-light.png) |
| ![Overview, light](overview-light.png) | ![The public view](public-overview-dark.png) |

## 7. Size of the change and reading order

About 850 lines added and 220 removed, plus the pictures and this report. It is large because a new shell and new tokens reach every screen at once; half a shell would show two products. About 260 of the added lines are tests, and the two token files are the same file twice. `dist/` is built and need not be read.

1. `navigation.ts`, `Availability.tsx`, `Signer.tsx`: the rules.
2. `Confirm.tsx`: the dialog of every signature.
3. `Shell.tsx`, `App.tsx`, `route.ts`: the frame, and what the public view leaves out.
4. `shell.test.tsx`, `readonly.test.tsx`, `tokens.test.ts`, and the two Python tests.
5. `tokens.css`, `style.css`.
6. The other screens: mostly `Card` and `Badge` in place of the old markup.
