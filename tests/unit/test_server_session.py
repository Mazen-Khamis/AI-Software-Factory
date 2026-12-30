"""Tests of the session at the start of the server (ADR-0022, RC-018, RC-019): the widened policy, the kinds the core signs
with the session key, the end of a session at its count, at twelve hours and at the stop of the server, and the human key
kept out of the server (FR-173, FR-192, SR-055, SR-056).

Every key is a throwaway key of the temporary project; nothing calls GitHub or a model. Whether the gate counts what is
signed here is the rule of the gate, not of these tests.
"""

import inspect
import os
import re
import subprocess
from datetime import timedelta

import pytest
import yaml

from factory import merge_rule, session as session_module
from factory.application import config, seams
from factory.application.config import NO_HUMAN_KEY
from factory.center import plans_service
from factory.center.plans_service import PlanService
from helpers.cli_project import CliProject, REPO
from helpers.task_project import OTHER_TASK, TASK
from test_intent import BRANCH, NEW, FakeDraftPlatform, to_draft
from test_plan_run import PLAN, project_with_plan
from test_session import key_files, on_main

SERVER_POLICY = {"schema": "factory/policy/1", "project": "trusscalc",
                 "session": {"approves": ["change", "states", "plan", "decision", "plan-control"], "tasks": "all", "plans": "all",
                             "projects": [REPO], "budget_per_plan_usd": 5, "max_hours": 12, "max_approvals": 10}}


def with_policy(made, **changes):
    """The policy of a session at the start of the server on main, with these changes of its clause; then a session opened."""
    policy = yaml.safe_load(yaml.safe_dump(SERVER_POLICY))
    policy["session"].update(changes)
    on_main(made, yaml.safe_dump(policy, sort_keys=False).encode())
    opened = made.factory("session", "open")
    assert opened.code == 0, opened
    return made.records("grant")[-1]


def without_the_owner(made):
    """What a process of the server has: no terminal and no human key (FR-174, SR-055)."""
    made.monkeypatch.setattr(seams, "stdin_is_terminal", lambda: False)
    made.monkeypatch.delenv("FACTORY_HUMAN_KEY")


def signed_in(record, grant):
    return (record.signer, record.data["by"], record.data["session"], record.data["policy"]) == (
        f"{grant.id}@role-session", f"{grant.id}@role-session", grant.id, grant.data["policy"])


@pytest.fixture
def made(tmp_path, monkeypatch, capsys):
    return CliProject(tmp_path, monkeypatch, capsys)


# ------------------------------------------------------------------- the policy

def policy(**changes):
    clause = {"tasks": "all", "max_hours": 12, "max_approvals": 10, "approves": ("change",)} | changes
    return session_module.Policy("sha256:" + "0" * 64, "owner@role-human", clause["tasks"], clause["max_hours"],
                                 clause["max_approvals"], tuple(clause["approves"]), clause.get("plans"), clause.get("projects"),
                                 clause.get("budget_per_plan_usd"))


@pytest.mark.req("SR-056", "FR-171")
def test_a_policy_without_the_new_fields_means_what_it_meant_before():
    old = policy(approves=("change",))
    assert old.allows_project("owner/anything") and old.allows_task(TASK)          # a change of every project, as before
    for kind in session_module.SERVER_KINDS:
        refused = old.refusals(kind, REPO, task=TASK)
        assert f"the policy does not list {kind} in approves" in refused
        assert f"the policy does not list the project {REPO} in projects" in refused


@pytest.mark.req("SR-056")
@pytest.mark.parametrize("field", ["kind", "project", "task", "plan", "budget"])
def test_each_field_of_the_scope_refuses_what_lies_just_outside_it(field):
    inside = {"approves": ("change", *session_module.SERVER_KINDS), "projects": [REPO], "tasks": [TASK], "plans": [PLAN],
              "budget_per_plan_usd": 5}
    assert policy(**inside).refusals("plan", REPO, TASK, PLAN, 5.0) == []
    outside = {"kind": {"approves": ("change", "states", "decision", "plan-control")}, "project": {"projects": ["owner/beamcheck"]},
               "task": {"tasks": [OTHER_TASK]}, "plan": {"plans": ["PLN-20261213T100000Z-000000"]},
               "budget": {"budget_per_plan_usd": 4.99}}[field]
    refused = policy(**{**inside, **outside}).refusals("plan", REPO, TASK, PLAN, 5.0)
    assert len(refused) == 1, refused
    assert policy(**inside).refusals("plan", REPO, plan=PLAN, cost=None)            # a plan without a budget in money is outside


