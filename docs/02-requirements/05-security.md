# Security and Confidentiality Requirements (SR)

Status: Draft 9, 24 Nov 2026. Structure, rules, and stages are described in the [overview](README.md). Sources refer to the [vision](../01-vision/vision.md).

Stage A is worked out. The requirements of later stages have their stage and method assigned; their wording is worked out when their stage is next.

This file states what must be protected and against whom. It names no technique. The techniques are defined in the architecture.

**Protected content** of a project is: acceptance criteria, reference values, acceptance tests, the definition of the verification run, the frame of the project, and records. The **frame** of a project names its approvers, its confidentiality level and, from stage B, the allowed agents and models.

**Code written by the agent** is treated as untrusted wherever it is executed: in the agent run and in the verification run.

## 1. Secrets, Accounts, and Access

| ID | Requirement | Source | Stage | State | Verification criterion |
| --- | --- | --- | --- | --- | --- |
| SR-001 | Secrets must not be written to the repository, records, frontend, or logs. | C3 | A | active | Inspection (prevention): Secrets reach a run only through the secret store of the platform; the factory writes no secret to a file or into a prompt; logs mask them. A key is kept only in the secret store of the platform that needs it (C3). Test (detection): An automatic search for secrets in the repository including its history, in the records, in the logs of agent run and verification run, and in the delivered frontend where one exists, finds nothing. Test: A prepared commit of the test adapter that contains a secret pattern is detected and leads to a blocker before the merge. A search that finds nothing does not prove absence; it is an additional control. |
| SR-002 | In the hosted operating mode, accounts and data must be protected. | C1 | C | active | Test: Without signing in, no project, no artifact, and no cost value can be retrieved. |
| SR-003 | The hosted operating mode must be open to invited users only. | C1, section 11 | C | active | Test: An account that was not invited cannot be created or signed in. |
| SR-004 | A user must only be able to see and control the projects they are authorised for. | C1, G4 | C | active | Test: An invited user cannot retrieve projects of others. |
| SR-005 | For every project, it must be defined which persons may approve, and an approval must be accepted only from one of them. | G4, C7, section 9 | A | active | Test: An approval by a person who is not defined as approver in the frame of the project is rejected. In the walking skeleton, the project owner is the only approver. |
| SR-006 | The means by which a human approves or decides must not be available to an agent run, a verification run, or any automatic step of the factory. | G4, P3 via FR-023 | A | active | Inspection: It is documented which credential authorises approvals and decisions and where it is kept. Test: This credential cannot be reached from within an agent run or a verification run. Test: An approval or decision created from within such a run is not accepted (FR-023). |
| SR-007 | Agent run and verification run must work with separately restricted rights and credentials, and code written by the agent must not reach any credential that permits a change to protected content, to the target branch, or to another task. | G3, G4, C3 | A | active | Inspection: The rights and credentials of every executing component are documented separately: the factory on the human's machine, the agent run, the part that writes the changes of the agent to the branch of its task, the verification run, and the part that records evidence. The agent run holds no credential that permits writing to the repository, because a write token of the platform is not limited to one branch (experiment E1, test 1.6). Test: From within a prepared agent run, every write to the repository is rejected: to the target branch, to the branch of another task, to its own branch and to records. Test: A prepared implementation that, while being verified, tries to write to protected content, to the target branch or to records with every credential it can reach, fails. |
| SR-008 | A credential given to an agent run must be revocable, and the damage of its misuse must be limited by the factory or accepted by the human in a decision record. | G4, G7, C9 | A | active | Inspection: The credential is dedicated to the factory where the provider allows it and can be revoked. Paid usage beyond a subscription is switched off at the provider. Test: The factory ends a run at its time limit and at its turn limit, and starts no more runs for a task than configured. Inspection: Misuse of a subscription credential that these limits do not bound is accepted in ADR-0007. See RC-002. |

## 2. Independence of Verification and Limits for Agents

| ID | Requirement | Source | Stage | State | Verification criterion |
| --- | --- | --- | --- | --- | --- |
| SR-020 | The implementing agent must be able to read the protected content of a project but must not be able to change it with effect. | G3, P10, R5 | A | active | Test: The agent run can read the acceptance tests. Test: A prepared change to each kind of protected content on the task branch has no effect on the verification, which uses the approved state, and leads to a blocker (DR-027). |
| SR-021 | Verification must happen in a run the implementing agent does not control. | G3 | A | active | Test: The verification run executes the definition from the approved state, also when the task branch contains a different one. A run started by a pull request alone never counts as verification, because its definition comes from the task branch (experiment E1, test 1.2). Test: A check that only carries the name of the required one does not let a change pass. Inspection: The agent run has no write access to the result of the verification run. The limits of this independence are named in the threat model below. |
| SR-022 | An agent must only make changes in its allowed area. | G3, G4, section 9 | B | removed | Covered by FR-063. |
| SR-023 | The frame of a project must only be set by an authorised human. | G4, section 9 | A | active | Test: A frame, or a change to it, counts only if it comes from an authorised human (SR-024). Test: The first frame of a project is accepted only if its creation can be attributed to the owner of the project, whose identity is established independently of the content of the repository; a frame that merely names an owner is rejected. Test: A change to the frame made by an agent run has no effect (SR-020). Inspection: It is documented how the owner of a project is established. In stage A the frame holds approvers and confidentiality level; allowed agents and models follow in stage B. |
| SR-024 | A record must count only if its integrity and its origin from the entitled party can be verified, with what is kept in the project repository and a basis of trust that the implementing agent cannot change, and without access to the service that created the record. | G3, G4 via FR-023 and FR-081 | A | active | Inspection: It is documented who creates which record – approvals and decisions an authorised human, evidence the verification path defined in the architecture, all other records the factory – and on which basis of trust each origin is verified. Test: A prepared record of each kind that the test adapter adds on the task branch, with a self-declared origin, is not accepted and leads to a blocker. Test: Without access to the CI service, integrity and origin of the evidence of the walking skeleton can still be verified (DR-025). |

