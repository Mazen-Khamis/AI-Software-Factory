# Course Assignment – Source and Check of the Course Constraints

Status: Draft 2, 23 Nov 2026.

The vision takes its course constraints C1 to C6 from the project brief. This file records what the pages of the course say, so that each constraint can be confirmed or corrected.

**How this was read.** The three pages below were read on 23 Nov 2026 through an automated extraction, not by a human. A human should check the rows marked "to confirm" against the pages before anything is changed because of them.

This file does not copy the pages. It states facts in its own words and points to the pages for the wording.

## Sources

| Page | Address |
| --- | --- |
| Course site | https://www.gen-ai.startupengineer.io/ |
| Team capstone | https://www.gen-ai.startupengineer.io/assignments/01_assignment_capstone |
| Setup guide | https://www.gen-ai.startupengineer.io/sessions/02_agent_workbench/setup |

Not yet read: the detailed rubrics. The capstone page announces them for before the session of 4 Dec 2026.

## Check of C1 to C6

| ID | Constraint in the vision | What the pages say | Verdict | Consequence |
| --- | --- | --- | --- | --- |
| C1 | Publicly reachable MVP with protected accounts and data | A deployed prototype with a public address is required, already for MVP v0. No hosting platform is named. Protection of accounts and data is not mentioned. | Confirmed in part | "Public address" is the course's part. "Protected accounts and data" is this project's own requirement and should be marked as such. |
| C2 | Tools: GitHub, Codespaces, OpenCode, OpenRouter | The four are the standard setup of the course. No tool is called required. Codespaces are created from a template repository of the course whose devcontainer installs OpenCode. Whether other agents or models are allowed is not stated. | Differs | "Prescribed" becomes "standard setup of the course". IR-003, IR-040 and IR-043 stay, but as a choice in line with the course, not as an obligation. To confirm with the instructor. |
| C3 | Only synthetic or public data; no secrets in repository, frontend or logs | Both parts are confirmed, and both are stricter than assumed, see the next table. | Confirmed, stricter | New constraints on data sent to AI services and on the handling of the key. |
| C4 | Evaluation and business case with total cost | An evaluation suite is due with MVP v1. The business case covers use case, value in ranges, total cost of ownership, evaluation evidence, governance and rollout plan, and a recommendation. The cost model must be based on actual token usage. A recommendation not to invest is a legitimate result. | Confirmed, more detailed | CR-004 names the contents. FR-143 is supported: cost from actual usage, not estimated. |
| C5 | Log of AI use, from the first commit | Every submission includes a short log that says which tools were used and how the results were verified. A starting point and a format are not given. | Differs | "From the first commit" is not a rule of the course. CR-005 is reworded. |
| C6 | Dates | Confirmed. Two details matter for the content: MVP v0 must be deployed at a public address, and MVP v1 comes with the evaluation suite. | Confirmed | The dates stay in the vision only. |

## What the Pages Say That the Vision Does Not Contain

| Point | What the pages say | Consequence |
| --- | --- | --- |
| Team | The capstone is done in teams of three to four. Teams are formed at the session of 4 Dec 2026. | Answers an open question of the vision. Approvers of a project can be several persons (SR-005 allows this). |
| Documented specification | A documented spec (PRD) is part of what is graded with the MVP. | New constraint. Vision and requirements together can serve as this document; to be decided how they are presented. |
| Clean commit history | Part of what is graded with the MVP. | New constraint for the engineering process. |
| Governance and rollout plan | Due with the final MVP and part of the business case. | New deliverable outside the system. |
| Data sent to AI services | "Never upload personal data or confidential company information to any AI service." (course site) | New constraint. It applies to every use of an AI, not only to the factory. It also answers the question about the identity of approvers: records and prompts name persons by an identifier only. |
| Handling of the key | "Your key is stored in exactly one place" (setup guide): as a Codespaces secret. It must not be put into a file, a message or the prompt of an agent, and not be committed. A committed key costs points. The setup script of the course searches files and history for keys. | SR-001 is confirmed and has a hard rule behind it. **Conflict with the plan for stage A**, see below. |
| Budget | The personal key is capped at 15 dollars for the semester and expires on 31 Mar 2027. Team projects get a separate team key from the session of 11 Dec 2026; its amount is not stated. At the cap the provider refuses requests. | SR-008 is met by the course key as it is. New constraint: all model use of the capstone must fit the cap. This makes the test adapter (IR-004) essential and limits the comparison of stage D. |
| Compute | Codespaces compute is capped per month on a free account. | To be kept in mind if agent runs happen inside a codespace. |
| Default model | The course sets a small default model and advises using stronger ones only when needed. | Input for the choice of model in stage A. |
| Grading | The capstone is half of the course grade: MVP with repository 15 points, business case 25, pitch 10. | The business case weighs more than the MVP. |

