"""Tests of the General Manager (RC-017, ADR-0021, proposed): FR-188 for its run, FR-189 for its proposals, SR-054 for what it
never does; the acceptance tests AT-1 to AT-8 of the record and one test per item of "what is never automated".

Two temporary projects stand for the registered projects of the human: trusscalc with a change that waits and an open
session, beamcheck with the blocker of a failed verification. The General Manager runs with the test role adapter, which
ranks the candidates oldest first and needs no model.
"""

import json
import sys
from dataclasses import replace
from datetime import datetime, timezone
from pathlib import Path

import pytest
import yaml
from jsonschema import Draft202012Validator

from factory.application import seams
from factory import general_manager
from factory.cli import commands
from factory.role_runs import Access, Ranking, RoleRefused
from helpers.cli_project import CliProject
from test_portfolio import registered
from test_roles import OWNERS_NAMES, owners_name

ROOT = Path(__file__).resolve().parents[2]
CONFIG = '[roles.general-manager]\nmodel = "test-gm"\nprovider = "test"\ncredential = "FACTORY_GM_KEY"\n'


def configured(tmp_path, text=CONFIG):
    home = tmp_path / "a" / "home" / ".factory"
    home.mkdir(parents=True, exist_ok=True)
    (home / "config.toml").write_text(text, encoding="utf-8")
    return home / "general-manager"


@pytest.fixture
def two(tmp_path, monkeypatch, capsys):
    """trusscalc with a change that waits since the start and an open session; beamcheck, two hours later, with a blocker."""
    from unit.test_session import opened

    for name in ("a", "b"):
        (tmp_path / name).mkdir()
    first = CliProject(tmp_path / "a", monkeypatch, capsys)
    (run,) = opened(first)
    second = CliProject(tmp_path / "b", monkeypatch, capsys, verification="failed", identifier="beamcheck")
    second.clock.advance(120)
    second.to_evidence()
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "a" / "state"))
    monkeypatch.setenv("USERPROFILE", str(tmp_path / "a" / "home"))
    registered(second, first.project.repo, ".")
    folder = configured(tmp_path)
    return first, second, run, folder


def validated(data, kind):
    schema = json.loads((ROOT / "schemas" / f"factory-{kind}-1.schema.json").read_text(encoding="utf-8"))
    return sorted(error.message for error in Draft202012Validator(schema).iter_errors(data))


def files(folder):
    return {path.relative_to(folder).as_posix(): yaml.safe_load(path.read_text(encoding="utf-8")) for path in folder.rglob("*.yaml")}


# ------------------------------------------------------------------ FR-188: the run

@pytest.mark.req("FR-188", "FR-189")
def test_a_run_writes_ranked_proposals_from_the_portfolio_with_fact_reason_links_and_the_prepared_command(two):
    first, second, run, folder = two
    ran = second.factory("gm", "run", "--json")
    assert ran.code == 0, ran
    data = ran.json["data"]
    assert data["outcome"] == "completed" and data["candidates"] == 4 and data["left_out"] == 0 and data["reason"] is None
    ranks = [(p["rank"], p["project"], p["kind"]) for p in data["proposals"]]
    assert ranks[0] == (1, "trusscalc", "approval") and (4, "beamcheck", "blocker") in ranks       # oldest first: the test adapter's order
    change = next(p for p in data["proposals"] if p["project"] == "trusscalc" and p["kind"] == "approval" and p["command"] and "approve change" in p["command"])
    assert change["command"] == f'factory approve change {run} --project "{first.project.repo.resolve()}"'
    assert {"kind": "record", "ref": run, "project": "trusscalc"} in change["evidence"] and change["since"] and change["reason"] == change["fact"]
    blocker = next(p for p in data["proposals"] if p["kind"] == "blocker")
    assert blocker["command"].startswith("factory decide BLK-") and blocker["since"] > change["since"] and blocker["state"] == "open"
    written = files(folder)
    assert sorted(path.split("/")[0] for path in written) == ["proposals"] * 4 + ["runs"]
    (record,) = [one for path, one in written.items() if path.startswith("runs/")]
    assert record["id"] == data["run"] and record["outcome"] == "completed" and record["candidates"] == 4 and len(record["outputs"]) == 4
    assert record["inputs"][0]["kind"] == "portfolio" and record["credential"] == "FACTORY_GM_KEY" and record["model_reported"] == "test-reviewer"
    assert validated(record, "gm-run") == [] and all(validated(one, "proposal") == [] for path, one in written.items() if path.startswith("proposals/"))
    listed = second.factory("gm", "proposals", "--json")
    assert listed.code == 0 and [p["rank"] for p in listed.json["data"]["proposals"]] == [1, 2, 3, 4]
    assert listed.json["data"]["last_run"] == {"run": record["id"], "created": record["created"], "outcome": "completed"}
    shown = second.factory("gm", "proposals")
    assert shown.project_line.startswith("projects: all registered projects (") and record["id"] in shown.out   # the first line spans the registry
    assert "approve" in shown.out and "decide" in shown.out and "RUN-" in shown.out                      # the table shows the prepared commands


