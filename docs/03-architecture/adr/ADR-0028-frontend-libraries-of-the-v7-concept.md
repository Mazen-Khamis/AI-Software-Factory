# ADR-0028: The Libraries of the Frontend for the V7 Concept

Status: accepted, 30 Dec 2026, Mazen Khamis. Adds to [ADR-0017](ADR-0017-frontend-technology.md), points 2 and 3, and changes the wording of neither; every other point of ADR-0017 stays, above all the supply chain rules (point 4), the types from the contract (point 5) and `tokens.css` as the only colours and fonts (point 6). Follows the [architecture principles](../principles.md).

## Requirements served

FR-164 and FR-167 to FR-170 (the screens), IR-025 to IR-028 (the server's boundary, unchanged), QR-024 (readable design), SR-001 and SR-006 (no secret and no means of approval in the browser), ADR-0014 (what an installed package may do).

## Context

1. On 30 Dec 2026 the owner made SYNAPT V7 the design concept (`docs/design/reference-v4.html`, PR #216): a concept of user jobs, navigation and screens, not a template to copy. It asks for a workspace and project navigation with deep links, accessible dialogs, menus and tabs in many places, an engineering graph with the modes overview, focus and impact, and charts for operations.
2. ADR-0017, point 3, already names React Router, TanStack Query, ECharts and Playwright as later options, each to be added by a work package that names its need, and React Flow for the graph. It names nothing for accessible primitives.
3. A specification written for the concept (`reference-v4_Frontend_Concept_and_Implementation.md`, not in the repository) also proposes Radix UI, Cytoscape.js, Monaco, Zod, Storybook, ESLint and Prettier, Tailwind, and a backend of FastAPI and PostgreSQL.
4. Six weeks remain before 9 Feb 2027. Every library is a supply chain cost and a size cost; every one the screens will not use in that time is cost without use.

## Decision

1. **Added now, by the work package that builds the shell of the V7 concept (D0b):**
   - **React Router**: the routes and deep links of the concept. The address format of FR-167 stays where it exists.
   - **TanStack Query**: the cache of the resources and the refetch on events, as ADR-0017 describes.
   - **Radix UI primitives** (only the packages used: dialog, popover, tabs, dropdown menu, tooltip): behaviour and accessibility; the look comes from `tokens.css` and our components. No Radix theme.
   - **Playwright**, as a development dependency only: browser tests and screenshots against the mock server. It never runs on the owner's machine with `FACTORY_*` keys in the environment.
2. **Added by the package that first needs them:**
   - **Cytoscape.js** for the engineering graph and later the memory graph, **instead of React Flow**: one graph library for both, layouts included. Loaded only by the routes that draw a graph.
   - **Apache ECharts** for the charts of operations and costs. Loaded only by those routes; imported per chart type, not the whole package.
3. **Not now:**
   - **Monaco**: several megabytes; in the factory code is changed by the agents and signed by the owner, not edited in the browser. A diff is shown without it. Decided again when a screen needs editing in the browser.
   - **Storybook, ESLint and Prettier, Zod**: decided again after the capstone. Types come from `schemas/` (ADR-0017, point 5).
   - **Tailwind and shadcn/ui**: no, as in ADR-0017. One styling system: CSS on `tokens.css`.
4. **The backend does not change.** No FastAPI, no PostgreSQL. The signed records on the records branch stay the source of truth (ADR-0006); a database, if ever, is a derived index that can be rebuilt from the records, with its own ADR.
5. **Conditions for every library of this record:** exact version pinned in `package.json` and `package-lock.json`; `npm ci --ignore-scripts`; licence checked and named in the package's report (MIT or Apache-2.0 expected); the byte-for-byte build check of ADR-0017 stays green; the CSP stays `default-src 'self'` with nothing from another origin, so a library that needs `eval`, a remote font or an inline `<style>` element is refused or configured not to; the size of `dist/` before and after is named in the report.

## Consequences

- The shell of the concept is built once on these libraries; D3 to D7 build on it.
- `dist/` grows; graph and chart code is split by route so the first page does not carry it.
- A colleague finds the most common React stack.
- Monaco, Storybook and a database stay open and are not built in by accident.

## Accepted by

Mazen Khamis, 30 Dec 2026
