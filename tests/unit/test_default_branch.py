"""Tests of the local default branch that follows the one of origin (issue #139, W18): `factory pull`, and `plan run`.

The project is the temporary one of the command line tests, with a bare repository as its remote. A merge on GitHub is a
commit on that remote which the clone does not have. Nothing here calls GitHub or a model.
"""

import os
import re
import subprocess
from types import SimpleNamespace

import pytest

from factory.application import config, default_branch, plan_run as looks
from factory.application.context import Context
from helpers.cli_project import CliProject, ROOT, schema
from helpers.task_project import OTHER_TASK, TASK
from test_plan_run import PLAN, project_with_plan

NOTES = "src/trusscalc/notes.py"


@pytest.fixture
def made(tmp_path, monkeypatch, capsys):
    project = CliProject(tmp_path, monkeypatch, capsys)
    project.project.git("checkout", "--quiet", "-f", "main")
    return project


def merged_on_github(made, files=None):
    """A commit on `main` of the remote that the clone does not have, as a merge in the browser leaves it. Returns it."""
    before = made.project.head("main")
    commit = made.project.commit("main", files or {NOTES: b"merged on GitHub\n"})
    made.project.git("push", "--quiet", "origin", f"{commit}:refs/heads/main")
    made.project.git("update-ref", "refs/heads/main", before)
    made.project.git("update-ref", "refs/remotes/origin/main", before)
    return commit


def refused(made, code, exit_code=1):
    answer = made.factory("pull", "--json")
    assert answer.code == exit_code and answer.json["error"]["code"] == code, answer
    assert answer.json["next"], "a named reason names what lifts it"
    return answer.json


@pytest.mark.req("FR-032")
def test_pull_moves_the_local_main_forward_after_a_merge_on_github_and_does_nothing_twice(made):
    """Issue #139, W18."""
    commit = merged_on_github(made)
    answer = made.factory("pull", "--json")
    assert answer.code == 0 and answer.json["outcome"] == "done" and answer.json["data"]["after"] == commit, answer
    assert made.project.head("main") == commit and (made.project.repo / NOTES).read_bytes() == b"merged on GitHub\n"
    assert made.factory("pull", "--json").json["outcome"] == "nothing_to_do"


@pytest.mark.req("FR-032")
def test_a_changed_file_in_the_way_is_a_named_reason_and_stays_as_it_is(made):
    """Issue #139, W18: a dirty tree."""
    merged_on_github(made)
    (made.project.repo / NOTES).parent.mkdir(parents=True, exist_ok=True)
    (made.project.repo / NOTES).write_bytes(b"mine\n")
    before = made.project.head("main")
    assert NOTES in refused(made, "main_dirty")["error"]["text"]
    assert made.project.head("main") == before and (made.project.repo / NOTES).read_bytes() == b"mine\n"


@pytest.mark.req("FR-032")
def test_while_another_branch_is_checked_out_only_the_reference_moves(made):
    """Issue #139, W18: another branch checked out."""
    made.project.git("checkout", "--quiet", "-b", "wp/mine")
    commit = merged_on_github(made)
    assert made.factory("pull").code == 0
    assert made.project.head("main") == commit and not (made.project.repo / NOTES).exists()
    assert made.project.git("symbolic-ref", "--short", "HEAD") == "wp/mine"


@pytest.mark.req("FR-032")
def test_main_checked_out_in_another_worktree_is_a_named_reason(made):
    """Issue #139, W18."""
    made.project.git("checkout", "--quiet", "-b", "wp/mine")
    made.project.git("worktree", "add", "--quiet", str(made.tmp / "beside"), "main")
    merged_on_github(made)
    refused(made, "main_in_another_worktree")


@pytest.mark.req("FR-032")
@pytest.mark.parametrize("behind, code", [(False, "main_ahead"), (True, "main_diverged")])
def test_a_main_with_commits_of_its_own_is_never_merged_or_reset(made, behind, code):
    """Issue #139, W18: a diverged main."""
    if behind:
        merged_on_github(made)
    own = made.project.commit("main", {"notes.md": b"only here\n"})
    refused(made, code)
    assert made.project.head("main") == own


