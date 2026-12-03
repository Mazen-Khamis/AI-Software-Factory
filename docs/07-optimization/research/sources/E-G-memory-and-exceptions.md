# Technology scouting: Area E (memory and knowledge) and Area G (management by exception)

> Working notes of the technology scouting of 3 Dec 2026. **Research, not reviewed; proposals for the optimization backlog.** Written by a research agent from public pages; nothing was cloned, installed or run. The pages were read through a tool that extracts text, so wording was not always seen character by character. Kept as the source of [../A-landscape.md](../A-landscape.md) and [../B-ranking.md](../B-ranking.md).

Date checked for every URL below: **3 Dec 2026**. Method: public web pages only, read through a fetch tool that converts the page to text and answers questions on it; nothing was cloned, installed or run.

Markers (exactly one per claim):
- **[verified]** read today on the primary page (the project's own repository or documentation).
- **[unverified claim]** secondary source or search snippet.
- **[assumption]** my inference.

General limits of this check (apply to all entries):
- Star counts are as rendered on the repository page today, rounded.
- GitHub repository pages did not render the release panel in the fetched text. Release tags were therefore read from `/releases/latest` for a few key projects only; those pages show day and month without a year, so "2026" is an **[assumption]** there. For all other projects the latest release is "not read".
- "Not archived" means: no archive banner was present in the fetched page **[verified as absence of banner]**; it is not a positive statement by the owner.

---

## AREA E — MEMORY AND KNOWLEDGE

### E1. napkin (repo-based lessons file for coding agents)
- URL: https://github.com/blader/napkin and https://github.com/blader/napkin/blob/main/SKILL.md
- Licence: MIT (sidebar and LICENSE file) **[verified]**
- Maturity: about 746 stars, 62 forks; no releases; 4 commits, first 7 Feb 2026, last 21 Feb 2026 ("v6 curated runbook model"); no archive banner **[verified]**
- How it works **[verified]** (SKILL.md): one file per repository at `.claude/napkin.md`; the agent reads it first in every session and creates it from a template if missing; it writes during work whenever it learns something reusable; entries carry a date, a short rule title and a "Do instead" line; on every read the agent re-prioritises, merges duplicates and removes stale notes; categories are priority-sorted with a cap of 10 items per category; one-off timeline notes and postmortems without an action are excluded.
- Git: the README leaves it open, the file can be gitignored (personal) or committed (shared) **[verified]**
- Fit: matches "memory lives in the repo" exactly; it is a convention (one Markdown skill file), not software, so it can be re-implemented centrally as an agent definition and used per project. The cap and the curation rule keep the file reviewable.
- Main risk: the agent rewrites and deletes entries on its own on every read, so a lesson can disappear without a human decision unless changes go through a pull request **[assumption]**; tiny project with no activity since Feb 2026 **[verified]**; a different, unrelated "napkin" (whiteboard skill) exists under another owner **[unverified claim]** (search snippet).

### E2. AGENTS.md standard and Claude Code memory (CLAUDE.md hierarchy, rules, auto memory)
- URLs: https://agents.md/ ; https://code.claude.com/docs/en/memory
- Licence: AGENTS.md is a format; the site states no software licence, shows a copyright line of an LF Projects series, and links the repository https://github.com/agentsmd/agents.md (licence there not read) **[verified]**. Claude Code is a proprietary product (licence not read) **[assumption]**.
- Maturity: agents.md says it is stewarded by the Agentic AI Foundation under the Linux Foundation and used by over 60k open-source projects; nearest file in the directory tree takes precedence **[verified]**
- Claude Code facts **[verified]** (memory page):
  - Project instructions: `./CLAUDE.md` or `./.claude/CLAUDE.md`; local, gitignored: `./CLAUDE.local.md`; user: `~/.claude/CLAUDE.md`; organisation: managed policy file; modular rules in `.claude/rules/*.md` (optionally path-scoped) and `~/.claude/rules/`.
  - Files from the directory tree are concatenated, ordered from filesystem root down to the working directory; they do not override each other.
  - AGENTS.md is read directly as project instructions from Claude Code v2.1.277, by default only when no `CLAUDE.md`, `.claude/CLAUDE.md` or `CLAUDE.local.md` exists in the working directory or above; otherwise it must be imported from CLAUDE.md.
  - Recommended size: under 200 lines per CLAUDE.md.
  - Auto memory: notes written by the agent itself, stored at `~/.claude/projects/<project>/memory/` (one directory per git repository, shared by its worktrees); the first 200 lines or 25 KB of `MEMORY.md` load at session start; the docs call it machine-local and not shared across machines or cloud environments; switch off with `autoMemoryEnabled: false` or `CLAUDE_CODE_DISABLE_AUTO_MEMORY=1`; location can be changed with `autoMemoryDirectory`.
- Fit: CLAUDE.md/AGENTS.md/rules are the native, versioned, reviewable channel and should be the main memory. Auto memory is the opposite of the principle (home folder, one machine, absent in CI).
- Main risk: auto memory silently accumulates knowledge outside the repo, so two machines or a CI runner behave differently; decide explicitly whether to disable it or to redirect it. Whether `autoMemoryDirectory` may safely point into the repository was not tested **[assumption]**.

### E3. Memory tool of the Claude API
- URL: https://platform.claude.com/docs/en/agents-and-tools/tool-use/memory-tool
- Licence: API feature (commercial terms); status "stable" on the page **[verified]**
- Facts **[verified]**: tool type `memory_20250818`; the tool is client-side, the application executes the file commands (`view`, `create`, `str_replace`, `insert`, `delete`, `rename`) under a `/memories` prefix that the handler maps to storage it controls; the Python and TypeScript SDKs ship a local-filesystem implementation; the page demands path-traversal checks by the implementer and describes a multi-session software pattern (progress log, feature checklist, update at end of session).
- Fit: because storage is the caller's, the `/memories` prefix can be mapped to a folder inside the repository, which keeps the principle. Only relevant if the factory calls the API itself; Claude Code does not need it **[assumption]**.
- Main risk: the agent may delete or overwrite files; security of the handler is the implementer's job **[verified]**.

### E4. Cline "memory bank"
- URL: https://docs.cline.bot/prompting/cline-memory-bank
- Licence: a documented convention; licence of Cline itself not read.
- Facts **[verified]**: not a built-in feature but custom instructions placed in a rules file; a `memory-bank/` folder in the project with six core Markdown files (`projectbrief.md`, `productContext.md`, `activeContext.md`, `systemPatterns.md`, `techContext.md`, `progress.md`); the instructions require reading all files at the start of every task and updating after significant changes.
- Fit: same idea as E1 with a fixed structure; the split into stable files (brief, patterns) and volatile files (active context, progress) is a useful template.
- Main risk: reading all files on every task costs context; `activeContext.md` changes every session and produces noisy diffs and merge conflicts between parallel branches **[assumption]**.

### E5. Architecture decision records (ADR) as memory
- URL: https://adr.github.io/
- Licence: n/a (practice). Maturity: long-established practice; the page credits a 2011 blog post with popularising it **[verified]**
- Facts **[verified]**: an ADR captures a single decision and its rationale, trade-offs and consequences; the collection is the decision log. The page read today does not prescribe a storage path; that ADRs live in the repository (for example a `docs/decisions` folder) and the MADR template details are **[assumption]** from general knowledge.
- Fit: already the factory's model (signed records in git, accepted only by a human). ADRs are the "why" memory; lessons files (E1) are the "how not to" memory; keep them separate.
- Main risk: agents treating a proposed record as accepted; needs a status field that only a human sets (already a rule in the project) **[assumption]**.

### E6. Spec-driven kits (knowledge stored as specs in the repo)
- GitHub Spec Kit — https://github.com/github/spec-kit — MIT; about 154k stars; latest release v1.4.7 shown as "02 Dec" **[verified]** (year **[assumption]**). The README read today names commands (`/speckit-constitution`, `-specify`, `-plan`, `-tasks`, `-implement`) and output folders `.specify/bugs/<slug>/` and `.specify/assessments/<slug>/` **[verified]**; the older paths `.specify/memory/constitution.md` and `specs/<feature>/spec.md` were not confirmed today **[assumption]**.
- OpenSpec — https://github.com/Fission-AI/OpenSpec — MIT; about 76k stars; no archive banner **[verified]**. Writes `openspec/changes/<name>/` (proposal, specs, design, tasks), moves finished changes to `openspec/changes/archive/`, and keeps the live specs in `openspec/specs/`; a beta "stores" feature moves the structure to a separate shared repository **[verified]**.
- BMAD Method — https://github.com/bmad-code-org/BMAD-METHOD — MIT, name is a trademark; about 56k stars; v7 current, v6.12 frozen legacy **[verified]**. Project-side `_bmad/` and an output folder are created in the user's project **[verified]**; exact artefact list (PRD, architecture, stories) not confirmed today **[assumption]**.
- Fit: OpenSpec's "change folder, then archive into the living spec" is the closest to a reviewable knowledge base and maps well to work packages with human approval. Spec Kit and BMAD bring a whole method and many generated files.
- Main risk: very fast release pace (Spec Kit released the day before this check) means templates and paths change under you; overlap with the factory's own requirement and decision records **[assumption]**.

### E7. claude-mem (local memory database outside the repo)
- URLs: https://github.com/thedotmack/claude-mem ; https://github.com/thedotmack/claude-mem/blob/main/LICENSE ; https://github.com/thedotmack/claude-mem/blob/main/docs/ip-boundary.md
- Licence: the LICENSE file on `main` is the Apache License 2.0, and the README says the same **[verified]**. `docs/ip-boundary.md` describes an open-core split: the engine, server, CLI, SDKs, MCP tools and adapters are Apache-2.0; a hosted cloud, team sync, admin dashboard, SSO and other enterprise parts are reserved as commercial and not in the public repository **[verified]**. My training knowledge has this project under AGPL-3.0 with a separately licensed sub-folder at an earlier time; nothing on today's pages mentions that, so a licence change is an **[assumption]** and older versions or forks may carry other terms.
- Maturity: about 121k stars, 10.6k forks, 5,193 commits; latest release v17.2.0 shown as "02 Dec" **[verified]** (year **[assumption]**); no archive banner.
- What it stores and where **[verified]**: everything under `~/.claude-mem` in the home folder; SQLite database `~/.claude-mem/claude-mem.db` with sessions, observations and summaries; Chroma adds vector search; a local HTTP worker service run by Bun receives tool activity from hooks, runs an observer and serves a viewer and search; Claude Code hooks used: Setup, SessionStart, UserPromptSubmit, PreToolUse, PostToolUse, PostToolUseFailure, Stop, SubagentStop, SessionEnd; optional cloud sync to the vendor's service.
- Versioned/reviewable: no, it is a binary database outside any repository **[assumption]** from the storage facts. Fresh CI runner: starts empty, and needs Bun plus the worker **[assumption]**.
- Fit: strong automatic recall for one person on one machine; contradicts the principle on every point (location, review, reproducibility).
- Main risk: every tool call of every project is captured into one store in the home folder (privacy and cross-project leakage, see the argument table below); a background service and nine hooks sit in the execution path of the agent; version 17 within the project's lifetime signals heavy churn **[assumption]**.

### E8. mem0, Letta, Zep/Graphiti (memory services)
- mem0 — https://github.com/mem0ai/mem0 and https://docs.mem0.ai/open-source/overview — Apache-2.0; about 70k stars **[verified]**. Library mode defaults: local Qdrant at `/tmp/qdrant`, history in SQLite at `~/.mem0/history.db`, needs an OpenAI key by default; self-hosted server mode uses Postgres with pgvector; a hosted platform exists **[verified]**.
- Letta — https://github.com/letta-ai/letta and https://docs.letta.com/guides/agents/memory — Apache-2.0; about 25.6k stars; active development moved to a separate repository `letta-ai/letta-code` **[verified]**. State, including memory blocks, is persisted in a database of a server (cloud or self-hosted) **[verified]**. A git-backed memory feature was not found on the pages read **[verified as absence]**.
- Graphiti (by Zep) — https://github.com/getzep/graphiti — Apache-2.0; about 33k stars **[verified]**. Needs a graph backend (Neo4j, FalkorDB, Amazon Neptune, or an embedded option) and LLM calls with structured output for ingestion; the bundled MCP server is described as a reference without authentication **[verified]**. Zep's hosted product was not checked.
- Versioned/reviewable: no for all three (database rows, embeddings). Fresh CI runner: empty unless a server and keys are provisioned **[assumption]**.
- Fit: built for products that remember end users across conversations, not for a single developer's project knowledge; poor fit.
- Main risk: extra LLM calls and keys for every memory write, non-deterministic extraction, infrastructure to operate **[assumption]**.

### E9. File-based memory tools outside or beside the repo: Basic Memory, MCP memory server, Serena memories
- Basic Memory — https://github.com/basicmachines-co/basic-memory — **AGPL-3.0**; about 4.8k stars; README refers to version 0.23 **[verified]**. Notes are Markdown files, by default in `~/basic-memory`, with a local SQLite index; config in `~/.basic-memory/`; further projects can point at any folder; a paid cloud exists; sync by git is listed as a manual option **[verified]**. That a project folder inside a repository works well is an **[assumption]**.
- MCP "memory" reference server — https://github.com/modelcontextprotocol/servers/tree/main/src/memory — MIT **[verified]**. Knowledge graph in one JSONL file, default `memory.jsonl` beside the server code, path set with `MEMORY_FILE_PATH`; each save rewrites the whole file **[verified]**. The file could be placed in the repository and committed **[assumption]**; whole-file rewrites give poor diffs **[assumption]**.
- Serena memories — https://oraios.github.io/serena/02-usage/045_memories.html — project memories are Markdown files in `.serena/memories/` inside the project, and the docs say they can be committed and reviewed in pull requests; global memories live in `~/.serena/memories/global/` **[verified]**. Licence of Serena: see E12.
- Fit: these show the middle way, a tool with plain files as the source of truth and an index that is only a cache. Serena's project memories follow the principle; Basic Memory's default location and the MCP server's default path do not.
- Main risk: AGPL-3.0 for Basic Memory if it were ever embedded or offered as a service; global memories reintroduce cross-project leakage **[assumption]**.

### E10. Graphify (knowledge graph of a folder)
- URLs: https://github.com/safishamsi/graphify (README names https://github.com/Graphify-Labs/graphify as the official source repository) ; https://github.com/Graphify-Labs/graphify/releases/latest
- Licence: the repository shows two licence files, Apache-2.0 and MIT **[verified]**; which applies to which part was not read.
- Maturity: about 156k stars, 15k forks, 3,411 commits on branch `v8`, 834 open issues; latest release v0.9.125 shown as "02 Dec" **[verified]** (year **[assumption]**). The PyPI package is named `graphifyy`, and the README warns that other similarly named packages are not affiliated **[verified]**. A paid hosted product is promoted beside the CLI **[verified]**.
- Produces **[verified]**: folder `graphify-out/` with `graph.html` (interactive view), `GRAPH_REPORT.md` (key concepts, connections, suggested questions) and `graph.json` (full graph with schema and tool version fields); optional wiki export.
- Refresh **[verified]**: `--update` re-extracts only changed files; `graphify watch`; `graphify hook install` rebuilds on commit and branch checkout. Code is parsed locally with tree-sitter without an LLM; documents, PDFs and images use an LLM pass, which can be switched off with `--code-only`.
- Commit: the README's team section says to commit or share the graph so the team queries the same context **[verified]**.
- Fit: `GRAPH_REPORT.md` is a committed, reviewable artefact; code-only mode is deterministic enough to regenerate in CI **[assumption]**.
- Main risk: name squatting on PyPI and many same-named forks (supply chain); the semantic pass is non-deterministic, so a committed graph differs between runs; very high release frequency; `graph.json`/`graph.html` are large generated files that bloat diffs **[assumption]**.

### E11. code-review-graph and GitNexus (code graphs served over MCP)
- code-review-graph — https://github.com/tirth8205/code-review-graph — MIT; about 33k stars; latest release v2.4.0, shown as 11 Nov, changelog dated 2026-11-10 **[verified]**. Tree-sitter graph of functions, classes, imports, calls, inheritance and test coverage, used for blast-radius and risk-scored review; stored as one SQLite file in `.code-review-graph/` inside the project, which git ignores by default; per-user state in `~/.code-review-graph`; refreshed incrementally by file hash through editor hooks, git hooks, a watch mode or a multi-repo daemon **[verified]**.
- GitNexus — https://github.com/abhigyanpatwari/GitNexus — **PolyForm Noncommercial 1.0.0**, commercial licence sold separately; about 49k stars **[verified]**. Graph of symbols, calls and execution flows over MCP, CLI or web explorer; refreshed with `gitnexus analyze` (also `--watch`), freshness shown by `gitnexus status`; storage location not stated on the page **[verified]**.
- Commit: neither is designed to be committed (SQLite cache, gitignored) **[verified]** for code-review-graph, **[assumption]** for GitNexus.
- Fit: these are derived caches, which is acceptable under the principle as long as they can be rebuilt from the repository alone in a fresh runner; code-review-graph says it needs no cloud service **[verified]**.
- Main risk: GitNexus licence excludes commercial use; hooks and daemons add moving parts on the developer machine; value for small repositories is unproven **[assumption]**.

### E12. Classic code indexes: Aider repo map, Serena (LSP), SCIP, CodeQL
- Aider repo map — https://aider.chat/docs/repomap.html and https://github.com/Aider-AI/aider — Apache-2.0; about 50k stars **[verified]**. A concise map of the repository (key classes and functions with signatures) is sent with each request; a graph-ranking algorithm selects what fits a token budget (`--map-tokens`, default 1k) **[verified]**. That it is built with tree-sitter and recomputed on the fly, with only a local cache and nothing to commit, is an **[assumption]** (the page read does not say).
- Serena — https://github.com/oraios/serena — licensed per component: the language-server layer is MIT, the Serena application is GPL-3.0-or-later; about 32k stars **[verified]**. MCP server giving symbol-level navigation and edits through language servers for over 40 languages; live queries, so no index to commit **[verified]** for the mechanism, **[assumption]** for "no index".
- SCIP — https://github.com/sourcegraph/scip — Apache-2.0; about 910 stars **[verified]**. Language-agnostic indexing protocol defined as a Protobuf schema; indexers exist per language, including one for Python **[verified]**. An index is a binary file generated per commit, normally in CI, and not committed **[assumption]**.
- CodeQL — https://docs.github.com/en/code-security/codeql-cli/getting-started-with-the-codeql-cli/about-the-codeql-cli — a database is created with `codeql database create` by language extractors and then queried; the CLI is free on public repositories, private use needs a GitHub Code Security licence or acceptance of the CodeQL terms **[verified]**. Databases are large build artefacts and are not committed **[assumption]**.
- Generic tree-sitter indexers: not checked individually **[unverified claim]**.
- Fit: for a small Python tool, an LSP-based server or a plain repo map covers navigation; SCIP and CodeQL are heavy and aimed at code search and security analysis.
- Main risk: GPL for Serena's application part (fine as a separate tool, relevant if code were reused); CodeQL licence on private repositories.

### Arguments: local memory database versus "memory lives in the repo"

| Aspect | For a local database (E7, E8) | Against, with respect to the principle |
|---|---|---|
| Reproducibility in CI | none found | A fresh runner has an empty store; the same task behaves differently on the laptop and in CI **[assumption]**. Claude Code's own docs state its auto memory is machine-local and not shared across machines or cloud environments **[verified]** (https://code.claude.com/docs/en/memory). |
| Review | Captures everything automatically, no discipline needed **[assumption]** | SQLite and vector rows are not diffable and never pass a pull request; nobody approves what the agent "learned" **[assumption]**. |
| Privacy | Data stays local unless cloud sync is switched on **[verified]** for claude-mem | Raw tool activity is captured through hooks **[verified]**; secrets and personal data seen in a session can land in the store without a review step **[assumption]**. |
| Cross-project leakage | Cross-project recall can be useful for one person **[assumption]** | One store in the home folder for all projects; knowledge of one customer project can surface in another **[assumption]**. |
| Licence | claude-mem, mem0, Letta, Graphiti: Apache-2.0 today **[verified]** | Open-core boundaries and past or future licence changes; Basic Memory is AGPL-3.0, GitNexus is non-commercial **[verified]**. |
| Operations | Semantic search over long history **[verified]** as a feature claim | Background service, hooks in the agent's path, extra runtime (Bun, Chroma, graph database), extra LLM calls **[verified]** for the components, **[assumption]** for the burden. |

Conclusion **[assumption]**: keep the repository as the only source of truth; allow a local index only as a cache that can be deleted and rebuilt from the repository alone.

---

## AREA G — MANAGEMENT BY EXCEPTION

### G1. Traffic-light (RAG) status and the "watermelon" weakness
- URL: https://www.protiviti.com/au-en/blogs/why-your-project-dashboards-are-lying-you (consultancy blog; also search results from other practitioner blogs)
- Licence: n/a. Maturity: common management practice; sources are practitioner opinion, not research **[unverified claim]**
- Content **[unverified claim]** (secondary source, read today): RAG reduces status to one self-reported colour, looks backward, and is weak at early warning, so projects stay green until they suddenly turn red ("green outside, red inside"); remedies named are objective definitions of each colour, evidence from several sources, and reports that lead with the decisions required.
- Fit: in the factory the colour must be computed from records (tests, signatures, budget, age of an open decision), never typed in by the agent that did the work. Show the rule that fired next to the colour.
- Main risk: an agent's own "done, all green" summary is exactly self-reported status; a computed green can still hide what no rule measures **[assumption]**.

### G2. Hard limits and budgets as guardrails (Claude Code)
- URL: https://code.claude.com/docs/en/cli-reference
- Licence: product feature. Maturity: documented flags **[verified]**
- Facts **[verified]**: `--max-turns` limits the number of agentic turns, print mode only, no limit by default; `--max-budget-usd` stops the run once the estimated API spend reaches the amount, print mode only, checked against a client-side estimate that can differ from the bill, subagent spend counts, and spend can pass the cap.
- Fit: a hard cap per run is the cheapest exception rule: a run that hits the cap is by definition something the human must look at. Record the cap and the stop reason in the run record.
- Main risk: the budget is an estimate and can be overshot **[verified]**; both flags work in print mode only **[verified]**; a cap applies per run, not per project or per day, so a summed budget must be the factory's own logic **[assumption]**.

### G3. Error budgets and burn-rate alerting (Google SRE workbook)
- URL: https://sre.google/workbook/alerting-on-slos/
- Licence: published book chapter, free to read (licence terms not read). Maturity: reference text **[verified]**
- Facts **[verified]**: an alerting strategy is judged by precision, recall, detection time and reset time; the recommended multi-window, multi-burn-rate scheme for a 99.9 % objective pages at burn rate 14.4 over 1 hour (5-minute short window, 2 % of budget) and at 6 over 6 hours (30 minutes, 5 %), and opens a ticket at burn rate 1 over 3 days (6 hours, 10 %); for low-traffic services a single failure distorts the rate, and the chapter suggests combining services, lowering the objective or lengthening the window.
- Fit: transfer the idea, not the numbers: a budget per project (money, failed runs, rework) and two speeds of alarm, "fast burn, look now" and "slow burn, in the digest". The two-window trick prevents alarms that keep firing after recovery.
- Main risk: the factory is a low-traffic system (a few runs per day), exactly the case the chapter warns about; ratios on tiny counts are noise **[assumption]**.

### G4. Statistical process control and anomaly detection for very small data
- URLs: https://www.itl.nist.gov/div898/handbook/pmc/section3/pmc324.htm (EWMA chart) ; https://www.itl.nist.gov/div898/handbook/eda/section3/eda35h.htm (outliers)
- Licence: US government handbook, public (terms not read). Maturity: standard reference **[verified]**
- Facts **[verified]**: EWMA statistic is `EWMA_t = λ·Y_t + (1−λ)·EWMA_{t−1}`, started at the historical mean, λ typically 0.2 to 0.3, limits at mean ± k·s·√(λ/(2−λ)) with k usually 3; the modified Z-score is `0.6745·(x − median)/MAD`, and values above 3.5 in absolute terms are flagged as potential outliers to be investigated, not deleted.
- Fit: both are a few lines with Python's `statistics` module, so no library is needed **[assumption]**. Median/MAD suits cost or duration per run (skewed, few points); EWMA suits a slow drift such as rising rework.
- Main risk: with fewer than roughly 10 to 20 points the limits are unstable, and MAD becomes zero when most values are identical; needs a minimum-sample rule and a fallback to fixed limits **[assumption]**.

### G5. Alert fatigue and notification design: inbox and triage models
- GitHub notifications — https://docs.github.com/en/subscriptions-and-notifications/concepts/about-notifications — **[verified]**: one inbox; each item carries a reason label chosen by a fixed priority order; actions are done, save, unsubscribe, mark read; filters by reason; "participating" is separated from "watching"; unsaved items expire after 3 months.
- Linear triage — https://linear.app/docs/triage — **[verified]**: a separate inbox for items from integrations or outsiders before they enter the workflow; four actions: accept, decline, mark as duplicate, snooze (until a time or new activity); rules and rotating responsibility on paid plans. Proprietary service.
- PagerDuty — https://docs.pagerduty.com/incident-management/incidents/incident-priority — **[verified]**: priority classifies impact, typically five levels, and is separate from urgency, which governs how responders are notified. Proprietary service.
- Fit: the command center should be one inbox of items that each state (a) why it is there, (b) the small fixed set of actions (approve, reject, snooze, not needed), and (c) priority separate from the interruption channel. "Done" must remove the item.
- Main risk: without snooze and expiry the inbox becomes a second backlog; every new rule adds items, so each rule needs an owner and a measured precision (G3) **[assumption]**.

### G6. Digests (daily summary instead of interruptions)
- URL: none specific; pattern derived from G3 (ticket-level alerts) and G5 **[assumption]**
- Licence: n/a. Maturity: common pattern **[assumption]**
- Content **[assumption]**: split signals into "interrupt now" (blocked on a human decision, hard limit hit, security finding) and "digest" (slow burn, trends, finished work awaiting routine review); produce the digest as a generated Markdown file per day, committed or at least reproducible from records.
- Fit: fits a one-person operation; a file digest is also readable without the UI and by an agent.
- Main risk: the digest becomes long and unread; cap it (for example the top 5 exceptions per project) and list only changes since the previous digest **[assumption]**.

### G7. Prioritisation across projects: WSJF, cost of delay, simple ordering rules
- URL: https://framework.scaledagile.com/wsjf
- Licence: framework content is copyrighted by its vendor and the framework name is a registered trademark **[verified]**; the formula itself is a general idea **[assumption]**.
- Facts **[verified]**: WSJF is relative cost of delay divided by relative job duration (size); cost of delay is composed of user and business value, time criticality, and risk reduction or opportunity enablement; all inputs are estimated relative to each other.
- Fit: for one person a simpler lexical rule is enough **[assumption]**: first what blocks an agent on a human decision, then hard-limit and security exceptions, then items with a date, then by age; use WSJF only to order work packages across projects when the queue is long.
- Main risk: relative scores invented by an agent give false precision; scores need a human-set value per project **[assumption]**.

### G8. Technical-debt tracking
- SonarQube Community Build — https://github.com/SonarSource/sonarqube — LGPL-3.0; about 11k stars; the free edition is named "Community Build"; it runs as a server (Java 21 to build) **[verified]**. That it also needs a database and that branch analysis is limited in the free build are **[assumption]**.
- CodeScene hotspots — https://codescene.io/docs/guides/technical/hotspots.html — **[verified]**: a hotspot is code where development activity concentrates; priority goes to files with high change frequency and low code health, while low health in stable code matters less. CodeScene is a commercial product **[assumption]** (licence not read).
- radon — https://github.com/rubik/radon — MIT; about 2k stars **[verified]**: cyclomatic complexity, raw metrics, Halstead, maintainability index.
- vulture — https://github.com/jendrikseipp/vulture — MIT; about 5k stars **[verified]**: finds unused code, confidence values from 60 % to 100 %, whitelist files for false positives.
- wily — https://github.com/tonybaloney/wily — Apache-2.0; about 1.3k stars **[verified]**: runs complexity metrics over each git revision and stores them in a `.wily/` cache; refuses to build on a dirty working copy. Last commit date not read.
- Debt register as Markdown and TODO scanners: not researched on primary pages **[unverified claim]**; a Markdown register in the repo follows the same principle as E1 and E5 **[assumption]**.
- Fit: the hotspot idea (change frequency from `git log` times complexity from radon) can be computed with a short script and no server, and gives a ranked list instead of a total score, which suits management by exception **[assumption]**.
- Main risk: SonarQube is a server to operate for one person; vulture's 60 % findings are noisy by its own description **[verified]**; wily's maintenance state is unknown.

### G9. DORA metrics and open-source collectors
- DORA — https://dora.dev/guides/dora-metrics/ — **[verified]**: five metrics today, grouped as throughput (change lead time, deployment frequency, failed deployment recovery time) and instability (change fail rate, deployment rework rate); they should not be set as targets, work best per application, and the guide says building data integrations may not be worth the cost at first.
- Apache DevLake — https://github.com/apache/incubator-devlake — Apache-2.0; about 3.2k stars; installed with Docker Compose or Helm; Grafana dashboards including DORA; MySQL and PostgreSQL compose files in the repository **[verified]**. Incubation status not stated on the page read.
- Four Keys — https://github.com/dora-team/fourkeys — Apache-2.0; about 2.2k stars; **archived on 23 Jan 2024**, README says it is not maintained **[verified]**.
- Fit: for a tool that produces pull requests and signed approvals, three numbers can be derived from git and the factory's own records without any collector: lead time from work-package start to merge, share of runs that needed rework, and time a decision waited for the human **[assumption]**.
- Main risk: DevLake is a multi-container platform, out of proportion for one person; DORA numbers on a handful of merges per week are not statistically meaningful (see G4) **[assumption]**.

### G10. Observability of Claude Code through OpenTelemetry
- URL: https://code.claude.com/docs/en/monitoring-usage (first 100,000 characters of the page read)
- Licence: product feature. Maturity: documented; traces are marked beta **[verified]**
- Facts **[verified]**: enabled with `CLAUDE_CODE_ENABLE_TELEMETRY=1` plus the standard `OTEL_*` exporter variables (otlp, prometheus, console); metrics include `claude_code.session.count`, `claude_code.cost.usage`, `claude_code.token.usage`, `claude_code.lines_of_code.count`, `claude_code.commit.count`, `claude_code.pull_request.count`, `claude_code.code_edit_tool.decision`, `claude_code.active_time.total`; events include `user_prompt`, `tool_result`, `tool_decision`, `api_request`, `api_error`; prompt content is redacted unless `OTEL_LOG_USER_PROMPTS=1`; default export interval 60 s for metrics and 5 s for logs.
- Fit: the `console` exporter or a local collector writing to a file gives cost, tokens and tool decisions per run without a database **[assumption]**; these feed G2 to G4.
- Main risk: telemetry is a stream on one machine, not a record in the repo; to keep the principle, the factory must write a small summary per run into its signed records. Never switch on prompt logging for projects with confidential content **[assumption]**.

### G11. Agent dashboards and "command center" projects (prior art and competitors)

| Name and URL | Licence | Maturity observed | What it shows | Marker |
|---|---|---|---|---|
| Claude Code agent view — https://code.claude.com/docs/en/agent-view | product feature | research preview | One terminal screen (`claude agents`) listing background sessions grouped as pinned, ready for review, needs input, working, completed; reply or attach from the list; state in `~/.claude/jobs/<id>/state.json`, readable with `claude agents --json` | **[verified]** (first 100,000 characters read) |
| claudectl — https://github.com/mercurialsolo/claudectl | MIT | about 205 stars, 510 commits, 102 open issues | Terminal dashboard with status, cost and health per session; filter for sessions needing input; stall and cost-spike detection; `--budget` with `--kill-on-budget`; data from session discovery and hooks, state in SQLite under `~/.claudectl/` | **[verified]** |
| Mission Control — https://github.com/builderz-labs/mission-control | MIT | about 6.5k stars; README calls it alpha software | Web dashboard: sessions, task board with review and approval stages, token and cost views, audits and alerts; SQLite in `.data/` | **[verified]** |
| Vibe Kanban — https://github.com/BloopAI/vibe-kanban | Apache-2.0 | about 29k stars; README opens with a notice that the project is sunsetting | Kanban of tasks, one workspace (branch, terminal, dev server) per agent, diff review with inline comments sent back to the agent, pull-request creation; many agents supported | **[verified]** |
| claude-squad — https://github.com/smtg-ai/claude-squad | AGPL-3.0 | about 8.9k stars; latest release v1.0.20 shown as 20 Aug (year **[assumption]**) | Terminal UI managing several agents, each in its own tmux session and git worktree; preview and diff tabs; experimental auto-accept flag | **[verified]** |
| Clawdboard — https://github.com/ApocoHQ/clawdboard | MIT | about 25 stars; macOS only | Menu-bar status per session (working, waiting, needs approval, abandoned), context usage, branch; driven purely by Claude Code hooks | **[verified]** |
| Omnara — https://github.com/omnara-ai/omnara | Apache-2.0 | about 3.5k stars | Platform to run and supervise agents, hosted or self-hosted with Docker Compose | **[verified]** |
| Langfuse — https://github.com/langfuse/langfuse | MIT except `ee` folders | about 38k stars | Traces, sessions, cost, evaluations; ingests OpenTelemetry; self-hosting by Docker Compose, Kubernetes or Terraform | **[verified]**; required databases **[assumption]** |
| AgentOps — https://github.com/AgentOps-AI/agentops | MIT | about 6k stars | Session replays, LLM cost tracking; cloud dashboard or self-hosted app | **[verified]** |

- Fit: the nearest prior art for "look only at what needs a decision" is the first-party agent view (grouping by "needs input" and "ready for review") and the hook-driven tools (claudectl, Clawdboard). None of those read was seen to tie the exception list to signed, versioned approval records in git **[assumption]**; that remains the factory's distinguishing point. Hooks plus `claude agents --json` are the cheapest data sources for a first command center **[assumption]**.
- Main risk: the first-party agent view may make a custom session list redundant, and its format is a research preview that can change **[verified]** for the preview status; third-party projects in this field are short-lived (one sunsetting, one alpha, one archived collector in G9) **[verified]**; AGPL for claude-squad.

---

## Three recommendations for a first version

1. **One curated lessons file per project, changed only by pull request.** Adopt the napkin rules (dated entries with a "do instead" line, priority-sorted categories, cap of 10 per category) as a central agent definition, store the file in the repository beside CLAUDE.md/AGENTS.md and the decision records, and decide explicitly on Claude Code's auto memory (disable it for factory runs, or accept it as a personal convenience that is never relied on), because the documentation states it is machine-local. No memory database, no background worker. **[assumption]** based on E1, E2, E7.
2. **Exceptions are computed from records, never self-reported.** Start with four rules: a run hit a hard limit (`--max-turns`, `--max-budget-usd`); a decision has waited for the human longer than N days; cost or duration of a run is an outlier by median/MAD once at least about 10 runs exist, fixed limits before that; tests or signature checks failed. Show the rule that fired beside each colour to avoid watermelon status. **[assumption]** based on G1 to G4.
3. **The command center starts as an inbox file plus a daily digest, not a web application.** One generated Markdown or terminal list per day across all projects, ordered by a fixed rule (blocked on a human, then limits and security, then dated items, then age), each item with a reason and a small set of actions (approve, reject, snooze). Feed it from Claude Code hooks, `claude agents --json` and OpenTelemetry console output, and write the per-run summary into the signed records. Re-check the first-party agent view before building any session list. **[assumption]** based on G5, G6, G10, G11.

## Uncertain / not verified

- Latest release and date for most projects: GitHub repository pages did not render the release panel. Read only for claude-mem (v17.2.0), Graphify (v0.9.125), Spec Kit (v1.4.7), code-review-graph (v2.4.0), claude-squad (v1.0.20); the year is inferred for all but code-review-graph.
- claude-mem licence history: today Apache-2.0 in LICENSE and README; an earlier AGPL-3.0 phase and a separately licensed sub-folder are from training knowledge only and were not confirmed or refuted today. The licence text of the reserved commercial parts was not found. The worker's port number was not shown.
- Graphify: which of the two licence files (Apache-2.0, MIT) governs which part; whether the fetched `safishamsi/graphify` URL and `Graphify-Labs/graphify` are the same repository after a rename.
- Spec Kit and BMAD: the exact files they write into a project (constitution, spec, plan, tasks; PRD, architecture, stories) were not confirmed on the pages read.
- ADR: storage location and template details (MADR) are from general knowledge; adr.github.io as read did not state them.
- Aider: tree-sitter basis and caching of the repo map not stated on the page read. Serena: whether any index or cache is written; latest release.
- SCIP and CodeQL: that indexes and databases are regenerated per commit and not committed is inference. Generic tree-sitter indexers were not checked.
- GitNexus: where the index is stored and whether it is gitignored.
- Letta: whether the newer `letta-code` repository offers git-backed memory was not checked. Zep's hosted product was not checked. mem0's repository page did not state storage; the defaults come from its documentation page.
- Basic Memory: location of its SQLite index; behaviour when the notes folder is inside a project repository.
- agents.md: licence of the specification repository not read.
- RAG and watermelon status: only practitioner and consultancy sources; no primary or research source was read.
- Digests, debt registers as Markdown and TODO scanners: no primary source read; entries are inference.
- SonarQube Community Build: database requirement and feature limits not read. CodeScene: licence and pricing not read. wily: date of last commit not read.
- Apache DevLake: incubation status and production database requirement. Langfuse: required backing services and the licence text of the `ee` folders.
- Claude Code monitoring and agent-view pages: only the first 100,000 characters of each were read. Whether `--max-budget-usd` and `--max-turns` have equivalents for background or interactive sessions was not checked. Whether `autoMemoryDirectory` can point into the repository without side effects was not tested.
- PagerDuty: urgency rules were only mentioned briefly on the page read. Alert fatigue as a topic was not backed by a primary source.
- Vibe Kanban: the sunset timeline (the linked announcement was not read) and where it stores data.
- All star counts and "not archived" statements are snapshots of the rendered page on 3 Dec 2026.
