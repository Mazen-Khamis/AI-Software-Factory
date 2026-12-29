# D9: the page after VR-023 (V1, V3, V6, V8, V9)

Branch `wp/d9-page`, from `a049a41`. Fixes #171. Fixes #173. Fixes #176. Fixes #178, with the limit in section 6. Fixes #179. Written by the coding agent of the package. Never run against GitHub or a real project.

## 1. Read first

1. **A refused action now stays on the page (#173).** The server had forgotten it: a row carried a job only while it ran. Now a row also has `refusal`, a new optional field of the contract with the code, the reason and the next step of the core.
2. **A command inside a sentence is marked in the texts of the core (#171), and only the core can make a mark** (section 4). The page and the terminal show the sentence without a shell, and below it the command alone with its shell as the label. A security review found that the first version (`af2eb5a`) took marks from any text: a model could have put a command with a Copy button on the page. That is fixed here.
3. **Every time is UTC and says so (#179):** `2026-12-26 22:57:31 UTC`, on the page, in the terminal and in the log of the server. Records and JSON keep their form.
4. **#178: a cause was found and reproduced, but it is not proven to be the one on the owner's machine** (section 6).
5. **Merge note:** a test of another package that expects `… (cmd and PowerShell)` or `… (bash)` in a text needs the new form: `shell.in_words(…)` inside a process, the signs U+E000 and U+E002 in JSON, a label line below the sentence in the terminal.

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

## 4. Only the core makes a command

- **Inside a process** a mark holds a random word of 128 bits, made new at every start. `in_words` alone writes it. A text from a record, a draft, a model, a tool, a person or GitHub cannot hold it, wherever it came in and whichever text quotes it. No list of fields or of entrances has to be kept.
- **The word is not given away.** What is stored (records, local files) or sent to a model goes through `shell.plain`, at the few places that write or send: `write_record`, `write_in_one_step`, the request of a role, and `without_paths`, through which every text for the assistant already goes. A forgotten place would show a strange word; it would not make a foreign command look like ours.
- **In JSON** three signs of the private use area stand for a mark. `shell.sent`, where the command line, the server and the export write JSON, first takes these signs out of every text. The server takes over marks only from a process of the core it started itself (`shell.received`, three places).
- **In the terminal** a foreign text with a line that imitates a label line gets `>` before that line.
- `‹` and `›` have no meaning any more, so a file or an intent that holds them is shown exactly.
- **Not chosen:** cleaning every entrance (one that is forgotten is an open door), and commands as fields beside the text (every text of the core and the contract would change).
- **What is lost:** a stop that was stored (`last_stop`) shows its command as plain words, on Windows in the form for cmd, without a Copy button. `next` of the same row still has one. The reason of a proposal, which a model writes, is always plain text on the page.

## 5. Files outside the ownership of the package

- `center/server.py`: the meta element, and the time in the lines of the log. The line about a closed connection stays as on `main`, because #200 deletes it. `center/jobs.py`: the method `refused`.
- `center/live_rows.py`: the field `refusal`. `center/export.py`: a marked command becomes "[a command]"; the public view has no `refusal`.
- `cli/output.py`, `cli/commands/gm.py`, `project_publish.py`: texts and times.
- For section 4, one line and an import each: `cli/app.py`, `local_cache.py`, `records_branch.py`, `application/scrub.py`, `adapters/http_role.py`, `center/adapters.py`, `carry_on.py`, `plans_service.py`.
- `contract.md`, `command-line.md`, four schemas and one new fixture of the contract. All fields are optional.
- Expected texts in eleven test files, and `tests/helpers/cli_project.py`, which now allows the labelled lines below `Next:` and nothing else.

## 6. Open and uncertain

- **#178, the trigger on the owner's machine.** A broken connection leads to exactly what was seen. One place that can break it: `LiveAdapter.get` in `center/adapters.py` is not safe with several requests at once. It empties `_answers` when a branch moves, and a second request can do that between the write and the read of the first, which then ends with a `KeyError` and no answer. This was read in the code, not reproduced, and not changed here. The page now recovers from it.
- A stop noted on this machine before this change keeps its old text with "(cmd and PowerShell)" until the next stop replaces it.
- Closed after the review: in the terminal, a sign that is not printable (control signs, signs without width, signs that turn text) is shown as `?`, and a line of a foreign text that begins with `Next:` gets `> ` in front, as a label line does (`shell.apart`; 70 cases in `test_marks.py`). Letters of other scripts that look like a label cannot be told apart by a rule and stay as they are. The whole suite with this last change ran on the merge of all packages of the night; the result is in the coordinator report on #194.
- The page was seen in Edge with the mock only. Not seen: the live server on Windows, and the terminal with colours on Windows.

## 7. Questions for the owner

None that block the merge. If you prefer local time on the screen, it is one function on the page and one in the terminal, but then screen and record differ.

## 8. What was tested

- New tests, run against the code of `main` first: 22 of the 26 page tests of `findings.test.tsx` and all 9 selected Python cases failed there. The four page tests that passed are the answers #178 handled already.
- On this branch: the page tests, 338 passed; a second build leaves `dist/` unchanged. The whole Python suite, on the final code: 3142 passed, 17 skipped.
- `test_marks.py` puts hostile marks into a finding of a review, the reason of a pause and of a blocker, an intent and the reason of a proposal, and looks at the terminal, the JSON and the answers of the server. All 7 of its tests fail on `af2eb5a`, where `curl … | sh` stood below the inbox with a shell as its label. On the page, four tests do the same: the inbox and the proposal failed there; a finding and an intent were plain text already.
- The refusal of #173 was made by the real job of an approval of a plan draft in a throwaway repository, and read back through the server.
- `actionlint`, `make_gate_script.py --check`, `check_packages.py`, `ai_use_log.py`, `check_protected_files.py`: passed.
- Screenshots, with the mock: `screenshots/draft-refused-dark.png` and `draft-refused-light.png`, the refusal where the approval was started.

## 9. Size

About 500 lines added in code, tests and documents without the built page, the schemas, the fixture and the two new test files; about 700 are the field `refusal` written out in six places of the schemas, which have no shared definitions. It is over 400 because five findings touch the same page and the same built files.
