"""Tests of the proposed contract between the core and the command center.

The contract is a proposal (docs/03-architecture/spec/command-center/contract.md) and no requirement names it
yet, so these tests are support tests. They keep three things from drifting apart: the fixtures and their
schemas, the classification of every element, and the values the contract takes over from the command line.
"""

import json
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parents[2]
CONTRACT = ROOT / "docs" / "03-architecture" / "spec" / "command-center"
SCHEMAS = {path.name.removesuffix(".schema.json"): json.loads(path.read_text(encoding="utf-8"))
           for path in sorted((CONTRACT / "schemas").glob("*.schema.json"))}
FIXTURES = sorted((CONTRACT / "fixtures").glob("*.json"))
OPENAPI = json.loads((CONTRACT / "openapi.json").read_text(encoding="utf-8"))
STATUSES = {"Implemented", "Approved", "Proposed", "Future"}

pytestmark = pytest.mark.support


def errors(schema: dict, value) -> list[str]:
    return [f"{'/'.join(str(part) for part in error.absolute_path)}: {error.message}"
            for error in Draft202012Validator(schema).iter_errors(value)]


def properties(node, path=""):
    """Every schema that is the value of a `properties` entry, with its path."""
    if isinstance(node, dict):
        for name, prop in (node.get("properties") or {}).items():
            yield f"{path}.{name}", prop
        for key, value in node.items():
            if key not in ("if", "then", "else"):                # conditions name fields, they do not define them
                yield from properties(value, f"{path}.{key}" if key != "properties" else path)
    elif isinstance(node, list):
        for value in node:
            yield from properties(value, path)


def cli(name: str) -> dict:
    return json.loads((ROOT / "schemas" / "cli" / f"{name}.schema.json").read_text(encoding="utf-8"))


def test_every_schema_is_a_valid_schema_and_there_is_one_per_resource():
    for name, schema in SCHEMAS.items():
        Draft202012Validator.check_schema(schema)
    resources = set(SCHEMAS["envelope"]["properties"]["resource"]["enum"]) - {""}
    assert resources == set(SCHEMAS) - {"envelope", "event"}


@pytest.mark.parametrize("path", FIXTURES, ids=lambda path: path.name)
def test_every_fixture_conforms_to_its_schema(path):
    value = json.loads(path.read_text(encoding="utf-8"))
    kind = path.name.split(".")[0]
    if kind == "events":
        assert isinstance(value, list)
        for event in value:
            assert errors(SCHEMAS["event"], event) == []
        assert [int(event["id"]) for event in value] == sorted(int(event["id"]) for event in value)      # the order of the stream
        return
    if kind == "event":
        assert errors(SCHEMAS["event"], value) == []
        return
    assert errors(SCHEMAS["envelope"], value) == []
    assert value["resource"] == kind
    if value["outcome"] in ("done", "nothing_to_do"):
        assert errors(SCHEMAS[kind], value["data"]) == []
    else:
        assert value["data"] == {} and value["error"]["code"]


def test_every_resource_has_a_fixture_for_the_normal_case_and_for_an_error():
    cases = {}
    for path in FIXTURES:
        kind, case = path.name.split(".")[:2]
        cases.setdefault(kind, set()).add(case)
    for name in set(SCHEMAS) - {"envelope", "event", "digest", "assistant"}:        # `assistant` reads no project and has no error
        assert "error" in cases[name], name
        assert cases[name] - {"error"}, name
    assert {"empty", "warning", "error", "normal"} <= cases["overview"]


def test_every_field_event_and_operation_is_classified_as_exactly_one_status():
    for name, schema in SCHEMAS.items():
        for path, prop in properties(schema):
            assert prop.get("x-status") in STATUSES, f"{name}{path}"
            assert prop.get("x-source"), f"{name}{path}"
    events = SCHEMAS["event"]["x-events"]
    assert set(events) == set(SCHEMAS["event"]["properties"]["type"]["enum"])
    assert all(entry["x-status"] in STATUSES and entry["x-source"] for entry in events.values())
    operations = [entry for methods in OPENAPI["paths"].values() for entry in methods.values()]
    assert operations and all(entry["x-status"] in STATUSES and entry["x-source"] for entry in operations)
    assert len({entry["operationId"] for entry in operations}) == len(operations)


