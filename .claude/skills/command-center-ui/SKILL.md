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
