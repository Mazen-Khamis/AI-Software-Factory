# Report: The Agent Registry, the Settings and the Memory Drawing (FR-203, FR-204, FR-161, FR-201)

Package 10 of the SYNAPT run, 30 Dec 2026, branch `wp/syn-page-registry`, started from the head of `wp/syn-page-shell`, df3febe.

## 1. Read first

1. **"Propose a change" does not work yet. This half of FR-203 stays open.** The core has no operation that opens a draft change of the factory. The button is there, cannot be pressed, and says why with the words of the core. Below it are the steps to type yourself, each with a command to copy.
2. **What it would need:** one operation of the action catalog, for example `agent-change-prepare`. Input: the agent, the file and the new text. It makes a branch of the factory's repository from the newest `main`, commits only that file, pushes it and opens a draft pull request. It merges nothing. You must decide with which GitHub login it pushes, and whether it needs a session.
3. Nothing of D7 (portfolio, costs, repositories, settings of the human teammate) is on `wp/c2-v4`. Nothing could be reused, so the settings are written here.
4. The settings change nothing. There is no switch and no field, only "Check again".
5. The memory is drawn in a new way: as rows below each project, no longer as a cloud. Please look at the picture.

## 2. How to look at it

`factory serve --mock`, then open the address it prints and add `#/registry`, `#/registry/agents/reviewer` or `#/settings`. With `#/settings?case=partial` and `#/settings?case=checking` you see the settings with problems and during the first check.

## 3. What was built

**Agent Registry.** All agents by stage. "Built" and "PLANNED" stand in a column of their own. With "Show planned" off, only the built ones are listed.

![The list](screenshots/registry-dark.png)

**One page per agent**, with its own address (`#/registry/agents/<key>`), which survives a reload and "back". It shows what the agent is for, when it works, what it reads, writes and never sees, its model and the setting that names it, provider, tools, skills, the use per model, and where its description lies. What is null is "not known", never zero.

![The Reviewer](screenshots/registry-agents-reviewer-dark.png)

![An agent that is not built](screenshots/agent-planned-dark.png)

**Settings.** The connections by part. The part with a problem stands first, and in each part the problem stands first. Each connection has its state as a word, a shape and a colour, what was found, and the step that fixes it. "Not visible" is explained at the top: neither missing nor OK.

![With problems](screenshots/settings-partial-dark.png)

![The first check runs](screenshots/settings-checking-dark.png)

**Memory.** The words stand to the right of a node. The lines run only between the rows, so no line crosses words; a test checks this for the example and for 200 records. The words of the example have about 12 px in a window of 1440 px. The drawing is the same at every load.

![The memory in the overview](screenshots/overview-light.png)

More pictures: [a chosen node](screenshots/memory-chosen-dark.png), [the memory of a project](screenshots/projects-trusscalc-dark.png), [1366x768](screenshots/window-1366-dark.png), [the Reviewer in light](screenshots/registry-agents-reviewer-light.png), [Settings in light](screenshots/settings-light.png).

## 4. Decisions

- The older screen "Agents" keeps its address `#/agents`. It shows which tool ran in which project, which is not in the registry. The two screens link to each other.
- "Check again" sends one GET (`?refresh=1`) and reads the answer again. If the server starts no new check, because the last one is less than 15 seconds old, the page says so.
- The number 15 stands in the page as text. The answer of the core does not carry it.
- The page does not add up the use of several models, because the core gives no such sum.
- **A new record can move other nodes of the memory now.** Before, the nodes of one project kept their places. Rows that fill the canvas cannot promise that.

## 5. Uncertain or missing

- "Propose a change", see section 1.
- With several hundred records the whole memory fits the canvas, but its words are too small and are left out until you zoom in. The list holds everything. 602 nodes were on the screen 0.4 s after opening the page, measured once with made-up records.
- With the example, the drawing uses the full width and about half of the height.
- In the mock, `?case=partial` and `?case=checking` go to every resource. Those that have no such case answer with an error, so the side bar says "Unavailable" there. This is the mock only.
- Nothing was tried with a real `factory doctor`.

## 6. Checks

| Check | Result |
| --- | --- |
| `tsc` | no error |
| Page tests (vitest) | 584 passed (550 before) |
| Browser tests (Playwright) | 60 passed (57 before) |
| Related Python tests, `dist/` byte for byte included | 590 passed |
| `test_actions.py`, `test_next.py` | 244 passed |
| `make_page_actions.py --check`, `make_gate_script.py --check`, `check_packages.py` | ok |
| `check_protected_files.py origin/main HEAD` | no finding |

One run of the page tests before the last had 2 failures, both at the limit of 5 seconds. One was the new test with 200 records, which was too slow and is faster now. The other, an older test in `findings.test.tsx` (#176), was not changed and passed in the last run; the machine was busy.

The whole Python suite was not run; the coordinator runs it.

## 7. Size

Without `dist/` and documents: about 255 lines added in changed files, and a new test file of 179 lines.
