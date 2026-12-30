"""The settings of the workspace (RC-025): FR-204 with FR-161, IR-025 and SR-055, and what `factory doctor` says for them.

The process of doctor is replaced by its answer, except in one test, which starts it with `--local`: that one asks no GitHub.
"""

import json
import os
import threading
import time

import pytest

from factory import local_cache
from factory.application import setup
from factory.application.config import NO_HUMAN_KEY
from factory.center import settings
from factory.center.adapters import LiveAdapter, RegistryAdapter
from helpers.cli_project import CliProject
from test_command_center_server import conforms
from test_managers import two  # noqa: F401 - the two projects

SECRET = "MARKER-OF-A-SECRET"


class Doctor:
    """Stands in for the process of the core: runs doctor in this process, once `go` is set."""

    def __init__(self, made):
        self.made, self.go, self.asked, self.ended = made, threading.Event(), [], False

    def ask(self, folder, *words):
        self.asked.append((folder, *words))
        assert self.go.wait(20)
        return self.answer

    def end(self):
        self.ended = True


@pytest.fixture
def made(tmp_path, monkeypatch, capsys):
    return CliProject(tmp_path, monkeypatch, capsys)


def answered(keeper):
    """The answer once the running look has ended."""
    keeper._thread.join(20)
    return keeper.answer()


def keeper_of(made, sessions=(), clock=time.monotonic):
    doctor = Doctor(made)
    doctor.answer = made.factory("doctor", "--local", "--json").json
    return settings.Settings(LiveAdapter(made.project.repo), lambda: list(sessions), doctor, clock), doctor


def rows(answer, name):
    return [row for row in answer["data"]["connections"] if row["name"] == name]


@pytest.mark.req("FR-204", "FR-161")
def test_the_first_answer_does_not_wait_and_says_that_the_look_runs(made):
    keeper, doctor = keeper_of(made)
    first = keeper.answer()
    assert conforms(first) and first["data"]["checked"] == {"at": None, "running": True, "kept_for_seconds": 300}
    assert first["data"]["parts"]["keys"] == {"state": "unavailable", "reason": settings.NOT_YET}
    before = keeper.state()
    doctor.go.set()
    then = answered(keeper)
    assert conforms(then) and then["data"]["parts"]["keys"]["state"] == "available" and keeper.state() != before
    keeper.stop()
    assert doctor.ended


@pytest.mark.req("FR-204")
def test_the_settings_answer_what_doctor_answers_with_its_state_and_its_step(made):
    keeper, doctor = keeper_of(made)
    doctor.go.set()
    keeper.answer()
    answer = answered(keeper)
    for check in doctor.answer["data"]["checks"]:
        (row,) = rows(answer, check["name"])
        assert (row["state"], row["fix"]) == (check["state"], check["fix"])
        assert row["detail"] == (settings.ONLY_IN_A_SESSION if check["detail"] == setup.LOCAL_ONLY else check["detail"])


@pytest.mark.req("FR-204", "IR-025")
def test_github_is_asked_only_for_an_open_session_this_server_was_started_with(made, monkeypatch):
    keeper, doctor = keeper_of(made)
    doctor.go.set()
    keeper.answer()
    answer = answered(keeper)
    assert doctor.asked == [(made.project.repo, "doctor", "--local")]
    assert answer["data"]["parts"]["github"] == {"state": "unavailable", "reason": settings.ONLY_IN_A_SESSION}
    session = {"open": True, "valid_until": "2026-12-30T17:30:00Z", "approvals_left": 3}
    for mine, words in (([], ["--local"]), ([made.project.repo], [])):
        adapter = LiveAdapter(made.project.repo)
        monkeypatch.setattr(adapter, "run", lambda *_: {"outcome": "done", "data": session, "next": None, "error": None})
        doctor.asked.clear()
        other = settings.Settings(adapter, lambda mine=mine: mine, doctor)
        other.answer()
        assert answered(other)["data"]["connections"] and doctor.asked == [(made.project.repo, "doctor", *words)]


@pytest.mark.req("FR-204")
def test_an_answer_is_kept_and_a_refresh_starts_one_look_at_most_every_fifteen_seconds(made):
    now = [1000.0]
    keeper, doctor = keeper_of(made, clock=lambda: now[0])
    doctor.go.set()
    keeper.answer()
    answered(keeper)
    keeper.answer(refresh=True)
    assert len(doctor.asked) == 1
    now[0] += settings.AT_LEAST + 1
    keeper.answer()
    assert len(doctor.asked) == 1
    keeper.answer(refresh=True)
    answered(keeper)
    assert len(doctor.asked) == 2
    now[0] += settings.KEPT + 1
    keeper.answer()
    answered(keeper)
    assert len(doctor.asked) == 3


