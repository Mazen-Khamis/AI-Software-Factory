"""The memory graph and the registry of the agents (RC-025): FR-201 and FR-203, with the state of every part (FR-161).

No model is asked: the runs come from the test adapter and the use of a manager from a line written by the test.
"""

import json
from pathlib import Path

import pytest

from factory import roles
from factory.role_runs import Finding
from factory.application import agent_use, manager_state, memory, parts, registry
from factory.center import assistant
from factory.center.adapters import LiveAdapter, RegistryAdapter
from helpers.task_project import TASK
from test_command_center_server import conforms
from test_managers import two  # noqa: F401 - the two projects
from test_plan_run import PLAN, project_with_plan
from test_portfolio import two as waiting  # noqa: F401 - the same, and calls go to beamcheck
from test_reviewer import in_a_session
from test_role_confidentiality import RESTRICTED, set_level


def nodes(answer, kind):
    return [node for node in answer["data"]["nodes"] if node["kind"] == kind]


def edge_of(answer, node):
    (edge,) = [edge for edge in answer["data"]["edges"] if edge["from"] == node["id"]]
    return edge["kind"], edge["to"]


@pytest.mark.req("FR-161")
def test_what_cannot_be_read_never_looks_like_no_data():
    assert parts.part_of([1], "none yet", []) == {"state": "available", "reason": None}
    assert parts.part_of([], "none yet", []) == {"state": "no_data", "reason": "none yet"}
    assert parts.part_of([], "none yet", ["b is no clone"]) == {"state": "unavailable", "reason": "b is no clone"}
    assert parts.part_of([1], "none yet", ["b is no clone"]) == {"state": "available", "reason": "not complete: b is no clone"}


@pytest.mark.req("FR-201")
def test_every_node_names_the_record_or_file_it_comes_from_and_a_decision_hangs_on_its_requirement(waiting):  # noqa: F811
    first, second, _ = waiting
    (blocker,) = second.records("blocker")
    assert second.factory("decide", blocker.id, "retry", "--note", "Start once more.").code == 0
    answer = RegistryAdapter().get("memory")
    assert conforms(answer) and {node["project"] for node in nodes(answer, "project")} == {"trusscalc", "beamcheck"}
    (decision,), (record,) = nodes(answer, "decision"), second.records("decision")
    assert decision["text"] == "retry: Start once more." and decision["at"] == record.data["created"] and decision["task"] == TASK
    assert decision["source"] == {"kind": "record", "path": record.path, "commit": record.commit}
    assert edge_of(answer, decision) == ("concerns", "beamcheck/REQ-0001")
    for node in nodes(answer, "requirement"):
        made = first if node["project"] == "trusscalc" else second
        assert node["source"]["path"] == f"requirements/{node['ref']}.yaml" and node["at"]
        assert node["text"].split()[0] in made.project.git("show", f"{node['source']['commit']}:{node['source']['path']}")
        assert edge_of(answer, node) == ("belongs_to", f"{node['project']}/{node['project']}")
    assert answer["data"]["parts"]["findings"]["state"] == "no_data"


@pytest.mark.req("FR-201")
def test_a_finding_of_a_review_is_a_node_of_its_own_on_the_requirement_of_its_task(tmp_path, monkeypatch, capsys):
    made = project_with_plan(tmp_path, monkeypatch, capsys)
    in_a_session(made)
    made.role_adapter.findings = (Finding("note", "none", "The name k says nothing."),)
    assert made.factory("plan", "run", PLAN).code == 0
    answer = LiveAdapter(made.project.repo).get("memory", project="trusscalc")
    assert conforms(answer) and len(nodes(answer, "finding")) == len(made.records("review")) == 2
    for node in nodes(answer, "finding"):
        (review,) = [record for record in made.records("review") if node["ref"] == f"{record.id}#1"]
        assert (node["text"], node["severity"], node["file"], node["run"]) == ("The name k says nothing.", "note", None, review.data["run"])
        assert edge_of(answer, node)[0] == "concerns"


@pytest.mark.req("FR-201")
def test_the_memory_of_a_project_shows_only_its_own_records_and_the_workspace_a_restricted_one_too(two):  # noqa: F811
    _, second = two
    set_level(second, RESTRICTED)
    adapter = RegistryAdapter()
    own = adapter.get("memory", project="trusscalc")
    assert conforms(own) and {node["project"] for node in own["data"]["nodes"]} == {"trusscalc"}
    assert [row["project"] for row in own["data"]["projects"]] == ["trusscalc"] and "beamcheck" not in json.dumps(own)
    assert "beamcheck" in {node["project"] for node in adapter.get("memory")["data"]["nodes"]}         # the owner's own view, as the portfolio
    assert adapter.get("memory", project="nowhere")["error"]["code"] == "project_unknown"


@pytest.mark.req("FR-201", "FR-161")
def test_a_project_that_cannot_be_read_is_named_in_every_part_and_the_others_answer(two, tmp_path):  # noqa: F811
    first, _ = two
    gone = tmp_path / "gone"
    registry.registry_file().write_text(registry.registry_file().read_text(encoding="utf-8").replace(str(first.project.repo.resolve()).replace("\\", "\\\\"),
                                                                                                  str(gone).replace("\\", "\\\\")), encoding="utf-8")
    answer = RegistryAdapter().get("memory")
    assert conforms(answer) and {node["project"] for node in answer["data"]["nodes"]} == {"beamcheck"}
    assert [error["folder"] for error in answer["data"]["errors"]] == [str(gone)]
    found = answer["data"]["parts"]
    assert found["findings"]["state"] == "unavailable" and str(gone) in found["findings"]["reason"]
    assert found["requirements"]["state"] == "available" and "not complete" in found["requirements"]["reason"]


