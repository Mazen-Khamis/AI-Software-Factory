# Report: function map, vision proposal and ADR-0025 to 0027 (package 2), 30 Dec 2026

Branch `wp/docs-30-dec`, against `main`.

## 1. Read first

1. **Please check one answer.** Question 9 of the night run asked "May a pause work without a session?", and the answer was yes. The brief of 30 Dec says "the pause is its own action". ADR-0025 now holds both: the pause works without a session, and it is an action apart from the resumption. If only one was meant, its open point 2 needs one word less.
2. ADR-0025, ADR-0026 and ADR-0027 stay **proposed**; "Accepted by" stays open.
3. Pausing without a session needs an addition to ADR-0019, point 3, an accepted record. Proposed sentence: "A pause needs no open session: it only stops work. A resumption keeps the rule of this point."

## 2. What was changed

- **Function map, row "Visual language", and vision proposal, A-6 and D0:** shadcn/ui, Tailwind and Storybook are gone. They now say: CSS on `tokens.css` and own React components, libraries per ADR-0017 and ADR-0028. Each file has one sentence on the correction of 30 Dec 2026.
- **ADR-0025:** open points 1 and 2 are answered, and the note on ADR-0019 follows the answer.
- **ADR-0026:** the assistant and the General Manager would be two entries. Whether the assistant enters the registry was not asked and stays open.
- **ADR-0027:** open point 2 is answered.

## 3. Not changed

- **The path of the design file.** #218 renames it to `concept-v7.html` and is not merged yet. Naming the new path here would point to a file that is not there, and both branches would change the same lines. #218 does it; the two branches touch different lines and merge in any order.
- The function map, section 2, still says that a pre-authorised action needs "the open session". That contradicts the answer to question 9 (ADR-0025, contradiction 1); the brief did not ask for this change.

## 4. Checks

- `test_references.py`, `test_ai_use_log.py`, `test_shells_of_the_guides.py` in the agent's container: 67 passed. The whole suite was not run locally, since no code changed; CI runs it.
- `check_protected_files.py origin/main HEAD`: no finding. `make_gate_script.py --check` and `check_packages.py`: ok.
- A trial merge with #218 has no conflict.
