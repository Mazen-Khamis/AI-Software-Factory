"""Tests of command center v0, `factory serve` (proposal: RC-003 Draft 5; contract factory/command-center/0).

No approved requirement names the command center in stage A.1 yet, so these
are support tests. Nothing here starts a model, calls GitHub or uses a key:
the live adapter is given a function in place of the command line.
"""

import copy
import http.client
import json
import threading
from pathlib import Path

import jsonschema
import pytest

from factory.center import resources
from factory.center.adapters import LOCAL, LiveAdapter, MockAdapter
from factory.center.server import HOST, ROUTES, STATIC, make_server
from factory.cli import app
from helpers.cli_project import CliProject

pytestmark = pytest.mark.support

ROOT = Path(__file__).resolve().parents[2]
CONTRACT = ROOT / "docs" / "03-architecture" / "spec" / "command-center"
PATHS = {"overview": "/v0/overview", "inbox": "/v0/inbox", "project": "/v0/projects/trusscalc",
         "chain": "/v0/projects/trusscalc/chains/REQ-0001"}
WRITE_METHODS = ("POST", "PUT", "PATCH", "DELETE")
INBOX_ITEM = ("kind", "task", "run", "record", "reason", "command")        # what `factory inbox --json` gives per item
NO_PROJECT = {"folder": "C:\\work\\trusscalc", "source": "configuration file"}


def fixture(name: str) -> dict:
    return json.loads((CONTRACT / "fixtures" / f"{name}.json").read_text(encoding="utf-8"))


def schema(name: str, with_required: bool = True) -> dict:
    """A schema of the contract; without `required` it checks only the fields that are there."""
    loaded = json.loads((CONTRACT / "schemas" / f"{name}.schema.json").read_text(encoding="utf-8"))

    def strip(node):
        if isinstance(node, dict):
            return {key: strip(value) for key, value in node.items() if not (key == "required" and isinstance(value, list))}
        return [strip(item) for item in node] if isinstance(node, list) else node

    return loaded if with_required else strip(loaded)


def errors(checked: dict, value) -> list[str]:
    return [error.message for error in jsonschema.Draft202012Validator(checked).iter_errors(value)]


def is_part_of(part, whole) -> bool:
    """Whether every field of `part` is in `whole` with the same value."""
    if isinstance(part, dict):
        return isinstance(whole, dict) and all(key in whole and is_part_of(value, whole[key]) for key, value in part.items())
    if isinstance(part, list):
        return isinstance(whole, list) and len(part) == len(whole) and all(map(is_part_of, part, whole))
    return part == whole


def command_data(resource: str, expected: dict) -> dict:
    """What the command line would have answered for the data of a fixture: only the fields its own schema names."""
    if resource == "chain":
        answer = {key: copy.deepcopy(expected[key]) for key in ("requirement", "commit", "tasks")}
        project = expected["project"]
    else:
        waiting = fixture("inbox.warning")["data"]
        answer = {"items": [{key: item[key] for key in INBOX_ITEM} for item in waiting["items"]], "count": waiting["count"]}
        project = expected["projects"][0]["project"] if resource == "overview" else expected.get("project", NO_PROJECT)
    return {"project": {"folder": project["folder"], "source": project["source"]}, **answer}


@pytest.fixture
def served():
    """A mock server on a free port of 127.0.0.1, and a function that sends one request to it."""
    server = make_server(MockAdapter(), port=0)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    port = server.server_address[1]

    def request(method: str, path: str, host: str | None = None):
        connection = http.client.HTTPConnection(HOST, port, timeout=10)
        connection.request(method, path, headers={"Host": host or f"{HOST}:{port}"})
        response = connection.getresponse()
        body = response.read()
        connection.close()
        return response.status, response.getheader("Content-Type"), body

    yield request
    server.shutdown()
    server.server_close()
    thread.join(timeout=10)


# ---------------------------------------------------------------- projections

@pytest.mark.parametrize("resource, case", [("overview", "partial"), ("project", "warning"), ("inbox", "warning"),
                                             ("chain", "normal"), ("chain", "warning"), ("chain", "empty")])
def test_projection_delivers_fields_of_the_fixture_unchanged_and_nothing_the_contract_does_not_name(resource, case):
    expected = fixture(f"{resource}.{case}")["data"]
    made = resources.PROJECTIONS[resource](command_data(resource, expected))
    assert is_part_of(made, expected), made
    assert errors(schema(resource, with_required=False), made) == []


def test_projection_computes_no_status_a_field_the_core_does_not_deliver_is_left_out():
    overview = resources.overview(command_data("overview", fixture("overview.partial")["data"]))
    project = resources.project(command_data("project", fixture("project.warning")["data"]))
    chain = resources.chain(command_data("chain", fixture("chain.normal")["data"]))
    assert set(overview) == {"projects", "totals"} and set(overview["projects"][0]) == {"project", "waiting"}
    assert set(project) == {"project"} and "graph" not in chain
    assert "light" not in json.dumps([overview, project, chain])


def test_envelope_keeps_outcome_next_and_error_of_the_command_and_carries_no_data_after_a_refusal():
    refused = {"outcome": "environment", "data": {"project": {"folder": "x", "source": "--project"}},
               "next": {"command": "factory doctor"}, "error": {"code": "project_not_set_up", "text": "no branch factory-records"}}
    made = resources.envelope("inbox", refused, "2026-12-03T09:30:00Z")
    assert made["data"] == {} and made["outcome"] == "environment"
    assert made["next"] == refused["next"] and made["error"] == refused["error"]
    assert errors(schema("envelope", with_required=False), made) == []


# ------------------------------------------------------------------- adapters

