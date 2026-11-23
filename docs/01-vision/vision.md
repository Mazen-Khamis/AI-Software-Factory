# Vision – Agentic Software Factory
### A Personal Engineering Command Center for Human–AI Software Development

Status: Draft 6, candidate for version 1.0, 23 Nov 2026. Changes to this file are recorded as a decision under `docs/03-architecture/adr/`.

My vision is to build a central, AI-supported development environment that works as invisible engineering infrastructure in the background of my software projects and at the same time remains fully controllable and transparent through an interactive dashboard.

The **Agentic Software Factory** is not meant to be just another AI tool for code generation. It is meant to be a permanent, cross-project development platform in which specialised AI agents and human developers work together as one engineering team.

## 1. The Factory as Central Development Infrastructure

At its core, the Software Factory exists as a standalone repository with a modular architecture. It contains the entire technical infrastructure needed for systematic software development: agent orchestration, requirements management, architecture planning, implementation, testing, quality assurance, documentation, and knowledge management.

When I start a new project, I do not have to set up a new development environment or a new AI agent workflow each time. Instead, every project draws on the same factory, while its own code, requirements, architecture, and history are managed separately.

The factory thus acts as a reusable engineering engine that can support any number of different software projects – from small automation tools and data-driven applications to more complex systems with APIs, external software components, and hardware interfaces.

Everything that belongs to a project – requirements, interfaces, decisions, plan, approvals, and verification evidence – lives as versioned files in that project's repository. The factory itself contains no project content. A project therefore remains readable and usable without the factory. Existing projects can be connected later.

In addition, the factory keeps its own persistent operational state: running work orders, sessions, notifications, accounts, and the cost log. This state controls operation. It never decides the engineering status of a project, and losing it must not cost any engineering knowledge.

## 2. The Dashboard – My Personal Engineering Command Center

The visible surface of the factory is a web-based control center that gives me a complete overview of my development activities at any time.

When I open the platform, I want to see at a glance:

- **Project Portfolio:** Which projects am I currently working on? Which are in planning, development, or testing, or are waiting for my decision?
- **Agent Teams:** Which specialised AI agents are assigned to a project? Which tasks do they take on and how do they work together?
- **Live Progress:** Which tasks are being worked on right now, which results have been produced, and where are there problems or blockers?
- **Engineering Workflow:** Which requirements are defined, which architecture decisions have been made, and which tests still have to be run?
- **Traceability & Evidence:** Which requirement is implemented by which code and proven by which test? What has actually been verified, and what has only been generated?
- **Change Impact:** What is affected when I change a requirement, an interface, or a component?
- **Cost & Resource Monitoring:** How many tokens, API calls, and compute resources have been used? What costs arise per agent, task, and project?
- **Data & Information Flow:** How does information flow between agents, development tools, repositories, and external interfaces?
- **Review & Approval Center:** Which decisions need my approval? Where do results have to be reviewed, questions answered, or changes approved?
- **Team Communication:** Which messages, feedback, and technical discussions exist between me, human team members, and AI agents?

The dashboard is not meant to be a passive reporting tool but an interactive control surface. I want to be able to step into a running development process at any time, prioritise tasks, make decisions, review results, or communicate directly with the responsible agent.

Everything the dashboard can do is also available through the command line and, for coding agents, through an interface. What the dashboard shows about the engineering status of a project comes from the project files and the verification runs. What it shows about ongoing operation comes from the operational state of the factory.

## 3. A Digital Engineering Team Working in the Background

For every project, the factory automatically assembles a suitable team of specialised AI agents, or rather activates the required roles within a predefined orchestration structure.

The agents take on different responsibilities, for example requirements engineering, software architecture, implementation, testing, code review, and documentation.

What matters is that the agents do not work in isolation. They follow a controlled development process with defined interfaces, verifiable results, and clear approval points.

I, as well as invited partners or co-developers, remain active members of this team. We can make technical decisions, change requirements, review code, or take over individual work steps ourselves.

