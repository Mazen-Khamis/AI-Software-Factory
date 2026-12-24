# C.1e-2: the public view by GitHub Pages

Branch `wp/c1e-public-pages`, written from `f5182dd` (the head of pull request #134) and rebased for the second bundle onto `c500e61`, the merge commit of pull request #136 on `main`. Delivered as a bundle in `C:\factory-handover`, not pushed: it adds a shipped workflow file (AGENTS.md, rule 5). Sources: RC-018, ADR-0008, FR-166, FR-194, SR-021, SR-055, VR-022 (to be written), `docs/03-architecture/spec/github-and-ci.md`. Written by the coding agent of the package (Claude Code, Claude Opus 5.5) and handed back as text; the coordinator of stage C.1e put it into this file unchanged in substance. The owner's steps are in `HANDOVER-README.md` beside this file.

## 0. Rework for the second bundle (24 Dec 2026, coordinator)

Done by the coordinator of stage C.1e (Claude Code, Claude Fable 5.1) on the owner's request, after #135 and #136 were merged; the first bundle was not applied.

- Rebased onto `main` at `c500e61` (three commits, no conflict), one commit of rework on top.
- **The pin moved to `c500e61201f8cfd002738ab9d8c74c8f35351e00`**, the merge commit of #136 on `main`: the frontend of that commit is the one built locally, so the public page is the same build as the local command center; its `dist` folder equals the one of this branch. The pin is a commit of `main`, so it stays in the history of `main` however the bundle is merged. The test that the pin is in the history of HEAD passes in a checkout of the branch.
- **Triggers:** the push trigger on `factory-records` is gone (it never fired); `schedule` every 30 minutes (`*/30 * * * *`) is added; `push` on `main` and `workflow_dispatch` stay. The event-policy row is `push`, `schedule`, `workflow_dispatch`; `fake_github.py`, `test_project_setup.py`, `test_init_github.py` and `test_public_view.py` follow. The spec (7.3, section 15) and the guide say what a schedule brings with it: GitHub may delay a scheduled run, switches schedules off after sixty days without a commit, and counts a scheduled run as started by the account that last committed the workflow file.
- `integration-setup.md` section 16 names the eleven shipped files (it said eight) and its `git add` line names them all.
- `tests/integration/test_setup_github.py` (live only, not run here) asserts the five workflows of `EVENT_POLICY`, and its list of policies the integration repository is known not to have gains `factory-draft.yml` and `public-view.yml` beside `factory-agent.yml`.
- Checks of the rework: section 5, last block.

## 1. Read first

1. **The export syntax.** The real command is `factory export --public FOLDER`: `app.py` defines `--public` as a required option, not a positional. The workflow runs `factory export --public "$WORK/site"`, and a test parses that line with `app.build_parser()`.
2. **The `factory-records` push trigger never fired** (GitHub runs a push workflow from the pushed commit, and a records commit never holds the workflow file); the first bundle kept it as the shared contract asked. The rework (section 0) replaced it with a schedule every 30 minutes. New records reach the page with the next scheduled run, the next push to `main` or a start by hand.
3. **The pin.** The workflow names the factory repository and `FACTORY_COMMIT` in its own text and installs exactly that commit. The first bundle pinned `f5182dd`; the rework pins `c500e61`, the merge commit of #136 on `main`.
4. **A new event-policy row** (`public-view.yml`: `push`, `schedule`, `workflow_dispatch`). `check_project` refuses work on trusscalc until the policy exists; `factory init` creates it after one confirmation.
5. **Permissions are split over two jobs.** `export` has `contents: read` only; `deploy` has `pages: write` and `id-token: write`, checks out nothing and runs no command.

## 2. What was built

- New shipped workflow `src/factory/project_files/.github/workflows/public-view.yml`: triggers push to `main`, a schedule every 30 minutes and `workflow_dispatch` (first bundle: push to `main` and `factory-records`, and `workflow_dispatch`); never `pull_request`. Job `export` checks out `main` and `factory-records` as data (`persist-credentials: false`), installs twelve pinned dependencies by sha256 and then the factory at its commit, runs the export and uploads the folder; job `deploy` publishes it with the official Pages actions. No secret. For a project that is not `open` the export refuses with exit 1 and nothing is uploaded or published.
- `src/factory/project_setup.py`: `EVENT_POLICY` gets the row for `public-view.yml`.
- Documents: `docs/03-architecture/spec/github-and-ci.md` (row in 7.3, new section 15), `docs/04-engineering-process/rights-and-credentials.md` (rows for the jobs `export` and `deploy`, the line on `id-token`), the owner guide `docs/04-engineering-process/public-view-setup.md`, `docs/README.md` (link to the guide).
- Tests: new `tests/unit/test_public_view.py` (10 tests: triggers, permissions, pins, no secret, no `pull_request*`, `persist-credentials`, the shipped-file list and the event policy, the export line parsed by the real parser, the pinned commit is 40 hex and used by the install line and in the history of HEAD); the counts for the fifth workflow and the third event policy updated in `tests/helpers/fake_github.py`, `test_project_setup.py`, `test_init.py`, `test_init_github.py`, `test_integration_project.py`, `test_draft_job.py`, `tests/security/test_rights.py`.

How to run it: the owner's steps in `HANDOVER-README.md` (merge, ship under ADR-0008, add the event policy, enable Pages with source "GitHub Actions", start it once).

## 3. Decisions

- The pin lives in the shipped file itself: shipping and `factory shipped` compare files byte for byte, so it changes only through a reviewed factory change shipped under ADR-0008; git checks out a full commit by hash, never a tag or a branch.
- Two install steps, because pip's hash mode refuses VCS URLs: the dependencies with `--require-hashes --only-binary :all: --no-deps`, then the factory with `--no-deps --no-build-isolation` at its commit, then `pip check`.
- `main` is checked out by name, the way `approval-gate.yml` does.
- Action SHAs: configure-pages v6.0.0 `45bfe0192ca1faeb007ade9deae92b16b8254a0d`, upload-pages-artifact v5.0.1 `184611a949513b20f61dfa428290541c8711cfdf`, deploy-pages v5.0.1 `368f82528645a54fb793d4d04e342629a3f51346` (latest release via the public GitHub API and the commit each tag names); checkout v7.0.1 and setup-python v7.1.0 copied from the existing shipped workflows. Wheel hashes from the PyPI JSON API (one cp312 manylinux x86_64 or pure wheel each); pyyaml 6.0.3 with the hash the other workflows use.
- `tests/integration/test_setup_github.py` (live only) still listed three workflows after the package; the rework lists five (section 0).
- The AI use log names Claude Opus 5.5, the model actually used (rule 7).

## 4. Uncertain or not done

- Nothing has run on GitHub yet: Pages, the environment and the event policy are untried. The first run is the live acceptance, VR-022.
- The hand test of the workflow steps was a scratch test, not committed.
- `integration-setup.md` section 16 said "eight files" after the package; the rework says eleven (section 0).
- A scheduled run publishes the page anew every 30 minutes, also when nothing changed; a step that skips an unchanged page is not built.
- The actor of a scheduled run under the event policy, and whether GitHub runs the schedule at all for this repository, is seen in the first runs only (VR-022).
- The full unit suite was left to the coordinator (machine limit).

## 5. Checks (container from `.devcontainer/Dockerfile`, `pytest -n 2`)

- Batch 1, 13 files (`test_public_view`, `test_project_files`, `test_project_setup`, `test_init`, `test_init_github`, `tests/security/test_rights`, `test_integration_project`, `test_draft_job`, `test_agent_job`, `test_approval_gate_files`, `test_owner_tools`, `test_core_boundary`, `test_export`): 381 passed, 9 skipped.
- Batch 2, 11 files (`test_cli`, `test_packaging`, `test_merge`, `test_merge_rule*`, `test_owner_change`, `test_session`, `test_intent`, `test_grades`, `test_read_only_boundary`): 400 passed.
- `actionlint` on both workflow folders: exit 0. `tools/make_gate_script.py --check`: ok. `tools/check_packages.py`: ok. `tools/ai_use_log.py`: exit 0. `tools/check_protected_files.py f5182dd HEAD`: no finding; against `origin/main` (coordinator): no finding.
- Hand test (scratch): installed from GitHub at the pin, exported a test project cloned and fetched the way the workflow does, with no `FACTORY_*` variable. An open project: exit 0, 13 files, `FACTORY_READ_ONLY` set. A restricted one: exit 1, `export_refused`, no folder.

Rework (coordinator, fresh container from `.devcontainer/Dockerfile`, `pytest -n 3`): `actionlint` on both workflow folders exit 0; `make_gate_script --check` ok; `check_packages` ok; 12 targeted files (shipped files, setup, init, rights, export, draft and agent jobs) 365 passed, 9 skipped; the whole unit suite in two halves with `-n 3`: 1284 passed, 6 skipped and 903 passed, 10 skipped (with `tests/security`), no failure; `check_protected_files origin/main HEAD` no finding; `ai_use_log.py` exit 0; in a checkout with Git, `test_the_pinned_commit_is_one_of_the_history_of_this_factory` passes for `c500e61`.

## 6. Diff size

16 files, +380 −33 before this report, mostly documents and the workflow; the rework adds 13 files, about +62 −40, before this report and the handover text were brought up to date.
