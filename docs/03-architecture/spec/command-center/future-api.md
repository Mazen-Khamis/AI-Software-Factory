# Possible browser operations

Status: draft of a coding agent, for the owner's decision.

This is an in-memory interaction model. Each row proposes POST to
`/future/projects/{project}/{operation}`. The server does not expose these paths.
The last column names the next screen after success. All need a route decision
under ADR-0018 and review of FR-164 and IR-025/028 before implementation.
The existing session decision remains on the current contract.

| Operation | Human key | Additional review | Next |
| --- | --- | --- | --- |
| intent | No, recording | FR-179 | answers |
| answers | No, recording | FR-179 | approve |
| reject | No, recording | FR-179 | approve |
| approve | Yes, twice | ADR-0013 amendment | run |
| run | No, recording | FR-164 | review |
| review | Human outside a session | FR-174 | merge |
| merge | No, recording | ADR-0005 | done |
| decide | Yes | ADR-0013 amendment | done |
| init | Yes for owner commit | FR-175 | done |
| add | No | FR-177 | done |
| remove | No | FR-177 | done |
| doctor | No | IR-020 | done |
| open | Yes | FR-174 amendment | done |
| close | No, session | FR-172 | done |
| shipped | No | ADR-0008 | done |
| pause | No, recording | FR-182 (RC-015, proposed) | done |
| resume | No, recording | FR-182 (RC-015, proposed) | done |

All rows share this request JSON Schema. The demo uses a task ID for context.
Text holds the answer, goal, revision, folder, project ID, note or pair of
commit IDs in CLI order, and is empty for actions without input.

```json
{"type":"object","required":["task","text"],"additionalProperties":false,"properties":{"task":{"type":"string"},"text":{"type":"string","maxLength":4000}}}
```

All rows share this success response JSON Schema.

```json
{"type":"object","required":["next","message"],"additionalProperties":false,"properties":{"next":{"enum":["answers","approve","run","review","merge","done"]},"message":{"type":"string"}}}
```

A real implementation needs explicit run, blocker and revision identities,
freshness checks, per-action input validation, error envelopes and authorization.
Never use a demo task ID to infer a signing target.