@pytest.mark.req("FR-032")
def test_an_origin_that_does_not_answer_is_a_named_reason_and_an_outage_of_the_platform(made):
    """Issue #139, W18."""
    made.project.git("remote", "set-url", "origin", str(made.tmp / "nowhere.git"))
    refused(made, "origin_unreachable", exit_code=4)


@pytest.mark.req("FR-032")
def test_a_file_another_program_holds_is_found_before_git_moves_anything(made, monkeypatch):
    """Issue #139, W18: on Windows a held file cannot be replaced, and Git would leave files of two commits behind."""
    made.project.commit("main", {NOTES: b"first\n"})
    made.project.git("push", "--quiet", "origin", "main")
    made.project.git("reset", "--quiet", "--hard", "main")
    merged_on_github(made, {NOTES: b"second\n", "another.md": b"new\n"})
    rename = os.rename

    def held(source, target):
        if str(source).endswith("notes.py"):
            raise PermissionError(13, "The process cannot access the file because it is being used by another process")
        rename(source, target)

    monkeypatch.setattr(default_branch.os, "rename", held)
    assert NOTES in refused(made, "main_held")["error"]["text"]
    assert (made.project.repo / NOTES).read_bytes() == b"first\n" and not (made.project.repo / "another.md").exists()
    monkeypatch.setattr(default_branch.os, "rename", rename)
    assert made.factory("pull").code == 0 and (made.project.repo / NOTES).read_bytes() == b"second\n"


@pytest.mark.req("FR-032")
def test_git_asks_nobody_for_a_password_and_ends_in_time(made, monkeypatch):
    """Issue #139, W18: an origin that swallows packets is no answer."""
    def hangs(words, **options):
        assert options["env"]["GIT_TERMINAL_PROMPT"] == "0" and options["stdin"] == subprocess.DEVNULL
        raise subprocess.TimeoutExpired(words, options["timeout"])

    monkeypatch.setattr(default_branch.subprocess, "run", hangs)
    context = Context(config.load(SimpleNamespace(project=str(made.project.repo))))
    assert "no answer within 60 seconds" in default_branch._said(default_branch._git(context, "fetch"))


def plant(made):
    """Hooks and a monitor command in the clone, each writing its name to a file; a hook of references only for main."""
    log = made.tmp / "ran.txt"
    hooks = made.project.repo / ".git" / "hooks"
    hooks.mkdir(exist_ok=True)
    for name in ("post-merge", "post-checkout", "post-index-change", "pre-merge-commit"):
        (hooks / name).write_text(f'#!/bin/sh\necho {name} >> "{log.as_posix()}"\n', encoding="utf-8", newline="\n")
    (hooks / "reference-transaction").write_text(
        f'#!/bin/sh\ngrep -E "refs/(heads|remotes/origin)/main$" >> "{log.as_posix()}"\nexit 0\n', encoding="utf-8", newline="\n")
    monitor = made.tmp / "monitor.sh"
    monitor.write_text(f'#!/bin/sh\necho "fsmonitor of $(ps -ww -o args= -p $PPID)" >> "{log.as_posix()}"\n', encoding="utf-8", newline="\n")
    for path in (*hooks.iterdir(), monitor):
        path.chmod(0o755)
    made.project.git("config", "core.fsmonitor", monitor.as_posix())
    return log


@pytest.mark.req("FR-032", "SR-055")
def test_no_hook_and_no_monitor_command_of_the_clone_runs(made):
    """Issue #139, review of P2: `factory pull` runs without a click, and so would a planted program."""
    log = plant(made)
    merged_on_github(made)
    made.project.git("status")                                              # the traps work
    assert "fsmonitor" in log.read_text() and "refs/heads/main" in log.read_text()
    log.unlink()
    assert made.factory("pull", "--json").json["outcome"] == "done"
    assert not log.exists(), log.read_text()