The factory should therefore not feel like a classic chat interface in which I keep handing new tasks to an AI model, but like working with an actual, structurally organised software engineering team.

Five fixed rules apply to this team:

- The roles and their sequence are defined by the factory. I do not configure an agent team.
- Roles hand over their work through artifacts (requirements, interfaces, plan, code, evidence), not through free conversations among themselves.
- The code is written by an exchangeable coding agent, connected through a standardised adapter interface.
- Agents propose, humans decide. Only what an independent verification run proves counts as verified, not what an agent says about its own work.
- Whoever writes code does not define what it is measured against. Acceptance criteria and acceptance tests are created before implementation, by a different role. The implementing agent can read them but not change them.

## 4. A Visual Representation of the Entire Development Organisation

A particularly important part of my idea is that the internal workings of the factory can be experienced visually.

For example, I want to see an interactive representation of the agent team in which individual agents appear as connected units. This surface shows which agent is currently working on what, which information it needs, and which other agents it communicates with.

In addition, a dynamic workflow view should show the entire development of a project – from the original idea through requirements and architecture to implementation, verification, and deployment.

A further view visualises the data flow, the dependencies, and the communication paths between the different components.

This creates a kind of digital control room that makes complex software development processes understandable and traceable.

Each of these representations shows the actual state: which role is currently active, which artifacts it reads and writes, and to whom it hands over.

## 5. The Visual Identity – a Futuristic Developer Environment

The design should reflect the vision as well.

I imagine a high-quality dark-mode interface inspired by modern developer tools, cybersecurity operations centers, and futuristic hacker interfaces.

The user interface could work with dark anthracite and black tones, subtle neon accents, animated network connections, technical grid patterns, and interactive node graphs.

In the background, abstracted data streams, system activity, and connections between agents could be visible. Status changes, new results, or required approvals would appear in the interface immediately.

Despite this technical, almost cinematic aesthetic, the platform must remain clear, professional, and functional. The visualisations should not be purely decorative but convey actual information about the state and the workings of the factory.

The goal is an interface that feels like the command center of a highly developed software organisation.

## 6. Cross-Project Control and Continuous Improvement

The factory is not limited to a single project.

I want to manage several projects in parallel and switch between them within a few seconds. Every project has its own development environment, its own agent team, its own tasks, costs, decisions, and technical artifacts.

The shared factory infrastructure stays in place.

In the long term, the factory should also be able to learn from completed and ongoing projects. Successful architecture patterns, frequent errors, test results, and experience with different development strategies can be stored in a controlled knowledge base and reused for future projects.

This cross-project learning engine should continuously improve the quality, efficiency, and cost-effectiveness of development without automatically adopting unverified findings.

Confidential projects may read from the knowledge base but contribute nothing to it.

## 7. One Core, Two Operating Modes

The factory has one core and two ways of operating it:

- **Local:** command line and dashboard on my own machine, for all projects, including confidential ones.
- **Hosted:** the same dashboard at a public address, for open projects and invited users.

Every project has a confidentiality level: open, restricted, or local only. It determines which models, which verification environment, and which operating mode are allowed.

## 8. What the Work Feels Like – the End-to-End Journey

One pass from the idea to the first change. It shows what I do, what the factory does, and what I hold in my hands afterwards.

