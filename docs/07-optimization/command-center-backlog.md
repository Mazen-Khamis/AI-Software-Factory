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
| B-12 | The tab `Ask` of the inspector is disabled | it comes with the assistant (contract.md, section 9), which is not built |