## Answers to the Open Questions of the Vision

| Question | Answer from the pages |
| --- | --- |
| Alone or in a team, and who may approve? | Team of three to four. Who may approve is for the team to decide. |
| Does a hosted mode for invited users satisfy C1? | Not answered. Required is a public address. Whether a sign-in for invited users counts is a question for the instructor. |
| When must the MVP be publicly reachable? | With MVP v0. |
| Which licence? | Not mentioned. |

## Conflict With the Plan for Stage A

Resolved on 23 Nov 2026, see "Answers of the Instructor": the team key may be stored as a secret of a CI service, and the agent may run unattended outside a codespace. The ways out listed below are no longer needed. The text is kept as a record of why the question was asked.

The requirements assume that the coding agent runs in a cloud environment that is separate from the owner's environment (IR-003, SR-006, SR-007), and the first experiment was planned with a CI service. Such a run needs the key of the model provider as a secret of that service.

The setup guide allows the course key in exactly one place: a Codespaces secret. A codespace, however, is the owner's own environment. An agent that runs there runs with the owner's rights, which is the case the threat model of the MVP excludes.

Ways out, to be settled before the first experiment:

1. Ask the instructor whether the team key may also be stored as a secret of the CI service.
2. Run the agent inside the codespace and change the security requirements and the threat model accordingly.
3. Use a key of one's own for automated runs, if the course allows it. The cost model must then still be based on actual usage.

## Answers of the Instructor

Received on 23 Nov 2026. Sender and channel: (to be filled in by a human). Keep the original message; it overrides the rule of the setup guide that the key is kept in exactly one place.

| Question | Answer |
| --- | --- |
| Team key as a secret of a CI service? | Yes, as a securely managed secret, with appropriate security measures. |
| Other agents, models or a key of one's own? | Yes. Model, token usage and cost must be documented accurately and included in evaluation and business case. |
| Sign-in for invited users counts as public? | Yes. The evaluation team must be given access. |
| Agent automatically and unattended outside a codespace? | Yes, with access controls and security boundaries. The separation of agent execution, independent verification and human approval is to be kept. |
| Cap of the team key? | Not answered. |
| Vision and requirements as the documented specification? | Not yet asked. |

## Consequences

Changes are made in the vision first, then in the requirements.

**Vision**

- C1: separate the course's part (public address, from MVP v0) from the project's own part (protected accounts and data).
- C2: "standard setup of the course" instead of "tools", with the template repository and its devcontainer.
- C3: add the rule on data sent to AI services and the rule on the handling of the key.
- C4: name the contents of evaluation and business case; cost from actual token usage.
- C5: a log with every submission, naming tools and verification; no "from the first commit".
- New: team of three to four; documented specification; clean commit history; governance and rollout plan; capped budget for model use.
- Section 18: the question "alone or in a team" is answered.

**Requirements**

- CR-005: reword according to C5.
- New constraints in `06-constraints.md`: no personal or confidential data to AI services; all model use within the cap of the key; documented specification; clean commit history (or in the engineering process).
- IR-003 and the open point "Where OpenCode runs": add the conflict above.
- SR-001: add the rules on the key from the setup guide to the prevention part.
- SR-008: note that the course key is capped by the provider.
- FR-143: source now also the cost model of the business case.

## Questions to the Instructor

1. May the team key be stored as a secret of a CI service, or only as a Codespaces secret?
2. May other agents, models or a key of one's own be used for automated runs?
3. Does an address with sign-in for invited users count as a public address?
4. What is the cap of the team key?
5. Do vision and requirement files count as the documented specification, or is one document in a given form expected?