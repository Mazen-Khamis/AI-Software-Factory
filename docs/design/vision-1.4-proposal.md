# Vision 1.4 Proposal: Gap Analysis, Architecture Impact, Roadmap and Work Packages

Status: proposal of 27 Dec 2026, written with Claude for the owner's review. Nothing here changes an accepted requirement, record, policy or the vision. The owner decides each point. Accepted points then go through a change record (RC) as usual.

Sources compared: `docs/01-vision/vision.md` version 1.3 (26 Dec 2026); `docs/design/reference-v4.html` and `docs/design/function-map.md`; the owner's statement of 27 Dec 2026 (Observability, Control, Intelligence; the General Manager as central control interface; extensible agents and models); ADR-0001 to ADR-0024.

## 0. Summary

1. **Most of today's target is already in vision 1.3.** The agent team view and data flow view (section 4), the cinematic visual identity (section 5), the knowledge base and learning across projects (section 6), prioritising tasks and talking to the agent in charge (section 2), several projects in parallel (section 6) and team communication (section 2) are all part of the vision. They are excluded only from the **MVP** (section 11, "Not in the MVP"). For these the decision is about **scope and order**, not about a new vision.
2. **There are four real contradictions.** (a) The General Manager as central control interface is not described in the vision at all, and section 3 says the factory "should not feel like a classic chat interface". (b) Extensible agents and models conflict with R1 and N6. (c) R6 names the dashboard and the command line as accesses, but not a conversation. (d) C6 lists course dates that no longer match the current schedule.
3. **The three tasks Observability, Control and Intelligence fit the vision.** They are not named in it yet. Version 1.4 should name them, because they give the command center its structure.
4. **Architecture:** five cheap decisions now prevent rebuilding the command center later: one action catalog, one role registry as data, prepared actions as a record type, one chain read model, and findings kept as records. No knowledge base, learning engine, hosting or multi-user system is built now.
5. **Schedule risk.** S08 (12 Feb, MVP v0 at a public URL) and S09 (26 Feb, MVP v1 with test set and cost estimate = stage D) are fixed. Stage D is the measurement the vision rests on (S1, S2, S5, S7), and it must not be pushed back by the command center. The roadmap in section 5 is built around that.

## 1. Gap analysis

Categories: **Contradiction** (vision 1.3 says otherwise), **Missing requirement** (the vision allows it, but no requirement covers it), **Scope** (in the vision but outside the MVP), **Extension** (new, does not contradict), **Design** (presentation only).