| Step | What I do | What the factory does | What I have afterwards |
| --- | --- | --- | --- |
| J1 Idea | I create a project in the command center and describe in one paragraph what the tool should do. | It recognises the project type and asks at most seven targeted clarifying questions about what my description leaves open. | Questions instead of silent assumptions |
| J2 Clarification | I answer the questions or say "you decide". | It writes requirements with verifiable criteria and marks what it has assumed. | A specification I can read |
| J3 Approval 1 | I read, correct, and approve. | It records exactly which state I approved. | A binding state |
| J4 Design | I see components, interfaces, and the few decisions it puts before me. | It plans the tasks in a sensible order and writes, from the approved criteria, the acceptance tests every task must pass. | Architecture, plan, and acceptance tests |
| J5 Approval 2 | I decide the open points and approve the plan and the acceptance tests. | It makes the first task ready to start. | A plan that may be implemented |
| J6 Implementation | I start it and work on something else. | A coding agent implements task after task, each on its own branch. An independent verification runs. It only contacts me for a question, a blocker, or a result awaiting approval. | A live view of progress and cost |
| J7 Review | I open the pending approval. | It shows what was changed, which requirements are affected, which tests passed, what is not yet proven, and which risks stand out. | A basis for decision in one view |
| J8 Approval 3 | I approve or reject with a reason. | On approval, the change is merged. On rejection, my reason flows into the next attempt. | A verified, traceable state |
| J9 Change | Weeks later I describe in one sentence what should change. | Before anything is touched, it shows which requirements, interfaces, components, and tests are affected – and which are not. | An informed decision whether and how |
| J10 Return | I come back after a break or switch projects. | It shows what is done and proven, what is open, and what is waiting for me. | The status, without searching through chat histories |

What I do not have to do along the way: configure agents, write prompts, map tests to requirements, maintain documentation, or remember what was discussed. My time goes into decisions, not into operating the tool.

## 9. How the Factory Works and Prepares Decisions – the Operating Model

**Who decides what**

| Kind of decision | Examples | Who decides |
| --- | --- | --- |
| Routine within an approved plan | Order of tasks, content of a work order, retry after an infrastructure error, cheaper model for simple steps | The factory alone, logged |
| Functional and technical direction | Requirements, architecture, interfaces, new dependency, plan | The factory prepares, I decide |
| Every code change | Merge of a task branch | The factory prepares, I decide |
| Risks and exceptions | Skipping a check, lowering the process level, raising the budget, loosening a tolerance | Only me, with a reason |
| Frame of a project | Confidentiality level, allowed agents and models, who may approve | Only me |

**How a decision is prepared.** Every decision brief has the same form:

1. What it is about, in one sentence, and why now.
2. The options, at least two if it is a real choice.
3. A recommendation with a reason.
4. The evidence: tests, verification evidence, affected artifacts.
5. Consequences, risks, and cost.
6. What happens if I do not decide: the work waits.

**When the factory stops and asks.** When information is missing; when requirements contradict each other; after a failed verification (later: after two failed correction attempts); when an agent has changed something outside its allowed area; at the budget limit; when an approval has lapsed because of a later change; when a new dependency becomes necessary; when a check cannot be executed.

**The rhythm.** The command center has an inbox for decisions with three kinds of entries: questions, approvals, blockers. In between, the factory works independently within what has been approved. Without my answer, it waits. It never decides on my behalf.

**Roles and handovers**

| Role | Task | Hands over to | Result |
| --- | --- | --- | --- |
| Requirements Analyst | Clarifies and writes requirements | Me (approval 1) | Requirements |
| Architect | Components, interfaces, decision briefs | Planner | Architecture |
| Planner | Tasks, order, test obligations | Test Designer | Plan |
| Test Designer | Writes acceptance tests from the approved criteria before implementation | Me (approval 2) | Acceptance tests, readable but not changeable by the Implementer |
| Implementer | Implements a task (exchangeable coding agent); may add its own tests but may not change the acceptance tests | Verifier | Branch with code and own tests |
| Verifier | Runs acceptance tests and checks in an independent environment (no AI judgement) | Reviewer | Evidence |
| Reviewer | Summarises change, evidence, gaps, and risks | Me (approval 3) | Decision brief |
| Diagnoser (after the MVP) | Classifies failures and prepares the correction | Implementer or me | Diagnosis |

**Independence of verification.** It has two levels. First, the environment: verification happens in a run the implementing agent does not control. Second, the criteria: acceptance criteria, reference values, and acceptance tests are fixed before implementation; the agent can read them but not change them. One limit remains: if acceptance tests and code come from the same model, they can share the same error. That is why I approve criteria, reference values, and acceptance tests myself.

