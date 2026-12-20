"""What a read with the local cache of passed checks verifies (FR-148; C.1b-2, part B).

A read that keeps passed checks verifies only the commits it has not verified before: the commits added since the last
read, and every commit of a rewritten history whose identifier changed with it. A commit identifier is the hash of the
record, its parent and its signature, so a tampered commit is a new commit and is verified. Throwaway keys only.
"""

import pytest

from factory.records_branch import RecordsBranch, RecordsInvalid
from helpers.records_project import PATHS, Project, fixture

pytestmark = pytest.mark.req("FR-148")


@pytest.fixture
def project(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "state"))
    made = Project(tmp_path)
    for name in ("workorder.yaml", "run.yaml", "blocker.yaml"):
        made.add(name)
    return made


def reading(project, head_file=None) -> RecordsBranch:
    return RecordsBranch(project.repo, head_file=head_file or project.records.head_file, remember_checks=True)


def checked_commits(monkeypatch) -> list[str]:
    """The commits whose own check runs from now on: signature, files and record."""
    checked, check = [], RecordsBranch._check_commit

    def counting(self, commit, **options):
        checked.append(commit)
        return check(self, commit, **options)

    monkeypatch.setattr(RecordsBranch, "_check_commit", counting)
    return checked


def test_a_read_after_new_commits_verifies_only_the_new_commits(project, monkeypatch):
    first = reading(project).read_records()
    new = [project.add("decision.yaml"), project.add("plan-control.yaml")]
    checked = checked_commits(monkeypatch)
    records = reading(project).read_records()
    assert checked == new and records[:-2] == first
    assert records == project.records.read_records()                  # the same as a read that keeps nothing


def test_a_rewritten_history_verifies_again_every_commit_it_changed(project, monkeypatch):
    reading(project).read_records()
    commits = project.git("rev-list", "--reverse", "factory-records").split()
    project.git("update-ref", "refs/heads/factory-records", commits[1])              # keep the first commit and the work order
    project.add("blocker.yaml")
    project.add("run.yaml")                                                           # the same records, in another order
    checked = checked_commits(monkeypatch)
    reading(project, head_file=project.tmp / "fresh-state" / "records-head").read_records()
    assert checked == project.git("rev-list", "--reverse", "factory-records").split()[2:]


def test_a_tampered_old_commit_is_caught_on_a_rewrite_although_every_later_commit_is_signed(project):
    reading(project).read_records()
    work_order = project.git("rev-list", "--reverse", "factory-records").split()[1]
    project.git("update-ref", "refs/heads/factory-records", work_order + "~1")
    tampered = project.commit("factory-records", {PATHS["workorder.yaml"]: fixture("workorder.yaml").replace(b"TASK-0001", b"TASK-0002")})
    project.add("run.yaml")
    project.add("blocker.yaml")
    with pytest.raises(RecordsInvalid) as refused:
        reading(project, head_file=project.tmp / "fresh-state" / "records-head").read_records()
    assert refused.value.commit == tampered and "signature" in refused.value.reason


def test_a_rewritten_history_is_refused_against_the_head_stored_at_the_last_read(project):
    reading(project).read_records()
    project.git("update-ref", "refs/heads/factory-records", project.head() + "~1")
    project.add("decision.yaml")
    with pytest.raises(RecordsInvalid) as refused:
        reading(project).read_records()
    assert "descend" in refused.value.reason