@pytest.mark.req("FR-188")
def test_an_answer_that_names_what_the_candidates_do_not_name_is_refused_and_leaves_no_proposal(two):
    first, second, run, folder = two
    second.role_adapter.ranking = (("C1", "fine"), ("C9", "made up"))
    ran = second.factory("gm", "run", "--json")
    assert ran.code == 0 and ran.json["data"]["outcome"] == "refused" and ran.json["data"]["proposals"] == []
    assert "names C9, which is no candidate" in ran.json["data"]["reason"]
    written = files(folder)
    assert [path.split("/")[0] for path in written] == ["runs"] and validated(next(iter(written.values())), "gm-run") == []
    second.role_adapter.ranking = (("C1", "once"), ("C1", "twice"))
    assert "twice" in second.factory("gm", "run", "--json").json["data"]["reason"]
    assert second.factory("gm", "proposals", "--json").json["data"]["proposals"] == []


@pytest.mark.req("SR-054")
def test_a_run_over_its_cost_limit_is_marked_and_the_next_run_refuses_until_the_limit_is_raised(two, tmp_path):
    first, second, run, folder = two
    configured(tmp_path, CONFIG + "limit = { cost_usd = 0.005 }\n")
    ran = second.factory("gm", "run", "--json")
    assert ran.code == 0 and ran.json["data"]["outcome"] == "over_limit" and len(ran.json["data"]["proposals"]) == 4
    assert ran.json["data"]["reason"] == "the run cost 0.010 USD, over its limit of 0.005 USD"
    refused = second.factory("gm", "run", "--json")
    assert refused.code == 1 and "raise cost_usd in [roles.general-manager].limit" in refused.out
    assert second.factory("gm", "proposals", "--json").json["data"]["last_run"]["outcome"] == "over_limit"
    configured(tmp_path, CONFIG + "limit = { cost_usd = 0.5, input_tokens = 100 }\n")           # raised; and a small input limit
    again = second.factory("gm", "run", "--json")
    assert again.code == 0 and again.json["data"]["outcome"] == "completed"
    assert again.json["data"]["left_out"] >= 1 and again.json["data"]["left_out"] + len(again.json["data"]["proposals"]) == 4
    (record,) = [one for one in files(folder).values() if one["schema"] == "factory/gm-run/1" and one["id"] == again.json["data"]["run"]]
    assert record["limit"] == {"input_tokens": 100.0, "output_tokens": 4000.0, "cost_usd": 0.5} and record["left_out"][0]["why"].startswith("left out for the input limit")


