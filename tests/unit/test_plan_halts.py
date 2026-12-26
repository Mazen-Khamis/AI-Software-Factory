"""Tests of a pause, a blocker or the budget that comes while a look of `plan run` is under way (issue #139, review of P2).

A review or GitHub may take minutes. Whatever was written meanwhile holds before the next act: nothing is approved, merged
or started after it, and the end names it. Throwaway keys, the test adapter and the fake of GitHub; nothing sleeps.
"""

import pytest
import yaml

from factory.application import default_branch, plan_run as looks, plan_work
from factory.application.recording import PlanPaused, merge_change
from factory.runs import RunController
from helpers.task_project import TASK
from test_plan_run import PLAN, project_with_plan
from test_reviewer import in_a_session


def pause(made):
    assert made.factory("plan", "pause", PLAN, "--reason", "Stop here.").code == 0


def blocker(made, code="status_unknown"):
    """A blocker another process writes: on the latest run, or on the budget of the plan."""
    now, run = made.clock.now(), made.run_id() if made.records("workorder") else "none"
    ref, run = (PLAN, "none") if code == "budget_exceeded" else (run, run)
    record = {"schema": "factory/blocker/1", "id": now.strftime("BLK-%Y%m%dT%H%M%SZ-4a5b6c"), "created": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
              "by": "factory", "reason": {"code": code, "text": "Written by a test."}, "affects": {"task": TASK, "run": run},
              "event": {"kind": code, "ref": ref}}
    file = made.tmp / "blocker.yaml"
    file.write_bytes(yaml.safe_dump(record, sort_keys=False).encode())
    made.project.records.write_record(file, f"blockers/{record['id']}.yaml", made.project.factory)


HOLDS = [(pause, looks.PAUSED), (blocker, looks.BLOCKED), (lambda made: blocker(made, "budget_exceeded"), looks.BUDGET)]
BY_NAME = pytest.mark.parametrize("hold, code", HOLDS, ids=["pause", "blocker", "budget"])


def once(made, owner, name, hold, *, after):
    """Writes the hold the first time `owner.name` is called, before or after the call itself."""
    original, held = getattr(owner, name), []

    def wrapped(*arguments, **options):
        if not after and not held:
            held.append(hold(made))
        answer = original(*arguments, **options)
        if after and not held:
            held.append(hold(made))
        return answer

    made.monkeypatch.setattr(owner, name, wrapped)
    return held


def plan_run(made):
    answer = made.factory("plan", "run", PLAN, "--json")
    assert answer.code == 0, answer
    return answer.json["data"]


def changes(made):
    return [r for r in made.records("approval") if r.data["covers"][0]["kind"] == "change"]


@pytest.mark.req("FR-182")
@pytest.mark.parametrize("hold, code", [HOLDS[0], HOLDS[2]], ids=["pause", "budget"])
def test_a_hold_written_during_the_fetch_starts_nothing(tmp_path, monkeypatch, capsys, hold, code):
    """Issue #139: before, the second look of the loop read it and went on."""
    made = project_with_plan(tmp_path, monkeypatch, capsys)
    held = once(made, default_branch, "bring", hold, after=True)
    data = plan_run(made)
    assert held and data["end"]["code"] == code and data["started"] == [] and made.records("workorder") == []


@pytest.mark.req("FR-182", "FR-183")
@BY_NAME
def test_a_hold_written_during_a_review_approves_and_merges_nothing(tmp_path, monkeypatch, capsys, hold, code):
    """Issue #139: a review takes minutes; before, grade 1 was signed and merged after it."""
    made = project_with_plan(tmp_path, monkeypatch, capsys)
    in_a_session(made)
    main = made.remote_main()
    held = once(made, made.role_adapter, "answer", hold, after=False)
    data = plan_run(made)
    assert held and data["end"]["code"] == code and data["stopped_by"]
    assert changes(made) == [] and made.remote_main() == main and len(data["started"]) == 1
    assert len(made.records("review")) == 1                                    # the review itself is on record


@pytest.mark.req("FR-182", "FR-187")
def test_a_pause_during_a_review_that_requests_changes_starts_no_correction(tmp_path, monkeypatch, capsys):
    """Issue #139."""
    made = project_with_plan(tmp_path, monkeypatch, capsys)
    made.role_adapter.verdict = "changes_requested"
    once(made, made.role_adapter, "answer", pause, after=False)
    data = plan_run(made)
    assert data["end"]["code"] == looks.PAUSED and len(made.records("workorder")) == 1
    assert not any("a correction attempt follows" in step for step in data["steps"])


@pytest.mark.req("FR-182", "FR-183")
@BY_NAME
def test_a_hold_written_between_the_approval_and_the_merge_merges_nothing(tmp_path, monkeypatch, capsys, hold, code):
    """Issue #139."""
    made = project_with_plan(tmp_path, monkeypatch, capsys)
    in_a_session(made)
    main = made.remote_main()
    held = once(made, plan_work, "end_if_spent", hold, after=False)
    data = plan_run(made)
    assert held and data["end"]["code"] == code and data["merged"] == [] and len(data["approved"]) == 1
    assert made.remote_main() == main and len(made.records("workorder")) == 1


@pytest.mark.req("FR-182", "FR-184")
def test_a_pause_written_while_the_first_of_two_tasks_starts_holds_the_second(tmp_path, monkeypatch, capsys):
    """Issue #139."""
    made = project_with_plan(tmp_path, monkeypatch, capsys, after=False)
    once(made, RunController, "start_task", pause, after=True)
    data = plan_run(made)
    assert data["end"]["code"] == looks.PAUSED and len(data["started"]) == len(made.records("workorder")) == 1


@pytest.mark.req("FR-182")
def test_every_caller_of_the_merge_is_refused_while_the_plan_is_paused(tmp_path, monkeypatch, capsys):
    """Issue #139: the check lies in the merge of the core, also for the script of tools/owner."""
    made = project_with_plan(tmp_path, monkeypatch, capsys)
    run = plan_run(made)["started"][0]
    assert made.factory("approve", "change", run).code == 0
    pause(made)
    with pytest.raises(PlanPaused, match="is paused by"):
        merge_change(made.project.repo, made.github, made.project.factory, run)
    refused = made.factory("merge", run, "--json").json
    assert refused["error"]["code"] == "plan_paused" and refused["next"]["command"] == f"factory plan resume {PLAN}"


@pytest.mark.req("FR-182")
def test_a_pause_in_the_moment_of_the_merge_is_named_as_the_end(tmp_path, monkeypatch, capsys):
    """Issue #139: between the last question of the plan and the merge itself."""
    made = project_with_plan(tmp_path, monkeypatch, capsys)
    assert made.factory("approve", "change", plan_run(made)["started"][0]).code == 0
    held = once(made, plan_work._Work, "_go_on", pause, after=True)
    data = plan_run(made)
    assert held and data["end"]["code"] == looks.PAUSED and data["merged"] == []


@pytest.mark.req("FR-182")
def test_the_question_before_each_act_checks_no_signature_again_while_the_records_did_not_move(tmp_path, monkeypatch, capsys):
    """Issue #139."""
    made = project_with_plan(tmp_path, monkeypatch, capsys)
    counted = []

    class Context:
        project = made.project.repo

        def read(self):
            return records

    records = made.records()
    work = plan_work._Work.__new__(plan_work._Work)
    work.context, work.read = Context(), records
    monkeypatch.setattr(plan_work._Work, "_see", lambda self: counted.append(1))
    work._go_on()
    assert counted == []
