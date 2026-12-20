# Commands with a Key from an Installed Package

Status: **proposal, not normative, not reviewed.** Its decision record is [ADR-0014](../adr/ADR-0014-installed-package-trust.md), proposed on 6 Dec 2026. Draft 1, 5 Dec 2026, written by a coding agent from a task of the human. No code exists for it. It does not change [command-line.md](command-line.md), principle 5, which holds until the human decides. It is needed before [`factory init`](factory-init.md) is built: step 1 of `init` asks for a factory checkout that is clean on `main`, and step 6 uses the human key.

## 1. Today

Every subcommand that uses a key calls the guard first (`src/factory/application/guard.py`; in `src/factory/application/keys.py` the function `_with_key`, and the merge, which takes no key). The guard loads `tools/owner/common.py` from the checkout the package lies in and asks two questions:

1. Is that folder the top of a Git repository, on the branch `main`, with no uncommitted change and no file Git does not know?
2. Does this Python environment take the package `factory` from that folder?

A package installed without `-e` has no `tools/owner/common.py` beside it. The guard answers `factory_not_a_checkout` and the command ends with exit 3. Reading commands do not call the guard: since backlog item B-18 an installed package reads and checks the records of a project, and `factory serve` runs from it.

## 2. Why

On 28 Nov 2026 a script of the human ran the uncommitted code of a work branch with a key, and a record that `main` could not read reached a records branch. The guard was built for that: **the code that uses a key must be a state that was reviewed and merged.** A clean checkout of `main` has such an identity, a commit, and everyone can look at it with Git.

An installed package has no identity of that kind:

- Its version number says nothing about its content. `pip install .` from a work branch installs unreviewed code under the version of the last release, which is the finding of 28 Nov 2026 again, without the trace a checkout leaves.
- Its files can be changed after the install by any program of the user.
- Where it came from is recorded only in part: an install from a folder or an address leaves a file `direct_url.json`; an install from an index leaves none. (seen in the agent's own environment on 5 Dec 2026)

**What the guard is and is not.** It protects against a mistake: the wrong branch, a forgotten change, a second environment. It does not protect against a program that changes the factory on purpose, because the check is made by the code it checks (`guard.py` says so). No option below changes that; a check on the machine of the user cannot. An option is good if it catches the mistakes as reliably as today and leaves a trace that can be checked somewhere else.

## 3. Options

What every option can build on: an installed package carries a list of its files with a SHA-256 hash for each (the file `RECORD`; seen for the packages of the agent's environment). From it a **digest of the installed code** can be computed: one hash over the sorted paths and hashes of the files of the package `factory`.

### A. A released version with a known digest

- A release publishes the wheel, its SHA-256 hash, and the digest of its code. The digests of all releases are a list on the default branch of the factory, changed only by pull request.
- Install: the documented command names one exact version and hash (`pip install --require-hashes -r <file of the release>`), which also pins the three dependencies.
- Guard, for an installed package: compute the digest from the files as they are now, not from `RECORD` alone; compare each file with `RECORD`; refuse if the digest is not on the list shipped with the package, or if `direct_url.json` names a folder. An editable install is treated as a checkout, with the guard of today.
- Trace: every signed record names the version and the digest of the factory that wrote it. `approval-gate`, which runs on GitHub and not on the machine of the user, refuses a record whose digest is not on the list of the default branch.

Risks: the check on the machine is still made by the code it checks; a changed package can report a released digest. The gate then learns nothing. The dependencies are verified at install only. Hashing the files costs time at every command with a key (not measured; some hundred small files). A release becomes a step with a list to maintain, and a project pinned to an old release must be able to keep signing: the list only grows. The record formats and the gate script change, so the shipped files get a new version (ADR-0008).

### B. A release built and attested on GitHub

As A, but the wheel is built by a workflow from a tag on `main` and gets an artifact attestation, as the result file of `verify-trusted` does today (ADR-0004). The install verifies the attestation (`gh attestation verify`), and the list of digests is written by the workflow, not by hand.

Risks: those of A. In addition a workflow that builds what later signs is a new place worth attacking and needs its own row in `rights-and-credentials.md`; verifying needs `gh` and the network, or a stored bundle; and it is more than stage A.1 can carry beside its five items (risk R-14 of the command center contract). It proves more than A about where the wheel came from, and nothing more about the files on the machine afterwards.

### C. Keys stay with the checkout

Nothing is trusted. An installed package reads, shows and exports; every command with a key needs a clone, as today. `factory init` from an installed package does its steps without a key and stops before step 6 with the commands to run from a checkout.

Risks: none for security. The cost is in the use: the one command for a new project is not one command for a person who installed the factory, and the human of a project needs Git knowledge that the factory was meant to spare them. The check of today also stays as weak as it is.

## 4. Recommendation

**A, in two steps, with C as the state until the first step is built.**

1. With `factory init`: the release with hashes, the install command, the digest, and the guard for an installed package. Editable installs and checkouts keep the guard of today. `init` then runs from a released package and from a clean checkout, and from nothing else.
2. After it: the digest in the signed records and the check in the gate. This is the part that moves the check away from the code it checks, for the mistakes the guard is meant for; it changes record formats and shipped files and needs its own change request.

B can replace the hand-kept list of step 1 later without changing the guard.

Not recommended: accepting any installed package whose version is that of a release. It would undo what the guard was built for.

## 5. Open for the human

1. A, B or C.
2. Whether the recording key and the human key are treated alike. A milder rule for the recording key is possible (a record signed with it gives no approval), but two rules are harder to explain than one; this draft proposes one rule.
3. Where the list of digests lies and who adds a row: proposed, a file beside the reports of the releases under `docs/releases/`, added by the human with the release.
4. Whether the dependencies are pinned with hashes for a checkout too. Today only `rich` is pinned to one version.
5. Which requirement carries this. Principle 5 of the command line names a checkout; it would be reworded, and test CL-06 extended by an installed package that is not a release.

## 6. To confirm before building

- That the digest of an installed package is the same on Windows and Linux for one wheel (line endings, compiled files that Python adds, the launcher in `Scripts`). Not tried.
- That `pip install --require-hashes` with a file that names the wheel of the factory and its three dependencies works without an index of the project's own. Not tried.
- The time of the check on the machine of the human. Not measured.