@pytest.mark.req("FR-201")
def test_the_oldest_nodes_beyond_the_limit_are_left_out_and_counted(monkeypatch):
    monkeypatch.setattr(memory, "AT_MOST", 2)
    made = [{"id": f"p/{n}", "kind": "finding", "project": "p", "at": f"2026-12-0{n}T00:00:00Z"} for n in (1, 3, 2)]
    shown, left_out = memory._newest(made)
    assert [node["id"] for node in shown] == ["p/3", "p/2"] and left_out == {"requirement": 0, "decision": 0, "finding": 1}


@pytest.mark.req("FR-201", "FR-161")
def test_the_cost_of_the_day_and_the_month_holds_the_managers_and_says_what_it_does_not_hold(two):  # noqa: F811
    first, _ = two
    now = first.clock.now()
    log = manager_state.of_project(first.project.repo).use_log
    log.parent.mkdir(parents=True, exist_ok=True)
    lines = [{"at": at, "model": "claude-haiku-5-5", "input_tokens": 1000, "output_tokens": 100, "rounds": 1}
             for at in (now.strftime("%Y-%m-%dT00:00:00Z"), "2020-01-01T00:00:00Z")]
    log.write_text("".join(json.dumps(line) + "\n" for line in lines), encoding="utf-8")
    found, errors = agent_use.on_this_machine({"trusscalc": first.project.repo}, workspace=False)
    sums = agent_use.of_the_day_and_month(found, now)
    assert agent_use.ASSISTANT_LOG == assistant.USE_LOG
    assert errors == [] and len(found) == 2 and sums["day"]["runs"] == sums["month"]["runs"] == 1
    assert sums["day"]["input_tokens"] == 1000 and sums["day"]["estimated_cost_usd"] > 0
    unknown = agent_use.summed([agent_use.Use("implementer", "p", "2026-12-30T00:00:00Z", "m", None, None, None)])
    assert unknown["estimated_cost_usd"] is None and unknown["input_tokens"] is None and unknown["without_estimate"] == 1
    log.write_text("no json\n", encoding="utf-8")
    answer = RegistryAdapter().get("memory")
    assert conforms(answer) and "use.jsonl" in answer["data"]["parts"]["cost"]["reason"]


@pytest.mark.req("FR-203")
def test_the_registry_holds_exactly_what_factory_roles_answers_and_names_no_credential(two, monkeypatch):  # noqa: F811
    first, _ = two
    config = registry.registry_file().parent / "config.toml"
    config.write_text('[roles.reviewer]\nmodel = "gpt-5"\nprovider = "openai"\ncredential = "FACTORY_REVIEWER_KEY"\n', encoding="utf-8")
    monkeypatch.setenv("FACTORY_REVIEWER_KEY", "MARKER-OF-A-SECRET")
    monkeypatch.setenv("FACTORY_ASSISTANT_API_KEY", "MARKER-OF-A-SECRET")
    monkeypatch.delenv("FACTORY_ASSISTANT_MODEL", raising=False)
    listed = first.factory("roles", "--json").json["data"]["roles"]
    answer = RegistryAdapter().get("agent-registry")
    assert conforms(answer)
    agents = answer["data"]["agents"]
    assert [{name: agent[name] for name in role} for agent, role in zip(agents, listed, strict=True)] == listed
    text = json.dumps(answer)
    assert "MARKER-OF-A-SECRET" not in text and "FACTORY_REVIEWER_KEY" not in text
    by_key = {agent["key"]: agent for agent in agents}
    assert by_key["reviewer"]["model"] == {"name": "gpt-5", "source": "[roles.reviewer] of config.toml"}
    assert by_key["assistant"]["model"]["source"] == "default of the tool" and by_key["general-manager"]["tools"][-1] == "prepare"
    assert by_key["implementer"]["use"][0]["runs"] >= 1 and by_key["verifier"]["parts"]["model"]["state"] == "no_data"
    assert by_key["analyst"]["parts"]["use"]["state"] == "unavailable"             # the drafting agent reports none: not a zero


@pytest.mark.req("FR-203", "FR-161")
def test_a_change_of_an_agent_is_shown_as_file_entry_and_steps_and_the_page_can_prepare_none(two):  # noqa: F811
    data = RegistryAdapter().get("agent-registry")["data"]
    assert data["change"]["can_prepare"] is False and data["parts"]["change"]["state"] == "unavailable"
    catalog = Path(roles.__file__).read_text(encoding="utf-8")
    for agent in data["agents"]:
        assert agent["source"]["entry"] in catalog and f'"{agent["key"]}"' in agent["source"]["entry"]
        commands = [step["command"] for step in agent["steps"] if step["command"]]
        assert any("gh pr create --draft" in command for command in commands) and not any(" merge" in command for command in commands)
        assert agent["skills"] == [] and agent["parts"]["skills"]["state"] == "unavailable"
