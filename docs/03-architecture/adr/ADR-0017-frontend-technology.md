# ADR-0017: The Technology of the Command Center's Frontend for Stage B

Status:  accepted, 10 Dec 2026, Mazen Khamis, with option (c) and variant (1) of shipping built files (open point 1 decided); added to on 30 Dec 2026 by [ADR-0028](ADR-0028-frontend-libraries-of-the-v7-concept.md) (React Router, TanStack Query, Radix UI primitives and Playwright now; Cytoscape.js instead of React Flow and ECharts with the package that needs them; Monaco, Storybook and Tailwind not now); open points 2 and 3 are decided at UI.0. Supersedes point 5 of [ADR-0010](ADR-0010-command-center-technology.md) (proposed, never accepted); leaves the contract ([contract.md](../spec/command-center/contract.md)) and the read-only boundary (FR-164, IR-025 to IR-028) as they are. Belongs with the [audit](../spec/command-center/audit-stage-b.md), the [information architecture](../spec/command-center/information-architecture-stage-b.md), the [design brief](../spec/command-center/design-brief-stage-b.md) and the [roadmap](../spec/command-center/roadmap-ui.md). Follows the [architecture principles](../principles.md).

## Requirements served

FR-164, FR-167, FR-168, FR-169, FR-170 (what the screens are and that they stay read-only but for FR-174 and IR-028); IR-025 to IR-028 (the server's boundary, unchanged); IR-026 (live update within 5 s); QR-024 (a dark, readable design); QR-025 and QR-026 (performance across projects); SR-001 and SR-006 (no secret and no means of approval in the browser); CR-005 (AI use documented); ADR-0014 (what an installed package may do); G8 (one command center).

## Context

1. The frontend is 1,932 lines of plain modules without a build (23 files): a router, a data layer with a cache and an event stream, an inspector, a palette, four SVG drawings and seven screen modules ([audit](../spec/command-center/audit-stage-b.md)). It renders lists and tables from the answers of the core and draws one workflow canvas and one code graph by hand.
2. Stage B added to the core what the browser does not show: the portfolio (RC-012) and intents and drafts (RC-013). The vision asks for more than lists: a dense dark HUD across projects, a graph of each project at the top left, the assistant as a presence, live change, fewer trips to the terminal (vision, sections 2, 4 and 5). The owner's strategic preference is React with TypeScript.
3. The constraints that do not move: the browser computes no status and signs nothing (FR-164); every file is served by the factory's own server from its own origin, nothing from another origin (frontend-handoff.md; CSP `default-src 'self'`); the files ship inside the Python package (`pyproject.toml`, `package-data`); every keyed command runs only from a clean checkout of `main` or an editable install of one (ADR-0014): a file Git does not know in the checkout stops every signing command, including the browser's own `--session` decision; the supply chain of a tool that holds keys is a risk named in decisions-and-risks.md (R-15) and in ADR-0010's rejection of a compiled SPA.
4. ADR-0010 chose plain modules for "six screens that mostly render lists"; its own risk said "the effort can exceed that of a framework". The screens are eight, two more views come with stage B, and the HUD and graph needs are drawing, not lists.

## Options

| | (a) Vanilla modules, no build | (b) A small library, no build | (c) React and TypeScript with Vite |
| --- | --- | --- | --- |
| What it is | what exists, grown: ES modules, hand-written DOM and SVG, `tokens.css` | one library served as a vendored file whose hash is recorded (e.g. Preact with HTM, or Lit), ES modules, no bundler | TypeScript components compiled by Vite into static files; libraries from npm with a lock file |
| Contract and read-only boundary | neutral: fetches JSON, renders; nothing in the frontend decides | neutral | neutral: the same JSON; the boundary lies in the server and the core, not in the frontend technology |
| Security and supply chain | best: zero dependencies; everything readable in the repository; nothing runs at build time | one file, one hash, reviewed once per version; no build tool | a dependency tree of hundreds of packages at build time (Vite, esbuild, Rollup, TypeScript, React); the built files are what runs in the browser, not what was reviewed; needs `npm ci` with a lock file and pinned versions, a review of lock changes, and a rule that the build runs only where no key is (the agent's container, CI), never on the owner's machine with keys in the environment |
| Testability and type safety | no types; tests are a browser check against fixtures (today: a smoke test in `test_command_center_server.py`); logic in modules is hard to unit-test without a DOM | as (a), with components as functions | TypeScript types generated from the JSON Schemas of the contract (`openapi.json`, `schemas/`): a field renamed in the contract fails the build; Vitest for components and the data layer; Playwright for the screens against the mock server |
| Size of the code | 1,900 lines today; the HUD, the graph, the draft view, live rendering would add about the same again, by hand | somewhat less: templates and state handling come from the library | less per screen; more scaffolding; a `package.json`, a config, a types folder |
| A colleague joining | must learn the house conventions of 23 files; nothing to look up | small, documented library | the most common stack; what a colleague knows; documented everywhere |
| HUD and graph needs | hand-written SVG as today (`viz/`): fine for lists of nodes, laborious for a layout that moves, zooms, highlights paths | as (a) | React Flow or ECharts draw the graph with layout, zoom, selection; Motion animates state changes under 200 ms; both are later options, not the first commit |
| Live updates | the event stream and a full refetch, as today; partial re-render by hand | the library re-renders what changed | TanStack Query holds the cache, refetches on `stream.reset`, and later per event kind; components re-render what changed |
| Shipping in the Python package | the files are the source: `package-data` as today | the vendored file is checked in: as today | the build output is a folder of static files; two ways: (1) commit the built files (`src/factory/center/next/dist/`) so that the wheel and the checkout hold the same reviewed bytes, with a CI check that a fresh build reproduces them; or (2) build in CI and put `dist/` in the wheel only, with `dist/` in `.gitignore` so the guard of ADR-0014 does not count it; an editable install then needs a local build before `/next` works |

### Judged against the criteria

- **The boundary is not the question.** All three read the same contract and can sign nothing; ADR-0014's guard protects the keyed commands whatever the frontend is. (c) adds one rule: the build never runs on the owner's machine with a key in the environment, and the built files never come from a developer's machine.
- **Security favours (a), then (b), then (c).** (c) is acceptable only with: a lock file, `npm ci --ignore-scripts`, pinned versions, the smallest set of libraries, the build in CI or the agent's container, and the built files reviewed by reproduction (variant (1) above). This is the same discipline the agent job already applies to the Claude Code package (`package-lock.json`, pinned versions, `npm ci`).
- **Type safety and tests favour (c) clearly.** Today the frontend has no types and one smoke test; every renaming in the contract is found by a human in the browser. With types generated from the schemas, the contract becomes checkable in the frontend.
- **Size and the colleague favour (c) once the HUD and the graph are built;** for the eight list screens alone, (a) was and is enough.
- **(b) is the worst of both:** a dependency without the ecosystem; a colleague learns a niche library; no types.

## Decision 

1. **(c): React 19 with TypeScript, built by Vite,** in its own folder `src/factory/center/next/`, served by the existing server at `/next` beside the old frontend until it replaces it (section "Migration"). The old frontend is not touched before UI.1 shows every screen in every state.
2. **The smallest sustainable set of libraries for the first commit:** React, React DOM, TypeScript, Vite; a schema-to-type generator run in CI from `schemas/` (json-schema-to-typescript or openapi-typescript; one of them, chosen at UI.0); Vitest for unit tests of the data layer and components. Nothing else.
3. **Later options, each added only by a work package that names its need:** React Router (when the hash router of today is replaced; the address format of FR-167 stays); TanStack Query (when the data layer with cache and event-stream refetch is rewritten; until then the existing `data.js` pattern is ported); Zustand (only if state outgrows React's own; expected never); React Flow (the project graph of the HUD; UI.1); ECharts (cost and timeline charts; UI.1 or later; not for the graph); Motion (state change animation under 200 ms and `prefers-reduced-motion`; UI.1); Playwright (screen tests against the mock server; UI.0 if the suite's smoke test is not enough); Tailwind and shadcn/ui: **not planned**: the design has one `tokens.css` and a small `app.css`; a utility framework and a component kit would bring a second styling system and a generator of files into the repository for no screen that needs them.
4. **Supply chain rules:** `package.json` and `package-lock.json` committed; `npm ci --ignore-scripts`; versions pinned exactly; a lock change is a reviewed change; the build runs in CI and in the agent's container, never on the owner's machine with `FACTORY_*` keys in the environment; built files are committed under `src/factory/center/next/dist/` and CI fails if a fresh build does not reproduce them byte for byte (so the wheel and the checkout hold reviewed bytes, and the guard of ADR-0014 sees a clean tree). The server serves `dist/` with the CSP of today; nothing from another origin.
5. **Types from the contract:** the TypeScript types of every resource are generated from `schemas/`, never written by hand; a field the core does not deliver stays `"not available"` in the view (FR-164).
6. **What stays:** `tokens.css` as the only colours and fonts (extended by the design brief); the address format and the eight screens of FR-167; the mock cases; the public export (FR-166) built from the same components without controls or token.

## Migration, incremental

| Step | Old frontend at `/` | New frontend at `/next` |
| --- | --- | --- |
| UI.0 | unchanged | the shell, the data layer, the tokens; all eight screens open with the mock fixtures in every state, each saying "not built yet" where it is |
| UI.1 | unchanged | the eight screens and the two new views complete, read-only; a side-by-side check against the old frontend on the same project |
| after UI.1 | removed in one commit | moves to `/`; the export uses it |

The server change for UI.0 is one route prefix and one folder in `static_files()`; the contract does not change.

## Consequences

- A second language and toolchain enter the repository, with the rules of point 4; CI gains a Node step (as the agent job already has one).
- A frontend change becomes a build; a built file is reviewed by reproduction, not by reading.
- The contract gains a consumer that checks it; a renaming breaks the build instead of a screen.
- The HUD, the graph and live change become drawable with libraries instead of hand-written SVG.
- If the owner chooses (a) instead, the audit and the information architecture stay valid; the design brief's tokens apply to `tokens.css` as they are; the graph is drawn in `viz/` by hand, and the roadmap's UI.0 becomes a refactoring of the existing modules into typed JSDoc with a browser test runner.

## Open

1. Decided by the owner, 13 Dec 2026: variant (1), the built files are committed.
2. The schema-to-type generator (two candidates); decided at UI.0.
3. Whether Playwright is needed at UI.0 or the existing smoke test with fixtures suffices; decided at UI.0.

## Accepted by

Mazen Khamis, 10 Dec 2026