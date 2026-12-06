# The Gate Knows Sessions: Tests of the Applied Patch, the End Record after the Last Decision (RC-005, ADR-0013): Report

6 Dec 2026, written by the coding agent (Claude Code). Branch `wp/gate-sessions`, on top of the owner's commit `16d742c` (`origin/wp/gate-sessions`), one commit. Not pushed: the handover is a bundle (section "Handover"). The owner's brief of 6 Dec 2026 set the three tasks; every decision below that the brief did not take is the agent's and open.

## What the human should read first

1. **The owner's commit `16d742c` is the prepared patch, hunk for hunk.** The 263 changed lines of `src/factory/merge_rule.py` are the lines of `docs/05-evaluation/reports/2026-12-05-rc005/gate.patch`; the shipped gate script is the module under its header (`tools/make_gate_script.py --check`: ok). Neither file is touched here.
2. **The tests of the patch are tests of the repository now**: `tests/unit/test_gate_patch.py` became `tests/unit/test_merge_rule_sessions.py` (renamed with Git, so the history follows). Same cases, same requirement markers, the module and the gate script answering alike; the parts that copied the two files, applied the patch with `git apply` and asserted that the repository was unpatched are gone. Two assertions of the old first test were already covered by `test_merge_rule.py` and are not repeated (section "Decisions", 2).
3. **A session that has given all its decisions is still open and writes its end record at `session close`.** Before, the count was among the reasons the core read as "the session has ended", so `close` deleted the key and wrote nothing, and `session open` replaced such a session silently. Now only the end record and `valid_until` end a session (`OpenSession.over`); the count refuses the next decision and nothing else. The gate needs no change: it never counted an end record toward the limit, and a test says so now.
4. **ADR-0013 is accepted and was not edited.** Four places in it still say "proposed"; what should change is listed in section "ADR-0013: what the owner may want to change", for the owner to decide.
5. **RC-005 is still "proposed, not in force" everywhere but in the ADR**: the row in `changes.md`, the status line of Draft 2, the rows FR-171 to FR-174, IR-028, SR-047 and the texts of `record-formats.md`, `command-line.md` and the contract of the command center. The owner's commit `36ac5fb` changed nothing of the row but a blank line. Nothing of this was changed here (AGENTS.md, rules 1 and 2: only a human approves); section "What is uncertain or not done" lists the places.

## What was built

How to try it, in a container of the agent's own, nothing against GitHub:

```
python -m pytest -q tests/unit/test_merge_rule_sessions.py tests/unit/test_session.py
```

| File | Change |
| --- | --- |
| `tests/unit/test_merge_rule_sessions.py` (was `test_gate_patch.py`) | the docstring; the fixture `rule` (the module `factory.merge_rule` and the gate script loaded by `test_merge_rule.py`) replaces `patched` (the temporary copy with the patch applied); `decide` asks the module with the fake of GitHub and the copy with `ForCopy` of `test_merge_rule.py`, as that file does, instead of the `ForModule` wrapper; the first test, `test_the_shipped_gate_names_the_role_of_a_session`, keeps the one assertion `factory session open` depends on (the marker `@role-session` in the shipped script) and adds the roles of an approval and a rejection; the cases of an approval, a rejection, the policy, the never cases and the count are unchanged; new: `test_an_end_record_after_the_last_decision_of_a_session_is_valid_and_does_not_count_toward_the_limit` |
| `src/factory/session.py` | `OpenSession.over(records, now)`: the end record or `valid_until`; `problems` starts from it and adds the count and the policy |
| `src/factory/cli/commands.py` | `session open` ("is open; nothing was written" while the session is not over), `session close` (the end record is written while the session is not over), `session status` (`open`, `ended`) use `over`; a session with no decision left is open with `approvals_left: 0` and `ended: []` |
| `docs/03-architecture/spec/command-line.md` | the row of `session close` |
| `tests/unit/test_session.py` | new: `test_a_session_that_gave_all_its_decisions_is_still_open_and_close_writes_its_end_record` (FR-172, FR-173); the docstring names the renamed file. The shipped gate knows sessions now, so the helper that appended the marker of the role to it is gone (`on_main` puts the policy only), and the refusal test of `session open` takes the gate of before 6 Dec 2026 as "the shipped gate without the role" (`gate_of_yesterday`); its first case, no policy at all, is `policy_invalid` now, no longer `gate_without_sessions` |
| `tests/unit/test_decision_route.py` | one assertion: after `valid_until` with the count used up, `GET /v0/session` names one reason, the time; the count ends nothing |
| `docs/05-evaluation/reports/2026-12-05-rc005/report.md` | one line: applied by the owner on 6 Dec 2026, commit `16d742c` |
| `docs/05-evaluation/reports/README.md`, `docs/ai-use-log.md` (row 76), this report | the records of the session |

