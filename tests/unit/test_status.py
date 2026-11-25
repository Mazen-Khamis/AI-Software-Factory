"""Tests of approvals of states and of the derived status (src/factory/status.py).

Each test builds a temporary project repository with `main` (frame, list of
signers, a requirement, a task, an acceptance test with its support file) and
writes records with `RecordsBranch.write_record` and throwaway keys.
"""

import hashlib
import itertools
import json
import subprocess
from pathlib import Path

import pytest
import yaml

from factory.records_branch import Record
from factory.status import (
    APPROVED, IMPLEMENTED, NO_APPROVAL, NOT_APPROVED, STALE, STATUSES, VERIFIED, ArtifactError, Permitted,
    ProjectRefused, Waiting, check_project, current_states, derived_status, start_permission,
)
from helpers.records_project import FRAME, Project, fixture

ROOT = Path(__file__).resolve().parents[2]
TASK = "TASK-0001"
TEST_FILE = "tests/acceptance/test_truss_forces.py"
SUPPORT_FILE = "tests/acceptance/conftest.py"
ARTIFACTS = {
    "requirements/REQ-0001.yaml": fixture("requirement.yaml"),
    "tasks/TASK-0001.yaml": fixture("task.yaml"),
    TEST_FILE: b"def test_forces():\n    assert False, 'not implemented yet'\n",
    SUPPORT_FILE: b"# fixtures of the acceptance tests\n",
}
IMPLEMENTATION = "9a0b1c2d3e4f5a6b7c8d9e0f1a2b3c4d5e6f7a8b"
ZERO_STATE = "sha256:" + "0" * 64


class StatusProject(Project):
    """A project with artifacts on `main`, and short ways to write the records of one task."""

    def __init__(self, tmp_path):
        super().__init__(tmp_path)
        self.commit("main", ARTIFACTS)
        self._numbers = itertools.count(1)

    @property
    def main(self):
        return self.head("main")

    def states(self):
        return current_states(self.repo, self.main, TASK)

    def read(self):
        return self.records.read_records()

    def permission(self):
        return start_permission(self.read(), self.repo, self.main, TASK)

    def status(self):
        return derived_status(self.read(), self.repo, self.main, TASK)

    def new_id(self, kind):
        number = next(self._numbers)
        return f"{kind}-20261124T2015{number:02d}Z-{number:06x}"

    def write(self, name, path, data, key):
        source = self.tmp / "input" / f"{data['id']}.yaml"
        source.parent.mkdir(exist_ok=True)
        source.write_bytes(yaml.safe_dump(data, sort_keys=False).encode("utf-8"))
        self.records.write_record(source, path, key)
        return data["id"]

    def approve(self, **changes):
        """An approval of the current states; `kind=(ref, state)` replaces one entry."""
        states = self.states()
        covers = {kind: (states.refs()[kind], states.as_dict()[kind]) for kind in ("frame", "requirement", "task", "tests")}
        covers.update(changes)
        data = yaml.safe_load(fixture("approval-states.yaml"))
        data["id"] = self.new_id("APR")
        data["covers"] = [{"kind": kind, "ref": ref, "state": state} for kind, (ref, state) in covers.items()]
        return self.write("approval", f"approvals/states/{data['id']}.yaml", data, self.human)

    def work_order(self, approval, states=None):
        data = yaml.safe_load(fixture("workorder.yaml"))
        data["id"], data["run"] = self.new_id("WO"), self.new_id("RUN")
        data["starts_from"] = {"approval": approval, "states": states or self.states().as_dict()}
        self.write("workorder", f"workorders/{data['id']}.yaml", data, self.factory)
        return data["id"], data["run"]

    def run(self, order, run_id, outcome="completed", commit=IMPLEMENTATION):
        data = yaml.safe_load(fixture("run.yaml"))
        data["id"], data["work_order"] = run_id, order
        if outcome != "completed":
            data.update(outcome=outcome, reason={"code": "agent_error", "text": "The agent ended with an error."},
                        package="none", implementation_commit="none")
        else:
            data["implementation_commit"] = commit
        return self.write("run", f"runs/{run_id}.yaml", data, self.factory)

    def evidence(self, order, run_id, result="passed", test_state=None, commit=IMPLEMENTATION, verified=True):
        data = yaml.safe_load(fixture("evidence.yaml"))
        data.update(id=self.new_id("EV"), work_order=order, agent_run=run_id, result=result,
                    test_state=test_state or self.states().tests, implementation_commit=commit)
        data["attestation"]["verified"] = verified
        folder = self.tmp / "input" / data["id"]
        folder.mkdir(parents=True)
        (folder / "evidence.yaml").write_bytes(yaml.safe_dump(data, sort_keys=False).encode("utf-8"))
        (folder / "result.json").write_bytes(fixture("result.json"))
        (folder / "bundle.jsonl").write_bytes(b'{"bundle": "example"}\n')
        (folder / "trusted_root.jsonl").write_bytes(b'{"root": "example"}\n')
        self.records.write_record(folder, f"evidence/{data['id']}", self.factory)
        return data["id"]

    def blocker(self, run_id):
        data = yaml.safe_load(fixture("blocker.yaml"))
        data["id"] = self.new_id("BLK")
        data["affects"]["run"] = data["event"]["ref"] = run_id
        return self.write("blocker", f"blockers/{data['id']}.yaml", data, self.factory)


