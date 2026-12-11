# Report: step B.2, from an intent to a draft (RC-013, ADR-0016)

Branch `wp/b2-intent` from `origin/main` (f505fda), 11 Dec 2026. Code, tests and documents; nothing pushed, nothing called on GitHub. Tests only in the agent's container with temporary repositories, a fake of GitHub and a fake of the drafting agent. The owner was away: every open point is written here, not asked.

## 1. Read this first

1. **Gate passed:** RC-013 is approved on `main` (changes.md, Mazen Khamis, 10 Dec 2026) and ADR-0016 is accepted (10 Dec 2026). Built is what the row of RC-013 words; where ADR-0016 or the RC-013 draft differ from the row, the row decided (section 3).
2. **Five commits, one per item:** the requirement rows; the drafting job (`factory-draft.yml`, `draft_job.py`, shipped); `factory intent`; `factory approve task --from`; init, doctor, documents and this report.
3. **Your acceptance needs two steps on `trusscalc` first** (section 4): the two new shipped files by the procedure of ADR-0008, and the event policy of Actions for `factory-draft.yml`, which `factory init` adds after one confirmation.
4. **Two deviations you should know:** the passphrase of the human key is asked twice in `approve task --from` (the owner commit and the approval); and the drafting job reads two commits, the default branch at the base and the draft branch at its head, where the second differs from the first only in the intent folder (section 3).
5. **Open questions** are section 5.

## 2. What was built, and how to run it

```
factory intent TASK-0007 "Report the axial force of every member as a list."   # the intent, the questions
factory intent TASK-0007 --answers answers.md                                   # the answers, then the draft
factory intent TASK-0007 --reject --reason "Too wide: one member only."         # optional, at most three drafts
factory approve task TASK-0007 --from draft/TASK-0007                           # merge as owner change and sign, once
factory run TASK-0007
```

- **`factory intent`** (`src/factory/draft.py`, `commands.intent`): writes `.factory/intents/TASK-…/intent.md` (header: created, base, requirement, model; then the text as typed) on the branch `draft/TASK-…`, in commits signed with the recording key and pushed; dispatches `factory-draft.yml` with the task, the draft commit, the phase, the requirement, the model and the limits; waits; applies the patch of the job as one signed commit after its own cut to the paths of the phase; shows the questions, or the files of the draft, and names the next step. `--answers FILE` writes `answers.md` verbatim and runs the phase `draft`. `--reject --reason` appends to `rejected.md`, takes the draft off the branch and drafts again; the fourth draft is refused and the branch named. Without text the command shows the state and continues a job that is due. Nothing of the records branch is touched; `factory run` for the task is refused as for every task without approved states.
- **The drafting job** (`src/factory/project_files/.github/workflows/factory-draft.yml`, `.factory/agent/draft_job.py`): `contents: read`, `actions: read`, `workflow_dispatch` only, every action pinned as in the agent job. It checks out the default branch at `github.sha` (trusted) and the draft branch at the named commit (depth 20, no other ref). The step `check` refuses the run unless the draft commit descends from the trusted commit, every commit between them is signed with a key of the role `factory` on the list of signers of the trusted copy, the difference lies under `.factory/intents/TASK-…/` only, and `intent.md` names the trusted commit and the requirement of the job; then it writes the instruction from intent, questions, answers and rejected reasons and nothing else. The agent has file tools only and no Git folder. The patch is cut to `questions.md` (phase questions) or to `requirements/REQ-….yaml`, `tasks/TASK-….yaml` and `tests/acceptance/` (phase draft), scanned with Gitleaks, uploaded as `draft-package` with a report of numbers and names (`draft-report`). The job never reads the records branch, a task branch, a diff, a trace or a run.
- **`factory approve task TASK-… --from draft/TASK-…`** (`commands._approve_draft`): shows the files the draft changes and the four states it will approve; refuses, with nothing pushed, merged or signed, a base that moved, files outside the allowed set (the intent folder, the requirement and the task the draft adds, acceptance tests the task names and no other task names), and a requirement or task that does not fit its form. Then: one commit of the tree of the draft on top of `main`, signed with the human key, pushed as `owner/draft-TASK-…`; its pull request; the merge of ADR-0009 (`Merge.merge_owner_change`, asked again while a required check has not ended, up to 30 minutes); the local `main` brought to the merge; `approve_states` as the plain command does it; the draft branch deleted on the remote and here. The gate and its tests are unchanged.
- **Shipped and installed:** both new files lie under `src/factory/project_files/`, so `factory init` writes them (test_init: "Write 13 files") and `doctor` names a missing one. `github-and-ci.md` 7.3 gains the row of `factory-draft.yml` (`workflow_dispatch` only); `factory init` plans and creates that policy for an existing project; `doctor` reports a project without it.
- **Documents:** `command-line.md` (rows `factory intent` and `approve task --from`), `record-formats.md` (where the files of a draft live; section 5.1 with the form of `intent.md`), `github-and-ci.md` 7.3, `GLOSSARY.md` (draft, drafting agent, intent), the schemas `schemas/cli/intent.schema.json` and `approve-task.schema.json`.
- **Tests:** `tests/unit/test_intent.py` (10: FR-179, FR-180, SR-051, FR-030, SR-020), `tests/unit/test_draft_job.py` (18: IR-031, SR-051, SR-007, SR-008, SR-021, SR-001), the fakes `tests/helpers/fake_draft.py`; counts adjusted in the tests of init and of the event policy.

