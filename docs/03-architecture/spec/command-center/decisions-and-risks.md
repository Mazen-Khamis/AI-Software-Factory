# Command Center Contract: Decisions and Risks

Status: **proposal, not approved.** Draft 1, 3 Dec 2026. Two registers. A decision here is a choice made inside this proposal, with its reason, or a decision the human has to take; none is an accepted decision record. Decisions on technology are in the draft [ADR-0010](../../adr/ADR-0010-command-center-technology.md).

## 1. Decision register

### 1.1 Decisions the human has to take

| No. | Decision | Why it is open | What depends on it |
| --- | --- | --- | --- |
| D-1 | Is the command center part of stage A.1? | The draft of RC-003 on `main` (Draft 3) keeps the graphical command center in stage C (section 5, decision D-6). The task of this work names it as scope of A.1, with a Draft 5 planned. | whether any of this is built before stage C |
| D-2 | Which requirements does the change request of A.1 move or add? | FR-160, FR-161, FR-163, FR-141, IR-024 and QR-021 are approved for stage C. A command center in A.1 moves them forward in part. | the status "Approved" of the fields that name them |
| D-3 | May the form of the command line's JSON change? | Seven of the missing items (core-mapping.md, M-2, M-4, M-5, M-7 to M-10) add fields to reading commands. `schemas/cli/` is tested. | whether the live adapter can serve the fields marked Implemented without own computation |
| D-4 | What becomes of FR-162? | FR-162 (stage C, approved) requires approvals, rejections and answers in the command center; IR-021 an equivalent command for each. The hard limits of this contract exclude an operation that creates approval evidence. The two cannot both hold. | either FR-162 is changed by a change record, or a later version of the contract gets a signing path with its own decision record |
| D-5 | The form of access of the assistant. | The research found the subscription login documented for the provider's own applications and an API key for programs a developer builds; ADR-0007 names subscriptions only. | whether section 9 of the contract is built at all; cost |
| D-6 | Is the session key built before the development agent has its own operating-system user? | Draft of RC-003, D-5 and section 8; research: an agent holding a key serves every process of the same user. | the resource `session`; RC-005, approved on 6 Dec 2026 |
| D-7 | Where do the rules of the traffic light live? | In the core, `factory overview` and the command center show the same; in the server, the core stays unchanged. This draft assumes the core. | M-3 |
| D-8 | May the command center ever start what the recording key may do (`run`, `resume`, `verify`, `merge`)? | Not in this draft. IR-021 would allow it with an equivalent command; the principle "the UI reads" speaks against it. | contract, section 6 |
| D-9 | May a graph of the code made by a third-party tool be shown, and who runs the tool? | The tool is before version 1.0 and picks a provider key from the environment unless told otherwise (research). The contract only reads a file. | the resource `graph` |

### 1.2 Decisions taken in this proposal

| No. | Decision | Reason | Alternative not taken |
| --- | --- | --- | --- |
| P-1 | The envelope of the command line is the envelope of the contract, with `resource` and `derived` added. | One form in two transports; the outcomes and error codes of the core are reused. | a problem-details format of HTTP: a second error model next to the one that exists |
| P-2 | Where a resource is the output of a command, its fields are taken over unchanged, by reading `schemas/cli/` when the contract's schemas are written; a test compares the lists of values. | The contract cannot drift from the command line unnoticed. | references across folders between schema files: harder to validate and to hand to a frontend |
| P-3 | The contract's schemas are self-contained files in this folder, not under `schemas/` at the root. | The root folder holds the record schemas and their tests (task; D-contract-needs.md, N-4). | – |
| P-4 | The status of every field is in the schema (`x-status`, `x-source`), and the mapping table is written from it. | One source; a test fails when a field has no status. | a separate table kept by hand |
| P-5 | A project is identified by the field `project` of its frame. | It exists, has a pattern, and is not a path of one machine. | the repository name: absent for a project without a remote; a generated identifier: nothing to generate from |
| P-6 | Events carry no state; they name what to fetch again. | The records stay the only truth; polling and the stream give the same picture; a mock can replay a file. | events that carry the changed data: two sources for one value |
| P-7 | The command center offers commands as text only. | Hard limits 2 and 3. | operations that call the recording key (D-8) |
| P-8 | Proposals and utterances are state of the command center, not records, and carry `is_approval_evidence: false` as a required constant. | A voice or text command must never be approval evidence; making the field required makes its absence a schema error. | leaving the rule to prose |
| P-9 | The public view is a static export of one resource with a closed schema. | "Shown in public, decided locally"; no public server, no login. | a hosted read-only server: IR-022 and SR-002 to SR-004 of stage C, not needed for a view |
| P-10 | The version is `factory/command-center/0` until approval. | A proposal must not look like a released interface. | starting at 1 |
| P-11 | `factory overview --json` does not exist; the resource `overview` is written as its proposed data, tagged Proposed. | The task says to start from its output; the draft of RC-003 names the command, the core does not have it. | inventing a second form for the server |
| P-12 | Cost is a panel, not a screen, and always carries the label `estimate, not billed`. | Under a subscription the figure is a list-price estimate (research); a number without the label reads like a bill. | – |
| P-13 | Fixtures use invented names (`example-org`, `trusscalc`, `beamcheck`) and folders that name no person. | No personal data in the repository (AGENTS.md, rule 4). | fixtures taken from the records of a real trial |
| P-14 | The test of the contract is a support test (`@pytest.mark.support`). | No approved requirement names the contract yet. | a requirement marker for FR-160: it is stage C and the contract is a proposal |

