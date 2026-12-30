"""Tests of the local cache of checks and answers (FR-148, proposed with RC-006).

The cache may save work; it must never save a check whose result could have
changed. Every test uses throwaway keys in the temporary folder of the test.
"""

import os
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

from factory import local_cache, status
from factory.center.adapters import LiveAdapter
from factory.cli import commands
from factory.application import overview as overview_view, views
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
    assert set(commands.READING) == {"inbox", "status", "chain", "overview", "workflow", "network", "network-node", "use", "roles", "serve", "export", "session status", "plan status",
                                     "projects add", "projects list", "projects remove", "portfolio", "gm run", "gm proposals", "gm dismiss",
                                     "gm ask", "gm show", "gm new", "ops ask", "ops show", "ops new", "ops dismiss", "carry-on", "look", "lifecycle"}
    made.factory("approve", "task", "TASK-0001")
    folder = local_cache.state_folder(made.project.repo)
    assert not (folder / "passed-checks.json").exists()             # a command with a key keeps nothing
    made.factory("inbox")
    assert (folder / "passed-checks.json").is_file()
    assert made.project.repo.resolve() not in folder.resolve().parents


def test_overview_is_derived_once_and_again_when_a_record_is_added(tmp_path, monkeypatch, capsys):
    made = CliProject(tmp_path, monkeypatch, capsys)
    first = made.factory("overview", "--json").json["data"]
    derive = overview_view.overview
    monkeypatch.setattr(overview_view, "overview", lambda *arguments: pytest.fail("the overview was derived a second time"))
    assert made.factory("overview", "--json").json["data"] == first
    monkeypatch.setattr(overview_view, "overview", derive)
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


@pytest.fixture
def moving(monkeypatch):
    """An adapter whose answers name the state they were derived from, the list that holds this state, and what a test does
    while an answer is derived."""
    state, meanwhile = ["old"], []

    def run(project, *words):
        derived_from = state[0]
        for act in list(meanwhile):
            act()
        return {"outcome": "environment", "data": {}, "next": None, "error": {"code": "project_not_set_up", "text": derived_from}}

    monkeypatch.setattr(views, "snapshot", lambda project: state[0])
    return LiveAdapter(Path("project"), run), state, meanwhile


@pytest.mark.req("IR-025", "IR-026")
def test_issue_178_an_answer_derived_from_the_old_state_never_replaces_the_one_of_the_new_state(moving):
    """Issue #178 (V8), a likely trigger: a slow request that began before a branch moved ended after a newer one."""
    adapter, state, meanwhile = moving
    derives, go_on = threading.Event(), threading.Event()
    meanwhile.append(lambda: (derives.set(), go_on.wait(10)))
    slow = threading.Thread(target=adapter.get, args=("plans",), daemon=True)
    slow.start()
    assert derives.wait(10)
    meanwhile.clear()
    state[0] = "new"
    assert adapter.get("plans")["error"]["text"] == "new"
    go_on.set()
    slow.join(10)
    assert adapter.get("plans")["error"]["text"] == "new"


@pytest.mark.req("IR-025", "IR-026")
def test_issue_178_a_branch_that_moves_while_an_answer_is_kept_breaks_no_request(moving):
    """Issue #178 (V8), a likely trigger: before, the answer was read back from the dictionary of the newer state, a KeyError.
    The other request comes when the answer is written: Python asks for the hash of its key then."""
    adapter, state, _ = moving
    hashed = []

    class Requirement(str):
        def __hash__(self):
            hashed.append(self)
            if len(hashed) == 2:                                     # the first is the look whether the answer is there
                state[0] = "new"
                adapter.get("plans")
            return super().__hash__()

    assert adapter.get("chain", requirement=Requirement("REQ-0001"))["error"]["text"] == "old" and len(hashed) >= 2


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


# ----------------------------------------------------- writing on Windows

def refuse_the_move(monkeypatch, name, times):
    """Windows refuses to move a file onto one another program holds: the first `times` tries onto `name` fail."""
    tries, replace = [], os.replace

    def refuse(source, target):
        if Path(target).name != name:
            return replace(source, target)
        tries.append(source)
        if len(tries) <= times:
            raise PermissionError(13, "Access denied", str(source), 5, str(target))
        return replace(source, target)

    monkeypatch.setattr(os, "replace", refuse)
    return tries


def test_a_refused_move_of_a_cache_file_is_tried_again_and_given_up_without_an_error(project, monkeypatch):
    monkeypatch.setattr(local_cache.time, "sleep", lambda seconds: None)
    tries = refuse_the_move(monkeypatch, "answers.json", times=2)
    local_cache.store(project.repo, "answers", {"kept": 1})
    assert len(tries) == 3 and local_cache.load(project.repo, "answers") == {"kept": 1}
    tries = refuse_the_move(monkeypatch, "answers.json", times=99)
    local_cache.store(project.repo, "answers", {"kept": 2})
    folder = local_cache.state_folder(project.repo)
    assert len(tries) == 5 and local_cache.load(project.repo, "answers") == {"kept": 1}
    assert [file.name for file in folder.iterdir()] == ["answers.json"]             # no temporary file stays behind


def test_many_threads_store_and_load_a_cache_file_at_once(project):
    def store_and_load(number):
        local_cache.store(project.repo, "answers", {"kept": number})
        return local_cache.load(project.repo, "answers")

    with ThreadPoolExecutor(8) as threads:
        loaded = list(threads.map(store_and_load, range(40)))
    assert all(isinstance(answer.get("kept"), int) for answer in loaded)
    assert [file.name for file in local_cache.state_folder(project.repo).iterdir()] == ["answers.json"]


def test_a_reading_command_answers_and_warns_when_the_head_cannot_be_stored(tmp_path, monkeypatch, capsys):
    """ADR-0006, point 4: a head that cannot be stored is reported, and is never "the records branch is not valid"."""
    made = CliProject(tmp_path, monkeypatch, capsys)
    monkeypatch.setattr(local_cache.time, "sleep", lambda seconds: None)
    tries = refuse_the_move(monkeypatch, "records-head", times=10_000)
    answer = made.factory("overview")
    assert answer.code == 0 and len(tries) == 5
    assert "Warning: the last checked head could not be stored" in answer.text and "not valid" not in answer.text
    as_json = made.factory("inbox", "--json")
    assert as_json.code == 0 and as_json.json["outcome"] in ("done", "nothing_to_do") and "Warning: the last checked head" in as_json.err


def test_a_command_that_writes_a_record_is_refused_when_the_head_cannot_be_stored(tmp_path, monkeypatch, capsys):
    made = CliProject(tmp_path, monkeypatch, capsys)
    before = made.project.head()
    monkeypatch.setattr(local_cache.time, "sleep", lambda seconds: None)
    refuse_the_move(monkeypatch, "records-head", times=10_000)
    answer = made.factory("approve", "task", "TASK-0001", "--json")
    assert answer.code != 0 and answer.json["error"]["code"] == "write_refused"
    assert "the last checked head could not be stored" in answer.json["error"]["text"] and made.project.head() == before
