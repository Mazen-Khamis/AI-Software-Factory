# KPI Baseline at the End of Stage A.1 (v0.2.0), for Stage B

Status: **draft, not reviewed.** 8 Dec 2026, written by a coding agent from a task of the human. Every number here comes from the repository, from the records of `trusscalc` (read from a public clone without a login) or from the verification records; its source is named next to it. Where the repository holds no number, the place is marked **[blank: owner]** and left empty: nothing here is estimated by the agent. The one estimate in this document is the human's own (section 3.3) and is marked as such.

Stage B is measured by the four indicators the human chose:

| KPI | Indicator | Baseline value found | Blanks |
| --- | --- | --- | --- |
| K1 | interventions of the human per accepted change | 7 steps for the one change made in a session (TASK-0004, the reading of the diff among them), 5 steps for a change of stage A without a session (TASK-0001, TASK-0003: 4 commands and the reading); for the factory itself at least 8 steps of the human per merged work package | none in the counts; the rule of what counts is section 1 |
| K2 | active time of the human per accepted change | not in the repository; elapsed times from the records: 14 min 31 s from the approval of the states of TASK-0004 to its merge, 6 min 24 s and 7 min 15 s for TASK-0001 and TASK-0003 | every active minute |
| K3 | setup time of a project | not in the repository; the steps: 12 by hand over 18 sections of the guide (VR-013) against 2 runs of one command with one confirmation per change and 3 steps that stay by hand (VR-016) | the minutes of both |
| K4 | share of tasks completed autonomously | `trusscalc`: 3 of 4 tasks merged; 3 of 5 runs completed and 2 failed at the turn limit, both of the one task that was written to fail; 3 of 3 runs of the real tasks ended in passed evidence without a human step between start and evidence | none; the rule of what counts is section 1 |

## 1. Rules of counting, proposed

The human did not define the units; the counts below follow these rules, which the human may change, after which the counts are recomputed.

- **An intervention** is one action the human performs: a command typed, a passphrase typed, a click confirmed in the command center, a reading of a diff or a report, a setting changed on GitHub, a file written. Waiting is not an intervention. A command that asks a passphrase counts as two (the command and the passphrase), because the second is what a session removes.
- **An accepted change** is a change of a task that was merged with passed evidence and an approval (record formats, rule for a merge). For the factory itself, a work package merged into `main`.
- **Active time** is the time the human attends to the factory: typing, reading, deciding. Elapsed time is the time between two records; it bounds the active time from above and is given where the records allow it.
- **Setup** is everything from an empty repository to `factory doctor` passing (github-and-ci.md, 8.1 and 8.3), without the creation of the keys and of the repository, which both ways share.
- **A task completed autonomously** is a task whose run went from `factory run` to passed evidence with no action of the human between; **a task accepted** is one whose change was merged. Both are counted per task and per run.

## 2. K1: interventions of the human per accepted change

### 2.1 One accepted change of a project: TASK-0004 of `trusscalc` (VR-015, 6 Dec 2026)

Times are UTC from the records (`created`) and the commits of `trusscalc`; the steps between the records are those the command line and VR-015 name. Source: the records branch of `trusscalc`, `main` of `trusscalc`, VR-015, the report `2026-12-06-rc005-first-session.md`.

**Before the approval of the task** (the human wrote the requirement and the task; counted apart, because stage B.2 wants an agent to draft them):

| Time | Step of the human | Kind |
| --- | --- | --- |
| 21:27:04 | write and sign the policy `.factory/policy.yaml` on an owner branch, push, pull request #6, wait for the two checks, `factory merge owner` (merged 21:28:33) | 5 or more interventions, once per project |
| 21:33:36 | write REQ-0003, TASK-0004 and its acceptance tests, commit signed with the human key (passphrase), push the owner branch, pull request #7, wait for the two checks, `factory merge owner` (merged 21:35:26) | 6 or more interventions |

**From approving the task to closing the session:**

