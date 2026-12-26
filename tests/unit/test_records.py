"""Tests of the record formats (docs/03-architecture/spec/record-formats.md)."""

import json
import re
import subprocess
from datetime import datetime, timezone
from pathlib import Path

import pytest

from factory.records import RecordError, load_record, new_record_id, state_id, state_of

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "records"
VALID = sorted([*(FIXTURES / "valid").glob("*.yaml"), *(FIXTURES / "valid").glob("*.json")])


@pytest.mark.support
@pytest.mark.parametrize("path", VALID, ids=lambda p: p.name)
def test_valid_examples_load(path):
    assert load_record(path)["schema"].startswith("factory/")


@pytest.mark.support
def test_every_kind_has_a_valid_example():
    kinds = {load_record(p)["schema"] for p in VALID}
    assert kinds == {f"factory/{k}/1" for k in
                     ("frame", "requirement", "task", "approval", "workorder", "run", "evidence", "blocker", "decision", "result", "rejection",
                      "grant", "session-end", "policy", "plan", "plan-control",     # grant, session-end, policy with RC-005; plan, plan-control with RC-015
                      "role-run", "review", "stop")}                                  # role-run, review with RC-016 (proposed); stop with ADR-0024 (proposed)


# Each invalid example and a word the reason must contain.
INVALID = {
    "missing-field.yaml": "task",
    "unknown-field.yaml": "colour",
    "wrong-id.yaml": "DEC-2026-1",
    "time-without-z.yaml": "created",
    "run-completed-with-reason.yaml": "reason",
    "run-failed-without-reason.yaml": "reason",
    "run-start-failed-with-start-time.yaml": "started",
    "run-status-unknown.yaml": "status_unknown",
    "approval-mixed.yaml": "covers",
    "frame-secret.yaml": "secret",
    "byte-order-mark.yaml": "byte order mark",
    "crlf.yaml": "carriage return",
    "approval-by-factory.yaml": "by",
    "result-wrong-commit.json": "implementation_commit",
    "rejection-without-reason.yaml": "reason",
    # work package 11: the access identifier and the model name of a work order for a real agent,
    # and the two forms of usage, which do not mix
    "workorder-without-credential.yaml": "credential",
    "workorder-credential-is-a-secret.yaml": "credential",
    "workorder-model-outside-pattern.yaml": "model_requested",
    "run-usage-of-both-forms.yaml": "usage",
    "run-usage-zero-as-text.yaml": "usage",
    "run-report-unknown-state.yaml": "report",
    # RC-005: a session approval names its grant and policy; ADR-0022: a policy stays within twelve hours, lists the
    # projects for the kinds of a session at the start of the server, and a session decision or pause names its policy
    "approval-session-without-grant.yaml": "session",
    "policy-too-long.yaml": "max_hours",
    "policy-server-kind-without-projects.yaml": "projects",
    "decision-session-without-policy.yaml": "policy",
    "plan-control-session-without-policy.yaml": "policy",
    # RC-015 (proposed): an approval that covers a plan names it in the field `plan`
    "approval-plan-without-field.yaml": "plan",
    "plan-control-wrong-action.yaml": "action",
    # RC-015 (proposed): a grade belongs to a session approval under a plan, with every criterion; plan-change names its plans
    "approval-grade-by-human.yaml": "session",
    "approval-criteria-without-grade.yaml": "grade",
    "policy-plan-change-without-plans.yaml": "plans",
    # RC-016 (proposed): a role run names its credential, never a key; a review requests changes only with a blocking finding
    "role-run-credential-is-a-secret.yaml": "credential",
    "review-changes-requested-without-blocking.yaml": "findings",
    # ADR-0024 (proposed): a stop is of a plan or of a task, never of both
    "stop-of-a-plan-and-a-task.yaml": "the file",
}


@pytest.mark.req("FR-007")
@pytest.mark.parametrize("name,word", sorted(INVALID.items()))
def test_invalid_examples_are_rejected_with_a_reason(name, word):
    path = FIXTURES / "invalid" / name
    with pytest.raises(RecordError) as info:
        load_record(path)
    assert info.value.path == str(path)
    assert word in info.value.reason


@pytest.mark.support
def test_every_invalid_example_is_covered():
    assert {p.name for p in (FIXTURES / "invalid").iterdir()} == set(INVALID)


@pytest.mark.req("FR-007")
def test_unknown_kind_is_rejected(tmp_path):
    f = tmp_path / "x.yaml"
    f.write_text("schema: factory/nothing/1\n", encoding="utf-8", newline="\n")
    with pytest.raises(RecordError, match="unknown kind"):
        load_record(f)


@pytest.mark.req("FR-007")
def test_missing_schema_field_is_rejected(tmp_path):
    f = tmp_path / "x.yaml"
    f.write_text("id: REQ-0001\n", encoding="utf-8", newline="\n")
    with pytest.raises(RecordError, match="schema"):
        load_record(f)


A = ("100644", "tests/acceptance/test_a.py", "ce013625030ba8dba906f756967f9e9ca394464a")
B = ("100644", "tests/acceptance/conftest.py", "e69de29bb2d1d6434b8b29ae775ad8c2e48c5391")


@pytest.mark.req("DR-005")
def test_state_id_known_vector():
    assert state_id([A, B]) == "sha256:83b34645dc3db862e36cb6d0127a2b956cc435f21385e958bbe73f0076052617"


