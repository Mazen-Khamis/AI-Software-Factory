"""Tests of command center v0, `factory serve` (IR-025 and FR-164, proposed with RC-003 Draft 5).

Nothing here starts a model, calls GitHub or uses a key. The projections are
checked against the fixtures of the contract; the live adapter is checked
against a project made by the test helpers, through the real command line.
"""

import http.client
import json
import socket
import threading
from pathlib import Path

import jsonschema
import pytest

from factory.center import resources
from factory.center.adapters import LiveAdapter, MockAdapter
from factory.center.server import HOST, ROUTES, STATIC, make_server
from factory.cli import app
from helpers.cli_project import CliProject

ROOT = Path(__file__).resolve().parents[2]
CONTRACT = ROOT / "docs" / "03-architecture" / "spec" / "command-center"
PATHS = {"overview": "/v0/overview", "inbox": "/v0/inbox", "project": "/v0/projects/trusscalc",
         "chain": "/v0/projects/trusscalc/chains/REQ-0001", "graph": "/v0/projects/trusscalc/graph",
         "workflow": "/v0/projects/trusscalc/workflow", "session": "/v0/session"}
WRITE_METHODS = ("POST", "PUT", "PATCH", "DELETE")
INBOX_ITEM = ("kind", "task", "run", "record", "reason", "command")        # what the core gives per waiting item
STATUS_OF = {colour: status for status, colour in resources.COLOUR_OF.items()}


def fixture(name: str) -> dict:
    return json.loads((CONTRACT / "fixtures" / f"{name}.json").read_text(encoding="utf-8"))


def schema(name: str) -> dict:
    return json.loads((CONTRACT / "schemas" / f"{name}.schema.json").read_text(encoding="utf-8"))


def errors(checked: dict, value) -> list[str]:
    return [error.message for error in jsonschema.Draft202012Validator(checked).iter_errors(value)]


def conforms(answer: dict) -> bool:
    """Whether an answer conforms to the envelope and to the schema of its resource, with nothing stripped."""
    return errors(schema("envelope"), answer) == [] and errors(schema(answer["resource"]), answer["data"]) == []


def is_part_of(part, whole) -> bool:
    """Whether every field of `part` is in `whole` with the same value."""
    if isinstance(part, dict):
        return isinstance(whole, dict) and all(key in whole and is_part_of(value, whole[key]) for key, value in part.items())
    if isinstance(part, list):
        return isinstance(whole, list) and len(part) == len(whole) and all(map(is_part_of, part, whole))
    return part == whole


def overview_data() -> dict:
    """What `factory overview --json` would have answered for the project of the fixtures `project.warning` and `overview.partial`."""
    project, entry = fixture("project.warning")["data"], fixture("overview.partial")["data"]["projects"][0]
    partial, activity = fixture("overview.warning")["data"]["projects"][0], fixture("overview.warning")["data"]["activity"]
    light = project["light"]
    return {"project": {"folder": project["project"]["folder"], "source": project["project"]["source"]},
            "frame": {key: project["frame"][key] for key in ("project", "confidentiality", "agent")},
            "repository": project["project"]["repository"], "commit": "f" * 40,
            "light": {"status": STATUS_OF[light["colour"]], "rule": light["rule"], "text": light["text"], "records": light["records"]},
            "requirements": project["requirements"], "unreadable": [],
            "runs": [run for task in fixture("chain.normal")["data"]["tasks"] for run in task["runs"]],
            "run_counts": entry["runs"], "last_activity": entry["last_activity"],
            "waiting": [{key: item[key] for key in INBOX_ITEM} for item in fixture("inbox.warning")["data"]["items"]],
            "exceptions": [{"rule": light["rule"], "status": STATUS_OF[light["colour"]], "text": light["text"],
                            "record": light["records"][0], "command": "factory approve change RUN-20261202T140733Z-a81c27"}],
            "needs_github": ["the pull request"],
            "summary": partial["summary"], "latest_completed": partial["latest_completed"],
            "activity": {"events": [{key: value for key, value in event.items() if key != "project"} for event in activity["events"]],
                         "total": activity["total"]}}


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

