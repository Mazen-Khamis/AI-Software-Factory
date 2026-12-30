# The public view uses a factory that knows the record of a stop

Branch `wp/c2-public-view-pin`, on `main` at a049a41. Delivered as a bundle, because it changes a workflow file (AGENTS.md, rule 5). It belongs to `wp/c2-stop-records` (#151, ADR-0024).

## Read first

1. `FACTORY_COMMIT` of the shipped `public-view.yml` moves from c500e61 to a049a41 (the merge of #170). Nothing else changes.
2. **Why:** the factory at c500e61 does not know the kind `stop`. From the first such record on, its export refuses the project (`records_invalid`), and the public page stands still. Merges are not affected.
3. **When:** merge it before you ship the gate of `wp/c2-stop-records`, so that one `factory ship` brings both files. If you want the public page to show the fixes of the D9 packages as well, pin a later merge commit instead: the same line.

## Checked

- That the two commits behave as said was tried by the package `wp/c2-stop-records` (its report, section 3): with one stop record, `export --public` ends with exit 1 at c500e61 and with exit 0 at a049a41.
- `tests/unit/test_public_view.py` and `actionlint` in the container: 10 passed; exit 0.
- Not run: the workflow itself on GitHub.
