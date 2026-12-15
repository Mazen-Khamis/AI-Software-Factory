"""Tests of plans: one approval for several tasks, the budget and the pause of a plan (RC-015, ADR-0019, proposed).

FR-181 (the plan record and its approval; AT-1, AT-2 of ADR-0019) and FR-182 (the budget checked before every
start; AT-11). The project is the temporary one of the command line tests with the test adapter; a plan of its
two tasks is committed on `main` by hand, as `approve plan --from` would merge it. Nothing here calls GitHub.
"""

from datetime import timedelta

import pytest
import yaml

from factory import plan as plan_module
from factory import roles
from factory.records_branch import Record
from factory.status import APPROVED, NOT_APPROVED, STALE, Permitted, Waiting, derived_status, start_permission
from helpers.cli_project import CliProject
from helpers.records_project import fixture
from helpers.task_project import OTHER_TASK, SUPPORT_FILE, TASK, TEST_FILE

PLAN = "PLN-20261213T100000Z-1a2b3c"
OTHER_TEST = "tests/acceptance/test_report.py"


def plan_text(minutes=80, cost=0.42, attempts=3, team=None):
    plan = {"schema": "factory/plan/1", "id": PLAN, "intent": TASK, "goal": "Forces as a list, then printed as a table.",
            "tasks": [{"id": TASK, "purpose": "Return the forces as a list."},
                      {"id": OTHER_TASK, "purpose": "Print the list as a table.", "after": [TASK]}],
            "attempts": {"max": attempts}, "budget": {"minutes": minutes, "cost_usd": cost, "basis": "a test"}}
    tasks = {TASK: yaml.safe_load(fixture("task.yaml")), OTHER_TASK: yaml.safe_load(other_task())}
    plan["team"] = roles.select(plan, tasks) if team is None else team           # the team the rules give (FR-185)
    return yaml.safe_dump(plan, sort_keys=False).encode("utf-8")


def other_task():
    return fixture("task.yaml").replace(b"id: TASK-0001", b"id: TASK-0002").replace(b"REQ-0001", b"REQ-0002") \
        .replace(TEST_FILE.encode(), OTHER_TEST.encode()).replace(b"src/trusscalc/", b"src/report/")


@pytest.fixture
def made(tmp_path, monkeypatch, capsys):
    """The project with a plan of its two tasks on main; the second task has a requirement and a test of its own."""
    project = CliProject(tmp_path, monkeypatch, capsys)
    # its own allowed paths: two tasks of a plan whose paths overlap run one after the other (FR-184, test_plan_run)
    other = other_task()
    project.project.commit("main", {
        f"plans/{PLAN}.yaml": plan_text(),
        "requirements/REQ-0002.yaml": fixture("requirement.yaml").replace(b"REQ-0001", b"REQ-0002"),
        "tasks/TASK-0002.yaml": other,
        OTHER_TEST: b"def test_report():\n    assert False, 'not implemented yet'\n",
    })
    project.project.git("push", "--quiet", "origin", "main")
    return project


def covers_of(answer):
    return {(c["kind"], c["ref"]): c["state"] for c in answer.json["data"]["covers"]}


def permission(made, task):
    return start_permission(made.project.read(), made.project.repo, made.project.main, task)


# ---------------------------------------------------------------- FR-181: one approval for every task

@pytest.mark.req("FR-181")
def test_approve_plan_signs_one_approval_of_states_that_covers_the_frame_the_plan_and_every_task(made):
    approved = made.factory("approve", "plan", PLAN)
    assert approved.code == 0, approved
    (record,) = made.records()
    assert f"approval {record.id} written" in approved.out and approved.next == f"factory plan status {PLAN}"
    assert record.kind == "approval" and record.data["plan"] == PLAN and record.signer == "owner@role-human"
    kinds = [(c["kind"], c["ref"]) for c in record.data["covers"]]
    assert kinds == [("frame", "trusscalc"), ("plan", PLAN), ("requirement", "REQ-0001"), ("task", TASK), ("tests", TASK),
                     ("requirement", "REQ-0002"), ("task", OTHER_TASK), ("tests", OTHER_TASK)]
    # the summary is shown before the signature: the goal, every task with its purpose and allowed paths, the budget
    notes = approved.out
    assert notes.index("signs: approval of the plan") < notes.index("Forces as a list, then printed as a table.") \
        < notes.index(f"{TASK}: Return the forces as a list.; may change src/trusscalc/") \
        < notes.index(f"{OTHER_TASK} (after {TASK}): Print the list as a table.") < notes.index("budget: 80 minutes of runs, 0.42 USD") \
        < notes.index("approves: plan")
    # both tasks are permitted to start from this one approval (AT-1)
    for task in (TASK, OTHER_TASK):
        permitted = permission(made, task)
        assert isinstance(permitted, Permitted) and permitted.approval_id == record.id, task
    # a repeat writes nothing
    again = made.factory("approve", "plan", PLAN)
    assert again.code == 0 and "exists already; nothing was written" in again.out and len(made.records()) == 1
    assert again.next == f"factory plan status {PLAN}"


