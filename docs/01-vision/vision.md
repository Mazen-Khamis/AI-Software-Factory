# Vision – SYNAPT (Agentic Software Factory)
### A Personal Engineering Command Center for Human–AI Software Development

Status: Version 1.4, 30 Dec 2026. Changes to this file are recorded in the change history [changes.md](changes.md).

My vision is to build a central, AI-supported development environment that works as an invisible engineering infrastructure in the background of my software projects and at the same time stays fully controllable and transparent through an interactive dashboard.

**SYNAPT** – the product name of the Agentic Software Factory since version 1.4; the repository keeps its name – is not meant to be just another AI tool for generating code. It is meant to be a lasting development platform across projects, in which specialised AI agents and human developers work together as one engineering team.

## 1. The Factory as Central Development Infrastructure

At its core, the software factory exists as a repository of its own with a modular architecture. It contains the whole technical infrastructure that systematic software development needs: agent orchestration, requirements management, architecture planning, implementation, testing, quality assurance, documentation and knowledge management.

When I start a new project, I do not have to set up a new development environment or a new AI agent workflow each time. Instead, every project uses the same factory, while its own code, its requirements, its architecture and its history are managed separately.

The factory thus acts as a reusable engineering engine that can support any number of different software projects – from small automation tools through data-driven applications to more complex systems with APIs, external software components and hardware interfaces.

Everything that belongs to a project – requirements, interfaces, decisions, plan, approvals and verification evidence – lives as versioned files in the repository of that project. The factory itself contains no project content. A project therefore stays readable and usable without the factory. Existing projects can be connected later.

Besides this, the factory keeps a persistent operational state of its own: runs in progress, sessions, notifications, accounts and the cost log. This state controls the operation. It never decides the engineering status of a project, and losing it must not cost any engineering knowledge.

## 2. The Dashboard – My Personal Engineering Command Center

The visible surface of the factory is a web-based control center that gives me a complete overview of my development activities at any time.

When I open the platform, I want to see at a glance:

- **Project Portfolio:** Which projects am I working on? Which are in planning, development or testing, or are waiting for my decision?
- **Agent Teams:** Which specialised AI agents are assigned to a project? Which tasks do they take on and how do they work together?
- **Live Progress:** Which tasks are being worked on right now, which results were produced, and where do problems or blockers occur?
- **Engineering Workflow:** Which requirements are defined, which architecture decisions were made, and which tests still have to be run?
- **Traceability & Evidence:** Which requirement is implemented by which code and proven by which test? What is actually verified, and what is only generated?
- **Change Impact:** What is affected if I change a requirement, an interface or a component?
- **Cost & Resource Monitoring:** How many tokens, API calls and computing resources were used? What does each agent, task and project cost?
- **Data & Information Flow:** How does information flow between agents, development tools, repositories and external interfaces?
- **Review & Approval Center:** Which decisions need my approval? Where do results have to be checked, clarifying questions answered or changes approved?
- **Team Communication:** Which messages, feedback and technical discussions exist between me, human team members and AI agents?

The dashboard is not meant to be a passive reporting tool but an interactive control surface. I want to be able to step into a running development process at any time, prioritise tasks, make decisions, check results or talk directly to the agent in charge.

The command center is organised in two levels, with a small permanent navigation:

- **Workspace:** Overview (all projects with their state, decisions due, requirements and live cost; the global memory as a graph; the projects as folders), General Manager (a conversation), Live Operations, Inbox, Agent Registry, Settings (which connections – repositories, model providers, keys by name only, the verification environment – exist and work).
- **Project:** Overview with its Operations Manager, Engineering (the network from requirement to evidence, the traceability, the code), Operations, Decisions.

The factory itself (Factory Core) appears as a project of its own when it is developed with itself.

**R6.** Everything the dashboard can do is also available through the command line and, for coding agents, through an interface. What the dashboard shows about the engineering status of a project comes from the project files and the verification runs. What it shows about the running operation comes from the operational state of the factory.

