"""An approval names the states that were shown (SR-059, contradiction 6 of ADR-0025): `--shown` holds the commit of the default
branch the human read, and the core refuses, with nothing signed, when one of the states it would sign changed since."""

import pytest

from factory.center.adapters import LiveAdapter
from helpers.cli_project import CliProject
from test_plan_run import OTHER_TASK, PLAN, project_with_plan, TASK


def head_the_page_read(made):
    (commits,) = LiveAdapter(made.project.repo).get("inbox")["derived"]["commits"]
    return commits["default"]


def changed(made, path):
    """One file of the default branch with one more line; returns the new head."""
    before = made.project.git("show", f"main:{path}")
    return made.project.commit("main", {path: (before + "\n# one more line\n").encode()})


@pytest.mark.req("SR-059", "FR-030")
def test_an_approval_of_states_that_moved_since_they_were_shown_is_refused_and_signs_nothing(tmp_path, monkeypatch, capsys):
    made = CliProject(tmp_path, monkeypatch, capsys)
    read, before = head_the_page_read(made), made.ids()
    changed(made, f"tasks/{TASK}.yaml")
    refused = made.factory("approve", "task", TASK, "--shown", read, "--json")
    assert refused.json["outcome"] == "refused" and refused.json["error"]["code"] == "states_moved", refused
    assert f"task {TASK}" in refused.json["error"]["text"] and read in refused.json["error"]["text"] and "tests" not in refused.json["error"]["text"]
    assert made.ids() == before
    assert made.factory("approve", "task", TASK, "--shown", head_the_page_read(made)).code == 0 and len(made.ids()) == len(before) + 1


@pytest.mark.req("SR-059")
def test_a_commit_that_changed_none_of_the_states_and_a_call_without_the_option_are_as_before(tmp_path, monkeypatch, capsys):
    made = CliProject(tmp_path, monkeypatch, capsys)
    read = head_the_page_read(made)
    made.project.commit("main", {"docs/other.md": b"another change\n"})
    assert made.factory("approve", "task", TASK, "--shown", read).code == 0
    changed(made, f"tasks/{TASK}.yaml")
    assert made.factory("approve", "task", TASK).code == 0


@pytest.mark.req("SR-059", "FR-181")
def test_a_plan_is_approved_only_as_it_was_shown_with_every_one_of_its_tasks(tmp_path, monkeypatch, capsys):
    made = project_with_plan(tmp_path, monkeypatch, capsys)
    read = head_the_page_read(made)
    changed(made, f"tasks/{OTHER_TASK}.yaml")
    before = made.ids()
    refused = made.factory("approve", "plan", PLAN, "--shown", read, "--json")
    assert refused.json["error"]["code"] == "states_moved" and f"task {OTHER_TASK}" in refused.json["error"]["text"], refused
    assert made.ids() == before
    assert made.factory("approve", "plan", PLAN, "--shown", head_the_page_read(made)).code == 0 and len(made.ids()) == len(before) + 1


@pytest.mark.req("SR-059")
@pytest.mark.parametrize("words, code", [
    (("--shown", "7a9e1d2"), "shown_invalid"), (("--shown", "main"), "shown_invalid"), (("--shown", "0" * 40), "states_moved"),
    (("--shown", "0" * 40, "--from", "draft/TASK-0001"), "shown_invalid")])
@pytest.mark.parametrize("what", [("task", TASK), ("plan", PLAN)])
def test_a_commit_that_is_none_or_that_nobody_can_have_read_is_refused(tmp_path, monkeypatch, capsys, words, code, what):
    made = project_with_plan(tmp_path, monkeypatch, capsys)
    before = made.ids()
    refused = made.factory("approve", *what, *words, "--json")
    assert refused.code in (1, 2) and refused.json["error"]["code"] == code, refused
    assert made.ids() == before
