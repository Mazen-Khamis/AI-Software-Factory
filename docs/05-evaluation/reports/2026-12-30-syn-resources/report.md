# Report: The Read Resources of SYNAPT (FR-201 to FR-204, FR-161)

Package 4 of the SYNAPT run, 30 Dec 2026, branch `wp/syn-resources`, started from the head of `wp/syn-project-create`, 17d2770. Two agents built it in parallel; each part has its own report beside this one: [the engineering network](report-network.md) and [memory, registry and settings](report-workspace.md).

## 1. Read first

1. Five new resources, all read only: the engineering network, the content of one of its nodes, the memory graph, the agent registry and the settings. The pages come later.
2. **"Propose a change" of an agent (FR-203) is not built.** The core has no operation that opens a draft change of the factory. The registry shows the file, the entry as it is now and the steps to type. This half of FR-203 needs an operation first.
3. **No source in the core yet:** the architecture of a project, a release, the lines of a diff (the address on GitHub is there), a result per single test, the skills of an agent, the use of the drafting agents. Each is said in words, never as zero.
4. **The settings ask GitHub only for a project whose session is open.** IR-025 forbids a reading route to call GitHub. Otherwise these checks say "not asked".
5. **`factory doctor` changed:** one more check (the login of `gh` and its scopes), the option `--local`, and three more fields per check with `--json`.
6. Please look at one line of a test of SR-059 in `tests/unit/test_managers.py`: the two modules that add up the use of the managers joined the guarded list. No check of the core and no gate may use them either.

## 2. One rule for the states of a part

Every resource has `parts`. For each part the state is one of:

| State | Meaning |
| --- | --- |
| `available` | there is a value. A reason that begins with "not complete" says what could not be read |
| `no_data` | the source was read and holds nothing yet |
| `unavailable` | nothing could be read, with the reason. A reason that begins with "planned" means: no source exists yet |

The two parts had two readings of "only a piece could not be read". They were joined into this rule when the branches were merged, with one helper, `src/factory/application/parts.py`.

## 3. Checks

In the agent's own container, on the merged state.

| Check | Result |
| --- | --- |
| whole unit suite | 3911 passed, 18 skipped, in 9 min 58 s. After it one commit of `wp/syn-project-create` was merged in (the mock refuses a creation from the page); the core check ran the whole suite again on that |
| `make_page_actions.py --check`, `make_gate_script.py --check`, `check_packages.py` | ok |
| `check_protected_files.py origin/main HEAD` | no finding |
| `actionlint` | not run; no workflow changed |

The reports of the two parts say that their whole suite had not passed on their last state, because the machine was short of memory. The run in this table replaces that.

## 4. Size

About 1,600 lines of code, the rest are tests, schemas, fixtures and the contract. This is far over 400. The brief names the four resources as one package, and the pages need all of them.