def test_live_adapter_asks_only_the_two_reading_commands_that_call_neither_github_nor_a_key():
    asked = []

    def run(project, *words):
        asked.append(words)
        expected = fixture("chain.normal")["data"] if words[0] == "chain" else fixture("project.warning")["data"]
        return {"outcome": "done", "data": command_data("chain" if words[0] == "chain" else "project", expected),
                "next": None, "error": None}

    adapter = LiveAdapter(Path("project"), run)
    for resource in ("overview", "project", "inbox"):
        assert adapter.get(resource, project=None if resource != "project" else LOCAL)["outcome"] == "done"
    answer = adapter.get("chain", project=LOCAL, requirement="REQ-0001")
    assert asked == [("inbox",), ("inbox",), ("inbox",), ("chain", "REQ-0001")]
    assert answer["derived"]["source"] == "live" and answer["data"]["requirement"]["id"] == "REQ-0001"


def test_live_adapter_refuses_a_project_it_was_not_started_for_without_asking_the_core():
    adapter = LiveAdapter(Path("project"), run=lambda *words: pytest.fail("the core was asked"))
    answer = adapter.get("project", project="other")
    assert answer["outcome"] == "usage" and answer["error"]["code"] == "project_unknown" and answer["data"] == {}


def test_live_adapter_reads_a_project_through_the_command_line_without_github_without_a_key_and_writes_nothing(
        tmp_path, monkeypatch, capsys):
    made = CliProject(tmp_path, monkeypatch, capsys)
    made.to_evidence()
    monkeypatch.setenv("FACTORY_GH", str(tmp_path / "no-gh"))             # a call of GitHub would fail
    monkeypatch.delenv("FACTORY_HUMAN_KEY")
    monkeypatch.delenv("FACTORY_RECORDING_KEY")
    records_before = made.project.git("rev-parse", "refs/heads/factory-records")
    adapter = LiveAdapter(made.project.repo)
    inbox = adapter.get("inbox")
    chain = adapter.get("chain", project=LOCAL, requirement="REQ-0001")
    unknown = adapter.get("chain", project=LOCAL, requirement="REQ-0999")
    assert inbox["outcome"] == "done" and "approve_change" in [item["kind"] for item in inbox["data"]["items"]], inbox
    assert chain["outcome"] == "done" and chain["data"]["tasks"][0]["runs"][0]["evidence"][0]["result"] == "passed", chain
    assert errors(schema("inbox", with_required=False), inbox["data"]) == []
    assert errors(schema("chain", with_required=False), chain["data"]) == []
    assert unknown["outcome"] == "usage" and unknown["data"] == {} and unknown["error"]["code"] == "unknown_requirement"
    assert made.project.git("rev-parse", "refs/heads/factory-records") == records_before


# --------------------------------------------------------------------- server

def test_server_binds_to_127_0_0_1_only_and_serve_has_no_option_for_another_address(capsys):
    server = make_server(MockAdapter(), port=0)
    try:
        assert HOST == "127.0.0.1" and server.server_address[0] == "127.0.0.1"
    finally:
        server.server_close()
    with pytest.raises(SystemExit) as stopped:
        app.main(["serve", "--help"])
    shown = capsys.readouterr().out
    assert stopped.value.code == 0 and "--mock" in shown and "--host" not in shown and "--bind" not in shown


def test_server_answers_another_host_name_with_403(served):
    status, _, _ = served("GET", "/v0/inbox", host="example.org")
    assert status == 403


def test_no_route_accepts_a_write_method(served):
    for path in [*PATHS.values(), "/", "/app.js", "/v0/unknown"]:
        for method in WRITE_METHODS:
            status, _, _ = served(method, path)
            assert status in (405, 501), (method, path, status)
    assert len(PATHS) == len(ROUTES)                                  # every route was asked


@pytest.mark.parametrize("resource", sorted(PATHS))
def test_mock_mode_serves_the_fixture_of_each_resource_and_it_conforms_to_the_contract(served, resource):
    status, content_type, body = served("GET", PATHS[resource])
    answer = json.loads(body)
    assert status == 200 and content_type.startswith("application/json")
    assert answer["resource"] == resource and answer["derived"]["source"] == "mock"
    assert errors(schema("envelope"), answer) == [] and errors(schema(resource), answer["data"]) == []


def test_mock_mode_serves_the_other_cases_and_refuses_a_case_that_is_no_fixture(served):
    status, _, body = served("GET", "/v0/inbox?case=error")
    assert status == 502 and json.loads(body) == fixture("inbox.error")
    assert json.loads(served("GET", "/v0/projects/beamcheck")[2]) == fixture("project.empty")
    for case in ("nosuch", "..%2F..%2Fopenapi"):
        status, _, body = served("GET", f"/v0/inbox?case={case}")
        assert status == 400 and json.loads(body)["error"]["code"] == "fixture_unknown"


def test_server_serves_the_frontend_and_nothing_outside_its_folder(served):
    status, content_type, body = served("GET", "/")
    assert status == 200 and content_type.startswith("text/html") and b"Factory command center" in body
    assert served("GET", "/screens/chain.js")[0] == 200
    for path in ("/../adapters.py", "/server.py", "/%2e%2e/adapters.py", "/v0/projects/trusscalc/chains/REQ-1"):
        assert served("GET", path)[0] == 404, path


def test_frontend_loads_nothing_from_another_origin_and_sends_no_writing_request():
    for path in STATIC.rglob("*.*"):
        text = path.read_text(encoding="utf-8")
        assert "http://" not in text and "https://" not in text and "//cdn" not in text, path
        assert "method:" not in text and "POST" not in text and "<form" not in text, path
