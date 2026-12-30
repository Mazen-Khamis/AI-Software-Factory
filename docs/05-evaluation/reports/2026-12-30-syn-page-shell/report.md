# Report: The Shell and the Overview of SYNAPT (FR-160, FR-161, FR-201)

Package 6 of the SYNAPT run, 30 Dec 2026, branch `wp/syn-page-shell`, started from `wp/c2-v4-syn` at 6c5a2cd.

## 1. Read first

1. **Factory Core is planned (your decision of 30 Dec 2026).** The core still refuses the clone the factory runs from (`factory_itself`). The page shows "Factory Core" among the projects as `Planned`: "needs an owner decision to develop the factory with itself". It goes with the switch "Show planned" and is never in the public view.
2. **"+ New project" creates nothing.** It opens a form and the usual dialog. The core answers with the command for the terminal, as the report of `wp/syn-project-create` explains.
3. Five screens are simple on purpose: General Manager, Operations Manager, Network, Agent Registry and Settings show real data in plain lists. Packages 7 to 10 finish them.
4. **The assistant is now the help of each screen (your decision of 30 Dec 2026).** The top bar keeps only "Ask General Manager". A small "?" beside the title opens the help.
5. One file of the server changed: `port.py` knows a running factory server by the title of its page, and the title is new.

## 2. How to look at it

`factory serve --mock`, then the address it prints.

## 3. What was built

**Shell.** The text mark SYNAPT and the page title "SYNAPT · Command center". The workspace has Overview, General Manager, Live Operations, Inbox, Agent Registry and Settings. A project has Overview, Engineering, Operations and Decisions. Project Settings is still planned and is now in the strip of the project's Overview. Old addresses still work.

**Workspace overview.** Projects, decisions due, blockers, requirements, cost of today and of the month; the next step; each project as a folder with its state; the memory.

![Overview](screenshots/overview-dark.png)

**Memory.** A project stands in the middle of what belongs to it. The shape says the kind. The places follow from the records, so the picture is the same at every load. You move with the mouse or with the buttons. A chosen node shows its words, source, date and a link beside the drawing. A list holds the same. The project overview shows the memory of that project only.

![A chosen node, with the list](screenshots/memory-chosen-light.png)

**Help.** The "?" opens a panel beside the screen. It says what the screen shows, where that comes from and what you can do there. This text needs no key. Below it is the question field of the assistant. The panel follows the screen when you navigate. Escape closes it and gives the focus back.

![The help of the overview](screenshots/help-1366-dark.png)

**States.** One component for the six states of FR-161. A failed request is "Unavailable" with its reason everywhere; it is never a zero and never "Planned". A value that is not complete is shown with the reason.

![The core is stopped](screenshots/overview-stopped-dark.png)

![One project cannot be read](screenshots/overview-partial-dark.png)

More pictures: [overview in light](screenshots/overview-light.png), [the same node in dark](screenshots/memory-chosen-dark.png), [1366x768](screenshots/window-1366-dark.png), [project](screenshots/projects-trusscalc-dark.png), [new project](screenshots/new-project-dark.png), [General Manager](screenshots/general-manager-light.png), [Agent Registry](screenshots/registry-dark.png), [Settings](screenshots/settings-light.png).

## 4. Decisions

- **Factory Core:** one entry in the navigation and one folder, neither of them a link. If the registry holds the running clone, the reason of the core stands beside the same folder. The name of a repository no longer matters: a registered project shows its own name.
- **Help texts:** one table in `help-texts.ts`. A test fails when a screen has no text. The text of a planned screen says so and comes from the function map.
- Escape gives the focus back to the "?" only when the focus is in the help. It does not take it from a field of the screen.
- **The memory has its own simple placing** instead of a layout of Cytoscape. A layout with forces starts at random or is slow with many nodes. This one took 0.04 s for 603 nodes, measured once.
- A cost above zero and below one cent is "< 0.01", on every screen. Before, it was "0.00".
- "Next step" stays above the folders: what waits for you comes first.
- The activity moved below the memory, in short lines.
- "New project" has an address with its values, so that a prepared action can open it. The values go into no request before the second click.
- The public view has no memory, no manager, no registry, no settings and no new project.

## 5. Uncertain or missing

- The screen "Projects" still lists the running clone as "not readable" with the reason of the core, if someone registered it: that answer carries no code to know it by. With "Show planned" off, the overview says nothing about it.
- The help texts of the screens of packages 7 to 10 are general. Whoever finishes such a screen should read its text again.
- `projectName` in `navigation.ts` now only returns the identifier. It stays until `Memory.tsx`, which another package holds, no longer calls it.
- A link of a requirement opens the traceability of its project, not the one requirement: that screen has no address per requirement.
- The memory was tried with the mock only, not with a large real project.
- The network and the older "Graph" stand side by side until package 8.
- The skill `command-center-ui` still names four states of `Availability` and there are six now. The README still says "Mission Control". Neither was changed.
- The words "Project Settings" are in no entry of FR-160; the screen stays only because the function map plans it.

## 6. Checks

| Check | Result |
| --- | --- |
| `tsc` | no error |
| Page tests (vitest) | 590 passed (488 before the package) |
| Browser tests (Playwright) | 58 passed |
| Related Python tests, `dist/` byte for byte included | 590 passed |
| `test_actions.py`, `test_port.py` | 258 passed |
| `make_page_actions.py --check`, `make_gate_script.py --check`, `check_packages.py` | ok |
| `check_protected_files.py origin/main HEAD` | no finding |

The build test of `test_next.py` failed once in the full set, inside its own run of the page tests. The output that names the tests was not kept, so the cause is not known. It then passed alone and in two more full runs without a change. Other work ran on the machine at that time.

The whole Python suite was not run; the coordinator runs it.

## 7. Size

Without `dist/` and documents: about 400 lines added in changed files and 530 in new ones, 226 of these are tests. The two decisions of the owner add about 250 more, about half of them tests. This is over 400, because four packages build on these shared parts.
