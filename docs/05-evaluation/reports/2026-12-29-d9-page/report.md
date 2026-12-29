# D9: the page after VR-023 (V1, V3, V6, V8, V9)

Branch `wp/d9-page`, from `a049a41`. Fixes #171. Fixes #173. Fixes #176. Fixes #178, with the limit in section 5. Fixes #179. Written by the coding agent of the package. Never run against GitHub or a real project.

## 1. Read first

1. **A refused action now stays on the page (#173).** The server had forgotten it: a row carried a job only while it ran. Now a row also has `refusal`, a new optional field of the contract with the code, the reason and the next step of the core.
2. **A command inside a sentence is marked `‹command›` in the texts of the core (#171).** The page and the terminal show the sentence without a shell, and below it the command alone with its shell as the label. The marks are visible to a program that reads `--json`.
3. **Every time is UTC and says so (#179):** `2026-12-26 22:57:31 UTC`, on the page, in the terminal and in the log of the server. Records and JSON keep their form.
4. **#178: a cause was found and reproduced, but it is not proven to be the one on the owner's machine** (section 5).
5. **Merge note:** a test of another package that expects `… (cmd and PowerShell)` or `… (bash)` in a text needs the new form.

## 2. Causes and changes

| Issue | Cause | Change |
|---|---|---|
| #171 | `shell.in_words` put the name of the shell behind the command, inside the sentence | `in_words` marks the command; `shell.apart` (terminal) and `Said` in `shared.tsx` (page) set it apart |
| #173 | The rows knew running jobs only. A page that loaded while the job ran could also miss its end, because the first picture of the event stream was taken after it | `Jobs.refused`, `refusal` on runs, tasks, inbox items and drafts; the page follows a job it shows until it ends, then reads again, so the action is free |
| #176 | The page asked for the portfolio at every refresh, in two places; a server of one project has none and answers 400 | That server says so in the page it serves (`<meta name="factory-one-project">`), and the page does not ask. The contract of the route is unchanged |
| #178 | A request that broke off was not handled: the text stayed and the asking ended | Every answer, an error and a broken connection end the asking state. After 10 s of silence the page says so. It goes on asking in every case |
| #179 | Times were cut to the minute, and only some labels said UTC | One function each for the page (`when`) and the terminal (`output.said`) |

A refusal goes away when a later job for the same run or task begins, when the draft is approved, or when nothing is left to do. It lives in the memory of the server, like the jobs: it survives a reload of the page, not a restart of the server.

## 3. Decisions

- **UTC, not local time.** It is the simplest rule that is the same everywhere: the screen, the terminal and the record can be compared without a conversion. Seconds are shown.
- Raw content of a record, shown as such, keeps `…Z`.
- A command that ends its sentence after a colon stands below only, not twice. So `Next:` can now have indented lines below it; `command-line.md` says so.
- A button that needs a session says "start the server with a session, or act in the terminal", with both commands below it.
- The label "Equivalent command (cmd and PowerShell)" of the dialog stays: it is a label.
- The text of the pull request of `factory init` had the shell in a sentence too; its commands are now a block.

## 4. Files outside the ownership of the package

- `center/server.py`: the meta element, and the time in two lines of the log. `center/jobs.py`: the method `refused`.
- `center/live_rows.py`: the field `refusal`. `center/export.py`: a marked command becomes "[a command]"; the public view has no `refusal`.
- `cli/output.py`, `cli/commands/gm.py`, `project_publish.py`: texts and times.
- `contract.md`, `command-line.md`, four schemas and one new fixture of the contract. All fields are optional.
- Expected texts in eleven test files, and `tests/helpers/cli_project.py`, which now allows the labelled lines below `Next:` and nothing else.

## 5. Open and uncertain

- **#178, the trigger on the owner's machine.** A broken connection leads to exactly what was seen. One place that can break it: `LiveAdapter.get` in `center/adapters.py` is not safe with several requests at once. It empties `_answers` when a branch moves, and a second request can do that between the write and the read of the first, which then ends with a `KeyError` and no answer. This was read in the code, not reproduced, and not changed here. The page now recovers from it.
- A stop noted on this machine before this change keeps its old text with "(cmd and PowerShell)" until the next stop replaces it.
- The page was seen in Edge with the mock only. Not seen: the live server on Windows, and the terminal with colours on Windows.

## 6. Questions for the owner

None that block the merge. If you prefer local time on the screen, it is one function on the page and one in the terminal, but then screen and record differ.

## 7. What was tested

- New tests, run against the code of `main` first: 22 of the 26 page tests of `findings.test.tsx` and all 9 selected Python cases failed there. The four page tests that passed are the answers #178 handled already.
- On this branch: the page tests, 334 passed; a second build leaves `dist/` unchanged. The whole Python suite, once: 3134 passed, 17 skipped, 1 failed. That one expected the old text of a command (`test_session_plans.py`); it was corrected after the run and its file passes. The whole suite was not run again.
- The refusal of #173 was made by the real job of an approval of a plan draft in a throwaway repository, and read back through the server.
- `actionlint`, `make_gate_script.py --check`, `check_packages.py`, `ai_use_log.py`, `check_protected_files.py`: passed.
- Screenshots, with the mock: `screenshots/draft-refused-dark.png` and `draft-refused-light.png`, the refusal where the approval was started.

## 8. Size

About 350 lines added in code, tests and documents without the built page, the schemas, the fixture and the new test file; about 700 are the field `refusal` written out in six places of the schemas, which have no shared definitions. It is over 400 because five findings touch the same page and the same built files.
