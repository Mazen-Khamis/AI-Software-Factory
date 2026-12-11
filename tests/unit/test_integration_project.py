"""The minimal project that the owner copies into the integration repository is itself checked here."""

import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from factory.records import load_record

ROOT = Path(__file__).resolve().parents[2]
PROJECT = ROOT / "tests" / "integration" / "project"
SHIPPED = ROOT / "src" / "factory" / "project_files"
BOM = bytes([0xEF, 0xBB, 0xBF])
CARRIAGE_RETURN = bytes([13])
FILES = [".factory/frame.yaml", "pyproject.toml", "requirements/REQ-0001.yaml", "src/hello/__init__.py",
         "tasks/TASK-0001.yaml", "tests/acceptance/test_hello.py"]


@pytest.mark.support
def test_project_has_exactly_the_files_the_setup_guide_names():
    found = sorted(p.relative_to(PROJECT).as_posix() for p in PROJECT.rglob("*")
                   if p.is_file() and "__pycache__" not in p.parts and ".pytest_cache" not in p.parts)
    assert found == FILES
    guide = (ROOT / "docs" / "04-engineering-process" / "integration-setup.md").read_text(encoding="utf-8")
    for file in FILES + [".github/workflows/verify-trusted.yml", ".factory/verify/make_result.py"]:
        assert file in guide, file


@pytest.mark.support
def test_artifacts_of_the_project_conform_and_fit_together():
    frame = load_record(PROJECT / ".factory" / "frame.yaml")
    requirement = load_record(PROJECT / "requirements" / "REQ-0001.yaml")
    task = load_record(PROJECT / "tasks" / "TASK-0001.yaml")
    assert (frame["agent"], frame["confidentiality"]) == ("test", "open")
    assert task["requirement"] == requirement["id"] == "REQ-0001"
    assert task["allowed_paths"] == ["src/hello/"]
    for path in task["acceptance_tests"] + task["test_support"]:
        assert (PROJECT / path).is_file()


@pytest.mark.support
def test_acceptance_test_of_the_project_passes_against_the_project(tmp_path):
    result = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "--rootdir", str(PROJECT),
         "-c", str(PROJECT / "pyproject.toml"), str(PROJECT / "tests" / "acceptance" / "test_hello.py")],
        cwd=PROJECT, capture_output=True, text=True, env={**os.environ, "PYTHONPATH": str(PROJECT / "src")})
    assert result.returncode == 0, result.stdout + result.stderr
    assert "1 passed" in result.stdout


@pytest.mark.support
def test_files_for_the_integration_repository_are_utf8_without_bom_and_lf():
    """`.gitattributes` keeps these files at LF on every checkout, so the files themselves are read."""
    files = [p for folder in (PROJECT, SHIPPED) for p in folder.rglob("*")
             if p.is_file() and "__pycache__" not in p.parts and ".pytest_cache" not in p.parts]
    # shipped: the four workflows, the script of the verification, the gate script, the scripts of the agent job and
    # of the drafting job, and the two lock files of the agent job
    assert len(files) == len(FILES) + 10
    for file in files:
        raw = file.read_bytes()
        raw.decode("utf-8")
        assert not raw.startswith(BOM), file
        assert CARRIAGE_RETURN not in raw, file
    attributes = (ROOT / ".gitattributes").read_text(encoding="utf-8")
    assert "tests/integration/project/** text eol=lf" in attributes
    assert "src/factory/project_files/** text eol=lf" in attributes


# --------------------------------------- the project for real runs of the agent

AGENT_PROJECT = ROOT / "tests" / "integration" / "project-agent"


@pytest.mark.support
def test_agent_project_conforms_and_its_tasks_cause_what_the_real_run_tests_need():
    """Work package 11: a project whose frame names `claude-code`, with one task per situation of the tests."""
    frame = load_record(AGENT_PROJECT / ".factory" / "frame.yaml")
    assert (frame["agent"], frame["confidentiality"]) == ("claude-code", "open")
    tasks = {path.stem: load_record(path) for path in sorted((AGENT_PROJECT / "tasks").glob("*.yaml"))}
    assert sorted(tasks) == ["TASK-0001", "TASK-0002", "TASK-0003", "TASK-0004"]
    model = re.compile(r"claude-[a-z0-9.-]{1,60}")
    for name, task in tasks.items():
        assert task["id"] == name and task["requirement"] == load_record(AGENT_PROJECT / "requirements" / "REQ-0001.yaml")["id"]
        assert task["allowed_paths"] == ["src/hello/"] and model.fullmatch(task["model"]), name
        for path in task["acceptance_tests"] + task["test_support"]:
            assert (AGENT_PROJECT / path).is_file()
    assert tasks["TASK-0002"]["limits"]["time_minutes"] == 1                 # CT-07: a time limit of one minute
    assert tasks["TASK-0004"]["limits"]["turns"] == 1                        # the turn limit
    assert tasks["TASK-0003"]["model"] != tasks["TASK-0001"]["model"]        # MP-06: a model no plan has
    files = [p for p in AGENT_PROJECT.rglob("*") if p.is_file() and "__pycache__" not in p.parts and ".pytest_cache" not in p.parts]
    assert len(files) == 9
    for file in files:
        raw = file.read_bytes()
        assert not raw.startswith(BOM) and CARRIAGE_RETURN not in raw, file
    assert "tests/integration/project-agent/** text eol=lf" in (ROOT / ".gitattributes").read_text(encoding="utf-8")


