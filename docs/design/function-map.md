# Command Center Reference V4: Function Map and Deviations from Vision 1.3

Status: proposal of 27 Dec 2026, written with Claude for the owner's review. It accompanies `docs/design/concept-v7.html`. The design concept is SYNAPT V7 since 30 Dec 2026; it is a concept, not a template to copy. The reference embeds the fonts Inter, Space Grotesk and DM Mono, all under the SIL Open Font License 1.1.

The HTML reference is a **concept**, not a specification of pixels: it fixes the structure, the screens, the interactions and the visual character. Colours, spacing and details may change during implementation, as long as the character stays (a distinct, futuristic command center, not a generic admin dashboard) and `tokens.css` stays the only source of colours and fonts (ADR-0017).

The HTML reference shows the **finished product** (Target). This file says, for every screen and function, what exists today (As-Is), what the next stage builds (Next) and what only the target shows (Target). It also lists where the reference goes beyond vision 1.3.

**A function that the reference shows is not approved for implementation by being shown.** Implementation follows the roadmap. Where a function goes beyond vision 1.3, it needs a change record (RC) first.

The maturity marks can be shown in the reference with the button "Maturity" in the status bar (or `/maturity` in the command palette). They are hidden by default.

## 1. Legend

| Mark | Meaning |
| --- | --- |
| As-Is | Exists in v0.4.0 or on main after C.2 part 1 (VR-023) |
| Next | Planned for C.2 (vision 1.3, section 11, row C.2) or for the rest of the MVP |
| Target | Part of the vision, but not of the MVP, or beyond vision 1.3 |
| RC | Needs a change record before it is built (see section 4) |

## 2. Principles the reference keeps everywhere

1. **A chat never signs.** The General Manager understands, advises, plans, coordinates and prepares actions. The authorization and policy layer decides whether an action may run. The deterministic execution layer carries it out and writes a record.
2. **Three action classes** (section 9 of the vision, "Who decides what"):

   | Class | Examples | Authorization | Vision, section 9 |
   | --- | --- | --- | --- |
   | Read-only | Analyse a project, explain code, compare costs | None | – |
   | Pre-authorized | Run an approved plan inside its budget; grade 1 approvals; re-verify in CI | An existing approval and the open session | Routine within an approved plan: the factory alone, logged |
   | Approval required | Approve a draft, a plan or a flagged change; raise a budget; change a policy; add an agent; ship | An explicit signature: the session where the policy allows it, otherwise the human key. Risks and exceptions also need a reason | Engineering choices and every code change: the factory prepares, I decide. Risks and exceptions: only me, with a reason. Frame of a project: only me |

3. **Who signed is always visible.** There are three marks: *You · human key*, *Session*, *Plan · grade 1*.
4. **AI and deterministic are always told apart.** Every role carries the mark *AI* or *deterministic*, with its model where it has one.
5. **States come from records.** No board column, status or counter is set by hand.

## 3. Function map

### 3.1 Shell (every screen)

| Function | Maturity | Basis | RC |
| --- | --- | --- | --- |
| Status bar with the session (until when, approvals left), click for details, end or open | Next | FR-191, ADR-0022; C.2 row "status from the records" | – |
| Dynamic primary button = next step, and a "Next for you" strip | Next | C.2 row "the next step"; W7, W13 (VR-022) | – |
| Signing dialog: what is signed, action class, who signs, reason for exceptions | Next | ADR-0022; vision 9 | RC-P3 (action classes) |
| Own logo in place of the pixel figure | As-Is in the reference | Copyright | – |
| Maturity marks, hidden by default | Design aid only | This file | – |
| Command palette (Ctrl K) and terminal | As-Is in V3 | – | – |
| Light and dark mode | As-Is in V3 | – | – |

### 3.2 Factory level

