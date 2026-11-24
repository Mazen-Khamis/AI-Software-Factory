# Architecture Principles

Status: Draft 3, 24 Nov 2026. Set by Mazen Khamis. Every architecture decision under [adr/](adr/) refers to these principles.

> **Reuse what works. Build only what creates value. Validate what is uncertain.**

The factory does not build technical infrastructure where a mature, reliable and well-integrable solution exists. Its own value lies in the layer that connects existing components: traceability from requirement to code, coordination of the workflow, verification policies, human approvals and change management, and above them the command center.

## 1. Rules

1. **Reuse before build.** Existing solutions, SDKs, frameworks and established engineering patterns are preferred.
2. **Evidence over hype.** A solution is chosen for proven quality, reliability, maturity and fit, not for popularity or promises.
3. **Simplicity first.** Start with the simplest architecture that meets the requirements reliably.
4. **Build for differentiation.** Build only what makes the factory distinct, or what available solutions do not cover well enough.
5. **Discuss uncertainty.** Where there is no clear favourite, compare the alternatives and decide together.
6. **Justify complexity.** Add complexity only when an approved requirement demands it or a clear, testable benefit supports it. Validate the benefit where this is feasible.

Simplicity never removes a boundary that the requirements set. Independent verification, human control and the isolation of projects stay in force, in particular SR-006, SR-007, SR-020, SR-021 and SR-024 of [05-security.md](../02-requirements/05-security.md).

## 2. How a decision is made

1. **Identify** the existing solutions that could meet the requirements.
2. **Compare** the viable candidates where the choice matters. Besides the requirements, look at the effort to integrate and maintain a solution over its life, and at the cost of replacing it later.
3. **Validate** what is materially uncertain, with a small experiment under [05-evaluation/experiments](../05-evaluation/experiments/).
4. **Adopt** the simplest solution that meets the requirements adequately. Build only the missing capabilities and the product-specific integration logic that existing solutions cannot adequately provide.

**Validation is proportional to risk, uncertainty and impact.** An established, low-risk solution may be adopted on the basis of its documentation and known compatibility. A solution that touches a security requirement, or a capability that is uncertain, is adopted only after it has been shown to meet the approved requirements it touches, as experiment E1 did for the platform.

**Replaceability is not a goal in itself.** A layer of abstraction is built only where replacing a component is a goal of the product, as for coding agents (G6, IR-001). For other components, the cost of a later change is weighed in step 2, but no abstraction is built for it.

## 3. What a decision records

Only what is needed:

- the requirements it serves;
- the alternatives that were considered;
- the decision;
- the reasons;
- the risks that remain.

A full decision record under [adr/](adr/) is written for decisions that would be expensive or hard to reverse later. A decision record is a file `ADR-NNNN-short-description.md` under [adr/](adr/), numbered in sequence; a number is never reused. The records are listed in [system-architecture.md](system-architecture.md). A smaller decision is recorded in [system-architecture.md](system-architecture.md) with the same five points in short form.

Every decision record has a status: **proposed**, **accepted** or **superseded**. An accepted record is not rewritten in substance. A fundamental change is a new record that supersedes the earlier one, and the earlier one names it. A correction that does not change the decision, such as a broken link, may be made in place and is noted in the record.

**Who decides.** A decision is proposed by anyone, human or agent. Decisions about the factory itself are accepted, changed or superseded only by the approvers of the factory; until the team of the capstone is formed, this is its owner. Decisions within a project that the factory develops follow the approvers named in the frame of that project (SR-005). A coding agent never sets a decision to "accepted".

## 4. Scope of the architecture work

Not every topic of the architecture is worked out at once.

- First, decide what the next working step of development needs.
- Adopt known, proven solutions directly where they meet the requirements.
- Examine unclear or risky decisions with small experiments.
- Long-term ideas, such as a knowledge graph, a learning engine or complex orchestration of agents, are kept possible in the structure but are not built before a need is shown.

The goal is not the most complex factory, but the simplest architecture that fulfils the vision reliably and can be extended when a need is shown. These principles are kept short on purpose; a new rule is added only when a real decision needed it.