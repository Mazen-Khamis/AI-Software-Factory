"""Tests of graded approvals in the core (FR-183; RC-015, ADR-0019, proposed): AT-5, AT-6, AT-7.

Grade 1: inside an open session whose policy allows `plan-change` for the plan
and whose grant names it, `factory plan run` approves a routine change of a
task of the plan with the session key by itself and merges it. Everything
else waits for the human, with the criterion that failed named. The gate's
side is tests/unit/test_merge_rule_grades.py.
"""

from datetime import timedelta

import pytest
import yaml

from factory import grades, merge_rule
from factory.merge_rule import GRADE_CRITERIA, path_criteria
from helpers.cli_project import ROOT
from helpers.records_project import signed_policy
from helpers.task_project import OTHER_TASK, TASK
from test_plan_run import PLAN, orders_of, project_with_plan

SCHEMAS = ROOT / "schemas"


def with_policy(made, approves=("change", "plan-change"), plans="all"):
    """The signed policy on the default branch, pushed, so that a session can be opened under it."""
    policy = {"schema": "factory/policy/1", "project": "trusscalc",
              "session": {"approves": list(approves), "tasks": "all", "max_hours": 4, "max_approvals": 10}}
    if plans is not None:
        policy["session"]["plans"] = plans
    content = yaml.safe_dump(policy, sort_keys=False).encode()
    made.project.commit("main", {".factory/policy.yaml": content,
                                 ".factory/policy.yaml.sig": signed_policy(made.project.human, content, made.tmp / "sig")})
    made.project.git("push", "--quiet", "origin", "main")


def graded_approvals(made):
    return [a for a in made.records("approval") if "grade" in a.data]


# ---------------------------------------------------------------- AT-5: grade 1

@pytest.mark.req("FR-183")
def test_a_routine_change_of_a_plan_task_is_approved_by_the_core_with_the_session_key_inside_a_session_for_the_plan_and_merged(tmp_path, monkeypatch, capsys):
    made = project_with_plan(tmp_path, monkeypatch, capsys, after=False)
    with_policy(made, plans=[PLAN])
    opened = made.factory("session", "open", "--plan", PLAN, "--json")
    assert opened.code == 0, opened
    (grant,) = made.records("grant")
    assert grant.data["plans"] == [PLAN] and opened.json["data"]["plans"] == [PLAN]
    assert opened.json["data"]["policy"]["approves"] == ["change", "plan-change"] and opened.json["data"]["policy"]["plans"] == [PLAN]
    ran = made.factory("plan", "run", PLAN, "--json")
    assert ran.code == 0, ran
    data = ran.json["data"]
    # both tasks ran side by side; the first was approved and merged by the core, the second restarted on the new base,
    # ran again, and was approved and merged in its turn
    assert len(data["approved"]) == 2 and len(data["merged"]) == 2 and len(data["started"]) == 3
    assert [t["phase"] for t in data["tasks"]] == ["merged", "merged"] and data["stopped_by"] is None
    approvals = graded_approvals(made)
    assert len(approvals) == 2 and [a.id for a in approvals] == [a.id for a in made.records("approval") if a.data["covers"][0]["kind"] == "change"]
    for approval in approvals:
        assert approval.data["by"] == f"{grant.id}@role-session" == approval.signer
        assert approval.data["session"] == grant.id and approval.data["policy"] == grant.data["policy"]
        assert approval.data["plan"] == PLAN and approval.data["grade"] == 1
        assert tuple(approval.data["criteria"]) == GRADE_CRITERIA and all(approval.data["criteria"].values())
        assert "passed for exactly the head" in approval.data["criteria"]["evidence_passed_for_head"]
    assert any("approved with grade 1 by the session" in step for step in data["steps"])
    assert made.factory("session", "status", "--json").json["data"]["approvals_left"] == 8     # counted toward the session's count
    assert made.remote_main() == made.project.main                                              # the merges reached the default branch


@pytest.mark.req("FR-183")
def test_a_plain_run_of_a_task_outside_a_plan_is_never_graded_and_waits_for_the_human_in_a_session(tmp_path, monkeypatch, capsys):
    made = project_with_plan(tmp_path, monkeypatch, capsys)
    with_policy(made)
    assert made.factory("session", "open", "--plan", PLAN).code == 0
    assert made.factory("run", TASK).code == 0                              # a plan task, by hand: it waits like every change
    assert graded_approvals(made) == [] and made.factory("status", "--json").json["data"]["runs"][0]["approval"] == "-"


# ---------------------------------------------------------------- AT-6: no grade 1 without the session that covers the plan

@pytest.mark.req("FR-183")
@pytest.mark.parametrize("case", ["no session", "session without the plan", "policy without plan-change", "after the time of the session"])
def test_without_a_session_that_covers_the_plan_nothing_is_signed_and_the_change_waits_for_the_human(tmp_path, monkeypatch, capsys, case):
    made = project_with_plan(tmp_path, monkeypatch, capsys)
    if case == "policy without plan-change":
        with_policy(made, approves=("change",), plans=None)
        refused = made.factory("session", "open", "--plan", PLAN, "--json")
        assert refused.code == 1 and refused.json["error"]["code"] == "policy_without_plan" and made.records("grant") == []
        assert made.factory("session", "open").code == 0                    # without --plan the session opens
    else:
        with_policy(made)
    if case == "session without the plan":
        assert made.factory("session", "open").code == 0
    if case == "after the time of the session":
        assert made.factory("session", "open", "--plan", PLAN).code == 0
        made.clock.advance(4 * 3600 + 60)
    ran = made.factory("plan", "run", PLAN, "--json")
    assert ran.code == 0, ran
    data = ran.json["data"]
    assert data["approved"] == [] and data["merged"] == [] and graded_approvals(made) == []
    assert data["tasks"][0]["phase"] == "ready_for_review"
    waits = data["tasks"][0]["waits_for"]
    expected = {"no session": "your approval of the change", "session without the plan": f"was not opened for the plan {PLAN}",
                "policy without plan-change": "does not allow a session to approve changes of the plan",
                "after the time of the session": "which has passed"}[case]
    assert expected in waits, waits