## 3. A Digital Engineering Team That Works in the Background

For every project, the factory automatically puts together a suitable team of specialised AI agents, or activates the required roles within a predefined orchestration structure.

The agents take on different responsibilities, for example requirements engineering, software architecture, implementation, testing, code review and documentation.

What matters is that the agents do not work in isolation. They follow a controlled development process with defined interfaces, verifiable results and clear approval points.

Two managers are my partners in conversation:

- The **General Manager** belongs to the workspace. I talk to it about ideas, priorities and what waits for me. It sees the summaries of all projects I am allowed to see, prepares new projects and other actions, and answers from the records, never from memory alone.
- Every project has its own **Operations Manager**. With it I define the requirements, discuss architecture, plan and tasks, and follow the work. It coordinates the roles of its project in the background and keeps its own memory, separate from every other project.

Both prepare; neither decides. What they propose becomes a decision in the inbox or an action of the catalog (section 9), with the same approvals as if I had started it myself.

I myself, and invited partners or co-developers, remain active members of this team. We can make technical decisions, change requirements, review code or take over certain steps ourselves.

The factory should therefore not feel like a classic chat interface in which I give an AI model new tasks again and again, but like working with an actual, structurally organised software engineering team. The conversation with the managers is a way of steering that team, not a replacement for its artifacts.

Six fixed rules apply to this team:

- **R1.** The roles and their sequence are given by the factory as its default team. In the agent registry I can see every agent, its responsibility, its model, its tools and its skills, and adjust them: every change is a new revision that I approve, and a run keeps the revision it started with.
- **R2.** Roles hand over their work through artifacts (requirements, interfaces, plan, code, evidence), not through free conversations among themselves.
- **R3.** The code is written by an exchangeable coding agent, connected through a standardised adapter interface.
- **R4.** Agents propose, humans decide. Only what an independent verification run proves counts as verified, not what an agent says about its own work.
- **R5.** Whoever writes code does not set what it is measured against. Acceptance criteria and acceptance tests are created before the implementation, by another role. The implementing agent can read them but not change them.
- **R9.** A manager's answer is not a source of state. What it says about a project comes from the records and is shown with its source; what it proposes is an action that the policy classifies and, where needed, I approve. A conversation never approves, merges or changes a frame by itself.

## 4. A Visual Representation of the Whole Development Organisation

A particularly important part of my idea is that the internal workings of the factory can be experienced visually.

I want to see, for example, an interactive representation of the agent team in which individual agents appear as connected units. On this surface one can see which agent is currently working on what, which information it needs, and with which other agents it communicates.

In addition, a dynamic workflow view is to show the whole development of a project – from the original idea through requirements and architecture to implementation, verification and deployment.

A further view visualises the data flow, the dependencies and the communication paths between the different components.

The **engineering network** of a project runs from top to bottom – requirement, task, plan, architecture and code, test, run, evidence, review, release – and can be zoomed, panned, filtered and focused: the whole project, one requirement with its neighbourhood, or the impact of a change.

The **memory** appears as a graph as well, freely arranged like a knowledge graph: on the workspace the summaries of the projects, the decisions, lessons and policies; inside a project its own sources and decisions. Every node shows where it comes from and how current it is.

This creates a kind of digital control room that makes complex software development processes understandable and traceable.

Each of these representations shows the actual state: which role is active right now, which artifacts it reads and writes, and to whom it hands over.

## 5. The Visual Identity – a Futuristic Developer Environment

The design, too, is to reflect the vision.

I imagine a high-quality dark-mode surface inspired by modern developer tools, cybersecurity operations centers and futuristic hacker interfaces.

The user interface could work with dark anthracite and black tones, subtle neon accents, animated network connections, technical grid patterns and interactive node graphs.

In the background, abstracted data streams, system activity and connections between agents could be visible. Changes of status, new results or necessary approvals would appear in the interface at once.

