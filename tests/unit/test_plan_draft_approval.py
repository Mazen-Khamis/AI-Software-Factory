"""A draft that is a plan of several tasks, approved from the browser (issue #150, W12; ADR-0022, FR-181, IR-035).

End to end without GitHub: the route of the server, the words of the command line, the core with the key of an open
session, and the real rule of the gate for the owner commit. The process of the core runs in this process against the
temporary project of tests/unit/test_intent.py; every key is a throwaway key.
"""

import json

import pytest
import yaml
from jsonschema import Draft202012Validator

from factory import draft as draft_module, plan as plan_module
from factory.application import seams
from factory.center import adapters
from factory.center.adapters import LiveAdapter
from factory.center.plans_service import core_words
from helpers.cli_project import CliProject
from test_action_routes import finished, page_of, post
from test_command_center_contract import SCHEMAS
from test_intent import BRANCH, NEW, SECOND, FakeDraftPlatform, git, on_branch, planning_agent, remote_refs, to_draft
from test_server_session import signed_by_the_session, signed_in, with_policy, without_the_owner

BUDGET_FOR = plan_module.budget_for


@pytest.fixture
def draft_of_a_plan(tmp_path, monkeypatch, capsys):
    """A function that drafts a plan of two tasks at this cost, or one task, and opens a session under the policy with these changes."""
    made = CliProject(tmp_path, monkeypatch, capsys)
    made.drafting = FakeDraftPlatform(made.clock, made.remote)
    monkeypatch.setattr(seams, "draft_platform", lambda session: made.drafting)

    def the_core(words, timeout=None):
        assert words == core_words(made.project.repo, *words[3:-4]), words
        return made.factory(*words[3:]).json

    def drafted(cost=4.0, session=True, plan=True, **policy):
        if plan:
            made.drafting.agent = planning_agent
        monkeypatch.setattr(plan_module, "budget_for", lambda *given: {**BUDGET_FOR(*given), "cost_usd": cost})
        if session:
            made.grant = with_policy(made, **policy)
            made.project.git("push", "--quiet", "origin", "refs/heads/main:refs/heads/main")
        to_draft(made)
        found = draft_module.read_draft(made.project.repo, NEW)
        made.plan, made.read = found.plan if plan else None, found.head
        without_the_owner(made)
        monkeypatch.setattr(adapters, "run_core", the_core)
        return made
    return drafted


def approve(made, plan=None):
    """The confirmed click on the draft as it was read: the status and the answer of the core, or of the server that asked no core."""
    holds = f"/plans/{plan or made.plan}" if made.plan else ""
    with page_of(LiveAdapter(made.project.repo)) as page:
        status, answer = post(page, f"/v0/projects/trusscalc/drafts/{NEW}/heads/{made.read}{holds}/approve")
        return (status, finished(page, answer, within=60)["data"]["answer"]) if status == 202 else (status, answer)


def nothing_done(made):
    return made.records("approval") == [] and made.github.pulls == [] and on_branch(made, f"plans/{made.plan}.yaml") is not None


@pytest.mark.req("IR-035", "FR-181", "FR-192", "SR-056")
def test_issue_150_a_draft_of_a_plan_is_approved_from_the_page_in_the_session_and_the_rule_of_the_gate_takes_it(draft_of_a_plan):
    made = draft_of_a_plan()
    status, answer = approve(made)
    assert status == 202 and answer["outcome"] == "done", answer
    assert answer["data"]["plan"] == made.plan and answer["data"]["draft"]["branch"] == BRANCH
    assert signed_by_the_session(made, f"owner/draft-{NEW}")                                   # the owner commit
    (approval,) = made.records("approval")                                                     # one signature for the plan
    assert signed_in(approval, made.grant) and approval.data["plan"] == made.plan
    assert {cover["ref"] for cover in approval.data["covers"] if cover["kind"] == "task"} == {NEW, SECOND}
    assert on_branch(made, f"plans/{made.plan}.yaml", "main") is not None and on_branch(made, f"tasks/{NEW}.yaml") is None
    status = made.factory("plan", "status", made.plan, "--json").json["data"]
    assert status["approval"] == approval.id and [task["status"] for task in status["tasks"]] == ["approved", "approved"]


