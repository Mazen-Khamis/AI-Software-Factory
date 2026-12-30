# Report: the design file is now `concept-v7.html` (package 2b), 30 Dec 2026

Branch `wp/design-concept-v7`, against `main`.

## 1. Read first

1. **ADR-0028 (accepted) still names the old path** `docs/design/reference-v4.html` in its context, point 1. An agent does not change an accepted record (AGENTS.md, rule 3). Proposed: the owner leaves it, since the path was right on the day of the decision, or corrects it with an owner's commit.
2. The function map is still the map of V4: its tables name the screens of V4. This package adds only the sentence that was asked for.

## 2. What was changed

- `docs/design/reference-v4.html` is renamed to `docs/design/concept-v7.html`, with no change to its content.
- Its links in the function map, in the proposal for vision 1.4 and in the skill `command-center-ui` name the new path.
- The function map says that the design concept is SYNAPT V7 since 30 Dec 2026, a concept and not a template to copy.

Reports and AI use logs keep the old path: they are history. The same goes for the file's name in point 3 of the context of ADR-0028, which is another file.

## 3. Decisions taken

- The function map also said "The HTML reference is a **template**". That would contradict the new sentence, so the word is now "concept".
- `vision-1.4-proposal.md` lists the file as a source it was compared with. That comparison was made with V4, which now exists only in the history of the repository.

## 4. Open

- `tokens.css` on `wp/c2-v4` names the old path in a comment. It changes with package D0b, which rewrites those lines.

## 5. Checks

- `test_references.py`, `test_ai_use_log.py`, `test_shells_of_the_guides.py` in the agent's container: 67 passed. The whole suite was not run locally, since no code changed; CI runs it.
- `check_protected_files.py origin/main HEAD`: no finding. `make_gate_script.py --check` and `check_packages.py`: ok.
- 40 lines added, 4 removed; the design file itself moved without a change.
