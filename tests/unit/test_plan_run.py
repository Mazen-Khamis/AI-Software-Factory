"""Tests of running a plan: correction attempts, parallel tasks, pause and resume (RC-015, ADR-0019, proposed).

FR-182 (correction attempts within attempts.max and limits.runs; pause and resume; AT-3, AT-4, AT-12 of ADR-0019)
and FR-184 (parallel tasks only with disjoint allowed paths; a restart when the default branch moved; AT-9, AT-10).
The project is the temporary one of the command line tests with the test adapter and the fake of GitHub, whose
verification passes or fails as the test says. Nothing here calls GitHub or a model.
"""

import pytest
import yaml

from factory import roles
from factory.records_branch import WriteRefused, RecordsInvalid
from helpers.cli_project import CliProject
from helpers.records_project import fixture
from helpers.task_project import OTHER_TASK, TASK, TEST_FILE

PLAN = "PLN-20261213T100000Z-1a2b3c"
OTHER_TEST = "tests/acceptance/test_report.py"
FIRST_BRANCH_RUN = 0


def project_with_plan(tmp_path, monkeypatch, capsys, *, verification="passed", attempts=3, runs=5, second_paths="src/report/", after=True,
                      minutes=500, cost_usd=None, goal="Forces as a list, then printed as a table."):
    """A project with an approved plan of its two tasks; the second has its own requirement, test and allowed paths."""
    made = CliProject(tmp_path, monkeypatch, capsys, verification=verification)
    limits = f"runs: {runs}".encode()
    first = fixture("task.yaml").replace(b"runs: 3", limits)
    second = (fixture("task.yaml").replace(b"id: TASK-0001", b"id: TASK-0002").replace(b"REQ-0001", b"REQ-0002")
              .replace(TEST_FILE.encode(), OTHER_TEST.encode()).replace(b"src/trusscalc/", second_paths.encode()).replace(b"runs: 3", limits))
    tasks = [{"id": TASK, "purpose": "Return the forces as a list."},
             {"id": OTHER_TASK, "purpose": "Print the list as a table.", **({"after": [TASK]} if after else {})}]
    plan = {"schema": "factory/plan/1", "id": PLAN, "intent": TASK, "goal": goal,
            "tasks": tasks, "attempts": {"max": attempts}, "budget": {"minutes": minutes, "cost_usd": cost_usd, "basis": "a test"}}
    plan["team"] = roles.select(plan, {TASK: yaml.safe_load(first), OTHER_TASK: yaml.safe_load(second)})     # the team the rules give (FR-185)
    made.project.commit("main", {
        f"plans/{PLAN}.yaml": yaml.safe_dump(plan, sort_keys=False).encode("utf-8"),
        "requirements/REQ-0002.yaml": fixture("requirement.yaml").replace(b"REQ-0001", b"REQ-0002"),
        f"tasks/{TASK}.yaml": first, f"tasks/{OTHER_TASK}.yaml": second,
        OTHER_TEST: b"def test_report():\n    assert False, 'not implemented yet'\n",
    })
    made.project.git("push", "--quiet", "origin", "main")
    assert made.factory("approve", "plan", PLAN).code == 0
    return made


def orders_of(made, task):
    return [r.data for r in made.records("workorder") if r.data["task"] == task]


def remote_log(made, branch):
    """The commits of a branch on the remote, newest first."""
    import subprocess
    return subprocess.run(["git", "-C", str(made.remote), "rev-list", f"refs/heads/{branch}"], capture_output=True, text=True).stdout.split()


# ---------------------------------------------------------------- FR-182: correction attempts

