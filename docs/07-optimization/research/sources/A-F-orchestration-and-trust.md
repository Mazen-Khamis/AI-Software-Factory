# Technology scouting: Area A (agent orchestration) and Area F (verification and trust)

> Working notes of the technology scouting of 3 Dec 2026. **Research, not reviewed; proposals for the optimization backlog.** Written by a research agent from public pages; nothing was cloned, installed or run. The pages were read through a tool that extracts text, so wording was not always seen character by character. Kept as the source of [../A-landscape.md](../A-landscape.md) and [../B-ranking.md](../B-ranking.md).

All pages were checked on **3 Dec 2026**. Method: public web pages only, read through a fetch tool that returns a summary of each page; nothing was cloned, installed or run.

Markers used on every claim:

- **verified** = read today on the project's own repository or documentation page (URL given).
- **unverified claim** = a secondary source or a search snippet says so.
- **assumption** = inference or training knowledge, not confirmed today.

General caveat on maturity data: GitHub release pages often show day and month without the year. Where the year is not shown, this is stated, and "2026" is then an assumption. Star counts are rounded as displayed.

---

## AREA A — Agent orchestration

### A1. Claude Code subagents (definition format, scopes, isolation)

- URL: https://code.claude.com/docs/en/sub-agents — checked 3 Dec 2026
- Licence: proprietary product; documentation page (no open-source licence applies). Maturity: shipping product, docs refer to CLI versions 2.1.2xx–2.1.3xx. (verified)
- Subagents are Markdown files with YAML frontmatter; only `name` and `description` are required. Fields include `tools`, `disallowedTools`, `model`, `permissionMode`, `isolation: worktree`, `skills`, `mcpServers`, `hooks`, `maxTurns`, `memory`, `effort`, `omitClaudeMd`. (verified)
- Definition locations, highest priority first: managed settings; `--agents` CLI flag (current session only); project `.claude/agents/`; user `~/.claude/agents/`; plugin `agents/` directory. On a name collision the higher priority wins. (verified)
- Each subagent has its own context window and system prompt and does not see the parent conversation; only its final message returns. A "fork" is the exception and inherits the conversation. (verified)
- Subagents can spawn subagents by default, up to three layers; `CLAUDE_CODE_MAX_SUBAGENT_SPAWN_DEPTH=1` disables nesting; omitting `Agent` from `tools` also prevents it. (verified)
- Plugin-provided subagents ignore `hooks`, `mcpServers` and `permissionMode` for security reasons, and are named `<plugin>:<name>`. (verified)
- Fit: matches the planned "several agent roles" directly, and the per-role tool allowlist supports "agents propose, the core decides".
- Main risk: context isolation is not a security boundary. Subagents of one session share the same checkout, the same job token and the same file system (assumption, consistent with the sandboxing page in A11, which says reads are allowed across most of the machine by default). A role that must not see another role's tests or secrets needs a separate job or checkout, not just a separate subagent.

### A2. Central agent definitions without copying them into each repository

- URLs (all checked 3 Dec 2026): https://code.claude.com/docs/en/sub-agents , https://code.claude.com/docs/en/cli-reference , https://code.claude.com/docs/en/plugins/org.md , https://code.claude.com/docs/en/plugins/loading.md , https://code.claude.com/docs/en/plugin-marketplaces , https://code.claude.com/docs/en/plugins-reference , https://code.claude.com/docs/en/settings
- Licence/maturity: as A1.
- Options found, from least to most machinery:
  1. **`--agents`**: takes a JSON object keyed by agent name (`description`, `prompt`, `tools`, `model`, other frontmatter keys); in non-interactive mode (v2.1.281+) it also accepts a path to a JSON file. Session only, and it outranks project and user definitions. (verified, sub-agents page)
  2. **`--plugin-dir`**: loads a plugin from a directory or `.zip` for this session only; the flag can be repeated; a `--plugin-url` flag fetches a `.zip` archive for one session. Such plugins load in place, are never copied, and carry the id `<name>@inline`. (verified, cli-reference and loading pages)
  3. **User scope**: `~/.claude/agents/` applies to all projects of one user on one machine. (verified)
  4. **Marketplace + plugin**: a marketplace is a repository with `.claude-plugin/marketplace.json`; plugin sources can be a relative path, `github`, `git-subdir`, `url`, `archive`, `npm` or `command`; git-based sources can be pinned to a `ref` or `sha`. A project then only needs `extraKnownMarketplaces` and `enabledPlugins` in `.claude/settings.json`, not the plugin files. (verified, plugin-marketplaces and org pages)
  5. **Managed settings**: `extraKnownMarketplaces` + `enabledPlugins` in managed settings force-install plugins on every machine; delivery by server-managed settings, MDM, or a `managed-settings.json` file at a system path. (verified, org and settings pages)
