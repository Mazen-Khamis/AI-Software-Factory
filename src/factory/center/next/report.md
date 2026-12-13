# Command center at /next

## 1. Read first

- Start in preview. The guided task uses sample data and never signs.
- Review `src/Decision.tsx` and `src/data.ts` before using a live session.
- Compare `future-api.md` and `terminal-free-gap.md` in the command center spec with proposed ADR-0018.
- Review the dependency lock and reproducible build check together.
- The eight views are an initial migration. Keep the existing interface at `/`.

## 2. What runs

Run `factory serve --mock --port 8135` in the development container. Open
`http://127.0.0.1:8135/next?mode=preview#/new` or switch to live for the mock server.
The installed wheel includes the same assets. The existing CSP and per-start
page token apply. The old frontend and workflows are unchanged.

## 3. Decisions

Used the supplied worktree at the accepted ADR-0017 base. Docker denied a bind
mount, so testing used an isolated archive and local Git history inside the
image built from the changed Dockerfile. Node 24.14.0 has separate checked
Linux archives for x64 and arm64. Only x64 was exercised.

Chose json-schema-to-typescript because the resource schemas stand alone.
Generated types are rebuilt before tsc. React and DOM types describe components,
Node types cover test file reads. Native hashes, fetch and EventSource keep
routing and updates small. Playwright exercises navigation, confirmation and
cancellation in Chromium beyond server rendering. No new runtime UI library.
The first dependency audit led to updated Vite, Vitest and transitive pins.

## 4. Limits

Only ask and session decisions have POST handlers in this server. Utterances
and proposal dismissal appear in OpenAPI but have no matching handler or old
frontend call. They are unavailable here. No server API was added. Browser
checks intercepted writes and used mock data. No real session was exercised.

The command dock prepares PowerShell for the current project. Answers still
need a local file. Events refresh activity but cannot prove a particular
terminal command succeeded. Check its output. Preview retains a draft across
navigation. Its run result is illustrative, and its administrative actions
acknowledge a simulated step without rebuilding the project registry or inbox.
Only one project has a sample workflow. Costs and evidence are summaries.
Deep links to individual records, full draft diffs and assistant history remain open.

## 5. Checks

- Container build, environment check, actionlint on both sets of workflows,
  protected files against origin/main, gate script and package checks exited 0.
- npm ci --ignore-scripts, TypeScript and Vite exited 0. Audit found zero vulnerabilities.
  Vite leaves /tokens.css for the shared server route. A clean staged copy
  reproduced dist with no tracked diff or extra unignored files.
- Vitest passed 45 cases. The temporary rebuild and wheel suite passed 4 tests.
- Chromium passed both tests in `node --test browser.mjs` with the mock server
  above and the Playwright Chromium headless shell installed in the container.
  The preview walkthrough made zero POSTs. Separate interception checks covered
  the question header, approval without a body and rejection with a reason.
- `python -m pytest --junitxml=reports/junit.xml` exited 0 in 960.19 seconds.
  1,731 passed, 15 skipped and 42 deselected. The suite started while the
  UI was being polished. Its rebuild check ran on the final assets and passed.
  A standalone repeat on the staged archive also passed.
- Screenshots accompany the bundle in `C:\factory-handover\wp-ui0-next-screens`.
  There are 36 screen and theme combinations plus 80 mock fixture views.
  Live captures use the mock server. Loading captures hold the response open.
- No workflow edit is needed for the byte check. CI already builds the
  devcontainer and runs pytest. Browser checks are separate.

## 6. Size

970 changed lines excluding dist and the lock. The package crosses the review
target because it joins the shell, eight views, guided simulation, contract
proposals, serving and reproduction tests in one installable change.

## 7. Design

A decision queue beside each project's open and merged work gives a first
destination without requiring a graph. Expand a reason to see the record or
command. The task trail labels the current question and next action.
Kept the existing tokens unchanged. Focus uses a translucent mix of --fn,
lines use --rule and --fn, and surfaces use --bar and --ed. Only focus and
hover transitions use motion, for 120 ms when permitted.

## 8. First walkthrough

Choose Start work in preview. Describe a change such as saving a report.
Answer who needs it and what success looks like. The goal stays visible during
review. Ask for a revision if the draft misses the point. Approve the draft
in the simulation, run the task, inspect the sample checks, approve the change
and merge. Each consequential prompt says it is simulated. Leaving the view
keeps a return link. Switching modes discards the simulation. Live mode
asks for identifiers because the server does not supply draft state.

## 9. Deferred ideas

A navigable proof chain, project graph, watchable test output, presentation
controls, command palette and a complete replacement for the existing export.

## 10. Owner decisions

Choose which operations ADR-0018 should authorize and how the trusted local
signer would bind confirmation to a revision. Decide which missing read
resources to prioritize. Each live extension still needs a decision, backend
implementation, authorization and tests. A mode flag cannot enable it.
The owner pushes the branch and opens the review using this report.
