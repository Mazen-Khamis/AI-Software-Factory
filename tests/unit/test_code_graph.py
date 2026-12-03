"""Tests of the graph of the code (FR-165, proposed with RC-006).

The fixture `tests/fixtures/graphify/graph.json` is a cut of a real file:
Graphify 0.9.125 with `--code-only` on the source of the factory, reduced to
the nodes of two modules and the links between them. No test runs Graphify.
"""

import json
import shutil
from pathlib import Path

import jsonschema
import pytest

from factory import code_graph
from factory.center.adapters import LiveAdapter
from helpers.cli_project import CliProject

pytestmark = pytest.mark.req("FR-165")

ROOT = Path(__file__).resolve().parents[2]
SAMPLE = ROOT / "tests" / "fixtures" / "graphify" / "graph.json"
CONTRACT = ROOT / "docs" / "03-architecture" / "spec" / "command-center" / "schemas"


def project_with(tmp_path, change=None) -> Path:
    """A folder with the sample as its graph file, changed by `change` first."""
    made = json.loads(SAMPLE.read_text(encoding="utf-8"))
    if change:
        change(made)
    (tmp_path / "graphify-out").mkdir()
    (tmp_path / "graphify-out" / "graph.json").write_text(json.dumps(made), encoding="utf-8")
    return tmp_path


def test_a_file_of_graphify_is_read_into_the_form_of_the_contract(tmp_path):
    folder = project_with(tmp_path)
    (folder / "graphify-out" / "commit").write_text("a1" * 20 + "\n", encoding="ascii")
    graph = code_graph.read(folder)
    assert graph["available"] and not graph["truncated"] and len(graph["nodes"]) == 25 and len(graph["links"]) == 36
    assert graph["origin"] | {"generated_at": ""} == {"tool": "graphify", "version": "0.9.125", "options": ["--code-only"],
                                                      "model_calls": False, "commit": "a1" * 20, "generated_at": ""}
    assert {"id": "factory_cli_errors", "label": "errors.py", "kind": "code", "file": "factory/cli/errors.py"}.items() \
        <= next(node for node in graph["nodes"] if node["id"] == "factory_cli_errors").items()
    assert {link["provenance"] for link in graph["links"]} == {"EXTRACTED"} and {node["kind"] for node in graph["nodes"]} == {"code", "rationale"}
    schema = json.loads((CONTRACT / "graph.schema.json").read_text(encoding="utf-8"))
    whole = {"project": {"id": "p", "repository": None, "confidentiality": "open"}, **graph}
    assert [error.message for error in jsonschema.Draft202012Validator(schema).iter_errors(whole)] == []


def test_without_a_file_the_graph_is_not_available_and_without_a_recorded_commit_none_is_named(tmp_path):
    assert code_graph.read(tmp_path) == {"available": False, "origin": None, "nodes": [], "links": [], "truncated": False}
    assert "commit" not in code_graph.read(project_with(tmp_path))["origin"]


def other_version(made):
    made["graph"]["schema_version"] = 2


def a_link_from_a_model(made):
    made["links"][0]["_origin"] = "semantic"


def a_node_from_a_model(made):
    made["nodes"][0]["_origin"] = "llm"


def a_link_without_origin(made):
    del made["links"][3]["_origin"]


@pytest.mark.parametrize("change, words", [(other_version, "schema version 2"), (a_link_from_a_model, "1 parts that do not come"),
                                           (a_node_from_a_model, "1 parts that do not come"),
                                           (a_link_without_origin, "1 parts that do not come"),
                                           (lambda made: made.pop("nodes"), "is not a graph file")])
def test_a_file_of_another_form_or_with_a_part_not_from_the_code_parser_is_refused(tmp_path, change, words):
    with pytest.raises(code_graph.GraphRefused, match=words):
        code_graph.read(project_with(tmp_path, change))


def test_an_answer_carries_a_limited_number_of_nodes_and_says_when_it_was_cut(tmp_path, monkeypatch):
    monkeypatch.setattr(code_graph, "MOST_NODES", 5)
    graph = code_graph.read(project_with(tmp_path))
    kept = {node["id"] for node in graph["nodes"]}
    assert graph["truncated"] and len(kept) == 5 and all(link["source"] in kept and link["target"] in kept for link in graph["links"])


def test_the_reader_runs_no_tool_and_the_factory_does_not_depend_on_graphify():
    source = (ROOT / "src" / "factory" / "code_graph.py").read_text(encoding="utf-8")
    assert "subprocess" not in source and "import graphify" not in source
    assert "graphify" not in (ROOT / "pyproject.toml").read_text(encoding="utf-8")


def test_factory_graph_and_the_server_deliver_the_graph_and_refuse_a_file_made_with_a_model(tmp_path, monkeypatch, capsys):
    made = CliProject(tmp_path, monkeypatch, capsys)
    empty = made.factory("graph", "--json")
    assert empty.code == 0 and empty.json["outcome"] == "nothing_to_do" and "--code-only" in empty.json["next"]["action"]
    adapter = LiveAdapter(made.project.repo)
    name = adapter.get("overview")["data"]["projects"][0]["project"]["id"]
    assert adapter.get("graph", project=name)["data"]["available"] is False
    (made.project.repo / "graphify-out").mkdir()
    shutil.copy(SAMPLE, made.project.repo / "graphify-out" / "graph.json")
    answer = made.factory("graph", "--json")
    assert answer.code == 0 and len(answer.json["data"]["nodes"]) == 25 and "25 nodes, 36 links" in made.factory("graph").out
    served = adapter.get("graph", project=name)                     # the written file is a change the server notices
    assert served["outcome"] == "done" and served["data"]["project"]["id"] == name and len(served["data"]["links"]) == 36
    schema = json.loads((CONTRACT / "graph.schema.json").read_text(encoding="utf-8"))
    assert [error.message for error in jsonschema.Draft202012Validator(schema).iter_errors(served["data"])] == []
    changed = json.loads(SAMPLE.read_text(encoding="utf-8"))
    changed["links"][0]["_origin"] = "semantic"
    (made.project.repo / "graphify-out" / "graph.json").write_text(json.dumps(changed), encoding="utf-8")
    refused = made.factory("graph", "--json")
    assert refused.code == 1 and refused.json["error"]["code"] == "graph_refused" and refused.json["data"] == {}
