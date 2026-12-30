# Report: The Resource of the Engineering Network (FR-202, FR-161)

Package 4, part A, of the SYNAPT run, 30 Dec 2026, branch `wp/syn-resources`, started from `wp/syn-project-create` at 17d2770. Core and server only; no page was changed.

## 1. Read first

1. The server answers the engineering network of a project and, for one selected node, what it holds. Both only read. GitHub is never asked.
2. **Two things FR-202 names have no source in the core:** the architecture of a project and a release. Both are `unavailable` with the reason in words. The files that the changes touch stand in the layer of the code, the merges in the layer of the release.
3. **The lines of a diff are not delivered.** The inspector gives the files with the lines added and deleted, and the address of the diff on GitHub.
4. **A single test has no result of its own.** The evidence records one result for all tests of a task, with counts and the names of the failed ones. The inspector says so.
5. The page does not use the resource yet.

## 2. What was built

| Route | Resource | Holds |
| --- | --- | --- |
| `GET /v0/projects/{project}/network` | `network` | layers, nodes, edges, parts, what was cut |
| `GET /v0/projects/{project}/network/{node}` | `network-node` | the content of one node by its kind; an unknown node answers 404 `not_found` |

- `application/network.py` derives the nodes and edges. Every edge names the file, the record or the commit that states it.
- `application/network_node.py` reads one node: requirement, task, plan, change, file, test, run, evidence, review, decision or merge.
- `application/changed_files.py` reads the files and commits of a change from the local clone.
- `application/parts.py` is the one shape for "available, no data, unavailable".
- Schemas, fixtures, mock cases, the contract and `openapi.json` have both resources. The mock answers every node of its network with the example of its kind, so a second task shows the text of the first.

## 3. Decisions

1. **Focus and impact come from the core.** Every node has the lists `focus` and `impact`, itself among them. The page shows these nodes and the edges between them.
2. **Impact ends at a plan it reaches from a task.** A changed task loses the approval of that task only (FR-181). Otherwise every task would touch all others of its plan. Impact that starts at the plan goes on to its runs.
3. **A test is linked to an evidence only if the evidence was made with the current tests of the task.** For an earlier state nothing at the head says which tests it held.
4. **Links between files come from the graph of the code** and are marked `derived`, with the provenance the tool gives. All others are `recorded`.
5. **The public export holds the network of an open project**, without the parts that are only planned. It does not hold what a node contains: that is the text of tasks, tests and findings, which the export did not show before. A project that is not open is refused, as before.
6. **`parts.py` lies in `application`, not in `center`.** The core makes the parts, and the core may not import the server (FR-195).
7. No new command. The two operations stand beside `drafts` in the server, which has no command either.
8. Bounds: the newest 300 runs, 500 files, 20,000 characters of a text, 200 rows of a list. `cut` says how much was left out.

## 4. What is uncertain

- The direction of the links in the graph file. The tool writes "directed: false". The links between files in the sample go from the user to the used file, and the code relies on that.
- The rule in decision 2 is my reading of FR-181, not a sentence of FR-202.
- `focus` and `impact` make the answer large. The project of 900 records below, with all runs on one task, gives 1,363 nodes and 1.2 MB.
- A clone that lacks the commits of a change says so. If they are fetched later, the answer changes only when a branch moves.
- The branch `wp/c2-v4` has a resource `lifecycle` with a similar purpose. Whether the network replaces it is open.

## 5. Checks

- **The whole suite has not passed on the final state.** The one complete run gave 3875 passed, 18 skipped and 2 failed.
- The two failures were exact lists that did not know the new resource (`test_local_cache.py`, `test_measure_load.py`). Both lists were extended, since the new operations only read. The two files then passed (16 tests).
- After that complete run the states of the requirements were changed to be read with one process. `test_network.py` passed on this (11 tests).
- The second complete run was stopped by the machine for lack of memory, without a result. It has to be run again before the merge.
- The checks of the gate script, the packages and the page actions passed.

Load, `tools/measure_load.py`, 900 records, 2 rounds, in the container while other work ran:

| Resource | Case | Median s | git | ssh-keygen |
| --- | --- | --- | --- | --- |
| project | cold | 4.812 | 70 | 1802 |
| network | cold | 5.366 | 83 | 1802 |
| network | second | 0.004 | 3 | 0 |
| network | after one new record | 0.514 | 33 | 2 |
| network | warm | 0.197 | 6 | 0 |

One node took 0.15 to 0.23 seconds and 15 to 18 processes on the same project, in an earlier run on a less loaded machine.

With 5 and with 40 more tasks and requirements, selecting a node starts the same 13 to 15 processes, and the network 13, once the overview is derived.
What grows with the tasks is the resource `overview`, which every request of the server derives first: 74 processes with 5 tasks, 319 with 40. That was so before this package. It is kept on disk until a branch moves.

## 6. Size

About 750 lines of code, 210 lines of tests and 6,100 lines of schemas, fixtures and contract. This is more than one package should have. The schemas and fixtures are one per kind of node, and a part without them could not be used by the page.
