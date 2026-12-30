# Report: `main` merged into `wp/c2-v4` once more, 30 Dec 2026

Branch `wp/c2-v4-sync-3`, against `wp/c2-v4`.

## 1. Read first

1. The merge was clean: nothing was resolved by hand. This branch holds the merge commit, this report and the AI use log, nothing else.
2. It brings `main` as of ef17f0d: the packages of 29 Dec 2026 (#208, #211 with #210, #212), the stop records (#199), the pin of the public view (#213), RC-024 (#214), SYNAPT V7 as the design concept (#216) and ADR-0028 (#217).
3. **The brief of the run of 30 Dec 2026 did not reach the agent's session, only its addendum.** The addendum allows this branch by name. If package 1 of the brief asks for more than the merge, that is not done here.
4. **The CI job `protected-files` is red here, and only the owner can judge it.** It names four lines in ADR-0013, ADR-0017 and ADR-0028. They are the owner's, from the commits 235f349 and eeef8c1 on `main`; `wp/c2-v4` does not have them yet, so the check counts them as part of this branch. Compared with `main`, it finds nothing.

## 2. Checks

- The page was built again in the agent's container: every byte of `dist/` is as before, so the merge needs no new build.
- Tests of the page: 435 passed. Whole unit suite: 3431 passed, 18 skipped.
- The rename of the design file (#218) is not in here; it goes to `main`.
