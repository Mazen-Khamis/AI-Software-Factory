# ADR-0014: Which Factory May Sign: the Trust Check of the Checkout and the Installed Package

Status: proposed, 6 Dec 2026. Draft of a coding agent for the human's decision; not accepted and not in force. It decides nothing yet: it describes the check of today, why it fails for a package that is installed without `-e`, and three options with their trade-offs, so that the human can choose before [`factory init`](../spec/factory-init.md) is built. It rests on the proposal [installed-package-trust.md](../spec/installed-package-trust.md) of 5 Dec 2026 and adds to [ADR-0005](ADR-0005-approvals-and-merge.md) (the human key signs approvals) and [ADR-0009](ADR-0009-owner-changes.md) (the core merges an owner change); it changes the wording of neither. Follows the [architecture principles](../principles.md).

## Requirements served

SR-006 (the means of approval is out of reach of every automatic step: the code that holds the key must be code that was reviewed), SR-024 (origin and integrity of a record can be verified: a record names what wrote it), SR-001 (no secret in the repository or a log), FR-148 (an installed package reads and checks records; backlog item B-18); principle 5 of [command-line.md](../spec/command-line.md), which this record would reword; step 1 and step 6 of `factory init`.

## Context

1. **The check of today.** Every subcommand that signs with a key, and the merge, which signs nothing but merges, calls the guard first (`src/factory/cli/guard.py`, `guard.require()`; in `commands.py` the function `_person_present`). The guard loads `tools/owner/common.py` from the checkout the package `factory` lies in (three folders above the module) and asks two questions of that checkout: is it the top folder of a Git repository, on the branch `main`, with no uncommitted change and no file Git does not know; and does this Python environment import the package `factory` from `src/factory` of that folder. Either answer refuses the command with exit 3 and the text "a subcommand with a key runs only from a clean checkout of main". Reading commands (`inbox`, `status`, `overview`, `serve`, `export` and the others of `READING`) do not ask the guard.
2. **Why it exists.** On 28 Nov 2026 a script of the human ran the uncommitted code of a work branch with a key, and a record that `main` could not read reached a records branch (finding of stage A). The guard was built for that: the code that uses a key must be a state that was reviewed and merged. A clean checkout of `main` has an identity, its commit, that anyone can look at with Git.
3. **Why it fails for an installed package.** `python -m pip install .` without `-e` copies the package into `site-packages`. There is no `tools/owner/common.py` three folders above it, and the guard answers `factory_not_a_checkout` before it asks anything: every command with a key, and the merge, is refused. The README of the factory names exactly this install for the first start in mock mode; a person who installed that way and then runs `factory init` (step 6 signs the first commit) or `factory approve` is stopped, with the advice to install the factory from its repository with `-e`. `factory init` is meant to be the one command for a new project, also for a person who installed the factory; the check as it is makes that impossible.
4. **Why it is weak even where it answers.** The guard is made by the code it checks. It finds the mistakes it was built for (the wrong branch, a forgotten change, a second environment) and nothing more: a package that was changed so that it no longer asks is not found, on a checkout or anywhere else. An installed package has no identity the check could use: its version number says nothing about its content (`pip install .` from a work branch installs unreviewed code under the version of the last release), its files can be changed after the install by any program of the user, and where it came from is recorded only in part (`direct_url.json` for an install from a folder or an address, nothing for an install from an index). What an installed package does carry is `RECORD`, the list of its files with a SHA-256 hash for each; from it a digest of the installed code can be computed (installed-package-trust.md, section 3).
5. **What is not in question.** A check on the machine of the human cannot prove to anyone else which code signed. What can be proven is on GitHub, in `approval-gate`, which runs on code the default branch ships (ADR-0008, point 5). An option here is good if it catches the mistakes of point 2 as reliably as the checkout does, and it may be better if it moves part of the check into the gate.

## Alternatives considered

