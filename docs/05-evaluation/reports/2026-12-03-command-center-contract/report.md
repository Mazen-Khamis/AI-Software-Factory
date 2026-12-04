# Command Center Contract: Report

3 Dec 2026, written by the coding agent (Claude Code). Branch `design/command-center-contract`, made from `research/technology-scouting` (not from `main`, because the research is not reviewed), one commit on top of it. Not pushed. **Proposal, not approved.** The contract becomes normative only when the human approves it with the change request of stage A.1. This text is also meant as the description of the pull request.

## 0. What the human should read first

1. **The contract contradicts one approved requirement.** FR-162 (stage C) requires that approvals, rejections and answers can be given in the command center. The task sets as a hard limit that no endpoint may create approval evidence, and the contract follows the task. One of the two has to change; [decisions-and-risks.md](../../../03-architecture/spec/command-center/decisions-and-risks.md), D-4.
2. **`factory overview --json` does not exist.** The task says to start with its output. The command is named in the draft of RC-003 and is not built. I wrote the resource `overview` as its proposed data and tagged it Proposed.
3. **Half of the fields are data the core has today** (205 of 411), but no operation exists, and seven small additions to reading commands are needed before a live adapter can serve those fields without computing anything itself ([core-mapping.md](../../../03-architecture/spec/command-center/core-mapping.md), section 2). Each changes the JSON form of a command and needs the change request.
4. **Whether a command center belongs to stage A.1 is not decided.** Draft 3 of RC-003 on `main` keeps it in stage C. Nine decisions for the human are listed in the register (D-1 to D-9).
5. **Nothing was built:** no server, no adapter, no frontend. The only code is one test that validates the fixtures.

## 1. What was delivered

In `docs/03-architecture/spec/command-center/`:

| File | Content |
| --- | --- |
| [contract.md](../../../03-architecture/spec/command-center/contract.md) | hard limits, classification, envelope, 16 resources, commands, event stream, error model, versioning, mock and live adapters, the proposed extension for text and voice, the public projection |
| [ux-blueprint.md](../../../03-architecture/spec/command-center/ux-blueprint.md) | six screens with their resources, events, and every state with the fixture that shows it; management by exception |
| [core-mapping.md](../../../03-architecture/spec/command-center/core-mapping.md) | 19 operations, 13 kinds of event and 411 fields against the core; 17 missing items |
| [frontend-handoff.md](../../../03-architecture/spec/command-center/frontend-handoff.md) | rules, mock mapping, order of work for a frontend agent |
| [decisions-and-risks.md](../../../03-architecture/spec/command-center/decisions-and-risks.md) | 9 decisions for the human, 14 decisions taken in the proposal, 15 risks |
| `schemas/` | 18 JSON Schemas: the envelope, one per resource, one for an event |
| `openapi.json` | OpenAPI 3.1 for the local server |
| `fixtures/` | 60 files: for each resource a normal case and an error, and empty and warning cases where they exist |

Outside that folder:

- `docs/03-architecture/adr/ADR-0010-command-center-technology.md`, status "proposed", "Accepted by: Open". Not accepted by me.
- `tests/unit/test_command_center_contract.py`, 8 tests (67 with the parameters): every fixture against its schema; one status per field, operation and event; no operation writes a record and nothing is approval evidence; the values taken from the command line are the same lists; the public projection is closed; no fixture holds anything with the form of a secret.
- One row in `docs/ai-use-log.md` (row 62).

No file under `docs/07-optimization/research/` changed in this branch. No schema was put under `schemas/` at the root. No other code changed.

## 2. How the classification came out

| | Implemented | Approved | Proposed | Future |
| --- | --- | --- | --- | --- |
| Fields (411) | 205 | 3 | 191 | 12 |
| Operations (19) | 7 | 1 | 10 | 1 |
| Kinds of event (13) | 0 | 0 | 12 | 1 |

- "Implemented" means the data exists in the core; it names the command, file or schema in `x-source`.
- Only four elements are "Approved": the inbox across projects (FR-141), the budget (FR-144) and the human time (FR-145), and the operation of the first. The other approved requirements of the command center (FR-160, FR-161, FR-163, IR-024, QR-021) describe whole views and qualities; I named them in the sources of the Proposed containers and did not tag every field under them as Approved, because no requirement names those fields.
- Everything that depends on RC-003 Draft 5 or RC-005 is Proposed: the overview, the traffic light, the session, the event stream, proposals, utterances, the public projection, the graph.

