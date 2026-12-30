# Report: Engineering, Inbox and Live Operations (FR-202, FR-161, FR-167)

Package 9 of the SYNAPT run, 30 Dec 2026, branch `wp/syn-page-engineering`, started from `wp/syn-page-shell` at df3febe.

## 1. Read first

1. **The page "Engineering" is now the network of FR-202.** The list of chains that was there before is the next tab, "Chains". Its address is the same as before.
2. **The screens "Graph" and "Traceability" are gone as screens.** Traceability is a table below the network. The graph is replaced by the network. Both old addresses lead to the network.
3. **Architecture and release are planned.** The core does not read them yet. The page says this with the reason of the core.
4. **Five performance figures of the concept are only named as planned** (cost per completed task, lead time, first-pass rate, time of the owner, rework rate). No record measures them.
5. The page was tried only with the example data of the contract, not with a real project.
6. No file of the core or the server changed.

## 2. How to look at it

`factory serve --mock`, then the address it prints. Open trusscalc, then "Engineering". Click a node. Press "Focus" or "Impact". The mock server answers a node with the one example of its kind, so another node of the same kind shows the same content.

## 3. What was built

**The network.** The layers stand from top to bottom in the order of the core. A layer that is too wide goes on in the next row. The lines run in the gaps between the nodes. A dashed line was found in the code by a tool; a dashed border belongs to an earlier run. You move with the mouse or with the buttons. The first look is large enough to read; "Fit" shows everything.

![The network and the traceability](screenshots/projects-trusscalc-network-dark.png)

**Three views.** Overview shows every record. Focus shows the chosen node and what it is linked to. Impact shows what follows from it. The core gives both lists; the page computes nothing. The view and the node are in the address, so a reload and "back" keep them.

![Impact of a run](screenshots/network-impact-light.png)

**The inspector.** It stands beside the drawing and shows the real content of all eleven kinds: requirement, task, plan, change, file, test, run, evidence, review, decision and merge. An identifier leads to its node. A long text is folded. What the core cut is said with its amount. Only addresses of github.com become links to the outside.

![A change with its files and the diff](screenshots/network-change-light.png)

**The list.** "The same as a list" has every node by layer with every link. The keyboard reaches it. The public view has the list and no drawing. Its inspector shows only what the network holds and sends no request.

![An empty project](screenshots/network-empty-light.png)

**Inbox.** Two parts: Open and History. Open is grouped by what an item needs: "Approval required" or "Pre-authorised". The first brief stands open. Each option says what it does. Drafts that wait for the owner stand below. History has every signature and what the plans approved.

![Inbox](screenshots/decisions-dark.png)

**Live Operations.** New at the top: a choice of the project and one table with all projects. A plan that is not finished now says whether a process of this server runs it.

![Live Operations](screenshots/operations-dark.png)

More pictures: [143 records](screenshots/network-many-dark.png), [1366x768](screenshots/network-1366-dark.png), [history](screenshots/decisions-views-history-light.png), [inbox in light](screenshots/decisions-light.png), [operations in light](screenshots/operations-light.png).

## 4. Decisions

- **One screen for one thing.** The network holds what the graph and the traceability showed. "Chains" stays, because it also shows who signed and why something is stale.
- **No separate filter by requirement.** The concept has one. "Impact" of a requirement does the same.
- **Own places instead of a layout of Cytoscape**, as in the memory. The same records always give the same picture.
- **"not approved" now has the sign ▲ and the colour of attention** on every screen. Before it was a neutral ◇.
- **The groups of the inbox come from the action catalog of the core**, by the first option of an item.
- **Drafts are not counted in "Needs you"**, because the inbox of the core does not hold them.

## 5. Uncertain or missing

- With many records, many lines share a gap and are hard to follow in Overview. Focus is the way to read them. The test of the places used 900 nodes; the browser drew 143.
- The link of the memory "Open it in the traceability" opens the network, but does not choose the requirement. The file belongs to another package. It can use the address `network/nodes/requirement.<id>`.
- The decision on a blocker is not in History, because no chain holds it. A link leads to the activity.
- A recommendation and the risks of a decision are still planned: no record holds them.
- The badge "Inbox 4" and "Needs you 3" differ in the mock, because the example files hold different numbers.

## 6. Checks

Run in the container on 30 Dec 2026. The whole Python suite was not run here; the coordinator runs it.

```
npx tsc --noEmit                           no output
npx vitest run                             Tests  594 passed (594)
npx playwright test                        62 passed (12.0s)
related Python tests (page, export, ...)   590 passed in 65.38s
tools/check_protected_files.py             protected-files: no finding.
tools/make_gate_script.py --check          ok
tools/check_packages.py                    ok
tools/make_page_actions.py --check         ok
```

Before this package vitest had 550 tests. In one earlier run two older tests that open every screen passed their limit of 5 seconds, while another container was working too. In the next run they needed about 2.4 seconds. They can fail again on a busy machine.

## 7. Size

Lines added and removed: source 616 and 265, tests 366 and 121. No new library.