- Behaviour relevant to headless CI runs:
  - Repository-declared `extraKnownMarketplaces` apply in `-p` runs only in a folder whose trust was already accepted (or whose trust flag is set in `~/.claude.json`); `enabledPlugins` in a repository does not by itself install the plugin. (verified, org page)
  - In `-p`/CI runs plugins install in the background and may be missing on the first turn; `CLAUDE_CODE_SYNC_PLUGIN_INSTALL=1` makes the run wait. (verified, org page)
  - A read-only "seed" directory (`CLAUDE_CODE_PLUGIN_SEED_DIR`) can pre-populate marketplaces and plugin caches for containers and CI; a private marketplace in another repository needs its own token because the default workflow token only reaches the workflow's repository. (verified, org page)
  - `claude -p --output-format stream-json --verbose` lists loaded plugins in the `init` event, which gives a machine-readable record of what was actually loaded. (verified, org page)
  - Version: a plugin's computed version is the manifest `version`, else the marketplace entry `version`, else the 12-character commit SHA for git sources; a pinned manifest version keeps users on the cached copy until it changes. (verified, loading page)
  - `disableSideloadFlags` (managed only) rejects `--plugin-dir`, `--plugin-url` and `--agents`; `strictPluginOnlyCustomization` (managed only) blocks skills, agents, hooks and MCP servers from user and project sources. (verified, org page)
- Fit: option 1 or 2 fits the stated principle best. The factory tool can keep the role definitions in its own central repository or package and pass them per run, so no project repository holds a copy; the tool can hash the file it passed and write that hash into the signed step record (assumption about the design, not a documented feature).
- Main risk: a project repository can still add its own `.claude/agents/` and settings; `--agents` only wins on a name collision. Blocking project-level customisation is a managed-settings feature aimed at organisations. Whether `--setting-sources` or a bare mode is enough to ignore project-level agent files in a headless run was **not verified** (the `--setting-sources` flag exists and takes `user`, `project`, `local`; verified on the cli-reference page, but its effect on `.claude/agents/` was not read).

### A3. Claude Agent SDK (programmatic subagents)

- URL: https://code.claude.com/docs/en/agent-sdk/subagents (the old platform.claude.com URL redirects here) — checked 3 Dec 2026
- Licence: not read today (not verified). Maturity: docs mention Python SDK v0.2.127 and TypeScript SDK v0.3.2xx, so pre-1.0 version numbers. (verified for the version numbers on the page)
- Subagents can be passed programmatically through the `agents` option as `AgentDefinition` objects (`description`, `prompt`, `tools`, `disallowedTools`, `model`, `skills`, `mcpServers`, `maxTurns`, `permissionMode`, more); programmatic agents override filesystem agents of the same name; the page calls the programmatic route the recommended one for SDK applications. (verified)
- A non-fork subagent receives only its own system prompt, the delegation prompt, project CLAUDE.md (via setting sources) and tool definitions. (verified)
- Limits: depth (`CLAUDE_CODE_MAX_SUBAGENT_SPAWN_DEPTH`, default 3), concurrency (`CLAUDE_CODE_MAX_CONCURRENT_SUBAGENTS`), spend (`max_budget_usd` in Python). (verified)
- The harness scans a subagent's final message for instruction-shaped patterns (imitated control tags, turn markers) and neutralises or flags them before the parent reads it (v2.1.210+). (verified)
- Fit: a Python CLI can define roles in code, in one place, with a budget cap per task. This is the closest match to "defined centrally, used per project".
- Main risk: pre-1.0 SDK with frequent version-gated behaviour; the Python `AgentDefinition` lacks some TypeScript fields (page states this for `omitClaudeMd` and `autoCompactWindow`, verified).

### A4. claude-code-action (Claude Code in GitHub Actions)

- URLs: https://github.com/anthropics/claude-code-action , https://github.com/anthropics/claude-code-action/blob/main/action.yml — checked 3 Dec 2026
- Licence: MIT (verified, repository header). Maturity: about 10.2k stars, not archived, latest release tag `v1` published 26 Aug (year not shown on the page). (verified)
- Inputs include `claude_args` (passed to the CLI), `settings` (JSON string or file path), `plugins` (newline-separated plugin names) and `plugin_marketplaces` (newline-separated git URLs). (verified, action.yml)
- `show_full_output` prints full JSON output including tool results and is described as able to expose secrets in public logs. (verified)
- When `allowed_non_write_users` is set, the action runs subprocess isolation (bubblewrap and socat on Linux) and scrubs secrets from subprocess environments. (verified)
- Fit: central role definitions can reach a job through `claude_args` (`--agents <file>`), or through `plugin_marketplaces` + `plugins`, without files in the project repository.
- Main risk: a marketplace given by git URL follows a branch unless the entry pins a `ref`/`sha`; the action itself should be pinned by commit SHA (see F12).

### A5. LangGraph

- URLs: https://github.com/langchain-ai/langgraph , https://github.com/langchain-ai/langgraph/releases — checked 3 Dec 2026
- Licence: MIT (verified). Maturity: about 45.7k stars, not archived; latest core release 1.2.25 dated 01 Dec, so past 1.0 (verified; year not shown).
- Self-description: a low-level orchestration framework for stateful agents. (verified)
- Fit: graph-with-checkpoints model suits long-running, resumable multi-role workflows; for a tool that already keeps state as signed records in git, it would duplicate the state store (assumption).
- Main risk: a second source of truth for state next to the repository; very fast release cadence.

### A6. CrewAI

