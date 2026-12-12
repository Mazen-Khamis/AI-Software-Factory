# Report: three findings of the first live use of B.2 (wp/b2-polish, RC-013)

Branch `wp/b2-polish` from `origin/main` at 375705c (the merge of PR #75). 12 Dec 2026. Three commits, one per finding of the owner's first live use of B.2 on `trusscalc`, TASK-0005; each with a regression test that failed before its fix. Nothing pushed, nothing called on GitHub; tests only in the agent's container, with temporary repositories and fakes.

## 1. Read this first

1. **Finding 1, draft validation.** The job now parses every YAML and JSON file the agent wrote and checks the requirement and the task against their forms before it packages; a draft that fails makes no package and the job ends with the file and the problem. The core checks the same again before it commits a patch: a draft that fails is never committed, whatever the job did. `factory intent` names the file and the problem; the same command drafts again.
2. **Finding 2, controlled redrafting.** After a rejection the job gives the agent the rejected draft as its starting point (its files, read at the commit `rejected.md` names), the reason as the change request, and the rule to keep everything the reason does not name; the agent lists its changes in `notes.md` of the intent folder. The core shows every difference of the new draft against the rejected one, file by file (adds, removes, changes, with line counts), and the notes. What was asked for and what was not is the human's call; the core only makes every change visible.
3. **Finding 3, two passphrases.** When the second signature fails after the merge, `approve task --from` now says that the draft is merged and names `factory approve task TASK-…` (without `--from`), which signs the approval. One signing step for both is not possible within ADR-0005 and ADR-0013 without a new dependency or an unlocked key: see section 3. ADR-0016 says "the human key once"; that wording is for the owner to settle.
4. **No accepted ADR, protected file or approval changed.** The specs `command-line.md` and `record-formats.md` describe the new behaviour, marked "12 Dec 2026, not reviewed".
5. **Whole suite as CI runs it before every commit:** see section 5.

## 2. Root cause, change, tests, per finding

### Finding 1: an unquoted `: ` reached the draft branch

- **Root cause.** The job cut the patch to the allowed paths and scanned it for secrets, and the core applied it after checking the paths; neither parsed the files. The first reader of the YAML was `approve task --from` (`approval_problems`, FR-180).
- **Change.** `draft_job.py` gains `draft_problems(project, inputs, files)`: for the draft phase, every changed `.yaml`/`.yml`/`.json` file must parse; the requirement and the task must be present, fit their form (`form_problem` with `OWNER_SCHEMAS` of the shipped gate script `.factory/gate/approval_gate.py`, the one implementation of the forms) and carry the identifier of their name. `agent_job.make_package` takes `problems_of`, called with the changed files before anything is packaged; the coding agent's job passes nothing and is unchanged. `draft.py` gains `draft_problems(repo, tree, draft, changed)` for the core, with `read_requirement`/`read_task` (the schemas of `schemas/`) and a parse of every other YAML or JSON file; `apply_patch` refuses before it signs.
- **Tests.** `test_draft_job.py::test_no_package_for_a_draft_that_does_not_parse_or_fit_its_form_and_the_reason_names_the_file` (four cases: the owner's YAML shape, a task without `limits`, a JSON data file, a missing task); `test_intent.py::test_a_draft_whose_yaml_does_not_parse_is_not_committed_and_the_reason_names_the_file` (the core, with a fake job that does not judge). The existing approval test gained a draft branch written outside the core, so that the check of FR-180 at the approval stays covered.

### Finding 2: "change nothing else" got a rewritten draft

- **Root cause.** The rejection took the draft files off the branch and the next instruction held only the reasons; the agent wrote a new draft from the intent and the answers, with no copy of what it had written before.
- **Change.** `draft_job.py`: `rejected_draft` reads the last entry of `rejected.md` (number, reason, commit) and the files of that draft at that commit, a commit of the branch the check has verified; `redraft_rules` puts them into the instruction: the reason as the change request, "start from draft N, whose files follow", "keep everything the reason does not name as it is", "write every file again, add, rename or remove a file only if the reason asks for it", and a section `## Draft N+1` in `notes.md` with one line per change. The allowed paths of the draft phase gain `.factory/intents/TASK-…/notes.md` (job and core). `draft.py`: `rejected_head`, `redraft_changes` (`git diff --name-status` and `--numstat` of the draft paths between the rejected commit and the head). `commands.py`: `_show_redraft` prints the comparison and the notes with the result; `redraft_changes` is in the JSON data.
- **Detection of changes the reason did not ask for.** Neither the job nor the core can decide that: the reason is natural language. What fits the architecture is to make every change visible where the human decides, with the agent's own account beside it, and to leave the verdict to the rejection or approval that follows. A rule such as "a redraft may remove no file unless the reason names it" would be a guess at the reason's meaning and was not built.
- **Tests.** `test_draft_job.py::test_the_instruction_of_a_redraft_starts_from_the_rejected_draft_with_the_reason_as_the_change_request`; `test_intent.py::test_a_redraft_is_compared_with_the_rejected_draft_file_by_file_and_the_notes_of_the_agent_are_shown` (a fake agent that renames a data file and drops the old one: the output names `removes`, `adds`, `changes` with counts, and the notes).

### Finding 3: the second passphrase fails and the merge is not mentioned

- **Root cause.** `_approve_draft` signed the owner commit, merged, then called `approve_states`; a `WriteRefused` from the second signature left the function and was reported as "the record was not signed, and nothing was written", which was true of the record and wrong about the merge.
- **Change.** `_sign_merged_draft`: once `main` holds the draft, the draft branch is deleted and the approval signed; `WriteRefused` and `RecordsInvalid` become `merged_not_signed` ("merged: main is at … with the draft of TASK-…, but the approval of its states was not signed: …") with the next command `factory approve task TASK-…`; `PushFailed` says that the approval is written and not pushed, with the same next command (the plain command pushes what is ahead). The success message is unchanged in meaning.
- **Tests.** `test_intent.py::test_when_the_second_signature_fails_the_message_says_the_draft_is_merged_and_names_the_plain_approval`: the records branch refuses the first write once; the plain approval then signs.

## 3. One signing step for both? No, not within the ADRs in force

- The owner commit is an owner change and the approval of states is a record; both must be signed with the human key, and the key is "protected by a passphrase and not held unlocked by a key agent" (ADR-0005, point 2), "never unlocked: not held by a key agent, not kept decrypted" (ADR-0013, points 1 and 3, which also exclude the session key for states and owner changes). Each `ssh-keygen` call reads the key file anew, so two signatures are two passphrases.
- What would give one passphrase, and why none was built: a key agent (`ssh-agent`, part of OpenSSH) is excluded by both ADRs; a decrypted copy of the key is excluded by ADR-0013; signing in Python without `ssh-keygen` needs bcrypt-pbkdf and AES, a new dependency; signing both payloads in one `ssh-keygen -Y sign` call (it takes several files) would mean building both commit objects before the merge and placing the signed approval commit after it, which signs an approval before the merge it depends on exists and rewrites the write path of the records branch (ADR-0006) — a traceability change that needs an ADR.
- ADR-0016, step 6, says "the human key once". As built, the command asks the passphrase twice. The owner decides: amend ADR-0016's wording (two signatures, one command), or decide on a mechanism in a new ADR.

## 4. Open for the owner

1. ADR-0016 wording "the human key once" (section 3).
2. Should rejected drafts stay readable after the approval? The owner commit carries the tree of the draft only; the history of the draft branch, with the rejected drafts, is deleted with the branch. `notes.md` keeps the agent's account of each redraft on `main`; the rejected files themselves are gone.
3. Should the redraft also be refused by the core when it removes a file of the rejected draft the reason does not name (a rule, not a judgement)? Not built: see section 2, finding 2.
4. The job's `draft_problems` reads the forms from the gate script `.factory/gate/approval_gate.py`; the support test now allows that import and PyYAML. Projects get the new scripts with the next update of their shipped files (`factory doctor` names a stale one).

## 5. Checks, with their output

Whole suite in the agent's container, as CI runs it (`.github/workflows/tests.yml`: `python -m pytest --junitxml=reports/junit.xml` from the root; `pyproject.toml` adds `--strict-markers -m 'not integration'`, so `tests/unit`, `tests/conformance` and `tests/security` run and the 42 integration tests are deselected), run as `PATH=/home/vscode/.venv/bin:$PATH python -m pytest --junitxml=reports/junit.xml` before each commit:

| Before commit | Result |
| --- | --- |
| 1 (finding 1) | `1727 passed, 15 skipped, 42 deselected in 909.85s (0:15:09)`, exit 0 |
| 2 (finding 2) | `1729 passed, 15 skipped, 42 deselected in 906.92s (0:15:06)`, exit 0 |
| 3 (finding 3) | `1730 passed, 15 skipped, 42 deselected in 910.87s (0:15:10)`, exit 0 |

- Each regression test was run against the source before its fix and failed: the five tests of finding 1 (`5 failed, 1 passed`), the two of finding 2 and the one of finding 3 (`3 failed`).
- `flake8 --select F` on the changed modules, scripts and tests: clean.
- `python -I tools/check_protected_files.py origin/main HEAD` before each commit: `protected-files: no finding.`
- `python -I tools/make_gate_script.py --check`: `ok`. `tools/check_packages.py` (in the container): `ok`. No workflow file changed, so actionlint is unaffected.
- `tools/make_cli_schemas.py schemas/cli` regenerated `intent.schema.json` for the field `redraft_changes`.
- An automated security review of the first commit flagged that the job's reason could carry the model's text (a YAML error message quotes the line); fixed in the same branch before the commit was final: the reason names the path, the kind of problem and line and column only, is truncated to `ERROR_TEXT_LIMIT`, and is built after the secret scan.

## 6. Diff size

`10 files changed, 380 insertions(+), 33 deletions(-)` for code, tests, tools, schemas and specs (`git diff --shortstat origin/main`), plus the report, its index row and the log row. 413 changed lines, slightly above the guide of about 400: three findings, each with its regression tests and its sentence in the two specifications; splitting them would have meant three pull requests for one night's findings.
