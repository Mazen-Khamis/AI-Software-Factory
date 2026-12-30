# ADR-0025: Every Action Is Defined Once, With One of Three Classes

Status: accepted, 30 Dec 2026, Mazen Khamis, with RC-025, option B as proposed; open point 1: no, a pre-authorised action needs no open session; open point 2: yes, the pause works without a session, in a change of its own. The changes named under "What would have to change first" are made by RC-025 and vision 1.4. Before: proposed, 29 Dec 2026, written by a coding agent for the owner's decision (issue #186). Decision A-1, gaps G-02 and G-04 and RC-P3 of the [vision 1.4 proposal](../../design/vision-1.4-proposal.md) and the [function map](../../design/function-map.md). Builds on [ADR-0018](ADR-0018-actions-from-the-browser.md) and [ADR-0022](ADR-0022-session-at-server-start.md); the text of no accepted record changes. [ADR-0026](ADR-0026-role-registry.md) and [ADR-0027](ADR-0027-prepared-actions.md) belong to it. No shipped file changes. Follows the [architecture principles](../principles.md).

## Requirements served

FR-195 (command line and server reach the same operations), IR-021 (every action of the page has a command), FR-192 (the owner's authority is signed in the terminal or in a session), FR-171 and SR-056 (the policy sets the scope of a session), FR-183 (graded approvals), R6 and G4.

## Context

1. An action is one function of `src/factory/application/`, and command line and server call the same one (FR-195). **What is known about the action is not in one place.** It stands in:

   | Place | What it holds |
   | --- | --- |
   | `cli/app.py`, `build_parser` | words, options, help; beside it `HUMAN_KEY_COMMANDS` |
   | `application/context.py`, `READING`; `cli/commands/_shared.py`, `REGISTRY` | which commands keep passed checks in the local cache; which span all projects |
   | `center/routes.py`, `ACTIONS` and `decide` | routes, typed fields, `owner` (needs a session) |
   | `center/jobs.py`, `LONG`; `center/carry_on.py`, `WORDS` | which run as a job; which go on without a click |
   | `center/next/src/actions.ts`, `table` | label, route, command, `owner`, policy kind, all a second time and by hand |
   | the operations themselves, through `application/keys.py` | the key and the policy kind that really count |
   | `schemas/factory-policy-1.schema.json`, `session.approves` | the six kinds: `change`, `plan-change`, `states`, `plan`, `decision`, `plan-control` |

2. No place names a class. Section 9 of the vision has the content ("Who decides what"), the policy has kinds, the page has `owner`.
3. The copies already differ (section "Contradictions found"). A General Manager that prepares actions (ADR-0027) would need one copy more.

## Options considered

| Option | For | Against |
| --- | --- | --- |
| A. Leave it; write the classes into the documents only | no work | the copies go on drifting; ADR-0027 needs its own list |
| **B. One catalog in the core; the classes are mapped onto the policy kinds** | one definition, tested against every access; no signed file and no gate changes | a refactoring of all accesses with no new function for the owner; one more table to keep right |
| C. The classes as words of the signed policy | the owner could move an action from one class to another | every policy is signed again, core and gate change and are shipped (ADR-0008); a policy could turn an approval into a routine step |
| D. A policy engine, for example Open Policy Agent | made for such rules | a second language and a new dependency for about forty fixed rows; the gate runs with the standard library only |

## Decision

Option B.

1. **One catalog**, `src/factory/application/actions.py`: a closed tuple with one entry per action: identifier, title, class, command, typed inputs and their bounds, the state it is bound to (point 5), the policy kinds it needs, who signs, whether a reason is required, whether it may go on without a click (only what FR-191 names), and its effect in one sentence. It points to the function of the application layer and holds no logic.
2. **Three classes.**

   | Class | Meaning | Signed by |
   | --- | --- | --- |
   | `read_only` | changes nothing of a project, of GitHub or of what another action reads; a cache or a log of use may be written | nobody |
   | `pre_authorised` | changes something and needs no new decision: an authority that still holds covers it, or it puts nothing in force (the text of an intent, a file of this machine) | the recording key or nobody; the end of a session its own key |
   | `approval_required` | the person decides this one case | the human key; or the session key, where the policy lists the kind. A pause and a resumption stay with the recording key, as the person's recorded word (ADR-0019, point 3) |

3. **The class describes, it permits nothing.** The operations of the core, the signed policy and the gate decide as today. No request, no policy, no role and no model can set or change a class. An action without an entry cannot be started from the page and cannot be prepared.
4. **The policy keeps its six kinds.** Classes do not enter it. An action that needs the human key alone has no kind, so no policy can hand it to a session.
5. **An approval is bound to what was shown.** The catalog names the state the person saw (the commit of a draft, the states of a plan or a task, the run). The request carries it, and the core refuses when it has moved. `--draft-head` (issue #150) does this for drafts today.
6. **Everything else is made from the catalog or tested against it.** The routes take path, fields and `owner` from it; `actions.ts` becomes a generated file, as the types of the contract are; the parser stays by hand. One test compares the catalog with the parser, the routes, the contract and the page, in both directions.
7. **First step:** move the existing actions, unchanged in behaviour. The contradictions below are corrected in changes of their own.

## The actions today

Read from the code at a049a41. "In the page" names the operation of `routes.py`; "–" means terminal only. In the last column "session" is the session key under the policy and "human" the human key.

| Command | In the page | Class | Policy kind | Signed by |
| --- | --- | --- | --- | --- |
| `doctor`, `inbox`, `status`, `chain`, `overview`, `portfolio`, `workflow`, `graph`, `use`, `look`, `roles`, `shipped`, `plan list`, `plan status`, `session status`, `projects list`, `gm proposals` | partly, as reading resources | read_only | none | nobody |
| `serve` without `--session`; `init --dry-run`, `ship --dry-run` | – | read_only | none | nobody |
| no command | the assistant, `POST /v0/ask` | read_only | none | nobody |
| `intent` (a text, `--answers`, `--reject`, or to continue) | `submitIntent`, `answerQuestions`, `rejectDraft`, `continueDraft` | pre_authorised: puts nothing in force | none | recording key |
| `run` | `startRun` | pre_authorised by the approval of the states | none | recording key |
| `resume`, `verify` | `resumeRun`, `verifyRun` | pre_authorised by the work order | none | recording key |
| `plan run` | `startPlan` | pre_authorised by the approval of the plan | none for the start; `plan-change` for the approvals of grade 1 inside it | recording key; session for grade 1 |
| `merge` | `mergeChange` | pre_authorised by the approval of the change | none | recording key; the gate decides |
| `merge owner` | – | pre_authorised by the signed owner commit | none | nobody; the gate decides |
| `pull` | the server, without a click (FR-191) | pre_authorised: forward only | none | nobody |
| `export` | – | pre_authorised by the level `open` of the frame | none | nobody |
| `gm run` | – | pre_authorised by its configured limits | none | nobody |
| `gm dismiss`, `projects add`, `projects remove` | – | pre_authorised: files of this machine | none | nobody |
| `session close` | `closeSession` | pre_authorised by the grant; it only ends authority | none | session |
| `approve task` | `approveStates` | approval_required | `states` | human or session |
| `approve task --from` | `approveDraft` | approval_required | `states` | human or session (owner commit and approval) |
| `approve plan` | `approvePlan` | approval_required | `plan`, within `budget_per_plan_usd` | human or session |
| `approve plan --from` | `approvePlanDraft` | approval_required | `plan` and `states` | human or session (owner commit and approval) |
| `approve change`, `reject` | `POST /v0/changes/{run}/approve` and `/reject` | approval_required; `reject` with a reason | `change` | human or session |
| `decide` | `decideBlocker` | approval_required, with a reason | `decision`; never for `budget_exceeded` | human or session |
| `plan pause`, `plan resume` | `pausePlan`, `resumePlan` | approval_required; `pause` with a reason | `plan-control` in the page, none in the terminal | recording key, at the person's word |
| `session open`, `serve --session` | never (FR-174) | approval_required | none: human key only | human |
| `init`, `ship` | – | approval_required, each step confirmed | none: human key only | human |

An owner change by hand (frame, policy, list of signers, budget of a plan) is no action of the factory: the owner signs the commit, and `merge owner` merges it (ADR-0009).

## Contradictions found

| No. | What | Where |
| --- | --- | --- |
| 1 | The function map says that a pre-authorised action needs "an existing approval and the open session". Today no open session is needed to start a run or a plan, to merge or to send an intent, and an intent has no approval before it. This record follows the code. | function-map.md, section 2; `routes.py`, `owner` |
| 2 | **"Raise the budget" is no action.** It is a change of the plan file by the owner and then `approve plan`. The General Manager names `approve plan` alone; with the file unchanged and approved, that command writes nothing. | `general_manager.py`, `candidates`; `plan.py`, `approve_plan_states` |
| 3 | Raising a budget needs a reason (vision, section 9). No command asks for one: the note of an approval is optional, and the page does not offer it. | `app.py`; `actions.ts` |
| 4 | `approvePlanDraft` needs the kinds `states` and `plan`; the page names `plan` only. | `plan.py`, `_approve_plan_draft`; `actions.ts` |
| 5 | ADR-0022, (b), counts the closing of a session among the kinds the policy must list; the policy has no word for it. The page offers the button, and the core refuses it without a terminal (issue #183). | `factory-policy-1.schema.json`; `session.py`, `session_close` |
| 6 | The approvals of a task and of a plan that are already on `main` are not bound to what was shown. The dialog notices a change it has loaded; the core does not. | `routes.py`, `approveStates`, `approvePlan` |
| 7 | With a session open, `approve change` in the terminal takes the session key by itself; `reject`, `decide`, `approve task` and `approve plan` take the human key unless `--session` is typed. | `keys.py`, `_approving_key`, `_rejecting_key` |
| 8 | `HUMAN_KEY_COMMANDS` lacks `approve plan`: after a refused signature the owner is told to check the recording key. | `app.py`, `_after_a_failed_signature` |
| 9 | A pause only stops work, but the page can pause a plan only while a session is open. | `routes.py`, `pausePlan` |
| 10 | `READING` is no list of read-only actions: it holds `projects add`, `gm run` and `gm dismiss`, which write files of this machine. | `context.py` |

## What would have to change first

- **Vision, section 9, "Who decides what" (RC-P3):** a column "Action class": "Routine within an approved plan: pre-authorised. Engineering choices: approval required. Every code change: approval required; an approved plan and an open session may pre-authorise a routine change (grade 1). Risks and exceptions: approval required, with a reason. Frame of a project: approval required, human key only." And a row: "Read-only | Analyse, explain, compare | No decision; nothing changes".
- **New functional requirement:** "Every action of the factory must be defined once, with its class (read-only, pre-authorised, approval required), its inputs, the kinds of the policy it needs, who signs it and its effect. The command line, the command center and the General Manager must offer no action without a definition. The class must be shown before an action is confirmed and must never permit what the core, the policy or the gate refuses."
- **New security requirement, for contradiction 6:** "An approval asked for in the command center must name the state that was shown; the core must refuse it when that state has changed."

R6 of the vision (G-02) is worded in ADR-0027.

## Additions to accepted records

None for the catalog itself. Contradiction 5 needs one sentence in ADR-0022, (b): the closing of a session needs no kind in the policy, because it only ends authority. Contradiction 9 needs an addition to ADR-0019, point 3: the owner wants to pause without a session (open point 2).

## Consequences

- An action is changed in one place, and a test names every access that does not follow.
- The page can show the class, the signer and the policy kinds without a list of its own (P9).
- The first step is a small to medium package and brings the owner nothing visible.
- **Remaining risk:** a wrong class misleads the person, for example "pre-authorised" on an action that needs a decision. It lifts no check, because no check reads it. The table above is what the owner reviews.

## Open

1. Must a pre-authorised action have an open session in the page, as the function map says? Recommended: no, as today. A session adds no authority to an action it does not sign. **Answered by the owner on 29 Dec 2026: no.** A pre-authorised action has no session mode of its own.
2. Should the pause work without a session (contradiction 9)? Recommended: yes, in a change of its own. **Answered by the owner on 29 Dec 2026: yes.** The pause is an action of its own, apart from the resumption, which keeps its rule. ADR-0019, point 3, needs its addition first.

## Accepted by

Mazen Khamis, 30 Dec 2026, with RC-025
