# Report: The Pages of the Two Managers (FR-197, FR-198, FR-199, FR-204, SR-059, SR-060)

Package 7 of the SYNAPT run, 30 Dec 2026, branch `wp/syn-page-managers`, started from `wp/syn-page-shell` at df3febe.

## 1. Read first

1. You can now ask both managers in the browser. The General Manager has its own screen. The Operations Manager is on the overview of its project.
2. A question is sent at once, without a dialog. It costs money and sends data to the provider. The page says this below the questions.
3. No real model was called. Everything was tried with the mock and with fixtures.
4. A prepared action only opens the ordinary dialog. You cannot change its text there: you confirm it as it is, or you dismiss it and ask again.
5. The dialog said "acts with the recording key" for actions that use no such key. This was wrong for the new actions, so the dialog now reads the key from the action catalog.

## 2. How to look at it

`factory serve --mock`, then "Ask General Manager" in the top bar. The four suggested questions have answers in the mock. The Operations Manager is in the project `trusscalc`. The project `beamcheck` shows the refusal.

The mock keeps no conversation. It shows the last answer below the two of the fixture, and only until the next question.

## 3. What was built

**The conversation.** One component for both managers. An answer is text: its line breaks stay, nothing in it becomes a button or HTML. Below it are the sources the core found, as links to screens of this page, and the tokens and cost of the answer.

![General Manager](screenshots/general-manager-dark.png)

**While a manager answers**, the page shows the time that has passed and nothing else. You can go to another screen and come back. A second question is not sent; it stays in the field.

**Prepared actions** stand beside the conversation: class, project, subject, every input in full, the reason marked as the words of a model, and when it expires. Only an open one has a button.

![Every state of a prepared action](screenshots/general-manager-prepared-dark.png)

![The ordinary dialog, opened from a prepared intent](screenshots/prepared-dialog-dark.png)

**The meter** is below each conversation: this conversation, and the day in UTC. A cost that is not known is "not known", never zero. Answers without an estimate are counted.

**When a manager does not answer**, the page says why: [no key](screenshots/general-manager-no-key-dark.png), [a project that is not open](screenshots/operations-manager-refused-dark.png), [a failed answer](screenshots/general-manager-failed-dark.png).

More pictures: [General Manager in light](screenshots/general-manager-light.png), the project overview [in dark](screenshots/projects-trusscalc-dark.png) and [in light](screenshots/projects-trusscalc-light.png).

## 4. Decisions

- The Operations Manager has the full width of the project overview, below the next step. In the narrow column of before, the table of the meter was too wide and a large hole stood beside it.
- "New conversation" and "Dismiss" use the ordinary dialog. So the page asks once before it deletes.
- The page opens only the six actions of FR-199. If an answer held an approval, its button would be disabled.
- "Open" for a new project leads to the form of the new project. There you read the values and confirm.
- Links stand in a row below the answer, not inside the text. The same identifier can exist in two projects, and only the row says for certain which one the core found.
- A record has no screen of its own. A blocker, an approval or a rejection leads to the decisions, evidence to the evidence, any other record to the activity.
- When a prepared action expires, the page reads the conversation again by itself.
- `tools/make_page_actions.py` now also writes who signs an action into `actions.ts`.

## 5. Uncertain or missing

- How long real answers take, and how they read, is not known.
- After a reload of the browser the page does not know that a question is still being answered. It finds out when you ask again: then the server names the running job and the page follows it. A field of the resource `conversation` that names the running job would be better.
- A requirement as a source leads to the traceability of its project, not to the one requirement.

## 6. Checks

| Check | Result |
| --- | --- |
| `tsc` | no error |
| Page tests (vitest) | 569 passed (550 before) |
| Browser tests (Playwright) | 60 passed (57 before) |
| Related Python tests, `dist/` byte for byte included | 590 passed |
| `test_actions.py`, `test_manager_routes.py` | 248 passed |
| `make_page_actions.py --check`, `make_gate_script.py --check`, `check_packages.py` | ok |
| `check_protected_files.py origin/main HEAD` | no finding |

The whole Python suite was not run; the coordinator runs it.

## 7. Size

Without `dist/` and documents: about 620 lines added and 65 removed. 230 are the new page code, 315 are tests, the rest are small changes and the generated list of actions. This is over 400: the conversation is of no use without its states, and each state has its test.
