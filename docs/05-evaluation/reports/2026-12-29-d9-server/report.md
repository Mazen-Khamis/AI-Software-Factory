# D9, the local server: a drafting result in time, Ctrl+C that says what runs, a quiet closed stream

Package `wp/d9-server`, night run of 29 Dec 2026, base `main` a049a41. Findings V2, V5 and V7 of VR-023.

## Read first

1. **V2 has five causes in the code, all fixed; which one the owner met is not provable** from what VR-023 kept. The one that fits "about 30 minutes" best: the command of the click hung, the server ended it after its limit of 30 minutes, and the watcher, whose pauses had grown meanwhile, would have looked only at about 35.
2. **The bound now:** a job that a command follows is seen within 30 seconds of its end, as before. A result nobody follows is asked for at the next look, 5 seconds later. After a failed try the longest pause is 120 seconds.
3. **One delay is not bounded by this package:** a `git push` of `draft.py` has no time limit. If it hangs, the job of the click runs to its limit of 30 minutes. See question 1.
4. **V5:** on Windows, Ctrl+C went to the process of the approval itself, so it died before the server could speak. It now runs apart from the terminal, is named, and gets up to five minutes; a second Ctrl+C ends it.
5. **Ctrl+Break does not pause a plan on Windows** (older gap, found here, not fixed). See question 2.

## What changed

**V2, Fixes #172.** `center/carry_on.py`, `center/jobs.py`. Before:

- while the job of a click ran, each look counted as a failed try, so the pauses grew to ten minutes, and after twelve tries nothing was tried again;
- `no_draft_job` (GitHub lists a new job some seconds late) and `draft_refused` (also a refused push) were final until a branch moved;
- a second drafting job, started by a click after the first had written nothing, was never collected if that click did not live to its end;
- when the records could not be read once, the server did not read them again until a branch moved;
- while `main` could not be followed, drafts waited too.

Now the end of a click's job makes the server try afresh, the two refusals are tried again (twelve times), a failed read is repeated after 60 seconds, and drafts do not wait for `main`. While GitHub does not answer, the tries last for over an hour, as long as a rate limit. The server still starts no drafting job.

**V5, Fixes #175.** New `center/stopping.py`; `server.py`, `adapters.py` (`run_core`). The first Ctrl+C, Ctrl+Break or SIGTERM names every operation of a click, every run or draft that is followed and every plan, and what happens to each. Approvals, decisions, merges and the other operations of a click may end by themselves for five minutes, with their session still open. Commands that only follow a job on GitHub (`intent`, `resume`, `verify`) end at once, and the next start with a session goes on. Then the sessions end and the plans pause, as before (FR-191). The terminal says how each operation ended.

**V7, Fixes #177.** `server.py`. The line was not a stack trace but a log line with the name of the exception, one per closed stream. A closed connection now leaves nothing, decided in `handle_error` alone. The event stream also took every other `OSError`, for example Git that cannot be started, for a client that left; those now keep their traceback.

**The likely trigger of #178 (V8), not proven on the owner's machine.** `center/adapters.py`, `LiveAdapter.get`. Several requests share the kept answers. When a branch moved meanwhile, a request could fail with a KeyError, which drops the connection; and a slow request could write its old answer among the new ones, so that the page showed it until the next branch moved. A state and its answers are now replaced together, and each request stays with those it found. Two requests may derive the same answer twice; a lock would hold up every other resource for seconds. `RegistryAdapter` keeps adapters, not answers: two first requests at once can only cost a second derivation. `proposals_answer` keeps nothing. Neither was changed.

Specification: command-line.md 4.5; contract.md, the entry `job` (it said a job runs on after the stop).

## Decisions

- Five minutes for an approval, because it waits for checks on GitHub.
- After the first Ctrl+C no further one breaks the stop off. Before, a second one could skip the end record of the session and the pause of a plan (SR-056, FR-191). The stop is bounded without it.
- A click's process has no console of its terminal any more, so closing the window does not end it either: an approval ends by itself. FR-191 speaks of plans there, and plans are unchanged.
- The tests stand in for the core at `stopping.CLICKS.run`, no longer at `subprocess.run`, because the server needs the process to end it.

## Questions for the owner

1. **A limit for the pushes of a draft.** `draft.py` (`_git`) waits without limit for a push or `ls-remote`, for example behind a sign-in window. Proposal: 60 seconds, as `default_branch.py` has (`ANSWER_WITHIN`). It belongs to the package for V4, which owns the file.
2. **Ctrl+Break and plans.** Windows gives Ctrl+Break to every process of the console, also to one in another process group (measured on this machine). So `plan run` ends before the server can ask for the pause that FR-191 requires; the plan stays resumable with `plan run`. Either the process of a plan gets a console of its own, and then also survives a closed window, which FR-191 does not want; or FR-191 names Ctrl+C only.

## Open or uncertain

- An unfinished approval is continued by the package for V4 (#174); until it is merged, "give it again" can be refused as in VR-023.
- An intent stopped in the seconds between its commit and the start of its job has no job; it needs "Continue the draft".
- Results of runs (`resume`) keep the longer pauses, up to ten minutes; only drafts were the finding.
- Nothing was run against GitHub.

## Tested

In the container, Python 3.12:

- New tests on the old source (`-k "172 or 177"`): `11 failed`. Examples: "the result is never taken" after 900 seconds; 335 seconds instead of 10 after a click that ended; the log line `the client closed the event stream (ConnectionResetError)`.
- The two tests of #178 on the old source: `2 failed`, `KeyError: ('chain', None, 'REQ-0001')` and `'old' == 'new'`.
- `test_stopping.py` and `test_plans_service.py`: `14 passed`. The first presses real signals at the real `serve`, with a stand-in for the core.
- References: `6 passed`. `actionlint` 0, `make_gate_script.py --check` ok, `check_packages.py` ok, `ai_use_log.py` 0.
- Whole unit suite on 8abc3b2, the last commit that changes code: `3104 passed, 17 skipped in 548.19s`.

On this Windows machine, a hidden console, the real `serve --mock` code, one click with a stand-in for the core that takes 5 seconds, and a real console event:

| | Old source | New source |
| --- | --- | --- |
| Ctrl+C once | the click ends at once with exit code 3221225786 (0xC000013A); nothing is said | named after 0.1 to 0.5 s; "finished" 4 s later; then the server ends |
| Ctrl+C twice | not run | named; "ended unfinished", 0.2 s after the second key |
| Ctrl+Break | not run | as Ctrl+C |

Not tested: a real approval on GitHub that is interrupted, and a real terminal window with a keyboard.

## Diff size

16 files changed, 791 insertions(+), 124 deletions(-), with the tests, this report and the new module `stopping.py` (about 165 lines). Over 400 because several findings are in one package.
