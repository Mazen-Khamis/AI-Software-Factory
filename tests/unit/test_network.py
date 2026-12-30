"""Tests of the engineering network and of what its nodes hold (FR-202, FR-161), through the adapter of the server, against
temporary projects made by the command line. Nothing here calls GitHub or a model."""

import subprocess

import pytest

from factory.application import changed_files, network, network_node
from factory.center import export
from factory.center.adapters import LiveAdapter, MockAdapter
from factory.records import state_of as state_of_files
from helpers.cli_project import REPO, CliProject
from helpers.task_project import OTHER_TASK, TASK, TEST_FILE, TEST_FRAME
from test_command_center_server import conforms, fixture
from test_plan_center import graded_plan
from test_plan_run import PLAN
from test_read_only_boundary import forbid_writing, state_of

NAME = "trusscalc"


@pytest.fixture
def planned(tmp_path, monkeypatch, capsys):
    """A plan of two tasks: the first failed once, passed on its second attempt, was reviewed, approved with grade 1 and merged."""
    return graded_plan(tmp_path, monkeypatch, capsys)


def network_of(made):
    answer = LiveAdapter(made.project.repo).get("network", project=NAME)
    assert answer["outcome"] in ("done", "nothing_to_do") and conforms(answer), answer
    return answer["data"]


def nodes_of(data, kind):
    return [node for node in data["nodes"] if node["kind"] == kind]


def links(data, *kinds):
    return {(edge["from"], edge["to"]) for edge in data["edges"] if edge["kind"] in kinds}


def node_of(made, identifier):
    answer = LiveAdapter(made.project.repo).get("network-node", project=NAME, node=identifier)
    assert answer["outcome"] == "done" and conforms(answer), answer
    return answer["data"]


@pytest.mark.req("FR-202")
def test_the_network_shows_the_same_links_as_the_traceability_and_names_the_source_of_each(planned):
    data = network_of(planned)
    kinds = [node["kind"] for node in data["nodes"]]
    assert kinds == sorted(kinds, key=network.KINDS.index) and set(kinds) == set(network.KINDS)      # from top to bottom, every kind
    names = {node["id"] for node in data["nodes"]}
    for edge in data["edges"]:
        assert {edge["from"], edge["to"]} <= names and edge["source"]["ref"] and edge["certainty"] == "recorded", edge
        assert network.KINDS.index(edge["from"].split(".")[0]) <= network.KINDS.index(edge["to"].split(".")[0]), edge

    expected = set()
    for requirement, tasks in (("REQ-0001", [TASK]), ("REQ-0002", [OTHER_TASK])):
        chain = planned.factory("chain", requirement, "--json").json["data"]
        assert [task["id"] for task in chain["tasks"]] == tasks
        for task in chain["tasks"]:
            expected.add((f"requirement.{requirement}", f"task.{task['id']}"))
            for run in task["runs"]:
                expected |= {(f"task.{task['id']}", f"run.{run['run']}"), (f"change.{run['implementation_commit']}", f"run.{run['run']}"),
                             (f"change.{run['implementation_commit']}", f"merge.{run['merge_commit']}")}
                expected |= {(f"run.{run['run']}", f"evidence.{one['id']}") for one in run["evidence"]}
                expected |= {(f"evidence.{one['evidence']}", f"decision.{one['id']}") for one in run["approvals"]}
    assert links(data, "asks_for", "worked_on_by", "made_by", "merged_by", "verified_by", "covered_by") == expected
    first, second = [node["ref"] for node in nodes_of(data, "run") if TASK in node["tasks"]]
    assert (f"run.{first}", f"run.{second}") in links(data, "followed_by") and [node["earlier"] for node in nodes_of(data, "run")] == [True, False, False]
    assert links(data, "started") == {(f"plan.{PLAN}", node["id"]) for node in nodes_of(data, "run")}


@pytest.mark.req("FR-202", "FR-181")
def test_focus_shows_a_node_and_its_neighbours_and_impact_follows_the_edges_downward(planned):
    data = network_of(planned)
    of = {node["id"]: node for node in data["nodes"]}
    for name, node in of.items():
        beside = {edge["to"] for edge in data["edges"] if edge["from"] == name} | {edge["from"] for edge in data["edges"] if edge["to"] == name}
        assert set(node["focus"]) == {name} | beside
    below = of["requirement.REQ-0001"]["impact"]
    assert {f"task.{TASK}", f"plan.{PLAN}"} <= set(below)
    assert not [name for name in below if TASK not in of[name]["tasks"]]                        # not the other task of the same plan
    assert {node["id"] for node in nodes_of(data, "run")} <= set(of[f"plan.{PLAN}"]["impact"])   # a changed plan touches every run
    assert all(of[name]["impact"] == [name] for name in of if name.startswith("merge."))