## 3. Where the contract relies on a research finding

The research is not reviewed. If a finding is corrected, these are the places to follow up. Files are under `docs/07-optimization/research/`.

| No. | Finding | In file | What depends on it |
| --- | --- | --- | --- |
| F-1 | The subscription login is documented for the provider's own applications; a self-built program should use an API key | `sources/0-D-provider-terms-and-cost.md`, 0.3; executive summary, finding 1 | contract, section 9, last point (the assistant's use is recorded apart; access is left to the human); decision D-5; ADR-0010, point 8 |
| F-2 | The cost figure of the coding agent is an estimate at list price, not a bill | `sources/0-D-provider-terms-and-cost.md`, D.2 | `cost.label` with the constant `estimate, not billed`; decision P-12; blueprint, sections 3 and 4 |
| F-3 | A key in an agent serves every process of the same user; the time limit is reported not to work on Windows | `sources/A-F-orchestration-and-trust.md`, F1 and F2 | the resource `session` is read-only and Proposed; risk R-9; decision D-6 |
| F-4 | A signed policy can be a data file that names what a key may do, after the layout idea of in-toto | `sources/A-F-orchestration-and-trust.md`, F9; B-ranking, no. 8 | the fields of `session.policy` (`hash`, `signed_by`, `allows`, `always_passphrase`) |
| F-5 | Agent definitions can be handed to a run from a file, so their hash can be recorded | `sources/A-F-orchestration-and-trust.md`, A2 | `activity.runs[].definitions` |
| F-6 | The output of Graphify is a node-link JSON with relation and one of three provenance tags; no schema is published; it calls no model with `--code-only`; it is before version 1.0 | `sources/C-command-center-ui.md`, entry 1 | the whole resource `graph` (fields `nodes`, `links`, `provenance`, `origin.options`, `origin.model_calls`); risk R-8; decision D-9; blueprint, section 4 |
| F-7 | Server-Sent Events reconnect by themselves and resume with `Last-Event-ID`; a browser allows few such connections per origin without HTTP/2 | `sources/C-command-center-ui.md`, entry 8 | contract, section 7 (one stream per client, growing identifier, `stream.reset`); ADR-0010, point 4 |
| F-8 | CloudEvents 1.0 is an established envelope for events | `sources/C-command-center-ui.md`, entry 9 | the fields of `schemas/event.schema.json` (`specversion`, `id`, `source`, `type`, `time`, `subject`, `data`) |
| F-9 | Starlette, FastAPI, Cytoscape.js and the frontend options: licences, versions and maturity as read | `sources/C-command-center-ui.md`, entries 2 to 12; B-ranking, nos. 2, 3, 11, 15 | ADR-0010 only; the contract names no framework |
| F-10 | A colour without a word fails an accessibility criterion; a traffic light that is set by hand hides problems | `sources/C-command-center-ui.md`, entry 17; `sources/E-G-memory-and-exceptions.md`, G1 | `light.rule`, `light.records`; blueprint, principles 2 and 5 and section 8 |
| F-11 | Modified z-score with median and a threshold of 3.5 for small data | `sources/E-G-memory-and-exceptions.md`, G4 | the rule `anomaly` (Future); blueprint, section 8 |
| F-12 | Inbox models of other tools show a reason per item and keep triage apart from the backlog | `sources/E-G-memory-and-exceptions.md`, G5 | blueprint, section 5 (no snoozing in this draft); `inbox.items[].decision_by` |
| F-13 | A published model of incremental dialogue has add, revoke and commit, with links to what a unit is grounded in | `sources/B-voice-and-intent.md`, B16 | the four states of `utterance`, `utterance.supersedes`, `proposals[].utterance`; contract, section 9 |
| F-14 | The provider's API takes no audio; tool use with a closed list keeps a model to what the application runs | `sources/B-voice-and-intent.md`, B11 and B16 | the closed lists `utterance.intent.name` and `proposals[].kind`; the contract carries text of an utterance only, no audio |
| F-15 | The transcript and the data in a prompt reach the model provider even with local audio | `sources/B-voice-and-intent.md`, section 9 | contract, section 9 (prompts are projections; only `open` projects); risk R-6 |
| F-16 | A static site on a hosting service fits a one-way public view | `sources/C-command-center-ui.md`, entry 18 | contract, section 10; decision P-9 |

