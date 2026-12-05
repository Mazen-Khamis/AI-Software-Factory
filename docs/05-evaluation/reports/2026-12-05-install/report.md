# Install without a checkout, and RC-008 applied: Report

5 Dec 2026, written by the coding agent (Claude Code). Branch `wp/install-and-rc008`, made from `origin/main` at `a128425`. Not pushed. The human was not there to answer; every decision is in the section "Decisions".

## What the human should read first

1. **A package installed without `-e` now checks the records of a project.** Before the fix such an install refused every project with `records_invalid` ("unknown kind or version in field 'schema': factory/frame/1"), because `records.py` looked for `schemas/` in a checkout. The schemas of the records are now shipped with the package as the folder `factory/schemas`. `schemas/` is not moved and no schema is changed.
2. **A subcommand that uses a key still runs only from a checkout.** That is the guard of `src/factory/cli/guard.py` (command-line.md, principle 5) and is by design. A plain install reads (`inbox`, `overview`, `serve`); it does not approve, run or merge. Backlog B-18 says so.
3. **RC-008 is applied with one reading of mine:** the source column of FR-164 and FR-166 gains "and RC-008", because the approved row says so, although the task says "nothing else in those rows". If that was not meant, the two cells and the two lines of `coverage.md` are to be set back.
4. **The row RC-008 itself still begins with "Proposed, not in force"**, and `coverage.md` still calls the rows of RC-006 and RC-007 "not approved", although `changes.md` holds an approval for each. These are texts of the human; none is changed here.
5. **`CONTRIBUTING.md` still says `<address of this repository>`.** The task named the README; a contributor without write access clones a fork, so the placeholder may be right there.

## What was built

Three commits, one per item, and one for this report.

| Commit | Content |
| --- | --- |
| `5da70ff` | B-18: `pyproject.toml` ships `schemas/*.schema.json` as the package folder `factory.schemas`; `src/factory/records.py` looks beside itself first and in the checkout otherwise; a test in `tests/unit/test_packaging.py`; `schemas/README.md` and backlog B-18 updated |
| `d1f2599` | RC-008: FR-164 and FR-166 in `01-functional.md`, their source in `coverage.md`, one test renamed in `tests/unit/test_export.py` |
| `5dedb70` | `README.md`: the address of the repository in the three `git clone` lines |

To see the first item, in a Linux shell with a project at hand:

```
python3 -m venv /tmp/plain && /tmp/plain/bin/python -m pip install . && /tmp/plain/bin/factory inbox --project <project folder>
```

**The test of the first item** (`test_a_package_installed_without_e_checks_the_signed_records_of_a_project`, FR-007) builds the wheel from a copy of the sources, makes a new virtual environment, installs the wheel into it with `--no-index --no-deps`, and calls `factory inbox --json` of that environment against a project whose records were signed with throwaway keys. It asserts that `factory.records` and its schema folder lie inside the new environment and that the inbox names the run whose change waits. The call has no checkout, no key, no configuration and no `FACTORY_*` variable. A second test now also asserts that every record schema is in the wheel.

**The schemas of the command line** (`schemas/cli/`) are not shipped: only tests and tools read them.

## Decisions

- **The package folder is looked at first, the checkout second.** For the fixtures of the mock it is the other way round. In a checkout there is no `src/factory/schemas`, so both orders give the same result there; in an installed package the folder two levels up is a folder of the Python installation, which the factory should not ask about.
- **The dependencies of the test come from the environment of the tests.** Without the network pip cannot fetch `pyyaml`, `jsonschema` and `rich` into the new environment. The test adds the `site-packages` folders of the running Python behind the folder of the new environment (a `.pth` file), so that `factory` itself is the installed one; the test asserts that. A wholly clean environment, with the dependencies from the index, was tried once by hand (section "Checks").
- **The test keeps the marker `support`** of its module and names FR-007 in its text: it checks the packaging, not a new behaviour of the check.
- **RC-008, source column:** see point 3 above. FR-164 has `G8, P9 via FR-161, RC-003 Draft 5 and RC-008`; FR-166 has `G8, P9 via SR-040, FR-164, RC-006, RC-007 and RC-008`.
- **RC-008, the test name:** the row says the test of the export that names "the four screens" is "to be renamed with the rows". It is now `test_export_of_an_open_project_holds_the_screens_and_their_answers_and_nothing_of_this_machine`; its checks are unchanged.
- **README:** all three `git clone` lines got the address, the two of the quickstart and the one under "Install", which is the same command.
- **The date** is 5 Dec 2026, as the clock of the machine and the approval of RC-008 say.

## Uncertain or not done

- **Not tried on Windows.** The new test chooses `Scripts/python.exe` there, but it ran only on Linux, in the container. The mock mode from an install was tried on Windows with the onboarding; the record check from an install was not.
- **`docs/03-architecture/spec/command-center/contract.md`, section on the public view, still says "a snapshot of the four screens".** It is a specification, not one of the two rows, and is not changed.
- **The move manifest of the onboarding** still lists "the schemas of the records inside the package" as proposed. It is a report of its date and is not updated; the backlog B-18 holds the state of today.
- **The relocations of B-18** (the data of the contract beside the code, one folder for backlogs) are not done; the task excluded moving `schemas/`.
- **No approval record, no entry in `approvals.md` or `verification.md`** was made or changed; the approval of RC-008 is the cell the human filled in on `main`.

## Checks

All in a container of the agent's own, built from `.devcontainer/Dockerfile`; nothing ran in the container of the human and nothing on GitHub. The whole unit suite ran before every commit, in three parts, on a fresh copy of the working tree.

| Before commit | Unit suite | actionlint | Gate script, packages | Protected files |
| --- | --- | --- | --- | --- |
| `5da70ff` | 1380 passed, 15 skipped, 42 deselected | exit 0 | ok, ok | no finding |
| `d1f2599` | 1380 passed, 15 skipped, 42 deselected | exit 0 | ok, ok | no finding |
| `5dedb70` | 1380 passed, 15 skipped, 42 deselected | exit 0 | ok, ok | no finding |
| this report | 1380 passed, 15 skipped, 42 deselected | exit 0 | ok, ok | no finding |

The suite on `origin/main` before this branch had 1379 passed with the onboarding; the one test more is the new one.

By hand, with a script outside the repository:

- **Before the fix:** `pip install .` into a new environment with the dependencies from the index; `factory inbox` and `factory overview` against a project with signed records answered `REFUSED (records_invalid)`; the schema folder was `…/lib/python3.12/schemas`, which does not exist.
- **After the fix:** the same steps; the schema folder is `…/site-packages/factory/schemas`, `factory inbox` lists the change that waits, and `factory overview` shows both tasks as verified.
- **Without the network:** with the container cut from its network (a request to the package index failed), `tests/unit/test_packaging.py` passed: 3 passed.
- **The test fails without the fix:** with the old line in `records.py` and the new `pyproject.toml`, the new test failed with `records_invalid`; 1 failed, 2 passed.

## Diff size

Against `origin/main`, without this report and the row of the log: 9 files, 69 added and 16 removed lines. Of the added lines 52 are the test.
