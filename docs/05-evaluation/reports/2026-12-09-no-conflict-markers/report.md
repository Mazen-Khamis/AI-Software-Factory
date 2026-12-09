# Report: no conflict markers on `main`, and the ruleset of `main` in the workflow

Branch `wp/no-conflict-markers` from `origin/main` (`2fe1644`), 9 Dec 2026. Written by a coding agent; not reviewed.

## 1. Read first

1. The finding is real and traceable: the merge of `main` into `wp/stage-b-portfolio-draft` (`870f07b`) left `<<<<<<< HEAD`, `=======` and `>>>>>>> origin/main` at lines 28, 30 and 32 of `docs/05-evaluation/reports/README.md`; pull request #66 (`eb02952`) took them to `main`; the merge of `main` into `wp/kpi-baseline-draft` (`5862ff0`) removed them. `main` is clean today.
2. A new test, `tests/unit/test_conflict_markers.py`, reads every tracked file (every file of the tree where there is no Git, as in the container), skips files with a NUL byte, and fails with file and line for every line that is exactly `=======` or starts with `<<<<<<< ` or `>>>>>>> `. Run on the README as pull request #66 merged it, it names lines 28, 30 and 32.
3. The exception list `QUOTES_MARKERS` in the test is empty: no file of the repository quotes a marker today. A second test keeps the list honest: every entry must have a reason, exist and still quote a marker.
4. `development-workflow.md` now says that `main` is protected by a ruleset without bypass (pull request, required check `tests`, no force push, no deletion), that `protected-files` is informative only and why it cannot be required, and that the human's own changes come through pull requests from `owner/<topic>`. The stale statement that the repository is private and its default branch cannot be protected is gone.
5. Nothing of this is a GitHub setting or code of the factory: one test file, one document, this report, the two index rows.

## 2. What was built

- `tests/unit/test_conflict_markers.py`: three tests, marker `support`. The marker rule is the one of Git: a line that is exactly `=======`, or that starts with `<<<<<<< ` or `>>>>>>> ` (seven characters and a space). A line of seven `=` with text, seven `<` without a space, or a setext underline of another length is not a marker (third test).
- `docs/04-engineering-process/development-workflow.md`: section 5 (the bullet of `protected-files`, a new bullet for the ruleset of `main`, a new bullet naming the three document tests), section 7 (the two bullets on protection replaced), Open (the paid-plan question replaced).
- Run: `python -m pytest tests/unit/test_conflict_markers.py`.

## 3. Decisions

- The file list comes from `git ls-files --cached --others --exclude-standard`, as in `test_references.py`; without Git the test walks the tree and leaves out `.git`, `.pytest_cache`, `.venv`, `__pycache__` and `node_modules`. Binary files are skipped by a NUL byte in their first 8000 bytes, not by extension, so a new kind of text file is covered without a change to the test.
- The exception list is a dictionary of path and reason in the test itself, like `NOT_CHECKED` in `test_references.py`; a document that explains conflicts would be added there when it exists.
- The ruleset is documented as the human stated it in the task; no test reads it back from GitHub, and the document says so. Section 1 of the workflow still says the human "pushes the default branch" and the human's clone carries "the human's own commits" on `main`; left as it is, because how the human's commits now travel (a branch `owner/<topic>` and a pull request, as with pull request #64) is the human's wording to confirm.
- ADR-0015 (proposed, 8 Dec) says in its context that `main` had no protection; that was true on 8 Dec and is a date-stamped observation of a proposed record, so it was not changed here. If ADR-0015 is taken up, its context and its ruleset table should be read against the ruleset that exists now.

## 4. Open

- Whether `protected-files` should stay informative (the workflow's Open section now asks this).
- The wording of section 1 of the workflow about the human's own commits (section 3 above).

## 5. Checks

| Check | Result |
| --- | --- |
| `pytest tests/unit/test_conflict_markers.py tests/unit/test_references.py tests/unit/test_protected_files.py` (container) | `31 passed in 41.73s` |
| the new test on the README as pull request #66 merged it (`git show eb02952:docs/05-evaluation/reports/README.md`) | `[(28, '<<<<<<< HEAD'), (30, '======='), (32, '>>>>>>> origin/main')]` |
| whole unit suite (container) | `1577 passed, 15 skipped in 1010.18s`, exit 0 (3 tests more than before) |
| `actionlint .github/workflows/*.yml src/factory/project_files/.github/workflows/*.yml` (container) | exit 0 |
| `tools/make_gate_script.py --check`; `tools/check_packages.py` (container) | `ok`, exit 0; `ok`, exit 0 |
| the three document tests again on the final tree (container) | `31 passed` |
| `python -I tools/check_protected_files.py origin/main HEAD` (Windows, after the commit) | `protected-files: no finding.`, exit 0 |

## 6. Diff size

Small: one new test file of about 60 lines, about 10 changed lines of the workflow document, this report and two index rows.
