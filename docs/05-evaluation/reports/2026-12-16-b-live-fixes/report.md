# Report: wp/b-live-fixes

Work package of 16 Dec 2026, from `main` at `f595116`. Branch `wp/b-live-fixes`, draft pull request https://github.com/Mazen-Khamis/AI-Software-Factory/pull/117. Three defects the live acceptance on trusscalc of 16 Dec 2026 found and reproduced; no requirement or decision record changes.

## 1. Read first

1. **The verification result now follows pytest.** The shipped workflow `verify-trusted` ran pytest through `xargs`, which exits 123 when its command exits 1 to 125, so a run with one failing test (pytest 1) was read as "not executable" and raised the blocker `verification_not_executable` instead of a correction attempt (TASK-0008, pull request 16 of trusscalc). The step now reads the NUL-separated list into a bash array and calls pytest directly. A project takes the fix with the next change of its default branch that ships the workflow, as the protected content rule says; a project already set up does not change by itself.
2. **A finding without a path conforms again.** `findings.items.path` of the review record was `oneOf [pattern, const "none"]`; `none` matches the pattern too, so `oneOf` refused it (RR-20261215T234306Z-dbbe19, RR-20261215T234600Z-aa599a). It is `anyOf` now. No other schema has such an overlap (section 3).
3. **A review that fails its form gets the corrective retry too.** The form check of the record ran after the retry; it is part of the problem sent back to the model now, and the record is still checked before anything is written.
4. Nothing was approved, marked ready or merged. `approvals.md`, `verification.md` and every accepted decision record are untouched. The change to the workflow file lies under `src/factory/project_files/`, which the push rule allows; the factory's own workflows under `.github/workflows/` are unchanged.
5. Run everything with `python -m pytest tests/unit -n 6` in the container of `.devcontainer/Dockerfile`.

## 2. What was built

| Item | Where | Test |
|---|---|---|
| The step `Copy the approved tests over the candidate and run them` reads `acceptance-tests` with `mapfile -d '' -t` and calls `python -m pytest ... "${tests[@]}"`; `pytest-exit` holds pytest's own code | `src/factory/project_files/.github/workflows/verify-trusted.yml` | `test_project_files.py`: the step's script runs under bash against a stand-in `python` whose pytest exits 0, 1, 2 and 5; `pytest-exit` holds that code, the tests are passed one argument each (a path with a space kept whole), `--junitxml` points into `$WORK`; and no shipped `.yml`, `.py` or `.sh` nor any script under `tools/` pipes through `xargs` in a code line |
| `path` of a finding is `anyOf [pattern, const none]` | `tools/make_schemas.py`, `schemas/factory-review-1.schema.json` (regenerated) | `test_records.py`: the new valid example `review-path-none.yaml` loads; for every `oneOf` of every schema, every value a branch names outright (`const`, `enum`, null) is allowed by exactly one branch |
| `_review_problem` takes `review_of`, the review record the answer would be, and ends with `form_problem` of it; `_ask` sends that problem back once like every other; `_record` only writes | `src/factory/role_runs.py` | `test_roles.py`: a scripted adapter whose first answer fails the form (a patched `form_problem` stands in for the refused `none`) gets the correction `the review does not conform to its format: ...`, the second answer is written as the review, the role run is `completed` with `turns: 2` |

## 3. Decisions

- **No other `oneOf` is changed.** I listed every `oneOf` of every schema under `schemas/`, `schemas/cli/` and the command-center contract: all other constant branches (`not reported`, `none` beside a commit or run identifier, `not started`, `all`, null) are disjoint from their sibling pattern or type, and the two usage forms have different required fields. The CLI and command-center schemas already use `anyOf`. The new test guards every schema under `schemas/`, so a later overlap fails the suite.
- **`xargs` in a comment is allowed.** The workflow step keeps a two-line comment saying why pytest is called directly; the test looks at code lines only.
- **The review's `created` stays the role run's `ended`,** as before; the form check uses the clock's time for the check only.
- **The identifiers of the role run and the review are reserved before the model answers,** so the form check sees the real record. Both are derived from the records found before the run, as before.
- **The specification is not changed:** `github-and-ci.md` names the step and its outcome, not the shell command; `record-formats.md` names `none` as a path form, which now holds.

## 4. Uncertain or not done

- A project set up before this change keeps its shipped workflow until its default branch takes the new one; this package does not push to any project.
- The live answers that failed the form are not kept (B.5 keeps them from now on); the test uses a patched form check to stand in for the refused record.

## 5. Checks

| Check | Output |
|---|---|
| Whole suite, in two halves because the container is short of memory for twelve workers (`python -m pytest <tests/unit/test_[a-m]*.py> -n 6`, then `<tests/unit/test_[n-z]*.py> tests/browser tests/conformance tests/security -n 6`) | `1018 passed, 6 skipped in 213.38s` and `927 passed, 9 skipped in 208.44s`: 1945 passed, 15 skipped, 0 failed |
| `actionlint .github/workflows/*.yml` and `actionlint src/factory/project_files/.github/workflows/*.yml` | no finding |
| `python tools/check_protected_files.py origin/main HEAD` | `protected-files: no finding.` |
| `python tools/make_gate_script.py --check`, `python tools/check_packages.py` | ok, ok |
| `python tools/ai_use_log.py` | every file complete |
| Own diff read top to bottom | done |

## 6. Diff size

`git diff --stat origin/main` at the commit of the package: 10 files changed, 207 insertions(+), 28 deletions(-). About 110 of the lines are tests and fixtures, 70 the report and log.