@pytest.mark.req("SR-056", "FR-173")
@pytest.mark.parametrize("cost, policy, said", [
    (4.0, {"plans": ["PLN-20261213T100000Z-000000"]}, "the policy does not list the plan {plan} in plans"),
    (5.01, {}, "the budget of the plan (5.01 USD) is not within the budget per plan"),
    (None, {}, "the budget of the plan (none) is not within the budget per plan"),              # no earlier run reported a cost
    (4.0, {"projects": ["owner/beamcheck"]}, "in projects"),
    (4.0, {"approves": ["change", "states"]}, "the policy does not list plan in approves"),
    (4.0, {"approves": ["change", "plan"]}, "the policy does not list states in approves")])    # the gate asks for it
def test_issue_150_a_plan_draft_outside_the_policy_is_refused_with_its_reason_before_anything_is_signed(draft_of_a_plan, cost, policy, said):
    made = draft_of_a_plan(cost, **policy)
    _, answer = approve(made)
    assert answer["outcome"] == "refused" and answer["error"]["code"] == "outside_policy", answer
    assert said.format(plan=made.plan) in answer["error"]["text"] and "nothing was signed" in answer["error"]["text"]
    assert nothing_done(made)


@pytest.mark.req("FR-192", "IR-035")
def test_issue_150_without_a_session_the_route_names_the_command_and_asks_no_core(draft_of_a_plan, monkeypatch):
    made = draft_of_a_plan(session=False)
    monkeypatch.setattr(adapters, "run_core", lambda *given: pytest.fail("the core was started"))
    status, answer = approve(made)
    assert status == 409 and answer["error"]["code"] == "no_session" and nothing_done(made)
    assert answer["next"]["command"].startswith(f"factory approve plan {made.plan} --from {BRANCH} --draft-head {made.read} --project ")


@pytest.mark.req("IR-035", "FR-181")
def test_issue_150_a_plan_the_draft_does_not_hold_is_refused_and_the_draft_waits_on(draft_of_a_plan):
    made = draft_of_a_plan()
    _, answer = approve(made, "PLN-20261213T100000Z-000000")
    assert answer["error"]["code"] == "draft_refused" and f"it is the plan {made.plan}" in answer["error"]["text"], answer
    assert nothing_done(made)


@pytest.mark.req("IR-035", "FR-190")
def test_issue_173_a_refused_approval_of_a_plan_draft_stays_on_the_draft_of_the_page_with_its_reason(draft_of_a_plan):
    """VR-023, V3: the page is read again, as after a reload, and says why; it stayed at "works here now"."""
    made = draft_of_a_plan()
    with page_of(LiveAdapter(made.project.repo)) as page:
        path = f"/v0/projects/trusscalc/drafts/{NEW}"
        _, accepted = post(page, f"{path}/heads/{made.read}/plans/PLN-20261213T100000Z-000000/approve")
        answer = finished(page, accepted, within=60)["data"]["answer"]
        shown = json.loads(page.request("GET", path)[1])["data"]
    assert shown["state"] == "ready" and shown["job"] is None and shown["refusal"]["job"] == accepted["job"]
    assert shown["refusal"]["error"] == answer["error"] and answer["error"]["code"] == "draft_refused" and shown["refusal"]["next"] == answer["next"]
    assert list(Draft202012Validator(SCHEMAS["draft"]).iter_errors(shown)) == []


@pytest.mark.req("FR-181", "FR-190")
def test_issue_150_the_draft_shows_the_goal_the_tasks_the_budget_the_attempts_and_the_team_of_its_plan(draft_of_a_plan):
    made = draft_of_a_plan()
    shown = LiveAdapter(made.project.repo).get("draft", project="trusscalc", task=NEW)["data"]
    assert list(Draft202012Validator(SCHEMAS["draft"]).iter_errors(shown)) == []
    plan, file = shown["plan"], yaml.safe_load(shown["content"]["plan"]["text"])
    assert (plan["plan"], plan["goal"], plan["budget"], plan["attempts_max"]) == (made.plan, file["goal"], file["budget"], 2)
    assert plan["tasks"][1] == {"id": SECOND, "purpose": "Step 2.", "after": [NEW], "allowed_paths": ["src/trusscalc/report/"]}
    assert [role["role"] for role in plan["team"]] == [role["role"] for role in file["team"]]


