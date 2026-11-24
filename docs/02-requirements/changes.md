# Change Records (RC)

Changes to approved requirements and to the scope of the MVP. Rules: [overview](README.md), rule 10, and the [process rules](../04-engineering-process/rules-from-requirements.md), section 2.

A change that is also an architecture decision has an entry under `docs/03-architecture/adr/`; the two refer to each other. The approval of a change is entered only by the approver.

| ID | Date | Affected IDs | What changed | Reason | Effects on requirements, tests, architecture, effort | Approved by, date |
| --- | --- | --- | --- | --- | --- | --- |
| RC-001 | 24 Nov 2026 | IR-040 | OpenRouter is no longer required. The coding agent uses the access its user configures; provider, requested model, reported model and usage are recorded per run as the agent reports them. | The owner uses the factory alone, with Claude Code and Codex through his own subscriptions (ADR-0007). | IR-040 rewritten; open point on IR-040 in 02-interfaces.md and on DR-021 in 03-data.md updated; architecture updated by ADR-0007. FR-143 and FR-144 (stage B) must be changed before stage B. | Mazen Khamis, 24 Nov 2026 |
| RC-002 | 24 Nov 2026 | SR-008 | "A dedicated key with a spending limit" is replaced by: a revocable credential, dedicated to the factory where the provider allows it; paid usage beyond a subscription switched off; time, turns and runs limited by the factory; remaining misuse of a subscription credential accepted in a decision record. | A subscription credential has no spending limit per run (ADR-0007). | SR-008 rewritten. Architecture: ADR-0007 changes ADR-0002, point 1. | Mazen Khamis, 24 Nov 2026 |
