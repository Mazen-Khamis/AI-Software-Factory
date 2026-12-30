# ADR-0009: The Owner Changes a Protected Default Branch through a Signed Owner Branch

Status: accepted, 30 Nov 2026 (proposed 28 Nov 2026). Point 2 added to on 20 Dec 2026 by [ADR-0022](ADR-0022-session-at-server-start.md), decision 1, with RC-018: the owner change of a draft (`approve task --from`) may also carry the signature of a session key whose grant lies on the records branch and whose policy lists the approval of states; every other owner change keeps the owner's principal alone. Adds to [ADR-0005](ADR-0005-approvals-and-merge.md), decision points 4 and 7. Follows the [architecture principles](../principles.md). To be specified in [github-and-ci.md](../spec/github-and-ci.md). Added to on 30 Dec 2026 by [ADR-0030](ADR-0030-project-grant-at-server-start.md) with RC-026: the frame of a new `open` project may be the frame template the owner signed with the human key at the start of a session, bound to the project by the session key; every other frame stays signed with the human key.

## Requirements served

FR-022 and FR-033 (no merge without approval), FR-032 (merge exactly the approved state), SR-024 (origin of a change can be verified), SR-007 (code of the agent has no privileged access), and every requirement that needs the owner to write the inputs of the factory: the frame, requirements, tasks and acceptance tests.

## Context

1. Once a project is set up, the protection rule of ADR-0005, point 4, lets a change onto the default branch only through a pull request with a passed `verify-trusted` and `approval-gate`. `verify-trusted` passes only for a task branch of the factory (`factory/TASK-…/RUN-…`). The exception of ADR-0008, point 5, covers shipped files only.
2. The owner therefore has no way to change the frame, requirements, tasks or acceptance tests of a project after it is set up, and no way to change the list of signers, although ADR-0005, point 7, says that a change to that list is "a change like any other". Package 11 found this: the frame of the integration repository names the test adapter and cannot be changed. Package 13 needs the owner to add the requirement, task and tests of the reference project.

## Alternatives considered

| Alternative | Why not chosen |
| --- | --- |
| Widen the exception of ADR-0008 to every owner change | Lifts the protection for each change; the exception was accepted because it is rare and narrow |
| Let the owner merge without the checks (a bypass for administrators) | Removes the protection for everyone, also for a stolen login of the owner without his key |
| Write every owner change as a task for the agent | The agent would write the frame and the tests that judge it, against SR-007 and the separation of ADR-0002 |
| A separate repository for the inputs of the factory | Two repositories to keep in step; the tests must be on the default branch where `verify-trusted` takes them |

## Decision