In spite of this technical, almost cinematic look, the platform must stay clear, professional and functional. The visualisations are not meant to be purely decorative but to convey actual information about the state and the workings of the factory.

The goal is a surface that feels like the command center of a highly developed software organisation – with an identity of its own, not the look of a generic dashboard or of a typical AI product, in a dark and a light variant.

Function comes before polish: the structure and the flows are built first and connected to the real core; the visual design is refined over time. The concept `docs/design/concept-v7.html` shows the intended structure; it is a concept, not a template to copy.

## 6. Control Across Projects and Continuous Development

The factory is not limited to a single project.

I want to manage several projects in parallel and switch between them within a few seconds. Every project has its own development environment, its own agent team, its own tasks, costs, decisions and technical artifacts.

The shared infrastructure of the factory stays in place.

In the long run, the factory is also to learn from finished and running projects. Successful architecture patterns, frequent mistakes, test results and experience with different development strategies can be stored in a controlled knowledge base and reused for future projects.

This learning engine across projects is to improve the quality, efficiency and cost-effectiveness of development continuously, without adopting unchecked findings automatically.

Confidential projects may read from the knowledge base but contribute nothing to it.

## 7. One Core, Two Operating Modes

**R7.** The factory has one core and two ways of operating it:

- **Local:** command line and dashboard on my own machine, for all projects, including confidential ones.
- **Hosted:** the same dashboard at a public address, for open projects and invited users.

**R8.** Every project has a confidentiality level: open, restricted or local only. It determines which models, which verification environment and which operating mode are allowed.

## 8. What the Work Feels Like – the Journey From End to End

One pass from the idea to the first change. It shows what I do, what the factory does, and what I hold in my hands afterwards.

| Step | What I do | What the factory does | What I have afterwards |
| --- | --- | --- | --- |
| J1 Idea | I tell the General Manager my idea, or create a project directly. I approve the project it prepares. | It creates the project in the command center and its repository on GitHub, with the frame of the factory and an Operations Manager. The Operations Manager asks at most seven targeted clarifying questions about what my description leaves open. | A project, and questions instead of silent assumptions |
| J2 Clarification | I answer the questions or say "you decide". | It writes requirements with verifiable criteria and marks what it assumed. | A specification I can read |
| J3 Approval 1 | I read, correct and approve. | It records exactly which state I approved. | A binding state |
| J4 Design | I see components, interfaces and the few decisions it puts before me. | It plans the tasks in a sensible order and writes, from the approved criteria, the acceptance tests every task must pass. | Architecture, plan and acceptance tests |
| J5 Approval 2 | I decide the open points and approve plan and acceptance tests. | It makes the first task ready to start. | A plan that may be implemented |
| J6 Implementation | I start and work on something else. | A coding agent implements task by task, each on its own branch. An independent verification runs. The factory only contacts me for a question, a blocker or a result awaiting approval. | A live view of progress and cost |
| J7 Review | I open the pending approval. | It shows what was changed, which requirements are affected, which tests passed, what is not yet proven and which risks stand out. | A basis for the decision in one view |
| J8 Approval 3 | I approve or reject with a reason. | On approval it merges. On rejection my reason flows into the next attempt. | A verified, traceable state |
| J9 Change | Weeks later I describe in one sentence what is to change. | Before anything is touched, it shows which requirements, interfaces, components and tests are affected, which are not, and where it does not know. | An informed decision on whether and how |
| J10 Return | I come back after a break or switch projects. | It shows what is done and proven, what is open and what is waiting for me. | The state, without searching through chat histories |

What I do not have to do: configure agents, write prompts, map tests to requirements, maintain documentation or remember what was discussed. My time goes into decisions, not into operation.

## 9. How the Factory Works and Prepares Decisions – the Operating Model

**Who decides what**