@pytest.mark.req("FR-182", "SR-055")
def test_no_planted_program_runs_when_a_plan_moves_main(tmp_path, monkeypatch, capsys):
    """Issue #139, review of P2."""
    made = project_with_plan(tmp_path, monkeypatch, capsys)
    made.project.git("checkout", "--quiet", "-f", "main")
    assert made.factory("approve", "change", plan_run(made)["data"]["started"][0]).code == 0
    log = plant(made)
    data = plan_run(made)["data"]
    assert data["merged"] and made.project.head("main") == made.remote_main(), data
    # what is left is the rule of the gate, which reads a diff and is not changed here (the report of P2 names it)
    ran = log.read_text().splitlines() if log.exists() else []
    assert [line for line in ran if " diff-tree --no-renames -r --root --no-commit-id -z " not in line] == []


@pytest.mark.req("SR-053", "SR-055")
def test_git_and_what_it_starts_see_no_key_and_no_credential_of_a_role(made, monkeypatch):
    """Issue #139, review of P2."""
    settings = made.tmp / "home" / ".factory" / "config.toml"
    settings.parent.mkdir(parents=True, exist_ok=True)
    settings.write_text('[roles.reviewer]\nmodel = "m"\nprovider = "openai"\ncredential = "REVIEW_ACCESS"\n', encoding="utf-8")
    monkeypatch.setenv("REVIEW_ACCESS", "a-test-value")
    monkeypatch.setenv("GIT_CONFIG_PARAMETERS", "'core.fsmonitor=nothing'")
    seen = []
    run = subprocess.run
    monkeypatch.setattr(default_branch.subprocess, "run", lambda words, **options: (
        seen.append(options["env"]) if "timeout" in options else None, run(words, **options))[1])
    assert made.factory("pull").code == 0
    assert seen and "PATH" in seen[0]
    for environment in seen:
        assert not [name for name in environment if name.startswith("FACTORY_") or name in ("REVIEW_ACCESS", "GIT_CONFIG_PARAMETERS")]


@pytest.mark.req("FR-032")
def test_after_factory_merge_the_local_main_is_at_the_merge(made):
    """Issue #139, W18: before, the next step was a command to type."""
    run = made.to_evidence()
    assert made.factory("approve", "change", run).code == 0
    merged = made.factory("merge", run)
    assert merged.code == 0 and "git pull" not in merged.next, merged
    assert made.project.head("main") == made.remote_main()


# ---------------------------------------------------------------- plan run

def plan_run(made, code=0):
    answer = made.factory("plan", "run", PLAN, "--json")
    assert answer.code == code, answer
    return answer.json


@pytest.mark.req("FR-182")
def test_a_plan_whose_change_was_merged_on_github_brings_main_up_and_starts_the_next_task(tmp_path, monkeypatch, capsys):
    """Issue #139, W18: before, the local main stayed behind, the start was refused, and the plan ended without a word."""
    made = project_with_plan(tmp_path, monkeypatch, capsys)
    first = plan_run(made)["data"]
    assert first["end"]["code"] == looks.APPROVAL
    run = first["started"][0]
    assert made.factory("approve", "change", run).code == 0
    pull = made.github.pulls[-1]
    made.github.merge_pull_request(pull["number"], pull["head"]["sha"])              # the owner merged it in the browser
    second = plan_run(made)["data"]
    assert [t["phase"] for t in second["tasks"]] == ["merged", "ready_for_review"], second
    assert made.project.head("main") == made.remote_main()