## 2. Risk register

Likelihood and impact: low, medium, high; the judgement of the author, not measured.

| No. | Risk | Likelihood | Impact | Mitigation in the contract | Left over |
| --- | --- | --- | --- | --- | --- |
| R-1 | The interface is taken for the place where decisions are made, and an "approve" control is added later because it is convenient. | medium | high | hard limits 1 to 4; `x-writes-records` and a test; no intent and no kind of proposal that approves | a later version can change it; that needs the change of the vision the hard limits name |
| R-2 | Screen and terminal show different states of the same project. | medium | high | the live adapter derives nothing; `derived` on every answer; fields taken over unchanged | the rules of the traffic light, if they are implemented twice (D-7) |
| R-3 | A record is shown as signed although its signature was not verified in this derivation. | medium | high | `signature` has the values `not checked` and `invalid`; the blueprint shows the word | M-5 is missing in the core; until then every node says `not checked` |
| R-4 | The local server becomes a way to read project data for other pages or programs of the machine. | low | medium | loopback only; same origin; no token in the server | any program of the same user can call a loopback port; the data is what that user can read anyway |
| R-5 | Text from records or repositories instructs the model of the assistant. | high | medium | no tool that writes; a proposal shows a command and its grounding; prompts are projections | a wrong summary or a proposal that argues for a decision; the human reads before running a command |
| R-6 | Project data reaches the model provider through prompts. | high | medium | only projects whose frame is `open`; identifiers and needed fields, not whole records | what "open" holds is a statement of a human (SR-040) |
| R-7 | The public export publishes something it should not. | low | high | a closed schema with seven fields per project and no free text; only `open` projects | the name of the project and of the repository are public by this design |
| R-8 | The graph tool sends content to a model provider or changes its output format. | medium | medium | the adapter accepts only a graph made without a model (`model_calls: false`), validates against an own schema and refuses otherwise; the command center does not run the tool | who runs the tool and where (D-9); a schema of the adapter written from loose documentation |
| R-9 | A key unlocked for a session is used by another process. | medium | high | the contract only reads the state of a session; it never unlocks, never signs | everything; this is the subject of planned RC-005 and of experiment 1 of the research |
| R-10 | Fields marked Proposed are built into a frontend and then never exist. | high | low | the status is in the schema; the handoff asks for one component per such field | rework |
| R-11 | The contract rests on research that is not reviewed. | high | medium | the report lists every place where a finding is relied on | a correction of a finding has to be carried into the contract by hand |
| R-12 | Polling GitHub from the live adapter for several projects runs into rate limits or makes every screen slow. | medium | low | `partial: platform` is a normal state; local records are served without the platform | the interval is not chosen (contract, section 14) |
| R-13 | The estimate of cost is read as a bill, or `not reported` as zero. | medium | medium | the constant label; `not reported` as a value of its own in every number | – |
| R-14 | The scope grows: a command center, an assistant, voice, a policy and a public view in one stage of six weeks. | high | high | each of them is a separable part: sections 9 and 10 and the resources `session` and `graph` can be left out | the decision D-1 |
| R-15 | A second dependency tree (a web server, perhaps a frontend toolchain) weakens the supply chain of a tool that holds keys. | medium | high | the server holds no key; the draft decision record recommends an optional extra and no build step | the server runs as the same user as the terminal that signs |

## 3. Assumptions

1. One human, one machine, no sign-in. Several users are stage C (SR-002 to SR-004).
2. The local clones are fetched by the human or by a command of the core; the server does not fetch.
3. The human reads a command before running it.
4. RC-003 Draft 5 and RC-005 will be written; nothing here anticipates their content beyond what the task states.
