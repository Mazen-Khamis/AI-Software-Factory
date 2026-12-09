# Report: wp/stage-b-portfolio-draft

8 Dec 2026, coding agent (Claude Code), branch `wp/stage-b-portfolio-draft` from `origin/main` `6e03be5`. Documents only: no code, no setting, no change of an approved row. Nothing pushed; the owner pushes.

## 1. Read this first

1. **Scope, in five lines.** Step B.1 puts several projects into one factory without a new agent, a new record or a new signed action. A registry of local clones in the state of the owner (`%USERPROFILE%\.factory\projects.toml`, paths only), kept with `factory projects add`, `list`, `remove`; nothing is ever deleted on disk or on GitHub. `factory portfolio --json` reads every registered clone, never GitHub: per project the light, what waits, the open blockers, the last activity, the session, the last known setup state, and across projects one inbox whose items name their project. `factory serve` without a named project serves the registry with one adapter per project; the switcher of the command center already exists, and a change of the registry is seen within the update interval, without a restart. Every signed action, every session, the read-only boundary with its two POST routes and the one-project export stay as they are; the assistant reads registered projects only, under SR-046 as worded.
2. **The inventory found less to change than expected.** The core needs no change of any reading function (every one takes the folder of a clone). The frontend was written for a list of projects (`overview.data.projects`, the switcher, the address `#/projects/<id>/…`, the filter of the selection) and has only ever seen a list of one. The server builds `projects: [one entry]` and refuses any other identifier; the fixtures of the contract hold two projects in `projects.normal.json` already. The work is the registry, the loop, the map from identifier to adapter, and the assistant's tools.
3. **RC-012 proposes five rows** (FR-177, FR-178, IR-030, SR-050, QR-026, stage B) and names FR-141, FR-160 and FR-163 (stage C) as moved forward in part, as RC-003 did for FR-160 and FR-161; their text is not changed. Effort: three work packages.
4. **Seven open points for the owner** (RC-012, section 5), the first two of substance: whether the portfolio is new fields of `overview` or a resource of its own, which changes the fixtures of the contract; and how a decision route (IR-028) and the session resource name their project when the server shows several, which can be solved without rewording IR-028 (the server finds the project of the run and refuses a run found twice).
5. **Deferred and named**: B.2 (drafts by an agent with a test agent that cannot see the coding agent's work; non-Python projects, which need a change of CR-020), B.3 (autonomous runs of an approved plan with graded approvals), B.4 (General Manager agent), B.5 (project agents), creating projects from the command center.

## 2. What was written

| File | Content |
| --- | --- |
| `docs/03-architecture/spec/portfolio.md` | Proposal, not reviewed: why; the inventory (13 places, each with how the project is found, whether it assumes one, what already handles several); the registry and its commands; `factory portfolio --json` with its fields and the stored result of `doctor` and `init`; the command center with several projects (serving, one adapter per project, switching without a restart, one inbox, the screens); what does not change; what the assistant may read; effects on requirements, tests, architecture and effort; what is deferred to B.2 to B.5 |
| `docs/02-requirements/change-requests/RC-012-portfolio-draft.md` | The row for `changes.md` (for the owner to enter); the five requirement rows with exact text; what the change does not do; the order if approved; seven open points; an empty approval table |
| `docs/05-evaluation/reports/README.md` | one row for this report |
| `docs/ai-use-log.md` | row 85 |

## 3. Decisions taken

- **RC-012 is the number**, because package 1 of this night used RC-011 (`wp/adr-agent-push`); the two drafts are on different branches from the same `origin/main`, so the row of the log (84 there, 85 here) and the row of the reports index conflict trivially when the second is merged: keep both.
- **The registry is a file of its own**, `projects.toml` beside `config.toml`, because `config.toml` holds what one call needs and refuses every other key; the owner may prefer a list in `config.toml` (open point 3).
- **The portfolio shows the setup state only from a stored result** of the last `factory doctor` or `factory init` on this machine, because the server never calls GitHub (IR-025); that `doctor` and `init` store their result is a new behaviour and an open point (4).
- **IR-028's route is not reworded**: the server resolves the run among the registered projects and refuses a run found twice (`run_ambiguous`); the alternative, a route that names the project, is offered as open point 2.
- **SR-046 is kept as worded** for a mixed portfolio (one restricted, unlisted project switches the assistant off for the server); the weaker rule would reword an approved row and is offered as open point 5.
- **The stage-C rows FR-141, FR-160, FR-163 are named as moved forward in part**, as RC-003 did, and not changed; whether the owner wants that or new rows alone is open point 6.
- **No decision record is proposed**: the step adds no technology and changes no accepted decision; a short ADR on the registry in the state of the owner can be written if the owner wants the choice recorded.

## 4. Open for the owner

The seven points of RC-012, section 5: the shape of the answer and the fixtures; the routes of a decision and of the session with several projects; where the registry lives; whether `doctor` and `init` may store their result; the assistant with a mixed portfolio; moving stage-C rows forward; the size of the first acceptance (two real projects, or trusscalc and a throwaway repository set up with `factory init`).

## 5. Checks

| Check | Output |
| --- | --- |
| `pytest tests/unit/test_references.py tests/unit/test_protected_files.py` (container, the document tests) | `28 passed in 26.39s` |
| whole unit suite (container) | `1574 passed, 15 skipped in 964.40s`, exit 0 |
| `actionlint .github/workflows/*.yml src/factory/project_files/.github/workflows/*.yml` (container) | exit 0 |
| `tools/make_gate_script.py --check`; `tools/check_packages.py` (container) | `ok`, exit 0; `ok`, exit 0 |
| `python -I tools/check_protected_files.py origin/main HEAD` (Windows, after the commit) | `protected-files: no finding.`, exit 0 |

## 6. Diff size

Two new documents and two rows: about 230 added lines, no deletion.
