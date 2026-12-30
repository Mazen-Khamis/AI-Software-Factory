"""Tests of command center v0, `factory serve` (IR-025 and FR-164, proposed with RC-003 Draft 5).

Nothing here starts a model, calls GitHub or uses a key. The projections are
checked against the fixtures of the contract; the live adapter is checked
against a project made by the test helpers, through the real command line.
"""

import http.client
import json
import re
import socket
import threading
from pathlib import Path

import jsonschema
import pytest

from factory import shell
from factory.center import resources
from factory.center.adapters import LiveAdapter, MockAdapter, RegistryAdapter
from factory.center.server import DIST, HOST, REGISTRY_ROUTES, ROUTES, TOKENS, make_server
from factory.cli import app
from helpers.cli_project import CliProject
from test_action_routes import page_of

ROOT = Path(__file__).resolve().parents[2]
CONTRACT = ROOT / "docs" / "03-architecture" / "spec" / "command-center"
PATHS = {"overview": "/v0/overview", "inbox": "/v0/inbox", "project": "/v0/projects/trusscalc",
         "chain": "/v0/projects/trusscalc/chains/REQ-0001", "graph": "/v0/projects/trusscalc/graph",
         "workflow": "/v0/projects/trusscalc/workflow", "plans": "/v0/projects/trusscalc/plans", "lifecycle": "/v0/projects/trusscalc/lifecycle", "session": "/v0/session",
         "drafts": "/v0/projects/trusscalc/drafts", "draft": "/v0/projects/trusscalc/drafts/TASK-0003",
         "network": "/v0/projects/trusscalc/network", "network-node": "/v0/projects/trusscalc/network/requirement.REQ-0001"}
WRITE_METHODS = ("POST", "PUT", "PATCH", "DELETE")
INBOX_ITEM = ("kind", "task", "run", "record", "reason", "command", "plan")        # what the core gives per waiting item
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


def known_from_the_start() -> dict:
    """What the core knows of every run since issue #149, as the fixture `project.live` has it."""
    row = fixture("project.live")["data"]["runs"][5]
    return {key: row[key] for key in resources.KNOWN_FROM_THE_START}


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
            "runs": [{**run, **known_from_the_start()} for task in fixture("chain.normal")["data"]["tasks"] for run in task["runs"]],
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

    request.port = port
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
                   "rejection": "-", "blocker": "-", **known_from_the_start()}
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
    for path in [*PATHS.values(), "/v0/events", "/", "/tokens.css", "/next/", "/v0/unknown"]:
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


@pytest.mark.req("IR-025", "FR-164", "FR-167")
def test_server_serves_the_built_frontend_at_the_root_with_the_token_and_nothing_outside_its_files(served):
    page = (DIST / "index.html").read_text(encoding="utf-8")
    assert 'name="factory-token" content=""' in page                                 # the placeholder the server fills
    for path in ("/", "/index.html"):
        status, content_type, body = served("GET", path)
        assert status == 200 and content_type.startswith("text/html") and b'<div id="root">' in body
        assert re.search(rb'name="factory-token" content="[\w-]{40,}"', body), path
        assert f'<meta name="factory-shell" content="{shell.name()}">'.encode() in body, path       # the page names it (issue #154)
    status, content_type, body = served("GET", "/tokens.css")
    assert status == 200 and content_type.startswith("text/css") and body == TOKENS.read_bytes()
    assets = sorted([*(DIST / "assets").iterdir(), *(DIST / "fonts").iterdir()])
    assert {asset.suffix for asset in assets} == {".js", ".css", ".woff2", ".txt"}
    kinds = {".js": "text/javascript", ".css": "text/css", ".woff2": "font/woff2", ".txt": "text/plain"}
    for asset in assets:                                        # built before or after the move to /: both addresses answer
        for prefix in ("/", "/next/"):
            status, content_type, body = served("GET", f"{prefix}{asset.parent.name}/{asset.name}")
            assert status == 200 and body == asset.read_bytes() and content_type.split(";")[0] == kinds[asset.suffix], (prefix, asset.name)
    for path in ("/../adapters.py", "/server.py", "/%2e%2e/adapters.py", "/next/package.json", "/next/index.html",
                 "/screens/chain.js", "/app.js", "/v0/projects/trusscalc/chains/REQ-1"):
        assert served("GET", path)[0] == 404, path


@pytest.mark.req("IR-025", "FR-167")
def test_the_old_address_of_the_frontend_redirects_to_the_root(served):
    for path in ("/next", "/next/"):
        connection = http.client.HTTPConnection(HOST, served.port, timeout=10)
        connection.request("GET", path, headers={"Host": f"{HOST}:{served.port}"})
        response = connection.getresponse()
        response.read()
        connection.close()
        assert (response.status, response.getheader("Location")) == (302, "/"), path


