"""Tests that no role reads a project whose confidentiality is not `open` (issue #195; the remaining risks of ADR-0020 and
ADR-0021): the plan run, one role run, the server that carries on, and the General Manager.

The provider is the real role adapter with a sender that keeps every request and answers nothing real. Throwaway keys and
temporary projects; no network and no model.
"""

import json
from types import SimpleNamespace

import pytest

from factory import general_manager, role_runs
from factory import plan as plan_module
from factory.adapters.http_role import HttpRoleAdapter
from factory.application import default_branch, plan_run as looks, seams
from helpers.cli_project import CliProject
from helpers.task_project import TASK
from test_carry_on import in_a_session
from test_general_manager import CONFIG, configured, files
from test_plan_run import PLAN, project_with_plan
from test_portfolio import registered

FRAME = ".factory/frame.yaml"
KEY = "FACTORY_REVIEWER_KEY"
OPEN = b"confidentiality: open"
RESTRICTED = b"confidentiality: restricted"
NOT_OPEN = {"restricted": RESTRICTED, "local only": b"confidentiality: local only", "unreadable": b"confidentiality: public", "missing": b""}
EVERY_LEVEL = pytest.mark.parametrize("line", NOT_OPEN.values(), ids=NOT_OPEN)
OK = {"model": "gpt-5", "choices": [{"message": {"content": json.dumps({"verdict": "ok", "findings": []})}}], "usage": {}}


def set_level(made, line):
    """The level of the project on main, here and on origin, as after an owner change."""
    frame = made.project.git("show", f"main:{FRAME}").encode()
    assert OPEN in frame
    made.project.commit("main", {FRAME: frame.replace(OPEN, line)})
    made.project.git("push", "--quiet", "origin", "main")


@pytest.fixture
def made(tmp_path, monkeypatch, capsys):
    return project_with_plan(tmp_path, monkeypatch, capsys)


@pytest.fixture
def provider(tmp_path, monkeypatch, made):
    """The provider of the Reviewer: `sent` holds every request, `keys` every credential that was read."""
    home = tmp_path / "home" / ".factory"
    home.mkdir(parents=True)
    (home / "config.toml").write_text(f'[roles.reviewer]\nmodel = "gpt-5"\nprovider = "openai"\ncredential = "{KEY}"\n', encoding="utf-8")
    monkeypatch.setenv(KEY, "a-throwaway-value")
    seen = SimpleNamespace(sent=[], keys=[])

    def send(url, body, headers):
        seen.sent.append(body)
        return OK

    def read(credential, original=role_runs.read_credential):
        seen.keys.append(credential)
        return original(credential)

    monkeypatch.setattr(role_runs, "read_credential", read)
    monkeypatch.setattr(seams, "_role_adapter", lambda access, clock: HttpRoleAdapter(access, send=send))
    return seen


def records_head(made):
    """Where the records branch is: without a readable frame nobody can read its records."""
    return made.project.git("rev-parse", "factory-records").strip()


def plan_run(made):
    return made.factory("plan", "run", PLAN, "--json")


# ---------------------------------------------------------------- the plan run

@pytest.mark.req("FR-187", "SR-040")
def test_the_changes_of_an_open_project_are_reviewed_as_before(made, provider):
    """Issue #195: for `open` nothing changes."""
    ran = plan_run(made)
    assert ran.code == 0 and ran.json["data"]["end"]["code"] == looks.APPROVAL, ran
    assert len(provider.sent) == 1 and provider.keys and len(made.records("review")) == 1


@pytest.mark.req("SR-040", "SR-053")
def test_a_plan_of_a_restricted_project_is_refused_before_a_key_a_run_or_a_request(made, provider):
    """Issue #195: before, no step of the plan run looked at the level for its roles."""
    set_level(made, RESTRICTED)
    approved = made.factory("approve", "plan", PLAN)                      # the frame changed: the owner signs it anew, and is told
    assert approved.code == 0 and "does not run, because its team reviews every change" in approved.out + approved.err
    before = records_head(made)
    refused = plan_run(made)
    assert refused.code == 1 and refused.json["error"]["code"] == looks.NOT_OPEN, refused
    assert "is 'restricted'" in refused.json["error"]["text"] and "factory run" in refused.json["next"]["action"]
    assert provider.sent == [] and provider.keys == [] and records_head(made) == before


