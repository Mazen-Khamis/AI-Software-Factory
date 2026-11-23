# Agentic Software Engineering — Compact Literature Journal

**Purpose:** Capture enough to recall each paper without rereading it. One row per paper; one row per unresolved question. Entries are concise, and detailed claims point back to the original source.

## Literature Matrix

| ID | Reference | Type | Research Gap | Objective | Method / Evidence | Main Contribution | Core Constructs | Key Takeaway | Limitation | Relevance | Open Question IDs | Sections | Review Status | Source URL |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| P001 | Hassan et al. (2026), Agentic Software Engineering: Foundational Pillars and a Research Roadmap | Vision / conceptual framework | Fast code generation does not guarantee trustworthy, merge-ready, auditable software. | Define a structured model for collaboration between human engineers and AI agents. | Literature and industry synthesis plus illustrative 7-ticket/28-PR scenario; no experimental validation. | SASE: separates SE for Humans (SE4H) from SE for Agents (SE4A) and connects them through versioned artifacts. | ACE, AEE, BriefingScript, LoopScript, MentorScript, CRP, MRP, VCR. | Reliable agentic SE needs explicit intent, adaptive workflows, verifiable evidence, human review and persistent knowledge. | Proposed architecture and benefits are not validated in a deployed SASE system. | Basis for human-in-the-loop Software Factory design, verification and learning. | Q001–Q007; O001 | §§1–2, 4–7, 9 | Summarized | https://arxiv.org/abs/2509.06216 |

## Open Questions Register

**Origin:** `Authors` = unresolved issue raised in the paper (question paraphrased); `Own` = my research question.  
**Status:** `Open` → `Investigating` → `Answered` (with evidence).

| Question ID | Paper ID | Origin | Theme | Open Question | Why Still Open | Source Section | Next Research Step | Status | Answer / Evidence |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Q001 | P001 | Authors | Specifications | How can briefs be machine-checkable without over-constraining design? | Natural language is ambiguous; rigid schemas impose premature choices. | §7.1 | Compare requirement schemas and traceability methods. | Open |  |
| Q002 | P001 | Authors | Orchestration | How should dynamic multi-agent workflows control cost and know when to stop? | Agents create subtasks at runtime; progress and termination are difficult to assess. | §7.2 | Review orchestration and budget-control experiments. | Open |  |
| Q003 | P001 | Authors | Verification | How can code quality be independently verified when agents prepare the evidence? | Self-generated tests and evidence may overlook defects or encourage test gaming. | §7.2 | Investigate independent testing, mutation testing and external reviewers. | Open |  |
| Q004 | P001 | Authors | Mentorship | How can feedback-derived rules be tested for actual improvement? | Rules depend on model interpretation and may conflict or overgeneralize. | §7.3 | Define before/after agent benchmarks for rule changes. | Open |  |
| Q005 | P001 | Authors | Persistent memory | How can agent memory retain useful decisions without becoming stale? | Past context can become irrelevant, wrong or non-reproducible. | §7.4 | Compare memory validation, retrieval and expiration policies. | Open |  |
| Q006 | P001 | Authors | Human oversight | When should a human intervene in an agent workflow? | It is difficult to distinguish productive exploration from failure. | §7.2 | Study escalation triggers and review workload. | Open |  |
| Q007 | P001 | Authors | Infrastructure | How can agent execution be secure, reproducible and cost-efficient? | Agents run unreviewed code and need controlled access to external tools. | §7.5 | Compare sandboxing and reproducibility approaches. | Open |  |
| O001 | P001 | Own | Evaluation | Does an evidence-gated multi-agent factory outperform simpler agent workflows? | SASE is a proposal; benefits are not experimentally established. | Own assessment; §§4, 7 | Design controlled comparisons on identical development tasks. | Open |  |

**Rule for future papers:** Add one literature row, then only material open questions. Link each question to its paper ID; when answered, record evidence in the final column rather than deleting the question.