| Kind of decision | Examples | Who decides |
| --- | --- | --- |
| Routine within an approved plan | Order of tasks, content of a work order, retry after an infrastructure error, cheaper model for simple steps | The factory alone, logged |
| Engineering choices | Requirements, architecture, interfaces, new dependency, plan | The factory prepares, I decide |
| Every code change | Merge of a task branch | The factory prepares, I decide |
| Risks and exceptions | Skipping a check, lowering the process level, raising the budget, loosening a tolerance | Only me, with a reason |
| Frame of a project | Confidentiality level, allowed agents and models, who may approve | Only me |

**How a decision is prepared.** Every brief has the same form:

1. What it is about, in one sentence, and why now.
2. The options, at least two if it is a real choice.
3. A recommendation with a reason.
4. The evidence: tests, verification records, affected artifacts.
5. Consequences, risks and cost.
6. What happens if I do not decide: the work waits.

**When the factory stops and asks**

| ID | The factory stops and asks |
| --- | --- |
| H1 | when information is missing |
| H2 | when requirements contradict each other |
| H3 | after a failed verification, or, for a task of an approved plan, when its correction attempts are exhausted (at most three, set by the plan) |
| H4 | when an agent has changed something outside its allowed area |
| H5 | at the budget limit |
| H6 | when an approval has lapsed through a later change |
| H7 | when a new dependency becomes necessary |
| H8 | when a check cannot be executed |
| H9 | when an agent run does not finish or its end cannot be confirmed |

**Three classes of action.** Every action of the command center, the command line and the managers comes from one catalog and belongs to one class: *read-only* (looking, asking, filtering), *pre-authorised* (routine within what I approved, logged), or *approval required* (signed by me). An action that needs a decision not yet taken is shown, but disabled with its reason.

**The rhythm.** In the command center there is an inbox for decisions with three kinds of entries: questions, approvals, blockers. In between, the factory works on its own within what is approved. Without my answer it waits. It never decides on my behalf.

**Roles and handovers**

| Role | Task | Hands over to | Result |
| --- | --- | --- | --- |
| General Manager | Overview across projects, priorities, prepares new projects and other actions | Me | Proposals and briefs |
| Operations Manager | One per project: discusses requirements, architecture, plan and tasks with me; coordinates the roles below | The roles of its project, me | A shared understanding, turned into the artifacts below |
| Requirements Analyst | Clarifies and writes requirements | Me (approval 1) | Requirements |
| Architect | Components, interfaces, decision briefs | Planner | Architecture |
| Planner | Tasks, order, test obligations | Test Designer | Plan |
| Test Designer | Writes acceptance tests from the approved criteria before the implementation | Me (approval 2) | Acceptance tests, readable for the Implementer but not changeable |
| Implementer | Implements a task (exchangeable coding agent); may add tests of its own but not change the acceptance tests | Verifier | Branch with code and own tests |
| Verifier | Runs acceptance tests and checks in an independent environment (no AI judgement) | Reviewer | Evidence |
| Reviewer | Summarises change, evidence, gaps and risks | Me (approval 3) | Decision brief |
| Diagnoser (after the MVP) | Classifies failures and prepares the correction | Implementer or me | Diagnosis |

**Independence of verification.** It has two levels. First the environment: verification happens in a run that the implementing agent does not control. Second the criteria: acceptance criteria, reference values and acceptance tests are fixed before the implementation; the agent can read them but not change them. One limit remains: if acceptance tests and code come from the same model, they can share the same mistake. That is why I approve criteria, reference values and acceptance tests myself.

A second limit: the code under test is executed inside the verification run and is not isolated from the test harness in the MVP. "Verified" therefore means: the approved acceptance tests passed, in a run whose definition and rights the agent could not change, for exactly the state named in the evidence. It is not a statement about the security of the code.

**What the factory never does**

| ID | The factory never |
| --- | --- |
| X1 | merges without approval |
| X2 | records an approval that no human gave |
| X3 | records evidence that does not come from an executed verification run |
| X4 | hides assumptions |
| X5 | reports "works" without executed evidence |
| X6 | circumvents a confidentiality level |
| X7 | adopts what was learned without a check |