@pytest.mark.req("FR-188")
def test_an_empty_portfolio_asks_no_model_and_an_unreadable_project_is_a_proposal_of_the_kind_portfolio(tmp_path, monkeypatch, capsys):
    made = CliProject(tmp_path / "a", monkeypatch, capsys) if (tmp_path / "a").mkdir() is None else None
    monkeypatch.setenv("USERPROFILE", str(tmp_path / "a" / "home"))
    folder = configured(tmp_path)
    ran = made.factory("gm", "run", "--json", repo=False)
    assert ran.code == 0 and ran.json["data"]["outcome"] == "nothing_to_propose" and ran.json["data"]["candidates"] == 0
    assert made.role_adapter.requests == [] and [p.split("/")[0] for p in files(folder)] == ["runs"]
    registered(made, ".")
    gone = tmp_path / "gone"
    gone.mkdir()
    registered(made, str(gone)) if False else None
    (tmp_path / "a" / "home" / ".factory" / "projects.toml").write_text(
        f'[[project]]\nfolder = "{made.project.repo.resolve().as_posix()}"\n\n[[project]]\nfolder = "{gone.as_posix()}"\n', encoding="utf-8")
    ran = made.factory("gm", "run", "--json", repo=False)
    assert ran.code == 0, ran
    kinds = {(p["project"], p["kind"]) for p in ran.json["data"]["proposals"]}
    assert (None, "portfolio") in kinds and any(k == "approval" for _, k in kinds)
    portfolio = next(p for p in ran.json["data"]["proposals"] if p["kind"] == "portfolio")
    assert portfolio["command"] == "factory projects list" and str(gone) in portfolio["fact"] and portfolio["evidence"][0]["kind"] == "folder"


# ------------------------------------------------- SR-054: what is never automated

def key_functions(no_key, no_start) -> dict:
    """The functions through which an operation reaches a key, each replaced by one that fails the test."""
    return {"_with_key": no_key, "_person_present": lambda role: no_key(None, role), "_approving_key": no_start,
            "_rejecting_key": no_start, "_session_only": no_start}


@pytest.mark.req("SR-054")
def test_the_general_manager_holds_no_key_starts_nothing_calls_no_github_and_writes_nothing_outside_its_folder(two, monkeypatch):
    first, second, run, folder = two
    before = {made: (made.project.git("rev-parse", "factory-records").strip(), made.project.git("rev-parse", "main").strip(),
                     made.project.git("status", "--porcelain")) for made in (first, second)}
    calls = len(second.github.calls) + len(first.github.calls)
    registry = (Path(second.project.repo).parent.parent / "a" / "home" / ".factory" / "projects.toml").read_text(encoding="utf-8")

    def no_key(session, role):
        raise AssertionError(f"the General Manager asked for the {role} key")

    def no_start(*arguments, **options):
        raise AssertionError("the General Manager started or asked something")

    # every module that holds a key function, wherever it took it from, gm.py among them (the guard of #121 was weaker)
    for name, module in list(sys.modules.items()):
        if name.startswith("factory.") and module is not None:
            for function, replacement in key_functions(no_key, no_start).items():
                if hasattr(module, function):
                    monkeypatch.setattr(module, function, replacement)
    monkeypatch.setattr(seams, "github_of", no_start)
    monkeypatch.setattr("factory.verification.GhCli", no_start)
    monkeypatch.setattr(commands.factory.adapters, "get_adapter", no_start)
    ran = second.factory("gm", "run", "--json")
    assert ran.code == 0 and ran.json["data"]["outcome"] == "completed"
    assert second.factory("gm", "dismiss", ran.json["data"]["proposals"][0]["id"]).code == 0
    for made, state in before.items():                                               # items 1 to 4: no record, no commit, no change
        assert (made.project.git("rev-parse", "factory-records").strip(), made.project.git("rev-parse", "main").strip(),
                made.project.git("status", "--porcelain")) == state
    assert len(second.github.calls) + len(first.github.calls) == calls
    assert (Path(second.project.repo).parent.parent / "a" / "home" / ".factory" / "projects.toml").read_text(encoding="utf-8") == registry
    written = files(folder)
    assert all("signature" not in one and one["by"] == "factory" for one in written.values())       # item 1: unsigned, the core wrote them
    assert {kind for one in written.values() for kind in one} <= {
        "schema", "id", "created", "by", "role", "adapter", "provider", "credential", "model_requested", "model_reported", "inputs", "outputs",
        "candidates", "left_out", "limit", "usage", "started", "ended", "outcome", "reason", "run", "project", "kind", "rank", "fact", "reason",
        "since", "evidence", "command", "state", "dismissed"}


