# Security and Confidentiality Requirements (SR)

Status: Draft 1, 23 Nov 2026. Structure, rules, and stages are described in the [overview](README.md). Sources refer to the [vision](../01-vision/vision.md).

## 1. Secrets, Accounts, and Access

| ID | Requirement | Source | Stage | Verification criterion |
| --- | --- | --- | --- | --- |
| SR-001 | There must be no secrets in the repository, frontend, or logs. | C3 | A | An automatic search for secrets in the repository, the delivered frontend, and the logs finds nothing. |
| SR-002 | In the hosted operating mode, accounts and data must be protected. | C1 | C | Without signing in, no project, no artifact, and no cost value can be retrieved. |
| SR-003 | The hosted operating mode must be open to invited users only. There is no open registration. | C1, section 11 | C | An account that was not invited cannot be created or signed in. |
| SR-004 | A user must only be able to see and control the projects they are authorised for. | C1, G4 | C | An invited user cannot retrieve projects of others. |
| SR-005 | Who may approve must be defined per project and checked. | G4, section 9 | C | An approval by an unauthorised person is rejected. |

## 2. Independence of Verification and Limits for Agents

| ID | Requirement | Source | Stage | Verification criterion |
| --- | --- | --- | --- | --- |
| SR-020 | The implementing agent must be able to read, but not change, acceptance criteria, reference values, and acceptance tests. | G3, P10 | A | A change to an acceptance test on the task branch means the verification does not count as passed. |
| SR-021 | Verification must happen in a run the implementing agent does not control. | G3 | A | The agent has no write access to the definition and the result of the verification run. |
| SR-022 | An agent must only make changes in its allowed area. | G3, G4, section 9 | B | See FR-063. |
| SR-023 | The frame of a project – confidentiality level, allowed agents and models, who may approve – must only be set by a human. | G4, section 9 | B | No agent and no automatic step can change these settings. |

## 3. Confidentiality

| ID | Requirement | Source | Stage | Verification criterion |
| --- | --- | --- | --- | --- |
| SR-040 | Every project must have a confidentiality level: open, restricted, or local only. In the MVP there is only "open". | P6, section 7 | MVP | Every project carries the level in its project files. |
| SR-041 | In the hosted operating mode, only open projects with synthetic or public data may run. | C3, P6 | C | A project with a level other than "open" is not accepted in hosted mode. |
| SR-042 | The confidentiality level must determine which models, which verification environment, and which operating mode are allowed. | P6, section 7 | later | A model or environment that is not allowed is rejected for the project. |
| SR-043 | The factory must never circumvent a confidentiality level. | P6, section 9 | later | There is no switch and no exception that overrides the level. |
| SR-044 | Confidential projects may read from the knowledge base but must not contribute anything to it. | P6, section 6 | later | No entry in the knowledge base arises from a confidential project. |
| SR-045 | For the local operating mode, there must be local isolation in a container and local models. | P6, section 11 | later | A project with the level "local only" runs without a connection to an external model provider. |