# ------------------------------------------- the approval is bound to the commit the human read (issue #150)

def moved(made):
    """An agent job writes one more commit on the draft branch, here and on the remote. Returns the new head."""
    head = git(made.project.repo, "rev-parse", f"refs/heads/{BRANCH}")
    new = git(made.project.repo, "-c", "user.name=agent", "-c", "user.email=agent@example.org", "commit-tree", "-p", head,
              "-m", "one more change", f"{head}~1^{{tree}}")
    git(made.project.repo, "push", "--quiet", "origin", f"{new}:refs/heads/{BRANCH}")
    git(made.project.repo, "update-ref", f"refs/heads/{BRANCH}", new)
    return new


@pytest.mark.req("FR-174", "IR-035", "SR-056")
@pytest.mark.parametrize("plan", [True, False])
def test_issue_150_a_draft_that_moved_after_it_was_read_is_refused_and_nothing_is_signed_or_pushed(draft_of_a_plan, plan):
    made = draft_of_a_plan(plan=plan)
    new = moved(made)
    before = remote_refs(made.remote)
    _, answer = approve(made)
    assert answer["outcome"] == "refused" and answer["error"]["code"] == "draft_moved", answer
    assert new in answer["error"]["text"] and made.read in answer["error"]["text"] and "nothing signed" in answer["error"]["text"]
    assert remote_refs(made.remote) == before and made.records("approval") == [] and made.github.pulls == []
    assert git(made.project.repo, "for-each-ref", "refs/heads/owner") == ""


@pytest.mark.req("FR-174", "FR-180", "SR-056")
@pytest.mark.parametrize("plan", [True, False])
def test_issue_150_a_draft_that_moves_while_it_is_approved_is_merged_as_it_was_read_and_the_newer_commit_is_kept(
        draft_of_a_plan, monkeypatch, plan):
    made = draft_of_a_plan(plan=plan)
    check, new = draft_module.approval_problems, []

    def moves_after_the_check(*given):
        problems = check(*given)
        new.append(moved(made))
        return problems

    monkeypatch.setattr(draft_module, "approval_problems", moves_after_the_check)
    _, answer = approve(made)
    assert answer["outcome"] == "done" and answer["data"]["draft"]["head"] == made.read, answer
    assert git(made.project.repo, "rev-parse", f"owner/draft-{NEW}^{{tree}}") == git(made.project.repo, "rev-parse", f"{made.read}^{{tree}}")
    assert remote_refs(made.remote)[f"refs/heads/{BRANCH}"] == new[0]                          # not deleted with the merged draft


@pytest.mark.req("FR-174", "FR-180")
def test_issue_150_in_the_terminal_the_head_is_optional_and_must_be_a_full_commit_of_a_draft(draft_of_a_plan):
    made = draft_of_a_plan(plan=False)
    for words in (["--from", BRANCH, "--draft-head", made.read[:7]], ["--draft-head", made.read]):
        refused = made.factory("approve", "task", NEW, *words, "--session", "--json")
        assert refused.code == 2 and refused.json["error"]["code"] == "draft_head_invalid", refused
        refused = made.factory("approve", "plan", "PLN-20261213T100000Z-000000", *words, "--session", "--json")
        assert refused.code == 2 and refused.json["error"]["code"] == "draft_head_invalid", refused
    assert made.records("approval") == [] and made.github.pulls == []
    assert made.factory("approve", "task", NEW, "--from", BRANCH, "--session").code == 0         # as before


@pytest.mark.req("IR-035", "FR-180")
def test_issue_150_a_draft_of_one_task_is_approved_from_the_page_at_the_head_it_showed(draft_of_a_plan):
    made = draft_of_a_plan(plan=False)
    status, answer = approve(made)
    assert status == 200 and answer["outcome"] == "done" and answer["data"]["draft"]["head"] == made.read, answer
    (approval,) = made.records("approval")
    assert signed_in(approval, made.grant)