@pytest.mark.req("FR-202")
def test_the_inspector_shows_the_text_the_files_the_results_and_the_findings_from_the_records(planned):
    data = network_of(planned)
    for node in data["nodes"]:
        assert node_of(planned, node["id"])["node"] == node                                      # every node opens
    requirement = node_of(planned, "requirement.REQ-0001")["content"]
    assert requirement["statement"].startswith("The calculator") and requirement["acceptance_criteria"] and requirement["approval"]["signed_by"] == "human"
    task = node_of(planned, f"task.{OTHER_TASK}")["content"]
    assert task["plan"]["id"] == PLAN and task["plan"]["after"] == [TASK] and task["allowed_paths"] == ["src/report/"]
    run = node_of(planned, nodes_of(data, "run")[1]["id"])["content"]
    assert (run["attempt"], run["outcome"], len(run["evidence"])) == (2, "completed", 1)
    evidence = node_of(planned, nodes_of(data, "evidence")[0]["id"])["content"]
    assert (evidence["result"], evidence["tests"]["failed"], evidence["run"]) == ("failed", 1, nodes_of(data, "run")[0]["ref"]) and evidence["failed_tests"]
    record = next(record for record in planned.records("review"))
    review = node_of(planned, f"review.{record.id}")["content"]
    assert (review["findings"], review["verdict"], review["evidence"]) == (record.data["findings"], "ok", record.data["evidence"])
    test = node_of(planned, network.node_id("test", TEST_FILE))["content"]
    assert "def test_" in test["text"] and [one["result"] for one in test["results"]] == ["passed", "failed"]


@pytest.mark.req("FR-202")
def test_a_change_names_its_files_and_the_address_of_its_diff_and_a_file_its_changes(planned):
    planned.project.git("remote", "set-url", "origin", f"https://github.com/{REPO}.git")
    data = network_of(planned)
    change = nodes_of(data, "change")[1]
    found = node_of(planned, change["id"])
    held = found["content"]
    assert held["diff_url"] == f"https://github.com/{REPO}/compare/{held['base_commit']}...{change['ref']}"
    assert {network.node_id("file", one["path"]) for one in held["files"]} == {below for above, below in links(data, "changes") if above == change["id"]}
    assert held["files"][0]["status"] == "added" and held["files"][0]["added"] > 0 and held["commits"][0]["commit"] == change["ref"]
    assert found["parts"]["diff"]["state"] == "available" and found["parts"]["diff_text"]["state"] == "unavailable"
    file = node_of(planned, network.node_id("file", held["files"][0]["path"]))["content"]
    assert change["ref"] in [one["commit"] for one in file["changes"]] and file["on_default_branch"]


@pytest.mark.req("FR-161", "FR-202")
def test_an_empty_project_has_no_data_and_what_cannot_be_read_is_unavailable_with_its_reason(tmp_path, monkeypatch, capsys):
    made = CliProject(tmp_path, monkeypatch, capsys)
    data = network_of(made)
    assert data["parts"]["requirement"] == {"state": "available", "reason": None}
    assert data["parts"]["run"] == {"state": "no_data", "reason": "no run was started yet"}
    assert {data["parts"][name]["state"] for name in ("architecture", "release")} == {"unavailable"}
    made.to_evidence()
    monkeypatch.setattr(changed_files, "files_of_changes", lambda repo, changes: {})             # a clone without the commits
    made.project.commit("main", {f"tasks/{OTHER_TASK}.yaml": b"no: task\n"})
    data = network_of(made)
    assert data["parts"]["file"] == {"state": "unavailable", "reason": "this clone does not hold the commits of 1 of 1 changes"}
    assert data["parts"]["task"]["state"] == "available" and data["parts"]["task"]["reason"].startswith("not complete: ") and OTHER_TASK in data["parts"]["task"]["reason"] and nodes_of(data, "task")


