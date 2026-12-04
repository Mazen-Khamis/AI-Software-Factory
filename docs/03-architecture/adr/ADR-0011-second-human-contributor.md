# ADR-0011: A Second Human Contributor Works through Branches and Pull Requests

Status: proposed, 4 Dec 2026. Draft of a coding agent for the human's decision; not accepted and not in force. Nothing in it is built or switched on: no permission, no branch rule, no `CODEOWNERS` file and no line of `AGENTS.md` was changed for it. Follows the [architecture principles](../principles.md).

## Requirements served

CR-005 (AI use is documented), SR-005 (who may approve is defined), SR-006 (the means of approval is out of reach of every automatic step), FR-023 (an approval counts only from an authorised human). The record does not change any of them. It names in the section "What assumes one person" where their wording, or a document, would have to change before a second person could do more than this record allows.

## Context

1. Until now one person does everything a human does: writes requirements, approves, signs, merges, pushes `main`. The documents call this person "the human" and, in identifiers, "the owner". The [development workflow](../../04-engineering-process/development-workflow.md), section 1, lists the roles: the human, the coding agent, the assistant, a second reviewer. It has no role for a second human.
2. A second person will join to work on the frontend of the command center. The frontend is plain HTML, CSS and JavaScript under `src/factory/center/static/`. It only reads, it depends on the contract of the command center and on nothing of the core.
3. The factory keeps two things apart that are easy to mix up. **Governance of the factory** is who approves a requirement, a change request or a decision record of this repository; it is recorded in `approvals.md`, in `changes.md`, and in the section "Accepted by" of a decision record. **Approvals inside a project** that the factory works on are signed records made with the human key (ADR-0005). Neither of them is a pull request review on GitHub.
4. `AGENTS.md` holds the rules for coding agents. It says nothing about human contributors, and several of its rules (the two clones, the owner's configuration) are written for an agent on the owner's machine.

## Alternatives considered

| Alternative | Why not recommended |
| --- | --- |
| The second person gets the same rights as the owner | It would make a second approver of the factory without a decision about who approves what. C7 of the vision allows several approvers, but SR-005 and the principles name the human as the only one today. That is a change of requirements, not a setting. |
| The second person works only through a coding agent under the rules of `AGENTS.md` | Those rules assume the owner's machine and forbid things a human contributor must do, such as working in their own clone with their own account. |
| The second person works in a fork, with no access to the repository | Possible, and the proposal below works with a fork as well. It is not required: a branch in the repository with a rule that protects `main` gives the same guarantee and a simpler review. |
| **The second person works through branches and pull requests; the owner merges; approvals, signing and keys stay with the owner** | recommended |

## Decision (proposed)

1. **A second human contributor changes the repository only through branches and pull requests.** Nobody but the owner pushes to `main` or merges into it.
2. **The owner stays the only approver of the factory.** Approving a requirement or a change request, accepting a decision record, recording a verification, and every signature with the human key or the recording key stay with the owner. The contributor holds no key of the factory and needs none.
3. **A pull request review is review, not approval.** A review by the contributor or of the contributor's work helps the owner decide whether to merge. It creates no record of the factory and replaces no approval.
4. **The frontend is the contributor's area, inside its rules.** A change under `src/factory/center/static/` needs no change request as long as it shows what the contract already delivers. It stays bound by the contract, by the security requirements and by review: it may add no writing route, no privileged action, no dependency, and nothing that computes a status in the browser. `CONTRIBUTING.md` and the handbook of the command center state these rules.
5. **Everything else is the owner's area.** The core, the adapters, the command line, the files shipped to a project, the workflows, the schemas, the requirements, the decision records and the governance records. The contributor may propose a change there in a pull request; it is the owner's to write the requirement for it or to decline.
6. **Coding agents keep their rules.** `AGENTS.md` applies unchanged to every agent, also to one the contributor uses. A section "Human contributors" is added to it (text below), so that one file says who may do what.
7. **`CODEOWNERS` may name who reviews what, and nothing more.** The proposal for the file is [codeowners-proposal.md](../../04-engineering-process/codeowners-proposal.md). The file is not created by this record.

## What `CODEOWNERS` does and does not do

A `CODEOWNERS` file names, per path, whose review is asked for when a pull request touches the path. By itself it asks; it does not enforce and it does not grant.

- **Write access** to the repository comes from the permission the owner gives an account (read, triage, write, maintain, admin). `CODEOWNERS` gives nobody write access, and an account without write access cannot be a code owner.
- **A required review** comes from a branch rule of `main` that the owner sets: "require a pull request before merging", and in it "require review from Code Owners". Without that rule a pull request can be merged without the review the file names.
- **Who may merge** comes from the permission and from the branch rule (for example, restricting who can push to `main`), not from the file.
- **Signing and approvals of the factory** are untouched by all of this. They depend on keys and on the list of signers, which no setting of GitHub changes.

So the file is worth having only together with the two settings above, and those are the owner's to make. This record proposes; it changes no permission and no rule.

## What assumes one person

These places say or imply that one person does everything. Each would have to change, by a change request or an edit the owner makes, before a second person could do more than this record allows. Under this record as proposed, only the first three need a small edit; the rest stay true.

| Place | What it says | What would have to change |
| --- | --- | --- |
| [development-workflow.md](../../04-engineering-process/development-workflow.md), section 1 | The human is "the one person who approves and decides"; the table has no role for a second human; "Two working copies" describes the owner's machine | A row "Human contributor": works on branches, opens pull requests, never merges, never signs. Needed for this record. |
| `AGENTS.md` | Rules for agents only; rule 5 "the owner pushes" and rules 9 and 10 speak of the owner's clone and configuration | The section "Human contributors" below. Needed for this record. |
| `CONTRIBUTING.md` | Already written for contributors (4 Dec 2026) | Nothing, if this record is accepted as it is. |
| Vision, constraint C7 | "A team of three to four persons was foreseen", answered with "the approvers of a project can be several persons" | Nothing for this record: it adds no approver. A second approver of the factory would need a decision about who approves which kind of thing. |
| [principles.md](../principles.md), "Who decides" | Decisions about the factory are accepted only by its approvers; "until a team is formed (C7 of the vision), this is the human" | Nothing for this record. If the contributor is to accept decision records, this sentence and the check of the protected files change. |
| SR-005 | Approvers are defined per project; "in the walking skeleton, the project owner is the only approver" | Nothing for this record. A second approver of a project is a second principal with the role `human` in the list of signers and the frame of that project, with a key of their own; the record formats allow it, and it was never tried. |
| SR-006, FR-023 | The means of approval is one credential kept by the human | Nothing for this record. With two approvers: one key per person, never shared. |
| CR-005 and `docs/ai-use-log.md` | One row per work session with an AI | A contributor who uses an AI adds a row in the same pull request. The file has no column for who worked; the row has to say it without a personal name, for example by role. |
| The check `protected-files` in CI | A pull request may not change `approvals.md`, `verification.md` or the acceptance of a decision record | Nothing: it applies to every pull request, also the contributor's. The owner makes those changes directly. |
| The command center, FR-167 | "what waits for the human" is one list; "since your last visit" is kept per browser | Nothing for this record. A view per person would need identities, which the local, read-only server does not have (backlog B-11). |

## Proposed text for `AGENTS.md`

To be added by the owner if this record is accepted. Not added now.

```markdown
## Human contributors

These rules are for a person who is not the owner and works on this repository. Rules 1 to 4 and 6 to 8 above apply to a person as well.

1. Work on a branch and open a pull request. Do not push to `main` and do not merge; the owner merges.
2. Approvals, signatures, keys and governance records stay with the owner. You need no key of the factory. Do not approve a requirement or a change request, do not accept a decision record, do not record a verification.
3. A review on GitHub is a review. It is not an approval of the factory and creates no record.
4. The frontend under `src/factory/center/static/` is open to you inside its rules (`CONTRIBUTING.md`, section "Changing the frontend"): it only reads, it invents nothing, it adds no dependency. Anything else you may propose in a pull request; the owner decides whether a requirement is written for it.
5. A coding agent you use follows the rules for agents above. You answer for what it writes, and you add the row to `docs/ai-use-log.md`.
6. Rules 9 and 10 above speak of the owner's machine. On your machine: use your own clone, your own account and no key or configuration of the owner.
```

## Reasons

- It adds a person without adding an approver, so no requirement changes and the chain of trust stays as it was verified.
- It puts the boundary where the code already has one: the frontend depends on the contract only, and tests check that the server and the frontend only read.
- It keeps one place for the rules (`AGENTS.md`, `CONTRIBUTING.md`) and says plainly what a setting of GitHub can and cannot guarantee.

## Tests (when in force)

- The check `protected-files` fails a pull request of the contributor that changes a protected file (exists today).
- The tests of the read-only boundary fail a frontend change that sends anything but `GET`, and a route that reaches a writing function (`tests/unit/test_read_only_boundary.py`).
- Inspection: the branch rule of `main` requires a pull request and the owner's review; the contributor's account has no admin right. The owner checks this in the settings; `factory doctor` does not look at this repository.

## Remaining risks

- **Without the branch rule the separation rests on agreement.** An account with write access can push to `main` unless a rule forbids it. Setting the rule is the owner's step; this record cannot check it.
- **The area is a path, not a guarantee.** A pull request can touch the frontend and the core together. `CODEOWNERS` with a required review makes that visible; the owner still has to read the diff.
- **A frontend change can mislead without writing anything**, for example by showing a status the core did not give. The rules forbid it and the tests catch the common forms; review has to catch the rest.
- **Review load moves to the owner.** Every pull request waits for one person.

## Accepted by

Open