@pytest.mark.req("FR-164")
@pytest.mark.parametrize("resource, expected", [
    ("overview", {"projects": [fixture("overview.partial")["data"]["projects"][0] | {
        "light": fixture("project.warning")["data"]["light"], "summary": fixture("overview.warning")["data"]["projects"][0]["summary"],
        "latest_completed": fixture("overview.warning")["data"]["projects"][0]["latest_completed"]}],
                  "activity": fixture("overview.warning")["data"]["activity"],
                  "totals": {"projects": 1, "waiting": 1}, "exceptions": fixture("overview.warning")["data"]["exceptions"][1:]}),
    ("project", fixture("project.warning")["data"] | {"runs": None}),
    ("inbox", fixture("inbox.warning")["data"]),
])
def test_projection_delivers_the_fields_of_the_fixture_unchanged_and_conforms_to_the_contract(resource, expected):
    made = resources.PROJECTIONS[resource](overview_data())
    assert errors(schema(resource), made) == []
    if resource == "project":
        made = made | {"runs": None}                                  # the fixture writes its runs shorter than the core does
    assert is_part_of(made, expected), made


@pytest.mark.req("FR-164")
@pytest.mark.parametrize("case", ["normal", "warning", "empty"])
def test_projection_of_the_chain_is_what_the_command_answered_with_the_project_of_the_overview(case):
    expected = fixture(f"chain.{case}")["data"]
    answered = {key: expected[key] for key in ("requirement", "commit", "tasks")}
    made = resources.chain(overview_data(), answered)
    assert is_part_of(made, expected) and errors(schema("chain"), made) == [] and "graph" not in made


@pytest.mark.req("FR-164")
def test_projection_judges_nothing_the_light_and_the_counts_are_those_of_the_core():
    data = overview_data()
    data["light"] = {"status": "unknown", "rule": "states_unreadable", "text": "REQ-0002 cannot be read", "records": []}
    data["run_counts"] = {"total": 7, "open": 3, "merged": 2}
    entry = resources.overview(data)["projects"][0]
    assert entry["light"] == {"colour": "grey", "rule": "states_unreadable", "text": "REQ-0002 cannot be read", "records": []}
    assert entry["runs"] == data["run_counts"] and resources.project(data)["light"] == entry["light"]
    (row,) = resources.project(data)["runs"]
    run = data["runs"][0]
    assert row == {"task": run["task"], "run": run["run"], "outcome": "completed", "head": run["implementation_commit"],
                   "evidence": f"{run['evidence'][0]['id']} passed", "approval": run["approvals"][0]["id"],
                   "rejection": "-", "blocker": "-"}
    assert not {"pr", "state", "verify-trusted", "approval-gate"} & set(row)      # only GitHub knows them


@pytest.mark.support
def test_envelope_keeps_outcome_next_and_error_of_the_command_and_carries_no_data_after_a_refusal():
    refused = {"outcome": "environment", "data": {"project": {"folder": "x", "source": "--project"}},
               "next": {"command": "factory doctor"}, "error": {"code": "project_not_set_up", "text": "no branch factory-records"}}
    made = resources.envelope("inbox", refused)
    assert made["data"] == {} and made["outcome"] == "environment"
    assert made["next"] == refused["next"] and made["error"] == refused["error"]
    assert errors(schema("envelope"), made) == []


# ------------------------------------------------------------------- adapters

@pytest.mark.req("IR-025")
def test_live_adapter_asks_only_overview_and_chain_and_refuses_a_project_it_does_not_serve():
    asked = []

    def run(project, *words):
        asked.append(words)
        chained = fixture("chain.normal")["data"]
        data = {key: chained[key] for key in ("requirement", "commit", "tasks")} if words[0] == "chain" else overview_data()
        return {"outcome": "done", "data": data, "next": None, "error": None}

    adapter = LiveAdapter(Path("project"), run)
    answers = [adapter.get("overview"), adapter.get("inbox"), adapter.get("project", project="trusscalc"),
               adapter.get("chain", project="trusscalc", requirement="REQ-0001")]
    assert asked == [("overview",), ("overview",), ("overview",), ("overview",), ("chain", "REQ-0001")]
    assert all(conforms(answer) and answer["derived"]["source"] == "live" for answer in answers)
    assert answers[3]["derived"]["commits"] == [{"project": "trusscalc", "default": "f" * 40}]
    other = adapter.get("project", project="beamcheck")
    assert other["outcome"] == "usage" and other["error"]["code"] == "project_unknown" and other["data"] == {}


