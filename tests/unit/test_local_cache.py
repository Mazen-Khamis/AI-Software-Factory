"""Tests of the local cache of checks and answers (FR-148, proposed with RC-006).

The cache may save work; it must never save a check whose result could have
changed. Every test uses throwaway keys in the temporary folder of the test.
"""

from pathlib import Path

import pytest

from factory import local_cache, status
from factory.center.adapters import LiveAdapter
from factory.cli import commands, views
from factory.records_branch import RecordsBranch, RecordsInvalid
from helpers.cli_project import CliProject
from helpers.records_project import PATHS, Project, fixture, public

pytestmark = pytest.mark.req("FR-148")


@pytest.fixture
def project(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "state"))
    return Project(tmp_path)


def remembering(project) -> RecordsBranch:
    return RecordsBranch(project.repo, head_file=project.records.head_file, remember_checks=True)


def refused(branch) -> RecordsInvalid:
    with pytest.raises(RecordsInvalid) as info:
        branch.read_records()
    return info.value


def test_a_passed_check_is_not_made_again_and_gives_the_same_records(project, monkeypatch):
    for name in ("workorder.yaml", "run.yaml", "blocker.yaml", "decision.yaml"):
        project.add(name)
    first = remembering(project).read_records()
    monkeypatch.setattr(RecordsBranch, "_signer", lambda *arguments: pytest.fail("a signature was checked a second time"))
    assert remembering(project).read_records() == first == project_records_without_cache(project, monkeypatch)


def project_records_without_cache(project, monkeypatch):
    monkeypatch.undo()
    monkeypatch.setenv("XDG_STATE_HOME", str(project.tmp / "state"))
    return project.records.read_records()


def test_a_tampered_record_is_still_refused_after_a_cached_run(project):
    project.add("workorder.yaml")
    good = project.add("run.yaml")
    assert len(remembering(project).read_records()) == 2
    # the same record again, in a commit that nobody signed, in place of the checked one
    project.git("update-ref", "refs/heads/factory-records", f"{good}~1")
    forged = project.commit("factory-records", {PATHS["run.yaml"]: fixture("run.yaml").replace(b"completed", b"failed")})
    project.records.head_file.unlink()                      # the set-back alone would already be refused
    error = refused(remembering(project))
    assert error.commit == forged and "signature" in error.reason


def test_a_record_added_unsigned_after_a_cached_run_is_refused_and_its_failure_is_never_kept(project):
    project.add("workorder.yaml")
    remembering(project).read_records()
    forged = project.commit("factory-records", {PATHS["approval-states.yaml"]: fixture("approval-states.yaml")})
    for _ in range(2):                                      # refused, and refused again: no verdict was kept for it
        assert refused(remembering(project)).commit == forged
    kept = local_cache.load(project.repo, "passed-checks")["commits"]
    assert not any(key.startswith(forged) for key in kept) and len(kept) == 2      # the first commit and the work order


def test_a_changed_signers_file_checks_every_record_again(project):
    approval = project.add("approval-states.yaml")
    assert len(remembering(project).read_records()) == 1
    without_owner = b"".join(line for line in project.signers.splitlines(keepends=True) if not line.startswith(b"owner@"))
    project.commit("main", {".factory/allowed_signers": without_owner + f"owner@role-human {public(project.stranger)}\n".encode()})
    error = refused(remembering(project))
    assert error.commit == approval and "signature" in error.reason


def test_a_cache_that_is_broken_or_deleted_is_an_empty_cache(project):
    project.add("workorder.yaml")
    first = remembering(project).read_records()
    path = local_cache.state_folder(project.repo) / "passed-checks.json"
    path.write_text("{ not json", encoding="utf-8")
    assert remembering(project).read_records() == first
    path.unlink()
    assert remembering(project).read_records() == first and path.is_file()


def test_only_reading_subcommands_keep_checks_and_the_cache_lies_outside_the_repository(tmp_path, monkeypatch, capsys):
    made = CliProject(tmp_path, monkeypatch, capsys)
    assert RecordsBranch(made.project.repo).remember_checks is False
    assert set(commands.READING) == {"inbox", "status", "chain", "overview", "workflow", "use", "serve", "export"}
    made.factory("approve", "task", "TASK-0001")
    folder = local_cache.state_folder(made.project.repo)
    assert not (folder / "passed-checks.json").exists()             # a command with a key keeps nothing
    made.factory("inbox")
    assert (folder / "passed-checks.json").is_file()
    assert made.project.repo.resolve() not in folder.resolve().parents


def test_overview_is_derived_once_and_again_when_a_record_is_added(tmp_path, monkeypatch, capsys):
    made = CliProject(tmp_path, monkeypatch, capsys)
    first = made.factory("overview", "--json").json["data"]
    derive = views.overview
    monkeypatch.setattr(views, "overview", lambda *arguments: pytest.fail("the overview was derived a second time"))
    assert made.factory("overview", "--json").json["data"] == first
    monkeypatch.setattr(views, "overview", derive)
    made.factory("approve", "task", "TASK-0001")
    later = made.factory("overview", "--json").json["data"]
    assert later != first and later["requirements"][0]["tasks"][0]["status"] == "approved"


def test_server_keeps_an_answer_until_a_branch_moves(monkeypatch):
    asked, state = [], ["refs at first"]

    def run(project, *words):
        asked.append(words)
        return {"outcome": "environment", "data": {}, "next": None, "error": {"code": "project_not_set_up", "text": "x"}}

    monkeypatch.setattr(views, "snapshot", lambda project: state[0])
    adapter = LiveAdapter(Path("project"), run)
    assert adapter.get("inbox") is adapter.get("inbox") and len(asked) == 1
    state[0] = "refs after a fetch"
    adapter.get("inbox")
    assert len(asked) == 2


def test_what_is_read_at_a_commit_is_read_once_and_a_branch_name_every_time():
    calls = []

    @status.at_commit
    def read(repo, commit, path):
        calls.append(commit)
        return {"path": path}

    full = "a" * 40
    first = read("repo", full, "x")
    first["path"] = "changed by the caller"
    assert read("repo", full, "x") == {"path": "x"} and calls == [full]
    read("repo", "main", "x")
    read("repo", "main", "x")
    assert calls == [full, "main", "main"]
