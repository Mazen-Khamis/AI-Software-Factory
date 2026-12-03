# ADR-0010: Technology of the Command Center: Schema First, a Small Local Server, Events over One Stream

Status: proposed, 3 Dec 2026. Draft of a coding agent for the human's decision; not accepted and not in force. It depends on the change request of stage A.1 (RC-003, of which only Draft 3 exists, not approved), which decides whether a command center is built in that stage at all, and on the [contract](../spec/command-center/contract.md), which is a proposal. It uses research that is not reviewed (`docs/07-optimization/research/`). Follows the [architecture principles](../principles.md).

## Requirements served

If the command center is taken into stage A.1: FR-161 (every representation shows real state), IR-024 (changes without a manual reload), QR-021 (which project needs a decision, in under ten seconds), FR-141 (inbox of all projects), FR-160 and FR-163 in part, SR-001 (no secret in the frontend). All are approved for stage C; none is changed by this record. IR-020 stays: everything remains operable through the command line.

Not served, and in conflict with the contract: FR-162 (approvals in the command center); see [decisions-and-risks.md](../spec/command-center/decisions-and-risks.md), D-4.

## Context

1. The core is a Python package with a command line whose reading commands return JSON under one envelope, with schemas under `schemas/cli/`. Its dependencies are three, and a test pins the list.
2. The contract defines resources, an event stream and an error model as JSON Schemas with fixtures. A frontend is to be built against the fixtures and switched to live data without change.
3. The command center is for one person on one machine. It reads; it never signs. The machine holds the human key.
4. The research (3 Dec 2026, not reviewed) recommends as primary stack a typed JSON interface with a compiled single-page frontend, and as fallback a server-rendered frontend without a build step. Its sources are in `docs/07-optimization/research/sources/C-command-center-ui.md`.

## Alternatives considered

### Where the truth of the interface lives

| Alternative | Why not recommended |
| --- | --- |
| Models in the server's code, from which OpenAPI is generated | A second source next to the schemas of the command line; the contract would follow the framework |
| **JSON Schema files as the source; OpenAPI names them** | recommended |

### Server

| Alternative | Why not recommended |
| --- | --- |
| FastAPI (the research's choice; MIT, built-in Server-Sent Events) | Its strength is generating the interface from models, which a schema-first contract does not use; it adds a model library as a second description of the same data |
| The standard library's HTTP server | No asynchronous streaming without own code; an event stream per client would block |
| A terminal application served to the browser | The research found the serving parts little maintained and without authentication |
| **Starlette with an ASGI server, as an optional extra of the package** | recommended |

### Event transport

| Alternative | Why not recommended |
| --- | --- |
| Polling only | Meets IR-024 only with a short interval; kept as the fallback |
| WebSocket | Two directions are not needed: the frontend sends nothing but requests; no automatic reconnection with a resume point |
| **Server-Sent Events, one stream per client, events that name what to fetch again** | recommended |

### Frontend

| Alternative | Why not recommended |
| --- | --- |
| A compiled single-page application (the research's primary choice: Svelte with a flow component) | Brings a second language toolchain and a dependency tree into a repository whose tool holds keys; recommended only if the views outgrow the choice below |
| Server-rendered HTML with htmx (the research's fallback) | Exchanges HTML, not JSON: the frontend would not be built against the contract's schemas and fixtures |
| **Plain JavaScript modules without a build step, fetching the JSON of the contract; one vendored graph library** | recommended |

## Decision (proposed)

1. **Schema first.** The JSON Schemas under `docs/03-architecture/spec/command-center/schemas/` are the source of the interface. `openapi.json` names them. No code generates them and no model class repeats them. Server answers and fixtures are validated against them with `jsonschema`, which the package already depends on.
2. **Server: Starlette with an ASGI server**, installed as an optional extra of the package (for example `factory[center]`), so that the dependencies of the core and the test that pins them stay as they are. The server listens on the loopback address only, serves the frontend and the operations from one origin, and holds no key and no token.
3. **Two adapters behind one interface.** The mock adapter serves the fixtures. The live adapter starts the command line with `--json` for what a command returns today, and reads records through the functions of the core for the rest; it derives no status of its own. Starting the command line keeps one code path and the guards of the command line; importing the functions is the later optimisation, decided when the latency is measured.
4. **Events: Server-Sent Events**, one stream per client, in the envelope of CloudEvents 1.0, with a growing identifier and resumption by `Last-Event-ID`. The live adapter compares the head of the records branch and the checks of the platform at an interval; polling the resources is the fallback and gives the same picture.
5. **Frontend: plain JavaScript modules, no build step, no package manager.** One graph library, Cytoscape.js, as a single vendored file whose hash is recorded; own style sheet in a terminal-like look. No file is loaded from another origin.
6. **Schema tooling:** `jsonschema` in the unit suite for fixtures and for the answers of both adapters. A property-based test of the running server against `openapi.json` (Schemathesis) is a development dependency to add when the live adapter exists, not before.
7. **Public view:** a command writes static HTML from the resource `public`; where it is hosted is not decided here.
8. **Not decided here:** speech recognition, speech output and the model of the assistant (they need the decision on the form of access first); the tool for the graph of the code and who runs it; any signing path.

## Reasons

- The contract is the product of this stage, more than any screen. Keeping its schemas as plain files that both a Python test and a browser can read makes the mock and the live adapter interchangeable by construction.
- The machine holds the human key. Every package that runs as the same user widens what can go wrong; an optional extra with few dependencies and a frontend without a toolchain keep that small.
- One stream that only says "fetch again" keeps the records the only truth and makes the stream optional.
- Six screens that mostly render lists and one graph do not need a component framework. If they turn out to, the contract does not change: a compiled frontend reads the same JSON.

## Where this deviates from the research

| Point | Research | This record | Why |
| --- | --- | --- | --- |
| Server | FastAPI with its built-in event support | Starlette | schema first; no generated interface needed |
| Frontend | a compiled single-page application first, htmx as fallback | plain modules without a build step; a compiled application as the way out | supply chain; and htmx would leave the JSON contract |
| Models | generated from the schemas with a code generator | none | one source |
| Mock tooling | a mock mode of the own server | the same | – |
| Graph library | one for the chain, another for the graph of the code | one for both | fewer vendored files; revisit if the layered layout is not good enough |

## Tests (when built)

1. Every fixture validates against its schema (exists: `tests/unit/test_command_center_contract.py`).
2. Every answer of the mock adapter and of the live adapter validates against the same schemas.
3. No operation of the server writes under the records branch: the server is started on a copy of a project, every operation is called, and the records branch is unchanged.
4. The server refuses to listen on an address other than loopback.
5. With the stream closed, polling shows the same screens.
6. No request of the frontend goes to another origin.

## Remaining risks

- Plain modules mean hand-written rendering; the effort can exceed that of a framework. Measured after the first two screens.
- Starlette's event streaming with resumption is own code, to be written and tested; the research verified this only for FastAPI.
- A vendored library is updated by hand.
- The whole record rests on findings read on one day through a tool that returns extracted text.

## Accepted by

Open
