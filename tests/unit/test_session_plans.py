"""Tests of the plans a session opened by `factory serve --session` covers (issues #146 and #147; FR-171, FR-183, SR-052, SR-056).

Each test starts the command as the owner does. In place of the HTTP server stands what happens while it runs: the
core works a plan off in the environment of the server, without the human key. Every key is a throwaway key of the
temporary project; nothing calls GitHub or a model.
"""

import time

import pytest
import yaml

from factory import session
from factory.application.config import NO_HUMAN_KEY
from factory.center import server
from helpers.cli_project import REPO
from helpers.records_project import signed_policy
from test_grades import graded_approvals
from test_merge_rule_grades import OTHER_PLAN, decide
from test_plan_run import PLAN, project_with_plan

LATER_PLAN = "PLN-20261213T120000Z-5e6f70"
RESTART = "stop the server and start it again with \ue000factory serve --session\ue002"


@pytest.fixture
def made(tmp_path, monkeypatch, capsys):
    return project_with_plan(tmp_path, monkeypatch, capsys)


def on_main(made, files):
    made.project.commit("main", files)
    made.project.git("push", "--quiet", "origin", "main")


def with_policy(made, **changes):
    """The signed policy of a server that may work plans off, on the default branch; a field given as None is left out."""
    clause = {"approves": ["change", "plan-change"], "tasks": "all", "plans": "all", "projects": [REPO], **changes}
    policy = yaml.safe_dump({"schema": "factory/policy/1", "project": "trusscalc",
                             "session": {name: value for name, value in clause.items() if value is not None}}, sort_keys=False).encode()
    on_main(made, {".factory/policy.yaml": policy, ".factory/policy.yaml.sig": signed_policy(made.project.human, policy, made.tmp / "sig")})


def another_plan(made, plan_id, **changes):
    """A plan of the same two tasks under another identifier, on the default branch."""
    plan = yaml.safe_load(made.project.git("show", f"main:plans/{PLAN}.yaml"))
    on_main(made, {f"plans/{plan_id}.yaml": yaml.safe_dump({**plan, "id": plan_id, **changes}, sort_keys=False).encode()})


def served(made, while_it_runs=lambda: None):
    """`factory serve --session`: what it said, the grant it wrote, and what `while_it_runs` returned inside it."""
    returned = []

    def start(port, announce, *, mock, project):
        returned.append(while_it_runs())
        return "http://127.0.0.1:8787/"

    # what the command said before the server started: the calls inside the server empty the captured output
    said = []
    made.monkeypatch.setattr(server, "start", lambda *args, **options: (said.append(made.capsys.readouterr()), start(*args, **options))[1])
    answer = made.factory("serve", "--session")
    assert answer.code == 0, (said, answer)
    return said[0].out + said[0].err, made.records("grant")[-1], returned[0]


def plan_run(made, plan=PLAN):
    answer = made.factory("plan", "run", plan, "--json")
    assert answer.code == 0, answer
    return answer.json["data"]


def waits_for(data):
    return data["tasks"][0]["waits_for"]


# ---------------------------------------------------------------- the plan the session covers

@pytest.mark.req("FR-183", "FR-171", "SR-052", "SR-056")
def test_a_plan_run_inside_serve_session_approves_with_grade_1_what_the_gate_accepts_and_merges_it(made):
    """Issues #146 and #147: the policy lists the project by owner/name and every plan."""
    with_policy(made)

    def work():
        made.github.merge_error = "the test lets GitHub refuse the first merge"      # so that the gate is asked before it
        first = plan_run(made)
        assert len(first["approved"]) == 1 and first["merged"] == [], first
        (approval,) = graded_approvals(made)
        made.head, made.now = approval.data["covers"][0]["commit"], int(time.time())
        made.pull = next(p["number"] for p in made.github.pulls if p["head"]["sha"] == made.head)
        decision = decide(made, approval.commit)
        assert decision.passed and decision.approval == approval.id, decision.reasons
        made.github.merge_error = None
        return plan_run(made)

    _, grant, data = served(made, work)
    assert grant.data["plans"] == [PLAN]
    assert [task["phase"] for task in data["tasks"]] == ["merged", "merged"] and len(graded_approvals(made)) == 2, data
    assert all(approval.signer == f"{grant.id}@role-session" for approval in graded_approvals(made))


@pytest.mark.req("SR-047", "SR-052")
def test_core_and_gate_count_grade_1_under_a_plan_approved_in_a_session_whose_policy_lists_plan(made):
    """Issue #147: what SR-047 (ADR-0022) allows and the older sentence of SR-052 does not; core and gate follow SR-047."""
    another_plan(made, PLAN, budget={"minutes": 500, "cost_usd": 1.0, "basis": "a test"})
    with_policy(made, approves=["change", "plan-change", "plan"], budget_per_plan_usd=5)

    def work():
        assert made.factory("approve", "plan", PLAN, "--session").code == 0
        made.github.merge_error = "the test lets GitHub refuse the merge"
        return plan_run(made)

    said, grant, data = served(made, work)
    assert f"{PLAN} is not approved in its current states" in said and grant.data["plans"] == [PLAN]
    assert len(data["approved"]) == 1, data
    (approval,) = graded_approvals(made)
    made.head, made.now = approval.data["covers"][0]["commit"], int(time.time())
    made.pull = next(p["number"] for p in made.github.pulls if p["head"]["sha"] == made.head)
    assert decide(made, approval.commit).passed