Not relying on research: the envelope, the resources `inbox`, `chain`, `verification`, `activity`, `environment`, `commands`, the rows of `cost`, and the hard limits. They come from the core and from the task.

## 4. Where I deviated from the research

- **Server and frontend** in ADR-0010: Starlette and plain modules without a build step, where the research names FastAPI and a compiled application. Reasons and a table are in the record. The contract is the same for either.
- **The command center as a web application.** The notes on management by exception recommend starting with a generated file. The task asks for a contract for a frontend; the digest keeps the other idea as Future.
- **One graph library for both graphs** instead of two.

## 5. Decisions I made

The human was not there to answer. The 14 decisions of the proposal are in the register (P-1 to P-14). About the work itself:

1. **The schemas, the OpenAPI file, the fixtures and the three tables of the mapping were written by a script** from one definition, which reads the schemas of the command line and of the records. The script is not in the repository; the files are the delivery. Whoever changes a schema by hand has to change the mapping table too, or write the script again. This is the weak point of the delivery and the reason the test checks the classification in the schemas themselves.
2. **The status of an element is in the schema** as `x-status` and `x-source`, annotation keywords a validator ignores.
3. **The contract's version is 0.**
4. **ADR-0010 is the next free number.** I wrote "Status: proposed" and "Accepted by: Open" and filled in nothing else of an acceptance.
5. **The test is a support test**, because no approved requirement names the contract.
6. **Fixtures are invented**, one story across all files, with no name of a person or of a real repository.
7. **Row 62 of the AI use log**; rows 61 and 62 both come with this branch, because it starts from the research branch.
8. **No row in the README of the repository or of the specification** for the new folder: the task allows no other changed file besides the ones named.

## 6. What is uncertain

- Whether the fields marked Implemented can all be served as the mapping says: I read the schemas and the functions, I did not run a command against a project.
- The schema of `graph` is written from documentation that the research calls loose; no real output was seen.
- Whether one stream of events from an interval comparison is fast enough for IR-024 ("within the documented update interval"); no interval is chosen.
- The rules of the traffic light are a first proposal; their order when several fire is a choice, not a finding.
- The fields of `session` anticipate a change request that is not written.
- Everything in section 3.

## 7. Checks

- **Whole unit suite**, in a container of my own built from `.devcontainer/Dockerfile` and removed afterwards, on the tree of this branch: **1266 passed, 15 skipped, 42 deselected** (the integration tests), 10 min 6 s. That is the 1199 tests of `main` and the 67 of the new test. The 15 skipped tests exist on Windows only or need a recorded bundle that does not exist yet. This report was written while the suite ran; no test reads it.
- **Every fixture validates against its schema with `jsonschema`** in that container: the 60 parametrised cases of `tests/unit/test_command_center_contract.py`, part of the suite above.
- **actionlint 1.7.12** on `.github/workflows/tests.yml` and the three shipped workflows: exit code 0, no finding.
- **`tools/check_protected_files.py origin/main HEAD`** (`origin/main` at `0380ff0`): `protected-files: no finding.`, exit code 0. The new decision record adds no line "Status: accepted" and only the line "Open" under "Accepted by".
- `tools/make_gate_script.py --check`: `ok`. `tools/check_packages.py`: `ok`.
- `git diff --name-only research/technology-scouting` names only files under `docs/03-architecture/spec/command-center/`, the new decision record, the new test and `docs/ai-use-log.md`; none under `docs/07-optimization/research/`, `src/`, `schemas/`, `tools/` or `.github/`.
- Every relative link of the new documents resolves (by a script).
- Not done: no integration test, no call of GitHub, no run of `factory` against a project, no push. No server, adapter or frontend exists, so no answer of a running system was validated.

🤖 Generated with [Claude Code](https://claude.com/claude-code)