**What the factory never does.** Merge without approval. Record an approval no human has given. Record evidence that does not come from an executed verification run. Conceal assumptions. Report "works" without executed evidence. Circumvent a confidentiality level. Adopt learned material unverified.

## 10. Added Value Compared With a Good Coding Agent Alone

The comparison is made under equal conditions: the same model, the same tools including shell and test execution, the same information, the same budget, and a work order following good practice (plan, ask, write tests). The difference is not in what the agent can do. It is in what is guaranteed and what persists beyond the session.

| Situation | Good coding agent alone | With the factory | How we prove it |
| --- | --- | --- | --- |
| Project start | Can ask and plan; whether and what of that is recorded depends on the work order and the session | Clarifying questions and approved requirements with criteria are mandatory before code is written | Share of requirements with an assigned, executed test |
| "Done" | Can write and run tests; but it defines itself what it is measured against | Criteria and acceptance tests are fixed beforehand; it can read but not change them; verification happens in an independent environment | S2: passing the hidden evaluation test set at the first attempt |
| Change | Can search the code and find affected parts; without recorded links and without a statement on completeness | Shows beforehand what is affected and what is not, from recorded links and links read from the code | S1: recall on prepared changes |
| Break or handover | What was not deliberately documented sits in the chat history | Requirements, decisions, and evidence are in the repository | S3 and S4 |
| Several projects | Separate sessions without an overall picture | One inbox for all decisions | S6 |
| Cost | Visible depending on agent and billing, mostly as a total | Logged per step, with a budget limit | Reconciliation with the provider's bill |
| Total effort | Little preparation; effort arises in checking and correcting afterwards | More effort up front through clarification and approvals, less at the end | S7: active human time and lead time |

Until S1 and S2 have been measured, this added value is a hypothesis. The first measurement is exploratory (section 15).

The factory is not worthwhile for throwaway scripts and single-file tools, nor when things have to go fast and errors are cheap. It costs waiting time at the approvals and additional model calls. Its benefit lies in tools with several parts that live longer than a weekend.

## 11. The MVP – Strictly Bounded

The MVP proves exactly one thing: that the journey from section 8 works end to end for one project type and can be measured against an agent alone.

| Area | In the MVP |
| --- | --- |
| Project type | Engineering tool in Python with a command line; the reference project is a truss calculator |
| Journey | J1 to J9 for a new project |
| Roles | Analyst, Architect, Planner, Test Designer, Reviewer, Verifier, and one Implementer |
| Coding agent | OpenCode, started automatically in a cloud environment |
| Agent interface | Standardised adapter interface with conformance tests; one adapter for OpenCode and one test adapter that passes the same tests |
| Verification | Independent in CI, against acceptance tests fixed in advance, which the agent can read but not change |
| Project files | In the project's repository, with derived verification status |
| Operational state | Persistent storage for work orders, sessions, notifications, accounts, and cost |
| Command center | Five views: portfolio, workflow of a project, inbox with review, traceability & evidence, cost |
| Operating mode | Hosted for invited users with open projects; the same core can be started locally |
| Comparison | "Agent alone" against "agent with factory" on four prepared changes, under equal conditions, as an exploratory first measurement |

**Stages.** The MVP is built in four stages. The first technical stage is the walking skeleton; only when it stands does the next one begin.

| Stage | Content | Deliberately still by hand or left out | Done when |
| --- | --- | --- | --- |
| A Walking skeleton | One requirement of the truss calculator goes through the whole chain once: requirement file, approval, acceptance test, work order, OpenCode in the cloud, independent verification, evidence, approval, merge. Operated through the command line. | I write the requirement, plan, and acceptance test myself. No roles other than Implementer and Verifier. No dashboard, local only. | The run succeeds twice in a row from a fresh clone, and one command shows the chain from the requirement through the test to the evidence |
| B Roles and approvals | Analyst, Architect, Planner, Test Designer, and Reviewer; all three approvals; several tasks; change impact preview | No dashboard | J1 to J9 run for the truss calculator through the command line |
| C Command center, hosted | The five views; operational state; sign-in for invited users | Everything listed under "Not in the MVP" | An invited person goes through J1 to J9 in the browser |
| D Comparison | Exploratory first measurement on four changes with a hidden evaluation test set | General statements about other projects | Results for S1, S2, S5, and S7 are available |