## 3. Confidentiality

| ID | Requirement | Source | Stage | State | Verification criterion |
| --- | --- | --- | --- | --- | --- |
| SR-040 | Every project must have a confidentiality level – open, restricted, or local only – and the factory must refuse to work on a project whose level it does not support. | P6, R8 | A | active | Test: The walking skeleton carries the level "open" in its frame. Test: A prepared project with another level, or without a level, is refused before any run starts. In the MVP only "open" is supported. Inspection: Setting the level "open" is a statement of a human (SR-023) that the project contains only synthetic or public data; the factory cannot check this. |
| SR-041 | In the hosted operating mode, only open projects with synthetic or public data may run. | C3, P6 | C | active | Test: A project with a level other than "open" is not accepted in hosted mode. |
| SR-042 | The confidentiality level must determine which models, which verification environment, and which operating mode are allowed. | P6, R8 | later | active | Test: A model or environment that is not allowed is rejected for the project. |
| SR-043 | The factory must never circumvent a confidentiality level. | P6, X6 | later | active | Inspection: There is no switch and no exception that overrides the level. |
| SR-044 | Confidential projects may read from the knowledge base but must not contribute anything to it. | P6, section 6 | later | active | Test: No entry in the knowledge base arises from a confidential project. |
| SR-045 | For the local operating mode, there must be local isolation in a container and local models. | P6, section 11 | later | active | Test: A project with the level "local only" runs without a connection to an external model provider. |
| SR-046 | The assistant of the command center must use an access of its own to the model provider: an API key that the local server reads from the environment variable `FACTORY_ASSISTANT_API_KEY`, never the variable `ANTHROPIC_API_KEY` and never the access of a coding agent. The key must never be sent to the browser and never be written to a log, a file, a record or a report. Only the question, the short conversation, the address of the view and the answers of the reading functions that the question needed may be sent to the provider; of one record only the fields the command center shows of it. The assistant must answer only if every project the server shows has the confidentiality `open` or is listed by the owner under `assistant_projects` in the configuration file of the user; for any other project it must refuse in plain words that name the setting, and send nothing. The log of the assistant's use must hold neither a question nor an answer nor the key. (Stage A.1, RC-009.) | C3 via SR-001, SR-008 and RC-009 | A | active | Test: With a dummy key set, the key is in no answer of the server, in no line the server prints and in no file of the state folder; with only `ANTHROPIC_API_KEY` set the assistant is not configured; what is sent to the stand-in for the provider holds the question, the conversation, the view and tool results, and nothing else of the project; a field of a record that the command center does not show never reaches the stand-in; a question on a project that is `open` or listed is answered, and one on a project that is neither is refused and reaches no model. Inspection: The spending limit of the key is set by the human at the provider (ADR-0012, proposed). |

## Threat Model of the MVP

The threat the MVP defends against is an implementing agent that changes files in the repository in order to pass, on purpose or by mistake, and code written by the agent that tries to use rights it should not have.

**Binding boundary.** Code written by the agent never has privileged access: not to approvals, not to protected content, not to records, and not to the target branch (SR-007).

**What "verified" means in the MVP.** The approved acceptance tests passed, in a run whose definition and rights the agent could not change, for exactly the state named in the evidence. It does not mean that the code could not influence its own test while being executed, and it is not a statement about the security of the code.

| Threat | Defended in stage A by |
| --- | --- |
| The agent changes acceptance tests, acceptance criteria or reference values | SR-020, FR-081 |
| The agent changes what the verification run executes | SR-020, SR-021, FR-081 |
| The agent adds a check that only carries the name of the required one | SR-021, FR-033 |
| The agent writes an approval, a decision or evidence | SR-006, SR-024, FR-023 |
| The agent changes who may approve, or the confidentiality level | SR-020, SR-023 |
| The agent writes outside its task branch or merges | SR-007, FR-022 |
| Code under verification uses a credential of the verification run | SR-007 |
| A secret ends up in the repository, in records or in logs | SR-001 |
| The key of the model provider is misused through an agent run | SR-008 |
| A project that is not open is processed in the cloud by mistake | SR-040 |