@pytest.mark.req("SR-047", "SR-052")
def test_the_gate_refuses_grade_1_under_a_plan_approved_in_a_session_whose_policy_does_not_list_plan(made, monkeypatch):
    """RC-022, the other half of the case above: a core that did not look at the policy signed the approval of the plan."""
    another_plan(made, PLAN, budget={"minutes": 500, "cost_usd": 1.0, "basis": "a test"})
    with_policy(made, budget_per_plan_usd=5)
    monkeypatch.setattr(session.Policy, "refusals", lambda *arguments, **options: [])

    def work():
        assert made.factory("approve", "plan", PLAN, "--session").code == 0
        made.github.merge_error = "the test lets GitHub refuse the merge"
        return plan_run(made)

    _, _, data = served(made, work)
    (approval,) = graded_approvals(made)
    made.head, made.now = approval.data["covers"][0]["commit"], int(time.time())
    made.pull = next(p["number"] for p in made.github.pulls if p["head"]["sha"] == made.head)
    decision = decide(made, approval.commit)
    planned = made.records("approval")[-2]
    assert planned.data["plan"] == PLAN and planned.signer == approval.signer, data
    assert not decision.passed and decision.reasons == (
        f"{approval.id}: the approval {planned.id} the work order started from does not count: "
        "the policy does not allow a session to approve a plan",)


@pytest.mark.req("SR-047", "SR-052", "SR-056", "FR-182")
def test_a_plan_run_merges_the_change_approved_with_the_last_signature_and_approves_nothing_more(made):
    """RC-023, issue #182: the count ends the session before the merge; the change still merges, the next one waits for the owner."""
    with_policy(made, max_approvals=1)
    _, _, data = served(made, lambda: plan_run(made))
    assert len(made.records("session-end")) == 1 and len(graded_approvals(made)) == 1
    assert len(data["approved"]) == 1 and data["merged"] == data["approved"], data
    assert sorted(task["phase"] for task in data["tasks"]) == ["merged", "ready_for_review"], data


# ---------------------------------------------------------------- what stays outside

@pytest.mark.req("FR-171", "SR-056")
def test_a_policy_for_another_project_refuses_and_names_the_real_project(made):
    """Issue #146: the refusal named the project None."""
    with_policy(made, projects=["owner/beamcheck"])
    _, _, data = served(made, lambda: plan_run(made))
    assert graded_approvals(made) == [] and f"the policy does not list the project {REPO} in projects" in waits_for(data)


@pytest.mark.req("FR-171", "SR-056")
def test_a_policy_that_lists_another_plan_only_does_not_put_this_one_into_the_grant(made):
    """Issue #147: the grant names what the policy allows; a restart of the server is no way out and is not offered."""
    with_policy(made, plans=[OTHER_PLAN])
    said, grant, data = served(made, lambda: plan_run(made))
    assert "plans" not in grant.data and "covers no plan" in said
    assert graded_approvals(made) == [] and f"does not allow a session to approve changes of the plan {PLAN}" in waits_for(data)
    assert "start it again" not in waits_for(data)


@pytest.mark.req("FR-171", "FR-172")
def test_a_policy_without_plan_change_opens_a_session_without_plans(made):
    """Issue #147: as before."""
    with_policy(made, approves=["change"], plans=None)
    said, grant, _ = served(made)
    assert "plans" not in grant.data and "plan" not in said.split("signs: grant")[1].split("\n")[1]


@pytest.mark.req("FR-171", "FR-183")
def test_a_plan_newer_than_the_grant_waits_with_the_reason_and_the_next_start_covers_it(made):
    """Issue #147: a grant names its plans when it is signed; the reason for waiting says so and what helps."""
    with_policy(made)

    def work():
        another_plan(made, LATER_PLAN)
        with made.monkeypatch.context() as owner:                   # the owner approves it in a terminal of their own
            owner.delenv(NO_HUMAN_KEY)
            owner.setenv("FACTORY_HUMAN_KEY", str(made.project.human))
            assert made.factory("approve", "plan", LATER_PLAN).code == 0
        return plan_run(made, LATER_PLAN)

    _, first, data = served(made, work)
    assert first.data["plans"] == [PLAN] and data["approved"] == [] and graded_approvals(made) == []
    assert f"{first.id} was not opened for the plan {LATER_PLAN}: it was opened before this plan was on the default branch" in waits_for(data)
    assert RESTART in waits_for(data)
    _, second, data = served(made, lambda: plan_run(made, LATER_PLAN))
    assert LATER_PLAN in second.data["plans"] and len(data["merged"]) == 2, data


# ---------------------------------------------------------------- which plans the start names

@pytest.mark.req("FR-171", "SR-056")
def test_a_finished_plan_and_one_that_cannot_be_read_are_not_named_and_the_server_starts(made):
    """Issue #147: only plans with unfinished work; a broken plan file never keeps the server from starting."""
    with_policy(made)
    served(made, lambda: plan_run(made))
    on_main(made, {f"plans/{OTHER_PLAN}.yaml": b"schema: factory/plan/1\n"})
    said, grant, _ = served(made)
    assert "plans" not in grant.data and "covers no plan" in said and f"plans/{OTHER_PLAN}.yaml" in said


@pytest.mark.req("FR-172", "SR-056")
def test_a_session_that_is_open_already_keeps_its_plans_and_the_start_says_so(made):
    """Issue #147: one grant per project; the start writes no second one and says how to get one that covers the plans."""
    with_policy(made)
    assert made.factory("session", "open").code == 0
    said, grant, _ = served(made)
    assert len(made.records("grant")) == 1 and "plans" not in grant.data
    assert f"{grant.id} was open before and covers no plan" in said and "factory session close" in said
