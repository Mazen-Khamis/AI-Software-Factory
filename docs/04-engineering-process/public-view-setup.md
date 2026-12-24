# Setting Up the Public View of a Project

Status: Draft 1, 24 Dec 2026, written by the coding agent with package C.1e-2 of RC-018 and not reviewed. Nothing here has been run against GitHub yet; the first run is its test (VR-022).

The public view is the read-only command center of one open project, published by GitHub Pages from the shipped workflow `.github/workflows/public-view.yml` (FR-194; [github-and-ci.md](../03-architecture/spec/github-and-ci.md), section 15). It shows what `factory export --public FOLDER` writes on your machine, offers no control and holds no key. The workflow publishes it after every push to `main`, every 30 minutes by schedule, and whenever you start it by hand.

## What it needs

- The project is `open` in its frame. For any other level the export refuses, the run fails and nothing is published.
- The repository is public: on a free plan GitHub publishes Pages only from a public repository.
- The project holds the shipped files of a factory version that includes `public-view.yml`.

## The steps, once per project

1. **Merge the change of the factory** that adds the workflow, as every change of the factory is merged. Note its merged commit `F`.
2. **Bring the shipped files into the project** by the exception of ADR-0008, point 5: [integration-setup.md](integration-setup.md), section 16, with `factory shipped --before <head before> --factory F` as its check. The new file is one of the shipped files; nothing else changes for it.
3. **Add the event policy.** `factory init`, from the clone of the project, plans a policy of Actions for `.github/workflows/public-view.yml` that allows `push`, `schedule` and `workflow_dispatch`, for your account only, and sends it after your confirmation. By hand instead: **Settings → Actions → Policies**, a new policy, active, that names exactly this workflow, these three events and your account.
4. **Switch Pages on.** **Settings → Pages**, under **Build and deployment**, **Source: GitHub Actions**. Nothing else on that page is needed: the workflow uploads the page and GitHub creates the environment `github-pages` for it.
5. **Start it once.** **Actions → public-view → Run workflow** on `main`, or `gh workflow run public-view.yml --ref main` from the clone of the project.
6. **Open the page** at `https://<owner>.github.io/<repository>/`, for the project `trusscalc` of the account `<owner>`: `https://<owner>.github.io/trusscalc/`. The address is shown in the run, at the job `deploy`.

## What to expect

- A run has two jobs. `export` installs the factory from the commit the workflow names, reads `main` and `factory-records` as data and writes the page; `deploy` publishes it. If `export` fails, `deploy` does not run and the page stays as it was.
- Records that the factory adds to `factory-records` appear on the page with the next scheduled run, at most half an hour later, or with the next push to `main` or start by hand: a push to the records branch starts no workflow, because that branch holds records only. GitHub may delay a scheduled run when it is busy. After sixty days without a commit it switches the schedule off and says so under **Actions**; a push to `main` or a start by hand switches it on again.
- A scheduled run counts as started by the account that last committed the workflow file, which is yours when you ship the file (ADR-0008). Should GitHub refuse scheduled runs under the event policy all the same, the first runs show it (VR-022).
- The page is a snapshot. It shows no command, no next step and no control; a click on it changes nothing.

## Taking it down

**Settings → Pages**, **Unpublish site** removes the page at once. To stop new publications as well, disable the workflow under **Actions → public-view → Disable workflow**. Neither touches a record or a key.