@pytest.mark.req("SR-054")
def test_the_commands_of_the_proposals_are_the_cores_and_a_secret_in_a_candidate_stops_the_request():
    now = datetime(2026, 12, 15, 8, 0, tzinfo=timezone.utc)
    access = Access("test-gm", "test", "FACTORY_GM_KEY")
    one = general_manager.Candidate("C1", "trusscalc", "approve", "a change waits", "2026-12-15T06:00:00Z", (), "factory approve change RUN-x")
    ranked = Ranking("m", {}, (("C1", "do it"),))
    assert general_manager.ranking_problem(ranked, [one]) is None
    assert "no candidate" in general_manager.ranking_problem(Ranking("m", {}, (("C2", "x"),)), [one])
    secret = general_manager.Candidate("C2", "trusscalc", "blocker", "the token ghp_abcdefghijklmnopqrstuvwxyz0123456789 leaked", None, (), None)
    with pytest.raises(RoleRefused, match="form of a secret"):
        general_manager.request_for([one, secret], access, general_manager.DEFAULT_LIMIT, now, "registry")
    request, kept, left = general_manager.request_for([one], access, general_manager.DEFAULT_LIMIT, now, "registry")
    assert kept == [one] and left == [] and request.role == "general-manager" and request.inputs[0].kind == "portfolio"
    assert "C1 | trusscalc | approve | waiting 120 min | a change waits | command: factory approve change RUN-x" == request.inputs[0].text


@pytest.mark.req("SR-054")
@pytest.mark.parametrize("text, problem", [
    ('[roles.general-manager]\nprovider = "test"\ncredential = "FACTORY_GM_KEY"\n', "no model: set model in the table [roles.general-manager]"),
    ('[roles.general-manager]\nmodel = "test-gm"\nprovider = "test"\n', "no credential"),
    ('[roles.general-manager]\nmodel = "test-gm"\nprovider = "test"\ncredential = "ghp_abcdefghijklmnopqrstuvwxyz0123456789"\n', "form of a secret"),
])
def test_the_general_manager_refuses_an_access_that_is_missing_or_has_the_form_of_a_secret_before_any_request(two, tmp_path, text, problem):
    first, second, run, folder = two
    configured(tmp_path, text)
    refused = second.factory("gm", "run", "--json")
    assert refused.code == 1 and problem in refused.out and second.role_adapter.requests == [] and not folder.exists()


@pytest.mark.req("SR-053", "SR-054")
@pytest.mark.parametrize("name", OWNERS_NAMES)
def test_the_general_manager_refuses_a_credential_that_names_the_owners_keys_or_the_gh_login_of_any_registered_project(two, tmp_path, monkeypatch, name):
    first, second, run, folder = two
    monkeypatch.setenv("GH_CONFIG_DIR", str(tmp_path / "gh"))
    credential = owners_name(name, second.project.human, second.project.factory, first.project.repo, tmp_path / "gh")   # trusscalc's session key
    configured(tmp_path, CONFIG.replace('credential = "FACTORY_GM_KEY"', f"credential = '{credential}'"))
    refused = second.factory("gm", "run", "--json")
    assert refused.code == 1 and "owner's own key or login" in refused.out and second.role_adapter.requests == [] and not folder.exists()