- URLs: https://github.com/crewAIInc/crewAI , https://github.com/crewAIInc/crewAI/releases/latest — checked 3 Dec 2026
- Licence: MIT (verified). Maturity: about 61.4k stars, not archived; latest release 1.15.48 dated 2 Dec, past 1.0 (verified; year not shown).
- Self-description: a framework for orchestrating role-playing autonomous agents. (verified)
- Fit: role/crew vocabulary matches "manager and specialists", but agent autonomy is the default, which runs against "the core decides" (assumption).
- Main risk: orchestration decisions move into prompts and are hard to audit.

### A7. Microsoft Agent Framework (successor of AutoGen)

- URLs: https://github.com/microsoft/agent-framework , https://github.com/microsoft/agent-framework/releases , https://github.com/microsoft/autogen — checked 3 Dec 2026
- Licence: MIT for Agent Framework (verified); AutoGen code MIT, docs CC-BY-4.0 (verified).
- Maturity: Agent Framework latest Python release `python-1.26.0` (13 Nov 2026) and `dotnet-1.28.0` (06 Nov 2026), past 1.0, not archived (verified). The star count returned for this repository ("about 119") is implausible and is treated as **not verified**.
- AutoGen: the repository page states it was archived by the owner on 20 Nov 2026, is read-only, receives no bug or security fixes, and points new users to Microsoft Agent Framework; about 62k stars. (verified)
- Agent Framework describes itself as a framework for building, orchestrating and deploying agents and multi-agent workflows in Python and .NET, and links migration guides from AutoGen and Semantic Kernel. (verified)
- Fit: low. It is a general application framework, not a wrapper around Claude Code (assumption).
- Main risk: anything still built on AutoGen is now unmaintained.

### A8. OpenAI Agents SDK (Python)

- URLs: https://github.com/openai/openai-agents-python , https://github.com/openai/openai-agents-python/releases/latest — checked 3 Dec 2026
- Licence: MIT (verified). Maturity: about 31.0k stars, not archived, latest v0.26.2 published 01 Dec 2026, pre-1.0 (verified).
- Core concepts: handoffs (delegation between agents), guardrails (input/output checks), sessions (history), tracing. (verified)
- Fit: its handoff and guardrail concepts are a useful reference model for role boundaries; the tool itself is tied to a different vendor's models by default (assumption).
- Main risk: pre-1.0 API; not designed around Claude Code.

### A9. OpenHands

- URLs: https://github.com/OpenHands/OpenHands , https://github.com/OpenHands/OpenHands/releases/latest — checked 3 Dec 2026
- Licence: MIT on the repository page (verified); whether an enterprise sub-directory has a different licence was not visible today (not verified).
- Maturity: about 94.8k stars, not archived, latest v1.48.0 published 2 Dec 2026 (verified).
- Self-description: a self-hosted control centre for coding agents and automations. By default the agent server runs on the local machine with full file-system access; Docker options run it in a container or run each conversation in its own container. (verified)
- Fit: an alternative runtime rather than a component; relevant as a reference for per-conversation container isolation.
- Main risk: default mode is unsandboxed; adopting it would replace, not extend, the existing design.

### A10. Orchestrator–worker pattern as documented by the vendor