@pytest.mark.req("SR-056")
def test_a_policy_with_the_new_fields_is_read_from_main(made):
    with_policy(made)
    read = session_module.read_policy(made.project.repo, made.project.head("main"))
    assert (read.projects, read.budget_per_plan_usd, read.max_hours, read.plans) == ([REPO], 5, 12, "all")
    assert read.approves == ("change", "states", "plan", "decision", "plan-control")


def opened_under(made, **clause):
    """A policy on main with this clause (a value None leaves the field out); the answer of `session open`."""
    policy = {"schema": "factory/policy/1", "project": "trusscalc",
              "session": {name: value for name, value in {"approves": ["change"], "tasks": "all", **clause}.items() if value is not None}}
    on_main(made, yaml.safe_dump(policy, sort_keys=False).encode())
    return made.factory("session", "open", "--json")


@pytest.mark.req("FR-171", "SR-047")  # the bounds of RC-020
@pytest.mark.parametrize("field, value, opens", [("max_hours", 12, True), ("max_hours", 13, False),
                                                 ("max_approvals", 50, True), ("max_approvals", 51, False)])
def test_a_policy_is_bounded_to_twelve_hours_and_fifty_approvals(made, field, value, opens):
    answer = opened_under(made, **{field: value})
    if opens:
        assert answer.code == 0, answer
        grant = made.records("grant")[-1]
        hours = value if field == "max_hours" else 4
        assert grant.data["valid_until"] == (made.clock.now() + timedelta(hours=hours)).strftime("%Y-%m-%dT%H:%M:%SZ")
        assert grant.data["max_approvals"] == (value if field == "max_approvals" else 10)
    else:
        assert answer.json["error"]["code"] == "policy_invalid" and field in answer.json["error"]["text"], answer
        assert made.records("grant") == [] and not key_files(made)[0].exists()


@pytest.mark.req("FR-171", "SR-047")  # the bounds of RC-020
def test_a_policy_without_max_hours_and_max_approvals_means_four_hours_and_ten_approvals(made):
    assert opened_under(made).code == 0
    (grant,) = made.records("grant")
    assert grant.data["valid_until"] == (made.clock.now() + timedelta(hours=4)).strftime("%Y-%m-%dT%H:%M:%SZ")
    assert grant.data["max_approvals"] == 10
    clause = made.factory("session", "status", "--json").json["data"]["policy"]
    assert (clause["max_hours"], clause["max_approvals"]) == (4, 10)


# ------------------------------------------------------------------- the kinds

@pytest.mark.req("FR-173", "FR-192", "SR-056")
def test_approve_task_with_session_signs_the_states_with_the_session_key_without_the_human_key(made):
    grant = with_policy(made)
    without_the_owner(made)
    approved = made.factory("approve", "task", TASK, "--session", "--json")
    assert approved.code == 0 and approved.json["data"]["written"], approved
    (approval,) = made.records("approval")
    assert signed_in(approval, grant) and {c["kind"] for c in approval.data["covers"]} == {"frame", "requirement", "task", "tests"}
    assert made.factory("session", "status", "--json").json["data"]["approvals_left"] == 9


@pytest.mark.req("FR-173", "SR-056")
@pytest.mark.parametrize("outside", [{"approves": ["change"]}, {"projects": ["owner/beamcheck"]}, {"tasks": [OTHER_TASK]}])
def test_approve_task_with_session_just_outside_the_policy_is_refused_and_signs_nothing(made, outside):
    with_policy(made, **outside)
    without_the_owner(made)
    refused = made.factory("approve", "task", TASK, "--session", "--json")
    assert refused.code == 1 and refused.json["error"]["code"] == "outside_policy", refused
    assert "nothing was signed" in refused.json["error"]["text"] and made.records("approval") == []


