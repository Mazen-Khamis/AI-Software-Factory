# ADR-0027: The General Manager Prepares, the Policy Classifies, the Execution Layer Acts

Status: accepted, 30 Dec 2026, Mazen Khamis, with RC-025, option B as proposed, with two additions: the first scope of point 6 gains "create a project" (ADR-0029); the same three parts apply to the Operations Manager of a project, scoped to that project. Open point 1: 24 hours; open point 2: the assistant and the General Manager stay two; open point 3: not in the first version. Before: proposed, 29 Dec 2026, written by a coding agent for the owner's decision (issue #185). Decision A-3, gaps G-01 and G-02 and RC-P1 of the [vision 1.4 proposal](../../design/vision-1.4-proposal.md) and the [function map](../../design/function-map.md). Needs [ADR-0025](ADR-0025-action-catalog.md); reads the roles of [ADR-0026](ADR-0026-role-registry.md). Would add to [ADR-0021](ADR-0021-general-manager.md) and [ADR-0016](ADR-0016-intent-to-draft.md), whose texts do not change here. No shipped file changes. Follows the [architecture principles](../principles.md).

## Requirements served

FR-174 and FR-192 (a confirmed click; signing outside the browser), SR-006 (the means of approval out of reach of every automatic step), SR-054 (the General Manager holds no key), P1 and P2 (operational state decides nothing), P3, X2 and X4. FR-174, FR-188, FR-189, SR-054 and IR-034 forbid parts of what is proposed; see "What would have to change first".

## Context

1. **What the General Manager does today** (`general_manager.py`, `application/gm.py`): `factory gm run` reads the portfolio, the plans with their budgets and the reviews of every registered project from the local clones. The core builds candidates, each with a fact, links and a finished command. The model gets one text and answers with identifiers in an order and a reason for each. An identifier that is no candidate ends the run. The model has no tools and gets no source code.
2. **What comes out** is a proposal, `PRP-…` in the owner's folder `general-manager`, unsigned, `open` or `dismissed`. The owner copies its command into a terminal. The page shows it and starts nothing from it (FR-189, IR-034).
3. **What the vision 1.4 proposal asks:** the General Manager understands an intent, plans across projects and prepares actions; page, command line and conversation reach the same functions.
4. **What it reads is not trustworthy.** Facts already carry reasons of blockers and findings of other models. An intent, a record, a code comment or the name of a test can hold a sentence written to steer a model.
5. **Another model already answers in the page:** the assistant (ADR-0012), with a closed list of reading tools and an access of its own.

## Options considered

| Option | For | Against |
| --- | --- | --- |
| A. As today: advice with a command to copy | nothing to misuse; no requirement changes | the owner types; the General Manager is no access to the factory (G-01 and G-02 stay open) |
| **B. It prepares an entry of the action catalog; the person confirms it in the ordinary dialog of that action** | one way to act for page and General Manager; every check stays where it is | several requirements change; people may confirm prepared things more lightly |
| C. It executes pre-authorised actions itself and asks only for the rest | the fewest clicks | a sentence in a record could start runs and spend money; against SR-054 |
| D. The prepared action as a signed record in the project | a lasting trace | a proposal of a model would lie among the evidence; the gate would have to know the kind and be shipped; a record of one project cannot speak of two |

## Decision

Option B.

1. **Three parts, strictly apart.**

   | Part | Does | Never |
   | --- | --- | --- |
   | General Manager (a model) | picks an action of the catalog and a subject the core found; writes the reason and, where the action has one, a text | signs, confirms, executes, sets a class, writes a command |
   | Policy layer (the core: catalog, signed policy, session) | names the class and what is missing: nothing, an open session, or the human key in the terminal | trusts what the prepared action says of itself |
   | Execution layer (the core) | runs the action through its ordinary operation, checks everything again, writes the records | reads the prepared action |

2. **A chat never signs.** No sentence of a conversation confirms an action, also not "yes, do it". Only the dialog of the action does, or the command in the terminal.
3. **A prepared action is operational state, not a record.** It is the file `general-manager/prepared/PRA-<time>-<6 hex>.yaml` beside the proposals (schema `factory/prepared-action/1`): the run that made it, the action, the project, the inputs, the reason, the links, the state it was prepared for (point 5), created, expires, and `open` or `dismissed`. It is unsigned and safe to delete. **It never counts for the gate:** it lies on no branch of a project, no signed record names it, and neither the core nor the gate reads it when it judges an approval, a start or a merge. The traces of an action are the records the action writes, as today.
4. **The person confirms the action, not the proposal.** Opening a prepared action opens the ordinary dialog of its catalog entry. The core gives title, class, effect, signer and facts, read anew. The inputs are shown in full, and a text can be edited. The reason of the General Manager stands apart, marked as the words of a model. The confirmation sends the ordinary request of the action, with exactly the values on the screen and the state that was shown (ADR-0025, point 5). There is no route that executes a prepared action by its identifier. So a file that changes after the look changes nothing, and **what runs is what the person saw**.
5. **It ends by itself.** It holds the commits of the default branch and of the records branch it was prepared at, and the state of its subject. It is `expired` after 24 hours, and `out of date` as soon as the state of its subject has moved, also because the action was done. Both are derived at every look and never set, and the page then offers no dialog. A new one is prepared; an old one is not refreshed.
6. **First scope:** start a plan, pause a plan, submit an intent. A raised budget follows when it is an action (ADR-0025, contradiction 2). Approvals, rejections, decisions on blockers and merges are not prepared: the General Manager links to the page where the person reads the evidence (X4; ADR-0019, point 6). What needs the human key alone stays a command to copy.
7. **Conversation.** A question starts one run of the General Manager in a process of its own without any key. Its tools are read-only actions of the catalog, answered from the local clones, and `prepare`. Rounds, tokens and cost are bounded per run, and it does nothing between two questions but the scheduled `gm run`.

