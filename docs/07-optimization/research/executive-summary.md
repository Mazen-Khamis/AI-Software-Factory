# Technology Scouting for Stage A.1: Executive Summary

Status: **research, not reviewed; proposals for the optimization backlog.** 3 Dec 2026, from public pages read on that date; nothing was cloned, installed or run. Markers: **verified** = read on the primary page; **assumption** = inference. Sources of every statement: [B-ranking.md](B-ranking.md), [A-landscape.md](A-landscape.md), [sources/](sources/).

## The five findings

**1. The form of access decides what may be built; the speaking assistant needs an API key.**
Claude Code headless in a job of GitHub Actions with a subscription token is a documented path (verified, https://code.claude.com/docs/en/github-actions). For a self-written program the provider's page names an API key; the subscription login is meant for ordinary use of its own applications (verified, https://code.claude.com/docs/en/legal-and-compliance). Whether a single-user assistant counts as ordinary use is written nowhere. Unattended runs are not forbidden on any page read; the limits assume ordinary, individual usage, which is not defined.
*For A.1:* keep the path in CI; plan the assistant with an API key in a workspace with a spending limit, which changes ADR-0007. Two risks for today's path: an API key in a job outranks the token, and `--bare`, which reads no subscription login, is announced as the future default of `claude -p` (verified, https://code.claude.com/docs/en/headless).

**2. "Unlocked once per session" has a documented mechanism, a reported gap on Windows and an open security question.**
OpenSSH documents `ssh-add -t <lifetime>`, then `ssh-keygen -Y sign` through the agent (verified, https://man.openbsd.org/ssh-add). On native Windows an issue reports that the agent refuses the lifetime option (verified that it says so, not tested; https://github.com/PowerShell/Win32-OpenSSH/issues/2438). While a key is in an agent, every process of the same user can ask for signatures (assumption).
*For A.1:* run experiment 1 before the change request for approval by signed policy is written, and separate the development agent from the human's operating-system user first (decision D-5 of the draft of RC-003).

**3. A command center can start from what the core delivers; the new part is small and must stay read-only.**
Five reading commands already return JSON with schemas under one envelope. A local server adds projection and an event stream, and nothing that signs. FastAPI with built-in Server-Sent Events and Cytoscape.js are mature and permissively licensed (verified, see ranking). Graphify writes a `graph.json` in node-link form but is before version 1.0, released about ten times in two weeks and has no published schema (verified, https://docs.graphify.com/concepts/outputs.md).
*For A.1:* write the contract first ([D-contract-needs.md](D-contract-needs.md)); read Graphify through an own adapter, with a pinned version and `--code-only`, which calls no model.

**4. Voice is feasible in the time box only in its smallest form, and it never carries an approval.**
The provider's API takes no audio (verified for the part of the reference read). The smallest stack: push-to-talk in the browser, a local recogniser (faster-whisper, MIT), the browser's speech output, and a model with a closed tool set of which no tool approves. The states provisional, corrected, abandoned and committed map onto a published model of incremental dialogue with add, revoke and commit (verified, https://aclanthology.org/E09-1081/).
*For A.1:* a text field with the same tools first, voice as a second input. Even with local audio the transcript and the data in the prompt go to the model provider (assumption), so what enters a prompt needs a rule.

**5. Central agent definitions and memory in the repository are supported by the tools; isolation between agents is not.**
Claude Code takes agent definitions per run from a file or from a plugin pinned to a commit (verified, https://code.claude.com/docs/en/sub-agents). Memory databases outside the repository are not reviewable and are empty in a fresh job; the provider documents its own auto memory as local to one machine (verified, https://code.claude.com/docs/en/memory). The provider's sandbox covers shell commands only and does not work on native Windows (verified, https://code.claude.com/docs/en/sandboxing).
*For A.1:* one curated lessons file per project, changed by pull request; definitions handed over per run with their hash in the record; one job per role when roles come, with a planted canary to test the barrier.

## One conflict to settle first

The scope given for this scouting (command center, speaking assistant, approval by signed policy, public view) is wider than Draft 3 of RC-003 on `main`, which keeps the graphical command center in stage C, defers the unlocked key and excludes approval without a human decision. The proposals assume the planned Draft 5 and RC-005; until those are approved, everything here is a proposal.
