# Command center: deferred work

What was left out of the workspace of the command center on purpose (RC-007, 4 Dec 2026), so that function came before appearance. Each entry is a proposal, not a decision; none is built. The current look (the tokens of the skill `command-center-ui`) stays until one of them is decided.

The workspace keeps data access (`data.js`), application state (`state.js`), components (`shared.js`, `inspector.js`, `palette.js`, `bottom.js`), drawings (`viz/`) and styling (`tokens.css`, `app.css`) in separate modules. An entry below should change components, drawings and styling only; if it needs a change in the core or in the contract, it says so.

| No. | Deferred | What it would be | What it needs first |
| --- | --- | --- | --- |
| B-1 | Advanced animation and motion | movement that shows a change of state on the canvas and the timeline, beyond the one fade of a loading line | a rule for motion that keeps `prefers-reduced-motion` and stays under 200 ms; the kinds of event of the contract instead of the one event `stream.reset`, so that the page knows what changed |
| B-2 | Custom agent identities and illustrations | a name, a sign or a picture for each agent | a decision that an agent may be shown as more than the name and version its run record holds; today an invented identity would break "nothing is invented" |
| B-3 | 3D | a spatial view of the code graph or of the workflows | a question a flat drawing cannot answer; none is known |
| B-4 | Complex visual effects | glow, blur, gradients, particles | nothing technical; a design decision, and a check of contrast in both themes |
| B-5 | Branding | a logo, a name, a colour of its own | a decision on the name and the public appearance of the project |
| B-6 | Experimental interface concepts | other ways to move through the work than navigation, canvas and inspector | the usability check of FR-169 repeated with a person, as the measure a concept has to beat |
| B-7 | Figma, Rive, Spline or similar tools | drawn or animated assets made outside the repository | a decision on tools whose files are not text, on their licences, and on how an asset is reviewed |
| B-8 | A premium visual redesign | a new look for the whole workspace | B-4 and B-5; the screenshots of `docs/05-evaluation/reports/2026-12-04-workspace/screenshots/` as the state to compare with |

Smaller points seen while building, also not built:

| No. | Point | Why it was left |
| --- | --- | --- |
| B-9 | The canvas scales to the width of its panel; at 1366 pixels its smallest text is drawn at about 9 pixels | zoom and a collapsible navigation exist; a layout with wrapped stages would be a redesign of the canvas |
| B-10 | The stream of events says only "fetch again" | the finer kinds of event of the contract are not built in the core (core-mapping.md, M-12) |
| B-11 | "Since your last visit" compares with the time this browser opened the center, kept in the browser | a last visit per person would need an account or a file of the server, which a read-only local server does not have |
| B-12 | The tab `Ask` of the inspector is disabled | it comes with the assistant (contract.md, section 9), which is not built. Built on the branch `wp/assistant` on 5 Dec 2026 (RC-009, proposed; report `2026-12-05-assistant`) |

Ideas of the week of 4 Dec 2026, set aside while the workspace and the onboarding were built. None is built, and each needs a requirement before it is.

| No. | Idea | What it would be | What it needs first |
| --- | --- | --- | --- |
| B-13 | Requirement drafts from the command center | writing the draft of a requirement, a task or a test in the browser, to be saved as a file the human then reviews and approves on the command line | a decision that the command center may write a draft at all: today it only reads (FR-164, FR-167), and the read-only boundary is tested. A draft is not a record, but it is a write; the contract names proposals (section 9) and nothing builds them |
| B-14 | The assistant as input | asking in words ("why is this task blocked?") and getting an answer built from the records, in the tab `Ask` of the inspector (B-12) | the assistant of the contract (section 9), a rule for what leaves the machine (CR-006, the confidentiality of the project), and a way to show which records an answer rests on. Built on the branch `wp/assistant` on 5 Dec 2026 (RC-009, proposed; report `2026-12-05-assistant`) |
| B-15 | A new project by one click | setting up a project repository from the command center | `factory init`, which is a proposal ([factory-init.md](../03-architecture/spec/factory-init.md)); it needs rights on GitHub that the read-only server must never hold, so the click can at most show the command |
| B-16 | A second human in the governance | a second person who approves, or a view of what waits per person | the draft decision record [ADR-0011](../03-architecture/adr/ADR-0011-second-human-contributor.md), which proposes a second contributor without a second approver; a second approver needs a change of SR-005 and of the principles, a key per person, and identities in the command center (B-11) |
| B-17 | The head that cannot be stored after a record was written | a clear answer when a record is written and its head then cannot be stored: today the command ends as an unexpected error, although the record is written and valid | a decision what the command should answer and do next; found with the fix of the stored head on Windows ([report](../05-evaluation/reports/2026-12-04-head-store-windows/report.md)). Related: the warning of a reading command is written on the command line only and is not shown in the command center |
| B-18 | The relocations proposed with the onboarding | the data of the contract (fixtures, schemas, `openapi.json`) beside the code; the schemas of the records inside the package; one folder for backlogs | the list "Proposed, not done" of the [move manifest](../05-evaluation/reports/2026-12-04-onboarding/move-manifest.md). The defect behind the second point is repaired without a move (5 Dec 2026): `schemas/` stays where it is, the schemas of the records are shipped with the package as `factory.schemas` and found there, and a package installed without `-e` checks the signed records of a project (`tests/unit/test_packaging.py`). Still open: the relocations themselves, and a subcommand that uses a key, which runs only from a checkout by design (`src/factory/cli/guard.py`) |