@pytest.mark.req("FR-181")
def test_a_state_of_one_task_that_changes_afterwards_lapses_the_cover_of_that_task_only(made):
    assert made.factory("approve", "plan", PLAN).code == 0
    made.project.commit("main", {"requirements/REQ-0002.yaml": fixture("requirement.yaml").replace(b"REQ-0001", b"REQ-0002")
                                 .replace(b"statically determinate", b"any")})
    assert isinstance(permission(made, TASK), Permitted)                                     # AT-2: task 1 keeps its approval
    waiting = permission(made, OTHER_TASK)
    assert isinstance(waiting, Waiting) and any("approves the requirement of REQ-0002 in the state" in reason for reason in waiting.reasons)
    assert derived_status(made.project.read(), made.project.repo, made.project.main, OTHER_TASK).status == STALE
    status = made.factory("plan", "status", PLAN, "--json").json["data"]
    assert [t["status"] for t in status["tasks"]] == [APPROVED, STALE] and status["approval"] is not None


@pytest.mark.req("FR-181")
def test_a_change_of_the_plan_file_lapses_the_whole_approval(made):
    assert made.factory("approve", "plan", PLAN).code == 0
    made.project.commit("main", {f"plans/{PLAN}.yaml": plan_text(minutes=200)})           # the budget is raised: a new signature
    for task in (TASK, OTHER_TASK):
        waiting = permission(made, task)
        assert isinstance(waiting, Waiting) and any(f"approves the plan {PLAN} in the state" in reason for reason in waiting.reasons), task
    approved = made.factory("approve", "plan", PLAN, "--json")
    assert approved.code == 0 and approved.json["data"]["written"] is True
    assert isinstance(permission(made, TASK), Permitted)


@pytest.mark.req("FR-181")
def test_the_single_approval_of_a_task_and_the_approval_of_a_plan_do_not_stand_in_for_each_other(made):
    assert made.factory("approve", "task", TASK).code == 0                   # the approval of one task covers that task only
    assert isinstance(permission(made, TASK), Permitted) and isinstance(permission(made, OTHER_TASK), Waiting)
    assert derived_status(made.project.read(), made.project.repo, made.project.main, OTHER_TASK).status == NOT_APPROVED
    status = made.factory("plan", "status", PLAN, "--json")
    assert status.code == 0 and status.json["data"]["approval"] is None and status.json["next"]["command"] == f"factory approve plan {PLAN}"


@pytest.mark.req("FR-181")
def test_a_plan_approval_that_does_not_fit_its_form_is_refused_by_the_records_branch(made):
    made.project.approve(TASK)                                                           # a plain approval of states
    record = yaml.safe_load(fixture("approval-plan.yaml"))
    record["covers"] = record["covers"][:1]                                               # a plan approval without the plan
    source = made.tmp / "approval.yaml"
    source.write_bytes(yaml.safe_dump(record, sort_keys=False).encode("utf-8"))
    with pytest.raises(Exception) as refused:
        made.project.records.write_record(source, f"approvals/states/{record['id']}.yaml", made.project.human)
    assert "covers" in str(refused.value) or "plan" in str(refused.value)
    assert len(made.records()) == 1


# ---------------------------------------------------------------- FR-182: the budget

def record(kind, data):
    return Record(kind=kind, id=data.get("id", "x"), path="", commit="", signer="factory", data=data)


def run_record(minutes, cost, outcome="completed", run_id="RUN-20261213T110000Z-aaaaaa"):
    usage = {"billing": "api", "source": "test", "models": "not reported", "tokens": "not reported",
             "estimated_cost_usd": cost if cost is not None else "not reported", "billed_cost_usd": None, "turns": 3}
    return record("run", {"id": run_id, "started": "2026-12-13T11:00:00Z", "ended": f"2026-12-13T11:{minutes:02d}:00Z",
                          "outcome": outcome, "provenance": {"usage": usage}})


@pytest.mark.req("FR-181")
def test_the_budget_is_derived_from_the_limits_of_the_tasks_and_the_recorded_runs():
    tasks = [{"limits": {"time_minutes": 20}}, {"limits": {"time_minutes": 10}}]
    # no earlier run: the time limits, two runs per task
    budget = plan_module.budget_for(tasks, 3, [])
    assert budget == {"minutes": 60, "cost_usd": None, "basis": "no earlier run: the time limits of the tasks; 2 runs per task expected"}
    # earlier runs: their median duration, capped by the limit of each task, and their median cost
    runs = [run_record(12, 0.10), run_record(16, 0.30), run_record(8, None), run_record(40, 0.20, outcome="failed")]
    budget = plan_module.budget_for(tasks, 3, runs)
    assert budget["minutes"] == 2 * 12 + 2 * 10 and budget["cost_usd"] == round(2 * 2 * 0.20, 2)
    assert budget["basis"] == "3 earlier runs, median 12 minutes and 0.20 USD; 2 runs per task expected"
    # a plan without correction attempts expects one run per task
    assert plan_module.budget_for(tasks, 0, [])["minutes"] == 30


