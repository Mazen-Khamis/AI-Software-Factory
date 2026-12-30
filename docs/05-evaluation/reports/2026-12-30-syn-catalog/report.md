# Report: The Action Catalog (FR-196, ADR-0025)

Package 1 of the SYNAPT run, 30 Dec 2026, branch `wp/syn-catalog`, started from `main` at 1c7bc5d.

## 1. Read first

1. Every action of the factory now has one entry in `src/factory/application/actions.py`: 51 entries, 21 read-only, 17 pre-authorised, 13 approval required. The classes are those of the table in ADR-0025.
2. The only visible change: every dialog of the page now starts with two rows, "Class" and "Effect". Please read the effect sentences; they are new texts.
3. The catalog permits nothing. No check of the core, no policy and no gate reads it.
4. Two actions of FR-199 have no entry, because the core has no such operation: "create a project" (package 3 adds it) and "ask for a plan draft from an approved intent" (section 4).
5. The contradictions of ADR-0025 are not corrected, as ordered. Only number 4 is gone, because the second list it stood in is gone.

## 2. What was built

| Part | What it does now |
| --- | --- |
| `application/actions.py` | the catalog: a closed tuple of frozen entries, no logic |
| `center/routes.py` | takes path, fields, bounds, words and `owner` of the 17 operations from the catalog |
| `center/jobs.py`, `center/carry_on.py` | the list of long operations and the words of the watcher come from the catalog |
| `tools/make_page_actions.py` | writes `center/next/src/actions.ts`; `--check` says whether it is current |
| `Confirm.tsx` | shows class and effect; `dist/` is built again |
| `tests/unit/test_actions.py` | compares the catalog with parser, routes, contract and page, in both directions |

After a change of the catalog: `python tools/make_page_actions.py`, then `npm run build` in `src/factory/center/next`.

**Unchanged in behaviour.** The old and the new code were compared in a script that is not kept. The 17 routes have the same path pattern, fields, `owner` and words. The 20 operations of the page have the same label, address, command, field and `owner`. The existing tests of the routes pass unchanged. In `test_carry_on.py` one line reads the words from their new place and expects the same words.

## 3. The comparison with the command line

`factory --help` has 41 subcommands (with those of `approve`, `plan`, `session`, `gm` and `projects`).

| Question | Answer |
| --- | --- |
| Commands without an entry | none |
| Options without an entry | none; the seven shared options, such as `--project` and `--json`, are not listed |
| Entries without a command | one: `askAssistant`, `POST /v0/ask` |
| POST routes of the contract without an entry | none |
| Entries for one command | `intent` 4, `merge` 2, `approve task` 2, `approve plan` 2, `serve` 2, `init` 2, `ship` 2 |

Three things are outside the comparison on purpose:

- The reading routes (`GET`) of the contract. They are resources, not actions. ADR-0025 says "partly, as reading resources".
- `carry-on`: the server asks the core for it inside its own process. It reads only, and no person can call it.
- `GET /v0/jobs/{job}` and the event stream, for the same reason.

## 4. The actions open to a manager

The field `prepared_by` names the managers. FR-199 gives one first scope for both, so both are named in each.

| Action of FR-199 | Entry |
| --- | --- |
| submit an intent | `submitIntent` |
| answer the clarifying questions | `answerQuestions` |
| start, pause, resume a plan | `startPlan`, `pausePlan`, `resumePlan` |
| create a project | none; no operation in the core yet |
| ask for a plan draft from an approved intent | none; no operation in the core |

About the last row: it is a part of `factory intent`, not an operation of its own. An intent is never approved in the core. The drafting agent writes a plan by itself when the intent needs more than one task; `submitIntent` and `answerQuestions` lead to it. `continueDraft` only takes this process up again. It is not open to a manager, because FR-199 does not name it. If the owner wants a separate step, it needs an operation first.

## 5. Contradictions of ADR-0025 that remain

| No. | State |
| --- | --- |
| 1, 2, 3 | remain. The entry `approvePlan` has no reason, because no command asks for one |
| 4 | gone: `approvePlanDraft` names `plan` and `states`. The page shows no other text for it |
| 5 | remains. `closeSession` needs a session and has no policy kind, as the table says |
| 6 | remains. `bound_to` names what the person saw; the core compares it only where the input `head` is sent |
| 7, 8 | remain; `keys.py` and `app.py` are not touched |
| 9 | remains: `pausePlan` has `owner=True`. The branch for the pause changes this in the catalog and writes `actions.ts` again |
| 10 | remains; `READING` is not touched |

## 6. Decisions

1. A decision on a change is one operation in the contract (`decideChange`) and two commands. The catalog has two entries, `approveChange` and `rejectChange`, the names the page uses.
2. A decision on a blocker is one command and one operation. The catalog has one entry, `decideBlocker`, with two choices. The page keeps its two buttons, "Retry" and "Abandon".
3. An entry holds the command twice: `typed` is what a person types and the page shows, `words` is what the server hands to the core. They differ today (`--session`, `--no-wait`, a text in a file), and the behaviour had to stay.
4. "May go on without a click" is not yes or no, but the words that are started then. For a draft they differ from those of a click (`--collect`).
5. Four entries point to a function outside the application layer: `serve`, `serve-session`, `export` and `askAssistant`. Their functions are in `factory.center`.
6. The route of a decision on a change and its words in `adapters.py` stay as they are, because they work in another way. A test compares them with the catalog.

## 7. Open

- The bound of 4000 characters for an intent holds in the command center only. The command line has no bound for it.
- An effect sentence is checked by nothing. A wrong sentence would mislead a person, but lift no check.
- The terminal does not show class and effect. FR-196 asks for it "before an action is confirmed", and the brief named the dialog of the page.

## 8. Checks

In the agent's own container.

| Check | Result |
| --- | --- |
| whole unit suite | 3588 passed, 18 skipped, in 9 min 24 s |
| `tests/unit/test_actions.py` | 201 passed |
| page tests (`npx vitest run`) | 339 passed, 9 files |
| `tsc`, `npm run build` | no error |
| `dist/` byte for byte (`test_next.py`) | passed, in the suite |
| `make_page_actions.py --check` | ok |
| `make_gate_script.py --check` | ok |
| `check_packages.py` | ok |
| `check_protected_files.py origin/main HEAD` | no finding, exit code 0 |
| `actionlint` | not run; no workflow changed |

## 9. Size

18 files, 700 lines added and 102 removed. This is over 400, because the catalog (241 lines), its test (161), its generator (92) and the report (106) are new. The change of the existing Python code is about 60 lines.