## 10. Added Value Compared With a Good Coding Agent Alone

The comparison is made under equal conditions: the same model, the same tools including shell and test execution, the same information, the same budget, and a task according to good practice (plan, ask, write tests). The difference does not lie in what the agent can do. It lies in what is guaranteed and what lasts beyond the session.

| Situation | Good coding agent alone | With the factory | How we prove it |
| --- | --- | --- | --- |
| Project start | Can ask and plan; whether and what of it is recorded depends on task and session | Clarifying questions and approved requirements with criteria are mandatory before code is written | Share of requirements with an assigned, executed test |
| "Done" | Can write and run tests; but it sets itself what it is measured against | Criteria and acceptance tests are fixed beforehand; it can read them but not change them; verification happens in an independent environment | S2: passing the hidden evaluation test set at the first attempt |
| Change | Can search the code and find what is affected; without recorded links and without a statement on completeness | Shows beforehand what is affected, what is not and what is unknown, from recorded links and links read from the code | S1: recall on prepared changes |
| Break or handover | What was not documented deliberately is in the chat history | Requirements, decisions and evidence are in the repository | S3 and S4 |
| Several projects | Separate sessions without an overall picture | One inbox for all decisions | S6 |
| Cost | Visible depending on agent and billing, mostly as a total | Logged per step, with a budget limit | Comparison with the provider's bill |
| Total effort | Little preparation; effort arises when checking and correcting afterwards | More effort up front through clarification and approvals, less afterwards | S7: active human time and lead time |

Until S1 and S2 are measured, this added value is a hypothesis. The first measurement is exploratory (section 15).

The factory is not worth it for throwaway scripts and one-file tools, nor when things must go fast and mistakes are cheap. It costs waiting time at the approvals and additional model calls. Its benefit lies with tools that have several parts and live longer than a weekend.

## 11. The MVP – Strictly Bounded

The MVP proves exactly one thing: that the journey of section 8 works from end to end for one project type and can be measured against an agent alone.

| Area | In the MVP |
| --- | --- |
| Project type | Engineering tool in Python with a command line; the reference project is a truss calculator |
| Journey | J1 to J9 for a new project |
| Roles | Analyst, Architect, Planner, Test Designer, Reviewer, Verifier and one Implementer |
| Coding agent | One coding agent, started automatically in a cloud environment. Which one is decided in the architecture; OpenCode is a candidate |
| Agent interface | Standardised adapter interface with conformance tests; one adapter for the chosen agent and a test adapter that passes the same tests |
| Verification | Independent in CI, against acceptance tests fixed beforehand, which the agent can read but not change |
| Project files | In the repository of the project, with derived verification status |
| Operational state | Persistent storage for runs in progress, sessions, notifications, accounts and cost |
| Command center | Workspace: overview with the global memory, General Manager, live operations, inbox, agent registry, settings. Project: overview with its Operations Manager, engineering network and traceability, operations, decisions |
| Operating mode | Local first (C.1, C.2), with a public read-only view; hosted for invited users with open projects (C.3) |
| Comparison | "Agent alone" against "agent with factory" on four prepared changes, under equal conditions, as an exploratory first measurement |

**Stages.** The MVP is built in four stages. The first technical stage is the walking skeleton; only when it stands does the next begin.

