"""The proposals of the General Manager in the command center, read-only (IR-034; RC-017, ADR-0021, proposed; FR-189).

`factory gm proposals --json` answers the proposals ranked with the fact, the reason, the links and the command the core
prepared; the server projects them as the resource `proposals`, across the registry; both frontends show them and prepare
the dismissal as the command `factory gm dismiss`, because the route of the contract has no handler and the page starts
nothing (IR-028).
"""

import json
from pathlib import Path

import pytest

from factory.center import resources
from factory.center.adapters import LiveAdapter, RegistryAdapter
from test_command_center_server import conforms, errors, schema, served  # noqa: F401  (served is a fixture)
from test_general_manager import two  # noqa: F401  (a fixture)

ROOT = Path(__file__).resolve().parents[2]
CONTRACT = ROOT / "docs" / "03-architecture" / "spec" / "command-center"
STATIC = ROOT / "src" / "factory" / "center" / "static"
NEXT = ROOT / "src" / "factory" / "center" / "next" / "src"


@pytest.mark.req("IR-034", "FR-189")
def test_the_server_serves_the_proposals_ranked_from_gm_proposals_read_only_and_a_run_or_a_dismissal_is_a_change(two):
    first, second, run, folder = two
    across = RegistryAdapter()
    before = across.state()
    nothing = across.get("proposals")
    assert nothing["outcome"] == "done" and conforms(nothing) and nothing["data"] == {"proposals": [], "last_run": None}
    assert second.factory("gm", "run").code == 0
    answer = across.get("proposals")
    assert answer["outcome"] == "done" and conforms(answer), answer
    listed = answer["data"]["proposals"]
    assert [p["rank"] for p in listed] == [1, 2, 3, 4] and answer["data"]["last_run"]["outcome"] == "completed"
    change = next(p for p in listed if p["command"] and p["command"].startswith(f"factory approve change {run} --project"))
    assert change["kind"] == "approval" and change["reason"] and {"kind": "record", "ref": run, "project": "trusscalc"} in change["evidence"] and change["since"]
    assert all(p["origin"] == "general-manager" and p["is_approval_evidence"] is False and "schema" not in p and "by" not in p for p in listed)
    assert across.state() != before                                                    # the run is a change the event stream reports
    one_project = LiveAdapter(first.project.repo)
    assert one_project.get("proposals")["data"] == answer["data"]                     # the server of one project shows them too
    after_run = one_project.state()
    assert second.factory("gm", "dismiss", listed[1]["id"]).code == 0
    assert one_project.state() != after_run
    left = [p["id"] for p in across.get("proposals")["data"]["proposals"]]
    assert left == [p["id"] for p in listed if p["id"] != listed[1]["id"]]


@pytest.mark.req("IR-034", "IR-028")
def test_the_fixture_is_what_the_projection_delivers_and_both_frontends_show_the_proposals_and_prepare_the_dismissal_as_a_command():
    fixture = json.loads((CONTRACT / "fixtures" / "proposals.normal.json").read_text(encoding="utf-8"))
    rows = [{key: value for key, value in p.items() if key not in ("origin", "is_approval_evidence")} for p in fixture["data"]["proposals"]]
    made = resources.proposals({"proposals": rows, "last_run": fixture["data"]["last_run"]})
    assert made == fixture["data"] and errors(schema("proposals"), made) == []
    openapi = json.loads((CONTRACT / "openapi.json").read_text(encoding="utf-8"))["paths"]
    assert openapi["/v0/proposals"]["get"]["x-writes-records"] is False
    dismiss = openapi["/v0/proposals/{proposal}/dismiss"]["post"]
    assert dismiss["x-writes-records"] is False and "factory gm dismiss" in dismiss["x-source"]
    old = (STATIC / "screens" / "mission.js").read_text(encoding="utf-8")
    assert "proposal.reason" in old and "proposal.evidence" in old and "proposal.command" in old and "factory gm dismiss ${proposal.id}" in old
    assert "fetch(" not in old and "POST" not in old and "/v0/proposals" in (STATIC / "data.js").read_text(encoding="utf-8")
    new = (NEXT / "Overview.tsx").read_text(encoding="utf-8")
    assert "proposal.reason" in new and "proposal.evidence" in new and "'factory gm dismiss ' + proposal.id" in new
    assert "method:" not in new and "POST" not in new and "'proposals'" in (NEXT / "data.ts").read_text(encoding="utf-8")


@pytest.mark.req("IR-034", "IR-028")
def test_the_dismiss_route_of_the_contract_has_no_handler_and_the_mock_serves_the_proposals(served):
    status, _, body = served("POST", "/v0/proposals/PRP-20261215T080012Z-7b2d4f/dismiss")
    assert status == 405 and b"GET only" in body
    status, _, body = served("GET", "/v0/proposals")
    answer = json.loads(body)
    assert status == 200 and answer["resource"] == "proposals" and conforms(answer) and answer["data"]["proposals"][0]["rank"] == 1
    status, _, body = served("GET", "/v0/proposals?case=warning")
    assert status == 200 and json.loads(body)["data"]["proposals"][1]["state"] == "dismissed"