| Option | What the guard does for an installed package | What it costs | What it leaves open |
| --- | --- | --- | --- |
| **A. A released version with a known digest** | A release publishes the wheel, its hash and the digest of its code; the digests of all releases are a list on the default branch of the factory, shipped with the package. The guard computes the digest from the files as they are now, compares each with `RECORD`, and refuses a digest that is not on the list or an install from a folder (`direct_url.json`). An editable install keeps the guard of today. In a second step every signed record names the version and digest that wrote it, and the gate refuses a digest that is not on the list of the default branch. | A release becomes a step with a list to maintain; hashing some hundred files at every command with a key (not measured); the dependencies are verified at install only (`pip install --require-hashes`); a project pinned to an old release must keep working | the check on the machine is still made by the code it checks; only the second step moves anything into the gate |
| **B. A release built and attested on GitHub** | As A, but a workflow builds the wheel from a tag on `main` and attests it (as `verify-trusted` attests its result file today, ADR-0004); the install verifies the attestation and the list of digests is written by the workflow | the costs of A; a workflow that builds what later signs is a new place worth attacking and needs its own row in `rights-and-credentials.md`; verifying needs `gh` and the network or a stored bundle; more than stage A.1 carries beside its five items (risk R-14 of the command center contract) | proves more about where the wheel came from, nothing more about the code that runs on the machine |
| **C. Keys stay with the checkout** | Nothing changes. An installed package reads, shows and exports; every command with a key needs a clone of the factory on a clean `main`. `factory init` from an installed package does its steps without a key and stops before step 6 with the commands to run from a checkout | no cost in security; the cost is in use: the one command for a new project is not one command for a person who installed the factory, and the human of a project needs the Git knowledge the factory was meant to spare them | the check stays as weak as point 4 says |
| D. Accept any installed package whose version is that of a release | The guard reads the version from the package metadata and compares it with the releases | nothing | it undoes what the guard was built for: a wheel built from a work branch carries the version of the last release. Not recommended |

## Decision (proposed)

1. **Option A in two steps, with C as the state until the first step is built.** Until then an installed package signs nothing, and `factory init` from one stops before the signed commit with the commands to run from a checkout; the message of the guard says so instead of "install the factory with `-e`".
2. **First step, with `factory init`:** a release with hashes, the documented install command that names one version and hash, the digest of the installed code, and the guard for an installed package as option A describes. Checkouts and editable installs keep the guard of today. `init` then runs from a released package and from a clean checkout of `main`, and from nothing else.
3. **Second step, after it:** the version and the digest of the factory in every signed record, and the check against the list of the default branch in `approval-gate`. This is the part that moves the check away from the code it checks. It changes the record formats and the shipped gate and needs its own change request.
4. **One rule for both keys.** The recording key and the human key are treated alike: a milder rule for the recording key (a record signed with it gives no approval) is possible, but two rules are harder to explain than one.
5. **Principle 5 of `command-line.md` is reworded** when this record is accepted: "none of them runs unless the package `factory` is a release of the factory with a known digest, or is loaded from a checkout that is a clean `main`". Test CL-06 gains an installed package that is not a release.

## Reasons

- A keeps what the guard was built for (point 2) and removes the obstacle to `factory init` (point 3) in one step; its second step is the only option here that puts part of the check where the human does not have to trust his own machine (point 5).
- B can replace the hand-kept list of A later without changing the guard; deciding it now would load stage A.1 with a build workflow it does not need yet.
- C is right as the state in between because it costs nothing and because the mistake of 28 Nov 2026 must not become possible again while A is built.
- D is listed so that it is not chosen by accident when the version check looks like the easy fix.

## Remaining risks

- The guard of A on the machine is still made by the code it checks; a changed package can report a released digest. Only the second step lets the gate notice, and the gate learns nothing about a record that was never pushed.
- The dependencies of the factory are verified at install only; a changed dependency in `site-packages` is not seen. Today only `rich` is pinned to one version.
- Whether the digest of one wheel is the same on Windows and Linux (line endings, compiled files Python adds, the launcher in `Scripts`) is not tried; whether `pip install --require-hashes` works for the factory and its three dependencies without an index of the project's own is not tried; the time of the check is not measured. These are the three things to confirm before the first step is built (installed-package-trust.md, section 6).

## Open for the human

1. A, B or C; or A with a different state in between.
2. Where the list of digests lies and who adds a row: proposed, a file beside the reports of the releases under `docs/releases/`, added by the human with the release.
3. Whether the dependencies are pinned with hashes for a checkout too.
4. Whether `factory init` from an installed package, in the state C, should do its unsigned steps at all or refuse at once.

## Accepted by

Open