| No. | Topic | Vision 1.3 says | Target today | Category | Proposal |
| --- | --- | --- | --- | --- | --- |
| G-01 | General Manager as central control interface | Not described. Stage B: "a General Manager". FR-188 and ADR-0021: it reads and advises. Section 3: "should not feel like a classic chat interface" | Understands, advises, plans, coordinates across projects and prepares actions; the human authorizes; the execution layer acts | **Contradiction** | New section on the General Manager (1.4, section 3a); sharpen the chat sentence; RC-P1 |
| G-02 | Conversation as an access | R6: dashboard, command line, interface for coding agents | GUI and conversation are equal accesses to the same functions | **Contradiction** (R6 incomplete) | Extend R6: every action has one definition and is reachable through the dashboard, the command line and the General Manager |
| G-03 | Extensible agents, models, teams, capabilities | R1: "roles and their sequence are given by the factory. I do not configure an agent team." N6: "freely configurable agent teams" is a non-goal. Section 9: "allowed agents and models" are part of the frame of a project, decided only by the owner | New roles, models and capabilities can be added without rebuilding the command center | **Contradiction** with R1 and N6; **in line** with section 9 | Reword R1: roles come from a registry that the factory maintains; the owner decides per project which roles and models are allowed; the sequence stays a factory rule. Keep N6 narrowed to "teams that design their own process or talk freely among themselves". RC-P2 |
| G-04 | Action classes | Section 9 "Who decides what" already has routine / prepares-I-decide / only me / frame. G4, N2 | Read-only, pre-authorized, approval required, as policy vocabulary | **Missing requirement** (content exists) | Name the classes in section 9; ADR maps them onto the policy kinds. RC-P3 |
| G-05 | Observability, Control, Intelligence | Implicit in sections 2, 6 and 12 | The three tasks of the command center | **Extension** | Add as section 2a; use them to group the views |
| G-06 | Agent team view and data flow view | Section 4 (interactive agent team, workflow view, data flow view); P9 real state. MVP: "Not in the MVP" | Team & Agents, Execution Flow | **Scope** | Keep in the vision. Move the read-only versions from real records into Next; the live graph stays Target |
| G-07 | Visual identity | Section 5: dark anthracite, neon accents, animated network connections, node graphs, "almost cinematic", but clear and functional. MVP: "a dark, readable design is enough" | Part of the product identity | **Scope** (identity in the vision, MVP sets the floor) | Version 1.4 makes the identity of section 5 binding for the command center; animations need a performance budget and respect reduced motion |
| G-08 | Knowledge base and learning | Section 6: controlled knowledge base across projects, nothing adopted without a check (X7); confidential projects read only. MVP: excluded; Diagnoser after the MVP | Intelligence: build knowledge, reuse experience, analyse failures | **Scope** | Keep in the vision. Next: findings (review findings, stop reasons, failures) are kept as records, so the knowledge base has material later. The knowledge base itself stays Target |
| G-09 | Verification Center with verification runs | R4, G3: only an independent run counts | Start a new verification run from the command center | **Missing requirement** | New FR: re-verify in CI, pre-authorized, a new evidence record. RC-P4 |
| G-10 | Backlog and priorities | Section 2: "prioritise tasks" | An owner-ordered backlog | **Missing requirement** | New FR; the order never changes a state (P2) |
| G-11 | Owner's own assessment of a change | J7, J8: approve or reject with a reason | Record one's own assessment beside the reviews | **Missing requirement** | New FR: an assessment note as a record, linked to the revision |
| G-12 | Decision brief | Section 9 "How a decision is prepared" | Shown in the inbox and on the approval | **Missing requirement** (display) | FR for the command center to show the six parts |
| G-13 | Session and later plans | FR-191, ADR-0019, ADR-0022 | No restart for a plan approved after the server start | **Missing requirement** | RC-P5 (open question 4 of C.2 part 1) |
| G-14 | GitHub state without a session | IR-025, IR-026 | Live display without a session | **Contradiction** with IR-025/026 (not with the vision) | RC-P6 |
| G-15 | Further models and providers | R3 (exchangeable coding agent), R8 (models by confidentiality), C2 (other providers allowed). MVP: one coding agent | OpenAI, Gemini, local models per role | **Scope** | No vision change; Target. The role registry (A-2) keeps it possible |
| G-16 | Team communication and talking to a role | Section 2 (team communication; talk to the agent in charge). R2: roles do not talk freely among themselves. MVP: excluded | Through the General Manager and per role | **Scope** | Version 1.4 clarifies: the human may address a role; roles still hand over only through artifacts (R2 stays) |
| G-17 | Quick tasks | Not covered | Capture without a project, promote later | **Extension** | Target; needs an FR when scheduled |
| G-18 | MVP views | Section 11: five views | V4 has about 20 screens | **Scope** | Version 1.4 keeps five MVP views as the minimum and lists the rest as Target, with the order set by the roadmap |
| G-19 | External dates | C6: 4 Dec, 11 Dec, 15 Jan, 29 Jan, 12 Feb, 26 Feb, 5 Mar, 19 Mar | Current course plan: S07 29 Jan, S08 12 Feb, S09 26 Feb, S10/S11 28 Feb, S12 5 Mar, business case 19 Mar | **Contradiction** (outdated constraint) | Update C6 from its source; the owner confirms the dates |
| G-20 | MVP done criterion 1 | "An invited person goes through J1 to J9 without my help" needs hosting (C.3) | Hosting postponed | **Open conflict** | Decide: keep it (C.3 before the end of the MVP) or narrow it for the course to the public read-only view plus a recorded demo. The answer to S08 from the lecturer decides it |
| G-21 | Maturity marks As-Is / Next / Target | Not covered | In the reference, hidden by default | **Design** | No vision change |

## 2. Proposed vision 1.4 (changes to version 1.3)

Only changed or new text is shown. Everything else stays as it is.

