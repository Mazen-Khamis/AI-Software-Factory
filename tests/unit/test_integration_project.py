"""The minimal project that the owner copies into the integration repository is itself checked here."""

import os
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
    assert len(files) == len(FILES) + 2
    for file in files:
        raw = file.read_bytes()
        raw.decode("utf-8")
        assert not raw.startswith(BOM), file
        assert CARRIAGE_RETURN not in raw, file
    attributes = (ROOT / ".gitattributes").read_text(encoding="utf-8")
    assert "tests/integration/project/** text eol=lf" in attributes
    assert "src/factory/project_files/** text eol=lf" in attributes
