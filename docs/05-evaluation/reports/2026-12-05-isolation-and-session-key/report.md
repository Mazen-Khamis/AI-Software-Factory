# A Windows User for the Agent, the Draft of RC-005, Keys and an Installed Package: Report

5 Dec 2026, written by the coding agent (Claude Code). Branch `wp/a1-isolation-docs`, made from `origin/main` at `6f19579`. Not pushed. Documents only, no code. The human was not there to answer; every decision is in the section "Decisions".

## What the human should read first

1. **The task said "after the assistant", "the same branch" and "add the three documents to the report". No branch and no report of an assistant is in the agent's clone, and the part of the task that describes the assistant did not reach this session.** Nothing of an assistant was built. The three documents are on a branch of their own, and this is their report.
2. **The folder outside the home folder, in which the human's clone and the Python environments lie, can be changed by every signed-in user of the machine.** Read from its rights on 5 Dec 2026. A second Windows user would reach the human's clone through it. The guide closes it in its step 2, which is worth doing first and on its own.
3. **No step of the guide was run.** Creating a user changes the machine of the human. Section 12 of the guide lists every statement that is not verified; the one that decides most is whose rights Docker uses for a mounted folder (step 7).
4. **The draft of RC-005 recommends something the research and RC-003 do not name: a session key of its own, with a grant signed by the human key, instead of the human key in a key agent.** Reason: an agent that holds the human key signs anything, so "this always needs the passphrase" could not be checked by anyone; and the Windows agent has no reliable end of a session. With a session key ADR-0005 keeps its wording. It is a proposal (decision O-1 of the draft).
5. **The draft of RC-005 is written before its two preconditions are met** (the separate user; experiment 1 of the research). It says so in its status and proposes not to decide it before both (O-2). The first line of RC-003 Draft 5 still says "proposed, not approved" above an approval cell that is filled; that is a text of the human and not changed.

## What was written

One commit per document, and one for this report with the row of the log and three rows of two lists.

| Document | Content |
| --- | --- |
| [agent-windows-user.md](../../../04-engineering-process/agent-windows-user.md) | DOC-1. Twelve sections: what was found on the machine; close the human's folders; create the user; first sign-in and tools; the agent's clone and how a branch reaches the human; the sign-in to Claude Code; Docker; the key agent of Windows; the key of the assistant; what the separation does not give; undo; verified and not verified. Each step with command or click path, check and undo |
| [RC-005-session-key-draft.md](../../../02-requirements/change-requests/RC-005-session-key-draft.md) | DOC-2. The change on one page; the threat model as a table of who can use an unlocked key; the findings on OpenSSH for Windows; three ways to build the session; what a policy may allow and what the gate refuses whatever the policy says; the end of a session; what the command center may do; eleven open decisions; an empty approval cell |
| [installed-package-trust.md](../../../03-architecture/spec/installed-package-trust.md) | DOC-3. What the guard checks today and why; three options (a released version with a known digest; a release attested on GitHub; keys stay with the checkout); recommendation: the first, in two steps, the third until then |

To read them: open the three files; nothing is to be run.

## Decisions

- **A branch and a report of their own** (point 1 above). Name of the branch: `wp/a1-isolation-docs`.
- **Read on the machine, changed nothing.** With `Get-LocalUser`, `Get-LocalGroup`, `Get-Service`, `icacls` without options, `whoami /groups` and the versions of the tools. No file of the human was opened; of the sign-in file of Claude Code only its existence was asked. No `FACTORY_*` variable was read.
- **The guide names groups by their identifier**, because the machine has a German Windows and the names of the groups differ with the language.
- **A branch reaches the human as a bundle in a handover folder**, not by a fetch from the agent's clone: a bundle is data, while a fetch from a clone of another user makes the human's Git read that clone's configuration. This replaces the fetch between the two clones used so far, once the user exists.
- **The agent's user gets no sign-in to GitHub at all**, which is stricter than "a Git identity without push rights" (RC-003 Draft 3, section 8): the repository is public and can be fetched without one.
- **RC-005: variant B recommended** (point 4 above). Variant A is what the task and the research describe; it is kept in the draft as an option with its consequence for ADR-0005.
- **RC-005 writes no requirement rows and no row for `changes.md`.** Which rows change depends on O-1; the draft lists the places that are touched.
- **The file names**: `RC-005-session-key-draft.md` beside the drafts of RC-003; `installed-package-trust.md` beside `factory-init.md`.
- **No personal name and no name of the machine** is in the documents; the Windows user of the human is `<owner>`.

## Uncertain or not done

- Everything in section 12 of the guide.
- `FACTORY_ASSISTANT_API_KEY` is named in the task and in no file of `main`. The guide treats it as the key the assistant would use and says only where it must not be.
- The threat model rests on the research, which is not reviewed, and on assumptions it marks: that a key agent serves every program of the user in every namespace, and that the Windows agent keeps the keys of two users apart.
- Variant B of RC-005 was not examined for how the gate reads the time, how a grant is stored among the records, or what it costs to build. The draft is one page on purpose.
- The proposal for installed packages measured nothing. That an installed package carries a hash per file, and which installs leave a `direct_url.json`, was seen in the agent's own environment; the digest across Windows and Linux was not tried.
- `rights-and-credentials.md` was not changed. It gets a row for the agent's user and for a session only when those exist.
- No approval record, no entry in `approvals.md`, `verification.md` or `changes.md`, and no decision record was made or changed.

## Checks

In a container of the agent's own, built from `.devcontainer/Dockerfile`; nothing ran in the container of the human and nothing on GitHub. Run once, on the working tree with the three committed documents and this report with its rows not yet committed; the checks were not repeated per commit, because the commits differ only in which Markdown file they add.

| Check | Result |
| --- | --- |
| Whole unit suite | 1380 passed, 15 skipped, 42 deselected, in 10 min 34 s; the same counts as on `main` |
| `actionlint` on the workflows | exit 0 |
| `tools/make_gate_script.py --check` | ok, exit 0 |
| `tools/check_packages.py` | ok, exit 0 |
| `tools/check_protected_files.py origin/main HEAD` | no finding, exit 0 |
| `tests/unit/test_references.py` (every relative link of the Markdown files resolves) | 8 passed, also run alone on Windows |
| The four new files and the two changed lists | ASCII only, no control character, line ends LF |

## Diff size

Against `origin/main`: the three documents are 392 added lines (201, 117 and 74); this report, the row of the log and three rows in `docs/README.md` and the list of the reports come on top. No line of code and no test. A guide with a check and an undo per step does not get shorter than this.