@pytest.fixture
def project(tmp_path):
    return StatusProject(tmp_path)


# ------------------------------------------------------------ current states

@pytest.mark.req("FR-031")
def test_current_states_are_the_four_state_identifiers_of_the_files_at_the_commit(project):
    states = project.states()
    assert (states.project, states.requirement_id, states.task_id) == ("trusscalc", "REQ-0001", TASK)
    assert set(states.as_dict()) == {"frame", "requirement", "task", "tests"}
    assert all(value.startswith("sha256:") and len(value) == 71 for value in states.as_dict().values())
    assert len(set(states.as_dict().values())) == 4
    # the tests state follows the canonical list of the record formats, section 4
    blobs = {path: project.git("rev-parse", f"{project.main}:{path}") for path in (SUPPORT_FILE, TEST_FILE)}
    listing = "".join(f"100644\t{path}\t{blob}\n" for path, blob in sorted(blobs.items()))
    assert states.tests == "sha256:" + hashlib.sha256(listing.encode()).hexdigest()


@pytest.mark.req("FR-031", "DR-043")
def test_states_are_read_at_the_commit_not_from_the_working_tree(project):
    before = project.states()
    (project.repo / "tasks").mkdir(exist_ok=True)
    (project.repo / "tasks" / "TASK-0001.yaml").write_bytes(fixture("task.yaml") + b"# edited, not committed\n")
    (project.repo / ".factory" / "frame.yaml").write_bytes(FRAME.replace(b"open", b"local only"))
    assert project.states() == before
    assert check_project(project.repo, project.main)["confidentiality"] == "open"


@pytest.mark.req("FR-007")
@pytest.mark.parametrize("change,path", [
    ({"tasks/TASK-0001.yaml": None}, "tasks/TASK-0001.yaml"),
    ({"requirements/REQ-0001.yaml": None}, "requirements/REQ-0001.yaml"),
    ({TEST_FILE: None}, TEST_FILE),
    ({SUPPORT_FILE: None}, SUPPORT_FILE),
    ({".factory/allowed_signers": None}, ".factory/allowed_signers"),
    ({"tasks/TASK-0001.yaml": fixture("task.yaml") + b"colour: red\n"}, "tasks/TASK-0001.yaml"),
    ({"requirements/REQ-0001.yaml": fixture("task.yaml")}, "requirements/REQ-0001.yaml"),
    ({"tasks/TASK-0001.yaml": fixture("task.yaml").replace(b"TASK-0001", b"TASK-0002")}, "tasks/TASK-0001.yaml"),
], ids=["no task", "no requirement", "no test", "no support file", "no signers", "invalid task", "wrong kind", "wrong id"])
def test_missing_or_invalid_artifact_is_an_error_that_names_the_file(project, change, path):
    main = project.commit("main", change, move=False)
    with pytest.raises(ArtifactError) as info:
        current_states(project.repo, main, TASK)
    assert info.value.path == path


# ------------------------------------------------------------------- SR-040

@pytest.mark.req("SR-040")
@pytest.mark.parametrize("level", ["open", "restricted"])
def test_project_of_a_supported_level_passes(project, level):
    main = project.commit("main", {".factory/frame.yaml": FRAME.replace(b"confidentiality: open", f"confidentiality: {level}".encode())})
    assert check_project(project.repo, main)["confidentiality"] == level
    project.approve()
    assert isinstance(project.permission(), Permitted)