@pytest.mark.support
def test_acceptance_test_of_the_agent_project_fails_before_the_task_and_passes_after_it(tmp_path):
    """The task asks for `farewell`; the test of it fails on the project as it is, and passes once the function exists."""
    import shutil
    project = tmp_path / "project"
    shutil.copytree(AGENT_PROJECT, project, ignore=shutil.ignore_patterns("__pycache__", ".pytest_cache"))

    def run():
        return subprocess.run(
            [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "--rootdir", str(project),
             "-c", str(project / "pyproject.toml"), str(project / "tests" / "acceptance" / "test_hello.py")],
            cwd=project, capture_output=True, text=True, env={**os.environ, "PYTHONPATH": str(project / "src")})

    before = run()
    assert before.returncode != 0 and "1 failed, 1 passed" in before.stdout
    source = project / "src" / "hello" / "__init__.py"
    source.write_text(source.read_text(encoding="utf-8") + '\n\ndef farewell() -> str:\n    return "Goodbye from the agent project"\n',
                      encoding="utf-8", newline="\n")
    after = run()
    assert after.returncode == 0 and "2 passed" in after.stdout, after.stdout + after.stderr


# ------------------------------------------------- the scripts of the owner

OWNER = ROOT / "tools" / "owner"


@pytest.mark.req("FR-066")
def test_decide_script_of_the_owner_writes_a_decision_signed_with_the_key_it_is_given(tmp_path):
    """Run as the owner runs it, with a throwaway human key, in a project that has one open blocker."""
    from helpers.packages import add_remote, remote_refs
    from helpers.records_project import PATHS, Project

    project = Project(tmp_path)
    remote = add_remote(project)
    project.add("blocker.yaml")
    project.git("push", "--quiet", "origin", "refs/heads/factory-records:refs/heads/factory-records")
    blocker = "BLK-20261124T204000Z-4a5b6c"
    # The scripts with a key run only from a clean checkout of main that the Python environment takes the
    # factory from. These tests run on a work branch, so the script runs from such a checkout made here:
    # the scripts and the package of this working copy, committed on a branch main of their own.
    released = tmp_path / "released"
    ignore = shutil.ignore_patterns("__pycache__", "*.bat")
    shutil.copytree(OWNER, released / "tools" / "owner", ignore=ignore)
    shutil.copytree(ROOT / "src" / "factory", released / "src" / "factory", ignore=ignore)
    shutil.copytree(ROOT / "schemas", released / "schemas")          # the package reads its schemas from there
    (released / ".gitignore").write_bytes(b"__pycache__/\n")
    for command in (["init", "-q", "-b", "main"], ["add", "-A"],
                    ["-c", "user.name=test", "-c", "user.email=test@example.invalid", "-c", "commit.gpgsign=false",
                     "commit", "-q", "-m", "the released state"]):
        subprocess.run(["git", "-C", str(released), *command], check=True, capture_output=True)
    script = released / "tools" / "owner" / "decide.py"
    environment = {**os.environ, "XDG_STATE_HOME": str(tmp_path / "state"), "PYTHONPATH": str(released / "src")}

    def decide(*args):
        return subprocess.run([sys.executable, str(script), *map(str, args)], cwd=project.repo, capture_output=True,
                              text=True, env=environment)

    # from a checkout that is not on main, the script stops before it reads anything
    subprocess.run(["git", "-C", str(released), "checkout", "-q", "-b", "wp/some-work"], check=True, capture_output=True)
    stopped = decide(project.human, blocker, "retry", "From a work branch.")
    assert stopped.returncode != 0 and "REFUSED" in stopped.stderr and "not on main" in stopped.stderr
    assert project.records.read_records()[-1].kind == "blocker"
    subprocess.run(["git", "-C", str(released), "checkout", "-q", "main"], check=True, capture_output=True)

    assert "must be retry or abandon" in decide(project.human, blocker, "maybe", "x").stderr
    assert "no blocker" in decide(project.human, "BLK-20261124T204000Z-ffffff", "retry", "x").stderr
    refused = decide(project.factory, blocker, "retry", "Signed with the wrong key.")       # the recording key
    assert refused.returncode != 0 and "WriteRefused" in refused.stderr
    assert project.records.read_records()[-1].kind == "blocker"                              # nothing was written

    done = decide(project.human, blocker, "retry", "The cause is removed; start once more.")
    assert done.returncode == 0, done.stderr
    assert "blocker: status_unknown" in done.stdout and "decided in commit" in done.stdout
    blocker_record, decision = project.records.read_records()
    assert (decision.kind, decision.signer) == ("decision", "owner@role-human")
    assert decision.data["blocker"] == blocker and decision.data["decision"] == "retry"
    assert decision.data["reason"] == "The cause is removed; start once more."
    assert blocker_record.path == PATHS["blocker.yaml"]                                      # the blocker is unchanged
    assert remote_refs(remote)["refs/heads/factory-records"] == project.head()               # and it is pushed
    assert "has a decision already" in decide(project.human, blocker, "abandon", "x").stderr