## Decisions

1. **One commit for the three tasks.** The three tasks touch different files and are small; the suite ran once on the final tree, before the one commit.
2. **Two assertions of the old patch test are not repeated.** That the gate script is the header plus the module, and that the module imports the standard library and PyYAML only, are `test_gate_script_is_the_text_of_the_module_and_the_tool_notices_a_difference` and `test_rule_uses_the_standard_library_and_pyyaml_only_and_nothing_of_the_factory` of `test_merge_rule.py`, which run on the same two files now. The assertion that the repository was unpatched is gone with the patch.
3. **The file is renamed**, from `test_gate_patch.py` to `test_merge_rule_sessions.py`, because its tests are the session cases of the rule for a merge, next to `test_merge_rule.py`, and no patch exists in the tests any more. No other test of the suite holds a session case of the gate, so nothing was redundant with `test_merge_rule.py` beyond decision 2.
4. **`session open` no longer replaces a session that gave all its decisions.** It said "the session had ended: … has given its N decisions; its key is deleted" and opened a new one without an end record of the old. The same reading of the count caused it, so it is fixed with `close`: `open` answers "is open until …; nothing was written" (`nothing_to_do`), and the human closes the session first. ADR-0013, point 5, names the end record and the time as the two ends of a session, never the count.
5. **The gate is not changed, and no patch is prepared**: `_session_problems` of the rule counts approvals and rejections toward the limit (4.5) and is never asked about an end record; an end record after the last decision is a valid commit of the records branch (the role of its kind is the session, it names its own grant). The new test of `test_merge_rule_sessions.py` asserts it on the module and the gate script.
6. **`approvals_left: 0` with `open: true`** is what `session status` and `GET /v0/session` deliver for such a session; the schemas allow it (both fields were independent already), and the fixtures of the contract are unchanged.

## ADR-0013: what the owner may want to change

The record is accepted (status line: "accepted, 6 Dec 2026, Mazen Khamis") and was not edited (AGENTS.md, rule 3). These places still read as a proposal, and only the owner changes them:

| Place | Text today | Suggested |
| --- | --- | --- |
| the status line, after the first sentence | "Draft of a coding agent from the decisions of the human on RC-005, Draft 2, section 7; not accepted and not in force." | "Written by a coding agent from the decisions of the human on RC-005, Draft 2, section 7; accepted on 6 Dec 2026." |
| the status line, last sentence | "Belongs to the change record RC-005, which is not approved." | "Belongs to the change record RC-005." (once the row in `changes.md` is approved) |
| the heading of the decision | "## Decision (proposed)" | "## Decision" |
| point 6 | "*Proposed amendment of 6 Dec 2026 (second step of O-6, …):* … This amendment is part of the proposal and stands or falls with the row RC-005." | "*Amendment of 6 Dec 2026 (second step of O-6, …):* …", without the last sentence |
| "Accepted by" | "Open" | the name and the date, as the status line has them |
| the third remaining risk | "The shipped gate must be replaced (ADR-0008, point 5) before the first session of a project; `factory session open` refuses while the gate of the project does not name the role of a session." | holds as written; the gate of the factory repository knows sessions since `16d742c`, each project still needs the shipped gate replaced |

The first sentence of the status line and the heading contradict each other today; the heading is what a reader sees first.

## What is uncertain or not done

