"""Tests of the registry of projects and `factory projects add|list|remove` (FR-177, SR-050; RC-012).

The registry is a file of paths in the state of the human. Every project
here is a temporary repository; nothing is ever deleted on disk, and GitHub
is never asked.
"""

import json
import shutil

import pytest

from factory import local_cache
from factory.application import guard, registry
from helpers.cli_project import CliProject, other_project
from helpers.packages import remote_refs


@pytest.fixture
def made(tmp_path, monkeypatch, capsys):
    return CliProject(tmp_path, monkeypatch, capsys)


def registered(made):
    return (made.tmp / "home" / ".factory" / "projects.toml").read_text(encoding="utf-8")


@pytest.mark.req("FR-177")
def test_add_registers_a_readable_clone_and_list_shows_what_the_clone_says(made):
    answer = made.factory("projects", "add", ".", "--json")
    assert answer.code == 0 and answer.json["outcome"] == "done", answer
    data = answer.json["data"]
    assert data["id"] == "trusscalc" and data["confidentiality"] == "open" and data["count"] == 1
    assert registered(made) == f"[[project]]\nfolder = {json.dumps(str(made.project.repo.resolve()))}\n\n"
    listed = made.factory("projects", "list", "--json").json["data"]
    assert listed["count"] == 1 and listed["projects"][0]["id"] == "trusscalc" and listed["projects"][0]["readable"]
    text = made.factory("projects", "list")
    assert text.code == 0 and "trusscalc" in text.out and "readable" in text.out and text.next == "factory portfolio"


@pytest.mark.req("FR-177")
def test_add_refuses_what_is_no_project_a_second_clone_with_the_same_identifier_and_the_factory(made, tmp_path, monkeypatch):
    empty = tmp_path / "empty"
    empty.mkdir()
    answer = made.factory("projects", "add", str(empty), "--json")
    assert answer.code == 1 and answer.json["error"]["code"] == "not_a_project", answer

    assert made.factory("projects", "add", ".").code == 0
    copy = tmp_path / "copy"
    shutil.copytree(made.project.repo, copy, symlinks=True)
    answer = made.factory("projects", "add", str(copy), "--json")
    assert answer.code == 1 and answer.json["error"]["code"] == "identifier_taken", answer

    monkeypatch.setattr(guard, "FACTORY", made.project.repo.parent / "factory-clone")
    shutil.copytree(made.project.repo, guard.FACTORY, symlinks=True)
    answer = made.factory("projects", "add", str(guard.FACTORY), "--json")
    assert answer.code == 1 and answer.json["error"]["code"] == "factory_itself", answer
    assert registered(made).count("[[project]]") == 1


@pytest.mark.req("FR-177")
def test_add_of_a_registered_folder_does_nothing_and_a_second_project_is_added_beside_the_first(made, tmp_path):
    other = other_project(tmp_path)
    assert made.factory("projects", "add", ".").code == 0
    again = made.factory("projects", "add", str(made.project.repo), "--json")
    assert again.code == 0 and again.json["outcome"] == "nothing_to_do" and again.json["data"]["count"] == 1
    added = made.factory("projects", "add", str(other.repo), "--json").json
    assert added["outcome"] == "done" and added["data"]["id"] == "beamcheck" and added["data"]["count"] == 2
    assert [row["id"] for row in made.factory("projects", "list", "--json").json["data"]["projects"]] == ["trusscalc", "beamcheck"]


