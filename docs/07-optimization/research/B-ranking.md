# B. Ranking of the Candidates

Status: **research, not reviewed; proposals for the optimization backlog.** 3 Dec 2026. Every URL was checked on 3 Dec 2026. Markers as in [A-landscape.md](A-landscape.md): **verified**, **unverified claim**, **assumption**. A score is the judgement of the researcher and therefore always an assumption; the facts behind it carry their own marker.

## How the scores read

Each criterion from 1 to 5, **5 is always the good end**: fit to stage A.1; maturity; licence (5 = permissive and read in the repository); cost (5 = no money and no paid access); security (5 = low risk); effort (5 = little work to adopt). The sum is out of 30. No weights: the order within two points is not a decision.

| Rank | Candidate | Area | Fit | Mat. | Lic. | Cost | Sec. | Eff. | Sum | Access needed |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | Result of `claude -p` as a cost ledger, with turn and budget limits | D | 5 | 4 | 5 | 5 | 5 | 4 | 28 | subscription or API key |
| 2 | FastAPI with built-in Server-Sent Events | C | 5 | 4 | 5 | 5 | 4 | 4 | 27 | none |
| 3 | Cytoscape.js | C | 5 | 5 | 4 | 5 | 4 | 4 | 27 | none |
| 4 | Static export to GitHub Pages | C | 5 | 5 | 5 | 5 | 3 | 4 | 27 | none |
| 5 | zizmor and pip-audit in CI | F | 4 | 4 | 5 | 5 | 5 | 4 | 27 | none |
| 6 | Agent definitions per run: `--agents <file>` or a pinned plugin | A | 4 | 4 | 5 | 5 | 4 | 4 | 26 | subscription or API key |
| 7 | Lessons file in the repository (napkin style) | E | 4 | 2 | 5 | 5 | 5 | 5 | 26 | none |
| 8 | Signed policy as a data file, after the layout idea of in-toto | F | 5 | 3 | 5 | 5 | 4 | 3 | 25 | none |
| 9 | Browser speech output and microphone, push-to-talk | B | 4 | 4 | 5 | 5 | 4 | 3 | 25 | none |
| 10 | faster-whisper | B | 4 | 4 | 5 | 5 | 4 | 3 | 25 | none |
| 11 | htmx with its SSE extension (no build step) | C | 4 | 4 | 5 | 5 | 4 | 3 | 25 | none |
| 12 | Session key in `ssh-agent`, signatures with namespaces | F | 5 | 5 | 4 | 5 | 2 | 3 | 24 | none |
| 13 | Tool use with a closed tool set for intents | B | 5 | 4 | 3 | 3 | 3 | 4 | 22 | API key (model provider) |
| 14 | Graphify, code only | C, E | 5 | 2 | 3 | 5 | 2 | 4 | 21 | none with `--code-only` |
| 15 | Svelte 5 with Svelte Flow | C | 4 | 4 | 4 | 5 | 2 | 2 | 21 | none |

## The reasons, one line per score

### 1. Result of `claude -p` as a cost ledger, with limits

Sources: https://code.claude.com/docs/en/headless, https://code.claude.com/docs/en/agent-sdk/cost-tracking, https://code.claude.com/docs/en/cli-reference (verified).

- Fit 5: the run record already keeps tokens and an estimate per run; a ledger per change is a projection of it.
- Maturity 4: `--output-format json` with `total_cost_usd` and usage per model is documented; a turn count in the result was not seen (verified, not found).
- Licence 5: nothing to adopt; a feature of the tool in use.
- Cost 5: no additional access.
- Security 5: only numbers are stored.
- Effort 4: `--max-turns` exists in the factory; `--max-budget-usd` is checked against a local estimate and can be overshot (verified).