@pytest.mark.req("FR-173", "FR-192")
def test_approve_task_with_session_and_no_session_is_refused_and_names_the_command(made):
    on_main(made, yaml.safe_dump(SERVER_POLICY, sort_keys=False).encode())
    without_the_owner(made)
    refused = made.factory("approve", "task", TASK, "--session", "--json")
    assert refused.json["error"]["code"] == "no_session" and refused.json["next"]["command"] == f"factory approve task {TASK}"


@pytest.mark.req("FR-173", "SR-056")
def test_a_session_ends_at_twelve_hours(made):
    grant = with_policy(made)
    assert grant.data["valid_until"] == (made.clock.now() + timedelta(hours=12)).strftime("%Y-%m-%dT%H:%M:%SZ")
    made.clock.advance(12 * 60 + 1)
    without_the_owner(made)
    late = made.factory("approve", "task", TASK, "--session", "--json")
    assert late.code == 1 and "which has passed" in late.json["error"]["text"] and made.records("approval") == []


@pytest.mark.req("FR-173", "SR-056")
def test_a_session_ends_at_its_count_with_its_end_record_and_its_key_deleted(made):
    grant = with_policy(made, max_approvals=1)
    without_the_owner(made)
    assert made.factory("approve", "task", TASK, "--session").code == 0
    (end,) = made.records("session-end")
    assert end.data["session"] == grant.id and end.data["approvals"] == 1 and not key_files(made)[0].exists()
    refused = made.factory("approve", "task", OTHER_TASK, "--session", "--json")
    assert refused.json["error"]["code"] == "no_session" and len(made.records("approval")) == 1


@pytest.fixture
def blocked(tmp_path, monkeypatch, capsys):
    """A project whose run has a blocker: its verification failed."""
    made = CliProject(tmp_path, monkeypatch, capsys, verification="failed")
    made.to_evidence()
    return made


@pytest.mark.req("FR-173", "SR-056")
def test_decide_with_session_signs_the_decision_with_the_session_key(blocked):
    (blocker,) = blocked.records("blocker")
    grant = with_policy(blocked)
    without_the_owner(blocked)
    decided = blocked.factory("decide", blocker.id, "retry", "--note", "Try once more.", "--session", "--json")
    assert decided.code == 0, decided
    (decision,) = blocked.records("decision")
    assert signed_in(decision, grant) and decision.data["decision"] == "retry"


@pytest.mark.req("FR-173", "SR-056")
def test_decide_with_session_just_outside_the_policy_is_refused(blocked):
    (blocker,) = blocked.records("blocker")
    with_policy(blocked, approves=["change", "states"])
    without_the_owner(blocked)
    refused = blocked.factory("decide", blocker.id, "retry", "--note", "x", "--session", "--json")
    assert refused.json["error"]["code"] == "outside_policy" and "decision in approves" in refused.json["error"]["text"]
    assert blocked.records("decision") == []


@pytest.mark.req("FR-173", "SR-056")
def test_a_session_never_decides_a_blocker_on_the_budget_of_a_plan(blocked):
    from factory.application import change
    (blocker,) = blocked.records("blocker")
    with_policy(blocked)
    without_the_owner(blocked)
    original = change.Context.read

    def with_budget(context):
        return [r if r.id != blocker.id else type(r)(r.kind, r.id, r.path, r.commit, r.signer,
                                                   {**r.data, "reason": {"code": "budget_exceeded", "text": "used up"}}, r.files)
                for r in original(context)]

    blocked.monkeypatch.setattr(change.Context, "read", with_budget)
    refused = blocked.factory("decide", blocker.id, "retry", "--note", "x", "--session", "--json")
    assert refused.json["error"]["code"] == "outside_policy" and "beyond the budget per plan" in refused.json["error"]["text"]
    assert blocked.records("decision") == []


