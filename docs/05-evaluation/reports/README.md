# Reports

One folder per work session of a coding agent: `<yyyy-mm-dd>-<topic>/`, with the account of the session as `report.md` and, where it has any, its screenshots under `screenshots/`. Other files of a session, such as a manifest, lie beside the report.

A report says what was done, decided and checked at its date. It is not updated afterwards: a path or a state it names may have changed since. What holds today is in the specifications and the requirements, not here.

| Folder | Session |
| --- | --- |
| [2026-12-03-command-center-contract/](2026-12-03-command-center-contract/report.md) | The contract of the command center: resources, schemas, fixtures |
| [2026-12-03-command-center-v0/](2026-12-03-command-center-v0/report.md) | Command center v0: `factory serve`, four screens, read-only |
| [2026-12-04-night-2/](2026-12-04-night-2/report.md) | Speed, live updates, the graph of the code, the public export |
| [2026-12-04-workspace/](2026-12-04-workspace/report.md) | The command center as one workspace: Mission Control, workflow, timeline |
| [2026-12-04-head-store-windows/](2026-12-04-head-store-windows/report.md) | The stored head of the records on Windows |
| [2026-12-04-onboarding/](2026-12-04-onboarding/report.md) | Onboarding and documentation cleanup: entry documents, the moves of this table, the frontend handbook; with the [move manifest](2026-12-04-onboarding/move-manifest.md) |
| [2026-12-05-install/](2026-12-05-install/report.md) | The record schemas shipped with the package; RC-008 applied to FR-164 and FR-166 |
| [2026-12-05-isolation-and-session-key/](2026-12-05-isolation-and-session-key/report.md) | Three documents: a Windows user for the coding agent, the draft of RC-005, keys and an installed package |
| [2026-12-05-assistant/](2026-12-05-assistant/report.md) | The assistant of the command center (RC-009, proposed): the tab `Ask`, its one route, its key, with a checklist for the first live test |
| [2026-12-05-doctor/](2026-12-05-doctor/report.md) | Three lines of `factory doctor`: the two API key variables and the ssh-agent; the first session under a Windows user of the agent's own |
| [2026-12-05-rc005/](2026-12-05-rc005/report.md) | A session key of its own (RC-005, ADR-0013, proposed): `factory doctor` warns; RC-005 draft 2; `factory session open|status|close`; the patch of the gate, prepared and not applied, with its tests |
| [2026-12-06-rc005-click/](2026-12-06-rc005-click/report.md) | The click in the command center (RC-005, second step, proposed): `Approve` and `Reject` while a session is open, the route, the dialog, the core in a process of its own; Reject refused by O-8 |
| [2026-12-06-gate-applied/](2026-12-06-gate-applied/report.md) | The gate knows sessions: the owner applied the prepared patch; its tests became tests of the rule in the repository; a session that gave all its decisions still writes its end record; what in the accepted ADR-0013 still reads as proposed |
| [2026-12-06-owner-key-rotation/](2026-12-06-owner-key-rotation/report.md) | The owner retired his human key: the check of the owner counts only keys that are valid now; a backlog entry for the recovery of a lost human key |
| [2026-12-06-rc005-first-session.md](2026-12-06-rc005-first-session.md) | RC-005 live for the first time in trusscalc: the chain grant, approval, end, what each field proves, why the session ended (a file, not a folder: the brief named the path) |
| [2026-12-06-a1-cleanup/](2026-12-06-a1-cleanup/report.md) | Clean-up after the first live session of RC-005: merged tasks ask for nothing, the wording of RC-005 and ADR-0013 in force, ADR-0014 proposed for the trust check of an installed package |
| [2026-12-08-init-local/](2026-12-08-init-local/report.md) | `factory init`, the local part (RC-010, run 1): the planner, `--dry-run`, the missing files after one confirmation; `doctor` against the baseline of github-and-ci.md 7 and 8, with its gaps |
| [2026-12-08-init-github/](2026-12-08-init-github/report.md) | `factory init`, the GitHub part (RC-010, run 2): the signed commit and the push, the owner branch of ADR-0009, the records branch, the baseline of github-and-ci.md 7 and 8 set through the owner's `gh` login one confirmed change at a time and read back, never lowered; the four read gaps of run 1 closed; resume at every step |
| [2026-12-08-init-polish/](2026-12-08-init-polish/report.md) | The four findings of the acceptance of RC-010 (VR-016): the help of `init`, the steps commit and check never ok before they happened, the signing configuration of the clone set after a confirmation when nothing of it is set |
| [2026-12-08-kpi-baseline-draft/](2026-12-08-kpi-baseline-draft/report.md) | The draft of the KPI baseline for stage B at v0.2.0 ([kpi-baseline-v0.2.md](../kpi-baseline-v0.2.md)): the steps of the human per accepted change, the bundles and merges of December, the setup by hand against `factory init`, the tasks and runs of trusscalc, and the blanks the owner fills |
| [2026-12-11-b1-header-fix/](2026-12-11-b1-header-fix/report.md) | Finding of VR-018: the commands that span the registry name no single project in their first line |
| [2026-12-11-b2-intent-ci/](2026-12-11-b2-intent-ci/report.md) | The three CI failures of the branch of step B.2: the core names no model, the draft script under the inspection, the job `draft` in the rights document |
| [2026-12-11-b2-intent/](2026-12-11-b2-intent/report.md) | Step B.2 of stage B built: `factory intent`, the drafting job `factory-draft.yml` as a shipped file, `factory approve task --from`; the owner's acceptance steps for `trusscalc` |
| [2026-12-12-ui-foundation/](2026-12-12-ui-foundation/report.md) | The basis for the command center of stage B: audit of the eight screens, information architecture, ADR-0017 (frontend technology) and ADR-0018 (actions from the browser) as proposals, design brief, roadmap UI.0 to UI.4 |
| [2026-12-12-b2-polish/](2026-12-12-b2-polish/report.md) | Three findings of the first live use of B.2: drafts checked before they are packaged and committed, redrafts that start from the rejected draft with every change shown, the message when the second signature of `approve task --from` fails |
| [2026-12-09-b2-intent-draft/](2026-12-09-b2-intent-draft/report.md) | Step B.2 of stage B: the drafts of ADR-0016 (proposed) and RC-013, from an intent of the human to a draft of requirement, task and acceptance tests by an agent; the independence of the drafting agent, non-Python projects as a step of their own, the KPIs to move and the questions for the owner |
| [2026-12-09-adr-0015-setup-guide/](2026-12-09-adr-0015-setup-guide/report.md) | The step-by-step guide of ADR-0015 and RC-011 for the owner: machine account, collaborator invitation, the ruleset `agent-branches`, the classic token with `public_repo` only in the credential store of the agent's Windows user, the acceptance tests as a checklist; every screen named by its label in GitHub's documentation; the follow-up wording of rule 5 and of the skill |
| [2026-12-09-b1-portfolio/](2026-12-09-b1-portfolio/report.md) | Step B.1 of stage B (RC-012): the registry of projects and `factory projects add|list|remove`, `factory portfolio`, the command center over the registry with `GET /v0/projects` and `GET /v0/portfolio`, the assistant per project; the places where the row of RC-012 overrode `portfolio.md`, the acceptance steps and five questions for the owner |
| [2026-12-09-no-conflict-markers/](2026-12-09-no-conflict-markers/report.md) | A test that fails when a tracked text file holds a merge conflict marker, after the finding of 9 Dec 2026; the ruleset of `main` and the informative `protected-files` in the development workflow |
| [2026-12-08-stage-b-portfolio-draft/](2026-12-08-stage-b-portfolio-draft/report.md) | Step B.1 of stage B, several projects in one factory: the inventory of every place that assumes one project, the draft of RC-012 and the specification of the registry, the portfolio and the one inbox |
| [2026-12-08-adr-agent-push/](2026-12-08-adr-agent-push/report.md) | ADR-0015 (proposed) and the draft of RC-011: may the coding agent push its own `wp/*` branches and open draft pull requests; threat model, five options against the documentation of GitHub, the rulesets, the acceptance tests of the owner |

