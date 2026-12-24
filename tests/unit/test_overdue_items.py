"""Tests of the runs the task has moved past (C.1d): a run whose change was superseded by a newer run, merged by another
run, or whose task has a newer approved state no longer waits in the inbox, in the proposals of the General Manager or in
any Next line. An open blocker still waits. Everything runs through `factory` on a temporary project with throwaway keys
and the test adapter; nothing calls GitHub or a model.
"""

import itertools
import time
from datetime import datetime, timezone

import pytest

from factory import general_manager
from factory.application import overview as overview_view
from factory.application import portfolio as portfolio_module
from helpers.cli_project import CliProject
from helpers.records_project import fixture
from helpers.task_project import OTHER_TASK, TASK

REVISIONS = itertools.count(1)


@pytest.fixture
def made(tmp_path, monkeypatch, capsys):
    return CliProject(tmp_path, monkeypatch, capsys)


def waiting(made) -> list[dict]:
    answer = made.factory("inbox", "--json")
    assert answer.code == 0, answer
    return answer.json["data"]["items"]


def runs_waiting(made) -> set:
    return {item["run"] for item in waiting(made) if item["run"]}


def of_task(items: list[dict]) -> list[dict]:
    """The items of the task under test; the other task waits for its first approval of states throughout."""
    return [item for item in items if item["task"] == TASK]


def revise_states(made):
    """The owner changes the task on main, pushes it and approves its states anew: a start would be a new attempt."""
    note = f"# revision {next(REVISIONS)} of the statement: a new approval of the states is needed"
    revised = fixture("task.yaml") + b"\n" + note.encode() + b"\n"
    made.project.commit("main", {f"tasks/{TASK}.yaml": revised})
    made.project.git("push", "--quiet", "origin", "refs/heads/main:refs/heads/main")
    approved = made.factory("approve", "task", TASK)
    assert approved.code == 0, approved
    return made.records("approval")[-1].id


def candidates_of(made) -> list:
    """The candidates of the General Manager for this one project, from its portfolio entry (the registry is not needed)."""
    entry = portfolio_module.entry(made.project.repo, int(time.time()), "test")
    entry["project"]["folder"] = str(made.project.repo)
    details = {entry["project"]["id"]: general_manager.Details(made.project.repo, made.records(), made.project.main)}
    return general_manager.candidates({"projects": [entry], "errors": []}, details, datetime.now(timezone.utc))


@pytest.mark.req("FR-146", "FR-149")
def test_a_run_whose_task_has_a_newer_approved_state_waits_for_nothing_any_more(made):
    first = made.to_evidence()
    assert runs_waiting(made) == {first}                                          # its change waits for an approval
    assert made.factory("inbox").next == f"factory approve change {first}"
    newer = revise_states(made)
    items = waiting(made)
    assert first not in {item["run"] for item in items} and of_task(items) == [], items   # the states are approved: nothing of the task waits
    assert made.factory("inbox").next == f"factory approve task {OTHER_TASK}" == made.factory("overview", "--json").json["next"]["command"]
    orders = made.records("workorder")
    assert orders[-1].data["starts_from"]["approval"] != newer                     # the run started from the older approval


@pytest.mark.req("FR-146", "FR-149")
def test_a_run_superseded_by_a_newer_run_of_its_task_waits_for_nothing_but_its_open_blocker(made):
    first = made.to_evidence()
    revise_states(made)
    second = made.to_evidence()
    assert second != first and runs_waiting(made) == {second}                      # the first change is superseded
    assert made.factory("inbox").next == f"factory approve change {second}"
    made.github.verification = "failed"                                              # the next run ends in a blocker
    revise_states(made)
    ran = made.factory("run", TASK)
    third = made.run_id()
    assert ran.code in (0, 1) and third not in (first, second), ran
    items = waiting(made)
    (blocker,) = [item for item in items if item["kind"] == "blocker"]
    assert blocker["run"] == third and {item["run"] for item in items if item["run"]} == {third}   # the blocker waits; the old changes do not
    assert made.factory("inbox").next.startswith(f"factory decide {blocker['record']} ")


@pytest.mark.req("FR-146", "FR-149")
def test_a_run_whose_task_was_merged_by_another_run_waits_for_nothing_any_more(made):
    first = made.to_evidence()
    revise_states(made)
    second = made.to_evidence()
    assert made.factory("approve", "change", second).code == 0 and made.factory("merge", second).code == 0
    made.pull_main()
    items = waiting(made)
    assert of_task(items) == [] and first not in {item["run"] for item in items}  # the task is merged: the first change is gone
    assert made.factory("inbox").next == f"factory approve task {OTHER_TASK}"
    assert first in {r.data["run"] for r in made.records("workorder")}             # the records of the first run stay


@pytest.mark.req("FR-188", "FR-146")
def test_the_general_manager_proposes_nothing_for_a_superseded_run_and_never_says_nothing_waits_beside_an_open_blocker(made):
    first = made.to_evidence()
    revise_states(made)
    second = made.to_evidence()
    found = candidates_of(made)
    named = {ref["ref"] for candidate in found for ref in candidate.evidence if ref["kind"] == "record"}
    assert second in named and first not in named and all(first not in candidate.fact for candidate in found)
    made.github.verification = "failed"
    revise_states(made)
    assert made.factory("run", TASK).code in (0, 1)
    entry = portfolio_module.entry(made.project.repo, int(time.time()), "test")
    entry["project"]["folder"] = str(made.project.repo)
    assert entry["blockers"] and entry["blockers"][0]["kind"] == "blocker"
    entry["session"] = {**entry["session"], "open": True, "session": "SES-20261224T080000Z-1a2b3c", "valid_until": "2026-12-24T20:00:00Z"}
    details = {entry["project"]["id"]: general_manager.Details(made.project.repo, made.records(), made.project.main)}
    found = general_manager.candidates({"projects": [entry], "errors": []}, details, datetime.now(timezone.utc))
    kinds = sorted(candidate.kind for candidate in found)
    assert kinds == ["approval", "blocker"] and "session" not in kinds            # the blocker, the other task; no "nothing waits"
    entry["waiting"], entry["blockers"] = [], entry["blockers"]                   # even with the inbox emptied, a blocker waits
    found = general_manager.candidates({"projects": [entry], "errors": []}, details, datetime.now(timezone.utc))
    assert not any("nothing of the project waits" in candidate.fact for candidate in found)
    entry["blockers"] = []
    found = general_manager.candidates({"projects": [entry], "errors": []}, details, datetime.now(timezone.utc))
    assert [candidate.kind for candidate in found] == ["session"]                 # nothing waits indeed: the session may close
    assert "nothing of the project waits" in found[0].fact


@pytest.mark.req("FR-146", "FR-149")
def test_the_inbox_of_the_application_names_only_the_latest_run_and_an_approve_change_of_an_old_run_is_not_a_next_step(made):
    first = made.to_evidence()
    revise_states(made)
    second = made.to_evidence()
    items = overview_view.inbox(made.project.repo, made.records())
    (item,) = [item for item in items if item["run"]]
    assert item["run"] == second and item["command"] == f"factory approve change {second}"
    for answer in (made.factory("status"), made.factory("chain", "REQ-0001"), made.factory("inbox")):
        assert answer.next == f"factory approve change {second}" and first not in (answer.next or ""), answer