| Section | Change |
| --- | --- |
| Status | "Version 1.4, <date>." |
| **New 2a: Three tasks of the command center** | "The command center has three equal tasks. **Observability:** understand projects, agents, requirements, cost, activity, architecture and results, from real state only (P9). **Control:** start projects, set goals and priorities, coordinate work and decide, through the dashboard, the command line and the General Manager. **Intelligence:** build knowledge, reuse experience, analyse failures and improve the factory, without adopting anything unchecked (X7)." |
| 2, R6 | "Everything the factory can do is defined once as an action and is available through the dashboard, the command line and the General Manager, and through an interface for coding agents. Each access applies the same authorization." (rest unchanged) |
| 3, paragraph on chat | "The factory should not feel like a classic chat interface in which I give an AI model new tasks again and again. Conversation is one way to reach the factory; the work itself stays structured in requirements, plans, approvals and evidence." |
| 3, R1 | "The roles come from a role registry that the factory maintains, and their sequence is given by the factory. For every project I decide which roles and models are allowed. I do not design the process of a team." |
| **New 3a: The General Manager** | "The General Manager is the intelligent control interface of the whole factory. It understands my intent, analyses the state of the projects, advises, plans, coordinates and prepares actions across projects. It never signs and never executes by itself: a prepared action is a record that names its class and what it would change. The authorization and policy layer decides whether the action may run; the deterministic execution layer carries it out and records it. Example: 'Analyse project A, find the open requirements, prepare a plan and show me which decisions you need.'" |
| 4 | Add: "In the MVP the agent team view and the workflow view are read from the records. The live, animated representation follows after the MVP." |
| 5 | Add: "The command center follows this identity from its first version. Animations convey state, keep a performance budget and respect a reduced-motion setting." |
| 6 | Add: "Already in the MVP, findings are kept as records: review findings, reasons of stops, failed verifications. They are the material of the later knowledge base." |
| 9, Who decides what | Add a column "Action class": routine = pre-authorized; engineering choices and code changes = approval required (graded approvals of a plan may pre-authorize routine changes); risks and exceptions = approval required with a reason; frame = approval required, human key only. Add a row: "Read-only (analyse, explain, compare) – no decision – read-only". |
| 9, Roles | Add the General Manager (prepares, coordinates; hands over to me; result: prepared actions and briefs) and the Security Engineer (already in stage B). |
| 11, MVP | Command center: "five views as the minimum; the views of section 2a follow the roadmap". Add a row "General Manager: reads across projects and prepares actions; I authorize them". Keep "Not in the MVP", narrowed by what moves into Next (section 5 of this proposal). |
| 11, done criterion 1 | According to the owner's decision on G-20 |
| 16, N6 | "Agent teams that design their own process or converse freely among themselves." |
| 17, C6 | Current dates, after checking the source |
| 19 | Unchanged |

## 3. Architecture impact assessment

The question for each future function: **what must exist now so that it can be added later without rebuilding the command center?** The rule against overengineering: build the extension point only where it is cheap now and expensive later. Build no system without a user.

| No. | Decision now | Why now | What is *not* built now | Effort |
| --- | --- | --- | --- | --- |
| A-1 | **One action catalog.** Every action (approve, start, pause, raise budget, re-verify, answer, ship, …) is defined once in the application layer, with its class, the policy clause it needs, its input and its effect. The browser, the command line and later the General Manager call the same catalog | Without it, the General Manager would need its own copy of every action, or the browser routes would have to be rewritten. ADR-0018 already routes browser actions through the core; the catalog makes that explicit | No natural-language parser, no autonomous agent | Small to medium |
| A-2 | **Role registry as data.** Roles in one file (id, AI or deterministic, model, where it runs, what it reads and writes, team). The command center reads it; nothing is hard-coded in the frontend | Extensible roles and models (G-03), the agent team view (G-06) and further providers (G-15) all read the same data. ADR-0020 (project agent teams) is the starting point | No UI to create roles; no new providers | Small |
| A-3 | **Prepared action as a record type.** A proposal has a stable shape (who prepared it, the action from A-1, the input, class, effect, state). It lives in the operational state, not in the engineering records, and is executed only through A-1 | The General Manager (G-01) produces exactly this. If the shape exists, the GM can be added without changing the inbox or the signing dialog | The GM's planning logic | Small |
| A-4 | **One chain read model.** One server resource gives, per requirement, the nine links (intent, requirement, plan, run, tests, evidence, reviews, approval, merge) with IDs, times, roles and cost. Overview, inspector, traceability matrix, execution flow and the agent team view derive from it | Otherwise every view queries records on its own, and the flow and team views would be built twice | No graph engine | Medium |
| A-5 | **Findings as records.** Review findings, stop reasons (ADR-0024) and failed verifications are kept as records with a stable schema | The knowledge base (G-08) needs material it can trust; collected later, it would be missing | No knowledge base, no learning, no Diagnoser | Small |
| A-6 | **Design system once.** Tokens, components and patterns of the design concept: CSS on `tokens.css` and own React components, libraries per ADR-0017 and ADR-0028, including the node-graph and grid language of section 5 | Each later screen reuses it; the identity is not added afterwards | No cinematic animations in the first step | Medium |
| A-7 | **Event stream as the only live source.** Live views subscribe to the existing event stream, fed from records and the operational state | The live agent graph later needs exactly this | No telemetry system | Small (it exists) |