Not in the MVP:

- further project types, the adoption of existing repositories, licensed software;
- further coding agents and interactive operation in one's own editor;
- local isolation in a container, local models, confidentiality levels other than "open";
- knowledge base and learning, Diagnoser and automatic correction attempts;
- team communication and addressing a role directly;
- agent team graph, data flow view, and the cinematic design (a calm, dark design is enough);
- several simultaneous runs, open registration.

The MVP is done when:

1. an invited person goes through J1 to J9 without my help;
2. the demo run can be repeated from a fresh clone;
3. comparison results are available for S1, S2, S5, and S7, whatever they turn out to be;
4. every requirement of the MVP can be traced back to a passed test.

What is not in the table is not in the MVP. Whoever wants to add something records that as a decision and removes something else in return.

## 12. The Long-Term Goal

I do not only want to develop software with AI. I want to create my own permanently available software engineering infrastructure with which I can systematically turn different technical ideas into working, verified, and maintainable software products.

For this, the Agentic Software Factory combines three essential elements:

**A reusable engineering engine, a collaborative team of humans and AI agents, and a central command center for complete control and monitoring of all development processes.**

In the long term, the factory thus becomes my personal, AI-supported software development organisation – a platform with which I can plan, develop, verify, and continuously improve my own projects together with human partners and specialised AI agents.

## 13. Goals

| ID | Goal |
| --- | --- |
| G1 | **Traceability.** Every requirement can be traced to the code that implements it and to the verification evidence that proves it – and back. |
| G2 | **Reproducibility.** For every commit, build and verification can be repeated with the same result: fixed environment, fixed seeds, recorded inputs. It is not promised that an AI model produces the same code again. For generation, the provenance is recorded instead: model, version, work order, and parameters. |
| G3 | **Verified, not claimed.** Nothing counts as done without evidence from a run the agent did not control, against criteria and acceptance tests it did not define itself. |
| G4 | **Human control.** Nothing is specified, planned, or merged without an explicit, recorded approval. Routine execution runs independently within the approved limits. |
| G5 | **Change safety.** Before a change, the factory shows what is affected. |
| G6 | **Independence.** Coding agents are connected through a standardised adapter interface. An agent counts as supported when its adapter passes the conformance tests of this interface. A project remains usable without the factory because its artifacts are plain files in Git. |
| G7 | **Transparency of cost and effort.** Every model call is logged, budgets are enforced. The human's review time and the lead time are recorded. |
| G8 | **One command center.** All projects, their status, open decisions, and costs are visible and controllable in one place. |

## 14. Principles

| ID | Principle |
| --- | --- |
| P1 | Engineering artifacts live in the project repository; it is their single source of truth. The operational state (work orders, sessions, notifications, accounts, cost) has its own persistent storage and never decides the engineering status. |
| P2 | The engineering verification status (approved, implemented, verified, stale) is derived from approvals and evidence, never set by hand. Operational states of a work order (running, blocked, waiting for approval) are kept by the factory in its operational state. |
| P3 | Agents propose, humans decide. |
| P4 | The effort depends on the project (three process levels). |
| P5 | Existing agents, sandboxes, and tools are reused. Only the engineering layer is built. |
| P6 | Confidential work stays where its owner allows it (three confidentiality levels). |
| P7 | Every project type defines what "verified" means (project profiles). |
| P8 | Simple before clever. Every extension must show its benefit in a measurement. |
| P9 | Every visualisation shows real state. Nothing is mere decoration. |
| P10 | Whoever implements does not define what they are measured against. |