1. **Owner branch.** The owner makes his change on a branch named `owner/<topic>` from the head of the default branch, and opens a pull request. Only he can make such a change count: the name grants nothing by itself.
2. **Every commit is signed by the owner's key, valid now.** Every commit of the pull request, from its base to its head, must carry a good signature of **the owner's principal** (the principal of the human key that signed the frame, github-and-ci.md 8.2), read from the list of signers **as it is on the default branch at the base**. A change to the list therefore takes effect only after it is merged, and cannot sign itself in. The key must also be **valid at the time of the check**: a key whose `valid-before` has passed cannot authorise an owner change, whatever time its commit claims. This differs on purpose from the records branch, where a retired key's earlier records stay valid (ADR-0008): an owner change is judged as new, so a backdated commit gains nothing. Another human principal on the list, the recording key and any key of an agent never authorise an owner change.
3. **What an owner change may contain:** anything except the shipped files of the project (ADR-0008) and except `.github/` as a whole. Shipped files are replaced by ADR-0008, point 5, until a later stage. What it contains must still be readable by the factory: the frame, the list of signers, and every requirement and task it changes are checked against their schemas with the validators the core already has. A change that fails them is refused, and so is a change after which the list of signers holds no valid key of the owner's principal.
4. **`verify-trusted` for an owner branch** checks points 2 and 3 with code and data from the trusted copy of the default branch only, never from the pull request, and writes an attested result with the kind `owner_change` that names the base and the head it judged. It runs no acceptance tests: an owner change may add tests that fail until a task implements them.
5. **`approval-gate` for an owner branch** passes only if the attested result for exactly this base and head has the kind `owner_change` and passed, and it checks points 2 and 3 again itself. The signatures of the commits are the owner's approval; no approval record is written. **Every guarantee of this decision is enforced by the two required checks**, so that a merge started any other way, also through GitHub's own button, gets no further than a merge by the core. The protection rule requires the branch to be up to date (ADR-0005, point 5), so a change of the default branch after the checks, the list of signers included, needs the checks again.
6. **Merge.** The owner merges with a command of the core, which checks points 2 and 3 a third time, requires the branch to be up to date, merges with `--match-head-commit`, and checks the tree as for a task (ADR-0005). That the core merges is a rule of the process, not a technical guarantee; the guarantee is point 5. The merge is a merge commit, as for a task (ADR-0005; the linear history of ADR-0006 applies to the records branch only), so the owner's signed commits stay in the history of the default branch.
8. **Where the checks come from.** Both required checks are accepted only from GitHub Actions, as the protection rule already names their source (github-and-ci.md, section 7), and both run the code of the default branch, never code of the pull request (ADR-0003).
7. **Frame state.** A merged owner change that touches the frame, the list of signers, a requirement, a task or a test changes the frame state, so the next start needs a new approval of the states, as before.

## Reasons

- The protection of ADR-0005 stays whole: no bypass, no setting is lifted. What lets the change in is the owner's key, the same anchor as for approvals.
- A coding agent cannot make an owner change: it never holds a human key (ADR-0005, point 3), and the core writes only branches named `factory/`.
- The list of signers is read from the base, so a change cannot add the key that signs it.

## Tests

| No. | Test | Expected |
| --- | --- | --- |
| OC-01 | An owner commit signed with a retired human key, also one dated back before the limit | refused by `verify-trusted`, `approval-gate` and the core |
| OC-02 | An owner commit signed with a valid key of another principal on the list, and one with the recording key | refused |
| OC-03 | The default branch, its list of signers included, changes after the checks passed | GitHub refuses the merge until the checks ran again on the new base |
| OC-04 | An owner change that touches `.github/` or a shipped file, or a frame that fails its schema | refused |
| OC-06 | The owner's key reaches its `valid-before` after the checks passed and before the merge; and an owner change that leaves no valid key of the owner on the list | the core refuses the merge; the second is refused by the checks |
| OC-05 | A merge through GitHub's own button of an owner change whose checks did not pass | refused by GitHub; and of one whose checks passed, the same result as a merge by the core |

OC-01 and OC-05 run against GitHub before this decision is relied on.

## Remaining risks

- A stolen human key can now change the frame, the tests and the list of signers through an owner branch, not only approve a change. This was already possible in effect through approvals of the owner; retiring the key (ADR-0008) ends it.
- The checks judge the key at the time they run. If the key reaches its limit between the checks and a merge through GitHub's own button, with base and head unchanged, the checks are not run again and the merge goes through; the core's merge checks again just before. Limits are set by the owner himself, so this needs the owner to merge against his own retirement.
- In stage A the list of signers has one human principal, the owner. When another person gets a human key in a later stage, who may change what has to be decided again.
- An owner change is not tested: it can leave the default branch with failing tests. The next task shows it.
- The workflows and the gate script change, so the projects that exist need them replaced by the exception of ADR-0008 once more.

## Accepted by

Mazen Khamis, 30 Nov 2026, after OC-01 (trusscalc pull request 2, merged with factory merge owner; its finding, the gate listing artifacts with POST, fixed in #34) and OC-05 (trusscalc pull request 4, merged with GitHub's button as a merge commit, the same result as a merge by the core). VR-014. The refusal of the button while checks run was not observed.
