# Area C — Command center UI: technology scouting

> Working notes of the technology scouting of 3 Dec 2026. **Research, not reviewed; proposals for the optimization backlog.** Written by a research agent from public pages; nothing was cloned, installed or run. The pages were read through a tool that extracts text, so wording was not always seen character by character. Kept as the source of [../A-landscape.md](../A-landscape.md) and [../B-ranking.md](../B-ranking.md).

Date checked for every entry: **3 Dec 2026**. Method: public web pages only (search + page fetch); nothing was cloned, downloaded, installed or run.

**Markers.** `verified` = read today on the project's own repository, documentation or package-registry page. `unverified claim` = secondary source or search snippet. `assumption` = inference of the author of this report.

**Caveat on "verified".** Pages were read through a fetch tool that converts the page to text and answers questions about it; GitHub's "Releases" sidebar was usually not present in that text. Latest versions were therefore read on the package registries (PyPI, npm registry) and are marked as such. Where a number was only seen on a registry and not in the repository, this is said.

---

## C1. Graphify (most important item)

### Entry 1 — Graphify (Graphify-Labs/graphify, PyPI package `graphifyy`)

| Field | Finding | Source | Marker |
|---|---|---|---|
| Repository | `https://github.com/Graphify-Labs/graphify`; README names this as the official source repository | https://github.com/Graphify-Labs/graphify | verified |
| Earlier owner URL | `https://github.com/safishamsi/graphify` returns the Graphify-Labs page (same stars, same README) — the repository appears to have been transferred to an organisation | https://github.com/safishamsi/graphify | verified (that the URL shows the Graphify-Labs content); "transferred" is an assumption |
| Forks / mirrors that still say "the only official repository is safishamsi/graphify" | exist on other hosts and in search results (old READMEs) | search results | unverified claim |
| Licence | Repository sidebar: Apache-2.0 and MIT (files LICENSE, LICENSE-MIT, NOTICE). PyPI metadata says Apache-2.0 only. The README text at one place says Apache-2.0. Treat as "Apache-2.0, with an MIT file present"; the exact dual-licence wording was not read in the licence files | https://github.com/Graphify-Labs/graphify , https://pypi.org/project/graphifyy/ | verified (what the pages show); the legal reading is an assumption |
| Maturity | about 156k stars, 15k forks, 3,400 commits on branch `v8`, not archived; version 0.9.125 released 2 Dec 2026 (pre-1.0); about ten releases between 20 Nov and 2 Dec 2026 | repo page, https://pypi.org/project/graphifyy/ , https://github.com/Graphify-Labs/graphify/releases | verified |
| Age | launched April 2026 | https://www.infoq.com/news/2026/09/graphify-codebase-exploration/ | unverified claim |
| Python | `>=3.11.5, <3.15` — Python 3.12 is inside the range | PyPI page | verified |
| Install | `uv tool install graphifyy` (or pipx / pip), then `graphify install` registers a skill for the assistant (default: Claude Code; more than 20 assistants listed); invoked as `/graphify .` | repo README | verified |
| Package name trap | The package is `graphifyy` (double y); README: "Other `graphify*` packages on PyPI are not affiliated." | repo README, PyPI | verified |
| Outputs | Folder `graphify-out/`: `graph.json` (full graph), `graph.html` (interactive browser view), `GRAPH_REPORT.md` (communities, central concepts, connections, suggested questions), `manifest.json` (fingerprints of files), `cache/`, `converted/`, `cost.json`; optional SVG, Mermaid call-flow HTML, Markdown wiki (`--wiki`), push to Neo4j / FalkorDB | README; https://docs.graphify.com/concepts/outputs.md | verified |
| `graph.json` schema | Documented only loosely: the docs say the JSON "uses NetworkX node-link conventions"; readers accept a `links` array and, for compatibility, an `edges` array; top-level `graph.schema_version` and `graph.graphify_version`; nodes carry id and label and usually `source_file` and `file_type`; edges carry source, target, `relation` (examples: `calls`, `imports`, `inherits`, `references`, also `uses`, `mixes_in`, `method`) and a confidence tag. The docs warn that fields vary by extractor and release. **No formal JSON Schema was found.** | https://docs.graphify.com/concepts/outputs.md , https://docs.graphify.com/concepts/provenance.md , README | verified |
| Provenance tags | `EXTRACTED` (explicit in source), `INFERRED` (derived by name/import resolution or semantic analysis), `AMBIGUOUS` (evidence unclear). The README mentions only the first two; the docs page lists three. Numeric scale of confidence scores is not documented | same | verified |
| `graph.html` | default limit 5,000 nodes, above that an aggregated community view (`--node-limit N`). Which JavaScript library it uses and whether the file is self-contained (no CDN) was **not** stated | README | verified (limit); library unknown |
| Does it call an LLM? | Code: parsed locally with tree-sitter (about 40 languages), no model. A model is used only for "semantic extraction" of non-code files (Markdown, text, PDF, Office, images, transcripts) and for naming communities (node labels are sent). `--code-only` or `GRAPHIFY_BACKEND=none` disables every model call | https://docs.graphify.com/open-source/configuration/llm-providers.md , README | verified |
| Access it needs | Read access to the folder; write access to `graphify-out/`; for the semantic pass either the assistant's own model (skill) or one of: `ANTHROPIC_API_KEY`, `OPENAI_API_KEY`, `GEMINI_API_KEY`/`GOOGLE_API_KEY`, `MOONSHOT_API_KEY`, `DEEPSEEK_API_KEY`, Azure key + endpoint, AWS credentials, Ollama URL, or the signed-in `claude` CLI. **Auto-detection picks the first key it finds in the environment** unless a backend is set explicitly | same | verified |
| Other side effects | Query log at `~/.cache/graphify-queries.log` (opt out `GRAPHIFY_QUERY_LOG_DISABLE=1`); optional git hooks (`graphify hook install`) rebuild on commit/checkout; `graphify watch`; README states no telemetry; a hosted MCP endpoint and a commercial hosted product exist next to the open-source CLI | README | verified |
| MCP | local `graphify-mcp` over stdio (extra `graphifyy[mcp]`), tools such as `query_graph`, `get_node`, `get_neighbors`, `shortest_path`, `god_nodes`, `graph_stats` | README | verified |
| Reception | mixed day-to-day experience reported; benchmark numbers are self-reported | https://www.infoq.com/news/2026/09/graphify-codebase-exploration/ | unverified claim |

