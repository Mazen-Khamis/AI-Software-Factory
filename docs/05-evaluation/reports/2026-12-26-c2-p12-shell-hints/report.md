# C.2-P12: every command names its shell

Branch `wp/c2-p12-shell-hints`, on P5 (with P7, P9, P4, P2, P1, P3, P6). Fixes #154. Sources: IR-020, FR-146, FR-164, FR-166, FR-167, FR-170, FR-174, SR-024, SR-046, IR-025.

## 1. Read first

1. **Most commands are now the same text in cmd and PowerShell**, and say so. Two forms appear only where one text cannot be right in both: a folder with `%`, `$`, a backtick or a curly quote. Then each form names its shell and has its own copy button.
2. **There is one place that quotes, `src/factory/shell.py`.** A value from a record, from GitHub or from a model is taken apart and quoted again, so it cannot add a second command.
3. **A security review found a leak that the new quoting caused, and it is closed.** The filter of the assistant looked for the plain text of the project folder. In its quoted form the folder would have gone to the model provider. The public view and the record of a stop had the same weakness. Section 4.
4. **Two checks stay:** one fails for a block of commands in a guide that names no shell, one for a hint of the core that is written past the one place.
5. **Not covered:** `factory ship` of P11 (PR #157), and the texts that may not be changed here. Section 7.

## 2. What was built

- **Core.** On Windows `command` is the form for cmd. Where the form for PowerShell differs, the optional field `powershell` stands beside it, in `next` and in the data. A command inside a sentence always names its shell. The line `Next:` names it only where there are two forms.
- **Page.** The component `Command` shows the shell before the command, with one copy button per form. The dialog says "Equivalent command (cmd and PowerShell)". An identifier with a sign that a shell reads becomes `?` in the commands the page builds itself. The server tells the page the shell in `<meta name="factory-shell">`.
- **P5's hints.** `next` of every run and task and `factory look` go through the same place; the schemas have the optional field.
- **Guides.** Every block names its shell in the line above it. Commands were changed to be the same in both shells where that was possible, for example the README of the records branch and `allowed_signers`. Others have two blocks.

## 3. Decisions

- `%` is written as `"^%"` for cmd: inside quotes cmd would replace `%NAME%`. PowerShell gets single quotes where a value holds a sign it reads.
- A control sign, a sign that turns the direction of the text and, on Windows, a double quote become `?`. No file and no branch can hold them on Windows.
- No hint calls a program by a quoted path, so PowerShell's `&` is needed in one block of one guide only.
- `commands` (pause and resume) of a plan has no second form: no reader shows it.
- In the guide, the shipped files go through a file and not a pipe: a pipe of PowerShell 5.1 changes the bytes of an archive.
- **Files of other packages, changed as little as possible:** `Inbox.tsx`, `Run.tsx`, `Confirm.tsx`, `resources.py`, `server.py`, `assistant.py`, `scrub.py`, `stops.py`, `export.py`, `code_graph.py`.

## 4. The folder of the project does not leave the machine

A test showed the leak first, with live data, for all three places: 23 cases failed. The fix has no list of forms:

- The option with the folder (`--project`, `git -C`) is taken out of a command by where its quoted argument ends, whatever it holds. If the text was cut and the quote does not end, the rest of the line goes too.
- This is the first step of `scrub.without_paths`, so the assistant, the public view and the record of a stop share it. After it, a line is still cut at anything that may be a path.
- The assistant now uses this filter on every text it sends, also on the reason of a tool that failed, which was not filtered before. It gets the command without the folder, and no `powershell`.
- The price: a text with a path loses the rest of its line for the assistant, as it already did in the public view.

A second finding of the review was about keys: the filter cleaned values only, and the summary of the code graph used file names as keys. The graph can hold whole paths, because the core takes `source_file` as the tool wrote it.

- The summary is now a list of rows (`file`, `nodes`). A file is named from the project on, with forward slashes; one elsewhere is "outside the project".
- I looked through everything the assistant sends. Other keys that hold data are the names of models (`tokens`), outcomes and the identifiers in `states`. Keys now pass the same filter as values, for the assistant and for the public view.
- The question, the conversation and the address of the view are sent as the page gives them; they are what the owner typed or sees.
- **Public view:** no key of the contract held a path in the tests, but the name of a model could have. A graph made with whole paths is now left out of the export completely: its identifiers and labels are built from the path and can hold it in a form no filter sees.
- One test builds the whole message of a question that uses every tool, for a project in a folder with a telling name and special signs, and looks for every part of that folder, keys included. One does the same for every file of the export.

Tested with folders that hold `%`, `$` with `'`, `&`, a backtick and spaces, for both ways of quoting, as a whole path and as a relative one, alone, inside a sentence and cut in the middle.

## 5. Questions for the owner

None.

## 6. Checks

| Check | Result |
|---|---|
| cmd.exe and Windows PowerShell 5.1 on the Windows host, with a program that only prints its arguments | 619 cases, 0 wrong in either shell, no added command ran |
| The archive commands of the guide in both shells, in a temporary folder | the 11 shipped files, byte for byte |
| `python -m pytest -q -n 6` | 2971 passed, 16 skipped in 474.62s |
| Page: build and `npm test` | 307 passed; a second build left `dist` unchanged |
| `actionlint` on both sets of workflows | no finding |
| `make_gate_script.py --check`, `check_packages.py` | ok, ok |
| `check_protected_files.py origin/main HEAD` | no finding |

`test_both_shells_of_windows_...` runs the two real shells inside the test suite, but only on Windows. CI and the container skip it; the first line of the table is a script outside the repository that checks the same.

## 7. Uncertain or not done

- **`factory ship` (P11, `application/ship.py`) needs the same after both are merged.** `test_no_hint_of_the_core_is_written_past_the_one_place` will then fail on five places of the file at commit 8e3b05d, which is its purpose: "run factory ship yourself", "run factory from a clone", `git -C "{guard.FACTORY}" pull`, the hint with `gh auth login` and "then run factory ship again". It does not find the commands in `_set_again_command` and `_put_right` and those of `context.git_command(...)` inside a sentence; they need `shell.in_words` too.
- **Not changed because it may not be here:** the shipped workflow files and `merge_rule.py` (their commands run in bash on GitHub, no owner types them), accepted decision records, requirements, old reports. The code blocks of ADR-0011 name no shell. The usage texts and messages of `tools/owner/*.py` name none either. `tools/owner/factory-env.bat` works for cmd only; the guide gives the lines for PowerShell, but those check nothing, as the batch file does. A `factory-env.ps1` would close that.
- `docs/ARCHITECTURE.md` and `docs/GLOSSARY.md` belong to P8; the field `powershell` and `shell.py` are not named there.
- The commands of the guides that need GitHub, a key or an administrator were not run. They were checked by the rules of the test and by reading.
- PowerShell 7 was not tried.

## 8. Size of the change

Against P5: 102 files, about 1,700 lines added and 300 removed, above the 400 lines of a package. About 530 of them are the guides, where many blocks now stand twice, about 600 are tests, and 400 are code of the core and the page. It is one topic: a hint that is left out would be the one that is wrong.