@pytest.mark.req("FR-182")
def test_a_start_beyond_the_budget_of_the_plan_pauses_the_plan_with_a_blocker_that_names_the_budget(made):
    made.adapter.run_time = timedelta(minutes=3)                                           # a budget one run uses up
    made.project.commit("main", {f"plans/{PLAN}.yaml": plan_text(minutes=1, cost=None)})
    made.project.git("push", "--quiet", "origin", "main")
    assert made.factory("approve", "plan", PLAN).code == 0
    first = made.factory("run", TASK)
    assert first.code == 0, first                                                  # the first run is within the budget
    status = made.factory("plan", "status", PLAN, "--json").json["data"]
    assert status["used"]["runs"] == 1 and status["used"]["minutes"] == 3 and status["tasks"][0]["attempts"] == 1
    assert status["over_budget"] is not None and status["paused_by"] == []
    refused = made.factory("run", OTHER_TASK)                                      # AT-11: the next start pauses the plan
    assert refused.code == 1 and "have used 3 minutes; its budget is 1 minutes" in refused.out and "The plan is paused" in refused.out
    blockers = made.records("blocker")
    assert len(blockers) == 1 and blockers[0].data["reason"]["code"] == "budget_exceeded"
    assert blockers[0].data["affects"] == {"task": OTHER_TASK, "run": "none"}
    assert blockers[0].data["event"] == {"kind": "budget_exceeded", "ref": PLAN}
    assert made.records("workorder")[-1].data["task"] == TASK                      # no work order was written for the refused start
    assert made.factory("plan", "status", PLAN, "--json").json["data"]["paused_by"] == [blockers[0].id]
    paused = made.factory("plan", "status", PLAN)
    assert f"paused by the blocker {blockers[0].id}" in paused.out and paused.next.startswith(f"factory decide {blockers[0].id} retry")
    # while the plan is paused, nothing of it starts, also not another task
    made.project.commit("main", {TEST_FILE: b"def test_forces():\n    assert False, 'changed'\n"})
    made.project.git("push", "--quiet", "origin", "main")
    assert made.factory("approve", "plan", PLAN).code == 0                       # a new approval of the plan does not lift the pause
    again = made.factory("run", TASK)
    assert again.code == 1 and f"the plan {PLAN} is paused by the open blocker {blockers[0].id}" in again.out
    assert len(made.records("blocker")) == 1


@pytest.mark.req("FR-182")
def test_a_decision_retry_without_a_raised_budget_pauses_the_plan_again_and_a_raised_budget_lets_it_go_on(made):
    made.adapter.run_time = timedelta(minutes=3)
    made.project.commit("main", {f"plans/{PLAN}.yaml": plan_text(minutes=1, cost=None)})
    made.project.git("push", "--quiet", "origin", "main")
    assert made.factory("approve", "plan", PLAN).code == 0 and made.factory("run", TASK).code == 0
    assert made.factory("run", OTHER_TASK).code == 1
    blocker = made.records("blocker")[-1].id
    assert made.factory("decide", blocker, "retry", "--note", "try again").code == 0
    refused = made.factory("run", OTHER_TASK)
    assert refused.code == 1 and len(made.records("blocker")) == 2                  # the budget is as it was: a new blocker
    assert made.factory("decide", made.records("blocker")[-1].id, "retry", "--note", "raising").code == 0
    made.project.commit("main", {f"plans/{PLAN}.yaml": plan_text(minutes=500, cost=None)})   # raised: the plan must be signed again
    made.project.git("push", "--quiet", "origin", "main")
    assert made.factory("run", OTHER_TASK).code == 1                               # the approval lapsed with the plan file
    assert made.factory("approve", "plan", PLAN).code == 0
    started = made.factory("run", OTHER_TASK)
    assert started.code == 0, started
    status = made.factory("plan", "status", PLAN, "--json").json["data"]
    assert status["used"]["runs"] == 2 and status["over_budget"] is None and [t["attempts"] for t in status["tasks"]] == [1, 1]


@pytest.mark.req("FR-182")
def test_the_budget_of_a_task_outside_a_plan_is_never_asked(made):
    assert made.factory("approve", "task", TASK).code == 0
    assert made.factory("run", TASK).code == 0 and made.records("blocker") == []
