# C.2-P8: ARCHITECTURE.md and GLOSSARY.md follow the code

Branch `wp/c2-p8-architecture-glossary`, on P5 (with P1 to P4, P6, P7, P9 and P10). It fixes no issue; it describes what those packages built. Only documents changed.

## 1. Read first

1. **ARCHITECTURE.md has one new section, "The server and the processes it starts".** It says which part does what, who holds which key, how a session opens, what it covers and how it ends, what works without one, what is remembered where, and what the public view leaves out.
2. **Defect found: the last signature of a session is lost if it approves a change.** The core ends the session as soon as its count is used, and the rule for a merge refuses a change approved in a session that has ended. Seen with a throwaway test: with a count of 1 the merge is refused ("the session … ended with END-…"), with a count of 2 it succeeds. Not fixed here (section 4).
3. **Defect found: "Close the session" on the page is refused, at least on Linux.** `factory session close` wants a terminal, and a process started for a click has none. The two files therefore name only the command and the stop of the server as ways to close.
4. **The automatic starts in a session are described as built.** Whether they may stay is still your decision (section 5).

## 2. What was changed

- **ARCHITECTURE.md:** the picture and the table no longer say that the server has two `POST` routes, that a button needs a session in every case, or that the gate never counts a session approval of states, a plan or a decision. The flows and the boundaries name the session. The table of further reading has the records and sections of this stage.
- **GLOSSARY.md:** new are Job, Look at GitHub, Plan service, State of a plan, Stop and Watcher. "Public export" is now "Public view" and names the old term. Corrected: Approval, CLI, Command center, Decision, Grade, Grant, Inbox, Plan control, Policy, Read-only boundary, Rejection, Session, Session key.

## 3. Decisions

- Where a report and the code differ, the files say what the code does.
- The recorded stop (ADR-0024) is called proposed and not in force. `factory ship` is not mentioned; it is not on this branch.
- The files show commands only as single lines in the text, without quotes, variables or line breaks, so they are the same in cmd and PowerShell. The files had no shell note before, and none was added.

## 4. Contradictions between the code and the documents or reports

| What a document says | What the code does | How I know |
| --- | --- | --- |
| A session may give the number of approvals its policy sets (FR-171) | The last one cannot be used for a merge if it approves a change: `end_if_spent` writes the end record at once, and `merge_rule.py` then refuses the approval. It holds for a click and for grade 1 in `plan run` | tried for `approve change` and `merge` in a throwaway project; for `plan run` from reading |
| The page can close the session (ADR-0022, point b; contract, `closeSession`) | `session_close` calls `_person_present`, which refuses without a terminal; the route starts the core with an empty standard input. The test of the route replaces the core | the check was tried on Linux with an empty standard input; Windows was not examined |
| When the time of a session is over, its key is deleted (ADR-0022, point e) | The key file stays until `session close`, the stop of the server or the next opening. The core and the gate accept nothing it signs after that time | tried: the file is still there after the time |
| A job runs on when the server stops (contract, `job`) | True for a click. A step the watcher started is ended, as the report of P2 says | from reading |
| The server never holds "a key path" (SR-055) | The path of the human key is removed. The path of the recording key stays in its environment if you set the variable, because `plan run` needs it | from reading |
| Ended by a signal of another program, the server leaves no recorded pause (FR-191) | The server treats SIGTERM like Ctrl+C and asks for the pause; the core writes it if the standard input is a terminal | from reading |
| `session open` lasts at most four hours and ten approvals (command-line.md, its row) | At most twelve and fifty; four and ten are what a policy without these values means | from reading |

Two reports are overtaken by later packages, not wrong: P6 says that an event closes an open dialog (P5 changed that), and P4 names a place for the reason of a stop in the text of the state (P9 made it a field of its own).

## 5. Questions for the owner

1. **May the server start work without a click during a session?** It is question 1 of the report of P2, about FR-191. If you say no, the row "Watcher" and one sentence each in "Without a session" and "How a change reaches the page" of ARCHITECTURE.md, and the glossary entry "Watcher", must go.
2. **What should happen to the first two defects?** Options for the lost signature: (a) the core ends a session at its count only after the merge of what it approved, or leaves it open until its time; (b) the gate accepts an approval given before the end record, which changes a shipped file and an accepted rule. I recommend (a), as a small package together with the close from the page.

## 6. Uncertain or not done

- Nothing here was tried on Windows or against the real GitHub.
- Outside the areas of this package and left as they are: the glossary entry "Stage" still says that stage C is not started; the row of `session open` in command-line.md and the other documents of section 4.
- ARCHITECTURE.md is longer than one page now, although its title says "on one page".

## 7. Checks

All in the container.

| Check | Result |
| --- | --- |
| `python -m pytest -q -n 6` | 2804 passed, 15 skipped in 856.97 s. Afterwards three phrases of the two files changed, and this report and the AI use log were added; `test_references.py`, `test_ai_use_log.py` and `test_markers.py` were then run again on the commit: passed |
| `actionlint` on both workflow folders | exit 0 |
| `tools/make_gate_script.py --check`, `tools/check_packages.py` | ok, exit 0 |
| `tools/check_protected_files.py origin/main HEAD` | no finding, exit 0 |

The two throwaway tests of section 4 and the probe of the terminal are not committed.

## 8. Diff size

ARCHITECTURE.md 59 lines added and 21 removed, GLOSSARY.md 20 and 14; the rest is this report and the AI use log. No code, no test and no built file changed.