@pytest.mark.req("FR-182")
def test_a_failed_verification_of_a_plan_task_starts_the_next_attempt_on_the_same_branch_until_the_attempts_are_used_up(tmp_path, monkeypatch, capsys):
    made = project_with_plan(tmp_path, monkeypatch, capsys, verification="failed", attempts=3, runs=5)
    ran = made.factory("plan", "run", PLAN, "--json")
    assert ran.code == 0, ran
    data = ran.json["data"]
    orders = orders_of(made, TASK)
    assert len(orders) == 4 and len(data["started"]) == 4                        # one run and three correction attempts (AT-3)
    first = orders[0]
    assert "attempt" not in first and "after" not in first
    for number, order in enumerate(orders[1:], 2):
        assert order["attempt"] == number and order["after"] == orders[number - 2]["run"]
        assert order["continues"] == {"branch": f"factory/{TASK}/{first['run']}", "commit": _head_of(made, orders[number - 2]["run"])}
        assert order["instruction"].startswith(first["instruction"])
        assert f"Correction attempt {number}. The verification of the run {orders[number - 2]['run']} failed: " \
               "tests.acceptance.test_truss_forces::test_forces" in order["instruction"]
        for secret_of_the_verifier in ("ubuntu", "python", "3.12", "runner", "github.com"):
            assert secret_of_the_verifier not in order["instruction"], secret_of_the_verifier
    runs = {r.id: r.data for r in made.records("run")}
    assert all(runs[o["run"]]["outcome"] == "completed" for o in orders)
    assert [runs[o["run"]].get("attempt") for o in orders] == [None, 2, 3, 4]
    assert [runs[o["run"]].get("after") for o in orders] == [None, *[o["run"] for o in orders[:-1]]]
    evidence = made.records("evidence")
    assert [e.data["result"] for e in evidence] == ["failed"] * 4                # every failure is recorded as evidence
    assert len(remote_log(made, f"factory/{TASK}/{first['run']}")) == len(remote_log(made, "main")) + 4   # one branch, four commits
    assert len([p for p in made.github.pulls if p["head"]["ref"] == f"factory/{TASK}/{first['run']}"]) == 1   # one pull request
    (blocker,) = made.records("blocker")
    assert blocker.data["reason"]["code"] == "attempts_exhausted" and blocker.data["event"] == {"kind": "attempts_exhausted", "ref": PLAN}
    assert blocker.data["affects"] == {"task": TASK, "run": orders[-1]["run"]} and "3 correction attempts" in blocker.data["reason"]["text"]
    assert data["stopped_by"] and blocker.id in data["stopped_by"] and ran.json["next"]["command"].startswith(f"factory decide {blocker.id} retry")
    assert [t["phase"] for t in data["tasks"]] == ["needs_decision", None] and data["tasks"][1]["waits_for"] == f"the merge of {TASK}"
    by_hand = made.factory("run", TASK)                                           # no fifth run by hand either: the blocker waits
    assert by_hand.code == 0 and "exists already" in by_hand.out and len(orders_of(made, TASK)) == 4
    status = made.factory("plan", "status", PLAN, "--json").json["data"]
    assert status["tasks"][0]["attempts"] == 4 and status["used"]["runs"] == 4


def _head_of(made, run):
    return next(r.data["implementation_commit"] for r in made.records("run") if r.id == run)


@pytest.mark.req("FR-182")
def test_the_limit_of_runs_of_the_task_caps_the_attempts_and_names_run_limit(tmp_path, monkeypatch, capsys):
    made = project_with_plan(tmp_path, monkeypatch, capsys, verification="failed", attempts=3, runs=2)
    ran = made.factory("plan", "run", PLAN, "--json")
    assert ran.code == 0, ran
    orders = orders_of(made, TASK)
    assert len(orders) == 2 and orders[1]["attempt"] == 2                        # AT-4: the second start is the last
    (blocker,) = made.records("blocker")
    assert blocker.data["reason"]["code"] == "run_limit" and "limit of 2 runs" in blocker.data["reason"]["text"]
    assert blocker.data["affects"]["run"] == orders[1]["run"]