Explicitly **not now**: the knowledge base store, the learning engine, multi-user and sign-in, hosting, a provider abstraction beyond the coding-agent adapter, autonomous GM loops, an agent-to-agent message bus (R2 forbids it anyway).

Records this needs: ADR-0025 action catalog and action classes (A-1, G-04); ADR-0026 role registry (A-2, G-03); ADR-0027 prepared actions and the General Manager (A-3, G-01); a decision on ADR-0024 (A-5). A-4, A-6 and A-7 fit within ADR-0017 and ADR-0018. Corrected on 30 Dec 2026: A-6 and package D0 named shadcn/ui, Tailwind and Storybook, which ADR-0017 and ADR-0028 do not take.

## 4. Implementation roadmap

| Function | As-Is | Next | Target |
| --- | --- | --- | --- |
| Records, signatures, gate, plans, graded approvals, session at server start | ✓ (v0.4.0, C.2 part 1) | | |
| Command center: drafts, plans, runs, inbox, approvals from the browser, public view | ✓ | | |
| Plans carry on by themselves inside a session | ✓ (VR-023) | | |
| Design system and visual identity (A-6) | | ✓ | Animated graphs, data streams |
| Action catalog (A-1), signing dialog with signer kinds | | ✓ | |
| Action classes in policy and UI (G-04) | | ✓ after RC-P3 | |
| Overview, next step, decision brief, inbox | | ✓ | |
| Chain read model (A-4); Engineering with 9 links, code and diff | | ✓ | Change impact preview (J9) is stage D |
| Operations, Live Operations, board with record states | | ✓ | |
| Backlog (G-10) | | ✓ after its FR | |
| Verification Center; re-verify in CI (G-09) | | ✓ (gates); re-verify after RC-P4 | |
| Owner's assessment record (G-11) | | ✓ after its FR | |
| Role registry (A-2), Team & Agents read-only | | ✓ after RC-P2 (R1 wording) | Adding roles, models per role, further providers |
| Execution Flow read from records (A-4) | | ✓ | Live animated flow |
| General Manager v1: reads across projects, prepares intents, plan start or pause, budget changes; you authorize (A-3) | | ✓ after RC-P1 | GM plans across projects; delegation; multi-step coordination |
| Findings as records (A-5) | | ✓ with ADR-0024 | Knowledge base, learning, Diagnoser |
| Session covers later plans (RC-P5); GitHub state without a session (RC-P6) | | ✓ after the RCs | |
| Stage D: comparison, hidden test set, cost estimate, change impact preview | | ✓ (S09) | |
| Hosting and sign-in (C.3) | | | ✓ (or earlier if G-20 requires it) |
| Quick tasks, knowledge & memory, shared knowledge, team communication | | | ✓ |

**Order and dates.** Stage D must be ready for S09 on 26 Feb, and its runs and the hidden test set take time. Proposal:

| Window | Content |
| --- | --- |
| 27 Dec – 5 Jan | Owner: decide this proposal; vision 1.4, RC-P (proposal); ADR-0025 to ADR-0027 as proposals by the agent, accepted by the owner |
| 6 Jan – 25 Jan | C.2 part 3: packages D0 to D9 below, in waves; VR-024 |
| From 19 Jan, in parallel | Stage D preparation: the four prepared changes, the hidden test set by someone else (task for the group), the measurement protocol |
| 26 Jan – 8 Feb | D10 (General Manager v1), D11 (animations, if time is left); S07 architecture sketch updated on 29 Jan; S08 on 12 Feb |
| 9 Feb – 25 Feb | Stage D runs, evaluation, cost estimate; no new command-center features |
| 26 Feb – 5 Mar | S09, governance and rollout (S10/S11), demo day (S12) |

## 5. Work packages (revised D0–D11)

Integration as proposed: branch `wp/c2-v4`, one branch and one draft PR per package against it, reviews, merges into the integration branch, one PR to main at the end, live acceptance VR-024. **Precondition:** vision 1.4 and ADR-0025 to ADR-0027 are decided. Packages that depend on an RC start only after it.

