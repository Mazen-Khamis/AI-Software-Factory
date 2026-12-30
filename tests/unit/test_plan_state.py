"""Tests of the state of a plan (issue #148; FR-164, FR-181, FR-191): one answer from the records and the default branch,
the same in the terminal, the inbox, the command center and the public view, whichever process ran the plan.

The project is the temporary one of tests/unit/test_plan_run.py, with the test adapter and the fake of GitHub.
"""

import json

import pytest

from factory import plan as plan_module
from factory.application import plan_run, plan_state, seams, views
from factory.center.adapters import LiveAdapter
from factory.center.export import answers
from factory.center.plans_service import PlanService
from helpers.records_project import fixture
from helpers.task_project import OTHER_TASK, TASK
from test_command_center_contract import FIXTURES, SCHEMAS, errors
from test_plan_run import PLAN, project_with_plan
from test_plans_service import CoreInThread, get, serving, until

NEVER_STARTED = f"factory plan run {PLAN}"


def row(made):
    (plan,) = made.factory("plan", "list", "--json").json["data"]["plans"]
    return plan


def state(made):
    return row(made)["state"]


def waiting(made):
    """What the inbox holds, as (kind, plan or None, command), with the command `Next:` names."""
    answer = made.factory("inbox", "--json").json
    return [(item["kind"], item["plan"], item["command"]) for item in answer["data"]["items"]], (answer["next"] or {}).get("command")


def merge(made, run):
    assert made.factory("approve", "change", run).code == 0 and made.factory("merge", run).code == 0
    made.pull_main()


def live_of(made, service=None):
    """`plan-live` of a server started now: it remembers nothing of what happened before."""
    server = serving(LiveAdapter(made.project.repo), service or PlanService(start_process=CoreInThread))
    try:
        status, answer = get(server, f"/v0/plans/{PLAN}/live")
    finally:
        server.shutdown()
        server.server_close()
    assert status == 200 and errors(SCHEMAS["plan-live"], answer["data"]) == [], answer
    return answer["data"]


@pytest.mark.req("FR-164", "FR-181", "FR-146")
def test_issue_148_a_plan_shows_its_state_from_its_approval_to_its_end_and_next_names_what_to_do(tmp_path, monkeypatch, capsys):
    """W13, W15, W17 of issue #148: approved and never started, a change that waits, a merge, tasks left, finished."""
    made = project_with_plan(tmp_path, monkeypatch, capsys)
    now = state(made)
    assert (now["code"], now["command"], now["waits_for_owner"], now["can_run"]) == ("not_started", NEVER_STARTED, True, True)
    assert waiting(made) == ([("run_plan", PLAN, NEVER_STARTED)], NEVER_STARTED)                       # W13
    run = made.factory("plan", "run", PLAN, "--json").json["data"]["started"][0]
    now = state(made)
    assert (now["code"], now["command"], now["waits_for_owner"]) == ("waits_for_approval", f"factory approve change {run}", True)   # W15
    assert "the owner's approval" in now["text"] and [t["waits_for"] for t in row(made)["tasks"]] == [
        f"the owner's approval of the change of the run {run}", f"the merge of {TASK}"]
    assert waiting(made) == ([("approve_change", None, f"factory approve change {run}")], f"factory approve change {run}")
    assert made.factory("approve", "change", run).code == 0
    assert (state(made)["code"], state(made)["command"]) == ("ready_to_merge", f"factory merge {run}")
    assert made.factory("merge", run).code == 0
    made.pull_main()
    now = state(made)
    assert (now["code"], now["command"], now["can_run"]) == ("ready_to_continue", NEVER_STARTED, True) and OTHER_TASK in now["text"]   # W17
    assert waiting(made) == ([("run_plan", PLAN, NEVER_STARTED)], NEVER_STARTED)
    merge(made, made.factory("plan", "run", PLAN, "--json").json["data"]["started"][0])
    now = state(made)
    assert (now["code"], now["command"], now["waits_for_owner"], now["can_run"], now["can_approve"]) == ("finished", None, False, False, False)
    assert waiting(made)[0] == [] and made.factory("plan", "status", PLAN).code == 0