@pytest.mark.req("FR-191", "SR-056")
def test_plan_pause_and_resume_with_session_need_no_terminal_name_the_session_and_count(tmp_path, monkeypatch, capsys):
    made = project_with_plan(tmp_path, monkeypatch, capsys)
    grant = with_policy(made)
    without_the_owner(made)
    assert made.factory("plan", "pause", PLAN, "--reason", "Read first.", "--session").code == 0
    assert made.factory("plan", "resume", PLAN, "--session").code == 0
    pause, resume = made.records("plan-control")
    assert (pause.data["action"], resume.data["action"]) == ("pause", "resume")
    assert all(r.signer == "factory@role-factory" and r.data["session"] == grant.id and r.data["policy"] == grant.data["policy"]
               for r in (pause, resume))                                           # the recording key, in the name of the session
    assert made.factory("session", "status", "--json").json["data"]["approvals_left"] == 8
    no_terminal = made.factory("plan", "pause", PLAN, "--reason", "x", "--json")      # without --session the terminal is needed
    assert no_terminal.json["error"]["code"] == "no_terminal"


@pytest.mark.req("IR-032", "FR-182")
def test_a_click_pauses_a_plan_without_a_session_and_resumes_it_only_in_one(tmp_path, monkeypatch, capsys):
    """ADR-0025, open point 2: a pause only stops work; the resumption keeps its rule."""
    made = project_with_plan(tmp_path, monkeypatch, capsys)
    without_the_owner(made)
    assert made.factory("plan", "pause", PLAN, "--reason", "Read first.", "--session").code == 0
    (pause,) = made.records("plan-control")
    assert pause.signer == "factory@role-factory" and (pause.data["action"], pause.data["reason"]) == ("pause", "Read first.")
    assert not {"session", "policy"} & set(pause.data)
    refused = made.factory("plan", "resume", PLAN, "--session", "--json")
    assert refused.json["error"]["code"] == "no_session" and refused.json["next"]["command"] == f"factory plan resume {PLAN}"
    assert made.records("plan-control") == [pause]


@pytest.mark.req("IR-032", "FR-182")
def test_a_session_whose_time_has_passed_holds_no_pause_back(tmp_path, monkeypatch, capsys):
    """A server that was killed leaves the key of its session behind; after its time that session is not open."""
    made = project_with_plan(tmp_path, monkeypatch, capsys)
    with_policy(made)
    made.clock.advance(12 * 60 + 1)
    without_the_owner(made)
    assert made.factory("plan", "pause", PLAN, "--reason", "x", "--session").code == 0
    assert made.factory("plan", "resume", PLAN, "--session", "--json").json["error"]["code"] == "outside_policy"
    (pause,) = made.records("plan-control")
    assert "session" not in pause.data


@pytest.mark.req("FR-191", "SR-056")
def test_plan_pause_with_session_for_a_plan_the_policy_does_not_list_is_refused(tmp_path, monkeypatch, capsys):
    made = project_with_plan(tmp_path, monkeypatch, capsys)
    with_policy(made, plans=["PLN-20261213T100000Z-000000"])
    without_the_owner(made)
    refused = made.factory("plan", "pause", PLAN, "--reason", "x", "--session", "--json")
    assert refused.json["error"]["code"] == "outside_policy" and f"the plan {PLAN} in plans" in refused.json["error"]["text"]
    assert made.records("plan-control") == []


def plan_changed(made, cost_usd):
    """The plan on main with another goal and a budget in money, so that its states need a new approval."""
    path = f"plans/{PLAN}.yaml"
    plan = yaml.safe_load(subprocess.run(["git", "-C", str(made.project.repo), "show", f"main:{path}"], capture_output=True).stdout)
    plan.update(goal="Forces as a list, then printed.", budget={**plan["budget"], "cost_usd": cost_usd})
    made.project.commit("main", {path: yaml.safe_dump(plan, sort_keys=False).encode("utf-8")})


