# Research 0 + D: provider terms, cost and model use

> Working notes of the technology scouting of 3 Dec 2026. **Research, not reviewed; proposals for the optimization backlog.** Written by a research agent from public pages; nothing was cloned, installed or run. The pages were read through a tool that extracts text, so wording was not always seen character by character. Kept as the source of [../A-landscape.md](../A-landscape.md) and [../B-ranking.md](../B-ranking.md).

Date checked for every source in this file: **3 Dec 2026**.

Markers: **verified** = read today on the primary page (vendor terms/docs or the repository itself); **unverified claim** = secondary source or search snippet only; **assumption** = own inference.

Method note. Pages were read with a fetch tool. The pages on code.claude.com and platform.claude.com came back as full page text. The pages on anthropic.com/legal, support.claude.com, claude.com/pricing, github.com and openrouter.ai came back as a machine-made digest of the page (the tool answers questions against the page), so wording there was not seen character by character; they are still marked "verified" because the primary page was the source, but exact wording should be re-read by a human before it is relied on in a decision record. No repository was cloned, downloaded, installed or run.

---

## PART 0 - Provider terms

### 0.1 Summary table

| # | Use case | Allowed with subscription? | Source URL | Marker |
|---|---|---|---|---|
| 1 | Claude Code headless (`claude -p`) in a GitHub Actions job of the user's own repository, authenticated with `CLAUDE_CODE_OAUTH_TOKEN` from `claude setup-token` | **yes** (documented path; runs draw on the subscription limits) | https://code.claude.com/docs/en/github-actions ; https://code.claude.com/docs/en/authentication | verified |
| 2 | Same token stored as an organisation-level secret shared across repositories / several people | **no / advised against** (docs say use an API key, because the token is tied to one person's subscription; consumer terms forbid sharing credentials) | https://code.claude.com/docs/en/github-actions ; https://www.anthropic.com/legal/consumer-terms | verified |
| 3 | `claude -p` or the Agent SDK started by the user's own local script or local server, signed in with the user's own plan, single user | **yes, technically and by the help-centre wording; purpose limit is "ordinary, individual usage"** | https://support.claude.com/en/articles/15036540-use-the-claude-agent-sdk-with-your-claude-plan ; https://code.claude.com/docs/en/legal-and-compliance | verified (the conclusion "allowed for a self-built single-user tool" is an assumption, see 0.3) |
| 4 | A self-written server that calls the model API directly (Messages API) with the subscription OAuth token, without the Claude Code binary | **no** (OAuth is stated to be for Claude Code and other native Anthropic applications; nothing permits direct use) | https://code.claude.com/docs/en/legal-and-compliance | verified for the quoted purpose; "no" is an assumption drawn from it |
| 5 | An application offered to other people that logs in with claude.ai or routes requests through Free/Pro/Max/Ultra credentials | **no** | https://code.claude.com/docs/en/legal-and-compliance ; https://code.claude.com/docs/en/agent-sdk/overview | verified |
| 6 | Long unattended / overnight runs of Claude Code under the subscription | **unclear, leaning yes within limits** (not forbidden anywhere found; docs mention unattended sessions and scheduled runs; limits "assume ordinary, individual usage") | https://code.claude.com/docs/en/legal-and-compliance ; https://code.claude.com/docs/en/authentication ; https://code.claude.com/docs/en/headless | verified for each statement; the overall "leaning yes" is an assumption |
| 7 | `claude --bare -p` (the mode the docs recommend for scripts) under the subscription | **no** (bare mode does not read OAuth credentials; API key needed) | https://code.claude.com/docs/en/headless ; https://code.claude.com/docs/en/authentication | verified |
| 8 | Use of the subscription for commercial or business purposes (consumer terms, version served to the fetch tool = EEA/Switzerland consumers) | **no** under that version of the terms | https://www.anthropic.com/legal/consumer-terms | verified (digest; which regional version applies to the user was not established) |
| 9 | Paying usage above the plan limits ("usage credits", formerly "extra usage") | **yes**, optional, billed at API rates with a monthly spend limit | https://support.claude.com/en/articles/12429409-extra-usage-for-paid-claude-plans | verified |
| 10 | Monthly API credits of Max/Ultra/Team used for own programs via an API key | **yes** for Max ($100), Ultra ($200), Team; **not Pro**; do not cover Claude Code GitHub Action runs | https://platform.claude.com/docs/en/about-claude/api-credits-for-subscribers ; https://support.claude.com/en/articles/17154008-monthly-api-credits-for-max-ultra-and-team-plans | verified |

### 0.2 (a) Subscription token in GitHub Actions

- The Claude Code GitHub Actions page lists two secrets for the direct Claude API: `ANTHROPIC_API_KEY` (Console key) or `CLAUDE_CODE_OAUTH_TOKEN`, described as an OAuth token that authenticates with the Claude subscription, available on Pro, Max, Ultra, Team and Enterprise, generated by `claude setup-token`. https://code.claude.com/docs/en/github-actions - verified
- Quick setup (`/install-github-app`) offers the choice between a long-lived subscription token and an API key and stores it as a repository secret under those names. Same URL - verified
- The same page states that with an OAuth token, runs use the Claude subscription instead of API billing. Same URL - verified
- For a secret shared across repositories of an organisation the page says to use an API key, because an OAuth token is tied to the subscription of the person who ran `claude setup-token`. Same URL - verified
- The authentication page describes `CLAUDE_CODE_OAUTH_TOKEN` as a long-lived token for "CI pipelines and scripts where browser login isn't available"; `claude setup-token` yields a **one-year** token, prints it and does not store it; it needs a Pro, Max, Ultra, Team or Enterprise plan; it cannot establish Remote Control sessions or fetch claude.ai connectors. https://code.claude.com/docs/en/authentication - verified
- Credential precedence: cloud provider credentials, then `ANTHROPIC_AUTH_TOKEN`, then `ANTHROPIC_API_KEY`, then `apiKeyHelper`, then `CLAUDE_CODE_OAUTH_TOKEN`, then profiles, then `/login`. If an API key is present in the job environment it wins over the subscription token in `-p` mode. Same URL - verified
- CLI reference: `claude setup-token` = "Generate a long-lived OAuth token for CI and scripts"; requires a Claude subscription. https://code.claude.com/docs/en/cli-reference - verified
- The claude-code-action repository: `docs/setup.md` lists `CLAUDE_CODE_OAUTH_TOKEN` as OAuth token authentication that Pro and Max users generate with `claude setup-token`; it warns never to commit keys, to rotate keys and tokens, and to prefer short-lived tokens. https://github.com/anthropics/claude-code-action/blob/main/docs/setup.md - verified
- The README of that repository names API key, workload identity federation, Bedrock, Vertex AI and Foundry; the README digest did not mention the OAuth token. https://github.com/anthropics/claude-code-action - verified
- `docs/faq.md` of that repository says nothing on OAuth tokens, subscriptions or cost. https://github.com/anthropics/claude-code-action/blob/main/docs/faq.md - verified
- Public repositories: GitHub withholds secrets from runs triggered by pull requests from forks, and disables schedules after 60 days without activity (stated on the Claude Code page). No rule was found that forbids a subscription token in a public repository. https://code.claude.com/docs/en/github-actions - verified
- The factory starts `claude -p` itself rather than through `anthropics/claude-code-action`. The documentation covers the token for "CI pipelines and scripts" in general, so this is the same documented path. - assumption (reasonable reading of https://code.claude.com/docs/en/authentication)
- Restrictions from the consumer terms (digest): no sharing of account login information or credentials with anyone else; no use for commercial or business purposes (in the version served, which addresses consumers resident in the EEA or Switzerland; effective 8 Oct 2025). https://www.anthropic.com/legal/consumer-terms - verified
- Monthly API credits do not cover runs started by the Claude Code GitHub Action; those count as Claude Code usage. https://support.claude.com/en/articles/17154008-monthly-api-credits-for-max-ultra-and-team-plans - verified

### 0.3 (b) Subscription in a self-written local server (voice assistant)

- Legal and compliance page: OAuth authentication is intended exclusively for purchasers of the subscription plans and is "designed to support ordinary use of Claude Code and other native Anthropic applications". https://code.claude.com/docs/en/legal-and-compliance - verified
- Same page: developers building products or services, including with the Agent SDK, "should use API key authentication" through the Console or a cloud provider; Anthropic does not permit third-party developers to offer claude.ai login in their applications or to route requests through Free, Pro, Max or Ultra credentials on behalf of their users; developers may not collect, store or intermediate claude.ai credentials or session tokens. - verified
- Same page: this does not prevent an end user from signing in to the **unmodified** Claude Code binary with the user's own subscription. Anthropic may enforce without prior notice; for questions on permitted methods the page points to sales. - verified
- Agent SDK overview and quickstart: unless previously approved, third-party developers may not offer claude.ai login or rate limits for their products, including agents built on the Agent SDK; the quickstart documents only `ANTHROPIC_API_KEY` and cloud-provider variables. https://code.claude.com/docs/en/agent-sdk/overview ; https://code.claude.com/docs/en/agent-sdk/quickstart - verified
- Help centre (updates dated 15 Jun 2026 and 7 Oct 2026): when signed in with the Claude plan, the Agent SDK and `claude -p` "still draw from your subscription limits"; the 15 Jun note adds third-party app usage to that list. https://support.claude.com/en/articles/15036540-use-the-claude-agent-sdk-with-your-claude-plan - verified
- Headless page: `claude -p` is presented as "the Agent SDK via the CLI" for scripts and CI/CD; the Agent SDK overview recommends running the CLI as a subprocess with `-p` and `--output-format json` from languages other than Python/TypeScript. https://code.claude.com/docs/en/headless ; https://code.claude.com/docs/en/agent-sdk/overview - verified
- Usage Policy (effective 12 Nov 2026, digest): prohibits reselling or proxying access through unauthorised means, with routing requests through consumer subscriptions given as an example; agentic use must follow the policy and the user is responsible for agents built or deployed. https://www.anthropic.com/legal/aup - verified
- Reading for the planned command centre: (i) a local server that starts the unmodified `claude` binary (`claude -p` or the Agent SDK) under the single user's own login, for that user only, is consistent with the pages above and is not expressly forbidden; whether a speaking assistant that reads and navigates a UI still counts as "ordinary use of Claude Code" is not written anywhere. - assumption
- (ii) a server that takes the OAuth token and calls the Messages API itself, or passes it to a third-party library, falls outside "Claude Code and other native Anthropic applications" and should be treated as not allowed. - assumption
- (iii) the clean route for a self-built assistant is an API key; on Max/Ultra the monthly API credits ($100 / $200) pay for exactly this kind of use (Claude API, Agent SDK and `claude -p` with an API key of the linked Console organisation). https://platform.claude.com/docs/en/about-claude/api-credits-for-subscribers - verified

### 0.4 (c) Long unattended, overnight or automated runs

- Consumer terms (digest): accessing the Services through automated or non-human means (bot, script or otherwise) is prohibited **except** via an Anthropic API key or where Anthropic otherwise explicitly permits it. https://www.anthropic.com/legal/consumer-terms - verified
- The Claude Code documentation explicitly provides the subscription token for CI pipelines and scripts and a scheduled-run example for GitHub Actions; this is read here as the explicit permission the terms refer to. https://code.claude.com/docs/en/authentication ; https://code.claude.com/docs/en/github-actions - verified for the pages; the link between them and the terms' exception is an assumption
- "Advertised usage limits for Pro, Max, and Ultra plans assume ordinary, individual usage of Claude Code and the Agent SDK." https://code.claude.com/docs/en/legal-and-compliance - verified. What "ordinary" means in hours or runs per day is not defined on any page read.
- The docs themselves discuss unattended sessions: renewing the login early "matters most for sessions that run unattended"; `--permission-prompts none` is documented for scheduled jobs where nobody can answer prompts; since v2.1.234 Claude Code can wait and continue an interrupted task after a usage-limit reset (`autoContinueAtUsageLimit`). https://code.claude.com/docs/en/authentication ; https://code.claude.com/docs/en/headless ; https://code.claude.com/docs/en/costs - verified
- Limits can change: Anthropic may alter usage limits to manage capacity, including weekly or monthly caps or limits on specific models or features, and does not guarantee uninterrupted service. https://support.claude.com/en/articles/11647753-how-do-usage-and-length-limits-work ; https://support.claude.com/en/articles/11049741-what-is-the-max-plan - verified
- Changes 2025-2026 found: (1) a previously announced change to Agent SDK usage on plans was **paused** on 15 Jun 2026, so Agent SDK, `claude -p` and third-party app usage still draw on subscription limits; (2) since 7 Oct 2026 Max, Ultra and Team include monthly API credits, a separate pool that applies only when an API key of the linked Console organisation is used. There is **no separate credit pool for programmatic use under the subscription login** today. https://support.claude.com/en/articles/15036540-use-the-claude-agent-sdk-with-your-claude-plan - verified. What the paused change would have been is not stated on the page - not verified.
- Overage: with usage credits switched on, requests beyond a five-hour or weekly limit continue at standard API rates until a monthly spend limit or the balance is reached; without them the run stops until reset. Credits bought on or after 7 Dec 2026 generally expire after 12 months. https://support.claude.com/en/articles/12429409-extra-usage-for-paid-claude-plans - verified
- Under included plan usage Claude Code uses the one-hour prompt cache on the main conversation and drops to five minutes once usage credits are drawn (unless `promptCacheTtl` is set). https://code.claude.com/docs/en/agent-sdk/cost-tracking - verified

### 0.5 (d) Uses that clearly need an API key (Console, or Bedrock / Vertex / Foundry)

- `--bare` mode of `claude -p` (never reads OAuth or keychain); the docs say bare mode will become the default for `-p` in a future release. https://code.claude.com/docs/en/headless - verified. Consequence: a future default could break token-based CI runs unless the flag behaviour is checked at each upgrade - assumption.
- Any product or service for other people, including on the Agent SDK. https://code.claude.com/docs/en/legal-and-compliance - verified
- Secrets shared across an organisation's repositories. https://code.claude.com/docs/en/github-actions - verified
- Direct Messages API or Message Batches API calls from own code; Console playground; Managed Agents. https://support.claude.com/en/articles/9876003-i-have-a-paid-claude-subscription-pro-max-team-or-enterprise-plans-why-is-claude-api-usage-billed-separately-from-my-paid-claude-plan ; https://platform.claude.com/docs/en/about-claude/api-credits-for-subscribers - verified
- Workload identity federation in GitHub Actions (no stored secret; exchanges the OIDC token through a Console service account). https://github.com/anthropics/claude-code-action/blob/main/docs/setup.md - verified
- Spend limits per workspace/organisation, authoritative cost data, usage reports by API key (Admin API). https://platform.claude.com/docs/en/api/rate-limits ; https://platform.claude.com/docs/en/build-with-claude/usage-cost-api - verified
- A gateway with a gateway credential: requests then carry that credential instead of the subscription login and are billed per token to its owner. https://code.claude.com/docs/en/llm-gateway - verified
- Commercial Terms (effective 17 Jun 2025, digest) govern API keys and allow powering own products for own customers; they state the services under them are not for consumer use. https://www.anthropic.com/legal/commercial-terms - verified

### 0.6 (e) Published limits per plan today

| Plan | Price (web) | Published usage statement | API credits | Source | Marker |
|---|---|---|---|---|---|
| Free | $0 | limited usage per 5 hours and per week; no Claude Code | none | https://claude.com/pricing | verified |
| Pro | $20/month, or $17/month billed annually ($200) | five-hour session limit and weekly limit; "more usage than Free"; Claude Code included | none | https://claude.com/pricing ; https://support.claude.com/en/articles/11145838-use-claude-code-with-your-pro-or-max-plan | verified |
| Max | $100/month | 5x Pro per five hours and per week; separate weekly Fable limit | $100/month | https://claude.com/pricing ; https://support.claude.com/en/articles/11049741-what-is-the-max-plan | verified |
| Ultra | $200/month | 10x Pro per week; no five-hour limit for verified accounts; separate weekly Fable limit | $200/month | https://claude.com/pricing ; https://support.claude.com/en/articles/11145838-use-claude-code-with-your-pro-or-max-plan | verified |

- No page read gives absolute numbers (tokens, messages or hours). - verified as absent on the pages listed
- The five-hour window starts with the first message; the weekly reset is at a fixed time assigned to the account; claude.ai, Claude Code and Claude Desktop share one pool. https://support.claude.com/en/articles/11647753-how-do-usage-and-length-limits-work - verified
- A search result said the former "Max 20x" tier is now called Ultra. - unverified claim (search snippet of support.claude.com)
- Team/Enterprise seats: rolling five-hour and weekly allowance per seat, shared with chat and Cowork. https://code.claude.com/docs/en/costs - verified

### 0.7 (f) What remains uncertain or is not written anywhere

1. Whether a self-built, single-user local program (speaking assistant) driving the unmodified `claude` binary under the user's own subscription counts as "ordinary use of Claude Code". Not written. The legal page refers such questions to sales.
2. Any quantitative definition of "ordinary, individual usage"; any statement on how many unattended hours per day are acceptable.
3. Which regional version of the Consumer Terms applies to the user, and whether a private project without revenue counts as "commercial or business purposes". The fetched version addresses EEA/Switzerland consumers and contains the no-commercial-use sentence.
4. The content of the Agent SDK usage change that was announced and then paused (15 Jun 2026), and whether it will return.
5. Whether `--bare` becoming the default for `-p` will remove subscription authentication from plain `claude -p` in CI.
6. Absolute plan limits.
7. Whether enforcement against automated subscription use has ever been applied to a pattern like scheduled CI runs; nothing on the primary pages.

---

## PART D - Cost and model use

### D.1 Sources and tools (strict format)

**D1. Claude Code headless output (`--output-format json` / `stream-json`)**
- URL: https://code.claude.com/docs/en/headless ; https://code.claude.com/docs/en/agent-sdk/cost-tracking - date 3 Dec 2026
- Licence: not applicable (vendor documentation; the licence of the Claude Code binary was not read) - maturity: current docs, version notes up to v2.1.3xx - verified
- Findings: the JSON result carries `total_cost_usd`, cumulative `usage`, and a per-model map (`modelUsage`: input, output, cache-read and cache-creation tokens, `costUSD`, `costBasis`), plus `session_id`; `total_cost_usd` and `modelUsage` include subagents, `usage` does not; success and error results both carry cost; with `--continue`/`--resume` the figure is the whole conversation, so summing double-counts (since v2.1.277). - verified
- The figures are client-side estimates from a bundled list-price table and "can differ from your actual bill"; the docs say not to base financial decisions on them. - verified
- Under a subscription: `/usage` notes that the session cost figure "isn't relevant for billing purposes" for Pro/Max/Ultra. So `total_cost_usd` in a token-authenticated CI run is an **API-equivalent shadow price**, not money spent. https://code.claude.com/docs/en/costs - verified (shadow-price reading: assumption)
- Fit: the cheapest source for cost per change; already produced by the factory's `claude -p` call. Access needed: subscription or API key (either).

**D2. Claude Code OpenTelemetry export**
- URL: https://code.claude.com/docs/en/monitoring-usage - date 3 Dec 2026 - licence n/a - maturity: documented, tracing part is beta - verified
- Findings: enable with `CLAUDE_CODE_ENABLE_TELEMETRY=1` plus `OTEL_METRICS_EXPORTER` / `OTEL_LOGS_EXPORTER` (otlp, prometheus, console); metrics include `claude_code.cost.usage` (USD), `claude_code.token.usage`, `claude_code.session.count`, `claude_code.commit.count`, `claude_code.pull_request.count`, `claude_code.lines_of_code.count`; events include `claude_code.api_request` with an estimated cost; every signal carries `session.id`; `OTEL_RESOURCE_ATTRIBUTES` adds own keys; repository attributes via `OTEL_METRICS_INCLUDE_REPOSITORY=true`; with `OTEL_LOG_TOOL_DETAILS=1` a `git commit` tool result carries commit SHA and branch; no PR-number attribute is documented; `-p` and Agent SDK sessions can inherit `TRACEPARENT`. - verified
- "Cost metrics are approximations." - verified. The page does not say how subscription plans affect the metrics. - verified as absent
- Fit: useful once several jobs or a local dashboard exist; a work-package or PR id can be attached as a resource attribute per job. Access needed: none beyond the Claude Code login in use; a collector must be run.

**D3. Budget and turn limits of the Claude Code CLI / Agent SDK**
- URL: https://code.claude.com/docs/en/cli-reference ; https://code.claude.com/docs/en/agent-sdk/cost-tracking ; https://code.claude.com/docs/en/agent-sdk/hosting - date 3 Dec 2026 - licence n/a - verified
- Exact flag names today: `--max-turns` (print mode only; no limit by default) and `--max-budget-usd` (print mode only; checked against the client-side estimate; subagent spend counts; spend can pass the cap, so leave headroom; totals restored by `--continue`/`--resume` do not count). SDK options: `maxTurns` / `max_turns`, `maxBudgetUsd` / `max_budget_usd`. Result subtypes include `error_max_turns` and `error_max_budget_usd`. Other controls: `--model`, `--fallback-model` (comma-separated chain), `--effort`. - verified
- A session has no top-level timeout of its own; the docs advise `maxTurns` and, for GitHub Actions, workflow timeouts and concurrency controls. https://code.claude.com/docs/en/agent-sdk/hosting ; https://code.claude.com/docs/en/github-actions - verified
- Under a subscription `--max-budget-usd` still works as a cap on the estimated list-price figure, i.e. a proxy for plan consumption. - assumption (the flag text does not restrict it to API-key use)
- Fit: mandatory guard rails for overnight runs. Access needed: subscription or API key.

**D4. Anthropic API pricing (official)**
- URL: https://platform.claude.com/docs/en/about-claude/pricing - date 3 Dec 2026 - licence n/a - verified
- Per million tokens, input / output (cache hit): Fable 5.2 $8 / $40 ($0.20); Fable 5.1 $10 / $50 ($0.25); Opus 5.5 $4 / $20 ($0.20); Opus 5 and Opus 4.5-4.8 $5 / $25 ($0.50); Sonnet 5.5 $2 / $10 ($0.10); Sonnet 5 $2 / $10 ($0.20); Sonnet 4.6 $3 / $15 ($0.30); Haiku 5.5 $0.10 / $0.50 ($0.01) for prompts up to 100k tokens and $0.50 / $2.50 ($0.05) above; Haiku 4.5 $1 / $5 ($0.10). - verified
- Prompt caching: 5-minute write 1.25x base input, 1-hour write 2x, read 0.1x on most models (0.05x on Opus 5.5 and Sonnet 5.5, 0.025x on Fable 5.1/5.2); pays off after one read (5 min) or two reads (1 h); stacks with batch discount and data residency. - verified
- Batch API: 50% off input and output; not combinable with fast mode; not available for Managed Agents sessions. - verified
- Other: full 1M context at standard price for 4.6+ models except Haiku 5.5; US-only inference 1.1x; fast mode at 2x list on selected models; web search $10 per 1,000 searches; models from 4.7 on use a tokenizer producing about 30% more tokens for the same text; no free tier, minimum credit purchase $5. - verified
- Fit: the price table needed to recompute shadow cost from stored token counts. A speaking assistant that summarises short UI text is a Haiku 5.5 / Sonnet 5.5 workload at cents per session - assumption. Access needed: API key.

**D5. Console spend limits, workspaces, rate limits**
- URL: https://platform.claude.com/docs/en/api/rate-limits - date 3 Dec 2026 - licence n/a - verified
- Tier caps per calendar month: Start $500, Build $1,000, Scale $200,000; an own lower organisation limit can be set in the Console; per-workspace spend and rate limits can be set; a self-set limit returns HTTP 400 `invalid_request_error`, the tier cap returns 429 without `retry-after`; a limit on the default workspace may not stop some usage (playground, Managed Agents, Claude Code signed in with a Console account). - verified
- Organisations linked to an eligible plan move to at least the Start tier. https://platform.claude.com/docs/en/about-claude/api-credits-for-subscribers - verified
- Fit: the only hard money cap; one workspace per purpose (CI, assistant) gives separate caps and reports. Access needed: API key (Console organisation).

**D6. Usage and Cost API / Usage and Cost Analytics API (Admin API)**
- URL: https://platform.claude.com/docs/en/build-with-claude/usage-cost-api - date 3 Dec 2026 - licence n/a - maturity: this endpoint pair is labelled legacy; the Analytics API is recommended for new work - verified
- Findings: usage by model, workspace, API key, service tier in 1m/1h/1d buckets; cost per day in USD by workspace/description; data appears about 30 minutes after a request; needs an Admin API key; an individual Console account cannot create one until an organisation is set up. - verified
- Fit: authoritative figures to reconcile the client-side estimates; a dedicated API key per pipeline gives per-pipeline cost. Access needed: API key plus Admin key. Not usable for subscription usage - assumption (the page covers Console organisations only).

**D7. Usage credits and monthly API credits (subscription-side money controls)**
- URL: https://support.claude.com/en/articles/12429409-extra-usage-for-paid-claude-plans ; https://platform.claude.com/docs/en/about-claude/api-credits-for-subscribers ; https://code.claude.com/docs/en/costs - date 3 Dec 2026 - licence n/a - verified
- Findings: usage credits have a monthly spend limit or "unlimited"; `/usage` shows spend against the limit; `/usage-credits` is unavailable with API-key authentication. Monthly API credits expire each cycle, are spent before purchased credits, never charge the plan when exhausted. - verified
- Fit: for overnight runs keep usage credits off or set a low monthly limit, otherwise a run that passes the plan limit continues at API rates. Access needed: subscription.

**D8. ccusage**
- URL: https://github.com/ryoppippi/ccusage - date 3 Dec 2026 - licence: MIT (repo header) - maturity: 19.7k stars, 3,424 commits, latest release v20.1.2 dated 25 Nov (year not shown on the page), not archived - verified
- Findings: analyses token usage and cost of coding-agent CLIs (Claude Code and others) from local usage data; reports daily, weekly, monthly, per session, per 5-hour block, per project; JSON output; prices from a LiteLLM price file with offline mode and overrides. The page does not state the file format read nor whether an API key is needed. - verified
- That it reads the JSONL transcripts under `~/.claude/projects` and needs no key - assumption (the Claude Code docs confirm transcripts live there: https://code.claude.com/docs/en/agent-sdk/hosting)
- Fit: after-the-fact view of the local machine (the planned command centre), including the 5-hour blocks relevant to plan limits; of little use for ephemeral CI runners unless transcripts are saved as artefacts. Access needed: none.

**D9. LiteLLM (proxy/gateway)**
- URL: https://github.com/BerriAI/litellm - date 3 Dec 2026 - licence: MIT outside `litellm/enterprise/`, which has its own licence (read in https://github.com/BerriAI/litellm/blob/main/LICENSE) - maturity: 64.4k stars, 58,340 commits, release v1.112.1 dated 2 Dec (year not shown), not archived - verified
- Findings: gateway with virtual keys, spend tracking per project/user, guardrails, load balancing; Anthropic `/messages` format supported. The Claude Code docs mention that large enterprises use it to track spend by key, and state it is unaffiliated and not security-audited by Anthropic; Anthropic does not support routing Claude Code to non-Claude models through any gateway. https://code.claude.com/docs/en/costs ; https://code.claude.com/docs/en/llm-gateway - verified
- With only `ANTHROPIC_BASE_URL` set and no gateway credential, the saved claude.ai login stays the active credential and the gateway must forward the OAuth headers. https://code.claude.com/docs/en/llm-gateway - verified
- Fit: budgets per key and per-key spend logs for a single user are possible but add an always-on service; worth it only once more than one consumer of API keys exists. Access needed: API key (provider key held by the proxy). Routing subscription traffic through a self-run proxy is technically described but its standing under "ordinary use" is unclear - assumption.

**D10. Langfuse**
- URL: https://github.com/langfuse/langfuse - date 3 Dec 2026 - licence: MIT except the `ee` folders (repo header and README; the licence of the `ee` folders was not read) - maturity: 38.1k stars, 11,831 commits, release v4.92.0 dated 2 Dec (year not shown), not archived - verified
- Findings: self-hostable (Docker Compose, Helm, Terraform); built on OpenTelemetry with an OTLP endpoint for traces; tracks usage and cost per user, key and model. - verified
- Fit: a possible sink for D2 traces with per-trace cost; heavier than needed for one user. Whether Claude Code's OTel metrics/log events (as opposed to traces) are ingested was not checked - not verified. Access needed: none for the tool; the traced calls use subscription or API key.

**D11. Helicone**
- URL: https://github.com/Helicone/helicone - date 3 Dec 2026 - licence: Apache-2.0 (repo header) - maturity: 6.3k stars, 5,497 commits, latest release tag v2025.08.21-1 dated 21 Aug (tag suggests 2025, so releases look more than a year old), not archived, no maintenance notice on the page - verified
- Findings: proxy-style observability with cost and latency tracking and a model cost API; self-hosting by Docker Compose; quick start uses a Helicone key and credits. - verified
- Fit: similar role to D9/D10; the stale release tag is a risk to check before adoption. Access needed: API key (and a Helicone key for the hosted form).

**D12. Portkey AI Gateway**
- URL: https://github.com/Portkey-AI/gateway - date 3 Dec 2026 - licence: MIT (repo header) - maturity: 13.5k stars, 3,457 commits, latest release v1.15.2 dated 12 Jan (year not shown; a 2.0 pre-release is described), archive status not shown - verified
- Findings: routing, retries, fallbacks, load balancing, guardrails across many providers; provider API keys required; budgets not mentioned; some features are enterprise-only. - verified
- Fit: routing/fallback between providers, not needed while only Claude models are used. Access needed: API key.

**D13. OpenRouter**
- URL: https://openrouter.ai/docs/quickstart - date 3 Dec 2026 - licence: hosted service, no repository licence applicable (the page does not state open-source status) - maturity: not assessed - verified
- Findings: one endpoint for many models with automatic fallback, own API key and credit balance; fees and usage accounting are not described on the page read. - verified
- Fit: only if non-Anthropic models are wanted for the assistant; adds a second provider with its own terms. Access needed: OpenRouter API key (not the Claude subscription).

**D14. anthropics/claude-code-action and anthropics/claude-agent-sdk-python**
- URL: https://github.com/anthropics/claude-code-action (MIT in repo header; 10.2k stars; release v1.0.292 dated 1 Dec, year not shown; not archived) ; https://github.com/anthropics/claude-agent-sdk-python (MIT in repo header, use also governed by the Commercial Terms per README; 8.7k stars; not archived) - date 3 Dec 2026 - verified
- Fit: the action is an alternative to starting `claude -p` by hand in the workflow and accepts `claude_code_oauth_token`; the Python SDK gives typed access to `total_cost_usd`, `model_usage` and `max_budget_usd` from the factory's own language. Access needed: subscription token or API key for the action; the SDK documents API key only, while the help centre says a plan login also works and draws on plan limits (see 0.3).

### D.2 Does a cost figure mean anything under a subscription?

- Money actually paid is the flat plan price until usage credits are drawn; then standard API rates apply. https://support.claude.com/en/articles/12429409-extra-usage-for-paid-claude-plans - verified
- The dollar figure Claude Code reports is computed locally from token counts at list price. https://code.claude.com/docs/en/costs - verified
- Therefore under a subscription the figure is (a) a comparable measure of effort between changes, (b) an estimate of what the same change would cost on an API key, and (c) a rough indicator of how fast the plan allowance is consumed; it is not a bill. - assumption
- The weighting Anthropic uses to count requests against plan limits is not published, so (c) is only indicative. - assumption (no page read gives the formula)

### D.3 Measuring cost per change (per pull request / per task)

| Approach | How | Access needed | Marker |
|---|---|---|---|
| A. Result record per run | Run `claude -p ... --output-format json`; store `session_id`, `total_cost_usd`, the per-model token map, result subtype, and the factory's own ids (work package, branch, PR number, commit SHA, workflow run id) in one line of a ledger; one fresh session per change so no double counting from `--resume` | subscription or API key | fields verified (https://code.claude.com/docs/en/headless ; https://code.claude.com/docs/en/agent-sdk/cost-tracking); the ledger design is an assumption |
| B. Recompute from tokens | Keep token counts per model and apply the official price table later, so price changes and the list-price drift of the bundled table do not distort history | none beyond A | assumption, based on https://platform.claude.com/docs/en/about-claude/pricing |
| C. OpenTelemetry | Set `OTEL_RESOURCE_ATTRIBUTES` per job with the work-package / PR id; sum `claude_code.cost.usage` and `claude_code.token.usage` by that attribute or by `session.id` | subscription or API key, plus a collector | verified that custom attributes and `session.id` exist (https://code.claude.com/docs/en/monitoring-usage); the per-PR recipe is an assumption |
| D. One API key or workspace per pipeline | Read authoritative usage and cost per key/workspace from the Console or the Admin API; divide by merged PRs in the period | API key (+ Admin key) | verified capability (https://platform.claude.com/docs/en/build-with-claude/usage-cost-api); per-PR attribution is only an average - assumption |
| E. Local log readers | ccusage per session / per project on the local machine | none | verified reports (https://github.com/ryoppippi/ccusage); mapping session to PR is manual - assumption |
| F. Full cost of a change | Add GitHub Actions minutes and reruns/review rounds to the model figure; a change with three attempts costs the sum of all sessions | none | the docs name Actions minutes as the second cost (https://code.claude.com/docs/en/github-actions - verified); the formula is an assumption |

Not verified: a `num_turns` field and duration field names in the JSON result were not seen on the pages read (only `duration_api_ms` is mentioned in the cost-tracking page); check the SDK type reference before relying on them.

### D.4 Recommendations with the access each one needs

1. Keep the current CI path (subscription token as repository secret, own repository, single user): documented. Add `--max-turns`, `--max-budget-usd`, a workflow `timeout-minutes` and a concurrency group to every unattended job. **Access: subscription.** (assumption built on verified flags)
2. Make sure no `ANTHROPIC_API_KEY` is present in the job environment by accident, because it outranks the OAuth token in `-p` mode and would bill per token. **Access: subscription.** (verified precedence)
3. Do not pass `--bare` in token-authenticated jobs, and re-check the `-p` default at each Claude Code upgrade. **Access: subscription.** (verified)
4. Record the JSON result of every run in a ledger keyed by work package / PR (approach A + B) and label the figure "API-equivalent estimate". **Access: none extra.** (assumption)
5. For overnight runs: decide deliberately whether usage credits are on; if on, set a monthly spend limit; note the one-year token lifetime and renewal. **Access: subscription.** (verified mechanisms)
6. For the speaking assistant of the command centre, prefer an API key in a dedicated Console workspace with its own spend limit, small model, prompt caching for the stable system prompt. On Max the $100 monthly API credit would likely cover it; on Pro it costs extra (minimum purchase $5). **Access: API key.** (assumption built on verified prices and credit rules)
7. If the assistant is nevertheless built on the subscription, restrict it to starting the unmodified `claude` binary under the user's own login on the user's own machine, never to extracting or forwarding the token, and record the open question 0.7(1) as a risk. **Access: subscription.** (assumption)
8. Gateways (LiteLLM, Portkey, Helicone, OpenRouter) and Langfuse are not needed for one user with one provider; revisit only if several keys, several models/providers or a team appear. **Access: API key.** (assumption)

---

## Uncertain / not verified

- Legal pages (Consumer Terms, Commercial Terms, Usage Policy), help-centre articles, the pricing page for plans and all GitHub pages were read through a digest produced by the fetch tool, not as raw text; exact wording and section numbers need a human re-read. The Consumer Terms digest reported the version for consumers resident in the EEA or Switzerland (effective 8 Oct 2025); whether other regional versions differ was not checked.
- Whether a self-built single-user speaking assistant on the subscription is "ordinary use of Claude Code": not written anywhere read.
- No numeric definition of "ordinary, individual usage"; no absolute plan limits published.
- Whether a private project without revenue is "commercial or business" use under the Consumer Terms: not addressed.
- Content and future of the paused Agent SDK usage change (15 Jun 2026): not stated.
- "Max 20x is now called Ultra": search snippet only (unverified claim).
- Release years: GitHub release pages showed day and month without a year; "2026" for ccusage, LiteLLM, Langfuse, claude-code-action and Portkey is an assumption; the Helicone tag name suggests August 2025.
- Latest release of claude-agent-sdk-python: not shown on the page read.
- Licence of the Langfuse `ee` folders and of `litellm/enterprise/`: not read. Licence of the Claude Code binary itself: not read.
- ccusage: file format read and "no API key needed" are assumptions; the repo page did not state them.
- OpenRouter fees, open-source status and usage accounting: not on the page read.
- Portkey archive status: not shown; open-source vs enterprise boundary is changing (2.0 pre-release).
- Workspaces page (https://platform.claude.com/docs/en/build-with-claude/workspaces) was fetched but too large to read in full; workspace limits were verified on the rate-limits page instead.
- The Claude Code monitoring page is about 187,000 characters; the first 100,000 were digested and the rest only searched for cost-related lines. Details of individual event attributes (for example the exact attribute list of `claude_code.api_request`) were not read.
- JSON result fields other than `total_cost_usd`, `usage`, `modelUsage`, `session_id`, `result`, `structured_output`, `permission_denials`, `duration_api_ms` (e.g. `num_turns`, `duration_ms`): not seen today.
- How plan consumption is weighted per model/token under a subscription: not published on any page read.
- Whether `--max-budget-usd` is enforced identically under subscription authentication: inferred, not stated.
- Whether Admin/usage APIs can report subscription usage: inferred no; not stated explicitly.