**Fit (2 lines).** Its `graph.json` is a plain node-link JSON that a command center can read and draw with its own graph component; code-only mode needs no key and no network, which matches the rule "no secret, small surface".
The HUD should consume `graph.json` (not embed `graph.html`), and should treat it as untrusted, loosely specified input behind an own adapter and an own JSON Schema.

**Main risks.** (1) Very fast release rhythm, pre-1.0, no published schema: fields may change; pin the version and check `schema_version`. (2) Key auto-detection: if any provider key is in the environment and non-code files are present, content may be sent to that provider — run with `--code-only` or `GRAPHIFY_BACKEND=none`. (3) Name confusion: double-y package name, unaffiliated `graphify*` packages, many forks. (4) Large dependency tree with many extras (not inspected). (5) Licence wording differs between repo sidebar and PyPI. (6) The docs say the graph holds source-derived labels and needs the same access control as the source — relevant for the public view.

### Other projects named "Graphify" (unrelated)

| Project | What it is | Source | Marker |
|---|---|---|---|
| `BuggyOrg/graphify` | layouts graphs in KGraph format to SVG; 2 stars; licence section says "TODO" | https://github.com/BuggyOrg/graphify | verified |
| `juniorgasparotto/Graphify` | library that turns an object into graph information; 0 stars, 1 commit | https://github.com/juniorgasparotto/Graphify | verified |
| `dobbo-ca/graphify-go` | Go implementation related to the main tool | search result (pkg.go.dev) | unverified claim |
| Numerous same-name forks/copies (`Sirhan1/graphify`, `PTKu/graphify`, `husc/graphify`, `csm101/graphify`, `avohq/graphify`, `TOOTW/graphify`, `Nectrion/graphify`, gitee copies) | appear in search; not inspected; relation unknown | search results | unverified claim |

Conclusion: yes, there are several unrelated or unofficial projects with this name; the one meant in the context is almost certainly Graphify-Labs/graphify (assumption).

---

## C2. Server side in Python and schema tooling

### Entry 2 — FastAPI (+ Starlette, Pydantic)