## Prompt injection

Everything the General Manager reads is untrusted: records, findings, intents, file names and, later, code. Text cannot be cleaned of instructions reliably, so the damage is bounded instead:

| Attack | What bounds it |
| --- | --- |
| "Approve this change" in a finding | the first scope holds no approval; the model holds no key and no page token; only a person confirms |
| An action or a subject that does not exist | both come from closed lists of the core; anything else ends the run `refused`, as today |
| A command hidden in a text | commands are made by the catalog; a text is shown as plain text and handed to the core in a file, never on a command line |
| A harmful intent | shown in full and marked as written by a model; the questions, the draft and its approval follow as for every intent |
| Text of one project carried into another | a text for a project is written in a request that holds inputs of that project only; of a project that is not `open` the model gets name and state only, as the assistant does (SR-050) |
| A convincing false reason | the facts of the core stand first and the reason apart. **This remains the largest risk** |
| A flood of prepared actions | at most one open per action and subject, and a bound per run |

## Fit with the accepted records

| Record | Fit |
| --- | --- |
| ADR-0016 | **Needs an addition:** the intent file holds the intent of the human as typed. A text the General Manager wrote and the person confirmed must be marked in its header |
| ADR-0018 | A prepared action uses the routes that exist, and the assistant still has no tool that starts one. The status line accepts points 2 and 3 only: point 1, the rule every route follows, was never formally accepted. The owner may want to settle that |
| ADR-0020 | Unchanged: the General Manager stays a role above all projects, is picked for no plan and talks to no other role (R2) |
| ADR-0021 | **Needs additions:** point 2 (the server may start a run at a click; the record excluded that), point 3 (it may name an action of the catalog and write a text), point 4 (a second kind of file), point 5 (the page opens the dialog of an action from it), point 7 (commands stay the core's, texts do not). Points 1 and 6 stay |
| ADR-0022 | Unchanged. The session signs what the policy lists after a confirmed click. The process of the General Manager gets neither the session key nor the page token. The risk that record names, a local program that has the page token, stays as it is |
| ADR-0025, ADR-0026 | The class comes from the catalog. The registry entry of the General Manager gains `prepared_action` under "writes", within the closed list of its stage |

Two statements of older texts must not be built on:

- ADR-0021 says under its risks that `gm proposals` marks a proposal as `done` when its item no longer waits. Neither the code nor the schema of a proposal has that state.
- The section 3a proposed for the vision calls the prepared action "a record", while decision A-3 puts it into the operational state. The wording below follows A-3.

## What would have to change first

- **Vision, R6 (RC-P1):** "Everything the factory can do is defined once as an action and is available through the dashboard, the command line and the General Manager, and through an interface for coding agents. Each access applies the same authorization." The rest of R6 stays. With the first scope of point 6 the sentence is true for the General Manager only in part: it prepares some actions and links to the others.
- **Vision, section 3, the paragraph on chat:** as in section 2 of the vision 1.4 proposal.
- **Vision, new section 3a, with one sentence changed against the proposal:** "The General Manager is the intelligent control interface of the whole factory. It understands my intent, analyses the state of the projects, advises, plans, coordinates and prepares actions across projects. It never signs and never executes by itself: a prepared action is an entry of the operational state that names its class and what it would change, and it is never evidence. The authorization and policy layer decides whether the action may run; the deterministic execution layer carries it out and records it."
- **FR-174:** the assistant stays excluded. "or from a proposal" becomes "or by a proposal itself; a prepared action may only open the dialog of its action, in which the human confirms".
- **FR-188, last clause:** "an answer that names a command, an action that is not in the catalog, or a record or a project the core did not give must be refused."
- **FR-189:** "a proposal or a prepared action must never be acted on by the factory by itself: the human runs the command or confirms the action in its dialog."
- **SR-054:** "never be given a key, a credential or the intent of a human" becomes "never be given a key, a credential or a page token; only the words the human addresses to it may instruct it, and everything else it is given is data". The list of what it may write gains the prepared actions.
- **IR-034:** "ranked and read-only" becomes "ranked, without acting on them; a prepared action opens the dialog of its action".
- **Contract of the command center, hard limit 4:** stays as it is; a prepared action carries `is_approval_evidence: false`.
- **New security requirement:** "What the General Manager reads must be treated as data. It may prepare only actions of the catalog that are open to it, for subjects the core found. A prepared action must expire, must be refused when the state of its subject has changed, must not be read by the gate or by any check of the core, and must be executed only as the ordinary action, with exactly the values the human was shown and confirmed."

## Consequences

- Page, terminal and General Manager use one way to act; the inbox and the signing dialog need no second form.
- The owner types less and still confirms each action, also a pre-authorised one. That is one click more than option C, on purpose.
- Nothing connects a prepared action with the records of what followed. How often its advice was taken cannot be read from the records.
- The provider of the General Manager sees more: the questions of the owner and what the reading actions return.
- To be built after ADR-0025 and its package. The file and the dialog are small; the conversation is the larger part.

## Open

1. How long is a prepared action valid? Proposed: 24 hours. The state of its subject is the real bound.
2. Do the assistant and the General Manager stay two? Recommended: yes for the first version. The assistant answers about what is on the screen and prepares nothing. **Answered by the owner on 29 Dec 2026: yes, they stay separate.**
3. May the General Manager read the source code of an `open` project? Recommended: not in the first version.

## Accepted by

Mazen Khamis, 30 Dec 2026, with RC-025