# ---------------------------------------------------------------- AT-7: grade 2 names the criterion

@pytest.mark.req("FR-183")
def test_a_change_that_touches_an_acceptance_test_is_grade_2_and_waits_with_the_criterion_named(tmp_path, monkeypatch, capsys):
    made = project_with_plan(tmp_path, monkeypatch, capsys, second_paths="tests/acceptance/", after=False)
    with_policy(made)
    assert made.factory("session", "open", "--plan", PLAN).code == 0
    data = made.factory("plan", "run", PLAN, "--json").json["data"]
    assert len(data["approved"]) == 1 and len(data["merged"]) == 1                 # the first task is routine
    other = next(t for t in data["tasks"] if t["id"] == OTHER_TASK)
    assert other["phase"] == "ready_for_review" and "grade 2, a human approves it: no_acceptance_test:" in other["waits_for"]
    assert "tests/acceptance/changed_by_" in other["waits_for"]
    assert len(graded_approvals(made)) == 1 and made.factory("session", "status", "--json").json["data"]["approvals_left"] == 9


@pytest.mark.req("FR-183")
def test_a_plan_over_its_budget_after_the_run_is_grade_2(tmp_path, monkeypatch, capsys):
    made = project_with_plan(tmp_path, monkeypatch, capsys, minutes=1)
    made.adapter.run_time = timedelta(minutes=3)
    with_policy(made)
    assert made.factory("session", "open", "--plan", PLAN).code == 0
    data = made.factory("plan", "run", PLAN, "--json").json["data"]
    # over its budget, the plan starts no role run either (ADR-0020, item 12): the change waits before it is graded
    assert data["approved"] == [] and "no role run starts: the runs of the plan" in data["tasks"][0]["waits_for"]
    assert "its budget is 1 minutes" in data["tasks"][0]["waits_for"] and made.records("role-run") == []
    assert "have used 3 minutes; its budget is 1 minutes" in data["tasks"][0]["waits_for"]


@pytest.mark.req("FR-183")
@pytest.mark.parametrize("path,criterion", [
    ("pyproject.toml", "no_dependency"), ("src/trusscalc/requirements-dev.txt", "no_dependency"), ("package-lock.json", "no_dependency"),
    ("constraints.txt", "no_dependency"), ("requirements-dev.in", "no_dependency"), (".gitmodules", "no_dependency"),
    ("tests/acceptance/test_truss_forces.py", "no_acceptance_test"), ("tests/acceptance/conftest.py", "no_acceptance_test"),
    ("tests/conftest.py", "no_acceptance_test"), ("src/trusscalc/conftest.py", "no_acceptance_test"), ("pytest.ini", "no_acceptance_test"),
    ("tox.ini", "no_acceptance_test"), (".gitattributes", "no_acceptance_test"),
    (".github/workflows/verify-trusted.yml", "no_workflow_file"), (".github/actions/setup/action.yml", "no_workflow_file"),
    (".github/CODEOWNERS", "no_workflow_file"),
    (".factory/gate/approval_gate.py", "nothing_under_factory"), (".factory/policy.yaml", "nothing_under_factory"),
    (".factory/frame.yaml", "nothing_under_factory"), (".factory/allowed_signers", "nothing_under_factory"),
    ("plans/PLN-20261213T100000Z-1a2b3c.yaml", "no_state_file"), ("tasks/TASK-0001.yaml", "no_state_file"),
    ("requirements/REQ-0001.yaml", "no_state_file"), ("docs/notes.md", "within_allowed_paths")])
def test_every_forbidden_path_fails_its_criterion_whatever_the_allowed_paths_say(path, criterion):
    allowed = ["src/trusscalc/", "pyproject.toml", "tests/", ".github/", ".factory/", "plans/", "tasks/", "requirements/", "package-lock.json",
               "constraints.txt", "requirements-dev.in", ".gitmodules", "pytest.ini", "tox.ini", ".gitattributes"]
    found = path_criteria(["src/trusscalc/forces.py", path], allowed, ["tests/acceptance/test_truss_forces.py", "tests/acceptance/conftest.py"])
    assert found[criterion] and path in found[criterion], found
    assert all(problem is None for name, problem in found.items() if name != criterion), found
    assert all(problem is None for problem in path_criteria(["src/trusscalc/forces.py"], ["src/trusscalc/"], []).values())
    assert path_criteria([], ["src/trusscalc/"], [])["within_allowed_paths"] == "the pull request changes nothing"


@pytest.mark.req("FR-183", "SR-052")
def test_the_criteria_of_the_schema_are_the_criteria_of_the_rule_and_of_the_gate():
    import json
    schema = json.loads((SCHEMAS / "factory-approval-1.schema.json").read_text(encoding="utf-8"))
    assert tuple(schema["properties"]["criteria"]["properties"]) == GRADE_CRITERIA == tuple(schema["properties"]["criteria"]["required"])
    gate = (ROOT / "src" / "factory" / "project_files" / ".factory" / "gate" / "approval_gate.py").read_text(encoding="utf-8")
    assert "GRADE_CRITERIA = (" in gate and all(name in gate for name in GRADE_CRITERIA)
    assert set(grades.HELD) == set(GRADE_CRITERIA) - {"evidence_passed_for_head", "plan_approval_covers_task", "within_budget",
                                                      "no_blocking_finding"}
    assert merge_rule.SESSION_KINDS == ("change", "plan-change")