| Stage | Content | Deliberately still by hand or left out | Done when |
| --- | --- | --- | --- |
| A Walking skeleton | One requirement of the truss calculator goes once through the whole chain: frame, requirement, task and acceptance test, approval, work order, the coding agent in the cloud, independent verification, evidence, approval, merge. Operation through the command line. A test adapter without a model replays prepared behaviour. | I write requirement, plan and acceptance test myself. No roles except Implementer and Verifier. No dashboard, local only. | With the test adapter, the walking skeleton runs through completely from a fresh clone every time. With the chosen agent it is executed twice from a fresh clone; at least one execution succeeds up to the merge, and an execution that does not succeed ends in a correctly recorded blocker. One command shows the chain from the requirement through the test to the evidence. |
| B Roles and approvals | Analyst, Planner, Test Designer, Reviewer and Security Engineer; all three approvals; plans with graded approvals; a General Manager. The Architect is selected for a plan but not executed | No dashboard; the change impact preview moves to stage D | J1 to J9 run for the truss calculator through the command line |
| C.1 Command center, local | The command center is the owner's working surface: four flows in the browser (overview and inbox, intent to approved plan, a plan live, decisions); the core in the background of the local server; signing once a day when the server starts; a public read-only view of an open project | Everything listed under "Not in the MVP"; hosting and sign-in | The owner goes through J1 to J8 for one new change in the browser; a plan runs on with the browser closed; the public view shows the same state (VR-022) |
| C.2 Command center, usable | The local command center works for the owner without help: inside the session of the server start a plan carries on by itself after each approval and merge; status, the next step and running jobs are shown from the records; approve and merge in one place; every stop has a reason; the load time is measured; the shipped files are delivered by one command of the owner | Everything listed under "Not in the MVP"; hosting and sign-in | The owner takes a plan of two tasks in the browser from an intent to the merge of both changes, typing no command after the start of the server, and the plan carries on after each merge without a click (VR-023) |
| C.2 part 3 SYNAPT | The command center as described in sections 2 to 5 and 9: the workspace and project levels; the General Manager answers from the records and prepares a new project, which the factory creates with its repository after my approval; one Operations Manager per project leads requirements and plan in conversation; the agent registry shows and, with approved revisions, changes agents and skills; the engineering network and the memory as zoomable graphs; settings show every connection. All on the real core, with the action classes of section 9 | Learning across projects; several simultaneous runs; hosting | The owner starts from one idea in the General Manager, gets a new project with its repository, defines its requirements and plan with its Operations Manager, and follows it to the first merged change, in the browser |
| C.3 Command center, hosted | The same core, hosted, with sign-in for invited users | Everything listed under "Not in the MVP" | An invited person goes through J1 to J9 in the browser |
| D Comparison | Exploratory first measurement on four changes with a hidden evaluation test set; a first version of the change impact preview (J9) | General statements about other projects | Results for S1, S2, S5 and S7 exist |

Not in the MVP:

- further project types, the adoption of existing repositories, licensed software;
- further coding agents and interactive operation in one's own editor;
- local isolation in a container, local models, confidentiality levels other than "open";
- learning across projects (the memory is shown, but nothing learned is adopted without a check), Diagnoser and automatic correction attempts;
- team communication with other people, and addressing a role other than the two managers directly;
- the data flow view and the cinematic design (an own, readable design is enough);
- several simultaneous runs, open registration.

The MVP is done when:

1. an invited person goes through J1 to J9 without my help;
2. the demo run can be repeated from a fresh clone;
3. comparison results exist for S1, S2, S5 and S7, whatever they are;
4. every requirement of the MVP can be traced back to a valid, passed verification record.

What is not in the table is not in the MVP. Whoever wants to add something records it as a change with its effects. Something else is dropped in return if the addition would otherwise exceed the agreed scope.

## 12. The Long-Term Goal

I do not only want to develop software with AI. I want to create a lasting software engineering infrastructure of my own, with which I can turn different technical ideas systematically into working, verified and maintainable software products.

For this, the Agentic Software Factory combines three essential elements:

**A reusable engineering engine, a collaborative team of humans and AI agents, and a central command center for the complete control and monitoring of all development processes.**

In the long run, the factory thus becomes my personal, AI-supported software development organisation – a platform with which I can plan, develop, verify and continuously improve my own projects together with human partners and specialised AI agents.

## 13. Goals

