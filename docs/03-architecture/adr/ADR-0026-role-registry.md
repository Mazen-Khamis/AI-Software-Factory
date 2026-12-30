# ADR-0026: The Roles Stand in One Registry, as Data That Grants Nothing

Status: accepted, 30 Dec 2026, Mazen Khamis, with RC-025, option B as proposed, with one addition: point 7 holds for the registry resource; the page may prepare a change of a description, an instruction or a skill as a draft change of the factory, which takes effect only when the owner merges it (FR-203, point 4 of this record). Open point 1: yes (done with #195); open point 2: the assistant and the two managers yes, the parts of the core no. Before: proposed, 29 Dec 2026, written by a coding agent for the owner's decision (issue #187). Decision A-2, gaps G-03, G-06 and G-15 and RC-P2 of the [vision 1.4 proposal](../../design/vision-1.4-proposal.md) and the [function map](../../design/function-map.md). Would add to [ADR-0020](ADR-0020-project-agent-teams.md), whose text does not change here. Belongs with [ADR-0025](ADR-0025-action-catalog.md) and [ADR-0027](ADR-0027-prepared-actions.md). Point 5 of the decision changes the shipped gate and is a step of its own. Follows the [architecture principles](../principles.md).

## Requirements served

FR-043 and FR-185 (the factory defines the roles and picks the team by rules), FR-186 (a role gets only the inputs and writes only the records the catalog names), SR-053 and SR-054 (a role holds no key), SR-005 (the frame of a project), R1 to R3, R8 and N6.

## Context

Where a role is defined today:

| Place | What it holds |
| --- | --- |
| `src/factory/roles.py`, `CATALOG` | 14 roles: key, name, stage, purpose, reads, writes, never sees, the rule in words, `built` |
| the same file, `_RULES` and `select` | the rules that pick a team, as patterns |
| `merge_rule.py`, `REVIEWING_ROLES`, and its copy in the gate | the two roles whose review the gate requires; a test keeps them equal to the built ones |
| the schemas of the plan, the role run and the review | closed lists of role identifiers |
| `adapters/__init__.py` | the coding agents, the model the drafting agent uses, the adapter per provider |
| `config.toml` of the owner, `[roles.<role>]` | model, provider, name of the credential, limit; unsigned (ADR-0020, point 5) |
| the plan, `team` | the roles of this plan, signed with it |
| `.factory/frame.yaml` of a project | `agent`, the one coding agent; nothing about roles, models or providers |

1. ADR-0020, point 1, already calls the catalog data. `factory roles --json` prints it, and the page takes the names of a team from the core. Missing are: AI or deterministic, where a role runs, and a resource of the server for the whole catalog.
2. Section 9 of the vision puts "allowed agents and models" into the frame, decided only by the owner. The frame has no field for it.
3. **ADR-0020 names a protection that is not built.** Its remaining risks say that a role run is refused for a project that is not `open` unless the frame names the provider. Neither `role_runs.py` nor `plan_work.py` looks at the level, and the core works on `restricted` projects (`status.py`, `check_project`). A reviewing role would send the diff of such a project to its provider. ADR-0021 names a similar protection for the General Manager (a project whose frame forbids the provider is left out), and `application/gm.py` has none.

## Options considered

| Option | For | Against |
| --- | --- | --- |
| A. Leave `roles.py` and add the missing fields | the smallest change; one language | data and rules stay mixed; a role is described by editing code |
| **B. A data file inside the package of the factory, read by `roles.py`; what a role may do stays closed in code** | one source for core and page; a role is described without touching logic | a loader and a schema; a role that works still needs code, and a reviewing role a shipping |
| C. A registry file in the project or in the owner's folder | the owner adds roles without a release | an unsigned file would decide who reads what and who reviews; every project could differ (against R1 and FR-043) |
| D. An agent platform or a registry service | much ready to use | brings its own process and conversations between agents (against R1, R2 and N6), and a new dependency |

A is enough if roles are never to be extended. B is proposed because the team view, the execution flow and ADR-0027 read the same data.

## Decision

Option B.

1. **The registry is one file, `src/factory/roles.yaml`** (schema `factory/roles/1`), read by `factory.roles` and by nothing else. Per role: identifier, name, stage (the "team" of the proposal), AI or deterministic, where it runs (core, job on GitHub, CI), purpose, reads, writes, never sees, the rule in words. It names no credential and no model; the owner decided on 15 Dec 2026 that the factory ships no model name for the second provider (ADR-0020).
2. **The registry describes, it grants nothing.** The code keeps, per stage, the closed list of inputs a role may read and of records it may write. The loader refuses the file when a role asks for more, and then no role runs. No entry can name a key, an approval, a decision or a grant; evidence belongs to the Verifier alone, which is CI. Whether a role is built follows from the code that runs it, not from the file.
3. **The rules that pick a team stay in code** (`_RULES`). A changed rule changes who reviews, so it needs a change record, as ADR-0020 says.
4. **How a right changes.** Never by the file alone:

   | Change | Needs |
   | --- | --- |
   | the description of a role | a pull request of the factory, merged by the owner |
   | a new role, or a role that reads or writes more | the same, with code, tests and the closed lists; a change record |
   | a role whose review the gate requires | the above, and the new gate shipped to the project in a commit the owner signs (ADR-0008) |
   | which roles and models a project allows | the frame of the project, an owner change signed with the human key (ADR-0009) |
   | which model a role uses, within that | the owner's `config.toml`, as today |
   | the team of a plan | the rules; the owner signs it with the plan |

   The reason: the registry carries no signature of a project's owner. A coding agent can propose a change of it, and a program of the user can change it in a checkout. If the file could widen what a role reads, or drop the Reviewer, an approval would be worth less without anybody having signed that. The guard of ADR-0014 (keyed commands only from a clean `main`) finds an accident; it is no protection against such a program.
5. **The frame may restrict, in a later step.** Two optional fields: `roles` and `models` (each model with its provider). Absent means as today. Present means only these, checked by the core before every request. A project that is not `open` needs `models`, or no role runs for it. **The frame can never drop a role a rule selects:** if a plan needs a role the frame does not allow, the plan is refused with the reason.
6. **An identifier is never reused and never deleted.** A role that is given up is marked `retired`: signed plans and records name it, and the core looks it up by its identifier.
7. **The page reads the registry from the core**, through one read-only resource made from `factory roles`. It offers nothing to add or change.

## Relation to ADR-0020 and to the signed frame

| | ADR-0020 | With this record |
| --- | --- | --- |
| Catalog | "one module `factory.roles` holds every role" (point 1) | the module stays the only way to the roles; the data lies beside it. **Needs an addition to point 1** |
| Team | rules pick it, the owner signs it with the plan (point 2) | unchanged |
| Records only, no key, no approval (points 3, 4, 7) | binding | unchanged; the loader checks it as well |
| Model access (point 5) | the owner's configuration | unchanged; the frame may narrow it. **Needs an addition to point 5** |
| General Manager | an entry of the catalog (ADR-0021, point 1) | unchanged; ADR-0027 would change what it writes |

The frame is part of what every approval of states covers. **Changing it therefore lapses the approvals of the project's open work.** That is right when it changes who may read the code, and it is a cost the owner should know.

## What would have to change first

- **Vision, R1 (RC-P2):** "The roles come from a role registry that the factory maintains, and their sequence is given by the factory. For every project I decide which roles and models are allowed. I do not design the process of a team."
- **Vision, N6:** "Agent teams that design their own process or converse freely among themselves."
- **FR-043:** "The roles and their sequence must be defined by the factory, in one registry, and must not require configuration per project. A project may restrict the allowed roles and models in its frame; it can neither add a role nor leave out one that a rule selects."
- **FR-185, last sentence:** "The human never configures a team; a restriction in the frame can refuse a plan, never change its team."
- **New security requirement:** "The registry of roles must grant nothing: the core must refuse a registry in which a role reads or writes more than the closed list of its stage. For a project whose confidentiality is not `open`, no role and no General Manager may send anything to a provider the signed frame does not name."

The two proposals differ here: the function map recommends to keep R1 for the MVP (option A of RC-P2), the vision proposal rewords it. The wording above fits both, because the owner can restrict and not add.

## Consequences

- The agent team view (G-06) and further providers (G-15) read one source; a role that is not built is shown as planned.
- Points 1 to 4, 6 and 7 are a small package without a shipped file. Point 5 changes the schema of the frame, which the gate also holds, so the gate is shipped first. A core older than that refuses such a frame.
- "Add a role in the page" is not possible with this record, on purpose.
- **Remaining risk:** the gap of context 3 stays until it is closed. It does not need the registry and should not wait for it.

## Open

1. Is the gap of context 3 closed at once, by refusing every role run and leaving out of `gm run` every project that is not `open`? Recommended: yes. Without a field in the frame that is what ADR-0020 says; for the General Manager it is stricter than ADR-0021.
2. Do the assistant of the page and the deterministic parts of the core (for example the one that works a plan off) belong into the registry? Recommended: the assistant yes, because it has a model; parts of the core no. The owner decided on 29 Dec 2026 that the assistant and the General Manager stay separate (ADR-0027, open point 2): in the registry they would be two entries. Whether the assistant enters it stays open.

## Accepted by

Mazen Khamis, 30 Dec 2026, with RC-025