@pytest.mark.req("FR-204", "FR-161")
def test_a_doctor_that_fails_is_unavailable_with_its_reason_and_never_no_data(made):
    keeper, doctor = keeper_of(made)
    doctor.answer = {"outcome": "environment", "data": {}, "error": {"code": "core_not_answered", "text": "the core gave no answer"}}
    doctor.go.set()
    keeper.answer()
    answer = answered(keeper)
    assert conforms(answer) and answer["data"]["parts"]["machine"] == {"state": "unavailable", "reason": "the core gave no answer"}


@pytest.mark.req("FR-204")
def test_a_registry_shows_the_checks_of_the_machine_once_and_those_of_a_project_for_each(two):  # noqa: F811
    first, _ = two
    doctor = Doctor(first)
    doctor.answer = first.factory("doctor", "--local", "--json").json
    doctor.go.set()
    keeper = settings.Settings(RegistryAdapter(), list, doctor)
    keeper.answer()
    answer = answered(keeper)
    assert conforms(answer) and len(rows(answer, "git")) == 1
    assert {row["project"] for row in rows(answer, "shipped files")} == {row["project"] for row in rows(answer, "registered project")} == {"trusscalc", "beamcheck"}


@pytest.mark.req("SR-055", "FR-204")
def test_doctor_under_the_server_calls_the_human_key_not_visible_tells_no_path_of_a_key_and_keeps_nothing(made, monkeypatch):
    assert made.factory("doctor").code == 0
    kept = {file: file.read_bytes() for file in local_cache.state_folder(made.project.repo).rglob("doctor*")}
    monkeypatch.setenv(NO_HUMAN_KEY, "1")
    recording = os.environ["FACTORY_RECORDING_KEY"]
    monkeypatch.delenv("FACTORY_HUMAN_KEY")
    made.github.protection = None
    answer = made.factory("doctor", "--json")
    checks = {check["name"]: check for check in answer.json["data"]["checks"]}
    human = checks["human key present (not read)"]
    assert human["ok"] and human["state"] == "not_visible" and "not visible here" in human["detail"]
    assert recording not in answer.out and json.dumps(recording)[1:-1] not in answer.out
    assert kept and all(file.read_bytes() == before for file, before in kept.items())


@pytest.mark.req("SR-055", "FR-204")
def test_the_process_of_doctor_gets_no_value_of_a_key(monkeypatch):
    for name in ("FACTORY_HUMAN_KEY", "FACTORY_ASSISTANT_API_KEY"):
        monkeypatch.setenv(name, SECRET)
    held = settings.environment()
    assert SECRET not in held.values() and "FACTORY_HUMAN_KEY" not in held and held["FACTORY_ASSISTANT_API_KEY"] == "set"


@pytest.mark.req("FR-204")
def test_doctor_names_the_scopes_of_the_login_and_with_local_asks_github_nothing(made, monkeypatch):
    (login,) = [check for check in made.factory("doctor", "--json").json["data"]["checks"] if check["about"] == "github"]
    assert login["state"] == "ok" and login["detail"] == "answers; scopes: repo, workflow"

    def called(*_):
        raise AssertionError("GitHub was asked")
    for name in ("token_scopes", "branch_protection"):
        monkeypatch.setattr(made.github, name, called, raising=False)
    checks = made.factory("doctor", "--local", "--json").json["data"]["checks"]
    assert {check["about"] for check in checks if check["state"] == "not_visible"} == {"github", "verification", "project"}


@pytest.mark.req("FR-204", "IR-025")
def test_the_real_process_of_doctor_answers_the_server_without_github(made, monkeypatch):
    monkeypatch.setenv("HOME", os.environ["USERPROFILE"])
    monkeypatch.setenv("FACTORY_ASSISTANT_API_KEY", SECRET)
    keeper = settings.Settings(LiveAdapter(made.project.repo), list)
    keeper.answer()
    keeper._thread.join(60)
    answer = keeper.answer()
    assert conforms(answer) and answer["data"]["parts"]["machine"]["state"] == "available", answer
    assert SECRET not in json.dumps(answer) and rows(answer, "human key present (not read)")[0]["state"] == "not_visible"