@pytest.mark.req("SR-040")
def test_project_of_the_level_local_only_is_refused_with_a_reason(project):
    project.approve()
    project.commit("main", {".factory/frame.yaml": FRAME.replace(b"confidentiality: open", b"confidentiality: local only")})
    with pytest.raises(ProjectRefused, match="local only"):
        check_project(project.repo, project.main)
    project.approve()                                   # even an approval of the new frame permits nothing
    with pytest.raises(ProjectRefused):
        project.permission()
    with pytest.raises(ProjectRefused):
        project.status()


@pytest.mark.req("SR-040")
def test_project_without_a_level_is_refused(project):
    main = project.commit("main", {".factory/frame.yaml": FRAME.replace(b"confidentiality: open\n", b"")}, move=False)
    with pytest.raises(ArtifactError) as info:
        check_project(project.repo, main)
    assert info.value.path == ".factory/frame.yaml" and "confidentiality" in info.value.reason
    with pytest.raises(ArtifactError):
        start_permission([], project.repo, main, TASK)


# ------------------------------------------------------------------- FR-030

@pytest.mark.req("FR-030")
def test_start_waits_when_there_is_no_approval_at_all(project):
    assert project.permission() == Waiting((NO_APPROVAL,))


@pytest.mark.req("FR-030", "FR-031")
def test_start_is_permitted_by_one_approval_of_exactly_the_current_states(project):
    approval = project.approve()
    assert project.permission() == Permitted(approval, project.states().as_dict())


@pytest.mark.req("FR-030")
@pytest.mark.parametrize("kind", ["frame", "requirement", "task", "tests"])
def test_start_waits_when_the_approval_does_not_cover_the_current_state_of_one_of_the_four(project, kind):
    approval = project.approve(**{kind: (project.states().refs()[kind], ZERO_STATE)})
    permission = project.permission()
    assert isinstance(permission, Waiting)
    assert permission.reasons[0] == NO_APPROVAL
    assert any(approval in reason and f"the {kind} of" in reason and ZERO_STATE in reason for reason in permission.reasons)


@pytest.mark.req("FR-030")
@pytest.mark.parametrize("kind,other", [("frame", "otherproject"), ("requirement", "REQ-0002"),
                                        ("task", "TASK-0002"), ("tests", "TASK-0002")])
def test_start_waits_when_the_approval_names_another_ref_for_one_of_the_four(project, kind, other):
    project.approve(**{kind: (other, project.states().as_dict()[kind])})
    permission = project.permission()
    assert isinstance(permission, Waiting)
    if kind in ("frame", "requirement"):
        assert any(f"the {kind} of {other}" in reason for reason in permission.reasons)


@pytest.mark.req("FR-030")
@pytest.mark.parametrize("kind", ["frame", "requirement", "task", "tests"])
def test_start_waits_when_the_approval_misses_one_of_the_four(project, kind):
    """A record without one of the entries cannot be written (it does not conform); the rule holds all the same."""
    states = project.states()
    covers = [{"kind": k, "ref": states.refs()[k], "state": states.as_dict()[k]}
              for k in ("frame", "requirement", "task", "tests") if k != kind]
    data = {"schema": "factory/approval/1", "id": "APR-20261124T201000Z-1a2b3c", "created": "2026-11-24T20:15:03Z",
            "by": "owner@role-human", "covers": covers}
    record = Record("approval", data["id"], f"approvals/states/{data['id']}.yaml", "0" * 40, "owner@role-human", data)
    permission = start_permission([record], project.repo, project.main, TASK)
    assert isinstance(permission, Waiting)
    assert any(f"0 entries for the {kind}" in reason for reason in permission.reasons)


@pytest.mark.req("FR-030")
def test_approval_of_a_change_never_permits_a_start(project):
    data = yaml.safe_load(fixture("approval-change.yaml"))
    project.write("approval", f"approvals/changes/{data['covers'][0]['commit']}/{data['id']}.yaml", data, project.human)
    assert project.permission() == Waiting((NO_APPROVAL,))


# ------------------------------------------------------------------- FR-031

CHANGES = {
    "requirement": {"requirements/REQ-0001.yaml": fixture("requirement.yaml").replace(b"1e-9", b"1e-6")},
    "task": {"tasks/TASK-0001.yaml": fixture("task.yaml").replace(b"turns: 30", b"turns: 40")},
    "acceptance test": {TEST_FILE: b"def test_forces():\n    assert True\n"},
    "test support": {SUPPORT_FILE: b"# fixtures of the acceptance tests, changed\n"},
    "frame": {".factory/frame.yaml": FRAME.replace(b"confidentiality: open", b"confidentiality: restricted")},
    "signers": None,      # filled in the test: the list with one more line
}


