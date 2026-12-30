# C.2-D2, the view: the screen "Engineering"

Branch `wp/c2-v4-d2-view` = `wp/c2-v4-d0` with `wp/c2-v4-d2` merged. 29 Dec 2026. Requirements: FR-120, FR-161, FR-164, FR-166, FR-167, QR-024.

## 1. Read first

1. **The screen "Engineering" is built**: every task of the chosen project with its nine links, from `GET /v0/projects/{project}/lifecycle`. It has no action of its own. The button "New intent" beside the title belongs to the shell and stands on every page of a project.
2. **It is in the public view too**, because the export already holds the resource. Nothing planned is drawn there, and the intent has no link, because the export holds no drafts.
3. **The data of the public export names the planned parts** ("who merged the change"), although no page shows them. That comes from the read model, not from this view; see section 4.
4. No server code, no contract and no export changed.

![Dark](engineering-dark.png)

![Light, with links that no longer count](engineering-light.png)

## 2. What it shows

| State | Drawn as | Colour |
| --- | --- | --- |
| `recorded` | ● Recorded | `--ok` |
| `not_yet` | ○ Not yet | `--info` |
| `absent` | – Absent | `--dim` |
| `stale` | ■ Stale, with "Does not count:" and the reason | `--warn` |
| `invalid` | ✕ Invalid, with "Does not count:" and the reason | `--warn` |
| `planned` | the component `Availability` | `--plan` |

- A part of a link without a source is drawn by `Availability` as "only a part of this link: …", below the record that is there.
- With "Show planned" off, and in the public view, planned links and planned parts are gone.
- The mark of the signer stands at the approval of a change and at the approval of a requirement, a plan and the tests, where the resource names the signer. Nowhere else.
- Earlier records are folded as "Earlier · n". The first task is open, or the one the address names. A closed task still names its stale and invalid links.

## 3. Decisions

- **Records lead to existing screens:** an intent to its draft, a plan and a review to Plans, everything else to the project page with its task and run marked.
- **The word of a plan is the one of the screen Plans** (`PLAN_STATES`), so both say the same.
- **Three words got their shape and colour in the shared `Status`:** `passed`, `rejected` and `changes requested`. Before, they were drawn as unknown (◇). Every screen that shows such a word gains it.
- **The approval of a task that no approval covers** reads "no approval covers it", as the contract says.
- **`null` is "not available"** in the line of details, a cost included. No sum and no duration is computed here.

## 4. Questions for the owner

1. **Shall the public export leave out the planned parts of a link?** The page hides them, but `data/projects-<name>-lifecycle.json` and the data inside the exported page hold their words. A small change in `export.py` could remove them; this package was told not to change the export.

## 5. Open or uncertain

- The row "Engineering, lifecycle chain" of `docs/design/function-map.md` still says "Next". The other rows of that screen (diff, traceability matrix, test results) are not built, and the screen does not mention them.
- A plan and a review lead to the screen Plans, not to the exact plan: that screen has no address per plan.
- Not tested: a real project, a screen reader, a browser other than Edge.

## 6. What was tested

- **The whole suite, once:** `1 failed, 3125 passed, 17 skipped in 477.41s`. The failure was `test_every_screen_without_a_source_quotes_its_row_of_the_function_map`, which counts the unbuilt screens: 17 now, not 18. The count was corrected.
- **After that correction**, not the whole suite again but `test_next.py` (which builds `dist` anew and compares it), `test_export.py`, `test_command_center_contract.py` and `test_lifecycle.py`: `404 passed`. The references: `6 passed`.
- **The page:** `11 files, 377 passed`, among them the states normal, empty, partial, error and loading of this screen, all six states of a link, and the public view in every state.
- **Seen in Edge** with the data of the mock: dark, light, and 480 pixels wide without sideways scrolling. The pictures led to three repairs: a state broke over two lines, "does not count" was repeated in the summary, and the records did not stand level with their row.
- `actionlint`, `make_gate_script.py --check`, `check_packages.py`, `ai_use_log.py`: passed.

## 7. Size

About 235 lines added and 23 changed without `dist`, the pictures and the two documents; about 120 of them are tests. Read `Engineering.tsx` first.