What is not here: the report of a release ([../../releases/](../../releases/)), the results of an experiment ([../experiments/](../experiments/)), and the findings of a stage ([../../07-optimization/](../../07-optimization/)).

## Where the reports were before

Rows of `docs/ai-use-log.md` and of `docs/02-requirements/changes.md`, and the reports themselves, name the paths of their time. Moved on 4 Dec 2026:

| Old path | New path |
| --- | --- |
| `docs/03-architecture/spec/command-center/report.md` | `2026-12-03-command-center-contract/report.md` |
| `docs/03-architecture/spec/command-center/v0-report.md` | `2026-12-03-command-center-v0/report.md` |
| `docs/03-architecture/spec/command-center/v0-screenshots/` | `2026-12-03-command-center-v0/screenshots/` |
| `docs/03-architecture/spec/command-center/night-2-report.md` | `2026-12-04-night-2/report.md` |
| `docs/03-architecture/spec/command-center/night-2-screenshots/` | `2026-12-04-night-2/screenshots/` |
| `docs/03-architecture/spec/command-center/workspace-report.md` | `2026-12-04-workspace/report.md` |
| `docs/03-architecture/spec/command-center/workspace-screenshots/` | `2026-12-04-workspace/screenshots/` |
| `docs/03-architecture/spec/head-store-report.md` | `2026-12-04-head-store-windows/report.md` |

Links from other sites to the old paths are not redirected.
