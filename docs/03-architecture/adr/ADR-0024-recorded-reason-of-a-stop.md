# ADR-0024: The Reason of Every Stop Is a Record of Its Own

Status: accepted, 28 Dec 2026, Mazen Khamis, with RC-022, as proposed; the new kind of record reaches a project with the next shipping of the gate (proposed 26 Dec 2026 by a coding agent, issue #151, found in VR-022). Adds one kind of record to [ADR-0006](ADR-0006-records-branch.md). It changes the shipped gate, so it reaches a project only through a shipping under [ADR-0008](ADR-0008-key-retirement-and-shipped-files.md). The text of no accepted record changes. Follows the [architecture principles](../principles.md).

## Requirements served

FR-029 (what the factory decides by itself is logged), FR-066 (a run that does not finish stops and asks), FR-146 (what waits is shown with its reason), DR-001 and DR-042 (what is known about the work is in the project repository), SR-024 (origin and integrity of a record).

## Context

1. In VR-022 the first start of a plan from the browser left no run and no answer, and a plan started again ended without a reason, because the local `main` was behind `origin`.
2. A run that ends has a run record, evidence or a blocker. A stop that is none of these had nothing: a start that was refused, a missing key of a role, a local `main` that cannot follow, a GitHub that does not answer, an unexpected error, a process that was killed.
3. **What a gate does with something it does not know**, tested on the gate of v0.4.0 (`tests/unit/test_stops.py`): it reads every commit of the records branch. A path of an unknown kind makes the whole branch invalid (ADR-0006, point 3), so **every merge of the project is refused** until the gate knows the kind. An unknown field in a kind it knows is ignored by the gate; the core refuses it by the schema.

## Alternatives considered

| Alternative | Why not chosen |
| --- | --- |
| A blocker | A blocker asks for a decision of the human and holds the task until it is given (FR-066). A plan that waits for an approval, or a network that is down, needs none. |
| `plan-control` with a third action, for example `ended` | The gate would not have to change. But ADR-0019, point 3, says what the kind is: the owner's word to pause or resume, `pause` or `resume`; its text would change. The latest control says whether a plan is paused, so a control that says neither makes that rule harder to read. It names a plan, so the run of a single task has no place. |
| `plan-control` as it is, a `resume` with the reason | It would say that a person resumed the plan. Nobody did (ADR-0019, point 6). |
| A note on the machine only | What the factory does today without this record. It is lost with the machine, unsigned, and seen by no other clone. |

## Decision

1. **A new kind of record, `stop`** (`stops/STP-<time>-<6 hex>.yaml`, schema `factory/stop/1`), written by the core with the recording key, `by: factory`. It names the plan, or the task of a single run; a code; the reason in words; the next step; and the state of the project in which it stopped, as one hash.
2. **It permits, stops and resumes nothing.** The gate checks its commit like every other and reads nothing from it. The look at a plan, the start of a run and the count of a session do not read it.
3. **What is written.** Every end of `plan run`. Of `run`, `resume` and `verify` a refusal or an error that wrote no blocker. A process that was killed says nothing; the next process that follows work of the project writes the stop for it.
4. **Once.** The same reason in the same state is not written again. The state does not depend on a stop, so the server, which goes on when the state changes, is not set going by its own record.
5. **No secret and no path of a machine** is in the text. What has the form of a secret is replaced; a line is cut where a path begins.
6. **Only where the gate knows the kind.** The core writes the record only if its own rule for a merge and the gate script on the default branch, in the clone and on `origin`, know it. Otherwise it keeps the reason as a note in its state folder, unsigned and safe to delete, and shows it from there.

## What changes in the shipped gate

Two lines in `src/factory/merge_rule.py`; `python tools/make_gate_script.py` writes the copy. They are not part of the change that proposes this record, because the core refuses every start in a project whose gate differs from the one it ships: from the merge on, every project would stand still until it is shipped.

```python
# in ROLES_OF_KIND
"stop": (ROLE_FACTORY,),
# in _PATHS, after "review"
("stop", re.compile(rf"^stops/(STP-{_ID})\.yaml$")),
```

`tests/helpers/stop_gate.py` holds the same two lines, and the tests run the gate with them: with and without a stop on the branch it decides the same.

## Consequences

- **The order after the acceptance:** apply the two lines, release, ship the gate to each project (ADR-0008). From then on the reasons are records. Nothing else has to be switched on.
- A core older than this version refuses a records branch that holds a stop: every machine that works on the project needs this version before the gate is shipped.
- The records branch grows by about one record per stop with a new reason. Reading it takes longer with every commit (issue #141).
- A stolen recording key could write a false reason. It could lift nothing with it.

## Open

1. Whether the owner accepts the new kind, or prefers the third action of `plan-control`, which needs no shipping but changes the text of ADR-0019 and leaves single runs out.
