"""Tests of `factory portfolio`: every registered project in one answer, from the local clones only (FR-178; RC-012).

Two temporary projects with their own identifiers stand for the projects of
the human. GitHub is a fake that must never be asked by the portfolio.
"""

import shutil

import pytest

from factory import shell
from factory.cli import commands
from factory.cli.output import said
from factory.application import overview as overview_view, seams
from helpers.cli_project import CliProject, other_project
from helpers.task_project import TASK

GH = "gh version 2.102.0 (2026-01-01)"


def registered(made, *folders):
    for folder in folders:
        assert made.factory("projects", "add", str(folder)).code == 0


@pytest.fixture
def two(tmp_path, monkeypatch, capsys):
    """trusscalc with a change that waits and an open session; beamcheck with the blocker of a failed verification."""
    from unit.test_session import opened

    for name in ("a", "b"):
        (tmp_path / name).mkdir()
    first = CliProject(tmp_path / "a", monkeypatch, capsys)
    (run,) = opened(first)
    second = CliProject(tmp_path / "b", monkeypatch, capsys, verification="failed", identifier="beamcheck")
    second.to_evidence()
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "a" / "state"))      # one state of the human: where the session key of trusscalc lies
    registered(second, first.project.repo, ".")
    return first, second, run


@pytest.mark.req("FR-178", "FR-141", "FR-163")
def test_portfolio_answers_for_every_registered_project_with_one_inbox_across_them(two):
    first, second, run = two
    answer = second.factory("portfolio", "--json")
    assert answer.code == 0, answer
    data = answer.json["data"]
    trusscalc, beamcheck = data["projects"]
    assert trusscalc["project"]["id"] == "trusscalc" and trusscalc["project"]["folder"] == str(first.project.repo.resolve())
    assert trusscalc["light"]["rule"] == "decision_waiting" and trusscalc["blockers"] == [] and trusscalc["session"]["open"]
    states, change = trusscalc["waiting"]                              # in the order of factory inbox
    assert states["kind"] == "approve_states" and change["kind"] == "approve_change" and change["run"] == run
    assert f'--project "{first.project.repo.resolve()}"' in change["command"]
    assert beamcheck["project"]["id"] == "beamcheck" and beamcheck["light"] == {
        "status": "blocked", "rule": "blocker_open", "text": beamcheck["blockers"][0]["reason"]}
    (blocker,) = beamcheck["blockers"]
    assert blocker["kind"] == "blocker" and blocker in beamcheck["waiting"] and not beamcheck["session"]["open"]
    assert [(item["project"], item["kind"]) for item in data["inbox"]] == [
        ("trusscalc", "approve_states"), ("trusscalc", "approve_change"), ("beamcheck", "approve_states"), ("beamcheck", "blocker")]
    assert data["totals"] == {"projects": 2, "readable": 2, "waiting": 4, "blockers": 1,
                              "by_status": {"blocked": 1, "attention": 1, "ok": 0, "unknown": 0}}
    assert data["errors"] == [] and data["activity"]["total"] == len(data["activity"]["events"]) > 4
    assert {event["project"] for event in data["activity"]["events"]} == {"trusscalc", "beamcheck"}
    assert data["activity"]["events"] == sorted(data["activity"]["events"], key=lambda event: event["at"])
    assert answer.json["next"] == {"command": change["command"]}           # the first change to approve, as factory inbox


@pytest.mark.req("FR-178")
def test_portfolio_text_names_each_project_and_each_item_with_its_project(two):
    first, second, run = two
    answer = second.factory("portfolio")
    assert answer.code == 0, answer
    lines = answer.out.splitlines()
    assert any(line.startswith("trusscalc") and "attention (decision_waiting)" in line and "open" in line for line in lines)
    assert any(line.startswith("beamcheck") and "blocked (blocker_open)" in line for line in lines)
    assert any(line.startswith("trusscalc") and "change to approve" in line and run[-6:] in line for line in lines)
    assert any(line.startswith("beamcheck") and "  blocker  " in line and "factory decide BLK-" in line for line in lines), answer.out
    assert answer.next.startswith("factory approve change ") and f'--project "{first.project.repo.resolve()}"' in answer.next


@pytest.mark.req("FR-178")
def test_the_first_line_of_the_portfolio_names_the_registry_and_no_single_project(two):
    """Finding of VR-018: `portfolio` named the project of config.toml although it spans every registered project."""
    first, second, run = two
    registry_file = second.tmp / "home" / ".factory" / "projects.toml"
    answer = second.factory("portfolio")
    assert answer.code == 0 and answer.project_line == f"projects: all registered projects ({registry_file})", answer
    as_json = second.factory("portfolio", "--json")
    as_json.json
    assert as_json.json_project == {"registry": str(registry_file)}
    assert second.factory("inbox").project_line.startswith(f"project: {second.project.repo.resolve()} (")