| Screen | Function | Maturity | Basis | RC |
| --- | --- | --- | --- | --- |
| General Manager | Conversation across all projects: what waits, costs, status | Next (reads) | FR-188 (`gm run` reads) | – |
| General Manager | Prepares actions (start a plan, raise a budget, create a project, add a role); you authorize them in the signing dialog | Target | – | **RC-P1** |
| General Manager | GUI and conversation as equal accesses to the same functions | Target | Vision R6 (dashboard and command line) | **RC-P1** |
| Quick Tasks | Capture without a project, promote to a project | Target | – | Requirement needed when scheduled |
| Portfolio | Projects with delivery, plan state, cost against budget, session, what waits | As-Is (portfolio, RC-012); Next (figures) | Vision 5 "Project Portfolio"; MVP view "portfolio" | – |
| Portfolio | Confidentiality level per project | As-Is "open" only; Target for the others | Vision R8; "Not in the MVP" | – |
| Approvals | One inbox for all decisions, with action class | As-Is (C.1 inbox); Next (classes) | MVP view "inbox with review"; S6 | RC-P3 |
| Approvals | List of signatures with signer kind and APR-ID | Next | Records branch | – |
| Approvals | Decision brief: options, recommendation, evidence, consequences, what if you do not decide | Next | Vision 9 "How a decision is prepared" | – |
| Live Operations | Jobs at work, what waits, plans with budget bars, recent stops with reason, CI activity | Next | C.2 row; #149, #151 | – |
| Live Operations | Updates from GitHub without an open session | Next | Open question 6 | **RC-P6** |
| Agent Registry | All roles with AI/deterministic, model, where they run, what they read and write | Target | Vision 6 (agent team view); "Not in the MVP: agent team graph" | – |
| Agent Registry | Add a role, change the model of a role (signed) | Target | Conflicts with vision R1 | **RC-P2** |
| Analytics & Experiments | Costs across the factory, per role and task | Next | Vision 5 "Cost & Resource Monitoring"; MVP view "cost" | – |
| Shared Knowledge | Notes across projects | Target | "Not in the MVP: knowledge base" | – |
| Infrastructure, Connections | Integrations (GitHub, Anthropic connected; others planned), policy table, session | Next (policy, session); Target (further providers) | Vision R3, R8; "Not in the MVP: further coding agents, local models" | – |

### 3.3 Project level

| Screen | Function | Maturity | Basis | RC |
| --- | --- | --- | --- | --- |
| Overview | Delivered, lead time, cost against budget, waits for you | Next | C.2 row; S-metrics of the vision | – |
| Overview | Artifact graph: requirement, plan, run and code, verification, review, approval and merge | Next | MVP view "traceability & evidence" | – |
| Overview | CI replay of the acceptance tests | Next | Evidence records (verify-trusted) | – |
| Operations | The plan with goal, state, budget, approved by, tasks with order, attempts and cost | Next | FR-191, ADR-0019; #148 | – |
| Operations | Start, pause, raise the budget from the browser | As-Is (start, pause); Next (raise, signed) | C.1 flows; vision 9 | – |
| Operations | Operations Manager shown as deterministic | As-Is (component); Next (shown) | – | – |
| Engineering | Lifecycle chain with 9 links: intent, requirement, plan, code, tests, results, review, approval, merge | Next | MVP view "traceability & evidence"; J10 | – |
| Engineering | Intent with the Drafter's questions and your answers | As-Is (drafts, C.1) | FR-190 | – |
| Engineering | Run: agent, model, turns, time, cost, job, branch, changed paths | Next | #149 | – |
| Engineering | Source code and diff of the change | Next | Vision 5 "check results" | – |
| Engineering | Tests, CI results, replay, reproduction file | Next | R4, R5 | – |
| Engineering | Reviews of the Reviewer and the Security Engineer with findings; your own assessment | As-Is (reviews as records); Next (shown); Target (your assessment as a record) | Stage B | Requirement needed for the assessment record |
| Engineering | Approval with signer kind and what was signed; merge with gate result | Next | ADR-0009, ADR-0022 | – |
| Engineering | Traceability matrix, lifecycle, test lab, impact analysis | Next (matrix); Target (lab, impact = J9) | MVP view; stage D (J9) | – |
| Verification Center | Release gates per requirement from the records; evidence list; check it yourself | Next | Vision R4 | – |
| Verification Center | Re-verify in CI from the browser | Target | – | **RC-P4** |
| Tasks & Releases | Board with columns = record states, no drag and drop | Next | – | – |
| Tasks & Releases | Backlog ordered by the owner (priority, not status) | Target | Vision 5 "prioritise tasks" | Requirement needed when scheduled |
| Tasks & Releases | New intent from the board | As-Is (intent, C.1) | – | – |
| Team & Agents | The roles of this project with runs and cost | Target | Vision 6 | – |
| Execution Flow | Handoffs read from the records, with time and cost | Target | "Not in the MVP: data flow view" | – |
| Manager Chat | Full conversation with the General Manager in a project | Target | – | RC-P1 |
| Architecture | As-Is, Next and Target layers | As-Is (page) | This file | – |
| Repositories | Repository, records branch, task branches, files | Next | – | – |
| Knowledge & Memory | Project notes | Target | "Not in the MVP: knowledge base" | – |
| Costs & Usage | By role and by task; deterministic steps cost nothing | Next | Vision 5; MVP view "cost" | – |
| Project Settings | Name, state, budget, confidentiality, project policy | Next (policy shown); Target (confidentiality other than open) | Vision R8, 9 "Frame of a project" | – |