@pytest.mark.req("IR-025", "FR-164")
def test_live_adapter_reads_a_project_through_the_command_line_without_github_without_a_key_and_writes_nothing(
        tmp_path, monkeypatch, capsys):
    made = CliProject(tmp_path, monkeypatch, capsys)
    made.to_evidence()
    monkeypatch.setenv("FACTORY_GH", str(tmp_path / "no-gh"))             # a call of GitHub would fail
    monkeypatch.delenv("FACTORY_HUMAN_KEY")
    monkeypatch.delenv("FACTORY_RECORDING_KEY")
    records_before = made.project.git("rev-parse", "refs/heads/factory-records")
    adapter = LiveAdapter(made.project.repo)
    overview, inbox = adapter.get("overview"), adapter.get("inbox")
    name = overview["data"]["projects"][0]["project"]["id"]
    project = adapter.get("project", project=name)
    chain = adapter.get("chain", project=name, requirement="REQ-0001")
    unknown = adapter.get("chain", project=name, requirement="REQ-0999")
    for answer in (overview, inbox, project, chain):
        assert answer["outcome"] == "done" and conforms(answer), answer
    assert overview["data"]["projects"][0]["light"]["colour"] == "yellow"
    assert "approve_change" in [item["kind"] for item in inbox["data"]["items"]] and inbox["data"]["items"][0]["project"] == name
    assert project["data"]["requirements"][0]["tasks"][0]["status"] == "verified" and project["data"]["runs"][0]["evidence"].endswith("passed")
    assert chain["data"]["tasks"][0]["runs"][0]["evidence"][0]["result"] == "passed"
    assert unknown["outcome"] == "usage" and unknown["data"] == {} and unknown["error"]["code"] == "unknown_requirement"
    assert made.project.git("rev-parse", "refs/heads/factory-records") == records_before


@pytest.mark.req("IR-025")
def test_serve_is_a_subcommand_that_stops_with_exit_3_when_its_port_is_taken(tmp_path, monkeypatch, capsys):
    made = CliProject(tmp_path, monkeypatch, capsys)
    with socket.socket() as taken:
        taken.bind((HOST, 0))
        taken.listen()
        answer = made.factory("serve", "--mock", "--port", str(taken.getsockname()[1]), "--json")
    assert answer.code == 3 and answer.json["error"]["code"] == "port_not_usable", answer


# --------------------------------------------------------------------- server

@pytest.mark.req("IR-025")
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


@pytest.mark.req("IR-025")
def test_server_answers_another_host_name_with_403(served):
    status, _, _ = served("GET", "/v0/inbox", host="example.org")
    assert status == 403


@pytest.mark.req("IR-025")
def test_no_route_accepts_a_write_method(served):
    for path in [*PATHS.values(), "/v0/events", "/", "/app.js", "/v0/unknown"]:
        for method in WRITE_METHODS:
            status, _, _ = served(method, path)
            assert status in (405, 501), (method, path, status)
    assert len(PATHS) == len(ROUTES)                                  # every route was asked


class Moving(MockAdapter):
    """An adapter whose answers a test can declare changed."""
    derived_from = "at first"

    def state(self):
        return self.derived_from


def lines_of_the_stream(adapter, during):
    """Open the event stream of a server on this adapter, run `during`, and return the lines read until then and after."""
    server = make_server(adapter, port=0, events_interval=0.05)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    connection = http.client.HTTPConnection(HOST, server.server_address[1], timeout=10)
    try:
        connection.request("GET", "/v0/events")
        response = connection.getresponse()
        assert response.status == 200 and response.getheader("Content-Type").startswith("text/event-stream")
        before = [response.fp.readline().decode("utf-8").strip() for _ in range(12)]     # about six looks at the adapter
        during()
        after = [response.fp.readline().decode("utf-8").strip() for _ in range(8)]
    finally:
        connection.close()
        server.stopping.set()
        server.shutdown()
        server.server_close()
        thread.join(timeout=10)
    return before, after