| No. | Time | Step of the human | Command or control | Passphrase |
| --- | --- | --- | --- | --- |
| 1 | 21:36:31 | approve the four states of TASK-0004 | `factory approve task TASK-0004` | yes |
| 2 | 21:37:17 | start the run | `factory run TASK-0004` (recording key; the run took 37 s, the evidence came at 21:39:29) | no |
| 3 | after 21:39:29 | read the diff of the change: one file, 37 lines added, 4 changed (VR-015) | the pull request or the inspector | no |
| 4 | 21:42:58 | open a session | `factory session open` | yes, once |
| 5 | 21:49:15 | approve the change | a click on `Approve` in the command center with its dialog confirmed (VR-017), or `factory approve change --session`; the record does not say which (VR-015) | no |
| 6 | 21:51:02 | merge | `factory merge RUN-20261206T213717Z-6b8a9b` (recording key) | no |
| 7 | 21:51:47 | close the session | `factory session close` | no |

**Count:** 7 interventions, of which 2 passphrases; 5 commands, 1 reading, 1 click or command. Elapsed from step 1 to step 6: 14 min 31 s; to step 7: 15 min 16 s. Of the elapsed time, about 2 min were the run and its verification (21:37:17 to 21:39:29) and 6 min 17 s lay between the opening of the session and the approval, which VR-015 does not explain; the reading of the diff falls somewhere in it.

### 2.2 Two accepted changes of stage A without a session: TASK-0001 and TASK-0003 (29 Nov 2026)

Source: the records of `trusscalc`; VR-014.

