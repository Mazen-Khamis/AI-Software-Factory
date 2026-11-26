"""The minimal project that the owner copies into the integration repository is itself checked here."""

import os
import re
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
    assert len(files) == len(FILES) + 4          # the two workflows, the script of the verification and the gate script
    for file in files:
        raw = file.read_bytes()
        raw.decode("utf-8")
        assert not raw.startswith(BOM), file
        assert CARRIAGE_RETURN not in raw, file
    attributes = (ROOT / ".gitattributes").read_text(encoding="utf-8")
    assert "tests/integration/project/** text eol=lf" in attributes
    assert "src/factory/project_files/** text eol=lf" in attributes


# ---------------------------------------------------- the scripts of the guide

GUIDE = ROOT / "docs" / "04-engineering-process" / "integration-setup.md"


def guide_scripts():
    """The Python blocks of the guide, by the file name in their first line."""
    text = GUIDE.read_text(encoding="utf-8").replace("\r\n", "\n")
    blocks = re.findall(r"```python\n(.*?)\n```", text, flags=re.S)
    return {block.split()[1]: block for block in blocks}


@pytest.mark.support
def test_scripts_of_the_guide_are_valid_python():
    scripts = guide_scripts()
    assert sorted(scripts) == ["approve.py", "approve_change.py", "decide.py", "forge_evidence.py", "merge.py",
                               "reject_change.py", "run_task.py"]
    for name, code in scripts.items():
        compile(code, name, "exec")


@pytest.mark.req("FR-066")
def test_decide_script_of_the_guide_writes_a_decision_signed_with_the_key_it_is_given(tmp_path):
    """Run as the owner runs it, with a throwaway human key, in a project that has one open blocker."""
    from helpers.packages import add_remote, remote_refs
    from helpers.records_project import PATHS, Project

    project = Project(tmp_path)
    remote = add_remote(project)
    project.add("blocker.yaml")
    project.git("push", "--quiet", "origin", "refs/heads/factory-records:refs/heads/factory-records")
    blocker = "BLK-20261124T204000Z-4a5b6c"
    script = tmp_path / "decide.py"
    script.write_text(guide_scripts()["decide.py"], encoding="utf-8")

    def decide(*args):
        return subprocess.run([sys.executable, str(script), *map(str, args)], cwd=project.repo, capture_output=True,
                              text=True, env={**os.environ, "XDG_STATE_HOME": str(tmp_path / "state")})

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
