# Report: The Check of the Core of SYNAPT

Package 5 of the SYNAPT run, 30 Dec 2026, branch `wp/syn-core-check`, started from the head of `wp/syn-resources`, b709b58. This branch adds this report and its AI use log, and no code.

## 1. Read first

1. **The core is green.** The whole suite passes, and every new route answers. The page packages may start.
2. This is a check with the mock server and with a replaced GitHub and a replaced model. Nothing was tried against the real GitHub or a real model.
3. The check found one fault, and it is corrected in the package that had it (section 3).

## 2. What was checked

| Check | Result |
| --- | --- |
| whole unit suite, at b709b58 | 3912 passed, 18 skipped, in 10 min 23 s |
| contract and catalog (`test_command_center_contract.py`, `test_actions.py`) | 472 passed |
| `factory serve --mock`, every route the contract has beyond `main` | 17 of 17 called, 0 bad |
| `make_page_actions.py --check`, `make_gate_script.py --check`, `check_packages.py` | ok |
| `check_protected_files.py origin/main HEAD` | no finding |

Each answer of a route was also compared with the schema of the contract. Every one of the 23 nodes of the example network was opened, and every one of the 8 suggested questions was asked. The list is in section 5.

Two answers must be refusals, and are: a request without the token of the page gives 403, and a request to run a prepared action by its id finds no route, 405.

## 3. What was found

The mock answered "done" to the creation of a project from the page. The real core always refuses this (`frame_needs_human_key`, see the report of `wp/syn-project-create`). A demonstration would have shown something that does not exist. Corrected in `wp/syn-project-create`, commit 16ce953, with a test; `wp/syn-resources` was brought to it, and the whole suite and all routes were run again on the result.

## 4. How to run it again

```
factory serve --mock
```

The script that called the routes is not kept in the repository. It reads the routes from `openapi.json` and compares them with those of `main`.

## 5. The calls

```
ok  200 GET /v0/manager  done
ok  200 GET /v0/projects/trusscalc/manager  done
ok  200 GET /v0/projects/beamcheck/manager (restricted) done
ok  200 GET /v0/projects/trusscalc/network  done
ok  200 GET /v0/projects/trusscalc/network/requirement.REQ-0001  done
ok  200 GET /v0/projects/trusscalc/network/requirement.REQ-0002  done
ok  200 GET /v0/projects/trusscalc/network/task.TASK-0001  done
ok  200 GET /v0/projects/trusscalc/network/task.TASK-0002  done
ok  200 GET /v0/projects/trusscalc/network/task.TASK-0003  done
ok  200 GET /v0/projects/trusscalc/network/plan.PLN-20261201T080000Z-1a2b3c  done
ok  200 GET /v0/projects/trusscalc/network/change.1f0c9a7be2d45836a1c7e09b3d52f6847ac01b9e  done
ok  200 GET /v0/projects/trusscalc/network/change.bddba521e41ade26bd019afe1ad48f194d6a66cf  done
ok  200 GET /v0/projects/trusscalc/network/file.6a2657e43a4ff7d8  done
ok  200 GET /v0/projects/trusscalc/network/file.b4ac2cd4aedf3049  done
ok  200 GET /v0/projects/trusscalc/network/test.c5491200a08a79a8  done
ok  200 GET /v0/projects/trusscalc/network/test.a501208662c531f5  done
ok  200 GET /v0/projects/trusscalc/network/test.6ae03140baa4aae9  done
ok  200 GET /v0/projects/trusscalc/network/run.RUN-20261201T083011Z-5b7c21  done
ok  200 GET /v0/projects/trusscalc/network/run.RUN-20261201T091502Z-3f9a0c  done
ok  200 GET /v0/projects/trusscalc/network/run.RUN-20261202T140733Z-a81c27  done
ok  200 GET /v0/projects/trusscalc/network/evidence.EV-20261201T085210Z-90af3e  done
ok  200 GET /v0/projects/trusscalc/network/evidence.EV-20261201T094120Z-6e2f18  done
ok  200 GET /v0/projects/trusscalc/network/review.REV-20261201T085900Z-0c4d1a  done
ok  200 GET /v0/projects/trusscalc/network/review.REV-20261201T095200Z-5e6f7a  done
ok  200 GET /v0/projects/trusscalc/network/decision.REJ-20261201T090540Z-ab12cd  done
ok  200 GET /v0/projects/trusscalc/network/decision.APR-20261201T103344Z-c07e55  done
ok  200 GET /v0/projects/trusscalc/network/merge.554b3e0e4c818151d99f64e44acad50bdf80a945  done
ok  404 GET /v0/projects/trusscalc/network/task.TASK-9999 (unknown) usage not_found
ok  200 GET /v0/memory  done
ok  200 GET /v0/projects/trusscalc/memory  done
ok  200 GET /v0/agent-registry  done
ok  200 GET /v0/settings  done
ok  200 GET /v0/settings?refresh=1  done
ok  200 GET /v0/memory?case=empty  done
ok  200 GET /v0/agent-registry?case=empty  done
ok  200 GET /v0/settings?case=empty  done
ok  200 GET /v0/memory?case=partial  done
ok  200 GET /v0/agent-registry?case=partial  done
ok  200 GET /v0/settings?case=partial  done
ok  503 GET /v0/memory?case=error  environment registry_unreadable
ok  503 GET /v0/agent-registry?case=error  environment config_unreadable
ok  503 GET /v0/settings?case=error  environment core_not_answered
ok  200 POST /v0/projects/trusscalc/tasks/TASK-0001/heads/aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa/approve  done
ok  200 POST /v0/projects/trusscalc/plans/PLN-20261201T080000Z-1a2b3c/heads/aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa/a  done
ok  409 POST /v0/new-projects/plates/open  refused frame_needs_human_key
ok  202 -> job done POST /v0/manager/questions [What waits for me?] done
ok  202 -> job done POST /v0/manager/questions [What should we focus on?] done
ok  202 -> job done POST /v0/manager/questions [Give me an overview of the workspace.] done
ok  202 -> job done POST /v0/manager/questions [I want to create a project.] done
ok  202 -> job done POST /v0/projects/trusscalc/manager/questions [What waits for me in this project?] done
ok  202 -> job done POST /v0/projects/trusscalc/manager/questions [Where does the plan stand?] done
ok  202 -> job done POST /v0/projects/trusscalc/manager/questions [What are the roles doing?] done
ok  202 -> job done POST /v0/projects/trusscalc/manager/questions [I want to describe a new task.] done
ok  200 POST /v0/manager/conversations  done
ok  200 POST /v0/projects/trusscalc/manager/conversations  done
ok  200 POST /v0/manager/prepared/PRA-20261230T080000Z-1a2b3c/dismiss  done
ok  200 POST /v0/projects/trusscalc/manager/prepared/PRA-20261230T080000Z-1a2b3c/dismiss  done
ok  403 POST /v0/manager/conversations without the token
ok  405 POST /v0/manager/prepared/{prepared}/run (no such route)
new routes in the contract: 17 called: 17 not called: []
bad: 0
```