- URL: https://github.com/fastapi/fastapi · https://pypi.org/project/fastapi/ · https://fastapi.tiangolo.com/tutorial/server-sent-events/
- Licence: MIT (repo) — verified. Starlette: BSD-3-Clause (https://github.com/Kludex/starlette) — verified.
- Maturity: about 105k stars, not archived; version 0.165.0 of 18 Nov 2026, still pre-1.0; requires Python >= 3.11 (PyPI) — verified. Starlette 1.10.0 of 24 Oct 2026, about 12.8k stars (PyPI, repo) — verified.
- OpenAPI/JSON Schema: generates OpenAPI from type hints (repo README) — verified. Pydantic's schema output follows JSON Schema Draft 2020-12 and OpenAPI 3.1.0, via `model_json_schema()` / `TypeAdapter.json_schema()` (https://pydantic.dev/docs/validation/latest/concepts/json_schema/) — verified.
- SSE: built in since FastAPI 0.135.0 (`fastapi.sse.EventSourceResponse`, `ServerSentEvent`), keep-alive comment every 15 s; `Last-Event-ID` must be read and honoured by the handler itself — verified on the tutorial page.
- Fit: one process gives REST + OpenAPI file + SSE + static files; the OpenAPI file is the contract the frontend agents mock against. Python 3.12 is supported.
- Main risk: pre-1.0 with frequent releases (pin versions); "code-first" OpenAPI means the file changes when code changes — freeze an exported copy and diff it in CI.

### Entry 3 — Alternatives: Starlette alone, Litestar, Flask/Quart, Django

- Starlette alone: only hard dependency is `anyio` (repo README) — verified. Smallest surface, but no OpenAPI generation of note (only a YAML-docstring `SchemaGenerator`) — assumption on the second half.
- Litestar: https://github.com/litestar-org/litestar , MIT, about 8.6k stars, 2.25.0 of 18 Oct 2026, generates OpenAPI 3.1.0, supports msgspec and Pydantic — verified. SSE support not seen on the page — not verified.
- Flask / Quart / Django: not opened today. Flask and Django have no built-in OpenAPI generation; Django is large for a read-mostly single-user tool — assumption (training knowledge).
- Fit: Starlette + hand-written OpenAPI ("spec-first") is the fallback when dependencies must be minimal. Litestar is a sound peer of FastAPI with a smaller community.
- Main risk: smaller ecosystems mean coding agents have fewer examples; Starlette alone means writing the OpenAPI file by hand and keeping it true.

### Entry 4 — Schema and contract tooling

| Tool | URL | Licence | Maturity (observed) | Marker | Note / risk |
|---|---|---|---|---|---|
| datamodel-code-generator | https://pypi.org/project/datamodel-code-generator/ | MIT (PyPI) | 0.107.0 of 2 Dec 2026, pre-1.0; inputs OpenAPI 3, JSON Schema, AsyncAPI; outputs Pydantic v2, dataclasses, TypedDict, msgspec | verified on PyPI (repo not opened) | Lets the existing JSON Schemas of the records stay the single source; dev-time only. Risk: generated code style changes between versions. |
| Schemathesis | https://pypi.org/project/schemathesis/ | MIT (PyPI) | 4.34.4 of 27 Nov 2026 | verified on PyPI (repo not opened) | Property-based test of the live server against the OpenAPI file — a good gate for "switch from mock to live". Python, dev-time only. |
| openapi-typescript | https://github.com/openapi-ts/openapi-typescript | MIT | about 8.4k stars; README: "This project is in maintenance mode and is no longer receiving future updates." | verified | Types only, no runtime; still usable but frozen. Risk: no support for future OpenAPI versions. |
| Prism (mock server) | https://github.com/stoplightio/prism | Apache-2.0 | about 5.1k stars, 3.x current, not archived, 117 open issues | verified | Mock server and validation proxy from OpenAPI 2/3.0/3.1. Risk: Node tool with a large dependency tree; maintenance pace unclear. |
| MSW | https://github.com/mswjs/msw | MIT | about 18.4k stars | verified | Mocks in the browser through a Service Worker; needs a JS build setup. SSE mocking was not confirmed on the page. |
| Spectral | https://github.com/stoplightio/spectral | Apache-2.0 | about 3.3k stars | verified | Lints OpenAPI and AsyncAPI 2.x. Node, dev-time. |
| Redocly CLI | https://github.com/Redocly/redocly-cli | MIT | about 1.6k stars, v2 line, needs Node >= 22.12 | verified | Lint, bundle, and `build-docs` to one static HTML. **Telemetry is on by default** (opt out with `REDOCLY_TELEMETRY=off`). |

Fit for a small surface (assumption): a mock server can be 30 lines of the project's own Python that serves the example JSON files validated against the JSON Schemas; this avoids Prism/MSW altogether and reuses the same server process later for live data.

---

## C3. Frontend

### Entry 5 — htmx (+ SSE extension)

- URL: https://github.com/bigskysoftware/htmx · https://htmx.org/extensions/sse/
- Licence: Zero-Clause BSD (LICENSE file on master) — verified.
- Maturity: about 49.7k stars, not archived; `latest` = 2.0.11, and a dist-tag `next` = 4.0.2 exists on npm (https://registry.npmjs.org/htmx.org) — verified. Status of htmx 4 (stable or not) was not read.
- Notes: README: "dependency-free", about 14k min+gz, usable from one script tag, no build step — verified. SSE extension `htmx-ext-sse` 2.2.4: `sse-connect`, `sse-swap`, `hx-trigger="sse:<name>"`, own reconnection with back-off — verified.
- Fit: server renders HTML fragments (Jinja), browser swaps them; two vendored files, no Node toolchain. Very good for lists, inbox, record chain, traffic lights.
- Main risk: the contract "frontend against OpenAPI + JSON mocks" fits badly — htmx consumes HTML, not JSON; the mock/live switch then lives in the server templates. A 2-to-4 major transition is under way.

### Entry 6 — Alpine.js, Datastar

- Alpine.js: https://github.com/alpinejs/alpine , MIT, about 32.1k stars, not archived — verified; version not read. Small client-side state from HTML attributes; pairs with htmx; no build step — assumption (training knowledge) for the last part.
- Datastar: https://github.com/starfederation/datastar , MIT, about 5.3k stars, v1.0.5, one file of 12.52 KiB — verified. Site lists a Python SDK and accepts `text/html` and `text/event-stream` responses; a "Datastar Pro" offer exists, terms not read (https://data-star.dev/) — verified.
- Fit: Datastar is "htmx + Alpine + SSE in one file" and is built around server-pushed patches, which is exactly the live-update case.
- Main risk: young 1.0 with a small community (fewer examples for coding agents), and a paid tier whose boundary to the free core was not checked.

### Entry 7 — Svelte / SvelteKit, React + Vite, Vue, Solid, Lit

- Svelte: https://github.com/sveltejs/svelte , MIT, about 90.2k stars; npm 5.60.0 with 15 runtime dependencies (https://registry.npmjs.org/svelte/latest) — verified.
- React + Vite, Vue, Solid, Lit, SvelteKit: not opened today; all are MIT and mature — assumption (training knowledge).
- Fit: a compiled SPA is the natural match for "agents build against OpenAPI + mock JSON, later live": typed client, component tests, graph libraries as components (Svelte Flow, React Flow). React has the largest body of examples for coding agents; Svelte gives the smallest output.
- Main risk: a Node toolchain and several hundred transitive npm packages enter the supply chain (lock file, audit, offline build needed). Lit/web components avoid the framework but have fewer ready graph components.

"No build step" options, summarised (assumption): (a) htmx or Datastar with server templates; (b) Alpine or Lit loaded as ES modules from vendored files with an import map; (c) plain ES modules + `fetch` + `EventSource`. All three keep Node out of the repository; (c) has the smallest surface and the most hand-written code.

---

## C4. Live updates

### Entry 8 — Polling vs Server-Sent Events vs WebSocket

| Claim | Source | Marker |
|---|---|---|
| Without HTTP/2, SSE is limited to 6 open connections per browser per domain, shared over all tabs; with HTTP/2 the stream count is negotiated (default 100) | https://developer.mozilla.org/en-US/docs/Web/API/EventSource | verified |
| The browser reconnects by itself after the `retry` time; it sends the last `id` as header `Last-Event-ID`; HTTP 204 stops reconnection; a comment line about every 15 s keeps proxies from closing; the spec itself suggests one shared `EventSource` (shared worker) against per-server limits | https://html.spec.whatwg.org/multipage/server-sent-events.html | verified |
| SSE is one-directional (server to client) | MDN page above | verified |
| FastAPI has SSE built in since 0.135.0 with 15-s pings; resume by `Last-Event-ID` is the handler's job | https://fastapi.tiangolo.com/tutorial/server-sent-events/ | verified |
| sse-starlette: BSD-3-Clause, 3.7.1 of 22 Nov 2026, about 860 stars, ping (default 15 s) and disconnect detection | https://github.com/sysid/sse-starlette , https://pypi.org/project/sse-starlette/ | verified |
| A local server run by uvicorn speaks HTTP/1.1, so the 6-connection limit applies: more than 6 tabs each holding a stream would stall | — | assumption |
| WebSocket is only needed for client-to-server messaging in the same channel; the command center is read-mostly, so it is not needed | — | assumption |

- Fit: one SSE stream `/events` per tab that carries only "record X changed" (id + type + sequence number); the page then re-fetches by REST. Sequence number of the record chain = SSE `id`, so `Last-Event-ID` gives gap-free resume. Polling every few seconds with `ETag` is the zero-risk fallback and is enough for one user.
- Main risk: tab limit on HTTP/1.1 (mitigate: one stream per tab, close on `visibilitychange`, or a `BroadcastChannel`/shared worker); the server must detect changes in the git branch (file watch or poll) — that part is own code.

### Entry 9 — AsyncAPI and CloudEvents

- AsyncAPI: https://github.com/asyncapi/spec , Apache-2.0, about 5.3k stars, spec 3.1.0 marked latest — verified. SSE as a named protocol/binding was not confirmed on the page — not verified.
- CloudEvents: https://github.com/cloudevents/spec , about 6.0k stars, core v1.0.2, CNCF graduated project since 25 Jan 2024, JSON event format available — verified. Licence type not shown in the fetched text (Apache-2.0 is an assumption). Required attributes (`id`, `source`, `specversion`, `type`) are from training knowledge — assumption.
- Fit: a CloudEvents-shaped JSON envelope costs four fields and gives a known vocabulary; a one-page AsyncAPI file next to the OpenAPI file documents the stream for the frontend agents. OpenAPI alone describes an SSE endpoint only as `text/event-stream`.
- Main risk: tooling overhead for one event type; keep it to a JSON Schema of the envelope if time is short.

---

## C5. Graph and dependency visualisation

### Entry 10 — Cytoscape.js (+ layout extensions)

- URL: https://github.com/cytoscape/cytoscape.js · https://js.cytoscape.org/
- Licence: MIT — verified. Maturity: about 11.3k stars, 3.35.0, no runtime dependencies (https://registry.npmjs.org/cytoscape/latest); README states monthly feature and weekly patch releases — verified.
- Layouts: built-in breadthfirst, CoSE, grid, circle, concentric; extensions for Dagre, ELK, Klay, fCoSE, Cola — verified (demo list on the docs page). Renderer is canvas — verified; an optional WebGL mode exists — unverified (training knowledge, not seen in the fetched part).
- Fit: one dependency-free file, framework-neutral, works without a build step; handles both the layered record chain (dagre/ELK extension) and the Graphify knowledge graph (fCoSE) with the same component. A few thousand nodes are feasible on canvas — assumption, no figure found on the page.
- Main risk: force layouts above roughly 5k elements get slow; styling is its own stylesheet dialect, not CSS.

### Entry 11 — Sigma.js + graphology

- URL: https://github.com/jacomyal/sigma.js — MIT, about 12.3k stars, 4.0.6, WebGL, built on graphology; README speaks of "hundreds of thousands of nodes and edges", the About line of thousands — verified.
- Fit: the right choice if the knowledge graph grows beyond a few thousand nodes; graphology brings community and layout algorithms (ForceAtlas2).
- Main risk: weak for layered DAGs and rich node content (WebGL nodes are simple shapes); two libraries plus layout packages.

### Entry 12 — xyflow (React Flow, Svelte Flow) with ELK.js or dagre

- xyflow: https://github.com/xyflow/xyflow — MIT, about 39.2k stars; `@xyflow/svelte` 2.0.3 needs Svelte ^5.25; shows an attribution link whose removal is, per the README, "a support expectation, not a legal requirement"; a paid Pro offer exists — verified. Does not compute layouts itself — assumption (page did not say).
- ELK.js: https://github.com/kieler/elkjs — **EPL-2.0** (LICENSE.md; npm says `EPL-2.0 OR GPL-3.0-or-later`), about 2.9k stars, 0.12.2 pre-1.0, layered (Sugiyama) layout only, no rendering, Web Worker support — verified.
- dagre: https://github.com/dagrejs/dagre — MIT, about 5.9k stars, `@dagrejs/dagre` 3.1.4, one dependency (graphlib); README says only the `@dagrejs` package receives updates — verified.
- Fit: best for the HUD chain requirements → tasks → runs → evidence → approvals: nodes are real HTML components (status badge, signature mark), a few hundred nodes at most. dagre is enough for a simple layered chain; ELK is better with ports and groups.
- Main risk: binds the frontend to React or Svelte and a build step; DOM nodes do not scale to thousands (use Cytoscape/Sigma for the knowledge graph); ELK's EPL-2.0 is weak copyleft — acceptable as an unmodified dependency, but must be recorded in the licence list.

### Entry 13 — D3, vis-network, Mermaid, Graphviz (WASM), G6

| Library | URL | Licence | Observed | Marker | Note / risk |
|---|---|---|---|---|---|
| D3 (d3-force, d3-dag) | https://github.com/d3/d3 | ISC | about 114k stars | verified (d3-dag not opened) | Maximum control, most own code; d3-dag is a separate small project — status not checked. |
| vis-network | https://github.com/visjs/vis-network | Apache-2.0 or MIT | about 3.7k stars, canvas, clustering | verified | Simple API, hierarchical layout (training knowledge); maintenance mostly automated. |
| Mermaid | https://github.com/mermaid-js/mermaid | MIT | about 91.3k stars, 12.4.1, 22 runtime dependencies | verified | Text to diagram; good for the public static view and small chains; not interactive, breaks down at a few hundred nodes (assumption). |
| Viz.js (Graphviz WASM) | https://github.com/mdaines/viz-js | MIT | about 4.4k stars, v3 branch | verified (licence of bundled Graphviz not checked) | Best layered layout quality as static SVG; can also be produced at build time for the public view. |
| G6 | https://github.com/antvis/G6 | MIT | about 12.4k stars, v5, canvas/SVG/WebGL | verified | Feature-rich; documentation and community centred elsewhere; heavy. |

Summary (assumption): a few thousand nodes → Sigma.js (WebGL) comfortably, Cytoscape.js (canvas) adequately, vis-network with clustering; DOM/SVG-based tools (xyflow, Mermaid, D3-SVG) are for hundreds. Layered DAG → ELK.js or dagre for layout (inside Cytoscape or xyflow), Graphviz for static output.

---

## C6. Terminal-style UI

### Entry 14 — WebTUI, terminal.css, xterm.js

- WebTUI: https://github.com/webtui/webtui — MIT, about 2.5k stars, `@webtui/css` 0.1.10 (pre-1.0), no runtime dependencies; uses CSS cascade layers and attribute selectors such as `box-="square"` — verified. Usable without a build step by vendoring the CSS — assumption.
- terminal.css: https://github.com/Gioni06/terminal.css — MIT, about 1.5k stars; last activity not visible — verified (licence, stars). Appears little maintained — assumption.
- xterm.js: https://github.com/xtermjs/xterm.js — MIT, about 21.4k stars; a terminal emulator component that needs a backend process to feed it, not a styling kit — verified.
- Fit: the "terminal look" is a styling question: a monospace font, a small set of own CSS custom properties and box-drawing borders — or WebTUI as a ready kit. xterm.js is only needed if a real terminal (log tail of an agent run) is to be embedded, and then it brings a pty/WebSocket attack surface.
- Main risk: WebTUI is 0.1.x and may change; non-standard attributes with a trailing `-` may confuse linters and coding agents; terminal aesthetics often fail contrast and focus-visibility checks.

### Entry 15 — Textual with textual-serve / textual-web

- textual-serve: https://github.com/Textualize/textual-serve — MIT, 411 stars; last commit 1 Nov 2025 ("version bump"), before that April 2025; starts the Textual app in a subprocess per visitor and talks over a WebSocket; `host` defaults to localhost; no authentication described — verified.
- textual-web: https://github.com/Textualize/textual-web — MIT, about 1.5k stars; README says it is in a beta phase; last commit 30 Aug 2024; gives apps public URLs; README warns: "Don't share this with anyone you wouldn't trust to have access to your machine."; terminal serving on macOS and Linux only — verified.
- Fit: attractive on paper (one Python code base for TUI and browser), but a browser-rendered TUI has no real DOM: no graph library, poor accessibility, no static public view.
- Main risk: low maintenance activity on both bridges; no authentication layer; textual-web routes through public URLs — unsuitable for signed project records. Not recommended.

---

## C7. Optional 3D

### Entry 16 — three.js, 3d-force-graph, React Three Fiber

- three.js: https://github.com/mrdoob/three.js — MIT, about 120k stars — verified. 3d-force-graph: https://github.com/vasturiano/3d-force-graph — MIT, about 6.6k stars, built on three.js/WebGL, has a "larger graph (~4k elements)" example — verified. React Three Fiber: not opened — assumption (MIT, React-only).
- Cost/benefit: benefit is a striking demo of the knowledge graph with one small wrapper call; cost is a large extra dependency, weak readability and accessibility, and no gain for the layered record chain.
- Verdict (assumption): leave out of the six-week box; if wanted later, 3d-force-graph can read the same node-link JSON as the 2D view.

---

## C8. Design systems and component kits

### Entry 17 — Pico CSS, Open Props, Tailwind, shadcn/ui + Radix, Carbon, Web Awesome (Shoelace)

| Kit | URL | Licence | Observed | Marker | Note / risk |
|---|---|---|---|---|---|
| Pico CSS | https://github.com/picocss/pico | MIT | about 16.8k stars; **archived 4 Oct 2026, "no longer maintained"**, final release v2.1.1; classless variant | verified | Still usable as a frozen vendored file; no fixes will come. |
| Open Props | https://github.com/argyleink/open-props | not shown in fetched text | about 5.6k stars | verified (stars); licence not verified | Only CSS custom properties (design tokens); no build step; fits a self-made terminal theme. |
| shadcn/ui | https://github.com/shadcn-ui/ui | MIT | about 130k stars; topics name React, Tailwind, Radix UI, Base UI | verified | Components are copied into the repo (reviewable, no runtime package), but pull in React + Tailwind + a headless library. Best-known kit for coding agents (assumption). |
| Web Awesome | https://github.com/shoelace-style/webawesome | MIT | about 1.4k stars; Lit-based web components; a Pro part lives in private repositories | verified | Framework-neutral components; free/Pro boundary not checked. |
| Tailwind, Radix, Carbon | not opened | — | — | assumption | Tailwind needs a build step in current versions; Carbon is large and enterprise-styled; Radix is React-only headless primitives with good accessibility documentation. |

Accessibility notes:
- WCAG 2.2 SC 1.4.1 (Level A): colour must not be the only carrier of meaning (https://www.w3.org/WAI/WCAG22/Understanding/use-of-color.html) — verified. Consequence for traffic lights (assumption): every status gets colour **and** a text label or distinct glyph (e.g. `[OK]`, `[WAIT]`, `[FAIL]`), which also suits the terminal look.
- Further dashboard practice (assumption): at most 3–4 states plus "unknown/stale"; show the age of the data beside the light; never show green when the source could not be read; announce live changes through an `aria-live="polite"` region; keep contrast >= 4.5:1 on dark terminal themes; a graph view needs a table/list alternative for keyboard and screen-reader use.

---

## C9. Public read-only view

### Entry 18 — Static generation from JSON: GitHub Pages, plain generated HTML, Astro, Eleventy, MkDocs Material

| Option | URL | Licence | Observed | Marker | Note / risk |
|---|---|---|---|---|---|
| GitHub Pages (hosting) | https://docs.github.com/en/pages/getting-started-with-github-pages/github-pages-limits | — | site up to 1 GB, soft 100 GB/month, soft 10 builds/hour (not for custom Actions workflows), not for sensitive transactions | verified | Visitor IP addresses are logged by the host (what-is-github-pages page) — verified. That a Pages site is public even from a private repository was **not** found on the two pages read — unverified. |
| Plain generated HTML (own Python script + Jinja2 or string templates) | — | — | — | assumption | Smallest surface: the core already has Python; output is a folder of HTML + one CSS; no Node. Risk: own code for navigation and escaping. |
| Astro | https://github.com/withastro/astro | MIT | about 64.4k stars | verified | Strong, but a full Node toolchain for a handful of pages. |
| Eleventy | https://github.com/11ty/eleventy | MIT | about 20.1k stars; README title is "Build Awesome (Eleventy)", new package `@awesome.me/buildawesome` beside `@11ty/eleventy` | verified | Rename/transition in progress — pin carefully. |
| MkDocs Material | https://github.com/squidfunk/mkdocs-material | MIT | about 27.7k stars; README: "Material for MkDocs reaches end of life on May 5, 2027."; successor named Zensical | verified | Python-based, but end of life is announced — do not start new work on it. |

What must never be published (assumption, derived from the context and from the Graphify docs' note that the graph holds source-derived content):
- private keys, tokens, key file paths, environment and configuration values; anything from the home folder;
- personal data: names, e-mail addresses, signer identities beyond a public key fingerprint that is meant to be public; local absolute paths (they contain user names); host names;
- raw agent transcripts, prompts, tool logs and evidence files (they may quote source, secrets or third-party text);
- the Graphify `graph.json`/`GRAPH_REPORT.md` of non-public code, and content of non-public repositories in general;
- unapproved or draft records, open inbox items, and internal cost figures, unless explicitly released.
Pattern: an **allow-list export** — a dedicated "public projection" JSON Schema with only the released fields, generated by the core, validated, scanned for secret patterns, and only then rendered; never render the internal API responses directly.

---

## Recommended stack

### Primary — "typed JSON API + small compiled SPA"

- **Server:** FastAPI (MIT) on uvicorn bound to 127.0.0.1; Pydantic models generated from the existing JSON Schemas with datamodel-code-generator (dev-time); exported `openapi.json` frozen in the repo; Schemathesis in CI against the live server.
- **Live updates:** FastAPI built-in SSE, one stream per tab, events as small CloudEvents-shaped JSON ("record changed", `id` = chain sequence number), resume by `Last-Event-ID`, REST re-fetch; polling with `ETag` as built-in fallback.
- **Frontend:** Svelte 5 + Vite (MIT), built to static files that the Python server serves; Svelte Flow + dagre (MIT) for the layered record/HUD chain; Cytoscape.js (MIT, zero dependencies) for the Graphify knowledge graph read from `graph.json` through an own adapter; own terminal-style CSS with a few custom properties (WebTUI optional).
- **Mocks:** the project's own example JSON files validated against the schemas, served by a mock mode of the same Python server (no Prism, no MSW).
- **Public view:** a Python export command that writes plain static HTML from an allow-listed public projection; hosted on GitHub Pages.
- **Reasons:** matches the stated way of working (agents build against OpenAPI + JSON Schema + mock data, then switch to live); every part is permissively licensed and maintained as observed today; graph components exist ready-made; SSE is now in the framework itself. (React + React Flow instead of Svelte is equivalent if the coding agents do better with React — assumption.)
- **Cost:** a Node toolchain at build time; mitigate with a committed lock file, few direct dependencies (svelte, vite, @xyflow/svelte, @dagrejs/dagre, cytoscape), and committing or reproducibly building the `dist/` folder.

### Fallback — "no build step, server-rendered"

- **Server:** Starlette or FastAPI + Jinja2 templates, same REST/OpenAPI kept for tests and for the public export.
- **Frontend:** htmx 2 + SSE extension (two vendored files, 0BSD) for overview, inbox and record chain; Cytoscape.js (one vendored file) with the dagre extension for both graphs; Mermaid or Graphviz-generated SVG as a static variant of the chain.
- **Reasons:** no Node, no npm tree, three or four vendored JavaScript files that can be hash-pinned; easiest to keep running for years; reachable in six weeks even if the SPA track slips.
- **Cost:** the "frontend against mock JSON" contract is weaker (HTML fragments instead of JSON); richer HUD interactions need hand-written JavaScript; htmx is between major versions 2 and 4.

### Not recommended now
Textual + textual-serve/textual-web (maintenance, security model, no graph), MkDocs Material (announced end of life), Pico CSS as a living dependency (archived), 3D views, Prism/MSW/Redocly as mandatory tools (surface, telemetry default in Redocly CLI).

---

## Uncertain / not verified

1. **Graphify licence wording** — repo sidebar shows Apache-2.0 and MIT, PyPI shows Apache-2.0; the licence files themselves were not read line by line.
2. **Graphify `graph.json` field list** — no formal schema found; node/edge fields beyond those named in the docs, hyperedges/group metadata, and the confidence-score scale are undocumented on the pages read.
3. **Graphify `graph.html`** — which JavaScript library it embeds and whether it loads anything from a CDN is unknown.
4. **Graphify history** — that `safishamsi/graphify` was transferred to `Graphify-Labs` is inferred from the URL showing the same content; launch date (April 2026) is from a secondary article.
5. **Graphify dependency tree and Windows behaviour** — not inspected; Windows support is stated in a secondary article and implied by README install notes only.
6. **Graphify forks/same-name repositories** listed from search results were not opened.
7. **Latest release dates on GitHub** — not readable through the fetch tool; versions come from PyPI / npm registry. For htmx, Alpine, three.js, D3, G6, viz-js, vis-network, Astro, Eleventy, xterm.js, 3d-force-graph, Web Awesome, shadcn/ui no release date was obtained.
8. **htmx 4** — only the npm dist-tag `next = 4.0.2` was seen; whether it is stable, and whether the SSE extension works with it, is unknown.
9. **Licences read on a registry, not in the repository:** datamodel-code-generator, Schemathesis (PyPI); Svelte, Cytoscape, Sigma, dagre, Mermaid versions (npm; their licences were also seen on the repo pages). **Licence not read at all:** Open Props, CloudEvents spec, Tailwind, Radix, Carbon, Vue, Solid, Lit, React, Vite, SvelteKit, Flask, Quart, Django, React Three Fiber, d3-dag, Graphviz as bundled in viz-js.
10. **Not opened today (statements are training knowledge):** Flask, Quart, Django, React, Vite, Vue, Solid, Lit, SvelteKit, Tailwind, Radix, Carbon, Shoelace (as distinct from Web Awesome), React Three Fiber, d3-dag, graphology, Zensical.
11. **Scale claims** — no primary figure was found for Cytoscape.js node counts; "few thousand nodes on canvas" is an inference. Sigma's figure is its own README claim, not a measurement.
12. **Cytoscape.js WebGL renderer** — not seen in the part of the docs that was read.
13. **xyflow** — whether layout is built in was not stated on the page; Pro terms not read.
14. **AsyncAPI** — whether SSE is a documented protocol/binding was not confirmed.
15. **MSW** — SSE/WebSocket mocking support not confirmed on the repository page.
16. **Litestar SSE**, **sse-starlette Last-Event-ID handling** — not mentioned on the pages read.
17. **GitHub Pages** — the statement that Pages sites are public regardless of repository visibility was not found on the two pages read.
18. **Datastar Pro / Web Awesome Pro** — boundaries between free and paid parts not read.
19. **terminal.css** — last commit date not obtained; "little maintained" is an assumption.
20. **Dates** — PyPI release dates for late 2026 were taken as shown by the pages; they were not cross-checked against a second source.
