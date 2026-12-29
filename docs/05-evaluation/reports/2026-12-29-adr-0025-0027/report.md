# Decision records ADR-0025 to ADR-0027 (proposed), 29 Dec 2026

Branch `wp/adr-0025-0027`, base `main` at a049a41. For #185, #186 and #187, which stay open: nothing is built.

## Read first

1. **A protection two accepted records name is not built.** ADR-0020 says a role run is refused for a project that is not `open` unless its frame names the provider. No code checks this, and the frame has no field for it. A reviewing role would send the diff of a `restricted` project to its provider (ADR-0026, context 3). This should not wait for the registry.
2. **"Raise the budget" is no action today.** The command the General Manager prepares for a plan over its budget, `approve plan`, writes nothing unless the owner changed the plan file first (ADR-0025, contradiction 2).
3. The table of all actions in ADR-0025 is what to review: a wrong class would mislead, although it lifts no check.
4. ADR-0027 needs changed requirements first (FR-174, FR-188, FR-189, SR-054, IR-034, vision R6 and 3a). The wording is proposed in the record.
5. The vision 1.4 proposal names itself RC-022, but that number is taken since 28 Dec 2026.

## What changed

- Three new records, status `proposed`, "Accepted by" left at "Open": [ADR-0025](../../../03-architecture/adr/ADR-0025-action-catalog.md), [ADR-0026](../../../03-architecture/adr/ADR-0026-role-registry.md), [ADR-0027](../../../03-architecture/adr/ADR-0027-prepared-actions.md).
- Their entries in `docs/README.md` and `docs/03-architecture/system-architecture.md`. Both still called ADR-0023 and ADR-0024 proposed; they are accepted, so this is corrected in the same lines.

## Decisions proposed

- **ADR-0025:** one catalog in the core with the classes read-only, pre-authorised and approval required. The classes describe and permit nothing; policy and gate do not change.
- **ADR-0026:** the roles as one data file inside the factory's package. The file grants nothing: rights stay in code and in signed files. A project may restrict roles and models in its signed frame, and can never drop a role a rule selects.
- **ADR-0027:** the General Manager prepares an entry of the catalog as unsigned operational state. The person confirms it in the ordinary dialog of the action. It expires after 24 hours or when its subject changes, and nothing ever counts it. Approvals, rejections, decisions and merges are not prepared.

## Questions for the owner

1. ADR-0026: refuse role runs, and leave out of `gm run`, every project that is not `open`, at once? Recommended: yes.
2. ADR-0025: must a pre-authorised action have an open session, as the function map says? The code does not ask for one. Recommended: leave it so.
3. ADR-0025: should a pause work without a session? Recommended: yes; it needs an addition to ADR-0019, point 3.
4. ADR-0027: do the assistant and the General Manager stay two in the first version? Recommended: yes.
5. ADR-0018 is accepted for its points 2 and 3 only, yet every route follows its point 1. Accept point 1 as well?

Additions accepted records would need: ADR-0016 (mark an intent a model wrote), ADR-0019 point 3 (only for question 3), ADR-0020 points 1 and 5, ADR-0021 points 2 to 5 and 7, ADR-0022 (b) (closing a session needs no kind).

## Open and uncertain

- The other contradictions between code, page and records are in ADR-0025, section "Contradictions found". None is corrected here.
- ADR-0021 names a state `done` for a proposal; neither the code nor the schema has it.
- The vision 1.4 proposal calls a prepared action "a record" in section 3a, and operational state in decision A-3. ADR-0027 follows A-3.
- The classes, signers and policy kinds in the table were read from the code by hand. A script compared only the names of commands and operations.

## What was tested

In the container, on this branch:

- A throwaway script (not in the repository) compared the table of ADR-0025 with the parser and `routes.ACTIONS`: 41 commands and 17 operations, none missing in the table.
- `pytest tests/unit/test_references.py tests/unit/test_protected_files.py`: "26 passed in 6.32s". Before that, with `test_reviewer.py`: "42 passed in 149.81s".
- `make_gate_script.py --check` and `check_packages.py`: "ok". `ai_use_log.py` lists the entry of this session as number 133. `actionlint`: no finding.
- Not run: the full suite, because no code changed.

## Size

394 added lines, 329 of them the three records: three decisions in one package, as the task asks.