@pytest.mark.req("FR-173", "SR-056")
@pytest.mark.parametrize("cost, inside", [(5.0, True), (5.01, False)])
def test_approve_plan_with_session_signs_within_the_budget_per_plan_only(tmp_path, monkeypatch, capsys, cost, inside):
    made = project_with_plan(tmp_path, monkeypatch, capsys)
    plan_changed(made, cost)
    grant = with_policy(made)
    without_the_owner(made)
    answer = made.factory("approve", "plan", PLAN, "--session", "--json")
    session_approvals = [a for a in made.records("approval") if a.data.get("session")]
    if inside:
        assert answer.code == 0 and len(session_approvals) == 1 and signed_in(session_approvals[0], grant), answer
        assert session_approvals[0].data["plan"] == PLAN
    else:
        assert answer.json["error"]["code"] == "outside_policy" and "budget per plan" in answer.json["error"]["text"]
        assert session_approvals == []


@pytest.fixture
def drafted(made, monkeypatch):
    """A draft of a new task, an open session under the policy of the server, and no owner at the terminal."""
    made.drafting = FakeDraftPlatform(made.clock, made.remote)
    monkeypatch.setattr(seams, "draft_platform", lambda session: made.drafting)
    made.grant = with_policy(made)
    made.project.git("push", "--quiet", "origin", "refs/heads/main:refs/heads/main")    # the policy on main of GitHub too
    to_draft(made)
    without_the_owner(made)
    return made


def signed_by_the_session(made, ref):
    signers = made.tmp / "session-signers"
    signers.write_text(f'{made.grant.id}@role-session namespaces="git" {made.grant.data["session_key"]}\n', encoding="utf-8")
    verified = subprocess.run(["git", "-C", str(made.project.repo), "-c", "gpg.format=ssh", "-c", f"gpg.ssh.allowedSignersFile={signers}",
                               "verify-commit", ref], capture_output=True, text=True)
    return re.search(rf'Good "git" signature for {made.grant.id}@role-session', verified.stderr + verified.stdout) is not None


@pytest.mark.req("FR-173", "SR-056")
def test_approve_task_from_a_draft_with_session_merges_the_session_signed_owner_commit_with_the_records_branch_named(drafted, monkeypatch):
    seen = {}

    def rule_of_the_gate(repo_dir, base, head, now=None, *, records_dir=None, records_ref="HEAD", project=None):
        """The signature of check_owner_change as package C.1c-2 gives it; it lets the change pass and keeps what it got."""
        seen.update(records_dir=records_dir, records_ref=records_ref, project=project)
        return []

    monkeypatch.setattr(merge_rule, "check_owner_change", rule_of_the_gate)
    answer = drafted.factory("approve", "task", NEW, "--from", BRANCH, "--session", "--json")
    assert answer.code == 0, answer
    assert seen == {"records_dir": drafted.project.repo, "records_ref": "refs/heads/factory-records", "project": REPO}
    assert signed_by_the_session(drafted, f"owner/draft-{NEW}")
    (approval,) = drafted.records("approval")                                # the states, signed in the session after the merge
    assert signed_in(approval, drafted.grant) and {c["ref"] for c in approval.data["covers"] if c["kind"] == "task"} == {NEW}


@pytest.mark.req("FR-173", "SR-056")
def test_with_the_real_rule_the_session_signed_owner_commit_merges_only_if_the_rule_knows_sessions(drafted):
    """Before C.1c-2 the rule takes no records branch and refuses the commit; with it, the draft merges."""
    knows_sessions = "records_dir" in inspect.signature(merge_rule.check_owner_change).parameters
    answer = drafted.factory("approve", "task", NEW, "--from", BRANCH, "--session", "--json")
    assert signed_by_the_session(drafted, f"owner/draft-{NEW}")
    if knows_sessions:
        assert answer.code == 0 and len(drafted.records("approval")) == 1, answer
    else:
        assert answer.code == 1 and answer.json["error"]["code"] == "merge_refused" and drafted.records("approval") == [], answer
        pushed = subprocess.run(["git", "-C", str(drafted.remote), "rev-parse", f"refs/heads/owner/draft-{NEW}"], capture_output=True, text=True)
        assert pushed.returncode == 0