@pytest.mark.req("FR-182")
def test_a_plain_run_of_a_plan_task_after_a_failed_verification_is_the_next_attempt(tmp_path, monkeypatch, capsys):
    made = project_with_plan(tmp_path, monkeypatch, capsys, verification="failed", attempts=1)
    first = made.factory("run", TASK)
    assert first.code == 0, first                                                 # the run ends with failed evidence, no blocker
    assert made.records("blocker") == [] and [e.data["result"] for e in made.records("evidence")] == ["failed"]
    second = made.factory("run", TASK, "--json")
    assert second.code == 1, second                                               # attempts.max 1: the second failure ends it
    orders = orders_of(made, TASK)
    assert len(orders) == 2 and orders[1]["attempt"] == 2 and orders[1]["after"] == orders[0]["run"]
    (blocker,) = made.records("blocker")
    assert blocker.data["reason"]["code"] == "attempts_exhausted"
    nothing = made.factory("run", TASK)
    assert nothing.code == 0 and "exists already" in nothing.out and len(orders_of(made, TASK)) == 2


# ---------------------------------------------------------------- FR-184: parallel tasks

@pytest.mark.req("FR-184")
def test_tasks_with_disjoint_allowed_paths_run_side_by_side_and_wait_for_the_human_after_passing(tmp_path, monkeypatch, capsys):
    made = project_with_plan(tmp_path, monkeypatch, capsys, after=False)
    ran = made.factory("plan", "run", PLAN, "--json")
    assert ran.code == 0, ran
    data = ran.json["data"]
    started = [step for step in data["steps"] if " started: first run" in step]
    assert len(started) == 2 and data["steps"].index(started[1]) < min(i for i, s in enumerate(data["steps"]) if "task branch" in s)
    assert data["stopped_by"] is None and [t["phase"] for t in data["tasks"]] == ["ready_for_review", "ready_for_review"]
    assert all(t["waits_for"].startswith("your approval of the change") for t in data["tasks"])
    assert [e.data["result"] for e in made.records("evidence")] == ["passed", "passed"] and made.records("blocker") == []
    again = made.factory("plan", "run", PLAN, "--json")
    assert again.code == 0 and again.json["data"]["started"] == []                # nothing moves by itself now


@pytest.mark.req("FR-184")
def test_tasks_whose_allowed_paths_overlap_run_one_after_the_other_the_second_after_the_merge_of_the_first(tmp_path, monkeypatch, capsys):
    made = project_with_plan(tmp_path, monkeypatch, capsys, second_paths="src/trusscalc/", after=False)
    ran = made.factory("plan", "run", PLAN, "--json")
    assert ran.code == 0, ran
    data = ran.json["data"]
    assert len(data["started"]) == 1 and [t["phase"] for t in data["tasks"]] == ["ready_for_review", None]      # AT-9
    assert "FR-184" in data["tasks"][1]["waits_for"] and "waits for its merge" in data["tasks"][1]["waits_for"]
    refused = made.factory("run", OTHER_TASK)
    assert refused.code == 1 and "allowed paths overlap" in refused.out
    run = data["started"][0]
    assert made.factory("approve", "change", run).code == 0 and made.factory("merge", run).code == 0
    made.pull_main()
    again = made.factory("plan", "run", PLAN, "--json")
    assert again.code == 0, again
    assert len(again.json["data"]["started"]) == 1 and orders_of(made, OTHER_TASK)[0]["allowed_paths"] == ["src/trusscalc/"]


@pytest.mark.req("FR-184")
def test_a_passed_change_whose_base_the_default_branch_left_is_restarted_without_a_question(tmp_path, monkeypatch, capsys):
    made = project_with_plan(tmp_path, monkeypatch, capsys, after=False)
    first = made.factory("plan", "run", PLAN, "--json").json["data"]
    run_one, run_two = first["started"]
    # the first change is merged: the default branch leaves the base the second change was verified on (FR-032)
    assert made.factory("approve", "change", run_one).code == 0 and made.factory("merge", run_one).code == 0
    made.pull_main()
    again = made.factory("plan", "run", PLAN, "--json")
    assert again.code == 0, again
    data = again.json["data"]
    assert len(data["started"]) == 1 and len(orders_of(made, TASK)) == 1
    restart = orders_of(made, OTHER_TASK)[-1]
    assert restart["after"] == run_two and "attempt" not in restart and "continues" not in restart            # AT-10
    assert "Restart after the run" in restart["instruction"] and "the default branch has moved" in restart["instruction"]
    assert restart["base_commit"] == made.project.main
    assert [t["phase"] for t in data["tasks"]] == ["merged", "ready_for_review"]
    assert made.records("blocker") == []


