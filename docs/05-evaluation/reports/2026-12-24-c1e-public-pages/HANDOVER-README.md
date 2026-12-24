# Handover: C.1e-2, the public view by GitHub Pages

Branch `wp/c1e-public-pages`, delivered as a bundle and not pushed: it adds a file under `.github/workflows/` (of the shipped files of a project, `src/factory/project_files/.github/workflows/public-view.yml`), and the agent's credential has no `workflow` scope (AGENTS.md, rule 5). Base: `c500e61`, the merge commit of pull request #136 on `main` (second bundle; the first was based on `f5182dd` and not applied).

## What changes

- **New shipped workflow `public-view.yml`.** On a push to `main`, every 30 minutes by schedule and on a start by hand, job `export` (`contents: read`) checks out `main` and `factory-records` as data without a credential, installs the factory from the full commit `c500e61201f8cfd002738ab9d8c74c8f35351e00` (the merge commit of #136, whose command center is the one built locally) of `https://github.com/Mazen-Khamis/AI-Software-Factory` with its dependencies pinned by hash, runs `factory export --public "$WORK/site"` and uploads the folder for Pages; job `deploy` (`pages: write`, `id-token: write`) checks out nothing and publishes it. No secret. For a project that is not `open` the export refuses with exit code 1, and nothing is uploaded or published.
- **The event policy of section 7.3 has a fifth row**: `public-view.yml` may be started by `push`, `schedule` and `workflow_dispatch`, by the owner's account only (`EVENT_POLICY` in `src/factory/project_setup.py`). `factory init` plans and sends that policy, and the check before work and before a merge refuses work until it exists.
- **Documents**: [github-and-ci.md](../../../03-architecture/spec/github-and-ci.md), 7.3 and section 15 new; [rights-and-credentials.md](../../../04-engineering-process/rights-and-credentials.md), two rows of section 2; the owner guide [public-view-setup.md](../../../04-engineering-process/public-view-setup.md).

## Why

RC-018 asks in C.1 for a public read-only view of an open project, to meet constraint C1 (FR-194, VR-022). The export of C.1d (FR-166) already writes that page; this package publishes it from the project's own repository, with no key and no code of the project run.

## The owner's steps

1. **Merge the bundle into the factory.** The pinned commit `c500e61` is a commit of `main`, so it stays in its history however the bundle is merged (the test `test_the_pinned_commit_is_one_of_the_history_of_this_factory` checks this in a checkout). Note the merged commit `F`.
2. **Ship to trusscalc under ADR-0008, point 5**, with the other shipped files that changed: [integration-setup.md](../../../04-engineering-process/integration-setup.md), section 16, and `factory shipped --before <head before> --factory F` as the check.
3. **Add the event policy**: `factory init` from the clone of trusscalc, and confirm the new policy for `public-view.yml` (`push`, `schedule`, `workflow_dispatch`, your account only).
4. **Enable Pages** in trusscalc: **Settings → Pages → Build and deployment → Source: GitHub Actions**.
5. **Start it once**: **Actions → public-view → Run workflow** on `main`, or `gh workflow run public-view.yml --ref main`.
6. **The page** is at `https://<owner>.github.io/trusscalc/` (the address of the Pages site of the repository; the run shows it at the job `deploy`).

## Known limits

- A push to `factory-records` starts nothing: GitHub runs a workflow for a push from the pushed commit, and a commit of the records branch holds records only. The schedule brings new records to the page within half an hour. GitHub may delay a scheduled run, switches the schedule off after sixty days without a commit (a push to `main` or a start by hand switches it on again), and counts a scheduled run as started by the account that last committed the workflow file: yours, when you ship it. Every run publishes the page anew, also when nothing changed.
- Nothing of it has run on GitHub yet. Its first run is the live acceptance (VR-022).