@pytest.mark.req("FR-031")
@pytest.mark.parametrize("what", sorted(CHANGES))
def test_change_to_an_approved_file_ends_the_permission_until_a_new_approval(project, what):
    first = project.approve()
    assert isinstance(project.permission(), Permitted)

    change = CHANGES[what] or {".factory/allowed_signers": project.signers + b"# a note of the owner\n"}
    project.commit("main", change)
    permission = project.permission()
    assert isinstance(permission, Waiting)
    kind = {"acceptance test": "tests", "test support": "tests", "signers": "frame"}.get(what, what)
    assert any(first in reason and f"the {kind} of" in reason for reason in permission.reasons)

    second = project.approve()
    assert project.permission() == Permitted(second, project.states().as_dict())


@pytest.mark.req("FR-031")
def test_approval_is_valid_again_when_the_exact_state_returns(project):
    approval = project.approve()
    project.commit("main", {TEST_FILE: b"def test_forces():\n    assert True\n"})
    assert isinstance(project.permission(), Waiting)
    project.commit("main", {TEST_FILE: ARTIFACTS[TEST_FILE]})
    assert project.permission() == Permitted(approval, project.states().as_dict())


# ------------------------------------------------------------------- FR-028

@pytest.mark.req("FR-028")
def test_waiting_start_stays_waiting_after_every_record_the_factory_can_write(project):
    assert isinstance(project.permission(), Waiting)
    order, run = project.work_order("APR-20261124T201000Z-1a2b3c")      # an approval that does not exist
    assert isinstance(project.permission(), Waiting)
    project.run(order, run)
    assert isinstance(project.permission(), Waiting)
    project.blocker(run)
    assert isinstance(project.permission(), Waiting)
    project.evidence(order, run)
    assert isinstance(project.permission(), Waiting)
    for _ in range(3):                                                  # asking again changes nothing
        assert project.permission() == Waiting((NO_APPROVAL,))
    assert project.status().status == STALE


@pytest.mark.req("FR-028", "FR-023")
def test_only_a_new_approval_record_turns_waiting_into_permitted(project):
    old = project.approve()
    project.commit("main", {TEST_FILE: b"def test_forces():\n    assert True\n"})
    order, run = project.work_order(old)
    project.run(order, run)
    project.evidence(order, run)
    assert isinstance(project.permission(), Waiting)
    new = project.approve()
    assert project.permission() == Permitted(new, project.states().as_dict())


# ---------------------------------------------------------- DR-020 and FR-082

@pytest.mark.req("DR-020")
def test_every_status_arises_from_records_alone(project):
    assert project.status().status == NOT_APPROVED
    approval = project.approve()
    assert (project.status().status, project.status().records) == (APPROVED, (approval,))
    order, run = project.work_order(approval)
    assert project.status().status == APPROVED                         # a work order alone implements nothing
    project.run(order, run)
    assert (project.status().status, project.status().records) == (IMPLEMENTED, (approval, order, run))
    evidence = project.evidence(order, run)
    assert (project.status().status, project.status().records) == (VERIFIED, (approval, order, run, evidence))
    project.commit("main", {TEST_FILE: b"def test_forces():\n    assert True\n"})
    stale = project.status()
    assert stale.status == STALE
    assert set(stale.records) == {approval, order, run, evidence}
    assert set(STATUSES) == {NOT_APPROVED, APPROVED, IMPLEMENTED, VERIFIED, STALE}


@pytest.mark.req("DR-020")
def test_the_same_records_and_files_always_give_the_same_status(project):
    approval = project.approve()
    order, run = project.work_order(approval)
    project.run(order, run)
    records, main = project.read(), project.main
    first = derived_status(records, project.repo, main, TASK)
    assert all(derived_status(records, project.repo, main, TASK) == first for _ in range(3))
    assert derived_status(list(reversed(records)), project.repo, main, TASK).status == first.status


@pytest.mark.req("DR-020")
def test_new_approval_after_a_change_gives_approved_not_verified(project):
    approval = project.approve()
    order, run = project.work_order(approval)
    project.run(order, run)
    project.evidence(order, run)
    project.commit("main", {TEST_FILE: b"def test_forces():\n    assert True\n"})
    new = project.approve()
    assert (project.status().status, project.status().records) == (APPROVED, (new,))