# ------------------------------------------------- the registry of projects (IR-030, RC-012)

REGISTRY_PATHS = {"projects": "/v0/projects", "portfolio": "/v0/portfolio", "session": "/v0/projects/trusscalc/session",
                  "proposals": "/v0/proposals", "general manager": "/v0/manager", "operations manager": "/v0/projects/trusscalc/manager",
                  "memory": "/v0/memory", "project memory": "/v0/projects/trusscalc/memory", "agents": "/v0/agent-registry", "settings": "/v0/settings"}


def two_projects(tmp_path, monkeypatch, capsys):
    """trusscalc with a change that waits and an open session, beamcheck with a blocker; both registered, one state folder."""
    from unit.test_session import opened

    for name in ("a", "b"):
        (tmp_path / name).mkdir()
    first = CliProject(tmp_path / "a", monkeypatch, capsys)
    (run,) = opened(first)
    second = CliProject(tmp_path / "b", monkeypatch, capsys, verification="failed", identifier="beamcheck")
    second.to_evidence()
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "a" / "state"))
    for folder in (first.project.repo, second.project.repo):
        assert second.factory("projects", "add", str(folder)).code == 0
    return first, second, run


@pytest.mark.req("IR-030", "FR-141", "FR-163")
def test_registry_adapter_serves_every_registered_project_and_finds_one_by_its_identifier(tmp_path, monkeypatch, capsys):
    first, second, run = two_projects(tmp_path, monkeypatch, capsys)
    adapter = RegistryAdapter()
    overview, inbox, projects, portfolio = (adapter.get(name) for name in ("overview", "inbox", "projects", "portfolio"))
    for answer in (overview, inbox, projects, portfolio):
        assert answer["outcome"] == "done" and conforms(answer), (answer["resource"], errors(schema("envelope"), answer),
                                                                  errors(schema(answer["resource"]), answer["data"]))
    assert [entry["project"]["id"] for entry in overview["data"]["projects"]] == ["trusscalc", "beamcheck"]
    assert overview["data"]["totals"] == {"projects": 2, "waiting": 4} and len(overview["data"]["exceptions"]) == 4
    assert [found["project"] for found in overview["data"]["exceptions"]] == ["trusscalc"] * 2 + ["beamcheck"] * 2
    assert [commit["project"] for commit in overview["derived"]["commits"]] == ["trusscalc", "beamcheck"]
    events = overview["data"]["activity"]["events"]
    assert {event["project"] for event in events} == {"trusscalc", "beamcheck"} and events == sorted(events, key=lambda e: e["at"])
    assert [(item["project"], item["kind"]) for item in inbox["data"]["items"]] == [
        ("trusscalc", "approve_states"), ("trusscalc", "approve_change"), ("beamcheck", "approve_states"), ("beamcheck", "blocker")]
    assert [(row["project"]["id"], row["project"]["source"], row["readable"]) for row in projects["data"]["projects"]] == [
        ("trusscalc", "registry", True), ("beamcheck", "registry", True)]
    assert projects["data"]["registry"].endswith("projects.toml")
    assert [entry["project"]["id"] for entry in portfolio["data"]["projects"]] == ["trusscalc", "beamcheck"]
    assert portfolio["data"]["projects"][0]["session"]["open"] and portfolio["derived"]["commits"][0]["project"] == "trusscalc"
    # a resource of one project goes to the adapter of that project
    for name in ("trusscalc", "beamcheck"):
        project = adapter.get("project", project=name)
        assert project["outcome"] == "done" and project["data"]["project"]["id"] == name and conforms(project)
        workflow = adapter.get("workflow", project=name)
        assert workflow["outcome"] == "done" and workflow["data"]["project"]["id"] == name
    session = adapter.get("session", project="trusscalc")
    assert session["outcome"] == "done" and session["data"]["open"] and session["data"]["project"]["id"] == "trusscalc" and conforms(session)
    assert not adapter.get("session", project="beamcheck")["data"]["open"]
    unnamed = adapter.get("session")
    assert unnamed["outcome"] == "usage" and unnamed["error"]["code"] == "project_not_named" and unnamed["data"] == {}
    unknown = adapter.get("project", project="nosuch")
    assert unknown["outcome"] == "usage" and unknown["error"]["code"] == "project_unknown" and unknown["data"] == {}