@pytest.mark.req("FR-182")
def test_a_plan_with_an_unreachable_origin_tries_again_says_it_once_and_ends_with_the_reason(tmp_path, monkeypatch, capsys):
    """Issue #139, W18: within bounds."""
    made = project_with_plan(tmp_path, monkeypatch, capsys)
    address = made.project.git("remote", "get-url", "origin")
    made.project.git("remote", "set-url", "origin", str(made.tmp / "nowhere.git"))
    answer = plan_run(made, code=4)
    data = answer["data"]
    assert data["end"]["code"] == "origin_unreachable" == answer["error"]["code"] and data["stopped_by"] == data["end"]["text"]
    assert len([step for step in data["steps"] if "trying again" in step]) == 1 and made.pauses > 2
    assert made.records("workorder") == [] and made.records("blocker") == []

    waits, tries = made.pause, []

    def back_after_two(seconds):
        tries.append(seconds)
        if len(tries) == 2:
            made.project.git("remote", "set-url", "origin", address)
        waits(seconds)

    monkeypatch.setattr("factory.application.seams.sleep", back_after_two)
    made.project.git("remote", "set-url", "origin", str(made.tmp / "nowhere.git"))
    went_on = plan_run(made)["data"]                                                  # a short outage ends nothing
    assert went_on["end"]["code"] == looks.APPROVAL and went_on["started"], went_on


@pytest.mark.req("FR-182")
def test_a_plan_beside_a_diverged_main_starts_nothing_and_ends_with_the_reason(tmp_path, monkeypatch, capsys):
    """Issue #139, W18."""
    made = project_with_plan(tmp_path, monkeypatch, capsys)
    made.project.commit("main", {"notes.md": b"only here\n"})
    answer = plan_run(made, code=1)
    assert answer["data"]["end"]["code"] == "main_ahead" and answer["next"] and made.records("workorder") == []


@pytest.mark.req("FR-182")
def test_a_short_loss_of_the_agent_platform_is_no_blocker(tmp_path, monkeypatch, capsys):
    """Issue #139, W18: before, one unanswered question wrote the blocker `status_unknown`, which only a human lifts."""
    made = project_with_plan(tmp_path, monkeypatch, capsys)
    made.adapter.default_scenario = "lost"
    waits, tries = made.pause, []

    def back_after_two(seconds):
        tries.append(seconds)
        if len(tries) == 3:
            made.adapter.restore_connection(made.run_id())
        waits(seconds)

    monkeypatch.setattr("factory.application.seams.sleep", back_after_two)
    data = plan_run(made)["data"]
    assert made.records("blocker") == [] and data["end"]["code"] == looks.APPROVAL, data


@pytest.mark.req("FR-182")
def test_every_end_of_a_plan_is_one_of_the_codes_of_the_specification(tmp_path, monkeypatch, capsys):
    """Issue #139: no silent end; a finished plan says so."""
    made = project_with_plan(tmp_path, monkeypatch, capsys)
    for _ in (TASK, OTHER_TASK):
        assert made.factory("approve", "change", plan_run(made)["data"]["started"][-1]).code == 0
    done = plan_run(made)
    assert done["data"]["end"]["code"] == looks.FINISHED and done["data"]["stopped_by"] is None
    named = {looks.FINISHED, looks.PAUSED, looks.BLOCKED, looks.BUDGET, looks.APPROVAL, looks.WAITS, looks.REVIEW_FAILED, looks.START_REFUSED,
             looks.MERGE_REFUSED, looks.NO_GITHUB, looks.NOT_OPEN, default_branch.UNREACHABLE, default_branch.HELD, default_branch.DIRTY,
             default_branch.AHEAD, default_branch.DIVERGED, default_branch.ELSEWHERE}
    text = (ROOT / "docs" / "03-architecture" / "spec" / "command-line.md").read_text(encoding="utf-8")
    section = text.split("### 4.4 ")[1].split("### 4.5 ")[0]
    rows = [line.split("|")[1] for line in section.splitlines() if line.startswith("| `")]
    assert {code for row in rows for code in re.findall(r"`(\w+)`", row)} == named
    assert set(schema("plan run")["anyOf"][0]["properties"]["end"]["properties"]["code"]["enum"]) == named