@pytest.mark.req("SR-040", "SR-053")
@EVERY_LEVEL
def test_every_level_but_open_refuses_the_plan_run(made, provider, line):
    """Issue #195: a level that cannot be read counts as not open."""
    set_level(made, line)
    before = records_head(made)
    refused = plan_run(made)
    assert refused.code == 1 and refused.json["error"]["code"] == looks.NOT_OPEN, refused
    assert provider.sent == [] and provider.keys == [] and records_head(made) == before


@pytest.mark.req("SR-040", "FR-182")
def test_a_plan_under_way_ends_when_the_level_changes_on_origin(made, provider, monkeypatch):
    """Issue #195: the level is read again after every fetch of the default branch."""
    bring, changed = default_branch.bring, []

    def bring_a_change(context):
        if not changed:
            changed.append(set_level(made, RESTRICTED))
        return bring(context)

    monkeypatch.setattr(default_branch, "bring", bring_a_change)
    ended = plan_run(made)
    data = ended.json["data"]
    assert ended.code == 1 and data["end"]["code"] == looks.NOT_OPEN and data["stopped_by"] == data["end"]["text"], ended
    assert data["started"] == [] and provider.sent == [] and made.records("workorder") == []


# ------------------------------------------------------------- one role run

@pytest.mark.req("SR-053", "SR-040")
@EVERY_LEVEL
def test_the_core_refuses_a_role_run_itself_whoever_asks_for_it(made, provider, line):
    """Issue #195: before, the diff of a restricted project was sent. The refusal is in the one place
    every role run of a project goes through; the level is the one of main, not the one of the task branch, still open."""
    assert made.factory("run", TASK).code == 0                            # a passed change, from the time the project was open
    (order,) = made.records("workorder")
    set_level(made, line)
    access = role_runs.Access("gpt-5", "openai", KEY)
    runner = role_runs.RoleRunner(made.project.repo, made.project.records, made.project.factory, made.clock,
                                  seams._role_adapter(access, made.clock))
    before = records_head(made)
    with pytest.raises(role_runs.RoleRefused, match="it reads only a project that is 'open'"):
        runner.perform("reviewer", order.data["run"], access)
    assert provider.sent == [] and provider.keys == [] and records_head(made) == before


# ---------------------------------------------------- the state and the server

@pytest.mark.req("FR-164", "SR-040")
def test_the_state_of_the_plan_says_why_and_offers_no_start(made):
    """Issue #195: what the page shows and disables comes from this state and this inbox."""
    set_level(made, RESTRICTED)
    assert made.factory("approve", "plan", PLAN).code == 0
    state = made.factory("plan", "status", PLAN, "--json").json["data"]["state"]
    assert state["code"] == "waits" and not state["can_run"] and state["command"] is None and "is 'restricted'" in state["text"]
    items = made.factory("inbox", "--json").json["data"]["items"]
    assert not [item for item in items if item["kind"] == "run_plan"]
    step = made.factory("overview", "--json").json["data"]["requirements"][0]["tasks"][0]["next"]
    assert step["code"] == "plan_holds" and step["command"] is None


@pytest.mark.req("FR-191", "SR-040")
def test_the_server_starts_the_plan_at_a_click_only_and_does_not_try_it_again(made, provider):
    """Issue #195: no loop, also after the records changed; nothing counts as reviewed."""
    set_level(made, RESTRICTED)
    assert made.factory("approve", "plan", PLAN).code == 0
    server = in_a_session(made)
    server.plans.start(made.project.repo, PLAN)                           # as the route `startPlan` does
    server.settle()
    assert server.plans.answer(PLAN)["error"]["code"] == looks.NOT_OPEN
    for word in ("pause", "resume"):                                      # the records moved
        assert made.factory("plan", word, PLAN, "--reason", "A test.", "--session").code == 0
    server.time += 3600
    server.settle()
    assert [asked for asked in server.asked if asked.startswith("plan run")] == [f"plan run {PLAN}"]
    assert provider.sent == [] and made.records("review") == [] and made.records("role-run") == []
    assert not [r for r in made.records("approval") if r.data["covers"][0]["kind"] == "change"]