@pytest.mark.req("IR-026")
def test_event_stream_sends_one_event_after_a_change_and_none_when_nothing_changed():
    adapter = Moving()

    def change():
        adapter.derived_from = "after a new record"

    before, after = lines_of_the_stream(adapter, change)
    assert before[0] == "retry: 50" and not [line for line in before if line.startswith(("data:", "id:"))]
    events = [json.loads(line.removeprefix("data: ")) for line in after if line.startswith("data:")]
    assert len(events) == 1 and "id: 1" in after
    (event,) = events
    assert errors(schema("event"), event) == [] and event["type"] == "stream.reset" and event["id"] == "1"
    assert event["data"]["refetch"] == ["/v0/overview", "/v0/inbox"] and "items" not in json.dumps(event)      # no state


@pytest.mark.req("IR-026")
def test_live_adapter_reports_a_moved_branch_as_a_change_of_what_it_is_derived_from(tmp_path, monkeypatch, capsys):
    made = CliProject(tmp_path, monkeypatch, capsys)
    adapter = LiveAdapter(made.project.repo)
    before = adapter.state()
    assert adapter.state() == before
    made.factory("approve", "task", "TASK-0001")
    assert adapter.state() != before and MockAdapter().state() == MockAdapter().state()


@pytest.mark.support
@pytest.mark.parametrize("resource", sorted(PATHS))
def test_mock_mode_serves_the_fixture_of_each_resource_and_it_conforms_to_the_contract(served, resource):
    status, content_type, body = served("GET", PATHS[resource])
    answer = json.loads(body)
    assert status == 200 and content_type.startswith("application/json")
    assert answer["resource"] == resource and answer["derived"]["source"] == "mock"
    assert conforms(answer)


@pytest.mark.support
def test_mock_mode_serves_the_other_cases_and_refuses_a_case_that_is_no_fixture(served):
    status, _, body = served("GET", "/v0/inbox?case=error")
    assert status == 502 and json.loads(body) == fixture("inbox.error")
    assert json.loads(served("GET", "/v0/projects/beamcheck")[2]) == fixture("project.empty")
    for case in ("nosuch", "..%2F..%2Fopenapi"):
        status, _, body = served("GET", f"/v0/inbox?case={case}")
        assert status == 400 and json.loads(body)["error"]["code"] == "fixture_unknown"


@pytest.mark.req("IR-025")
def test_server_serves_the_frontend_and_nothing_outside_its_folder(served):
    status, content_type, body = served("GET", "/")
    assert status == 200 and content_type.startswith("text/html") and b"Factory command center" in body
    assert served("GET", "/screens/chain.js")[0] == 200
    for path in ("/../adapters.py", "/server.py", "/%2e%2e/adapters.py", "/v0/projects/trusscalc/chains/REQ-1"):
        assert served("GET", path)[0] == 404, path


@pytest.mark.req("FR-164")
def test_frontend_loads_nothing_from_another_origin_and_sends_no_writing_request():
    for path in STATIC.rglob("*.*"):
        text = path.read_text(encoding="utf-8").replace('"http://www.w3.org/2000/svg"', "")     # a name, never fetched
        assert "http://" not in text and "https://" not in text and "//cdn" not in text, path
        assert "<form" not in text, path
        if path.name not in ("ask.js", "approve.js"):      # the question of the tab Ask (IR-027), a confirmed click (FR-174); proposed
            assert "method:" not in text and "POST" not in text, path
    assert (STATIC / "ask.js").read_text(encoding="utf-8").count("fetch(") == 1
    assert (STATIC / "approve.js").read_text(encoding="utf-8").count("fetch(") == 1
    assert 'new EventSource("/v0/events")' in (STATIC / "data.js").read_text(encoding="utf-8")      # reconnects by itself
