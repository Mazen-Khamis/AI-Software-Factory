"""Tests of the Security Engineer (RC-016, ADR-0020, proposed): FR-185 for its selection, FR-187 for its reviews, SR-052 for the gate.

The second reviewing role of the catalog, selected by the rules where a task or its paths speak of authentication, input
handling, the network, secrets or dependencies. It reads what the Reviewer reads and the dependency files of the head, and
blocks grade 1 as the Reviewer does. The project is the temporary one of the command line tests with the test adapters.
"""

import pytest
import yaml

from helpers.task_project import TASK
from test_grades import graded_approvals
from test_merge_rule_grades import decide, forged_approval, graded_project, refused
from test_plan_run import PLAN, orders_of, project_with_plan
from test_reviewer import in_a_session, kinds_in_order

GOAL = "Forces as a list, the input validated, then printed as a table."


@pytest.mark.req("FR-185", "FR-187")
def test_the_rules_select_the_security_engineer_and_it_reviews_the_change_with_the_dependency_files_before_the_approval(tmp_path, monkeypatch, capsys):
    made = project_with_plan(tmp_path, monkeypatch, capsys, goal=GOAL)
    team = yaml.safe_load(made.project.git("show", f"main:plans/{PLAN}.yaml"))["team"]
    (entry,) = [e for e in team if e["role"] == "security-engineer"]
    assert entry["reason"].startswith("the goal speaks of ")                      # AT-3: selected by the rules, with the reason
    in_a_session(made)
    ran = made.factory("plan", "run", PLAN, "--json")
    assert ran.code == 0, ran
    data = ran.json["data"]
    assert len(data["approved"]) == 2 and len(data["merged"]) == 2
    order = kinds_in_order(made)
    for approval in graded_approvals(made):
        head = approval.data["covers"][0]["commit"]
        reviews = {r.data["role"]: r for r in made.records("review") if r.data["head"] == head}
        assert set(reviews) == {"reviewer", "security-engineer"} and all(r.data["verdict"] == "ok" for r in reviews.values())
        security = next(r for r in made.records("role-run") if r.id == reviews["security-engineer"].data["role_run"])
        assert [i["kind"] for i in security.data["inputs"]] == ["task", "tests", "diff", "evidence", "dependency_files"]
        assert all(order.index(("review", r.id)) < order.index(("approval", approval.id)) for r in reviews.values())
        criterion = approval.data["criteria"]["no_blocking_finding"]
        assert f"the review {reviews['reviewer'].id} of the Reviewer is ok" in criterion
        assert f"the review {reviews['security-engineer'].id} of the Security Engineer is ok" in criterion
    assert any("the Security Engineer reviewed the head" in step for step in data["steps"])
    requests = [r for r in made.role_adapter.requests if r.role == "security-engineer"]
    assert len(requests) == 2 and all("secrets, injection" in r.instruction for r in requests)


@pytest.mark.req("FR-187")
def test_changes_requested_by_the_security_engineer_block_grade_1_and_start_a_correction_attempt_with_its_findings(tmp_path, monkeypatch, capsys):
    made = project_with_plan(tmp_path, monkeypatch, capsys, goal=GOAL)
    made.role_adapter.next = [("ok", ()), ("changes_requested", ())]        # the Reviewer says ok, the Security Engineer requests changes
    in_a_session(made)
    ran = made.factory("plan", "run", PLAN, "--json")
    assert ran.code == 0, ran
    data = ran.json["data"]
    first, second = orders_of(made, TASK)
    requesting = next(r for r in made.records("review") if r.data["role"] == "security-engineer" and r.data["run"] == first["run"])
    assert requesting.data["verdict"] == "changes_requested"
    assert second["attempt"] == 2 and second["review"] == requesting.id
    assert f"The review {requesting.id} of the Security Engineer requests changes to the change of the run {first['run']}" in second["instruction"]
    assert any("changes requested by the Security Engineer; a correction attempt follows" in step for step in data["steps"])
    approved = [a for a in graded_approvals(made) if a.data["covers"][0]["ref"] == TASK]
    assert len(approved) == 1 and approved[0].data["covers"][0]["commit"] != requesting.data["head"]      # the head of the attempt, not the first
    assert len(data["merged"]) == 2 and len(data["started"]) == 3


@pytest.mark.req("SR-052")
def test_the_gate_requires_the_review_of_the_security_engineer_too_when_the_team_names_it(tmp_path, monkeypatch, capsys):
    made = graded_project(tmp_path, monkeypatch, capsys, goal=GOAL)
    assert decide(made, made.approval.commit).passed
    security = next(r for r in made.records("review") if r.data["role"] == "security-engineer" and r.data["head"] == made.head)
    without = forged_approval(made, 9, parent=made.project.git("rev-parse", f"{security.commit}^").strip())
    refused(made, without, f"no_blocking_finding: no review of the role security-engineer for the head {made.head} lies before the approval")


@pytest.mark.req("FR-185")
def test_a_plan_whose_tasks_say_nothing_of_security_gets_no_security_engineer_and_no_role_run_of_it(tmp_path, monkeypatch, capsys):
    made = project_with_plan(tmp_path, monkeypatch, capsys)
    assert made.factory("plan", "run", PLAN).code == 0
    assert {r.data["role"] for r in made.records("role-run")} == {"reviewer"}
    assert all(r.role == "reviewer" for r in made.role_adapter.requests)
