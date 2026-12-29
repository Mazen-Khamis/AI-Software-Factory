# Specification: Model Provider

Status: Draft 3, 28 Nov 2026, written by Claude (claude.ai), not yet reviewed by the human. Follows [ADR-0007](../adr/ADR-0007-coding-agents-and-access.md). Works with the [adapter contract](adapter-contract.md), section 4, and the [record formats](record-formats.md).

**Changed after Draft 3 by the coding agent (Claude Code), 28 Nov 2026, on the human's request; these changes are not reviewed.** (a) The link to ADR-0007 in the line above named a file that does not exist (`ADR-0007-coding-agents-and-subscriptions.md`); it now names `ADR-0007-coding-agents-and-access.md`. (b) Section 5 gains two rows, `provenance.credential_expires_at` and `provenance.terminal_reason`, and a paragraph on the recorded fixture. Each place is marked "not reviewed". Nothing else of Draft 3 is changed.

Changes from Draft 2, after a second review: the job refuses to run when the access identifier differs from the work order, and no token is replaced while a run may use it (2, 3); the terms of use of a subscription are a condition of the release of stage A (2, 9); billing kind and amounts kept apart (5); a broken report is told apart from an error of the agent (5); usage is labelled as reported by Claude Code, not confirmed by the provider (5); MP-10 and MP-11 added.

Changes from Draft 1, after an external review: what one token per project does and does not isolate (2); the access identifier comes from the core, not from the job (2, 5); revocation is tried, not assumed (3, 8); no guessed `model_reported` (5); reported tokens, estimated cost and billed cost kept apart, and `not reported` never read as zero (5, 6); the whole result is cleaned before it becomes a fixture (5); the job has network access although the agent has no network tool (7); the use of a subscription is the human's own use (2); CR-009 needs a change request (6, 9); tests MP-04, MP-06, MP-07 sharpened, MP-08 and MP-09 added.

## 1. What this covers

How the adapter `claude-code` reaches its model: which access it uses, how that access is created, kept, counted and revoked, which model a run asks for, and what is recorded about model use. It does not repeat how the job runs; that is section 4 of the adapter contract.

Requirements: IR-003, IR-040, SR-008, CR-006, CR-009, DR-021.

## 2. Provider and access

| Item | Stage A |
| --- | --- |
| Provider | Anthropic, recorded as `anthropic` |
| Access | the human's Claude subscription, through a token made with `claude setup-token` (ADR-0007, point 1) |
| Where it is kept | the secret `CLAUDE_CODE_OAUTH_TOKEN` of the project repository, and nowhere else |
| Who can read it | the step of `factory-agent.yml` that runs the agent (adapter contract, 4.1); the code the agent runs in that step can read it too, which ADR-0007 accepts |
| Paid usage beyond the subscription | switched off at Anthropic (SR-008) |

**Own use.** The factory is used by the human alone, for their own projects, with their own subscription (ADR-0007). It is not offered to others, and nobody else uses its access. Anthropic supports a token of `claude setup-token` in CI, and recommends API keys for products and services offered to others. Whether running Claude Code unattended through the factory falls under the human's own use is checked by the human against Anthropic's current terms before the release of stage A, and recorded (section 9). If it does not, or if the factory is ever offered to others, the access becomes an API key of a provider organisation, which the adapter supports without other change (ADR-0007, "Terms of use").

**One token per project repository, made only for the factory.** The human makes a new token for each project repository and uses it for nothing else, so that it can be revoked alone and its use can be told apart. A token is never copied to a second repository, a file, a chat or a log.

What this does **not** do: all tokens draw on the same subscription and its limits. A token is not bound to its repository by the provider; whoever holds it can use it anywhere until it is revoked, and use of one token can exhaust the limits for every project. One token per project separates attribution and revocation, not limits or spending.

**Identifier of the access.** Every token has an identifier that is not secret, `CRED-<project>-<n>`, for example `CRED-integration-1`, kept in the repository variable `FACTORY_CREDENTIAL_ID` (a variable, not a secret). The **core** reads this variable through the API when it writes the work order, and the work order holds it as `credential`. The job compares the variable it sees with the work order **before the step that holds the secret**; if they differ, it runs nothing and ends as `start_failed`, and the core writes a blocker. The run record takes `provenance.credential` from the work order. Even when both agree, this does not prove which token the provider saw; it names the token the repository was set up with for this run.

**The register.** `docs/04-engineering-process/rights-and-credentials.md` gets a table of accesses: identifier, project repository, provider, made on, the human's confirmation that paid usage beyond the subscription is off (date), revoked on, reason, and whether the revocation was tried (section 3). It holds no secret. The human fills it; a coding agent may add the empty columns.

## 3. Making, replacing and revoking an access

**Make (the human, on their own machine):**

1. Check at Anthropic that paid usage beyond the subscription is off; note the date.
2. `claude setup-token`; copy the token straight into the secret `CLAUDE_CODE_OAUTH_TOKEN` of the project repository (Settings → Secrets and variables → Actions). Do not save it anywhere else.
3. Set the variable `FACTORY_CREDENTIAL_ID` to the next identifier.
4. Add the row to the register.