@pytest.mark.req("FR-178")
def test_a_project_that_cannot_be_read_is_reported_and_the_others_answer(tmp_path, monkeypatch, capsys):
    made = CliProject(tmp_path, monkeypatch, capsys)
    other = other_project(tmp_path)
    registered(made, ".", other.repo)
    shutil.rmtree(other.repo)
    answer = made.factory("portfolio", "--json")
    data = answer.json["data"]
    assert answer.code == 0 and [project["project"]["id"] for project in data["projects"]] == ["trusscalc"]
    assert data["errors"] == [{"folder": str(other.repo.resolve()), "code": "not_a_project",
                               "text": f"{other.repo.resolve()} is not a project the factory can read: "
                                       f"{other.repo.resolve()} is not a Git repository"}]
    assert data["totals"]["projects"] == 2 and data["totals"]["readable"] == 1
    text = made.factory("portfolio")
    assert text.code == 0 and "cannot be read (not_a_project)" in text.out and "trusscalc" in text.out


@pytest.mark.req("FR-178")
def test_without_a_registered_project_the_portfolio_says_so_and_names_the_command(tmp_path, monkeypatch, capsys):
    made = CliProject(tmp_path, monkeypatch, capsys)
    answer = made.factory("portfolio")
    assert answer.code == 0 and answer.out.startswith("no project is registered in ") and "projects.toml" in answer.out
    assert answer.next == f"register a project:\n  {shell.name()}: factory projects add FOLDER"
    data = made.factory("portfolio", "--json").json["data"]
    assert data["projects"] == [] and data["inbox"] == [] and data["totals"]["projects"] == 0


@pytest.mark.req("FR-178")
def test_the_last_result_of_doctor_and_of_init_is_carried_with_its_time(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(seams, "tool_version", lambda executable, *arguments: GH)
    made = CliProject(tmp_path, monkeypatch, capsys)
    registered(made, ".")
    (entry,) = made.factory("portfolio", "--json").json["data"]["projects"]
    assert entry["setup"] == {"doctor": None, "init": None}

    monkeypatch.setenv("FACTORY_HUMAN_KEY", str(tmp_path / "no-such-key"))
    doctor = made.factory("doctor", "--json")
    assert doctor.code == 3
    at = made.clock.now().strftime("%Y-%m-%dT%H:%M:%SZ")
    (entry,) = made.factory("portfolio", "--json").json["data"]["projects"]
    assert entry["setup"]["doctor"] == {"result": "failed", "at": at, "failed": ["human key present (not read)"]}

    monkeypatch.setenv("FACTORY_HUMAN_KEY", str(made.project.human))
    assert made.factory("doctor").code == 0 and made.factory("init", "--dry-run").code == 0
    (entry,) = made.factory("portfolio", "--json").json["data"]["projects"]
    assert entry["setup"]["doctor"] == {"result": "passed", "at": at, "failed": []}
    assert entry["setup"]["init"] == {"result": "SETUP INCOMPLETE", "at": at, "dry_run": True}
    text = made.factory("portfolio")
    assert said(f"passed {at}") in text.out and said(f"SETUP INCOMPLETE {at}") in text.out


@pytest.mark.req("FR-178", "SR-050")
def test_portfolio_never_calls_github_and_reads_from_the_clone_only(tmp_path, monkeypatch, capsys):
    made = CliProject(tmp_path, monkeypatch, capsys)
    made.to_evidence()
    registered(made, ".")

    def no_github(*arguments, **options):
        raise AssertionError("the portfolio asked GitHub")

    monkeypatch.setattr(seams, "github_of", no_github)
    monkeypatch.setattr("factory.verification.GhCli", no_github)
    calls = len(made.github.calls)
    answer = made.factory("portfolio", "--json", repo=False)
    assert answer.code == 0 and "approve_change" in [item["kind"] for item in answer.json["data"]["projects"][0]["waiting"]]
    assert len(made.github.calls) == calls


@pytest.mark.req("FR-178", "QR-026")
def test_the_overview_of_a_project_is_derived_once_until_its_records_or_its_branches_move(tmp_path, monkeypatch, capsys):
    made = CliProject(tmp_path, monkeypatch, capsys)
    other = other_project(tmp_path)
    registered(made, ".", other.repo)
    derived = []
    overview = overview_view.overview
    monkeypatch.setattr(overview_view, "overview", lambda repo, records, command: derived.append(repo) or overview(repo, records, command))
    assert made.factory("portfolio").code == 0 and len(derived) == 2
    assert made.factory("portfolio").code == 0 and len(derived) == 2
    made.to_evidence(TASK)                                            # new records of trusscalc only
    assert made.factory("portfolio").code == 0 and len(derived) == 3 and derived[-1] == made.project.repo.resolve()