# ------------------------------------------------------------- the human key out of the server

@pytest.mark.req("SR-055")
def test_with_the_marker_no_human_key_is_resolved_even_when_the_configuration_file_names_it(made):
    home = made.tmp / "home" / ".factory"
    home.mkdir(parents=True)
    (home / "config.toml").write_text(f"human_key = '{made.project.human.as_posix()}'\n", encoding="utf-8")
    made.monkeypatch.setenv(NO_HUMAN_KEY, "1")
    loaded = config.load(type("Options", (), {"human_key": str(made.project.human)})())
    assert loaded.human_key is None
    with pytest.raises(config.Environment, match="runs under factory serve"):
        loaded.key("human")
    refused = made.factory("approve", "task", TASK, "--json")
    assert refused.code == 3 and "runs under factory serve" in refused.json["error"]["text"] and made.records("approval") == []
    made.monkeypatch.delenv("FACTORY_HUMAN_KEY")
    assert config.load(type("Options", (), {})()).human_key is None


@pytest.mark.req("SR-055", "SR-056", "FR-192")
def test_serve_with_session_opens_the_session_first_and_the_server_holds_no_human_key(made, monkeypatch):
    from factory.center import server
    with_policy(made)
    assert made.factory("session", "close").code == 0
    seen = {}

    def start(port, announce, *, mock, project):
        seen.update(environment=dict(os.environ), sessions=list(plans_service._SESSIONS), key=key_files(made)[0].is_file())
        return "http://127.0.0.1:8787/"

    monkeypatch.setattr(server, "start", start)
    served = made.factory("serve", "--session")
    assert served.code == 0, served
    grants = made.records("grant")
    assert len(grants) == 2 and seen["key"] and seen["sessions"] == [made.project.repo]
    assert "FACTORY_HUMAN_KEY" not in seen["environment"] and seen["environment"][NO_HUMAN_KEY] == "1"
    assert str(made.project.human) not in "\n".join(seen["environment"].values())
    assert str(made.project.human) not in served.text, served
    # the stand-in server did not end the session: the command line does, in the terminal; the variables are back
    assert made.records("session-end")[-1].data["session"] == grants[-1].id and not key_files(made)[0].exists()
    assert os.environ["FACTORY_HUMAN_KEY"] == str(made.project.human) and NO_HUMAN_KEY not in os.environ
    assert plans_service._SESSIONS == []


@pytest.mark.req("SR-056")
def test_serve_with_session_without_a_policy_starts_no_server_and_leaves_no_key(made, monkeypatch):
    from factory.center import server
    monkeypatch.setattr(server, "start", lambda *args, **options: pytest.fail("the server must not start"))
    refused = made.factory("serve", "--session", "--json")
    assert refused.json["error"]["code"] == "policy_invalid" and not key_files(made)[0].exists() and made.records("grant") == []
    assert made.factory("serve", "--session", "--mock", "--json").json["error"]["code"] == "session_with_mock"


@pytest.mark.req("SR-056", "FR-191")
def test_the_stop_of_the_server_ends_each_session_before_it_pauses_the_plans(tmp_path):
    asked = []

    class Done:
        def __init__(self, words, answer, terminal):
            asked.append((words[3:5], terminal))

        def poll(self):
            return 0

        def wait(self, timeout=None):
            return 0

    projects = [tmp_path / "one", tmp_path / "two"]
    service = PlanService(start_process=Done, read_records=lambda project: [], sessions=lambda: projects)
    service._plans[PLAN] = plans_service.Running(projects[0], PLAN, type("Alive", (), {"poll": lambda self: None,
                                                                                         "terminate": lambda self: None})(),
                                                 tmp_path / "answer.json", "2026-12-20T10:00:00Z")
    service.stop(wait=0)
    assert asked == [(["session", "close"], True), (["session", "close"], True), (["plan", "pause"], True)]