| Package | Content | Depends on |
| --- | --- | --- |
| D0 Foundation | Design system from the design concept (A-6): CSS on `tokens.css` and own React components, libraries per ADR-0017 and ADR-0028, fonts (OFL), grid and node-graph language, app shell, status bar with session, light and dark, Playwright screenshots | – |
| D1 Action catalog | A-1 in the application layer; existing browser and CLI actions moved onto it, unchanged in behaviour; class metadata; signing dialog with signer kinds and reason field | ADR-0025 |
| D2 Chain read model | A-4 as one server resource; event stream feeds it (A-7) | – |
| D3 Overview and inbox | Next step, figures, decision brief, signatures list | D0, D1, D2 |
| D4 Engineering | 9 links with real content, diff, traceability matrix, owner's assessment record (after its FR) | D0, D2 |
| D5 Operations | Plan page, Live Operations, board with record states, backlog (after its FR) | D0, D2 |
| D6 Verification Center | Gates from records; re-verify in CI (after RC-P4) | D0, D1, D2 |
| D7 Portfolio, Costs, Repositories, Settings | Read views; policy and session shown | D0 |
| D8 Roles and flow | A-2 role registry file and loader; Team & Agents read-only; Execution Flow from D2 | D0, D2, ADR-0026 |
| D9 Fixes of VR-023 and findings records | V2, V4, V5, V6, V7, V10, V11; A-5 with ADR-0024 | – |
| D10 General Manager v1 | A-3 prepared actions; GM reads across projects and prepares intents, plan start or pause, budget changes; execution only through D1 | D1, ADR-0027, RC-P1 |
| D11 Motion | Animated artifact graph and agent graph from live state, performance budget, reduced motion | D0, D8 |

**For the owner to decide** (one line each is enough):

1. Accept the direction of vision 1.4 in section 2 (yes / changes)?
2. R1 and N6 as proposed in G-03?
3. The General Manager section 3a as proposed?
4. G-20: keep the done criterion "invited person without my help", or narrow it for the course?
5. Check the C6 dates against their source?
6. The window plan in section 4, especially no new features from 9 Feb?

## 6. Existing issues and what they lack

The idea issues #76 to #105 already cover a large part of the target. Every gap is mapped to an issue. Where none covers it, a new issue is proposed; where one covers it only in part, an addition is proposed.

| Gap | Existing issue | Action |
| --- | --- | --- |
| G-01, G-02 General Manager as central control interface; conversation as an equal access | none | **New issue:** "General Manager as the control interface of the factory" (prepares, policy classifies, execution layer acts; examples; links to ADR-0027) |
| G-04 action classes and one action catalog | none | **New issue:** "One action catalog with action classes" (links to ADR-0025) |
| G-03 extensible roles; agent management (responsibilities, teams, models, providers, capabilities, tools, memory, permissions, history, cost, quality) | #100 (providers, gateway), #77 (provider management), #79 (memory), #78 (isolation) | **New issue:** "Agent registry and agent management" that links #100, #77, #79, #78 (links to ADR-0026) |
| G-06 agent team view and execution flow from records | #76 (living architecture) covers the architecture, not the collaboration | **Add to #76:** agent team view and execution flow, read from records first, live later |
| G-08 knowledge base, learning, findings as records | #79, #105, #99, #104, #103 | **Add to #79:** findings as records (review findings, stop reasons, failed verifications) as the first, cheap step; X7 and confidential projects (vision 6) |
| G-09 re-verify in CI from the command center | none | **New issue** (RC-P4) |
| G-10 backlog ordered by the owner | none | **New issue** |
| G-11 owner's own assessment as a record | none | **New issue** |
| G-13 a session covers plans approved after the server start | none (question 4 of C.2 part 1) | **New issue** (RC-P5) |
| G-14 GitHub state without a session | none (question 6) | **New issue** (RC-P6) |
| G-15 further models and providers, routing | #100, #101 | none |
| G-16 team communication, talking to a role | #102 covers channels outside the command center | **Add to #102:** talking to a role inside the command center; R2 stays (roles hand over through artifacts) |
| G-17 quick tasks | none | **New issue** (Target) |
| G-20 hosting and sign-in | #77 | none |
| Finding of C.2-P11: on Windows, `git` and `gh` are looked up in the current folder before `PATH` | none | **New issue** (security, every command of the factory) |

Rule from now on: whenever the gap analysis or a package finds something that no issue covers, the issue is created or extended in the same step.