@pytest.mark.req("IR-030", "FR-178")
def test_registry_adapter_lists_a_project_whose_clone_cannot_be_read_and_the_others_answer(tmp_path, monkeypatch, capsys):
    import shutil

    first, second, run = two_projects(tmp_path, monkeypatch, capsys)
    shutil.rmtree(second.project.repo)
    adapter = RegistryAdapter()
    overview, projects, portfolio = adapter.get("overview"), adapter.get("projects"), adapter.get("portfolio")
    assert [entry["project"]["id"] for entry in overview["data"]["projects"]] == ["trusscalc"] and conforms(overview)
    assert [(row["project"]["id"], row["readable"]) for row in projects["data"]["projects"]] == [("trusscalc", True), (None, False)]
    assert "not a Git repository" in projects["data"]["projects"][1]["error"] and conforms(projects)
    assert [error["folder"] for error in portfolio["data"]["errors"]] == [str(second.project.repo.resolve())]
    assert adapter.get("inbox")["data"]["count"] == 2


@pytest.mark.req("IR-030", "QR-026")
def test_a_registered_project_is_seen_within_the_update_interval_without_a_restart(tmp_path, monkeypatch, capsys):
    from helpers.cli_project import other_project

    made = CliProject(tmp_path, monkeypatch, capsys)
    assert made.factory("projects", "add", ".").code == 0
    adapter = RegistryAdapter()
    assert len(adapter.get("projects")["data"]["projects"]) == 1
    other = other_project(tmp_path)

    def register():
        assert made.factory("projects", "add", str(other.repo)).code == 0

    before, after = lines_of_the_stream(adapter, register)
    assert not [line for line in before if line.startswith("data:")]
    assert [line for line in after if line.startswith("data:")], after                # one event: fetch again
    assert [row["project"]["id"] for row in adapter.get("projects")["data"]["projects"]] == ["trusscalc", "beamcheck"]
    assert adapter.get("overview")["data"]["totals"]["projects"] == 2
    assert made.factory("projects", "remove", "beamcheck").code == 0
    assert [row["project"]["id"] for row in adapter.get("projects")["data"]["projects"]] == ["trusscalc"]


@pytest.mark.req("IR-030", "SR-050")
def test_a_registry_that_cannot_be_read_is_an_answer_of_the_server_not_a_crash(tmp_path, monkeypatch, capsys):
    made = CliProject(tmp_path, monkeypatch, capsys)
    file = made.tmp / "home" / ".factory" / "projects.toml"
    file.parent.mkdir(parents=True)
    file.write_text('[[project]]\nfolder = "x"\nhuman_key = "y"\n', encoding="utf-8")
    adapter = RegistryAdapter()
    for resource in ("overview", "projects", "portfolio"):
        answer = adapter.get(resource)
        assert answer["outcome"] == "environment" and answer["error"]["code"] == "registry_unreadable" and answer["data"] == {}
    assert "registry_unreadable" not in adapter.state() and "holds something other than" in adapter.state()
    decision = adapter.decide("RUN-20261209T000000Z-000000", "approve")
    assert decision["outcome"] == "environment" and decision["error"]["code"] == "registry_unreadable"


class Claiming:
    """A stand-in for the adapter of one project that knows the runs it is given; its decisions are recorded."""
    source = "live"

    def __init__(self, name, runs, decided):
        self.name, self.runs, self.decided = name, runs, decided

    def state(self):
        return self.name

    def get(self, resource, project=None, requirement=None, case=None):
        answer = {"outcome": "done", "next": None, "error": None}
        if resource == "overview":
            return resources.envelope("overview", answer, {"projects": [{"project": {"id": self.name}}], "totals": {}, "activity": {}, "exceptions": []})
        if resource == "inbox":
            return resources.envelope("inbox", answer, {"items": [{"kind": "approve_change", "run": run} for run in self.runs], "count": len(self.runs)})
        return resources.envelope(resource, answer, {"runs": []})

    def decide(self, run, decision, reason=None):
        self.decided.append((self.name, run, decision, reason))
        return resources.envelope("decision", {"outcome": "done", "next": None, "error": None}, {"run": run})