# --------------------------------------------------------- the General Manager

@pytest.fixture
def portfolio(tmp_path, monkeypatch, capsys):
    """trusscalc, open, and beamcheck; both wait for an approval. Returns the project the commands run in, and beamcheck."""
    for name in ("a", "b"):
        (tmp_path / name).mkdir()
    beamcheck = CliProject(tmp_path / "b", monkeypatch, capsys, identifier="beamcheck")
    trusscalc = CliProject(tmp_path / "a", monkeypatch, capsys)
    registered(trusscalc, beamcheck.project.repo, ".")
    return trusscalc, beamcheck, configured(tmp_path)


def gm_run(made):
    return made.factory("gm", "run", "--json", repo=False)


@pytest.mark.req("FR-188", "SR-054", "SR-040")
@pytest.mark.parametrize("line", [RESTRICTED, NOT_OPEN["local only"]], ids=["restricted", "local only"])
def test_the_general_manager_leaves_a_project_out_that_is_not_open_and_names_it(portfolio, line):
    """Issue #195: before, the provider of the General Manager read the facts of every registered project."""
    trusscalc, beamcheck, folder = portfolio
    set_level(beamcheck, line)
    data = gm_run(trusscalc).json["data"]
    (request,) = trusscalc.role_adapter.requests
    assert "trusscalc" in request.inputs[0].text and "beamcheck" not in request.inputs[0].text
    assert data["outcome"] == "completed" and {p["project"] for p in data["proposals"]} == {"trusscalc"}
    assert [one["project"] for one in data["not_open"]] == ["beamcheck"] and data["left_out"] == 1
    (record,) = [one for path, one in files(folder).items() if path.startswith("runs/")]
    assert record["left_out"] == [{"fact": "the project beamcheck", "why": data["not_open"][0]["why"]}]


@pytest.mark.req("FR-188", "SR-054", "SR-040")
def test_with_only_such_projects_the_general_manager_is_refused_and_writes_nothing(portfolio):
    """Issue #195."""
    trusscalc, beamcheck, folder = portfolio
    for made in (trusscalc, beamcheck):
        set_level(made, RESTRICTED)
    refused = gm_run(trusscalc)
    assert refused.code == 1 and refused.json["error"]["code"] == looks.NOT_OPEN, refused
    assert "trusscalc" in refused.json["error"]["text"] and "beamcheck" in refused.json["error"]["text"]
    assert trusscalc.role_adapter.requests == [] and not folder.exists()


@pytest.mark.req("FR-188", "SR-054", "SR-040")
def test_a_project_whose_level_cannot_be_read_becomes_a_proposal_the_model_hears_nothing_of(portfolio):
    """Issue #195: FR-188 asks for the proposal; the core writes it itself, last, and also when it is the only one."""
    trusscalc, beamcheck, folder = portfolio
    set_level(beamcheck, NOT_OPEN["unreadable"])
    data = gm_run(trusscalc).json["data"]
    (request,) = trusscalc.role_adapter.requests
    assert str(beamcheck.project.repo) not in request.inputs[0].text and "portfolio |" not in request.inputs[0].text
    assert data["proposals"][-1]["kind"] == "portfolio" and str(beamcheck.project.repo) in data["proposals"][-1]["fact"]
    set_level(trusscalc, NOT_OPEN["unreadable"])
    data = gm_run(trusscalc).json["data"]
    assert len(trusscalc.role_adapter.requests) == 1 and [p["kind"] for p in data["proposals"]] == ["portfolio", "portfolio"]