## 15. How We Recognise That It Works

| ID | Success criterion | Preliminary target (assumption) |
| --- | --- | --- |
| S1 | On prepared changes to the reference project, the factory identifies affected parts better than an agent alone. | Recall on average at least 0.15 higher (decision threshold, not a proof of significance) |
| S2 | Changes pass a hidden evaluation test set at the first attempt more often with the factory than without. | Higher in comparison |
| S3 | Someone who did not build a project can trace every requirement to the passed evidence. | Under one minute |
| S4 | A finished project can be rebuilt and verified from a fresh clone, with the same verification result. | One command |
| S5 | The cost per accepted change stays close to that of an agent alone. | At most 1.5 times |
| S6 | In the dashboard, it is recognisable within a short time which project needs a decision from me. | Under ten seconds |
| S7 | The effort per accepted change – active human time and lead time – is not substantially higher with the factory than without. | At most 1.5 times each |

**How S1 is measured.** For every prepared change, it is fixed before the run which artifacts are actually affected: requirements, interfaces, components, and tests. This list is created by someone who does not tune the factory for it. Recall is the number of correctly named affected artifacts divided by the number of all actually affected ones. Precision (correctly named divided by all named) is reported alongside, so that "naming everything" does not win. Every change runs three times per condition. The values per change and their mean are reported.

**Equal conditions.** The comparison agent uses the same model, the same tools including test execution, the same information, and the same budget.

**Two kinds of tests.** Acceptance tests belong to the project: they are approved before implementation and are known to the implementing agent. The evaluation test set belongs to the measurement: it is written in advance by someone who tunes neither of the two conditions, stays hidden from both conditions, and serves only to assess S2.

**Effort.** It is measured the same way in both conditions: the active human time (formulating, answering, reviewing, correcting) and the lead time from the change request to the accepted change. Better results at clearly higher total effort do not count as success.

**Classification.** Four changes to one reference project are a proof of feasibility. The first evaluation is exploratory. It does not allow general statements about other projects or project types. The targets are thresholds for the decision whether to keep building.

If S1 and S2 are not reached after the core has been built, the approach is reconsidered before any further extension.

## 16. Non-Goals

| ID | Not a goal |
| --- | --- |
| N1 | A new coding agent or editor. |
| N2 | Autonomy in consequential decisions. For these, a human approval is mandatory. Routine execution runs independently within approved limits. |
| N3 | An app generator for users without a technical background. |
| N4 | The control of physical devices. |
| N5 | A commercial product in the first phase. |
| N6 | Freely configurable agent teams or agent teams that converse among themselves. |

## 17. Constraints From the Course

Taken from the project brief; to be confirmed against the actual assignment.

| ID | Constraint | Consequence |
| --- | --- | --- |
| C1 | Publicly reachable MVP with protected accounts and data | Hosted operating mode |
| C2 | Tools: GitHub, Codespaces, OpenCode, OpenRouter | OpenCode is a supported agent; OpenRouter is the first model provider; the repository has a devcontainer |
| C3 | Only synthetic or public data; no secrets in repository, frontend, or logs | Hosted operating mode only for open projects |
| C4 | Evaluation and business case with total cost | Comparison "agent alone" against "agent with factory"; cost log |
| C5 | Log of AI use | `docs/ai-use-log.md` from the first commit |
| C6 | Dates: 4 Dec pitch, 11 Dec architecture sketch, 15 Jan MVP v0, 29 Jan MVP v1 and evaluation, 12 Feb business case draft, 26 Feb final MVP and governance, 5 Mar demo day, 19 Mar business case | Determines which part is shown when |

## 18. Open Questions

- Whether the capstone is done alone or in a team, and who may approve.
- Whether a hosted operating mode for invited users satisfies constraint C1.
- The licence of the factory (to be decided later).

## 19. Use of This Document

Requirements refer to goals (G), principles (P), and course constraints (C) through their identifiers. A requirement that refers to none of these does not belong in the factory.