## 4. Deviations from vision 1.3 and proposed change records

These are proposals. The owner decides each one with an RC. The text references are to `docs/01-vision/vision.md`, version 1.3.

| No. | Deviation | Where vision 1.3 says otherwise | Proposal |
| --- | --- | --- | --- |
| **RC-P1** | The General Manager becomes the central intelligent control interface of the whole factory. It prepares actions across projects, and you authorize them. GUI and conversation are equal accesses. | Stage B and FR-188: the General Manager reads and advises. Section 6: the factory "should not feel like a classic chat interface". R6 names dashboard and command line as the accesses. | Amend R6: the conversation with the General Manager is a third access to the same functions. Add a principle: the General Manager prepares, the policy layer classifies, the execution layer acts, and a chat never signs. Keep the sentence on chat interfaces, sharpened: the structure (records, plans, approvals) stays, and the conversation is a way to reach it. An ADR is needed for "prepared action" as a record type. |
| **RC-P2** | Roles, models, teams and capabilities can be extended. The owner adds roles and changes the model of a role with a signed policy change. | R1: "The roles and their sequence are given by the factory. I do not configure an agent team." Section 9 also puts "allowed agents and models" in the frame of a project, which only the owner decides. | Option A: keep R1. New roles come only with factory releases. The owner decides per project which agents and models are allowed (section 9). Option B: amend R1 so that the owner may add a role from the registry, signed, without designing the sequence. Recommendation: A for the MVP, B as Target. |
| **RC-P3** | Three action classes (read-only, pre-authorized, approval required) as the vocabulary of the policy. | Not a conflict. Section 9 already has the content. The policy schema of today knows the approval kinds (change, plan-change, states, plan, decision, plan-control) but not the classes. | Add an ADR that maps the classes onto section 9 and onto the policy kinds. Show the class in the inbox and in the signing dialog. Require a reason for risks and exceptions, as section 9 says. |
| **RC-P4** | Re-verify a change in CI from the command center. | No requirement covers starting verify-trusted from the browser. | New FR, pre-authorized inside an open session. It writes a new evidence record and never changes the old one. |
| **RC-P5** | A session covers plans approved after the server start, so no restart is needed. | FR-191 and ADR-0019 as of RC-021. Open question 4 of C.2 part 1. | As recommended in the summary of C.2 part 1: only for plans approved with the human key. Requirements, ADR-0019 and the gate change together. |
| **RC-P6** | The page shows updates from GitHub without an open session. | IR-025 and IR-026. Open question 6 of C.2 part 1. | Reword IR-025 and IR-026: reading GitHub state for display is allowed without a session; acting is not. |

**Shown in the reference but already in the vision, so no RC is needed for the vision itself:** the agent team view (section 6), the data flow view and live system activity (section 6), team communication and talking to a role (section 5), the knowledge base, confidentiality levels other than "open" (R8), further coding agents and providers (R3), several projects in parallel (section 7), the cinematic design. Vision 1.3 lists all of them under **"Not in the MVP"**. They are Target. Each one needs its requirements when the roadmap schedules it, and if it enters the MVP, the change rule of section 11 applies: something else is dropped in return.

## 5. What C.2 (vision 1.3, row C.2) takes from the reference

| From the reference | C.2 package |
| --- | --- |
| Status bar with the session, next step, "Next for you" strip | C.2 part 2 (V3, V8, V9; W7) |
| Status from the records, states on the board, plan page | done in part 1 (#148); the board with record states is new |
| Running jobs with agent, model and job link | part 1 (#149), visible in VR-023 in part |
| Approve and merge in one place, with the signer kind | part 1 (#150); signer kinds new |
| A reason for every stop, on the page | part 1 (#151, local only); ADR-0024 open |
| Visual language: tokens, components, light and dark | C.2 part 3: move the frontend to the design of this concept: CSS on `tokens.css` and own React components, libraries per ADR-0017 and ADR-0028, screenshot checks |

Corrected on 30 Dec 2026: the row "Visual language" named shadcn/ui, Tailwind and Storybook, which ADR-0017 and ADR-0028 do not take.

Everything else is Next for the rest of the MVP, or Target.

## 6. Data in the reference

The figures, IDs and times in the reference are **illustrative records**. They follow the formats of the factory (SES-, APR-, RUN-, EV-, REV-, PLN-), but they are not taken from trusscalc. The code, the tests and the test results are real: they are the bundled examples of V3, run in the browser and shown as CI evidence.