| Step | TASK-0001 | TASK-0003 | Passphrase |
| --- | --- | --- | --- |
| approve the states | 18:21:56 | 23:35:29 | yes |
| start the run | 18:22:26 (completed 18:23:35) | 23:36:32 (completed 23:37:32) | no |
| read the diff; for TASK-0003 "checked by an independent calculation" (VR-014) | – | – | no |
| approve the change | 18:27:09 | 23:41:28 | yes |
| merge | 18:28:20 (pull request #3) | 23:42:44 (pull request #5) | no |

**Count:** 4 commands and 1 reading, of which 2 passphrases; elapsed 6 min 24 s and 7 min 15 s from the approval of the states to the merge. The session of TASK-0004 added three steps (open, click, close) and removed one passphrase per change; with ten changes in one session the arithmetic turns around (one passphrase for the session instead of one per change). One session with one change, as on 6 Dec, is the worst case for K1.

### 2.3 One work package of the factory itself: `wp/a1-init-polish` (8 Dec 2026, pull request #62)

Source: the report `2026-12-08-init-polish/report.md`, section "Handover"; the history of `origin/main`; the brief of the human for `wp/adr-agent-push` (8 Dec 2026). The agent writes the bundle; everything below is the human.

| No. | Step of the human | Where |
| --- | --- | --- |
| 1 | `git fetch C:\factory-handover\wp-a1-init-polish.bundle wp/a1-init-polish:wp/a1-init-polish` | the human's clone |
| 2 | `git switch wp/a1-init-polish` | the human's clone |
| 3 | `git push -u origin wp/a1-init-polish` | the human's clone |
| 4 | open the pull request, with the report as its description | GitHub |
| 5 | wait for `tests` (about 13 to 15 minutes) and `protected-files`, read their result | GitHub |
| 6 | read the diff and the report | GitHub or the clone |
| 7 | merge (merge commit `c4475b1`, 19:33 local time) | GitHub |
| 8 | `git switch main`, `git pull` in the human's clone, and in the environment `pip install -e` when `pyproject.toml` changed | the human's clone |
| then | the owner texts the package asked for: here the acceptance VR-016 and its findings, written in `verification.md` on an owner branch, pull request #64, merged 21:25 | the human's clone, GitHub |

**Count:** at least 8 interventions per merged work package, before any owner text. The owner texts of a package (an approval row, a verification record, an accepted decision record) are a pull request of their own: 3 such pull requests in December (#58, #60, #64).

### 2.4 The bundles and the merges of December

Source: the files of `C:\factory-handover` (read, not changed), `git log --first-parent origin/main --since=2026-12-01` on 8 Dec 2026 at 23:00.

| What | Count | Notes |
| --- | --- | --- |
| bundles in `C:\factory-handover` | 11 | 5 to 8 Dec 2026: `wp-doctor`, `wp-rc005-session`, `wp-rc005-click`, `wp-gate-sessions`, `wp-owner-key-rotation`, `wp-a1-cleanup`, `wp-a1-init-local`, `wp-a1-init-github`, `wp-a1-init-fresh-fix`, `wp-a1-init-polish`, `wp-release-v0.2`; 10 of them are named in reports. Before 5 Dec the agent worked under the human's user and the human fetched from its clone directly |
| merges into `main` | 25 | 1 to 8 Dec 2026 |
| of them from a `wp/*` branch | 17 | work packages of the agent |
| of them from an `owner/*` branch | 3 | owner texts: #58, #60, #64 |
| other | 5 | branches of other names, 3 and 4 Dec |
| commits of the human directly on `main`, outside a pull request | 7 | 3 to 6 Dec: approvals, acceptances, a correction of `AGENTS.md`, RC rows |
| commits by the agent's own user since it exists | 35 | 5 Dec 22:18 to 8 Dec 2026; 8 by the human in the same time |

**The human's own estimate** of the time per bundle, from the brief of 8 Dec 2026: 10 to 15 minutes each, so about two to three hours for the 11 bundles. Not measured: **[blank: owner]** minutes per bundle, measured on the next three packages.

## 3. K2: active time of the human per accepted change

The repository holds no clock of the human: no record says when the human started to read and when the human stopped. FR-145 ("the active human time and the lead time per change must be recorded") is approved for stage D and not built. What the repository gives is elapsed time between records (section 2); it bounds the active time from above and says nothing about attention.

| Change | Elapsed, first record of the human to the merge | Active time |
| --- | --- | --- |
| TASK-0001 (29 Nov) | 6 min 24 s | **[blank: owner]** |
| TASK-0003 (29 Nov) | 7 min 15 s | **[blank: owner]** |
| TASK-0004 (6 Dec, in a session) | 14 min 31 s (15 min 16 s to the close of the session) | **[blank: owner]** |
| the owner change of REQ-0003 and TASK-0004 (writing the requirement, the task and the tests) | 1 min 50 s from the commit to the merge; the writing before the commit is not in any record | **[blank: owner]** |
| one work package of the factory (section 2.3) | from the bundle to the merge, for `wp/a1-init-polish`: bundle 18:32, merge 19:33 local time, 61 min elapsed, of which about 15 min were CI | **[blank: owner]** |

**Proposed for stage B:** the time is written down by the human at the two ends of each attended step, in a table of this document, for the first ten changes of stage B; the records give the elapsed time for free. Whether FR-145 moves forward from stage D is the human's to decide; a timer in the command center would be a change of the read-only boundary and is not proposed here.

## 4. K3: setup time of a project

### 4.1 Stage A by hand (VR-013, 29 Nov 2026)

Source: VR-013; [integration-setup.md](../04-engineering-process/integration-setup.md), sections 0 to 5, 10 and 12; github-and-ci.md, 8.1; the first commit of `trusscalc` (`0fe4b7b`, 16:49:06 local time). The guide has 18 numbered sections; the setup of a project uses these:

| No. | Step | Guide |
| --- | --- | --- |
| 1 | create the repository with the default branch `main` | 8.1, step 1 |
| 2 | add the public human key to the account as a signing key | 8.1, step 2 |
| 3 | copy the files of the factory into the clone: frame, list of signers, gate script, the three workflows, `make_result.py` | section 1 |
| 4 | check the encoding of the copied files on Windows | section 2 |
| 5 | one commit on `main`, signed with the human key (passphrase), and push | section 3 |
| 6 | the records branch: an orphan branch, seven Git commands, the first commit signed with the recording key, push | section 4 |
| 7 | open and close a first pull request so that `verify-trusted` and `approval-gate` have run once (VR-013: "both checks ran once on setup PR #1 (closed, not merged)") | section 12 |
| 8 | the protection rule of `main` in the browser: pull request required, the two checks required, strict, admins included, no force push, no deletion | section 12 |
| 9 | the ruleset `records` of `factory-records` | 7.2 |
| 10 | the settings of Actions: default permissions read, no approval of pull requests by Actions, fork approval, allowed actions pinned; secret scanning and push protection; the event policy with its three rows | 7.3 |
| 11 | the secret `CLAUDE_CODE_OAUTH_TOKEN` | 8.1, step 5 |
| 12 | `factory doctor`: 9 of 9 checks | 8.3 |

**Count:** 12 steps, 2 signed commits with 2 keys, 4 groups of settings in the browser (factory-init.md, section 1, says the same). Time: **[blank: owner]**; the records give the commit of step 5 at 16:49 and the records branch at 16:51 local time, nothing for the browser.

### 4.2 `factory init` (VR-016, 8 Dec 2026, repository `factory-init-test`)

Source: VR-016; the report `2026-12-08-init-github/report.md`; command-line.md, row `factory init`.

| No. | Step | By |
| --- | --- | --- |
| 1 | create the repository with a README | the human, by hand (creating repositories is deferred, RC-010) |
| 2 | add the public human key to the account as a signing key | the human, by hand |
| 3 | `factory init --dry-run`: the plan, 17 open steps | the human reads |
| 4 | `factory init --agent claude-code`, first run: the files (11 written and staged after one confirmation), the signed commit (passphrase), the push, the records branch, the ruleset of `factory-records`, fork approval, allowed actions, the event policy, each after one confirmation; the protection of `main` waits until the two workflows have run once | one command, about 8 confirmations |
| 5 | a pull request so that the workflows run once (VR-016: pull request #1 with the label `factory-recheck`, both red as expected, closed unmerged) | the human, by hand, or the next run of `init` |
| 6 | `factory init --agent claude-code`, second run: the protection of `main`, read back; READY | one command, 1 confirmation |
| 7 | the secret `CLAUDE_CODE_OAUTH_TOKEN` | the human, by hand (keys and secrets are not made by the tool, README) |
| 8 | `factory doctor`: all ok; `factory init` repeated: READY, no question | the human reads |

**Count:** 2 runs of one command with about 9 confirmations in all (the test of the report stops after each of its twelve confirmations on a fresh repository; VR-016 does not count them), 3 steps by hand (repository, signing key, secret), 2 readings. Time: **[blank: owner]**; the commit `cda26db` of the first run and the time of READY are in the repository `factory-init-test`, which was not read here.

### 4.3 Comparison

| | By hand (VR-013) | `factory init` (VR-016) |
| --- | --- | --- |
| steps of the human | 12 | 3 by hand, 2 runs of one command, 2 readings |
| settings typed in the browser | 4 groups, about 20 fields | 0 (every item sent after a confirmation and read back) |
| signed commits typed | 2 | 1 (the records branch is made by the command with the recording key) |
| checks that the result is the baseline | `factory doctor` at the end | after every change, read back; `doctor` at the end |
| known errors of the way | the encoding of copied files on Windows, a rule that could not name a check before the workflows ran (factory-init.md, section 1) | the two findings of VR-016 fixed before the run; four findings for later, fixed in `wp/a1-init-polish` |
| minutes | **[blank: owner]** | **[blank: owner]** |

## 5. K4: share of tasks completed autonomously

Source: the records branch of `trusscalc` as of 8 Dec 2026 (28 commits, 37 files), `main` of `trusscalc`, VR-014, VR-015.

### 5.1 `trusscalc`

| Task | Requirement | Limits | Runs | Outcome of each run | Evidence | Approval of the change | Merged |
| --- | --- | --- | --- | --- | --- | --- | --- |
| TASK-0001 | REQ-0001 | 15 min, 25 turns, 3 runs | 1 | completed (29 Nov 18:23) | passed | human key (18:27) | yes, #3 (`3b0957e`) |
| TASK-0002 | REQ-0001 | 10 min, **1 turn**, 1 run | 2 | failed, `turn_limit` (18:34); failed, `turn_limit` (23:44) | none | none | no; two blockers, both decided `abandon` (29 Nov: "ends at its turn limit on purpose (stage A, criterion 2)"; 8 Dec: REQ-0001 is met by TASK-0001) |
| TASK-0003 | REQ-0002 | 15 min, 25 turns, 3 runs | 1 | completed (29 Nov 23:37) | passed | human key (23:41) | yes, #5 (`be383ea`) |
| TASK-0004 | REQ-0003 | 15 min, 25 turns, 3 runs | 1 | completed (6 Dec 21:38, 37 s) | passed | session key (21:49) | yes, #8 (`5bef5b4`) |

| Measure | Value |
| --- | --- |
| tasks | 4 |
| tasks whose change was merged | 3 of 4 (75 %) |
| tasks written to fail (TASK-0002, 1 turn, "a task that is to end in a recorded blocker") | 1 |
| tasks meant to be completed, completed and merged | 3 of 3 (100 %) |
| runs | 5 |
| runs completed with passed evidence | 3 of 5 (60 %); 3 of 3 runs of the tasks meant to be completed |
| runs that needed a human step between `factory run` and the evidence | 0 |
| runs failed | 2, both `turn_limit`, both TASK-0002 |
| blockers | 2; decisions 2, both `abandon`; no `retry` |
| rejections | 0 |
| evidence records | 3, all `passed`; no `failed` evidence in `trusscalc` |
| passed evidence that was not merged | 0 |
| merges by the core (`factory merge`) | 3; owner changes merged: 4 (#2, #4, #6, #7), one of them with GitHub's button (VR-014, OC-05) |
| time from `factory run` to passed evidence | TASK-0001: 2 min 52 s; TASK-0003: 3 min 4 s; TASK-0004: 2 min 12 s |

Every run that was meant to produce a change did so in one attempt and within its limits; every passed evidence was approved and merged. The share of 100 % rests on three tasks of one small project (`trusscalc`, the reference project of the one project type of CR-020), each with acceptance tests the human wrote and checked by hand or against an independent solution (VR-013, VR-014). It is the baseline, not a forecast.

### 5.2 The other projects of stage A, as the verification records say

Not read here: the repositories `factory-stage-a-agent` and `factory-stage-a-integration` were not cloned in this session. The rows say:

| Record | What it counts |
| --- | --- |
| VR-012 (`factory-stage-a-agent`, 29 Nov) | 15 runs read; a clean-up of 7 rejections and 3 decisions written by the human; one real run of TASK-0001 to passed evidence in about 4 min, approved and merged as pull request #8 |
| VR-014 (`factory-stage-a-integration`, 29 and 30 Nov) | 3 passes of TASK-0001 with the test adapter, the same four approved states, each run completed, evidence passed, approved, merged |

A count of tasks over all three projects needs the records of the two other repositories; **[blank: owner]** whether they are to be read for the baseline, or whether `trusscalc` alone is the reference, as CR-020 names it.

## 6. What the repository cannot give, and how stage B gets it

| Missing | Why | Proposed source in stage B |
| --- | --- | --- |
| active minutes of the human | no record carries the attention of the human; FR-145 is stage D | a table in this document for the first ten changes, filled by the human at each step; or FR-145 moved forward |
| whether an approval came from the click or from the terminal | the record does not say (VR-015) | open point of VR-015; a field of the approval would be a change of the record formats |
| the minutes of a setup | no time in VR-013 or VR-016 beyond the commits | the human notes start and end of the next `factory init` |
| the time the human reads a diff or a report | not recorded | the same table |
| the count of interventions per package, automatically | the bundle, the push and the pull request leave no trace in this repository besides the merge | ADR-0015 (proposed) would make the push and the pull request of the agent visible on GitHub with the agent's own identity, so that the human's steps per package shrink to reading and merging and can be counted from the pull request |

## 7. Blanks the human fills

1. Minutes per bundle for the next three packages (section 2.4); today only the human's estimate of 10 to 15 minutes exists.
2. Active minutes for TASK-0001, TASK-0003 and TASK-0004, as far as memory allows, and for the next ten changes as they happen (section 3).
3. Minutes of the setup of `trusscalc` by hand (29 Nov) and of `factory-init-test` with `factory init` (8 Dec), as far as memory allows (section 4).
4. Whether the two other repositories of stage A are read for K4, or `trusscalc` is the reference alone (section 5.2).
5. The rules of counting of section 1, confirmed or changed.

## Sources

`docs/02-requirements/verification.md`, VR-012 to VR-017; `docs/05-evaluation/reports/2026-12-06-rc005-first-session.md`, `2026-12-08-init-github/report.md`, `2026-12-08-init-polish/report.md`; `docs/releases/v0.2.0-report.md`; `docs/03-architecture/spec/command-line.md`; `docs/03-architecture/spec/factory-init.md`, section 1; `docs/04-engineering-process/integration-setup.md`; the records branch and `main` of `trusscalc` (public clone, 8 Dec 2026); the history of `origin/main` of this repository; the files of `C:\factory-handover`; the brief of the human of 8 Dec 2026 (the estimate of section 2.4).
