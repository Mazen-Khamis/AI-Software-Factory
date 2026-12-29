# C.2-D2: the chain read model

Branch `wp/c2-v4-d2`, base `wp/c2-v4` (a049a41). Requirements it is near to: FR-120, FR-121, FR-161, FR-166, IR-026. Decision A-4 of the proposal for vision 1.4, which is not approved.

## 1. Read first

1. **`GET /v0/projects/{project}/lifecycle`** answers every task of a project with nine links: intent, requirement, plan, code, tests, results, review, approval, merge. It is called `lifecycle` because `chain` exists already (one requirement, FR-120) and stays as it is.
2. **No link is `planned` as a whole today.** Each of the nine has a source in the product. What has none is a part of a link: the owner's own assessment, who merged, and the result of the gate at the merge. These parts are listed under `planned` of their link.
3. **There is one state more than the task asked for:** `absent`, for a record that is not there and will not come (a task without a draft has no intent). Calling it `not_yet` would promise something false.
4. **The overview did not become slower in what can be counted**: the same number of processes in every case. The seconds were taken on a busy machine and differ within their spread (section 5).
5. **Two questions for you** in section 4.

## 2. What changed

| Part | Where |
| --- | --- |
| The nine links as pure functions over facts | `src/factory/application/lifecycle_links.py` (new) |
| Gathering the facts once for all tasks | `src/factory/application/lifecycle.py` (new) |
| The time of a merge commit, from the history that is read already | `views.py` (`_History`, `commit_time`) |
| Fewer processes: the state of a plan file is read once per commit | `plan.py` (`plan_state`), one line |
| The rows of the approved drafts, shared with the public view | `drafts.py` (`approved`) |
| Thin edges | `read.py`, `context.py`, `center/adapters.py`, `resources.py`, `server.py`, `export.py` |
| Contract | `schemas/lifecycle.schema.json`, four fixtures, `envelope.schema.json`, `openapi.json`, `cases.json`, `contract.md` |
| Measuring | `tools/measure_load.py` knows the resource |

No new record type, no write, no model call, no dependency. The types of the page are generated from the schema at build time and are not in Git; `dist` did not change.

## 3. Decisions

- **`state` and `result` are two things.** `state` says whether the record is there; `result` is the record's own word. A failed run is `recorded` with the result `failed`. The states: `recorded`, `not_yet`, `absent`, `stale`, `invalid`, `planned`; each but `recorded` has a `reason`.
- **The latest run counts**, as in `workflow`. Its entries are `current`, all others `history`. A rejection outweighs an approval, as in the core.
- **A merged run stays valid** when the requirement changes later. The `status` of the task is the derived status of the core and can then say `stale`.
- **The signer** is `human_key`, `session` or `plan_grade_1`, from the grade of the record and the role of the key that signed its commit. The name of the signer is not in the answer.
- **An unapproved requirement, plan or test is `recorded` with `approval` null.** The artifact is there; the approval of it is not.
- **Open drafts are chains too**, with their intent alone. The public view leaves them out.
- **Per task, not per requirement**, as the task of this package says (A-4 says "per requirement"). Each row names its requirement, so a page can group.
- **No cache on disk for this answer:** a new process with the records checked needs about half a second (section 5). The server keeps the answer in memory until a branch moves, as for the other resources.
- **The event stream** needed no change: it compares the picture of the server, which moves with every record and merge. A test shows it for the evidence, the approval and the merge.

## 4. Questions for the owner

1. **A requirement for this resource.** None names it. Proposed text: "One reading resource must give, for every task, the links intent, requirement, plan, code, tests, results, review, approval and merge, each from an existing record or artifact, with its identifier, its time, its role or signer and its cost where a record holds it. It must distinguish a link without a source in the product, a link whose record is not there yet, and a link whose record is invalid or no longer counts, the last with the reason."
2. **Who merged, and the gate at the merge.** No record holds them; GitHub does. Shall a record hold them, or does the page keep saying that they are planned?

## 5. Measurements

In the container, `tools/measure_load.py`, 900 records, throwaway keys. Other agents used the same processors, so compare only within a table.

The overview, `main` and this branch in turn, 7 rounds, load 13 to 25:

| Case | main, median (least to most) s | this branch | git | ssh-keygen |
| --- | --- | --- | --- | --- |
| cold | 8.553 (7.622 to 9.367) | 9.070 (6.651 to 11.831) | 70, 70 | 1802, 1802 |
| second request | 0.006 (0.005 to 0.016) | 0.006 (0.003 to 0.040) | 3, 3 | 0 |
| after one new record | 0.373 (0.278 to 0.590) | 0.396 (0.183 to 0.431) | 20, 20 | 2, 2 |
| warm, new process | 0.020 (0.014 to 0.042) | 0.021 (0.012 to 0.031) | 3, 3 | 0 |

An earlier comparison with 3 rounds at a load of about 40 had 15.9 s and 19.6 s for the cold case, with overlapping spreads and the same processes.

The new resource, 3 rounds, load 16 to 23:

| Case | Median (least to most) s | git | ssh-keygen |
| --- | --- | --- | --- |
| cold | 9.104 (7.709 to 9.271) | 84 | 1802 |
| second request | 0.008 (0.005 to 0.008) | 3 | 0 |
| after one new record | 0.514 (0.455 to 0.912) | 33 | 2 |
| warm, new process | 0.341 (0.334 to 0.361) | 38 | 0 |

The measured project has one task with about 280 runs. The processes do not grow with the runs (a test counts them); each further task costs the reading of its files, which was not measured.

## 6. Open and uncertain

- A role run that ended without a review, and its cost, is in no link. The cost of a review is that of its role run.
- The number of tests that ran is not in `results`: it is in `result.json`, one more process per evidence.
- An `intent.md` on the default branch that cannot be read makes the whole answer an error, as for `drafts` today.
- The state `planned` for a whole link is only in the fixture `lifecycle.warning.json`, for the page to draw.
- **What a view needs:** `GET /v0/projects/{project}/lifecycle` through the existing client and stream; the generated types `Lifecycle`, `Link` and `Entry`; a word and a shape for each of the six link states; the labels for the three kinds of signer; `current` beside a state other than `recorded` drawn as "does not count"; `history` folded; `planned` parts as "planned"; costs with null as "not available".

## 7. Tests

- The whole suite in the container: `3124 passed, 17 skipped in 858.80s`.
- `tests/unit/test_lifecycle.py` alone is part of it: the links over facts (each state and its reason, what counts, the signers) and seven tests over temporary projects with throwaway keys (from the run to the merge, a task of a plan, drafts, a changed requirement, a task that cannot be read, the number of processes, the public view).
- The page: `npm ci --ignore-scripts`, `npm run build`, `npm test`: `307 passed (307)`; `dist` is the same after the build.
- Not run: a server with a real project, and any page that shows the resource. There is no view yet.

## 8. Size

About 3,120 lines added and 22 changed in 30 files: `src` 410, tests 316, tool 2; the rest is the contract (most of it fixtures and the schema) and the documents of this session.