## 3. Decisions, and where the row decided against the drafts

- **The row over ADR-0016 and the RC-013 draft:** the intent is typed on the command line only (no field of the command center, no inbox item of a draft); one task per intent (no plan); one approval with `--from`; option A. Option D of ADR-0016 (a second model for the tests) is not built; `--model` names the model of the drafting agent, and the draft of the task names the same model for the coding agent unless the intent says otherwise.
- **The intent lives in a folder** `.factory/intents/TASK-…/` (as the RC-013 draft words FR-179), not in one file `.factory/intents/TASK-….md` (as the flow table of ADR-0016 shows); the folder holds the questions, the answers and the reasons beside the intent.
- **The job reads two commits, not one.** The row says the drafting agent "reads the default branch at one commit and nothing else". The intent, the answers and the reasons live on the draft branch, so the job checks out that branch at one commit as well and proves in its first step that it is the trusted commit plus the intent folder, in signed commits. That is the reading the row means; IR-031 words it so.
- **The passphrase twice.** `approve task --from` signs the owner commit and then the approval record with the human key; ssh-keygen asks the passphrase for each. ADR-0016 says "the human key once" (K1). One passphrase for both would need an agent that holds the key for minutes, which SR-006 and the doctor check "no key in an ssh-agent" speak against. Left as two; the owner may decide otherwise.
- **`factory intent` signs with the recording key**, not the human key: nothing on the draft branch is in force, and the job of the core is to record and to relay. The answers of the human are therefore in a commit of the core, verbatim, named "Answers for TASK-…".
- **Drafts are no records.** The records branch has fixed kinds; an unknown path makes it invalid and the gate reads it. The draft branch is outside both, as RC-013 asks ("nothing of the gate reads").
- **The limits of the drafting job are constants of the core** (40 turns, 20 minutes a phase, job 30 minutes): open point 7 of the RC-013 draft asked whether limits come from the frame; the row does not decide it. The limits of the task itself are proposed by the drafting agent inside the form of the task.
- **A rejected draft is taken off the branch** in the same commit that records the reason, so that the next job sees the trusted commit plus the intent folder; the rejected draft stays in the history of the branch.
- **The approval set of `--from`** follows FR-180 as worded: acceptance tests of another task (named by its `acceptance_tests` or `test_support` at the head of `main`) refuse the draft (AT-2 of ADR-0016).
- **Two runs of one draft commit** (two `factory intent` at once) carry the same run name; the concurrency group serialises them and the core follows the newest completed run. Not refused, as the agent job refuses a duplicate; noted as a gap.
- **`GhPlatform`** of the adapter `claude-code` gained the keyword arguments `workflow` and `title`, so the drafting job is dispatched and found the same way as the agent job (`gh workflow run`, `display_title`), with no second implementation.