@pytest.mark.req("IR-030", "IR-028")
def test_a_decision_goes_to_the_project_of_its_run_and_is_refused_when_the_run_is_not_unique(tmp_path):
    decided = []
    one, two = "RUN-20261209T100000Z-000001", "RUN-20261209T100000Z-000002"
    folders = [tmp_path / "a", tmp_path / "b"]
    stand_ins = {folders[0]: Claiming("trusscalc", [one, two], decided), folders[1]: Claiming("beamcheck", [two], decided)}
    adapter = RegistryAdapter(folders=lambda: folders, make=stand_ins.__getitem__)
    assert adapter.decide(one, "approve")["outcome"] == "done" and decided == [("trusscalc", one, "approve", None)]
    ambiguous = adapter.decide(two, "reject", "no")
    assert ambiguous["outcome"] == "refused" and ambiguous["error"]["code"] == "run_ambiguous" and ambiguous["data"] == {}
    unknown = adapter.decide("RUN-20261209T100000Z-000009", "approve")
    assert unknown["outcome"] == "refused" and unknown["error"]["code"] == "run_unknown"
    assert decided == [("trusscalc", one, "approve", None)]                          # nothing more was handed to a core


@pytest.mark.req("IR-030")
def test_serve_without_a_named_project_serves_the_registry_and_with_one_that_project(tmp_path, monkeypatch, capsys):
    from factory.center import adapters, server

    made = CliProject(tmp_path, monkeypatch, capsys)
    served_with = []
    monkeypatch.setattr(server, "serve", lambda adapter, port, announce, access, plans: served_with.append(adapter) or "http://127.0.0.1:1/")
    inside = made.factory("serve")                                               # inside the project: that project
    assert inside.code == 0 and inside.project_line.startswith(f"project: {made.project.repo.resolve()} (")
    monkeypatch.chdir(tmp_path)
    answer = made.factory("serve", "--json")
    assert answer.code == 0 and answer.json["data"]["registry"] is True
    assert answer.json_project == {"registry": str(tmp_path / "home" / ".factory" / "projects.toml")}
    # the first line names the registry and no single project (finding of VR-018)
    assert made.factory("serve").project_line == f"projects: all registered projects ({tmp_path / 'home' / '.factory' / 'projects.toml'})"
    named = made.factory("serve", "--project", str(made.project.repo))
    assert named.code == 0 and named.project_line.startswith("project: ")
    assert [type(adapter) for adapter in served_with] == [adapters.LiveAdapter, adapters.RegistryAdapter, adapters.RegistryAdapter,
                                                          adapters.LiveAdapter]


@pytest.mark.req("IR-030")
def test_the_routes_of_the_registry_take_get_only_and_the_one_project_server_answers_them_too(served):
    for path in REGISTRY_PATHS.values():
        for method in WRITE_METHODS:
            assert served(method, path)[0] in (405, 501), (method, path)
        status, _, body = served("GET", path)
        answer = json.loads(body)
        assert status == 200 and conforms(answer), path
    assert len(REGISTRY_PATHS) == len(REGISTRY_ROUTES)


@pytest.mark.req("IR-030")
def test_the_page_of_a_server_with_one_project_is_told_so_and_no_request_of_it_is_refused(tmp_path, monkeypatch, capsys):
    """Issue #176 (VR-023, V6): a page that asks for the portfolio of such a server gets 400 at every refresh."""
    made = CliProject(tmp_path, monkeypatch, capsys)
    told = '<meta name="factory-one-project" content="yes">'
    with page_of(LiveAdapter(made.project.repo)) as page:
        assert told in page.request("GET", "/")[1]
        for path in ("overview", "inbox", "proposals", "projects", *(f"projects/trusscalc{part}" for part in ("", "/workflow", "/plans", "/session", "/drafts"))):
            assert page.request("GET", f"/v0/{path}")[0] == 200, path          # every resource the screens read
    with page_of(MockAdapter()) as page:
        assert told not in page.request("GET", "/")[1]


@pytest.mark.req("IR-025")
def test_a_line_of_the_log_of_the_server_names_the_zone_of_its_time(capsys):
    """Issue #179 (VR-023, V9): the terminal of `factory serve`."""
    with page_of(MockAdapter()):                             # it asks for the page once
        pass
    assert re.search(r"\[\d{4}-\d\d-\d\d \d\d:\d\d:\d\d UTC\] \"GET / ", capsys.readouterr().err)


@pytest.mark.req("IR-030")
def test_a_server_of_one_project_lists_that_project_and_serves_no_portfolio(tmp_path, monkeypatch, capsys):
    made = CliProject(tmp_path, monkeypatch, capsys)
    adapter = LiveAdapter(made.project.repo)
    projects = adapter.get("projects")
    assert projects["outcome"] == "done" and conforms(projects) and projects["data"]["registry"] is None
    assert [row["project"]["id"] for row in projects["data"]["projects"]] == ["trusscalc"]
    portfolio = adapter.get("portfolio")
    assert portfolio["outcome"] == "usage" and portfolio["error"]["code"] == "portfolio_not_served"
    session = adapter.get("session", project="trusscalc")
    assert session["outcome"] == "done" and session["data"]["open"] is False