@pytest.mark.req("FR-164", "FR-191")
def test_issue_148_a_stopped_plan_with_tasks_left_is_never_finished_and_a_new_server_shows_the_same(tmp_path, monkeypatch, capsys):
    """W3, W17: the service that ran the plan, and a server started later that knows nothing of it, show the state of the records."""
    made = project_with_plan(tmp_path, monkeypatch, capsys)
    service = PlanService(start_process=CoreInThread)
    service.start(made.project.repo, PLAN)
    until(lambda: not service.process(PLAN)["running"])
    seen, restarted = live_of(made, service), live_of(made)
    assert seen["state"]["code"] == restarted["state"]["code"] == "waits_for_approval"
    *_, activity, stop = made.records()                                          # a stop is no activity (ADR-0024)
    assert stop.kind == "stop" and activity.kind != "stop"
    assert seen["last_activity"] == restarted["last_activity"] == {"at": activity.data["created"], "record": activity.id}
    assert seen["process"]["running"] is False and seen["process"]["ended"] and restarted["process"] is None
    assert restarted["folder"] == str(made.project.repo)


@pytest.mark.req("FR-164", "FR-191")
def test_issue_148_a_plan_the_terminal_runs_is_in_progress_for_the_server_and_ends_as_the_records_say(tmp_path, monkeypatch, capsys):
    """W3: another process works on the plan; the server never started it."""
    made = project_with_plan(tmp_path, monkeypatch, capsys)
    looked, look_again = [], seams.sleep

    def between_two_looks(seconds):
        looked.append(live_of(made))
        look_again(seconds)

    monkeypatch.setattr(seams, "sleep", between_two_looks)
    assert made.factory("plan", "run", PLAN).code == 0
    assert looked and {seen["state"]["code"] for seen in looked} <= {"in_progress", "ready_to_continue", "waits_for_approval"}
    assert looked[0]["state"]["code"] == "in_progress" and looked[0]["process"] is None and looked[0]["state"]["waits_for_owner"] is False
    assert looked[0]["last_activity"]["record"] in {record.id for record in made.records()}
    assert live_of(made)["state"]["code"] == "waits_for_approval"


@pytest.mark.req("FR-164", "FR-182")
def test_issue_148_a_pause_and_a_blocker_are_the_state_of_the_plan_with_their_record_and_its_command(tmp_path, monkeypatch, capsys):
    made = project_with_plan(tmp_path, monkeypatch, capsys, verification="failed", attempts=1)
    assert made.factory("plan", "pause", PLAN, "--reason", "a look first").code == 0
    now = state(made)
    assert (now["code"], now["command"], now["can_run"]) == ("paused", f"factory plan resume {PLAN}", False) and "a look first" in now["text"]
    assert waiting(made)[0] == []                                        # the owner paused it: `plan status` names the resumption
    assert made.factory("plan", "resume", PLAN).code == 0 and made.factory("plan", "run", PLAN).code == 0
    blocker = made.records("blocker")[-1].id
    now = state(made)
    assert now["code"] == "blocked" and blocker in now["text"] and now["command"].startswith(f"factory decide {blocker} retry")
    assert [kind for kind, _, _ in waiting(made)[0]] == ["blocker"]


@pytest.mark.req("FR-164", "FR-182")
def test_issue_148_a_task_closed_by_a_decision_is_named_and_a_task_after_it_keeps_the_plan_from_being_finished(tmp_path, monkeypatch, capsys):
    """W17: a plan is finished when every task is merged or closed by a decision; the text says which, by which decision."""
    made = project_with_plan(tmp_path, monkeypatch, capsys, verification="failed", attempts=1)
    made.factory("plan", "run", PLAN)
    assert made.factory("decide", made.records("blocker")[-1].id, "abandon", "--note", "not worth it").code == 0
    decision = made.records("decision")[-1].id
    now = state(made)
    assert (now["code"], now["can_run"]) == ("waits", False) and f"abandoned by the decision {decision}" in now["text"]
    assert now["command"] == f"factory approve task {TASK}"
    ended = made.factory("plan", "run", PLAN, "--json").json["data"]["end"]
    assert ended["code"] == "waits" and "finished" not in ended["text"]
    (tmp_path / "alone").mkdir()
    alone = project_with_plan(tmp_path / "alone", monkeypatch, capsys, verification="failed", attempts=1, after=False)
    alone.factory("plan", "run", PLAN)
    while blockers := [command for kind, _, command in waiting(alone)[0] if kind == "blocker"]:
        alone.factory("decide", blockers[0].split()[2], "abandon", "--note", "not worth it")
        alone.factory("plan", "run", PLAN)
    now = state(alone)
    closed = [record.id for record in alone.records("decision")]
    assert now["code"] == "finished" and len(closed) == 2 and all(f"was closed by the decision {one}" in now["text"] for one in closed)