Limit: under a subscription the figure is an estimate at list price, not a bill (verified, https://code.claude.com/docs/en/costs).

### 2. FastAPI with built-in Server-Sent Events

Sources: https://github.com/fastapi/fastapi, https://fastapi.tiangolo.com/tutorial/server-sent-events/, https://pypi.org/project/fastapi/ (verified).

- Fit 5: Python like the core, produces OpenAPI 3.1 and JSON Schema 2020-12, which the frontend is built against.
- Maturity 4: version 0.165.0 of 18 Nov 2026, widely used, still before 1.0.
- Licence 5: MIT, read in the repository.
- Cost 5: none.
- Security 4: a local server is a new surface; bound to the loopback address and without a writing endpoint it stays small (assumption).
- Effort 4: SSE is in the framework since 0.135.0; resuming after `Last-Event-ID` is the handler's work (verified).

### 3. Cytoscape.js

Sources: https://github.com/cytoscape/cytoscape.js, https://js.cytoscape.org/ (verified).

- Fit 5: one component for the chain of records (layered layout through an extension) and for the graph of Graphify.
- Maturity 5: version 3.35.0, long-established.
- Licence 4: MIT, read on the registry, not in the repository file.
- Cost 5: none.
- Security 4: no runtime dependencies, one file that can be vendored and pinned by hash.
- Effort 4: an adapter from `graph.json` to its elements is needed; its capacity for some thousand nodes is not documented by a figure (not verified).

### 4. Static export to GitHub Pages

Sources: https://docs.github.com/en/pages/getting-started-with-github-pages/github-pages-limits (verified); the design is an assumption.

- Fit 5: "shown in public, decided locally" is exactly a one-way export of a projection.
- Maturity 5: plain HTML and a hosting service that exists.
- Licence 5: own code.
- Cost 5: none within the published limits (1 GB per site).
- Security 3: the risk is what gets published; it needs an allow-list of fields and a check before every export.
- Effort 4: one command that renders the public projection.

### 5. zizmor and pip-audit in CI

Sources: https://github.com/zizmorcore/zizmor, https://github.com/pypa/pip-audit (verified).

- Fit 4: one-command installation and shipped workflows raise the weight of the supply chain; both tools check it.
- Maturity 4: zizmor 1.33.1, pip-audit 2.10.1; the year of the releases was not shown.
- Licence 5: MIT and Apache-2.0, read in the repositories.
- Cost 5: none.
- Security 5: they reduce risk; pip-audit finds known vulnerabilities only, as its page says.
- Effort 4: two jobs; the findings of zizmor need judgement.

### 6. Agent definitions per run

Sources: https://code.claude.com/docs/en/sub-agents, https://code.claude.com/docs/en/plugins-reference, https://code.claude.com/docs/en/cli-reference (verified).

- Fit 4: "defined centrally, used per project, never copied" is met by `--agents` with a file (from version 2.1.281, non-interactive) or a plugin pinned by commit; roles themselves are stage B.
- Maturity 4: documented; the file form is recent.
- Licence 5: a feature of the tool in use.
- Cost 5: none.
- Security 4: definitions of the project folder still load with higher priority than those of a plugin; whether a headless run can ignore them was not read (not verified).
- Effort 4: one argument of the adapter and one hash in the work order.

### 7. Lessons file in the repository

Sources: https://github.com/blader/napkin, https://code.claude.com/docs/en/memory (verified).

- Fit 4: memory lives in the repository and passes review.
- Maturity 2: the named project has four commits and no release; only its rules are taken, not its code.
- Licence 5: MIT, read in the repository; the convention needs no code.
- Cost 5: none.
- Security 5: a text file under review; no store outside the repository.
- Effort 5: one file and one rule in the agent definition.

### 8. Signed policy as a data file

Sources: https://github.com/in-toto/in-toto, https://github.com/in-toto/attestation (verified); the design is an assumption.

- Fit 5: the planned change request needs a policy the core evaluates and a human signs.
- Maturity 3: the idea of a signed layout that names which key may do which step is established; the own implementation would be new.
- Licence 5: Apache-2.0 for in-toto; nothing is taken but the idea.
- Cost 5: none.
- Security 4: a small data file is easier to review than a policy language; it must be signed with a key that is not the session key (assumption).
- Effort 3: schema, evaluation, binding of every approval to the hash of the policy, tests.

Alternative if the rules outgrow data: `cedarpy`, the only engine found that runs inside Python, a community project with about 70 stars (verified, https://github.com/k9securityio/cedar-py).

### 9. Browser speech output and microphone, push-to-talk

Sources: https://developer.mozilla.org/en-US/docs/Web/API/SpeechSynthesis, https://developer.mozilla.org/en-US/docs/Web/API/MediaDevices/getUserMedia (verified).

- Fit 4: reads aloud and records without any service.
- Maturity 4: speech output is widely available; which German voices Windows installs was not checked.
- Licence 5: browser features.
- Cost 5: none.
- Security 4: the microphone works only in a secure context, which a page from `localhost` is; a network voice may send text (assumption).
- Effort 3: recording, transport to the server, and the states of an utterance are own work.

### 10. faster-whisper

Sources: https://github.com/SYSTRAN/faster-whisper (verified).

- Fit 4: one model for English and German, runs on the machine.
- Maturity 4: release 1.2.1, built-in voice activity filter; not a streaming library, so no live partial text.
- Licence 5: MIT for the code, read in the repository; the licence of the model weights was not opened.
- Cost 5: none.
- Security 4: audio stays local; a model download from a hub is a supply-chain step.
- Effort 3: a model file, a worker in the server, and measuring on the real machine (the repository states 13 minutes of audio in 1 min 42 s with the small model on 8 CPU threads).

### 11. htmx with its SSE extension

Sources: https://github.com/bigskysoftware/htmx, https://htmx.org/extensions/sse/ (verified).

- Fit 4: no build step and two files; weaker for a frontend that is built against JSON mocks, because it exchanges HTML.
- Maturity 4: version 2.0.11; a version 4 is tagged as next, its stability unknown.
- Licence 5: 0BSD, read in the repository.
- Cost 5: none.
- Security 4: no dependency tree; files can be vendored.
- Effort 3: the graph views need hand-written JavaScript.

### 12. Session key in `ssh-agent`

Sources: https://man.openbsd.org/ssh-add, https://man.openbsd.org/ssh-keygen, https://github.com/PowerShell/Win32-OpenSSH/issues/1902 (verified; the behaviour on Windows as reported, not tested).

- Fit 5: the documented way to enter a passphrase once and sign several records.
- Maturity 5: OpenSSH.
- Licence 4: the licence file was not read on the day (assumption: BSD style).
- Cost 5: none.
- Security 2: any process of the same user can use the agent while the key is loaded; per-use confirmation exists upstream, its support on Windows was not found.
- Effort 3: lifetime reported as refused by the Windows agent; needs the trial of [E-experiments.md](E-experiments.md), experiment 1.

### 13. Tool use with a closed tool set for intents

Sources: https://platform.claude.com/docs/en/build-with-claude/structured-outputs, https://code.claude.com/docs/en/legal-and-compliance, https://platform.claude.com/docs/en/about-claude/pricing (verified).

- Fit 5: the application runs the tools, so "the assistant only proposes" is a property of the tool list.
- Maturity 4: strict tool use and structured outputs are documented as stable.
- Licence 3: not a licence but terms: the subscription login is not the documented form of access for a self-built program.
- Cost 3: paid per token with an API key; small with a small model and a cached system prompt (assumption).
- Security 3: project data goes into prompts; text from records can carry instructions, so no tool may write.
- Effort 4: a tool list, a prompt builder and a state machine.

### 14. Graphify, code only

Sources: https://github.com/Graphify-Labs/graphify, https://docs.graphify.com/concepts/outputs.md, https://pypi.org/project/graphifyy/ (verified).

- Fit 5: named in the scope; its `graph.json` is what the project view would draw.
- Maturity 2: version 0.9.125, about ten releases in two weeks, fields vary by release, no schema.
- Licence 3: the repository shows Apache-2.0 and an MIT file, the registry Apache-2.0 only; the files were not read line by line.
- Cost 5: none with `--code-only`, which calls no model.
- Security 2: it picks the first provider key it finds in the environment unless told otherwise; look-alike package names exist; a large set of dependencies was not inspected.
- Effort 4: run it outside the core, validate its output against an own schema, pin the version.

### 15. Svelte 5 with Svelte Flow

Sources: https://github.com/sveltejs/svelte, https://github.com/xyflow/xyflow (verified; licence of Svelte read on the registry).

- Fit 4: fits a frontend built by agents against OpenAPI and mock JSON; ready graph components.
- Maturity 4: Svelte 5.60.0, Svelte Flow 2.0.3.
- Licence 4: MIT; not read in the repository file for Svelte.
- Cost 5: none.
- Security 2: a Node toolchain and a dependency tree at build time.
- Effort 2: a second language and build in a Python project of one person.

## What the ranking says

- The first seven need no new form of access and little code. They can be decided without waiting for the planned change requests.
- Numbers 8 and 12 are the two halves of approval by signed policy. Number 12 has the lowest security score of the list and is the reason for experiment 1.
- Numbers 9, 10 and 13 are the speaking assistant; only number 13 costs money and needs a decision on access.
- Number 14 is in the scope by name but is the least mature; it belongs behind an adapter.
- Between 11 and 15 the report of the research on the interface recommends 15 as the primary choice and 11 as the fallback. This ranking puts 11 first because of the supply chain; the decision belongs to the draft decision record of phase 2.