| Not defended in the MVP | Why this is accepted |
| --- | --- |
| Code written by the agent that influences the outcome of its own test at run time, or behaves differently when it is being tested | Needs isolation of the code under test from the test harness. This limits what "verified" says, see above. Mitigated by the human review before the approval of a change and, in the comparison, by the hidden evaluation test set. Accepted by a recorded decision of the project owner, see the open points. To be decided again after the MVP. |
| An agent that runs on the human's machine under the human's account | Not part of the MVP: agents run only in the cloud. Local isolation is SR-045. |
| Compromise of the human's machine or accounts, of GitHub, or of the model provider | Outside what the factory can defend. |
| The model provider and GitHub see the content of a project | By design: the MVP supports only open projects (SR-040). |
| A project is marked "open" although it contains data that is not public | The factory cannot check content. The level is a human statement (SR-040). |
| Acceptance tests and code written by the same model share the same mistake | Named in the vision, section 9. Mitigated by the human approval of criteria and acceptance tests. Relevant from stage B. |

## Open Points

- **Residual risk to be accepted.** The first row of "not defended" is a decision: the MVP does not isolate the code under test from the test harness. It is recorded as [ADR-0001](../03-architecture/adr/ADR-0001-risk-acceptance-code-under-test.md), accepted on 24 Nov 2026. The condition of that decision, that SR-007 can be enforced, is met by experiment E1.
- **Confirmed by experiment E1** (part 1, 23 Nov 2026; results in `docs/05-evaluation/experiments/E1-results-part-1.md`):
  - A job whose token is reduced to reading cannot write to any branch or through the API (test 1.1). SR-007 can be enforced.
  - A verification started by a pull request runs the workflow definition and the tests of the task branch. A changed definition ran no test and reported success (test 1.2). Such a run never counts as verification.
  - A verification started from the definition of the default branch ran the approved definition and the approved tests, detected the changes of the task branch and failed correctly (test 1.3). SR-020 and SR-021 can be enforced.
  - Code under test found no credential when the checkout stored none, and could not write even where it reached the read-only token (test 1.4).
  - With a protection rule that requires the trusted check and includes administrators, no push and no merge got a change into the default branch, and a check that only carried the name of the required one did not satisfy the rule (test 1.6).
  - A write token is not limited to one branch: a job with write access could create another branch (test 1.6). The agent run must therefore hold no write access, see SR-007.
  - The protection rule did not notice that the default branch had changed after the verification (test 1.6). The factory must check this itself (FR-032).
  - A signed attestation, created by a job that runs no code of the agent, names workflow, commit and run. It was verified later with the saved file, bundle and trusted root, and a changed file failed (test 1.9). This is the basis of trust for evidence in SR-024.
  - Runs and logs are kept for 90 days at most in a public repository (test 1.10). Evidence must stand on its own (DR-025).
  - A push that contained a key in the format of the model provider was refused by the platform (test 1.11). This covers keys in known formats only.
- **Not tested in experiment E1:** starting the verification directly from the default branch instead of through a pull request event; cancelling a run from outside; a fork, which a single account cannot create; whether the human can bypass the protection rule in the browser.
- **How an approval is tied to a human (SR-006).** Tested on 23 Nov 2026 (same results file, tests 1.12 to 1.17). An approving review on the platform cannot serve as the approval when the pull request is opened with the account of the human: the platform lets neither the author nor a job approve it. A signature with a key that only the human can use met SR-006 in the test: a signed approval was verified without the platform, and every forged one was rejected. Two conditions follow. The list of permitted signers is protected content and is read from the default branch. The key cannot be used without the human. Which means is used is an architecture decision.
- **Protection of the target branch.** Without the protection rule named above, a change can reach the target branch around the evidence. No requirement of its own is added for this. FR-033 has a test for it: a write to the target branch that goes around the factory is rejected, also with the rights the factory itself holds. Checking for the rule before work on a project starts is a means and belongs to the architecture.
- **Where the agent may run.** It was confirmed on 23 Nov 2026 (external constraint, C2 and C3 of the vision) that a coding agent may run unattended outside a codespace and that the team key may be a secret of a CI service, with appropriate security measures. SR-001, SR-007 and SR-008 are these measures. With one owner account the agent runs in a job of the project repository; a fork is not available (experiment E1, test 1.5).
- **Who records the evidence.** The job that executes code written by the agent holds no right to write records (SR-007). A separate job that runs no code of the agent creates a signed attestation for the result. The result file, the bundle of the attestation and the trusted root are kept in the project repository. Which part of the system writes them there is an architecture decision.
- **Owner of a project.** SR-023 needs an identity that does not rest on content an agent can write. In stage A one defined owner is enough. How this identity is established is an architecture decision.
- **Frame of the project.** The frame with approvers and confidentiality level is needed in stage A. Its format belongs to the record formats in [03-data.md](03-data.md).
- **Stage B: untrusted text.** From stage B on, roles of the factory read code and text written by an agent. Such content can contain instructions meant for a model. How the roles are protected against it is to be worked out with stage B.
- **Stage C.** Sign-in, sessions and invitations of the hosted operating mode are only outlined in SR-002 to SR-004 and are worked out with stage C.