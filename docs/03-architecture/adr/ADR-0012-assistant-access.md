# ADR-0012: The Assistant of the Command Center Calls the Model Provider with an API Key of Its Own

Status: accepted, 5 Dec 2026, Mazen Khamis; in force with RC-009, approved 5 Dec 2026. It amends [ADR-0007](ADR-0007-coding-agents-and-access.md), which names subscriptions only; that record is accepted and its wording is not changed here. Belongs to the change record RC-009. Follows the [architecture principles](../principles.md).

## Requirements served

FR-170 (the assistant), IR-027 (its one route), SR-046 (its key and what is sent), all proposed with RC-009; SR-001 (no secret in the repository, records, frontend or logs); SR-008 (the damage of a misused credential is limited).

## Context

1. Stage A.1 has an assistant in the command center that reads, summarises and navigates (RC-003 Draft 5, item 2). It is a program the factory brings, not a coding agent in a job.
2. ADR-0007 decided that the coding agents use the subscriptions of the human. The research of 3 Dec 2026 found that the provider documents the subscription login for its own applications and an API key for a program a developer builds (`docs/07-optimization/research/executive-summary.md`, finding 1; not reviewed). RC-003 Draft 5 proposes the API key (P-1).
3. Claude Code reads the variable `ANTHROPIC_API_KEY`. If it is set on the machine, Claude Code bills the API instead of the subscription (research, same finding).

## Alternatives considered

| Alternative | Why not recommended |
| --- | --- |
| The subscription login of the human | documented for the provider's own applications, not for a self-built program; and a token of the subscription on the local server would be one more place where the access of the coding agents lies |
| The variable `ANTHROPIC_API_KEY` | every tool of the provider on the machine reads it; setting it for the assistant would switch Claude Code to API billing without a word |
| A key in the configuration file of the factory | a secret in a file, which the factory has avoided so far (SR-001); a variable of the user is not written by the factory at all |
| Starting `claude -p` as the assistant | it would use the subscription and bring file tools and a shell into a part that must only read |
| **An API key of its own, in a variable of its own, with a spending limit at the provider** | recommended |

## Decision 

1. **The assistant calls the Messages API of the model provider with an API key of its own.** The local server reads it from the environment variable `FACTORY_ASSISTANT_API_KEY` when it starts, and from nowhere else.
2. **Never `ANTHROPIC_API_KEY`.** The factory neither reads nor sets it. A machine on which it is set would bill Claude Code per token. `factory doctor` says whether the variable is set and warns; it reads no value (added on 5 Dec 2026 with the check, not reviewed).
3. **The coding agents keep their access.** Nothing of ADR-0007 changes for a run: the secret `CLAUDE_CODE_OAUTH_TOKEN` of the project repository, the limits of the factory, the register of accesses.
4. **The spending limit is set by the human at the provider**, in the console, for a workspace that holds this key only. The factory cannot set or read it. The factory limits what it can: the size of a question, ten questions per minute, five rounds of tools and a fixed number of tokens per answer.
5. **Where the key is.** In the memory of the server process and in the request to the provider. It is never sent to the browser, never printed, never written to a log, a file, a record or a report; a message of the provider is scrubbed of it before it is shown.
6. **What is sent to the provider.** The question, the short conversation of the page, the address of the view, and the answers of the reading functions that the question needed (overview, workflow, inbox, chain, use, a summary of the graph, and of one record the fields the command center shows). No file of the project, no key, no configuration and no path of the configuration. **Only for a project that is `open`, or that the human listed** under `assistant_projects` in the configuration file of the user (`.factory/config.toml` in the home folder); for any other project the assistant refuses, names the setting and sends nothing. The list holds identifiers of projects and nothing secret.
7. **The model** is `claude-haiku-5-5` unless the variable `FACTORY_ASSISTANT_MODEL` names another. The model is recorded with the use of every question.
8. **Use is recorded apart from the runs**: per question the time, the model, the tokens and the number of rounds, in a file of the local state folder, with no question, no answer and no key. The command center shows it as "assistant, estimated".
9. **Without the variable** the assistant answers "not configured" with one line on how to set it up. Nothing else of the command center changes.

## Reasons

- A key of its own can be limited and revoked without touching the coding agents, and its bill shows what the assistant cost.
- A variable of its own cannot change how another tool on the machine is billed.
- The call is made with the standard library; no dependency is added to a tool that also holds keys (risk R-15 of the command center contract).

## Remaining risks

- **Every program of the user can read a variable of the user.** The limit of the harm is the spending limit at the provider; this is why point 4 is part of the decision and not advice.
- **Text of records reaches a model.** A record can hold text that reads like an instruction. The assistant has no tool that writes, and the server takes only a view from it; a wrong or slanted answer remains possible, and the human reads before running a command (risk R-5 of the contract).
- **Data leaves the machine.** For an `open` project, and for a project the human listed, the answers of the reading functions go to the provider when a question needs them. Listing a project that is not `open` is a decision of the human for that project; the factory then sends what the command center shows of it. A server that shows several projects answers only if each of them is open or listed.
- **The price list is not known to the factory.** Its estimate uses the list price of the default model as of 5 Dec 2026 and names no estimate for another model.
- **The terms of the provider** for this use were read by the research on 3 Dec 2026 and not by the human.

## Accepted by

Mazen Khamis, 5 Dec 2026
