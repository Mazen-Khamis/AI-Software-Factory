# ADR-0002: The Agent Runs with Read Rights and Hands Over a Change Package

Status: accepted, 24 Nov 2026. Decisions D1, D1a and D9 of the [system architecture](../system-architecture.md). Follows the [architecture principles](../principles.md).

## Requirements served

FR-061 (own branch per task), SR-001 (secrets are not written anywhere), SR-007 (code written by the agent never has privileged access), SR-008 (cost of a run is bounded), SR-020 (protected content cannot be changed with effect), IR-003 (the agent is started automatically in a cloud environment).

## Alternatives considered

| Alternative | Why not chosen |
| --- | --- |
| The agent job holds a write token and pushes to its task branch itself | A write token is not limited to one branch. A job with `contents: write` created another branch (E1, test 1.6). |
| The agent works in a fork | A single account cannot fork its own repository (E1, test 1.5). |
| A separate CI job with a write token, which runs no code of the agent, writes the package to the task branch | Could keep the boundary, but adds a privileged workflow with its own credential and its own handover. For stage A, the core already holds the right to write and can make the checked write without this component. |
| The agent runs on the owner's own machine | Unattended runs outside a codespace are allowed by the instructor, and a job of the CI service is isolated from the owner's keys. On the owner's machine the agent would run next to the human signing key. |

## Decision

1. The coding agent runs in a job of GitHub Actions in the project repository. The token of the job (`GITHUB_TOKEN`) is limited to `permissions: contents: read`; every other permission is off. The only other credential in the job is the key of the model provider, as a secret of the platform, with a spending limit. The job holds no credential that can write to the repository and never the human signing key.
2. When the agent has finished, the job stages only the paths that the work order permits (with `git add` on those paths, so that new files are included) and creates the change package with `git diff --cached --binary` against the base commit named in the work order. Before the package is stored or handed over, an established secret scanner checks it, and a package with a finding is not handed over. These steps run in the same job as the agent, so they prevent accidents, not attacks; the binding check is the one of the core in point 3.
3. The core, in the human zone, applies the package with `git apply --index` in a fresh, temporary working tree at that base commit, with a controlled Git configuration: hooks off (`core.hooksPath` set to an empty location), no filter or diff drivers, no configuration read from the package. Then it checks the resulting tree, not the text of the package: only paths on the allowlist of the task, only regular files that are not executable, nothing protected.
4. Nothing from the package is executed, neither while it is checked nor while the commit is made. Only if the check passes does the core commit the result to the task branch, in the same controlled configuration. The temporary working tree is then removed.
5. How the package is handed over (for example as an artifact of the run), how it is matched to the run and the base commit, its size limit, the secret scanner, and the check that the task branch still has the expected base before the write are defined in the adapter contract.

## Reasons

- Nothing that runs code of the agent can write to the repository. The binding boundary of the threat model (SR-007) holds by construction, not by trust in the agent.
- Git applies the package. Only the check of the resulting tree is built (principles, rule 4).
- The check was tried with nine prepared packages: the honest one was accepted; a changed acceptance test, a symbolic link, an executable file, a submodule, a path with `../`, a path into `.git/hooks/`, an absolute path and a package against another base were all rejected, and nothing was written outside the working tree (E1, test 1.20).

## Remaining risks

- The tests of 1.20 ran with git 2.43.0. Another version of Git might treat a crafted package differently. The nine cases become acceptance tests of stage A, so they run with every version that is used.
- The core handles untrusted input in the human zone, where the human signing key is kept. Point 3 keeps this step away from the rest of that zone, but it is not a sandbox. A fault in Git itself while applying a package is not covered.
- The key of the model provider is in the same job as the code of the agent, which could read it and send it elsewhere. Its spending limit bounds the damage (SR-008). It is changed if it is ever exposed.
- Whether a given coding agent can be held to read rights and still finish its work is tested per candidate in part 2 of E1 (D8).

## Accepted by

Mazen Khamis, 24 Nov 2026

## Changed by

- [ADR-0007](ADR-0007-coding-agents-and-access.md), 24 Nov 2026: decision point 1, as far as the credential in the agent job is concerned.