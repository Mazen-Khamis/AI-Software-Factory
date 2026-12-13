# Command Center: Handoff to the Frontend

Status: **proposal, not approved.** Draft 1, 3 Dec 2026. What an agent that builds the frontend needs to start against the mocks. Building starts only after the human has decided the draft decision record [ADR-0010](../../adr/ADR-0010-command-center-technology.md) and the change request of stage A.1; until then this is preparation.

## 1. What you get

| Thing | Where | Use |
| --- | --- | --- |
| The contract | [contract.md](contract.md) | read sections 1, 3, 7, 8 and 12 first |
| Schemas | [`schemas/*.schema.json`](schemas/) | the shape of every answer; JSON Schema draft 2020-12 |
| Operations | [`openapi.json`](openapi.json) | paths, parameters, which schema answers |
| Fixtures | [`fixtures/*.json`](fixtures/) | the mock data; one file per resource and case |
| Screens | [ux-blueprint.md](ux-blueprint.md) | what each screen shows, per state, with the fixture that shows it |
| The test | `tests/unit/test_command_center_contract.py` | validates every fixture; run it after any change to a fixture |

## 2. The rules you build under

1. **Read only.** The frontend calls `GET` operations, plus `POST /v0/utterances` and `POST /v0/proposals/{proposal}/dismiss`. It never builds another writing call, and it never runs a command.
2. **No approve button.** Where a decision is needed, show the command as text with a copy control. Do not make it a link, a form or a shortcut that executes.
3. **Compute no status.** Show what the resource says. Do not derive a colour, a phase or a count from other fields; if a value is missing from a resource, report it instead of computing it.
4. **Every answer is an envelope.** Read `outcome` first. `done` and `nothing_to_do` carry `data`; every other outcome carries `error` and an empty `data`. Do not rely on the HTTP status alone.
5. **Show `derived`.** Every screen shows the time of derivation, `mock` or `live`, and the words "stale" and "partial" when they apply.
6. **`not reported` is a value.** Show it as text. Never show it as zero, and never add it up.
7. **Ignore what you do not know.** A field, a kind of event or an error code that is not in your version of the schema is not an error.
8. **Status of the data.** Fields marked `Proposed` or `Future` in the schema may change or never exist. Build them from the fixtures; keep each behind one component, so that it can be removed.
9. **Nothing leaves the page.** No font, script, style or image from another origin; no analytics. Everything is served by the local server.
10. **Colour never alone.** A word and a glyph with every colour.

## 3. The mock server

The mock adapter answers every operation of `openapi.json` with a fixture. Until it exists, a static file server over `fixtures/` is enough to start: the mapping is mechanical.

| Operation | Fixture for the normal case | Other cases |
| --- | --- | --- |
| `GET /v0/overview` | `overview.warning.json` | `normal`, `empty`, `partial`, `error` |
| `GET /v0/projects` | `projects.normal.json` | `empty`, `error` |
| `GET /v0/projects/trusscalc` | `project.warning.json` | `empty` (beamcheck), `error` |
| `GET /v0/inbox` | `inbox.normal.json` | `empty`, `warning`, `error` |
| `GET /v0/projects/trusscalc/chains/REQ-0001` | `chain.normal.json` | `empty` (REQ-0002), `warning`, `error` |
| `GET /v0/projects/trusscalc/graph` | `graph.normal.json` | `empty`, `error` |
| `GET /v0/projects/trusscalc/runs/{run}/verification` | `verification.normal.json` | `empty`, `warning`, `error` |
| `GET /v0/activity` | `activity.normal.json` | `empty`, `warning`, `error` |
| `GET /v0/cost` | `cost.normal.json` | `empty`, `warning`, `error` |
| `GET /v0/projects/trusscalc/environment` | `environment.normal.json` | `warning`, `error` |
| `GET /v0/commands` | `commands.normal.json` | `error` |
| `GET /v0/session` | `session.normal.json` | `empty`, `warning`, `error` |
| `GET /v0/projects/{project}/plans` | `plans.normal.json` | `empty`, `warning`, `error` (RC-015, proposed) |
| `GET /v0/proposals` | `proposals.normal.json` | `empty`, `warning`, `error` |
| `POST /v0/utterances` | `utterance.committed.json` | `provisional`, `corrected`, `abandoned`, `error` |
| `GET /v0/public` | `public.normal.json` | `empty`, `error` |
| `GET /v0/digest` | `digest.normal.json` | `empty` |
| `GET /v0/events` | `events.replay.json`, one event per second | `events.empty.json`, `event.reset.json` |

A way to pick a case (for example `?case=error` on the mock server) is a convenience of the mock and not part of the contract; the frontend must not send it in live mode.

The fixtures tell one story: two projects, `trusscalc` and `beamcheck`. In `trusscalc` the first task is merged and the change of the second waits for approval; in `beamcheck` a run ended at its turn limit and its blocker is open. All names, repositories and identifiers are invented.

## 4. Events

Open one stream. For each event, fetch the paths in `data.refetch` again and render; do not patch the screen from the event. On `stream.reset`, fetch everything the open screen uses. If the stream cannot be opened, poll the resources of the open screen at the interval the server names; the screens must look the same either way.

## 5. Order of work

1. A page shell with the derivation line, the error panel and the command chip (blueprint, section 10).
2. Inbox: the smallest screen with real meaning; all four fixtures.
3. Overview with exceptions and the traffic light.
4. Chain with the layered graph and the side panel of a record.
5. Project view without the graph of the code; then the graph.
6. Event stream, replaying `events.replay.json`.
7. Public view as a static page from `public.normal.json`.
8. Cloud panel with text input only; voice after that.

Each step is done when every fixture named for the screen in the blueprint renders its state and no value on the screen is computed by the frontend.

## 6. What to report back

- Any value a screen needs that no resource carries.
- Any place where two resources say different things about the same record.
- Any fixture that does not match the blueprint.

These are changes to the contract and go to the human, not into the frontend.

## 7. What is not yours

The live adapter, the server, the export of the public view, speech recognition and the model behind the assistant. The decisions on framework, transport and tooling are in the draft decision record; do not choose a library before it is decided.