- URLs: https://www.anthropic.com/engineering/multi-agent-research-system , https://www.anthropic.com/engineering/building-effective-agents (published 19 Dec 2024) — checked 3 Dec 2026
- Licence/maturity: engineering articles, not software.
- A lead agent plans, spawns parallel subagents with separate context windows, then synthesises; multi-agent runs used about 15 times the tokens of a chat interaction against about 4 times for a single agent. (verified)
- Each delegation needs an objective, an output format, guidance on tools and sources, and explicit task boundaries; vague delegation caused duplicated work and gaps. (verified)
- The article says tasks with shared context or many dependencies between agents fit poorly, and that most coding work has fewer parallelisable subtasks than research. (verified)
- The older article separates workflows (predefined code paths) from agents (model-directed) and advises the simplest solution that works. (verified)
- The Agent SDK page adds a vendor note that Claude Opus 5 delegates to subagents more readily, so depth, concurrency and spend limits matter. (verified, URL in A3)
- Fit: supports a design in which the Python core is the orchestrator (a workflow in the vendor's terms) and each role is a single bounded agent run, rather than a model-led manager agent.
- Main risk: token cost and coordination errors grow quickly once agents delegate to agents.

### A11. Isolation per project: sandbox, worktrees, job permissions

- URLs: https://code.claude.com/docs/en/sandboxing , https://github.com/anthropics/sandbox-runtime , https://www.anthropic.com/engineering/claude-code-sandboxing (published 20 Oct 2025) , https://docs.github.com/en/actions/reference/security/secure-use — checked 3 Dec 2026
- sandbox-runtime: Apache-2.0, about 7.4k stars, not archived, labelled a beta research preview, versions up to 0.0.79 mentioned (pre-1.0); macOS via `sandbox-exec`, Linux via bubblewrap, Windows marked alpha. (verified, repository page)
- Claude Code sandbox: off by default; writes limited to the working directory and a temp directory; reads allowed across most of the machine, including credential files such as `~/.ssh`, unless denied; network only through a local proxy with a domain allowlist that starts empty. (verified, sandboxing page)
- It covers shell commands and their children only; built-in file and web tools, MCP servers and hooks run outside it. Native Windows runs commands unsandboxed; WSL2 is needed for the sandbox. (verified)
- The vendor article argues that both file-system and network isolation are needed together, and describes a proxy that keeps git credentials outside the sandbox in the cloud product. (verified)
- Subagent `isolation: worktree` runs a subagent in a temporary git worktree. (verified, URL in A1)
- GitHub's guidance: default the `GITHUB_TOKEN` to read-only and raise permissions per job; pin third-party actions to a full commit SHA; pass untrusted values through environment variables; avoid `pull_request_target` unless necessary and never check out untrusted code in a privileged workflow. (verified)
- Fit: the existing read-only job is already the strongest barrier listed here. For several roles, one job per role with its own `permissions:` block and its own checkout gives a real barrier; worktrees only prevent edit collisions (assumption).
- Main risk: on the human's Windows machine there is no native sandbox, and the default read policy exposes key files to any local agent run.

### A12. Canary tests for isolation and prompt-injection test suites

- Canarytokens — https://github.com/thinkst/canarytokens , https://github.com/thinkst/canarytokens/blob/master/LICENSE , https://docs.canarytokens.org/guide/ — checked 3 Dec 2026. Licence: GPL v3 with project-specific exceptions (verified, LICENSE file). About 2.3k stars, no releases shown, not archived; self-hosting by Docker is documented; the hosted service is described as free. (verified). Token types include AWS API keys, DNS, HTTP, Kubeconfig, "Sensitive Command" and an "MCP Configuration" token. (verified, guide page)
- garak — https://github.com/NVIDIA/garak — Apache-2.0, about 10.3k stars, not archived; an LLM vulnerability scanner with probes named promptinject, latentinjection and encoding. (verified). Release tag and date not shown (not verified).
- promptfoo — https://github.com/promptfoo/promptfoo — MIT, about 27.9k stars, not archived; evaluation and red-teaming CLI with CI integration; the page states it is now part of OpenAI and stays MIT-licensed. (verified)
- AgentDojo — https://github.com/ethz-spylab/agentdojo — MIT, about 1.1k stars, not archived; an environment to evaluate attacks and defences for tool-using agents. (verified)
- Fit: for this project a home-made canary test is enough: plant a unique random string in the area the builder role must not see (for example the acceptance tests' location or a dummy secret), then fail the gate if the string appears in the agent's transcript, diff, artefacts or logs (assumption; no off-the-shelf tool for this exact check was found). A network-triggered token (DNS/HTTP/AWS key) adds detection of exfiltration attempts.
- Main risk: a canary proves a leak, never the absence of one; hosted tokens send an alert through a third party, and the GPL licence matters if the server is embedded rather than used as a service.

### Note: third-party orchestrators for Claude Code (not individually verified)

A web search (3 Dec 2026) listed several small projects that run parallel Claude Code agents in git worktrees (names such as Crew, Code Conductor, SwarmGit, Parallel Code, Orca, Orchestra, claude-code-orchestrator on PyPI) and a vendor feature called agent teams — all **unverified claims** from search results (for example https://www.augmentcode.com/tools/open-source-agent-orchestrators and https://github.com/pikehouse/crew ); no repository of these was opened, so licence and maturity are unknown. The cli-reference page links an "agent teams" documentation page, so the feature exists (verified that the link exists; content not read).

---

## AREA F — Verification and trust

### F1. ssh-agent with key lifetime, and `ssh-keygen -Y sign` through the agent

- URLs: https://man.openbsd.org/ssh-add (page dated 16 Sep 2026) , https://man.openbsd.org/ssh-keygen (30 Oct 2026) , https://man.openbsd.org/ssh-agent (30 Oct 2026) — checked 3 Dec 2026
- Licence: OpenSSH is BSD-style (assumption; licence file not read today). Maturity: long-established; current manual pages.
- `ssh-add -t life` sets a maximum lifetime for the identities being added; `ssh-agent -t` sets a default lifetime, which `ssh-add` overrides; without it keys stay forever. (verified)
- `ssh-add -c` requires confirmation before each use, performed by ssh-askpass, where exit status zero means yes. (verified)
- `ssh-add -x` / `-X` lock and unlock the agent with a password; `-D` removes all identities. (verified)
- `ssh-keygen -Y sign` takes the key with `-f`, which may be a private key or a public key whose private half is held by ssh-agent; the namespace `-n` is mandatory; default hash is sha512. (verified)
- `ssh-keygen -Y verify` needs the allowed-signers file, the signer identity, the namespace and the signature; allowed-signers entries can restrict `namespaces` and carry `valid-after` / `valid-before`; `-O verify-time` fixes the time of validation. (verified)
- So the documented "unlock once, sign several times" route is: `ssh-add -t <duration> <key>` (passphrase asked once), then `ssh-keygen -Y sign -f <key>.pub -n <namespace>` per record. Documented limits: a time limit (`-t`) and, optionally, a per-use confirmation (`-c`). No documented limit on the number of signatures or on which namespaces an agent key may sign was found (assumption that none exists).
- Fit: direct fit for "human key unlocked once per session"; separate namespaces for approvals and for the policy file keep the two signature kinds from being confused.
- Main risk: while the key is in the agent, any process of the same user can ask for signatures without the human noticing, unless `-c` is used; an agent on the same machine as a coding agent is exactly that situation.

### F2. Windows OpenSSH agent behaviour

- URLs: https://learn.microsoft.com/en-us/windows-server/administration/openssh/openssh_keymanagement (ms.date 3 Oct 2025, updated 21 Apr 2026) , https://github.com/PowerShell/Win32-OpenSSH/issues/2438 , https://github.com/PowerShell/Win32-OpenSSH/issues/1902 — checked 3 Dec 2026
- Licence: not read today. Maturity: ships with Windows as an optional service.
- The agent is a Windows service, disabled by default; the documentation sets it to start automatically and says it stores private keys in a Windows security context tied to the user account. (verified)
- The same page recommends backing up the private key and deleting it from the local system after adding it to the agent, which implies the agent keeps keys persistently. (verified for the recommendation; persistence across reboot is an assumption drawn from it and from training knowledge)
- Issue #2438 (opened 8 May 2026) reports that `ssh-add -t <seconds>` fails on Windows OpenSSH with an "agent refused operation" message while adding without `-t` works; it was closed on 11 May 2026 as a duplicate of #1902. (verified that the issue says this; the behaviour itself was not tested)
- Issue #1902 "Support ssh agent restrictions" has been open since 4 Mar 2022 and sits in a "vNext" milestone. (verified)
- Nothing was found on `ssh-add -c` support on Windows. (not verified)
- Fit: this is the main obstacle for the next stage if approvals are signed on native Windows: the documented lifetime mechanism appears unavailable there, and keys persist until removed.
- Main risk: a "session" that never ends. Workarounds are assumptions: remove the key explicitly at session end (`ssh-add -d`), run the signing step inside Linux (WSL2 or a container) with the upstream agent, or use a hardware key (F3).

### F3. FIDO2 hardware keys (`ed25519-sk`, `ecdsa-sk`)

- URLs: https://man.openbsd.org/ssh-keygen , https://man.openbsd.org/ssh-agent , https://man.openbsd.org/ssh-add — checked 3 Dec 2026
- Signatures with FIDO keys require user presence (touch) by default; `no-touch-required` set at key generation removes that; `verify-required` demands user verification such as a PIN; `resident` keys can be loaded from the authenticator with `ssh-add -K`. (verified)
- By default ssh-agent refuses FIDO signing unless the key's application string starts with `ssh:` and the data looks like an SSH authentication or an ssh-keygen signature request. (verified) So `-Y sign` through the agent is an expected use.
- The manual does not spell out "one touch per `-Y sign` call". (not verified; assumption that each signature needs a touch)
- Support for `sk-` keys in the Windows build of OpenSSH was not confirmed today; the project wiki page for FIDO returned only navigation. (not verified)
- Fit: gives a per-approval physical act with no passphrase typing, which is a different trade-off from "unlock once": less convenient than a session, but an agent on the same machine cannot sign silently.
- Main risk: cost and loss of the token; Windows support unconfirmed.

### F4. gitsign (Sigstore keyless signing for git)

- URLs: https://github.com/sigstore/gitsign , https://github.com/sigstore/gitsign/blob/main/LICENSE , https://github.com/sigstore/gitsign/releases/latest — checked 3 Dec 2026
- Licence: Apache-2.0 (verified, LICENSE file). Maturity: about 1.1k stars, not archived, latest v0.18.0 published 20 Oct (year not shown), pre-1.0. (verified)
- Identity comes from an OIDC browser sign-in that yields a short-lived certificate; a credential cache keeps credentials for the certificate lifetime, about 10 minutes on the public instance. (verified)
- Verification needs `gitsign verify` with the certificate identity and the OIDC issuer; `git verify-commit` alone checks only cryptographic integrity. Signing needs internet access. GitHub does not show these commits as verified. (verified)
- Fit: weak for approvals. The session is tied to a web login and about ten minutes, and the identity is an e-mail account at an identity provider rather than a key the owner controls.
- Main risk: dependency on public infrastructure and on the security of the login account; signer e-mail is written to a public transparency log (assumption for the last point).

### F5. age and minisign as alternatives

- age — https://github.com/FiloSottile/age — BSD-3-Clause, about 24.6k stars, not archived, v1.4.0 mentioned. The page describes an encryption tool with passphrase support and a YubiKey plugin; signing is not offered. (verified)
- minisign — https://github.com/jedisct1/minisign , https://github.com/jedisct1/minisign/releases/latest — ISC, about 2.9k stars, not archived, latest tag 0.12 dated 15 Jan (year not shown). Ed25519 file signatures, password-protected secret key, verified "trusted comments"; no agent or unlock-once mechanism is mentioned. (verified)
- Fit: neither improves on SSH signatures here. age does not sign; minisign would ask for the password on every signature unless the key is stored unprotected.
- Main risk: a second key format and trust file next to the existing allowed-signers set-up.

### F6. Open Policy Agent (Rego), Conftest, regorus

- OPA — https://github.com/open-policy-agent/opa , https://github.com/open-policy-agent/opa/releases/latest , https://www.openpolicyagent.org/docs/management-bundles — checked 3 Dec 2026. Apache-2.0, about 12.6k stars, CNCF graduated, latest v1.23.0 dated 26 Nov (year not shown). Integration by REST API, Go SDK and the CLI. (verified)
- Signed bundles: a bundle may carry `.signatures.json` with a JWT listing each file's name and hash; signing by `opa sign` or `opa build --signing-key`; verification with `--verification-key`; if verification fails the new bundle is not activated. (verified)
- Conftest — https://github.com/open-policy-agent/conftest , LICENSE at https://github.com/open-policy-agent/conftest/blob/master/LICENSE — Apache-2.0, about 3.3k stars, a command-line tool that tests structured configuration files against Rego policies; no server. (verified)
- regorus — https://github.com/microsoft/regorus , LICENSE at https://github.com/microsoft/regorus/blob/main/LICENSE — MIT (with some files under other licences), about 378 stars, a Rego interpreter in Rust with Python bindings built by pyo3/maturin; the page says bindings are not published to package repositories, and that it is mostly compliant with OPA v1.2.0 with some built-ins unsupported. (verified)
- Embeddable in Python without a server: not natively. The routes are calling the `opa` binary (`opa eval`, assumption; not read on a primary page today), Conftest as a binary, or building regorus bindings yourself. (assumption apart from the regorus statement)
- Fit: Rego is the most widely used policy language and has a native signing format, but it adds a Go binary to a one-command Python installer.
- Main risk: a new language and a binary dependency for what may be a dozen rules; the JWT-based bundle signature is a second signature scheme beside SSH signatures.

### F7. Cedar and cedarpy

- Cedar — https://github.com/cedar-policy/cedar , https://github.com/cedar-policy/cedar/releases/latest — Apache-2.0, about 1.9k stars, written in Rust, not archived; the newest release tag on the page is `cedar-policy-symcc-v0.9.1` (25 Nov, year not shown), which is a sub-crate, so the current core version was not established. (verified for what the pages show)
- cedarpy — https://github.com/k9securityio/cedar-py — Apache-2.0, about 70 stars, Python bindings to the Rust engine, PyPI package `cedarpy`, v4.12.2 wrapping Cedar v4.12.0; the page says it is not officially supported by the Cedar team. (verified)
- Cedar has no signing format of its own (assumption); a policy file would be signed like any other file (F1) or attested (F10).
- Fit: the principal–action–resource model with schema validation maps well to "who may approve what under which evidence", and it runs in-process in Python.
- Main risk: the Python binding is a small community project with one maintainer organisation; a compiled wheel must exist for the installer's platforms (not verified which platforms are covered).

### F8. CUE

- URLs: https://github.com/cue-lang/cue , https://github.com/cue-lang/cue/releases/latest — checked 3 Dec 2026
- Licence: Apache-2.0, about 6.3k stars, not archived, latest v0.18.0 dated 24 Nov (year not shown), pre-1.0. (verified)
- A language for validating and defining configuration; Python support is not mentioned on the repository page. (verified)
- Fit: good for validating the shape of a policy or record file, not for approval decisions; the existing JSON records could be validated with a JSON Schema library instead (assumption).
- Main risk: Go binary, pre-1.0, and no Python embedding found.

### F9. in-toto (layouts) and the in-toto attestation framework

- in-toto — https://github.com/in-toto/in-toto , LICENSE at https://github.com/in-toto/in-toto/blob/develop/LICENSE , https://github.com/in-toto/in-toto/releases/latest — Apache-2.0, about 1.1k stars, installable from PyPI (`in-toto`); latest release tag v3.1.0 (titled "v3.1.0-rc"), 04 May, year not shown. (verified). CNCF status not stated on the page (not verified).
- A layout is written and signed by the project owner and lists the supply-chain steps and who may perform each; each performer produces signed link metadata; `in-toto-verify` checks signatures, expiry, steps, commands and artefacts against the layout and the owner's public keys. (verified)
- Attestation framework — https://github.com/in-toto/attestation , https://github.com/in-toto/attestation/tree/main/spec/predicates — about 404 stars, spec v1, bindings for Go, Python, Rust, Java (Go most mature). Vetted predicates include SLSA Provenance, SLSA Verification Summary, Test Result, Simple Verification Result, Link, Release, SPDX, CycloneDX. (verified). Licence not shown on the page (not verified).
- Fit: a layout is, in effect, "approval by signed policy" already specified: a signed, versioned, expiring file that says which key may perform which step. It is pure Python and needs no server. The Test Result predicate is a ready-made schema for the verification workflow's result.
- Main risk: the layout format assumes its own key and metadata formats; mapping the existing SSH-signed JSON records onto it may cost more than borrowing the idea. The newest release being labelled a release candidate since May suggests a slow release pace (assumption).

### F10. SLSA, GitHub artifact attestations, `gh attestation verify`

- URLs: https://slsa.dev/spec/v1.2/ , https://docs.github.com/en/actions/concepts/security/artifact-attestations , https://docs.github.com/en/actions/how-tos/secure-your-work/use-artifact-attestations/use-artifact-attestations , https://cli.github.com/manual/gh_attestation_verify — checked 3 Dec 2026
- SLSA v1.2 has status "Approved" and names a Build track and a Source track. (verified). The per-level requirements were not read today (not verified).
- GitHub: attestations alone give SLSA v1.0 Build Level 2; Level 3 needs the build in a reusable workflow. Public repositories use the Sigstore public-good instance with a public transparency log; private repositories use GitHub's own Sigstore instance without a transparency log. (verified)
- Generating needs `id-token: write`, `contents: read`, `attestations: write`; the how-to page uses `actions/attest@v4`. (verified). Availability by plan for private repositories was not stated on the pages read (not verified).
- `gh attestation verify` requires `--owner` or `--repo`, enforces the SLSA provenance v1 predicate type by default (`--predicate-type` changes it), and can pin `--signer-workflow`, `--signer-repo`, `--source-ref`, `--source-digest`, and `--deny-self-hosted-runners`; `--format json` is intended for policy engines; `--bundle` with `--custom-trusted-root` allows offline verification. (verified)
- Stated caveat: only the certificate and the verified timestamps resist tampering; the predicate content can be falsified by someone with access to the workflow. (verified)
- Fit: confirms the current design and sharpens it. The gate should take its decision from the certificate fields (which workflow file, which repository, which commit digest signed) and treat the predicate (the test result itself) as trustworthy only because that pinned workflow produced it.
- Main risk: a gate that checks only `--owner`/`--repo` accepts an attestation from any workflow in the repository, including one an agent proposed.

### F11. Rulesets and required status checks

- URL: https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/available-rules-for-rulesets — checked 3 Dec 2026
- "Require status checks to pass" can name an expected source app; if another person or integration sets the status, merging is blocked. (verified)
- "Require signed commits" allows only signed and verified commits; "Require a pull request", "Restrict updates", "Restrict deletions" and "Block force pushes" exist; bypass permissions are a list. (verified)
- SSH signatures are supported for commit verification, and verification records persist after key rotation. (verified, https://docs.github.com/en/authentication/managing-commit-signature-verification/about-commit-signature-verification )
- Plan restrictions for private repositories and the "Require workflows to pass" rule were not covered on the page read. (not verified)
- Fit: pinning the gate check to GitHub Actions as expected source closes the path where a token with `statuses: write` fakes the gate result; restricting updates on the record branch protects the signed records.
- Main risk: the repository owner is always able to bypass; for a one-person project the rule set documents intent more than it enforces it (assumption).

### F12. Supply-chain checks for a small Python project and its workflows

| Tool / practice | URL (checked 3 Dec 2026) | Licence | Maturity observed | Marker | Fit (2 lines) | Main risk |
|---|---|---|---|---|---|---|
| pip-audit | https://github.com/pypa/pip-audit | Apache-2.0 | ~1.4k stars, v2.10.1 (10 Jun, year not shown), not archived | verified | Audits environments and requirements files against the PyPI advisory database and OSV; has a GitHub Action and `--require-hashes`. | The page states it is no defence against malicious packages; only known vulnerabilities. |
| OSV-Scanner | https://github.com/google/osv-scanner | Apache-2.0 | ~11.7k stars, V2 line, not archived | verified | Scans lockfiles against OSV.dev; one binary covers Python and Actions-adjacent ecosystems. | Go binary; which Python lockfile formats are covered was not read (not verified). |
| OpenSSF Scorecard | https://github.com/ossf/scorecard | Apache-2.0 | ~5.9k stars, not archived | verified | Checks Token-Permissions, Pinned-Dependencies, Dangerous-Workflow, Branch-Protection, Signed-Releases; runs via scorecard-action. | The page calls the checks heuristics with false positives and negatives. |
| zizmor | https://github.com/zizmorcore/zizmor | MIT | ~7.2k stars, v1.33.1 (22 Nov, year not shown), not archived | verified | Static analysis of GitHub Actions workflows: template injection, excessive permissions, impostor commits. Highest value per minute for this project. | Findings need judgement; install route (PyPI) not read today (not verified). |
| actionlint | https://github.com/rhysd/actionlint | MIT | ~4.5k stars, v1.7.12, not archived | verified | Syntax and expression type checks for workflows, with shellcheck and pyflakes integration. | Correctness linter, not a security scanner. |
| Pin actions by full commit SHA | https://docs.github.com/en/actions/reference/security/secure-use | n/a | GitHub guidance | verified | GitHub recommends a full commit hash from the original repository because tags can be moved. | Pinned SHAs go stale; GitHub notes Dependabot alerts do not cover SHA-pinned actions. |
| Dependabot | https://docs.github.com/en/code-security/dependabot/working-with-dependabot/keeping-your-actions-up-to-date-with-dependabot ; options reference https://docs.github.com/en/code-security/reference/supply-chain-security/dependabot-options-reference | n/a | GitHub feature | verified | `package-ecosystem: "github-actions"` raises update pull requests; a `cooldown` option delays updates until a release has a set age, with a default of 3 days. | Whether version updates rewrite SHA pins and their version comments was not confirmed (not verified). |
| Gitleaks | https://github.com/gitleaks/gitleaks | MIT | ~31.5k stars, not archived | verified | Secret scanning for git history, directories and stdin; pre-commit hook available. | The maintainer states it is feature complete with security patches only, and that development moved to a successor project (Betterleaks). |
| pip hash-checking mode | https://pip.pypa.io/en/stable/topics/secure-installs/ (pip docs 26.3) | n/a | stable | verified | `--require-hashes` is all-or-nothing and needs every dependency pinned; the docs advise `--only-binary :all:` with it. | Hashes must be regenerated on every dependency change. |
| uv (`uv tool install`, `uvx`) | https://github.com/astral-sh/uv ; https://docs.astral.sh/uv/concepts/tools/ ; https://docs.astral.sh/uv/pip/compile/ | Apache-2.0 or MIT | ~92.9k stars, not archived | verified | Tools install into isolated environments and can be pinned by `pkg==version`; `uv pip install`/`sync` accept `--require-hashes`. | The tools page does not describe hash verification or a lockfile for `uv tool install`; so a hash-checked one-command install was **not confirmed**. pipx was not checked at all. |

---

## Three concrete recommendations for the next stage

1. **Decide the session-signing mechanism by a one-day spike on the human's actual platform, before designing the policy.** The documented route is `ssh-add -t <duration>` followed by `ssh-keygen -Y sign -f <public key> -n <namespace>` through the agent (F1, verified). On native Windows the lifetime option is reported as refused by the agent and the request is open since 2022 (F2, verified as reported, not tested). The spike should test three variants and record the result as evidence: (a) Windows agent with explicit key removal at session end, (b) upstream agent inside WSL2 or a container with `-t` and, if workable, `-c`, (c) a FIDO2 `sk` key with one touch per approval (F3). Whatever wins, give approvals and the policy file different signature namespaces and put `valid-before` on the human key's allowed-signers entry.

2. **Make the policy a small signed data file evaluated by the Python core, and bind every approval to the policy's hash and to pinned evidence.** Sign the policy file with the human key (passphrase, not the session key), version it on the record branch, and write its hash into each approval record. This borrows the in-toto layout idea (F9) without a new engine. Adopt a policy language only if the rules outgrow plain data; then `cedarpy` is the only option found that runs in-process in Python (F7), with the stated maintenance risk. For evidence, have the gate call `gh attestation verify` with `--signer-workflow` and `--source-digest`, not just `--repo`, and read the decision from the certificate fields, since GitHub states that the predicate content can be falsified by anyone with workflow access (F10).

3. **Introduce agent roles as centrally held definitions passed per run, with one job per role and a canary test for the barrier.** Keep the role definitions in the factory tool's own repository and hand them to each headless run with `--agents <file>` (or `--plugin-dir` / a marketplace pinned by commit SHA), and record the hash of the definitions in the step record (A2). Give each role its own job with its own `permissions:` block and checkout rather than relying on subagent context isolation (A1, A11). Add an isolation canary to the gate (A12) and, in the same change, the cheap workflow checks: zizmor, actionlint, SHA-pinned actions with Dependabot cooldown, and pip-audit (F12).

---

## Uncertain / not verified

- **Windows agent behaviour**: that `ssh-add -t` is refused is taken from a user issue in the project's tracker (closed as duplicate of an open request); not tested and no official statement for current builds was found. Persistence of keys across reboot, and `ssh-add -c` on Windows, are assumptions. Support for FIDO `sk-` keys in the Windows build was not confirmed.
- **Touch per signature** for FIDO keys with `ssh-keygen -Y sign` is inferred from the default "user presence" wording, not stated explicitly.
- **Whether a headless Claude Code run can be made to ignore project-level `.claude/agents/` and settings** without managed settings (for example through `--setting-sources` or a bare mode) was not read.
- **Claude Agent SDK licence** and the content of the "agent teams" page were not read.
- **Third-party Claude Code orchestrators** (Crew, Code Conductor, SwarmGit, Parallel Code, Orca, Orchestra, claude-code-orchestrator, Bernstein, Baton): search results only; no licence or maturity data.
- **Microsoft Agent Framework star count**: the fetched value was implausible; treat as unknown.
- **Release years**: for LangGraph, CrewAI, claude-code-action, gitsign, OPA, Cedar, zizmor, pip-audit, in-toto, CUE and minisign the release page showed day and month only. The year 2026 is assumed for the recent ones; for minisign (15 Jan) and pip-audit (10 Jun) the year is open.
- **Cedar core version**: the "latest" tag shown was a sub-crate; the current core release was not established.
- **Release tags not seen**: garak, AgentDojo, OSV-Scanner (only "V2"), Scorecard, actionlint date, Gitleaks latest tag, uv latest version, sandbox-runtime release date, Canarytokens (no releases).
- **Licences not seen on a primary page**: in-toto attestation framework, OpenSSH itself, Win32-OpenSSH; OpenHands enterprise directory exception.
- **OPA from Python**: `opa eval` as a subprocess and the Wasm route are from training knowledge; the README read today mentions the REST API, Go SDK and CLI only. regorus: no published Python package according to its own page; current version unknown.
- **SLSA level requirements** (what each Build and Source level demands) were not read; only the track names and the approval status of v1.2.
- **GitHub plan limits**: availability of artifact attestations and of rulesets features for private repositories on non-enterprise plans was not stated on the pages read. "Require workflows to pass" was not covered on the rules page.
- **Custom predicate types with `actions/attest`** (for example an in-toto Test Result predicate for the verification workflow) were not confirmed on the how-to page.
- **Dependabot and SHA-pinned actions**: whether version updates rewrite the SHA and the version comment was not confirmed; only that alerts do not cover SHA-pinned actions.
- **uv**: hash verification for `uv tool install`, `--with-requirements`, `--exclude-newer` and git-SHA sources were not found on the pages read; pipx was not checked.
- **Fetch method**: every page was read through a summarising fetch tool; very long pages (sub-agents, sandboxing, sandbox-runtime, Agent Framework releases, Dependabot options) were only read up to the first 100,000 characters.