| ID | Goal |
| --- | --- |
| G1 | **Traceability.** Every requirement can be traced to the code that implements it and to the verification evidence that proves it – and back. |
| G2 | **Reproducibility.** For every commit, build and verification can be repeated with the same result: fixed environment, fixed seeds, recorded inputs. It is not promised that an AI model produces the same code again. For generation, the provenance is recorded instead: model, version, work order and parameters. |
| G3 | **Verified instead of claimed.** Nothing counts as done without evidence from a run the agent did not control, against criteria and acceptance tests it did not set itself. |
| G4 | **Human control.** Nothing is specified, planned or merged without an explicit, recorded approval. Routine execution runs on its own within the approved limits. |
| G5 | **Change safety.** Before a change, the factory shows what is affected, what is not, and what it cannot judge. |
| G6 | **Independence.** Coding agents are connected through a standardised adapter interface. An agent counts as supported when its adapter passes the conformance tests of this interface. A project stays usable without the factory because its artifacts are plain files in Git. |
| G7 | **Transparency of cost and effort.** Every model call is logged, budgets are enforced. The review time of the human and the lead time are recorded. |
| G8 | **One command center.** All projects, their state, open decisions and cost are visible and controllable in one place. |

## 14. Principles

| ID | Principle |
| --- | --- |
| P1 | Engineering artifacts live in the project repository; it is their single source of truth. The operational state (runs in progress, sessions, notifications, accounts, cost) has a persistent store of its own and never decides the engineering status. The work order given to an agent is a record in the project repository. |
| P2 | The engineering verification status (approved, implemented, verified, stale) and the status of a task (blocked, waiting for verification, waiting for approval) are derived from artifacts, approvals, evidence and recorded events, never set by hand. Only the current status of a run (running, unresolved) is operational state. The operational state may hold derived statuses for speed, but never as a truth of its own. |
| P3 | Agents propose, humans decide. |
| P4 | The effort follows the project (three process levels). |
| P5 | Existing agents, sandboxes and tools are reused. Only the engineering layer is built. |
| P6 | Confidential work stays where its owner allows (three confidentiality levels). |
| P7 | Every project type defines what "verified" means (project profiles). |
| P8 | Simple before sophisticated. Every extension must show its benefit in a measurement. |
| P9 | Every visualisation shows real state. No representation shows anything other than the actual state. |
| P10 | Whoever implements does not set what the work is measured against. |

## 15. How We Recognise That It Works

| ID | Success criterion | Preliminary target (assumption) |
| --- | --- | --- |
| S1 | On prepared changes to the reference project, the factory identifies affected parts better than an agent alone. | Recall on average at least 0.15 higher (decision threshold, not a proof of significance) |
| S2 | Changes pass a hidden evaluation test set at the first attempt more often with the factory than without. | Higher in the comparison |
| S3 | Someone who did not build a project can trace every requirement to the passed evidence. | Under one minute |
| S4 | A finished project can be rebuilt and verified from a fresh clone, with the same verification result. | One command |
| S5 | The cost per accepted change stays close to that of an agent alone. | At most 1.5 times |
| S6 | In the dashboard it is recognisable within a short time which project needs a decision from me. | Under ten seconds |
| S7 | The effort per accepted change – active human time and lead time – is not substantially higher with the factory than without. | Each at most 1.5 times |

**How S1 is measured.** For every prepared change it is fixed before the run which artifacts are actually affected: requirements, interfaces, components and tests. This list is made by someone who does not set up the factory for it. Recall is the number of correctly named affected artifacts divided by the number of all actually affected ones. Precision (correctly named divided by all named) is reported alongside, so that "naming everything" does not win. Every change runs three times per condition. The values per change and their mean are reported.

**Equal conditions.** The comparison agent uses the same model, the same tools including test execution, the same information and the same budget.

**Two kinds of tests.** Acceptance tests belong to the project: they are approved before the implementation and are known to the implementing agent. The evaluation test set belongs to the measurement: it is written beforehand by someone who sets up neither of the two conditions, stays hidden from both conditions and serves only to assess S2.

**Effort.** In both conditions the same is measured: the active time of the human (formulating, answering, checking, correcting) and the lead time from the change request to the accepted change. Better results with clearly higher total effort do not count as success.