# ---------------------------------------------------------------- FR-182: pause and resume

@pytest.mark.req("FR-182")
def test_a_paused_plan_starts_and_merges_nothing_until_it_is_resumed(tmp_path, monkeypatch, capsys):
    made = project_with_plan(tmp_path, monkeypatch, capsys, after=False)
    paused = made.factory("plan", "pause", PLAN, "--reason", "Read the first change first.", "--json")
    assert paused.code == 0, paused
    (control,) = made.records("plan-control")
    assert control.data["action"] == "pause" and control.data["plan"] == PLAN and control.signer == "factory@role-factory"
    assert paused.json["data"]["record"] == control.id and paused.json["data"]["written"] is True
    assert made.factory("plan", "pause", PLAN, "--reason", "again").code == 0 and len(made.records("plan-control")) == 1
    refused = made.factory("run", TASK)
    assert refused.code == 1 and f"the plan {PLAN} is paused by {control.id}" in refused.out and made.records("workorder") == []
    stopped = made.factory("plan", "run", PLAN, "--json")
    assert stopped.code == 0 and stopped.json["data"]["started"] == [] and control.id in stopped.json["data"]["stopped_by"]
    assert stopped.json["next"]["command"] == f"factory plan resume {PLAN}"
    status = made.factory("plan", "status", PLAN, "--json")
    assert status.json["data"]["paused_by_control"] == control.id and status.json["next"]["command"] == f"factory plan resume {PLAN}"
    resumed = made.factory("plan", "resume", PLAN)
    assert resumed.code == 0 and made.records("plan-control")[-1].data == {**made.records("plan-control")[-1].data, "action": "resume"}
    ran = made.factory("plan", "run", PLAN, "--json").json["data"]
    assert len(ran["started"]) == 2 and ran["stopped_by"] is None                 # AT-12: after the resumption the plan goes on
    run = ran["started"][0]
    assert made.factory("plan", "pause", PLAN, "--reason", "Wait.").code == 0
    merge = made.factory("merge", run, "--json")
    assert merge.code == 1 and merge.json["error"]["code"] == "plan_paused"      # nothing of a paused plan is merged
    assert made.factory("plan", "resume", PLAN).code == 0
    assert made.factory("approve", "change", run).code == 0 and made.factory("merge", run).code == 0


@pytest.mark.req("FR-182")
def test_a_plan_control_is_written_with_the_recording_key_only_and_pause_and_resume_need_a_person(tmp_path, monkeypatch, capsys):
    made = project_with_plan(tmp_path, monkeypatch, capsys)
    source = made.project.source("plan-control.yaml")
    with pytest.raises((WriteRefused, RecordsInvalid)) as refused:
        made.project.records.write_record(source, "plan-controls/PLC-20261213T120000Z-3c4d5e.yaml", made.project.human)
    assert "role" in str(refused.value) and made.records("plan-control") == []
    monkeypatch.setattr("factory.application.seams.stdin_is_terminal", lambda: False)
    answer = made.factory("plan", "pause", PLAN, "--reason", "no one here", "--json")
    assert answer.code == 3 and answer.json["error"]["code"] == "no_terminal" and made.records("plan-control") == []


@pytest.mark.req("FR-182")
def test_a_task_outside_a_plan_keeps_the_blocker_after_a_failed_verification(tmp_path, monkeypatch, capsys):
    made = CliProject(tmp_path, monkeypatch, capsys, verification="failed")
    assert made.factory("approve", "task", TASK).code == 0
    assert made.factory("run", TASK).code == 1
    (blocker,) = made.records("blocker")
    assert blocker.data["reason"]["code"] == "verification_failed" and made.records("evidence") == []
    assert made.factory("run", TASK).code == 0 and len(orders_of(made, TASK)) == 1      # nothing new starts by itself