@pytest.mark.req("DR-020")
def test_failed_run_does_not_implement(project):
    approval = project.approve()
    order, run = project.work_order(approval)
    project.run(order, run, outcome="failed")
    assert project.status().status == APPROVED


@pytest.mark.req("FR-082")
def test_not_verified_without_evidence(project):
    approval = project.approve()
    order, run = project.work_order(approval)
    project.run(order, run)
    assert project.status().status == IMPLEMENTED


@pytest.mark.req("FR-082")
@pytest.mark.parametrize("result", ["failed", "not executable"])
def test_not_verified_with_evidence_that_did_not_pass(project, result):
    approval = project.approve()
    order, run = project.work_order(approval)
    project.run(order, run)
    project.evidence(order, run, result=result)
    assert project.status().status == IMPLEMENTED


@pytest.mark.req("FR-082")
def test_not_verified_with_passed_evidence_for_an_earlier_test_state(project):
    earlier = project.states().tests
    project.commit("main", {TEST_FILE: b"def test_forces():\n    assert True\n"})
    approval = project.approve()
    order, run = project.work_order(approval)
    project.run(order, run)
    project.evidence(order, run, test_state=earlier)
    assert project.status().status == IMPLEMENTED


@pytest.mark.req("FR-082")
def test_not_verified_with_passed_evidence_for_another_implementation_commit(project):
    approval = project.approve()
    order, run = project.work_order(approval)
    project.run(order, run)
    project.evidence(order, run, commit="1" * 40)
    assert project.status().status == IMPLEMENTED


@pytest.mark.req("FR-082")
def test_not_verified_with_evidence_whose_attestation_is_not_verified(project):
    approval = project.approve()
    order, run = project.work_order(approval)
    project.run(order, run)
    project.evidence(order, run, verified=False)
    assert project.status().status == IMPLEMENTED


@pytest.mark.req("FR-082")
def test_not_verified_with_passed_evidence_of_another_work_order(project):
    approval = project.approve()
    order, run = project.work_order(approval)
    project.run(order, run)
    other_order, other_run = project.work_order(approval)
    project.evidence(other_order, other_run)                           # that run never completed
    assert project.status().status == IMPLEMENTED


@pytest.mark.req("FR-082", "DR-020")
def test_work_order_that_started_from_other_states_does_not_count(project):
    approval = project.approve()
    states = dict(project.states().as_dict(), tests=ZERO_STATE)
    order, run = project.work_order(approval, states=states)
    project.run(order, run)
    project.evidence(order, run)
    assert project.status().status == APPROVED


# ------------------------------------------------------------------- DR-043

def _snapshot(folder):
    return {str(p.relative_to(folder)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(folder.rglob("*")) if p.is_file()}


@pytest.mark.req("DR-043")
def test_the_functions_leave_the_repository_unchanged(project):
    approval = project.approve()
    order, run = project.work_order(approval)
    project.run(order, run)
    project.evidence(order, run)
    records, main = project.read(), project.main
    (project.repo / "untracked.txt").write_bytes(b"left alone\n")
    refs, status = project.git("for-each-ref"), project.git("status", "--porcelain")
    before = _snapshot(project.repo)

    current_states(project.repo, main, TASK)
    check_project(project.repo, main)
    assert isinstance(start_permission(records, project.repo, main, TASK), Permitted)
    assert derived_status(records, project.repo, main, TASK).status == VERIFIED
    with pytest.raises(ArtifactError):
        current_states(project.repo, main, "TASK-0009")

    assert _snapshot(project.repo) == before          # no file, also not under .git: no ref, no index, no object
    assert (project.git("for-each-ref"), project.git("status", "--porcelain")) == (refs, status)


def _property_names(node):
    if isinstance(node, dict):
        for key, value in node.items():
            if key == "properties" and isinstance(value, dict):
                yield from value
            yield from _property_names(value)
    elif isinstance(node, list):
        for item in node:
            yield from _property_names(item)


@pytest.mark.req("DR-043", "DR-020")
def test_no_schema_has_a_field_named_status():
    schemas = sorted((ROOT / "schemas").glob("*.json"))
    assert len(schemas) >= 10
    for schema in schemas:
        names = set(_property_names(json.loads(schema.read_text(encoding="utf-8"))))
        assert "status" not in {name.lower() for name in names}, schema.name