@pytest.mark.req("FR-164", "FR-181")
def test_issue_148_a_plan_without_a_valid_approval_waits_for_the_owner_as_one_item_of_the_inbox(tmp_path, monkeypatch, capsys):
    """W15: the plan is named, not each of its tasks."""
    made = project_with_plan(tmp_path, monkeypatch, capsys)
    path = "requirements/REQ-0002.yaml"
    made.project.commit("main", {path: fixture("requirement.yaml").replace(b"REQ-0001", b"REQ-0002") + b"# changed\n"})
    made.project.git("push", "--quiet", "origin", "main")
    now = state(made)
    assert now["can_approve"] is True and now["code"] == "not_approved" and OTHER_TASK in now["text"]
    assert now["command"] == f"factory approve plan {PLAN}" and now["waits_for_owner"]
    items = made.factory("inbox", "--json").json["data"]["items"]
    assert [(item["kind"], item["task"], item["plan"]) for item in items] == [("approve_plan", OTHER_TASK, PLAN)]
    tasks = [task for requirement in made.factory("workflow", "--json").json["data"]["requirements"] for task in requirement["tasks"]]
    waits = {task["id"]: next(stage for stage in task["stages"] if stage["id"] == "approval_of_states") for task in tasks}
    assert waits[OTHER_TASK]["state"] == "waiting" and waits[OTHER_TASK]["command"] == f"factory approve plan {PLAN}", waits[OTHER_TASK]


@pytest.mark.req("FR-181")
def test_issue_148_a_plan_no_one_approved_yet_is_not_approved_in_every_answer(tmp_path, monkeypatch, capsys):
    made = project_with_plan(tmp_path, monkeypatch, capsys)
    head = views.default_head(made.project.repo)
    plan = plan_module.read_plan(made.project.repo, head, PLAN)
    seen = plan_run.look(made.project.repo, [], head, plan)
    found = plan_state.state_of(made.project.repo, head, plan, [], seen)
    assert (found.code, found.command, found.can_run, found.can_approve) == ("not_approved", f"approve plan {PLAN}", False, True)
    assert found.unapproved == (TASK, OTHER_TASK) and plan_state.last_activity([], PLAN, []) is None


@pytest.mark.req("FR-166", "FR-194", "FR-164")
def test_issue_148_the_public_export_shows_the_state_and_names_no_command_folder_or_process(tmp_path, monkeypatch, capsys):
    made = project_with_plan(tmp_path, monkeypatch, capsys)
    made.factory("plan", "run", PLAN)
    exported = answers(made.project.repo, made.records(), [row(made)])
    for name in (f"plans/{PLAN}/live", "projects/trusscalc/plans", "inbox"):
        assert errors(SCHEMAS[exported[name]["resource"]], exported[name]["data"]) == [], name
        assert "factory " not in json.dumps(exported[name]["data"]) and str(tmp_path) not in json.dumps(exported[name])
    live = exported[f"plans/{PLAN}/live"]["data"]
    assert live["state"]["code"] == "waits_for_approval" and live["state"]["command"] is None
    assert live["last_activity"] and live["process"] is None and live["folder"] is None


@pytest.mark.req("IR-032", "FR-164")
def test_issue_148_a_fixture_shows_every_state_of_a_plan_the_core_can_answer():
    shown = {plan["state"]["code"] for path in FIXTURES if path.name.startswith("plans.")
             for plan in json.loads(path.read_text(encoding="utf-8"))["data"].get("plans", [])}
    rows = SCHEMAS["plans"]["properties"]["plans"]["items"]["properties"]
    assert shown == set(rows["state"]["properties"]["code"]["enum"])
    assert shown >= set(plan_state.OWNER) | {plan_state.IN_PROGRESS, plan_state.GOES_ON, plan_run.FINISHED}


@pytest.mark.req("FR-164", "FR-147")
def test_issue_148_a_plan_that_cannot_be_read_is_named_by_the_overview_and_hides_no_other_item(tmp_path, monkeypatch, capsys):
    made = project_with_plan(tmp_path, monkeypatch, capsys)
    made.project.commit("main", {"plans/PLN-20261214T100000Z-2b3c4d.yaml": b"schema: factory/plan/1\n"})
    assert waiting(made)[0] == [("run_plan", PLAN, NEVER_STARTED)]
    overview = made.factory("overview", "--json").json["data"]
    assert overview["light"]["rule"] == "states_unreadable" and "PLN-20261214T100000Z-2b3c4d cannot be read" in overview["light"]["text"]
