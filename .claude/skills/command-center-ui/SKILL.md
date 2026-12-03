---
name: "command-center-ui"
description: "Use when building or changing screens of the factory command center: colours, type, layout, states and accessibility, so every screen looks like one product."
---

# Command center UI

One look across all screens: a calm engineering console, dark by default, readable for hours. Data first, decoration never.

## Tokens (define once in `tokens.css`, use only these)
```css
:root {
  color-scheme: light dark;
  --bg:   light-dark(#eef0f3, #0b0d11);
  --bar:  light-dark(#f4f5f7, #0f1217);
  --ed:   light-dark(#ffffff, #12151b);   /* panels */
  --rule: light-dark(#e1e5eb, #222833);   /* borders */
  --ink:  light-dark(#171b22, #e1e5ec);   /* text */
  --dim:  light-dark(#687182, #7c8596);   /* secondary text */
  --fn:   light-dark(#2350c4, #8ab4ff);   /* accent, links, focus */
  --ok:   light-dark(#2f7d4a, #86d49b);
  --str:  light-dark(#8f6200, #e8c66f);   /* attention */
  --warn: light-dark(#b3261e, #ff8a80);   /* blocked, failed */
  --kw:   light-dark(#c2431c, #ff9e7a);   /* highlights in code */
  --m: "Cascadia Code", "Cascadia Mono", Consolas, "SF Mono", Menlo, "DejaVu Sans Mono", monospace;
  --s: "Segoe UI", system-ui, -apple-system, "Helvetica Neue", Arial, sans-serif;
}
```
No other colours or fonts. No web fonts, no CDN: everything works offline.

## Type and layout
- Monospace (`--m`) for identifiers, hashes, paths, numbers, record fields. Sans (`--s`) for labels and prose.
- Base size 14px, line height 1.5. Numbers right-aligned with tabular figures.
- A top bar with project switcher and status; content in panels on a grid; a side area for the assistant later.
- Spacing on a 4px scale. Borders 1px `--rule`. Radius small (4px). No shadows except a faint focus glow.

## Status (management by exception)
- Traffic light: `ok` green, `attention` amber, `blocked` red, `unknown` dim. Always colour AND a word AND an icon or shape; never colour alone.
- Show what needs the human first: blocked, then attention, then the rest folded.
- Every status shows its reason on hover or expand, with a link to the record it comes from.

## Every screen has all states
Normal, empty, loading, partial, error. Use the matching fixture for each. An empty state says what would appear and why it is empty. An error says what failed and what the human can do.

## Interaction
- Read-only until a change request allows actions. No button may approve, sign or write a record.
- Keyboard first: every action reachable by keyboard, visible focus ring in `--fn`, shortcuts listed on `?`.
- Respect `prefers-reduced-motion`; animation only to show change, under 200 ms.

## Accessibility
- Text contrast at least 4.5:1 on its background in both themes.
- Semantic HTML (header, nav, main, table with headers). Icons have text labels or `aria-label`.

## Done means
Screenshot of each screen in dark and light theme and in each state, attached to the report.