@pytest.mark.req("FR-202")
def test_a_file_of_a_change_that_uses_another_is_linked_as_the_tool_says_and_marked_derived(tmp_path):
    nodes = [{"id": name, "file": f"{name}.py", "label": name, "kind": "code"} for name in ("table", "forces", "other")]
    graph = {"available": True, "nodes": nodes, "links": [
        {"source": "table", "target": "forces", "relation": "calls", "provenance": "INFERRED"},
        {"source": "table", "target": "forces", "relation": "imports", "provenance": "EXTRACTED"},
        {"source": "other", "target": "forces", "relation": "calls", "provenance": "EXTRACTED"}]}
    (edge,) = network._code_links({"table.py": "file.a", "forces.py": "file.b"}, graph, tmp_path)
    assert (edge["from"], edge["to"], edge["certainty"], edge["provenance"]) == ("file.b", "file.a", "derived", "EXTRACTED")


@pytest.mark.req("FR-202")
def test_the_names_of_the_files_are_read_with_the_same_two_processes_for_any_number_of_changes(tmp_path, monkeypatch, capsys):
    project = CliProject(tmp_path, monkeypatch, capsys).project
    base = project.main
    heads = [project.commit("main", {f"src/a file {number} ä.py": b"x\n"}, parents=[base], move=False) for number in range(5)]
    started, run = [], subprocess.run
    monkeypatch.setattr(changed_files.subprocess, "run", lambda *args, **more: started.append(args) or run(*args, **more))
    found = changed_files.files_of_changes(project.repo, [*((base, head) for head in heads), (base, base), (base, "0" * 40)])
    assert found == {**{(base, head): [f"src/a file {number} ä.py"] for number, head in enumerate(heads)}, (base, base): []}
    assert len(started) == 2
    path = "requirements/REQ-0001.yaml"
    assert changed_files.states_in(project.repo, base, "requirements/")[path] == state_of_files(project.repo, base, [path])


@pytest.mark.req("FR-202")
def test_what_is_too_long_is_cut_and_counted(planned, monkeypatch):
    monkeypatch.setattr(network, "RUNS_AT_MOST", 1)
    monkeypatch.setattr(network, "FILES_AT_MOST", 0)
    data = network.network(planned.project.repo, planned.project.read(), None)
    assert data["cut"] == {"run": 2, "file": 1} and len(nodes_of(data, "run")) == 1 and nodes_of(data, "file") == []
    monkeypatch.setattr(network_node, "TEXT_AT_MOST", 10)
    found = node_of(planned, "requirement.REQ-0001")
    assert len(found["content"]["statement"]) == 10 and found["cut"]["statement"] > 0


@pytest.mark.req("FR-202", "IR-025")
def test_reading_the_network_and_its_nodes_writes_nothing_and_an_unknown_node_is_not_found(planned, monkeypatch):
    before, reached = state_of(planned.project), forbid_writing(monkeypatch)
    for node in network_of(planned)["nodes"]:
        node_of(planned, node["id"])
    assert reached == [] and state_of(planned.project) == before
    answer = LiveAdapter(planned.project.repo).get("network-node", project=NAME, node="task.TASK-0099")
    assert (answer["outcome"], answer["error"]["code"]) == ("usage", "not_found")


@pytest.mark.req("FR-202")
def test_the_mock_answers_every_node_of_its_network_with_the_modes_the_core_derives():
    data, mock = fixture("network.normal")["data"], MockAdapter()
    for node in data["nodes"]:
        assert mock.get("network-node", project=NAME, node=node["id"])["data"]["content"]["kind"] == node["kind"]
    again = [{**node} for node in data["nodes"]]
    network._add_modes(again, data["edges"])
    assert again == data["nodes"]


@pytest.mark.req("FR-166", "FR-202")
def test_the_public_export_holds_the_network_of_an_open_project_only_and_nothing_planned(planned):
    exported = export.answers(planned.project.repo, planned.project.read(), [])
    shown = exported[f"projects/{NAME}/network"]
    assert conforms(shown) and len(shown["data"]["nodes"]) == len(network_of(planned)["nodes"])
    assert not {"architecture", "release"} & set(shown["data"]["parts"]) and not [path for path in exported if "/network/" in path]
    planned.project.commit("main", {".factory/frame.yaml": TEST_FRAME.replace(b"confidentiality: open", b"confidentiality: restricted")})
    with pytest.raises(export.ExportRefused, match="restricted"):
        export.answers(planned.project.repo, planned.project.read(), [])