**Classification.** Four changes to one reference project are a proof of feasibility. The first evaluation is exploratory. It allows no general statements about other projects or project types. The targets are thresholds for the decision whether to continue building.

If S1 and S2 are not reached after the core is built, the approach is reconsidered before anything further is built.

## 16. Non-Goals

| ID | Not a goal |
| --- | --- |
| N1 | A new coding agent or editor. |
| N2 | Autonomy in consequential decisions. For them a human approval is mandatory. Routine execution runs on its own within approved limits. |
| N3 | An app generator for users without a technical background. |
| N4 | The control of physical devices. |
| N5 | A commercial product in the first phase. |
| N6 | Agent teams that converse freely among themselves, or agents that change their own configuration. Agents and skills change only through revisions I approve (R1). |

## 17. External Constraints

C1 to C9 were set from outside the project when it started. They were last checked against their source on 23 Nov 2026; the source is not part of this repository. Some no longer match later decisions of the project; they are candidates for a change record. How they are assessed in detail is still outstanding.

| ID | Constraint | Consequence |
| --- | --- | --- |
| C1 | Publicly reachable MVP: a public address, already for MVP v0. A sign-in for invited users satisfies this; those who evaluate the MVP receive access. The protection of accounts and data is a requirement of this project's own. | Met in C.1 by the public read-only view; hosted operating mode in C.3 |
| C2 | Standard setup suggested from outside: GitHub, Codespaces, OpenCode, OpenRouter. No tool is prescribed; other agents, models and providers are allowed. A coding agent may run unattended outside a codespace. | The first supported agent is chosen in the architecture, with OpenCode as a candidate; the coding agents are Claude Code and Codex with the human's subscriptions (ADR-0007); the repository has a devcontainer – as a choice in line with the standard setup |
| C3 | Only synthetic or public data. No personal or confidential company data is sent to AI services. A key appears in no file, no prompt, no commit and no log; it is kept only as a secret of the platform that needs it. | Hosted operating mode only for open projects; records name persons by an identifier only |
| C4 | Evaluation suite. Business case with value in ranges, total cost based on actual token usage, evaluation evidence, a governance and rollout plan, and a recommendation. | Comparison "agent alone" against "agent with factory"; cost log from actual usage |
| C5 | A log of AI use with every submission: which tools were used and how the results were verified. | `docs/ai-use-log.md` |
| C6 | Dates: 4 Dec pitch, 11 Dec architecture sketch, 15 Jan MVP v0, 29 Jan MVP v1 and evaluation, 12 Feb business case draft, 26 Feb final MVP and governance, 5 Mar final presentation, 19 Mar business case | Determines which part is shown when |
| C7 | A team of three to four persons was foreseen. | The approvers of a project can be several persons |
| C8 | A documented specification and a clean commit history are part of what is assessed with the MVP. | Vision and requirements serve as the specification; commits are small and described |
| C9 | The model key provided to the project is capped. Model use through other keys is allowed. In every case model, token usage and cost are documented from actual usage. | A test adapter without a model; a small default model; cost recorded per key |

## 18. Open Questions

- Who in the team may approve.
- Which coding agent is supported first; decided in the architecture, see experiment E1, part 2.
- The licence of the factory (decided later).
- Whether the repository is renamed to SYNAPT, and its symbol.
- Which model provider the managers use first, and their budget.

## 19. Use of This Document

Requirements refer by identifier to goals (G), principles (P), external constraints (C), non-goals (N), fixed rules (R), stop conditions (H) and things the factory never does (X). A non-goal or an X statement is the source of a requirement that states what the factory must not be or do. Success criteria (S), journey steps (J) and sections are added where they apply, but they do not replace such a reference.

Derived requirements also name what they are derived from; the chain ends at one of these identifiers. A requirement that goes back to none of them does not belong in the factory. If the fitting identifier is missing, the vision is extended first.