@pytest.mark.req("DR-005")
def test_state_id_does_not_depend_on_order():
    assert state_id([A, B]) == state_id([B, A])


@pytest.mark.req("DR-005")
def test_state_id_changes_with_the_mode():
    executable = ("100755",) + A[1:]
    assert state_id([executable, B]) == "sha256:6ce5ad7b89d0edda3d09f0b7c2669ef33fcb1949137b169a4f5e8c014f3c30dd"


@pytest.mark.req("DR-005")
def test_state_id_rejects_a_path_twice():
    with pytest.raises(ValueError):
        state_id([A, A])


def _git(repo, *args):
    return subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True, text=True).stdout.strip()


@pytest.fixture
def repo(tmp_path):
    _git(tmp_path, "init", "-q")
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "test_a.py").write_text("hello\n", encoding="utf-8")
    (tmp_path / "tests" / "conftest.py").write_text("", encoding="utf-8")
    _git(tmp_path, "add", "-A")
    _git(tmp_path, "-c", "user.name=t", "-c", "user.email=t@example.invalid",
         "-c", "commit.gpgsign=false", "commit", "-q", "-m", "base")
    return tmp_path


@pytest.mark.req("DR-005")
def test_state_of_equals_state_id_of_ls_tree(repo):
    commit = _git(repo, "rev-parse", "HEAD")
    expected = state_id([
        ("100644", "tests/test_a.py", "ce013625030ba8dba906f756967f9e9ca394464a"),
        ("100644", "tests/conftest.py", "e69de29bb2d1d6434b8b29ae775ad8c2e48c5391"),
    ])
    assert state_of(repo, commit, ["tests/test_a.py", "tests/conftest.py"]) == expected


@pytest.mark.req("DR-005")
def test_state_of_rejects_a_missing_path(repo):
    commit = _git(repo, "rev-parse", "HEAD")
    with pytest.raises(ValueError, match="not a file"):
        state_of(repo, commit, ["tests/missing.py"])


@pytest.mark.req("DR-005")
def test_state_of_rejects_a_folder(repo):
    commit = _git(repo, "rev-parse", "HEAD")
    with pytest.raises(ValueError, match="not a file"):
        state_of(repo, commit, ["tests"])


@pytest.mark.req("DR-006")
def test_new_record_id_has_the_pattern():
    now = datetime(2026, 11, 24, 20, 15, 3, tzinfo=timezone.utc)
    rid = new_record_id("RUN", [], now)
    assert re.fullmatch(r"RUN-20261124T201503Z-[0-9a-f]{6}", rid)


@pytest.mark.req("DR-006")
def test_new_record_id_skips_an_existing_one(monkeypatch):
    now = datetime(2026, 11, 24, 20, 15, 3, tzinfo=timezone.utc)
    values = iter(["aaaaaa", "bbbbbb"])
    monkeypatch.setattr("factory.records.secrets.token_hex", lambda n: next(values))
    assert new_record_id("RUN", ["RUN-20261124T201503Z-aaaaaa"], now) == "RUN-20261124T201503Z-bbbbbb"


@pytest.mark.req("DR-006")
def test_new_record_id_rejects_an_unknown_kind():
    with pytest.raises(ValueError):
        new_record_id("XYZ", [])


@pytest.mark.support
def test_schemas_are_generated_from_the_script(tmp_path):
    repo = Path(__file__).resolve().parents[2]
    subprocess.run(["python", str(repo / "tools" / "make_schemas.py"), str(tmp_path)], check=True, capture_output=True)
    generated = {p.name: p.read_bytes() for p in tmp_path.glob("*.json")}
    committed = {p.name: p.read_bytes() for p in (repo / "schemas").glob("*.json")}
    assert generated == committed


# --------------------------------------------------- oneOf branches that overlap refuse what both allow (16 Dec 2026)

def one_ofs(node, where=""):
    """Every `oneOf` of a schema with its place."""
    if isinstance(node, dict):
        if "oneOf" in node:
            yield where, node["oneOf"]
        for key, value in node.items():
            yield from one_ofs(value, f"{where}/{key}")
    elif isinstance(node, list):
        for index, value in enumerate(node):
            yield from one_ofs(value, f"{where}/{index}")


def literals(branch):
    """The values a branch names outright: a constant, an enumeration, null."""
    if "const" in branch:
        return [branch["const"]]
    if "enum" in branch:
        return list(branch["enum"])
    return [None] if branch.get("type") == "null" else []


@pytest.mark.req("FR-007")
def test_no_one_of_branch_names_a_value_its_sibling_also_allows():
    """Live, 16 Dec 2026: the review path `none` matched the path pattern as well, so oneOf refused every finding without a path."""
    import jsonschema
    schemas = sorted((Path(__file__).resolve().parents[2] / "schemas").glob("*.json"))
    checked = 0
    for file in schemas:
        for where, branches in one_ofs(json.loads(file.read_text(encoding="utf-8"))):
            for own in branches:
                for value in literals(own):
                    holders = [b for b in branches if jsonschema.Draft202012Validator(b).is_valid(value)]
                    assert len(holders) == 1, f"{file.name}{where}: {value!r} is allowed by {len(holders)} branches; use anyOf"
                    checked += 1
    assert checked > 40


@pytest.mark.req("FR-007", "FR-187")
def test_a_review_whose_finding_has_no_path_conforms():
    review = load_record(FIXTURES / "valid" / "review-path-none.yaml")
    assert review["findings"][0]["path"] == "none"
