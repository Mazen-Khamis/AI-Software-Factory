"""The plans of a project in the command center, read-only (IR-032; RC-015, ADR-0019, proposed).

`factory plan list --json` answers every plan with the chain of attempts under
each task, the grade of every approval and the budget used; the server
projects it as the resource `plans`; the frontends show it and prepare pause
and resume as commands, because the contract lets them start nothing (IR-028).
"""

import json
from pathlib import Path

import pytest

from factory.center import resources
from factory.center.adapters import LiveAdapter
from helpers.task_project import OTHER_TASK, TASK
from test_command_center_server import conforms, errors, schema
from test_grades import with_policy
from test_plan_run import PLAN, project_with_plan

ROOT = Path(__file__).resolve().parents[2]
STATIC = ROOT / "src" / "factory" / "center" / "static"
NEXT = ROOT / "src" / "factory" / "center" / "next" / "src"


def graded_plan(tmp_path, monkeypatch, capsys):
    """A plan whose first task failed once, passed on the second attempt and was approved with grade 1 by the core."""
    made = project_with_plan(tmp_path, monkeypatch, capsys, verification="failed", attempts=2)      # TASK-0002 after TASK-0001
    finish = made.github._finish

    def fail_once(number):                                            # the first verification fails, every later one passes
        finish(number)
        made.github.verification = "passed"

    made.github._finish = fail_once
    with_policy(made)
    assert made.factory("session", "open", "--plan", PLAN).code == 0
    ran = made.factory("plan", "run", PLAN, "--json")
    assert ran.code == 0 and len(ran.json["data"]["approved"]) >= 1, ran
    return made


@pytest.mark.req("IR-032", "FR-182", "FR-183")
def test_plan_list_answers_the_chain_of_attempts_the_grade_of_every_approval_and_the_budget(tmp_path, monkeypatch, capsys):
    made = graded_plan(tmp_path, monkeypatch, capsys)
    listed = made.factory("plan", "list", "--json")                    # `.json` checks the answer against its schema
    assert listed.code == 0, listed
    (plan,) = listed.json["data"]["plans"]
    assert plan["plan"] == PLAN and plan["approval"] and plan["attempts_max"] == 2 and plan["paused"] is False
    assert plan["commands"] == {"pause": f'factory plan pause {PLAN} --reason "<why>"', "resume": f"factory plan resume {PLAN}"}
    first = next(task for task in plan["tasks"] if task["id"] == TASK)
    assert first["attempts"] == 2 and [run["attempt"] for run in first["runs"]] == [1, 2]
    failed, passed = first["runs"]
    assert failed["verification"] == "failed" and failed["approval"] is None and failed["grade"] is None
    assert passed["after"] == failed["run"] and passed["verification"] == "passed" and passed["grade"] == 1
    assert passed["approved_by"] == "session" and passed["approval"] and passed["approved_at"]
    assert {"approval": passed["approval"], "run": passed["run"], "task": TASK, "created": passed["approved_at"]} in plan["approved_by_plan"]
    assert plan["used"]["runs"] == sum(task["attempts"] for task in plan["tasks"]) and plan["budget"]["minutes"] == 500
    # the team and the reviews, read-only (RC-016, IR-033, proposed)
    assert [(r["role"], r["specialisation"], r["built"]) for r in plan["team"]] == \
        [("analyst", None, True), ("planner", None, True), ("test-designer", None, True), ("implementer", "backend", True), ("reviewer", None, True)]
    assert plan["team"][4]["name"] == "Reviewer" and plan["team"][4]["reason"] == "always: every change of a plan task is reviewed before any merge"
    (review,) = passed["reviews"]
    assert review["role"] == "reviewer" and review["verdict"] == "ok" and review["findings"] == [] and review["model"] == "test-reviewer"
    assert review["review"].startswith("REV-") and review["role_run"].startswith("RR-") and failed["reviews"] == []
    assert plan["used"]["role_runs"] == sum(len(run["reviews"]) for task in plan["tasks"] for run in task["runs"]) >= 1
    assert made.factory("plan", "list").out.count(PLAN) == 1           # the table names each plan once
    assert made.factory("plan", "pause", PLAN, "--reason", "Read first.").code == 0
    paused = made.factory("plan", "list", "--json").json["data"]["plans"][0]
    assert paused["paused"] is True and paused["paused_by_control"]


@pytest.mark.req("IR-032", "FR-164")
def test_the_server_serves_the_plans_of_a_project_from_plan_list_read_only_and_the_session_names_its_plans(tmp_path, monkeypatch, capsys):
    made = graded_plan(tmp_path, monkeypatch, capsys)
    monkeypatch.setenv("FACTORY_GH", str(tmp_path / "no-gh"))             # a call of GitHub would fail
    records_before = made.project.git("rev-parse", "refs/heads/factory-records")
    adapter = LiveAdapter(made.project.repo)
    name = adapter.get("overview")["data"]["projects"][0]["project"]["id"]
    plans = adapter.get("plans", project=name)
    assert plans["outcome"] == "done" and conforms(plans), plans
    assert plans["data"]["project"]["id"] == name and plans["data"]["plans"][0]["plan"] == PLAN
    assert plans["data"]["plans"][0]["tasks"][0]["runs"][1]["grade"] == 1
    session = adapter.get("session", project=name)
    assert conforms(session) and session["data"]["plans"] == [PLAN] and session["data"]["policy"]["approves"] == ["change", "plan-change"]
    project = adapter.get("project", project=name)
    assert any("(grade 1)" in row["approval"] for row in project["data"]["runs"])      # the grade of every approval
    assert made.project.git("rev-parse", "refs/heads/factory-records") == records_before


@pytest.mark.req("IR-032")
def test_the_fixture_of_the_plans_is_what_the_projection_delivers_and_both_frontends_show_plans_and_prepare_pause_and_resume():
    fixture = json.loads((ROOT / "docs/03-architecture/spec/command-center/fixtures/plans.normal.json").read_text(encoding="utf-8"))
    overview = {"frame": {"project": "trusscalc", "confidentiality": "open"}, "repository": "example/trusscalc", "project": {}}
    made = resources.plans(overview, {"plans": fixture["data"]["plans"]})
    assert made == fixture["data"] and errors(schema("plans"), made) == []
    assert json.loads((ROOT / "docs/03-architecture/spec/command-center/openapi.json").read_text(encoding="utf-8"))["paths"][
        "/v0/projects/{project}/plans"]["get"]["x-writes-records"] is False
    old = (STATIC / "screens" / "plans.js").read_text(encoding="utf-8")
    assert "plan.commands.pause" in old and "plan.commands.resume" in old and "fetch(" not in old and "POST" not in old
    assert "plan.team" in old and "run.reviews" in old and "review.findings" in old                  # the team and the reviews, read-only (RC-016)
    assert '"plans"' in (STATIC / "state.js").read_text(encoding="utf-8").replace("plans: ", '"plans"')
    new = (NEXT / "Plans.tsx").read_text(encoding="utf-8")
    assert "plan.commands.pause" in new and "method:" not in new and "POST" not in new
    assert "plan.team" in new and "attempt.reviews" in new and "review.findings" in new
    studio = (NEXT / "Studio.tsx").read_text(encoding="utf-8")
    assert "'plan pause ' + id + ' --reason '" in studio and "'plan resume ' + id" in studio