## 4. The owner's acceptance steps

1. **Bring the two shipped files to `trusscalc`** by ADR-0008, point 5 (github-and-ci.md, 8.6), from the merge commit of this branch: note the head of `main` before; lift "Do not allow bypassing" for minutes; one commit signed with the human key that adds exactly `.github/workflows/factory-draft.yml` and `.factory/agent/draft_job.py` as this branch ships them; set the rule again; `factory shipped --before <head before> --factory <merge commit>` must end with 0. The frame state does not change (it covers the frame and the list of signers), so no new approval of states is needed for that commit.
2. **The event policy:** `factory init` in the clone of `trusscalc` plans "github event policy" for `.github/workflows/factory-draft.yml` (`workflow_dispatch`, actor the owner) and creates it after one confirmation; or by hand under Settings → Actions → Policies, as the row of 7.3 says. `factory doctor` must then show "rules of the project (github-and-ci.md, 8.3)" ok. Until then `doctor` and every start report the missing policy.
3. **The secret** `CLAUDE_CODE_OAUTH_TOKEN` of the agent job is the one the drafting job uses; nothing to add.
4. **One intent to a merged change** (AT-5 of ADR-0016), with the next free task identifier of `trusscalc`: `factory intent TASK-00NN "…"` (one paragraph for a small change), read the questions, write the answers to a file, `factory intent TASK-00NN --answers answers.md`, read the draft on `draft/TASK-00NN` (`git show draft/TASK-00NN:tasks/TASK-00NN.yaml`), `factory approve task TASK-00NN --from draft/TASK-00NN` (two passphrases), `factory run TASK-00NN`, `factory approve change`, `factory merge`. Note the minutes and the steps for K1 and K2 of the baseline, and whether the draft needed a rejection.
5. **Verification record:** VR for RC-013 with the findings of step 4; the rows FR-179, FR-180, IR-031, SR-051 are in state active and wait for `verification.md`.

## 5. Open questions

1. Two passphrases in `approve task --from` (section 3), or one way to sign both with one?
2. Should the command center show the drafts (the flow table of ADR-0016 names it; the row keeps the command center read-only and says nothing of reading drafts)? Nothing was built for it; `factory intent TASK-…` shows the state.
3. The limits of the drafting job as constants of the core, or a setting of the frame?
4. `--model` default `claude-sonnet-5-5` for the drafting agent: the right default?
5. Should a draft whose base moved be re-based by the core (a new intent commit on the new head) instead of refused with the advice to delete the branch and write the intent again?

## 6. Checks, with their output

- Full unit suite in the agent's container (`.devcontainer/Dockerfile`), on the tree of each commit: item 1 `1608 passed, 15 skipped in 884.33s`; item 3 `1624 passed, 15 skipped in 918.16s`; item 2 `1632 passed, 15 skipped in 922.46s`; item 4 `1637 passed, 15 skipped in 1038.57s`; item 5 `1638 passed, 15 skipped in 1045.44s`.
- `actionlint -shellcheck= -pyflakes=` on `src/factory/project_files/.github/workflows/factory-draft.yml`: no finding (and `tests/unit/test_project_files.py` runs it on every shipped workflow).
- `tools/make_gate_script.py --check`: `ok`. `tools/check_packages.py`: `ok`.
- `python -I tools/check_protected_files.py origin/main HEAD` on Windows after every commit: `protected-files: no finding.`
- `flake8 --select F` over the new modules and tests: clean.
- The tests of the gate (`merge_rule.py`, `approval_gate.py`, their tests) are not in the diff.

## 7. Diff size

28 files changed, 2064 insertions(+), 37 deletions(-) over the five commits, this report and the log row aside. Over 400 lines because the package builds three commands and a job with its tests; the brief asked for one branch with five commits.