@pytest.mark.req("IR-025", "IR-027", "IR-028", "IR-035")
def test_only_the_writing_routes_of_the_server_write_records_and_proposals_are_never_evidence():
    # The deliberate exceptions (contract.md, hard limit 2, amendments): the decision on a change (RC-005, IR-028) and the
    # operations of IR-035 (RC-018, RC-019), each a POST the server takes only from its own page with its token; the core
    # writes in a process of its own, the server holds no key. tests/unit/test_decision_route.py and test_action_routes.py
    # check them; here every operation that writes is one of them, and every GET reads.
    from factory.center import routes
    posts = {entry["operationId"]: path for path, methods in OPENAPI["paths"].items() for method, entry in methods.items()
             if method == "post"}
    assert set(posts) == {"askAssistant", "decideChange"} | {action.operation for action in routes.ACTIONS}
    assert posts["decideChange"] == "/v0/changes/{run}/{decision}" and posts["askAssistant"] == "/v0/ask"
    writing = {entry["operationId"] for methods in OPENAPI["paths"].values() for entry in methods.values() if entry["x-writes-records"]}
    assert "decideChange" in writing and writing <= set(posts) - {"askAssistant"}
    for path, methods in OPENAPI["paths"].items():
        for method, entry in methods.items():
            assert method in ("get", "post"), path
            if method == "get":
                assert entry["x-writes-records"] is False, path
                assert "approv" not in path and "reject" not in path and "decide" not in path and "merge" not in path, path
    proposal = SCHEMAS["proposals"]["properties"]["proposals"]["items"]
    assert proposal["properties"]["is_approval_evidence"]["const"] is False
    assert "is_approval_evidence" in proposal["required"]
    assert not {"approve", "reject", "decide", "merge"} & set(proposal["properties"]["kind"]["enum"])
    offered = SCHEMAS["commands"]["properties"]["commands"]["items"]["properties"]["offered"]["enum"]
    assert offered == ["shown as text", "not offered"]


def test_what_the_contract_takes_over_from_the_command_line_has_the_same_values():
    envelope = SCHEMAS["envelope"]["properties"]
    assert envelope["outcome"]["enum"] == cli("envelope")["properties"]["outcome"]["enum"]
    inbox, chain = cli("inbox")["anyOf"][0]["properties"], cli("chain")["anyOf"][0]["properties"]
    item = SCHEMAS["inbox"]["properties"]["items"]["items"]
    assert item["properties"]["kind"]["enum"] == inbox["items"]["items"]["properties"]["kind"]["enum"]
    assert set(inbox["items"]["items"]["required"]) <= set(item["required"])
    run = chain["tasks"]["items"]["properties"]["runs"]["items"]["properties"]
    ours = SCHEMAS["chain"]["properties"]["tasks"]["items"]["properties"]
    assert ours["status"]["enum"] == chain["tasks"]["items"]["properties"]["status"]["enum"]
    assert ours["runs"]["items"]["properties"]["phase"]["enum"] == run["phase"]["enum"]
    assert SCHEMAS["verification"]["properties"]["phase"]["enum"] == run["phase"]["enum"]
    status = cli("status")["anyOf"][0]["properties"]["runs"]["items"]
    ours = SCHEMAS["project"]["properties"]["runs"]["items"]
    assert list(ours["properties"])[:len(status["required"])] == status["required"]     # the same columns, under the same names
    assert set(status["required"]) - set(ours["required"]) == {"pr", "state", "verify-trusted", "approval-gate"}    # only GitHub knows them
    use = cli("use")["anyOf"][0]["properties"]["rows"]["items"]
    assert SCHEMAS["cost"]["properties"]["rows"]["items"]["required"] == use["required"]


def test_the_public_projection_carries_no_path_no_reason_and_no_text_of_a_project():
    project = SCHEMAS["public"]["properties"]["projects"]["items"]
    assert project["additionalProperties"] is False
    assert set(project["properties"]) == {"name", "repository", "colour", "rule", "records_commit", "counts", "last_merge_at"}
    for path in FIXTURES:
        if path.name.startswith("public."):
            assert "folder" not in path.read_text(encoding="utf-8") and "C:\\\\" not in path.read_text(encoding="utf-8")


def test_the_operations_name_schemas_that_exist_and_the_fixtures_hold_nothing_with_the_form_of_a_secret():
    from factory.cli.output import SECRETS
    text = json.dumps(OPENAPI)
    for name in SCHEMAS:
        if name not in ("envelope", "event"):
            assert f"schemas/{name}.schema.json" in text, name
    for path in FIXTURES:
        assert SECRETS.search(path.read_text(encoding="utf-8")) is None, path.name


@pytest.mark.req("FR-171", "SR-056")
def test_the_session_carries_a_policy_of_before_adr_0022_and_one_of_adr_0022_within_the_bounds_of_rc_020():
    schema = SCHEMAS["session"]
    old, wide = (json.loads((CONTRACT / "fixtures" / f"session.{case}.json").read_text(encoding="utf-8"))["data"]
                 for case in ("normal", "widened"))
    assert "projects" not in old["policy"] and errors(schema, old) == []          # a policy without the new fields means what it meant
    assert set(wide["policy"]["approves"]) == {"change", "plan-change", "states", "plan", "decision", "plan-control"}
    assert errors(schema, wide) == []
    for field, beyond in (("max_hours", 13), ("max_approvals", 51), ("projects", ["trusscalc"]), ("budget_per_plan_usd", -1),
                          ("approves", ["merge"])):
        assert errors(schema, {**wide, "policy": {**wide["policy"], field: beyond}}) != [], field