**Revoke**, when a token may have been exposed (it appeared in a log, a file, a chat, a fork), when the project ends, or when the human wants to:

1. Revoke the token in the settings of the human's Claude account, where Anthropic lists authorised tokens.
2. Delete the secret in the repository.
3. Write the date and the reason into the register.

Deleting the secret alone is not revoking: a copy of the token may exist elsewhere.

**Replace:** only while no run of the project is dispatched or running (the human's status table shows it); revoke, then make a new one with the next identifier. Runs started after the change carry the new identifier; a run dispatched before it and started after it is refused by the check of section 2.

**Revocation is tried once before it is relied on** (MP-07): two tokens are made, the first is revoked, and a run with the first must fail at the provider while a run with the second works.

**Before the first real run of stage A**, the tokens of experiment E1 are revoked (plan of stage A, decision 3).

## 4. Which model a run asks for

- The task names the model in `model` (record formats, section 5); the work order copies it to `model_requested`. There is no default: a task without `model` is refused (ADR-0007, point 3).
- A model name matches `^claude-[a-z0-9.-]{1,60}$`. The work order schema checks it, and the workflow checks it again before it builds the command, so that nothing else reaches the command line.
- The adapter passes it as `--model <model_requested>`.
- Which models a subscription may use is decided by Anthropic. If the model is not available, Claude Code ends with an error and the run ends as `failed`, `agent_error`, with the error text in the report.

## 5. What is recorded

The adapter takes the agent's values only from the result of `claude -p --output-format json` and from `claude --version`, written to `agent-report.json` by the job. A value the agent did not report is `not reported`; a value entered by hand never counts as reported (IR-040). **`not reported` is never zero**: a run that ended without a result, for example by a timeout or a crash, may have used tokens, and its usage is `not reported`, not `0`.

| Field of the run record | Source |
| --- | --- |
| `provenance.provider` | fixed: `anthropic` |
| `provenance.credential` | the core, from `FACTORY_CREDENTIAL_ID` at dispatch (section 2) |
| `provenance.model_requested` | the work order |
| `provenance.model_reported` | the model of the result only if the result names exactly one model; otherwise `not reported` |
| `provenance.usage.models` | every model the result reports with its tokens per kind (input, output, cache written, cache read), as reported |
| `provenance.usage.tokens` | the totals per kind of the result |
| `provenance.usage.estimated_cost_usd` | the cost estimate Claude Code reports in the result; an estimate by the tool, not a price of the provider and not a payment |
| `provenance.usage.billing` | `subscription` in stage A; `api` for an API key later |
| `provenance.usage.billed_cost_usd` | `null`: a run under a subscription has no cost of its own; the price of the subscription belongs to the cost of a stage, not of a run |
| `provenance.usage.source` | `reported by Claude Code in the job`: the values come from the job and are not confirmed by the provider |
| `provenance.report` | `ok`, `missing` (no report artifact) or `invalid` (a report or result that cannot be read); with `missing` or `invalid` every agent field is `not reported` |
| `provenance.usage.turns` | the number of turns of the result |
| `provenance.session` | the session identifier of the result |
| `provenance.credential_expires_at` | *added after Draft 3, not reviewed:* `credential_expires_at` of the result: when the access the run used ends, as Claude Code reports it; a time, never the access itself. `not reported` if the result does not hold it or holds it in another form |
| `provenance.terminal_reason` | *added after Draft 3, not reviewed:* `terminal_reason` of the result: why the agent stopped, in Claude Code's own word (seen: `completed`, `max_turns`, `api_error`). Recorded as reported; the outcome of the run is not taken from it (adapter contract, 4.3). `not reported` if the result does not hold it or holds it in another form |

The exact field names of Claude Code's result are not fixed here. The first real run of package 11 keeps its result as a fixture under `tests/fixtures/`, **cleaned before it is committed**: every text of the model and of the task removed, the session identifier replaced, only the structure, the names of the fields and the numbers kept. The mapping is written and tested against that fixture, including a result with more than one model.

*Added after Draft 3, not reviewed:* results of Claude Code 2.1.330 were recorded on 28 Nov 2026 on the human's machine, with the command of the adapter contract, section 4.2, outside the job, and cleaned as above into `tests/fixtures/agent/results.json`: a success, a run at its turn limit, a run with a denied tool, and a model name that does not exist. In them the names of the fields are `subtype`, `is_error`, `num_turns`, `session_id`, `total_cost_usd`, `usage` (`input_tokens`, `output_tokens`, `cache_creation_input_tokens`, `cache_read_input_tokens`), `modelUsage` (one entry per model with `inputTokens`, `outputTokens`, `cacheReadInputTokens`, `cacheCreationInputTokens`), `permission_denials`, `terminal_reason` and `credential_expires_at`. `total_cost_usd` is filled under a subscription too; the result calls its basis `list`, a list price. A result with more than one model, and a result of the job itself, are not recorded yet; the first is derived in the tests from the recorded success.

**Nothing else of the run goes into a record**: no prompt beyond the instruction of the task, no answer text of the model, no file contents. The job prints only the summary fields above, never the full result.

## 6. Counting use (CR-009)

The factory sums, per access identifier and per model, the reported tokens and the estimated cost of its own run records. The command line of package 12 shows this per stage; until then the human's scripts may show it. These sums are **the use the factory observed**. They do not include any use of the same token outside the factory, and an estimated cost is not a payment.

A subscription is not billed per token. What Anthropic shows for a subscription is use against the limits of the plan. So "the documented usage per key matches what the provider reports" (CR-009, measurement) cannot be shown as written. Proposed for a change request before the completion of stage A:

> The factory reports the token usage and the estimated API-equivalent cost observed in its own runs, grouped by access identifier and model. Actual charges and the provider's use against the limits of a subscription are reported separately where the provider shows them.

At the completion of stage A the human records both: the sums of the factory, and what Anthropic shows for the period.

## 7. Personal and confidential data (CR-006), and the network

- Tasks, instructions and records name persons by an identifier only. The instruction of a task is written by the human and checked by them when they approve the frame.
- The reference project and the fixtures contain no personal data and no data of the human's employer.
- The agent reads only the checked-out project at the commit the work order starts from (`base_commit`, or `continues.commit` of a correction attempt) and the instruction, with file tools only (adapter contract, 4.2, step 4).
- **No network tool is not no network.** The runner of GitHub Actions has network access; Claude Code needs it to reach Anthropic. Code that reaches execution in the job could also reach the network and read the token; ADR-0007 accepts this risk. The job therefore holds no other credential with a right to write: `GITHUB_TOKEN` with `contents: read, actions: read` only, and no `id-token`. Masking of secrets in logs is not a protection; it only lowers the chance of an accidental print.
- A project with confidential content does not use the factory in stage A.
- The roles beside the Implementer (ADR-0020, ADR-0021) read a project only if the frame on its default branch says `confidentiality: open`. For every other level, and for one that cannot be read, the core refuses the role run and `plan run`, and leaves the project out of `gm run`, before any request (issue #195, 29 Dec 2026, not reviewed). The frame has no field that allows a single provider.

## 8. Tests

| No. | Test | Requirement |
| --- | --- | --- |
| MP-01 | In a real run, the run record has provider, credential (from the core), requested model, reported model or `not reported`, and usage or `not reported`, all equal to their sources | IR-040, DR-021 |
| MP-02 | A report without usage gives `not reported` in every usage field; a reported `0` stays `0`; no field is filled from elsewhere | IR-040 |
| MP-03 | A task without `model`, or with a model name outside the pattern of section 4, is refused before dispatch; the workflow refuses such a name too | ADR-0007, point 3 |
| MP-04 | The job log and both artifacts of a real run are searched for the token and its known prefix and do not contain it. This shows only that it was not printed there; it says nothing about what code in the job could have done with it | SR-001, SR-008 |
| MP-05 | The sums per access identifier and model over a set of recorded run records equal the hand-computed sums, and a run with `not reported` usage is counted as unknown, not as zero | CR-009 |
| MP-06 | A run with a model the subscription cannot use ends as `failed`, `agent_error`, with the error in the report. A run whose report or result cannot be read has `report: invalid`, and its record says so apart from the agent's own error | IR-040 |
| MP-07 | Two tokens are made; the first is revoked; a run with the first fails at the provider, a run with the second works; the register records the trial | SR-008 |
| MP-08 | A result with more than one model gives `model_reported: not reported` and lists every model under `usage.models` | DR-021 |
| MP-09 | A run interrupted at its time limit has `usage: not reported` unless the result was written | IR-040 |
| MP-10 | A job that sees another access identifier than its work order runs no agent step, ends as `start_failed`, and the core writes a blocker | SR-008, DR-021 |
| MP-11 | A report with invented or broken usage values is not shown as confirmed by the provider: values that cannot be read stay `not reported`, and every usage value carries its source | IR-040 |

MP-01, MP-04, MP-06, MP-07 and MP-10 run against the integration repository with real tokens; the others are unit tests from fixtures.

## 9. Open

- **CR-009.** The change request of section 6, decided by the human before the completion of stage A.
- **Lifetime of a token** made by `claude setup-token`, and what a run reports when it has expired: tried in package 11.
- **Terms of use.** Before the release of stage A, the human checks Anthropic's current terms for unattended use of a subscription token through the factory and records the result in the register; if it is not allowed, stage A is released with an API key instead.
- **The limit of the plan.** What `claude -p` reports when the subscription's limit is reached, and whether the adapter can tell that from another error: tried in package 11. Until then it is `agent_error`.
- **Other providers and billing models** (an API key, a gateway, a local model) report use and cost differently; the fields of section 5 are named so that `billed_cost_usd` and `estimated_cost_usd` can be filled differently there. Not built in stage A.