# Proposal for a CODEOWNERS file

Status: **proposal, not in force.** 4 Dec 2026, written by the coding agent for the human's decision. It belongs to the draft decision record [ADR-0011](../03-architecture/adr/ADR-0011-second-human-contributor.md). No file `.github/CODEOWNERS` exists, and this proposal does not create one: the owner creates it, together with the settings named below, if the record is accepted.

## What the file would do

`CODEOWNERS` names whose review GitHub asks for when a pull request touches a path. That is all it does by itself. It grants no write access, it does not decide who may merge, and it does not make a review required. Two settings of the repository, which only the owner can make, give it force:

1. The permission of each account (the owner: admin; the frontend contributor: write).
2. A branch rule for `main`: require a pull request before merging, require a review from Code Owners, and do not let the rule be bypassed.

Without the second, the file is a list of names. With it, a pull request that touches a path of the owner cannot be merged without the owner's review. An approval of the factory, which is a signed record, is a different thing and is touched by none of this.

## The proposed file

`OWNER` and `FRONTEND` stand for the two accounts on GitHub; the owner fills them in. The last matching line wins, so the general lines come first and the frontend last.

```text
# Everything belongs to the owner unless a later line says otherwise.
*                                       @OWNER

# The owner alone. These lines repeat the first one on purpose: they stay right if the first line changes.
/src/factory/                           @OWNER
/schemas/                               @OWNER
/tools/                                 @OWNER
/.github/                               @OWNER
/.devcontainer/                         @OWNER
/pyproject.toml                         @OWNER
/AGENTS.md                              @OWNER
/CONTRIBUTING.md                        @OWNER
/docs/01-vision/                        @OWNER
/docs/02-requirements/                  @OWNER
/docs/03-architecture/                  @OWNER
/docs/04-engineering-process/           @OWNER

# The frontend of the command center, last, so that these lines win over /src/factory/ above:
# the frontend contributor reviews, or the owner.
/src/factory/center/static/             @FRONTEND @OWNER
/src/factory/center/README.md           @FRONTEND @OWNER
/tests/browser/                         @FRONTEND @OWNER
```

## What each area means

| Area | Paths | Review | Why |
| --- | --- | --- | --- |
| Core and governance in code | `src/factory/` without `center/static/`, `schemas/`, `tools/`, `pyproject.toml` | owner | Checks records, derives every status, decides about a merge; the schemas define the records |
| Workflows and environment | `.github/`, `.devcontainer/`, `src/factory/project_files/` | owner | Run with rights on GitHub, or are shipped to projects |
| Requirements, decision records, process | `docs/01-vision/`, `docs/02-requirements/`, `docs/03-architecture/`, `docs/04-engineering-process/`, `AGENTS.md`, `CONTRIBUTING.md` | owner | The governance of the factory. The contract of the command center lies here as well, so a new field needs the owner |
| Frontend | `src/factory/center/static/`, `tests/browser/`, the handbook `src/factory/center/README.md` | frontend contributor and owner | Open to the contributor, inside the rules of `CONTRIBUTING.md`: read-only, nothing invented, no new dependency |
| Everything else | reports, the backlog, the research, the glossary | owner, by the first line | No special rule |

"Frontend contributor and owner" means that either review satisfies the rule for those paths. Since the owner merges every pull request anyway, the owner sees every change; the line makes the contributor the first reviewer of frontend changes by others, for example by a coding agent.

## What stays open for the owner

- Whether the contributor works in the repository (write permission, protected `main`) or in a fork. The file is the same.
- Whether `tests/unit/` gets a line. A frontend change usually comes with a change of `tests/unit/test_workspace.py`; under the first line that needs the owner's review, which is what happens anyway.
- The two account names.