@pytest.mark.req("FR-189")
def test_dismiss_marks_one_proposal_and_changes_nothing_else_and_the_schedule_prints_a_line_and_runs_nothing(two):
    first, second, run, folder = two
    proposals = second.factory("gm", "run", "--json").json["data"]["proposals"]
    before = files(folder)
    dismissed = second.factory("gm", "dismiss", proposals[1]["id"][-6:], "--json")
    assert dismissed.code == 0 and dismissed.json["data"] == {"proposal": proposals[1]["id"], "state": "dismissed"}
    after = files(folder)
    changed = after.pop(f"proposals/{proposals[1]['id']}.yaml")
    before.pop(f"proposals/{proposals[1]['id']}.yaml")
    assert after == before and changed["state"] == "dismissed" and changed["dismissed"] and validated(changed, "proposal") == []
    assert [p["id"] for p in second.factory("gm", "proposals", "--json").json["data"]["proposals"]] == [p["id"] for p in proposals if p != proposals[1]]
    assert len(second.factory("gm", "proposals", "--all", "--json").json["data"]["proposals"]) == 4
    assert second.factory("gm", "dismiss", proposals[1]["id"], "--json").json["outcome"] == "nothing_to_do"
    assert second.factory("gm", "dismiss", "PRP-20000101T000000Z-000000").code == 2
    requests = len(second.role_adapter.requests)
    schedule = second.factory("gm", "run", "--schedule", "--json")
    assert schedule.code == 0 and schedule.json["data"]["schedule"]["cron"] == "0 8 * * * factory gm run" and "schtasks" in schedule.json["data"]["schedule"]["windows"]
    assert len(second.role_adapter.requests) == requests and len(files(folder)) == 5


@pytest.mark.req("FR-189")
def test_a_dismissed_proposal_stays_dismissed_for_the_same_item_and_records_and_a_new_record_is_a_new_proposal(two):
    first, second, run, folder = two
    proposals = second.factory("gm", "run", "--json").json["data"]["proposals"]
    change = next(p for p in proposals if p["command"] and "approve change" in p["command"])
    assert second.factory("gm", "dismiss", change["id"]).code == 0
    dismissed_at = files(folder)[f"proposals/{change['id']}.yaml"]["dismissed"]
    again = second.factory("gm", "run", "--json").json["data"]
    assert again["outcome"] == "completed" and again["candidates"] == 4 and again["left_out"] == 1 and len(again["proposals"]) == 3
    assert all(p["command"] != change["command"] for p in again["proposals"])
    record = next(one for one in files(folder).values() if one.get("schema") == "factory/gm-run/1" and one["id"] == again["run"])
    assert record["left_out"] == [{"fact": change["fact"], "why": f"dismissed as {change['id']} on {dismissed_at}: the same item and the same records"}]
    listed = second.factory("gm", "proposals", "--json").json["data"]["proposals"]
    assert change["id"] not in [p["id"] for p in listed] and all(p["command"] != change["command"] for p in listed)
    for proposal in listed:                                                              # every item dismissed: no request, nothing proposed
        assert second.factory("gm", "dismiss", proposal["id"]).code == 0
    requests = len(second.role_adapter.requests)
    nothing = second.factory("gm", "run", "--json").json["data"]
    assert nothing["outcome"] == "nothing_to_propose" and nothing["left_out"] == 4 and nothing["proposals"] == []
    assert len(second.role_adapter.requests) == requests
    # a new record for the same item is a new proposal: the candidate names another record than the dismissed proposal
    same = general_manager.Candidate("C1", "trusscalc", "approval", "a change waits", None,
                                     ({"kind": "task", "ref": "TASK-0001", "project": "trusscalc"}, {"kind": "record", "ref": "RUN-a", "project": "trusscalc"}),
                                     "factory approve change RUN-a")
    newer = replace(same, id="C2", evidence=(same.evidence[0], {"kind": "record", "ref": "RUN-b", "project": "trusscalc"}), command="factory approve change RUN-b")
    before = {"id": "PRP-x", "project": "trusscalc", "kind": "approval", "evidence": [dict(link) for link in reversed(same.evidence)],
              "state": "dismissed", "dismissed": "2026-12-15T09:00:00Z"}
    kept, left = general_manager.still_dismissed([same, newer], [before, {**before, "id": "PRP-open", "state": "open"}])
    assert kept == [newer] and left == [{"fact": "a change waits", "why": "dismissed as PRP-x on 2026-12-15T09:00:00Z: the same item and the same records"}]