@pytest.mark.req("FR-177")
def test_remove_forgets_the_entry_and_deletes_nothing_on_disk_or_on_the_remote(made, tmp_path):
    other = other_project(tmp_path)
    for folder in (".", str(other.repo)):
        assert made.factory("projects", "add", folder).code == 0
    assert made.factory("overview").code == 0                       # leaves something in the state folder
    state = local_cache.state_folder(made.project.repo)
    files_before = sorted(path.relative_to(made.project.repo) for path in made.project.repo.rglob("*"))
    refs_before, state_before = remote_refs(made.remote), sorted(state.rglob("*"))

    answer = made.factory("projects", "remove", "trusscalc", "--json")
    assert answer.code == 0 and answer.json["data"] == {"id": "trusscalc", "folder": str(made.project.repo.resolve()),
                                                        "session_key_kept": False, "count": 1}, answer
    assert sorted(path.relative_to(made.project.repo) for path in made.project.repo.rglob("*")) == files_before
    assert remote_refs(made.remote) == refs_before and sorted(state.rglob("*")) == state_before
    assert [row["id"] for row in made.factory("projects", "list", "--json").json["data"]["projects"]] == ["beamcheck"]

    by_folder = made.factory("projects", "remove", str(other.repo))
    assert by_folder.code == 0 and "forgot beamcheck" in by_folder.out and "as they were" in by_folder.out
    unknown = made.factory("projects", "remove", "beamcheck", "--json")
    assert unknown.code == 2 and unknown.json["error"]["code"] == "not_registered"
    assert made.factory("projects", "list").out.startswith("no project is registered in ")


@pytest.mark.req("FR-177")
def test_the_first_line_of_a_projects_command_names_the_registry_and_no_single_project(made):
    """Finding of VR-018: `projects list` named the project of config.toml although it spans every registered project."""
    line = f"projects: all registered projects ({made.tmp / 'home' / '.factory' / 'projects.toml'})"
    for arguments in (("projects", "add", "."), ("projects", "list"), ("projects", "remove", "trusscalc")):
        answer = made.factory(*arguments)
        assert answer.code == 0 and answer.project_line == line, answer
        as_json = made.factory(*arguments, "--json")
        as_json.json
        assert as_json.json_project == {"registry": str(made.tmp / "home" / ".factory" / "projects.toml")}
    assert made.factory("inbox").project_line.startswith("project: ")               # a command of one project keeps its line


@pytest.mark.req("FR-177")
def test_remove_names_a_session_key_that_stays_in_the_state_folder(made):
    from unit.test_session import opened

    opened(made)
    assert made.factory("projects", "add", ".").code == 0
    answer = made.factory("projects", "remove", "trusscalc")
    assert answer.code == 0 and "a session key of this project lies in" in answer.out
    assert "factory session close --project" in answer.out


@pytest.mark.req("SR-050")
@pytest.mark.parametrize("content", ['[[project]]\nfolder = "x"\ntoken = "abc"\n', '[[project]]\nfolder = 3\n',
                                     'human_key = "x"\n[[project]]\nfolder = "x"\n', 'project = "x"\n', 'not toml ['])
def test_a_registry_that_holds_anything_but_folders_is_refused_as_the_configuration_file_is(made, content):
    file = made.tmp / "home" / ".factory" / "projects.toml"
    file.parent.mkdir(parents=True)
    file.write_text(content, encoding="utf-8")
    for words in (["projects", "list"], ["projects", "add", "."]):
        answer = made.factory(*words, "--json")
        assert answer.code == 3 and answer.json["error"]["code"] == "registry_unreadable", answer
    assert file.read_text(encoding="utf-8") == content                  # nothing repairs the file behind the human


@pytest.mark.req("FR-177")
def test_list_reports_a_folder_that_cannot_be_read_and_answers_for_the_others(made, tmp_path):
    other = other_project(tmp_path)
    for folder in (".", str(other.repo)):
        assert made.factory("projects", "add", folder).code == 0
    shutil.rmtree(other.repo)
    rows = made.factory("projects", "list", "--json").json["data"]["projects"]
    assert [row["readable"] for row in rows] == [True, False] and rows[0]["id"] == "trusscalc"
    assert rows[1]["id"] is None and rows[1]["folder"] == str(other.repo.resolve()) and "not a Git repository" in rows[1]["error"]
    text = made.factory("projects", "list")
    assert text.code == 0 and "cannot be read" in text.out


@pytest.mark.req("FR-177")
def test_registry_that_cannot_be_written_stops_with_exit_3_and_names_the_file(made, monkeypatch):
    def held(path, text, **options):
        raise PermissionError(13, "The process cannot access the file because it is being used by another process", str(path))

    monkeypatch.setattr(local_cache, "write_in_one_step", held)
    answer = made.factory("projects", "add", ".", "--json")
    assert answer.code == 3 and answer.json["error"]["code"] == "registry_not_writable"
    assert "projects.toml" in answer.json["error"]["text"]
