# Report: The Page That Creates a Project (FR-200, SR-058)

Package 8 of the SYNAPT run, 30 Dec 2026, branch `wp/syn-page-create`, started from `wp/syn-page-managers` at 783f062.

## 1. Read first

1. **The command center still creates no project.** You fill in the form and confirm. Then you get the exact command, and you run it in your terminal.
2. So two sentences are still not met: the demonstration of FR-200 ("one new open project from the browser"), and in the test of SR-058 "with both, the creation is signed with the session key". The reason is in section 2 of the report `2026-12-30-syn-project-create`; you have to decide it there.
3. The page shows this as the normal way, not as an error.
4. It was tried with the mock only. No command was run and no repository was created.

## 2. How to look at it

`factory serve --mock`, then "+ New project" in the top bar. For a prepared one: "Ask General Manager", then "Open: Create a project".

## 3. What was built

**The form.** The name with its rule, what each level means, and the description with its counter. `local` is shown as Restricted, with SR-040 as the reason. For an open project the page says before you confirm that the repository and the description are public.

![The form, opened from a prepared action](screenshots/new-project-prepared-dark.png)

**From a prepared action** the same form opens with the values filled in. You can correct them. The reason is marked as the words of a model. If the prepared action is over, the page says why and offers an empty form.

**The dialog** is the ordinary one. It also says who can read the project, and that you sign in the terminal with the human key.

![The dialog before the second click](screenshots/new-project-dialog-dark.png)

**The answer** is the command with a button to copy it, the reason why it does not run here, and its five steps. It has a form for cmd and one for PowerShell where the core gives both. It stays on the page after you close the dialog, until you change a value.

![Run this in your terminal](screenshots/new-project-terminal-dark.png)

The page can also show a [step that failed](screenshots/new-project-failed-light.png) and a [finished creation](screenshots/new-project-normal-light.png), for the case that the core answers so one day.

More pictures: [the empty form](screenshots/new-project-dark.png), [the command on the page, in light](screenshots/new-project-terminal-light.png).

## 4. Decisions

- The rule of the name and the five steps come from the core through `tools/make_page_actions.py`. They are written in one place only.
- The address of the form now also names the prepared action. The page uses it to show the reason and whether the action is still open. It is never sent.
- The four refusals of the contract that mean "in the terminal" are shown as the normal way. Every other refusal is shown as an error, as before.
- The dialog can now draw an answer in its own way (`answer` of `Act`). Only this page uses it.

## 5. Uncertain or missing

- When a step fails, the core gives the step and what exists as one sentence. The page marks the step by reading its name from that sentence. A field of the answer would be better.
- After you run the command, the project should appear by itself, because the server watches the registry. This was read in the code, not tried.
- The values stand in the address of the browser, so they are also in its history.

## 6. Checks

| Check | Result |
| --- | --- |
| `tsc` | no error |
| Page tests (vitest) | 590 passed (569 before) |
| Browser tests (Playwright) | 61 passed (60 before) |
| Related Python tests, `dist/` byte for byte included | 590 passed |
| `test_actions.py`, `test_manager_routes.py`, `test_project_create.py` | 304 passed |
| `make_page_actions.py --check`, `make_gate_script.py --check`, `check_packages.py` | ok |
| `check_protected_files.py origin/main HEAD` | no finding |

Two older page tests ran into their limit of 5 seconds in two earlier runs (`#176 IR-030` in `findings.test.tsx`, `FR-167 from #/` in `shell.test.tsx`). Another container used most of the processor when I looked. Measured alone, both take about 1.2 seconds, before this package and with it. The last full run had no failure.

The whole Python suite was not run; the coordinator runs it.

## 7. Size

Without `dist/` and documents: about 300 lines added and 50 removed. About 190 of the added lines are tests.