@pytest.mark.req("FR-188", "SR-054")
def test_a_plan_whose_role_runs_used_more_than_its_budget_becomes_a_budget_proposal_with_approve_plan_and_nothing_is_signed(tmp_path, monkeypatch, capsys):
    from test_plan_run import PLAN, project_with_plan

    (tmp_path / "a").mkdir()
    made = project_with_plan(tmp_path / "a", monkeypatch, capsys, cost_usd=0.25)
    made.role_adapter.cost_usd = 0.5
    assert made.factory("plan", "run", PLAN).code == 0                            # the Reviewer's run costs twice the budget
    (role_run,) = made.records("role-run")
    approvals, tree = [r.id for r in made.records("approval")], made.project.git("status", "--porcelain")
    monkeypatch.setenv("USERPROFILE", str(tmp_path / "a" / "home"))
    configured(tmp_path)
    registered(made, ".")
    ran = made.factory("gm", "run", "--json", repo=False)
    assert ran.code == 0, ran
    budget = next(p for p in ran.json["data"]["proposals"] if p["kind"] == "budget")
    assert budget["command"] == f'factory approve plan {PLAN} --project "{made.project.repo.resolve()}"'
    assert budget["fact"] == (f"the runs of the plan {PLAN} have cost 0.50 USD; its budget is 0.25 USD; 1 role run(s) of its team count "
                              "toward it; raising the budget changes the plan file and needs one new signature")
    assert budget["since"] == role_run.data["created"] and budget["evidence"] == [
        {"kind": "plan", "ref": PLAN, "project": "trusscalc"}, {"kind": "record", "ref": approvals[0], "project": "trusscalc"}]
    assert [r.id for r in made.records("approval")] == approvals                 # the core prepared the command; nothing is signed
    assert made.project.git("status", "--porcelain") == tree


@pytest.mark.req("FR-188")
def test_a_changes_requested_review_and_a_paused_plan_and_a_failed_doctor_become_candidates_with_their_commands(tmp_path, monkeypatch, capsys):
    from test_plan_run import PLAN, project_with_plan
    from test_security_engineer import GOAL

    (tmp_path / "a").mkdir()
    made = project_with_plan(tmp_path / "a", monkeypatch, capsys, attempts=1, goal=GOAL)
    made.role_adapter.verdict = "changes_requested"
    assert made.factory("plan", "run", PLAN).code == 0                            # the change waits as grade 2 with the review
    assert made.factory("plan", "pause", PLAN, "--reason", "Read first.").code == 0
    from factory.application import portfolio as portfolio_module
    portfolio_module.store_result(made.project.repo, "doctor", "failed", "2026-12-14T07:00:00Z", failed=["gh"])
    monkeypatch.setenv("USERPROFILE", str(tmp_path / "a" / "home"))
    configured(tmp_path)
    registered(made, ".")
    ran = made.factory("gm", "run", "--json", repo=False)
    assert ran.code == 0, ran
    by_kind = {p["kind"]: p for p in ran.json["data"]["proposals"]}
    assert "requests changes: The test adapter requests a change here." in by_kind["review"]["fact"] and "approve change" in by_kind["review"]["command"]
    assert by_kind["budget"]["command"].startswith(f"factory plan resume {PLAN} --project") and "Read first." in by_kind["budget"]["fact"]
    assert by_kind["setup"]["command"].startswith("factory doctor --project") and "gh" in by_kind["setup"]["fact"] and by_kind["setup"]["since"] == "2026-12-14T07:00:00Z"
