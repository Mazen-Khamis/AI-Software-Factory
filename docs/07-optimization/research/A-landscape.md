# A. Landscape

Research, not reviewed; proposals for the optimization backlog. All entries were checked on 3 Dec 2026 by reading public pages; nothing was cloned, installed or run. Status marker: **verified** = read on the primary page (the project's own repository or documentation) on that date; **unverified claim** = stated by a secondary source or a search result; **assumption** = inference of the researcher. The marker of a row applies to its licence and maturity cells unless a cell says otherwise. The detailed notes per area, with every source, are in `sources/`.

## 0. Provider access

| Name | URL | Licence | Maturity (as observed) | Marker | Note for the factory |
|---|---|---|---|---|---|
| Claude Code in GitHub Actions with a subscription token | https://code.claude.com/docs/en/github-actions | n/a (vendor documentation; licence of the Claude Code binary not read) | documented path; token available on Pro, Max, Ultra, Team and Enterprise | verified | Documented path for CI runs in the human's own repository; risk: the token is tied to one person and must not be shared. |
| Claude Code authentication (`claude setup-token`, `CLAUDE_CODE_OAUTH_TOKEN`) | https://code.claude.com/docs/en/authentication | n/a (vendor documentation) | current documentation; one-year token, printed and not stored | verified | An API key in the job environment outranks the token in `-p` mode and bills per token; the token needs yearly renewal. |
| Claude Code legal and compliance page | https://code.claude.com/docs/en/legal-and-compliance | n/a (vendor documentation) | current documentation page | verified; "allowed for a self-built single-user tool" is an assumption | Subscription login is meant for ordinary use of Claude Code; whether a self-built speaking assistant counts is not written anywhere. |
| Help-centre article: Agent SDK with a Claude plan | https://support.claude.com/en/articles/15036540-use-the-claude-agent-sdk-with-your-claude-plan | n/a (vendor help centre) | updates dated 15 Jun 2026 and 7 Oct 2026 | verified (page read as a digest) | Agent SDK and `claude -p` draw on subscription limits; risk: an announced change was paused and may return. |
| Monthly API credits for subscribers | https://platform.claude.com/docs/en/about-claude/api-credits-for-subscribers | n/a (vendor documentation) | since 7 Oct 2026; Max $100, Ultra $200, Team; not Pro | verified | Clean route for a self-built assistant through an API key; does not cover Claude Code GitHub Action runs. |
| Consumer Terms | https://www.anthropic.com/legal/consumer-terms | n/a (legal terms) | version for consumers in the EEA or Switzerland, effective 8 Oct 2025 | verified (digest); applicable regional version not established | Version read forbids sharing credentials and commercial use; automated access only by API key or explicit permission. |

## A. Agent orchestration

| Name | URL | Licence | Maturity (as observed) | Marker | Note for the factory |
|---|---|---|---|---|---|
| Claude Code subagents | https://code.claude.com/docs/en/sub-agents | proprietary product; documentation page | shipping product; docs refer to CLI versions 2.1.2xx to 2.1.3xx | verified; shared checkout and token between subagents is an assumption | Per-role tool allowlists support "agents propose, the core decides"; risk: context isolation is not a security boundary. |
| Central agent definitions (`--agents`, `--plugin-dir`, plugin marketplaces) | https://code.claude.com/docs/en/cli-reference ; https://code.claude.com/docs/en/plugin-marketplaces | proprietary product; documentation pages | `--agents` accepts a JSON file path in non-interactive mode from v2.1.281 | verified; ignoring project-level agent files in a headless run not verified | Role definitions stay in the factory's repository and are passed per run; risk: a project can still add its own `.claude/agents/`. |
| Claude Agent SDK | https://code.claude.com/docs/en/agent-sdk/subagents ; https://github.com/anthropics/claude-agent-sdk-python | not read on the documentation page; MIT in the header of the Python repository | Python SDK v0.2.127, TypeScript SDK v0.3.2xx (pre-1.0); Python repository 8.7k stars, not archived, latest release not shown | verified | Roles defined in Python code in one place with a budget cap per task; risk: pre-1.0 with version-gated behaviour. |
| claude-code-action | https://github.com/anthropics/claude-code-action | MIT (repository header) | about 10.2k stars, not archived; latest release given as v1.0.292 (1 Dec) in one note and as tag `v1` (26 Aug) in another, year not shown | verified; latest release unclear | Alternative to starting `claude -p` by hand; accepts the subscription token; risk: marketplaces follow a branch unless pinned by `ref` or `sha`. |
| LangGraph | https://github.com/langchain-ai/langgraph | MIT | about 45.7k stars, not archived; 1.2.25 (01 Dec, year not shown) | verified | Resumable graph workflows; risk: a second state store beside the signed records in git (assumption), fast release cadence. |
| sandbox-runtime | https://github.com/anthropics/sandbox-runtime | Apache-2.0 | about 7.4k stars, not archived; beta research preview, versions up to 0.0.79 (pre-1.0); Windows marked alpha | verified | Sandbox for shell commands of agent runs; risk: on native Windows Claude Code runs commands unsandboxed, WSL2 is needed. |

## B. Voice and intent

| Name | URL | Licence | Maturity (as observed) | Marker | Note for the factory |
|---|---|---|---|---|---|
| faster-whisper | https://github.com/SYSTRAN/faster-whisper | MIT | about 27.2k stars, no archive notice; 1.2.1 (31 Oct, year not shown) | verified | Final transcript per push-to-talk utterance in the Python server; risk: without an NVIDIA GPU only small models are fast enough (assumption). (none) |
| whisper.cpp | https://github.com/ggml-org/whisper.cpp | MIT (code); licence of the model weights not read | about 55.8k stars, no archive notice; v1.9.6 (23 Nov, year not shown) | verified; German coverage is an assumption | Native binary without a Python GPU stack, Windows supported; risk: streaming is repeated decoding, so partial text changes (assumption). (none) |
| Moonshine | https://github.com/moonshine-ai/moonshine | MIT for code and models, except legacy non-streaming models for languages other than English (non-commercial community licence) | about 11.7k stars, no archive notice; v0.1.6 (6 Nov, year not shown) | verified | Streaming speech-to-text on CPU with German, also in the browser through WASM; risk: young 0.1.x API, licence differs per model file. (none) |
| sherpa-onnx | https://github.com/k2-fsa/sherpa-onnx | Apache-2.0 (code); each model keeps its own licence (assumption) | about 16.4k stars, no archive notice; v2.0.3 (22 Nov, year not shown) | verified | One runtime for speech-to-text, text-to-speech, VAD and keyword spotting on Windows; risk: many models, scattered documentation (assumption). (none) |
| Browser `speechSynthesis` | https://developer.mozilla.org/en-US/docs/Web/API/SpeechSynthesis | none (browser feature) | Baseline, widely available since September 2018 | verified; German voices and network voices are assumptions | Free default speech output without server code; risk: a network voice may send the spoken text off the machine. (none) |
| Piper (piper1-gpl) | https://github.com/OHF-Voice/piper1-gpl | GPL-3.0; each voice has its own licence | about 6.5k stars; v1.8.0 (4 Sep, year not shown); maintainers are being sought; former MIT repository archived 6 Oct 2025 | verified | Optional local German voice, run as a separate process; risks: GPL-3.0, uncertain maintenance, Windows support not stated. (none) |
| Pipecat (with Smart Turn) | https://github.com/pipecat-ai/pipecat | BSD-2-Clause | about 17.6k stars, no archive notice; v1.17.0 (22 Nov, year not shown) | verified | Only once hands-free turn-taking and barge-in are added; risk: fast-moving framework, Windows not mentioned. (none; keys only for chosen services) |
| Claude structured outputs and strict tool use | https://platform.claude.com/docs/en/build-with-claude/structured-outputs | not stated (API feature) | stable on the Claude API | verified; the propose-only mapping is an assumption | Model emits only a proposal object, the application decides; risk: a wrong but schema-valid intent, one round trip per utterance. (API key: Anthropic) |

## C. Command center UI

| Name | URL | Licence | Maturity (as observed) | Marker | Note for the factory |
|---|---|---|---|---|---|
| Graphify (PyPI package `graphifyy`) | https://github.com/Graphify-Labs/graphify | Apache-2.0 and MIT files in the repository; PyPI says Apache-2.0 only; licence files not read | about 156k stars, not archived; 0.9.125 of 2 Dec 2026 (date from PyPI), pre-1.0; about ten releases between 20 Nov and 2 Dec 2026 | verified; legal reading of the licence is an assumption | Read `graph.json` through an own adapter and run `--code-only`; risks: no published schema, key auto-detection, look-alike package names. |
| FastAPI | https://github.com/fastapi/fastapi | MIT | about 105k stars, not archived; 0.165.0 of 18 Nov 2026 (PyPI), pre-1.0 | verified | One process for REST, OpenAPI, built-in SSE and static files; risk: pre-1.0 with frequent releases, so pin versions. |
| Schemathesis | https://pypi.org/project/schemathesis/ | MIT (registry only) | 4.34.4 of 27 Nov 2026 | verified on PyPI (repository not opened) | Tests the live server against the OpenAPI file, a gate for the switch from mock to live data; development-time only. |
| htmx (with SSE extension) | https://github.com/bigskysoftware/htmx | Zero-Clause BSD | about 49.7k stars, not archived; 2.0.11, dist-tag `next` 4.0.2 on npm | verified; status of htmx 4 not read | No-build fallback with two vendored files; risk: consumes HTML, not JSON, and a 2-to-4 major transition is under way. |
| Svelte | https://github.com/sveltejs/svelte | MIT | about 90.2k stars; 5.60.0 (npm) | verified | Compiled frontend built against OpenAPI and mock JSON; risk: a Node toolchain and many transitive npm packages enter the supply chain. |
| Cytoscape.js | https://github.com/cytoscape/cytoscape.js | MIT | about 11.3k stars; 3.35.0, no runtime dependencies | verified; node-count capacity is an assumption | Dependency-free component for the Graphify graph and the layered chain; risk: force layouts get slow above roughly 5k elements. |
| xyflow (Svelte Flow, React Flow) | https://github.com/xyflow/xyflow | MIT | about 39.2k stars; `@xyflow/svelte` 2.0.3; paid Pro offer exists | verified; "no built-in layout" is an assumption | HTML-component nodes for the chain from requirements to approvals; risk: binds to React or Svelte and a build step. |
| dagre | https://github.com/dagrejs/dagre | MIT | about 5.9k stars; `@dagrejs/dagre` 3.1.4 | verified | Layered layout for a simple record chain; only the `@dagrejs` package receives updates. |
| GitHub Pages | https://docs.github.com/en/pages/getting-started-with-github-pages/github-pages-limits | n/a (hosting service) | site up to 1 GB, soft limit 100 GB per month | verified; public visibility of a site from a private repository unverified | Hosting for a static public view from an allow-listed export; risk: internal records, graph data or local paths must never be published. |

## D. Cost and model use

| Name | URL | Licence | Maturity (as observed) | Marker | Note for the factory |
|---|---|---|---|---|---|
| Claude Code headless JSON output (cost fields) | https://code.claude.com/docs/en/headless ; https://code.claude.com/docs/en/agent-sdk/cost-tracking | n/a (vendor documentation; licence of the Claude Code binary not read) | current docs, version notes up to v2.1.3xx | verified; shadow-price reading is an assumption | Cheapest source of cost per change; the figures are client-side estimates, not a bill. (subscription or API key: Anthropic) |
| Budget and turn limits (`--max-turns`, `--max-budget-usd`) | https://code.claude.com/docs/en/cli-reference | n/a (vendor documentation) | documented flags, print mode only | verified; identical enforcement under a subscription is an assumption | Guard rails for unattended runs; risk: spend can pass the cap, so leave headroom. (subscription or API key: Anthropic) |
| Claude Code OpenTelemetry export | https://code.claude.com/docs/en/monitoring-usage | n/a (vendor documentation) | documented; tracing part is beta | verified | Cost and token metrics per session for a local dashboard; a collector must run and cost metrics are approximations. (none beyond the Claude Code login in use) |
| ccusage | https://github.com/ryoppippi/ccusage | MIT (repository header) | 19.7k stars, 3,424 commits, not archived; v20.1.2 (25 Nov, year not shown) | verified; data source read and "no key needed" are assumptions | After-the-fact view of local usage including 5-hour blocks; of little use for ephemeral CI runners. (none) |
| Console spend limits and workspaces | https://platform.claude.com/docs/en/api/rate-limits | n/a (vendor documentation) | tier caps per calendar month: Start $500, Build $1,000, Scale $200,000 | verified | The only hard money cap; one workspace per purpose gives separate caps and reports. (API key: Anthropic) |

## E. Memory and knowledge

| Name | URL | Licence | Maturity (as observed) | Marker | Note for the factory |
|---|---|---|---|---|---|
| napkin | https://github.com/blader/napkin | MIT | about 746 stars; no releases; 4 commits, last 21 Feb 2026; no archive banner | verified | Curated lessons file per repository, usable as a convention; risk: the agent deletes entries itself unless changes go through pull requests (assumption). |
| Claude Code memory (CLAUDE.md, rules, auto memory) and AGENTS.md | https://code.claude.com/docs/en/memory ; https://agents.md/ | Claude Code: proprietary, licence not read (assumption); AGENTS.md: a format, licence of its repository not read | AGENTS.md read directly from Claude Code v2.1.277; its site states use by over 60k open-source projects | verified | Versioned, reviewable main memory; risk: auto memory is machine-local and accumulates knowledge outside the repository. |
| OpenSpec | https://github.com/Fission-AI/OpenSpec | MIT | about 76k stars; no archive banner; latest release not read | verified | Change folders archived into living specs map to work packages with human approval; risk: overlap with the factory's own records (assumption). |
| claude-mem | https://github.com/thedotmack/claude-mem | Apache-2.0 (LICENSE file and README), open-core split; an earlier licence change is an assumption | about 121k stars, no archive banner; v17.2.0 (02 Dec, year assumed) | verified | Counter-example: a database in the home folder fed by hooks contradicts memory in the repository; privacy and cross-project leakage risk. |
| code-review-graph | https://github.com/tirth8205/code-review-graph | MIT | about 33k stars; v2.4.0 (11 Nov; changelog dated 2026-11-10) | verified | Rebuildable code-graph cache in a gitignored SQLite file, acceptable only as a cache; risk: hooks and daemons add moving parts. |

## F. Verification and trust

| Name | URL | Licence | Maturity (as observed) | Marker | Note for the factory |
|---|---|---|---|---|---|
| OpenSSH `ssh-add -t` with `ssh-keygen -Y sign` | https://man.openbsd.org/ssh-add ; https://man.openbsd.org/ssh-keygen | BSD-style (assumption; licence file not read) | long-established; manual pages dated 16 Sep 2026 and 30 Oct 2026 | verified; licence is an assumption | Unlock once with a lifetime, then sign each record under separate namespaces; risk: any process of the user can request signatures. |
| Windows OpenSSH agent (Win32-OpenSSH) | https://learn.microsoft.com/en-us/windows-server/administration/openssh/openssh_keymanagement ; https://github.com/PowerShell/Win32-OpenSSH/issues/1902 | not read | ships with Windows as an optional service, disabled by default; restriction request open since 4 Mar 2022 | verified as reported in the issue tracker; behaviour not tested; key persistence across reboot is an assumption | Main obstacle: `ssh-add -t` is reported as refused and keys persist, so a signing session may never end. |
| in-toto | https://github.com/in-toto/in-toto | Apache-2.0 | about 1.1k stars; v3.1.0, titled "v3.1.0-rc" (04 May, year not shown) | verified | A signed layout is a model for approval by signed policy; risk: own key and metadata formats, mapping existing records may be costly. |
| cedarpy | https://github.com/k9securityio/cedar-py | Apache-2.0 | about 70 stars; v4.12.2 wrapping Cedar v4.12.0; not officially supported by the Cedar team | verified; platform coverage of wheels not verified | Only policy engine found that runs in-process in Python; risk: a small community binding. |
| GitHub artifact attestations and `gh attestation verify` | https://docs.github.com/en/actions/concepts/security/artifact-attestations ; https://cli.github.com/manual/gh_attestation_verify | not stated (GitHub feature) | attestations alone give SLSA v1.0 Build Level 2 | verified; availability by plan for private repositories not verified | Gate should pin `--signer-workflow` and `--source-digest`; risk: checking only owner or repository accepts an attestation from any workflow. |
| uv (`uv tool install`, `uvx`) | https://github.com/astral-sh/uv | Apache-2.0 or MIT | about 92.9k stars, not archived; latest version not read | verified | Isolated one-command installation pinned by version; risk: hash verification for `uv tool install` was not confirmed. |

## G. Management by exception

| Name | URL | Licence | Maturity (as observed) | Marker | Note for the factory |
|---|---|---|---|---|---|
| Claude Code agent view | https://code.claude.com/docs/en/agent-view | product feature | research preview | verified (first 100,000 characters read) | Nearest prior art, groups sessions by needs input and ready for review; risk: may make a custom session list redundant, format can change. |
| claudectl | https://github.com/mercurialsolo/claudectl | MIT | about 205 stars, 510 commits, 102 open issues | verified | Terminal dashboard with cost, stall detection and a budget kill switch; reference for hook-driven data; state lives in the home folder. |
| Mission Control | https://github.com/builderz-labs/mission-control | MIT | about 6.5k stars; its README calls it alpha software | verified | Web dashboard with task board, approval stages and cost views; prior art for the command center; risk: alpha status. |
| Vibe Kanban | https://github.com/BloopAI/vibe-kanban | Apache-2.0 | about 29k stars; README opens with a notice that the project is sunsetting | verified | Reference for diff review with comments sent back to the agent; risk: sunsetting, so not a dependency. |
| GitHub notifications (inbox model) | https://docs.github.com/en/subscriptions-and-notifications/concepts/about-notifications | n/a (service documentation) | documented GitHub feature | verified | Model for one inbox where each item carries a reason and few actions; risk: without snooze and expiry it becomes a second backlog (assumption). |

## Counts

| Area | Rows |
|---|---|
| 0. Provider access | 6 |
| A. Agent orchestration | 6 |
| B. Voice and intent | 8 |
| C. Command center UI | 9 |
| D. Cost and model use | 5 |
| E. Memory and knowledge | 5 |
| F. Verification and trust | 6 |
| G. Management by exception | 5 |
| Total | 50 |
