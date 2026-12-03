---
name: "readable-code"
description: "Use when writing or changing code in the factory repository (Python core, local server, command center frontend): keeps code short, readable and testable."
---

# Readable code

Goal: a reviewer understands each change in one read. Less code is better code, as long as it stays clear.

## Write only what the task needs
- Build the smallest thing that meets the requirement. No speculative options, hooks, plugin systems, base classes or config switches "for later".
- No abstraction before the third real use. Two similar blocks are fine; a wrong abstraction is not.
- Prefer the standard library. A new dependency needs a reason in the PR description (what it saves, licence, maintenance).
- Delete dead code, unused parameters and commented-out code. Git keeps history.

## Size
- Functions: aim for under 30 lines, one job, at most 4 parameters. Longer means split or rethink.
- Files: aim for under 300 lines. A module has one clear purpose its name says.
- Nesting: at most 3 levels. Use early returns instead of else-chains.

## Names
- Names say what a thing is or does, in full words: `pending_approvals`, not `pa` or `data2`.
- Functions are verbs (`load_overview`), booleans read as questions (`is_signed`, `has_budget`).
- One name per concept across core, server and frontend: use the terms of the contract and the record formats.

## Structure
- Pure functions for logic, thin edges for I/O (files, git, HTTP, subprocess). Logic is tested without the edges.
- Data in, data out: pass plain dataclasses or dicts that match the schemas, not objects with hidden state.
- The server only reads and projects what the core delivers. It never computes a verdict, never signs, never writes a record.

## Comments and docs
- Code says what; a comment says why, only where the why is not obvious (a constraint, a requirement ID, a workaround with its link).
- One-line docstring for public functions. No docstrings that repeat the signature.

## Errors
- Fail loudly at the boundary with a message a human can act on. Never swallow exceptions; never `except Exception: pass`.
- Map errors to the contract's error model at the server edge only.

## Tests
- Every behaviour change has a test that names its requirement (see the development workflow).
- Test behaviour, not implementation. One clear assertion focus per test; use the fixtures under `docs/03-architecture/spec/command-center/fixtures/`.
- Tests are code too: short, named for what they prove.

## Frontend (command center)
- Plain HTML, CSS and JavaScript modules, no build step unless an accepted ADR says otherwise.
- One module per screen, one small shared module for fetch and the event stream. No framework-shaped layers of your own.
- Render from data only; never put logic that decides into the UI. Text and colour together, never colour alone.

## Before every commit: the delete pass
1. Read the diff top to bottom as a reviewer.
2. Remove anything the task did not need: options, helpers used once, logging noise, duplicate checks.
3. Rename anything you had to think about twice.
4. Run the tests and the existing checks. Report the diff size in the PR; if it is over about 400 changed lines, say why or split the work package.