- **RC-005 and its rows are still marked proposed**: `changes.md` (the row, "Proposed, not in force"), the status line of `RC-005-session-key-draft.md` ("proposed, not approved"), the rows FR-171, FR-172, FR-173, FR-174, IR-028, SR-047 in the requirement files ("proposed, not in force"), the reworded rows SR-006, FR-162, IR-021, FR-164 (section 8 of the draft, not yet in the requirement files), `record-formats.md` and `command-line.md` ("proposed with RC-005"), `contract.md` of the command center (hard limits 2 and 3, "proposed amendment"), `src/factory/merge_rule.py` (its docstring, "ADR-0013, proposed with RC-005"; protected). Whether the acceptance of ADR-0013 approves RC-005 is the owner's call; the agent changes none of these without it.
- **No project has the new gate yet**: the shipped gate changed in the factory repository, and ADR-0008, point 5, says how it reaches a project (`factory shipped`); step 3 of the order in the report of 5 Dec 2026 still stands.
- **The merge rule still refuses a session approval once the session has ended** (ADR-0013, point 4.4: "no end record of the session exists", and the time of the check before `valid_until`), also when the end record was written after the approval. That is the accepted text: an approval of a session is merged while the session is open. The new end-record test therefore asserts the validity of the branch with the human's approval as the one that counts, not that the session approval still counts.
- Nothing was pushed, nothing was run against GitHub beyond the fetch of the owner's branch without credentials, no key of the human was used: throwaway keys in temporary folders only.

## Checks

All in a container of the agent's own, built from `.devcontainer/Dockerfile` (image `factory-agent-own:a1`, Python 3.12.16, the package installed in a virtual environment). Nothing was installed on the machine of the human.

| Check | Real output |
| --- | --- |
| targeted run (`test_merge_rule_sessions.py`, `test_session.py`, `test_merge_rule.py`, `test_cli.py`, `test_decision_route.py`), first tree | `3 failed, 196 passed in 397.71s`: the refusal test of `session open` expected `gate_without_sessions` from the shipped gate, which knows sessions since the owner's commit (the test takes the gate of before now); the new session test expected `approve change` to fail after the close, but without a key file the command signs with the human key as designed (it asserts `no_session` with `--session` now); the route test expected two reasons in `ended` after `valid_until` with the count used up, the count being none now |
| the three again, with `test_session.py` and `test_merge_rule_sessions.py` whole | `59 passed in 149.62s`, exit 0 |
| whole suite, final tree (`python -m pytest -q`, every folder of `tests`, integration deselected) | `1518 passed, 15 skipped, 42 deselected in 865.82s (0:14:25)`, exit 0 |
| `actionlint .github/workflows/*.yml` | `actionlint ok` (no finding), exit 0 |
| `tools/check_protected_files.py origin/main HEAD` | `protected-files: 1 finding(s). Only the owner makes these changes, in his own commits.`, exit 1: the finding is `docs/03-architecture/adr/ADR-0013-session-key.md:3: adds a status line "accepted"`, the owner's own commit `2f56617`, which lies between `origin/main` and this branch; nothing of this commit touches a protected file: `tools/check_protected_files.py origin/wp/gate-sessions <this tree>` gives `protected-files: no finding.`, exit 0 |
| `tools/make_gate_script.py --check`, `tools/check_packages.py` | `ok`, `ok`, exit 0 |
| delete pass over the diff | done |

## Diff size

Against `origin/wp/gate-sessions` (`git diff --stat -M`): 10 files changed, about 215 insertions(+) and 140 deletions(-); the rename of the test file counts for 186 of the changed lines (the fixture and the first test rewritten, the rest unchanged), this report for 90 of the insertions. The code of the fix is 19 lines in `session.py` and `commands.py`.

## Handover

The branch is `wp/gate-sessions`, on top of `origin/wp/gate-sessions` (`16d742c`). The bundle `C:\factory-handover\wp-gate-sessions.bundle` holds the one commit. In the owner's own clone:

```
git fetch C:\factory-handover\wp-gate-sessions.bundle wp/gate-sessions
git switch wp/gate-sessions
git merge --ff-only FETCH_HEAD
git push origin wp/gate-sessions
```

Then a pull request from `wp/gate-sessions` to `main`, with this report as its description.
