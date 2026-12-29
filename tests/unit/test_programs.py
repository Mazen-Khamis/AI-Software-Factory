"""Where a program the factory starts is looked for (issue #184): on PATH, never in the current folder."""

import ast
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from factory import merge_rule, programs, records
from factory.application.answer import translate
from factory.programs import program

ROOT = Path(__file__).resolve().parents[2]
PACKAGE = ROOT / "src" / "factory"
pytestmark = pytest.mark.req("SR-007")


@pytest.fixture
def folders(tmp_path, monkeypatch):
    """Windows, a project with planted programs as the current folder, and a folder with the real ones."""
    project, installed = tmp_path / "project", tmp_path / "installed"
    for folder in (project, installed):
        folder.mkdir()
        for name in ("git.exe", "gh.exe"):
            plant(folder / name)
    monkeypatch.setattr(programs, "WINDOWS", True)
    monkeypatch.chdir(project)
    return project, installed


def plant(file):
    file.write_bytes(b"")
    file.chmod(0o755)


def search(monkeypatch, *entries):
    monkeypatch.setenv("PATH", os.pathsep.join(map(str, entries)))


@pytest.mark.parametrize("name", ["git", "gh"])
def test_a_program_in_the_current_folder_is_never_taken(folders, monkeypatch, name):
    project, installed = folders
    for here in ("", ".", os.path.join("..", "project"), project, f"{project}{os.sep}"):
        search(monkeypatch, here, installed)
        assert program(name) == str(installed / f"{name}.exe"), here


def test_with_none_on_path_nothing_is_started_and_the_answer_names_the_missing_tool(folders, monkeypatch):
    search(monkeypatch, "", ".", folders[0])
    monkeypatch.setattr(subprocess, "Popen", lambda *a, **k: pytest.fail("a program was started"))
    with pytest.raises(FileNotFoundError) as missing:
        records.state_of(folders[0], "HEAD", ["requirements/FR-001.md"])
    answer = translate(missing.value)
    assert (answer.outcome, answer.code) == ("environment", "tool_missing")
    assert "git.exe is in no folder of PATH; the current folder" in answer.text


def test_a_changed_path_is_searched_again_and_a_changed_folder_is_not(folders, monkeypatch, tmp_path):
    project, installed = folders
    search(monkeypatch, installed)
    first = program("git")
    monkeypatch.chdir(installed)
    assert program("git") == first == str(installed / "git.exe")
    monkeypatch.chdir(project)
    other = tmp_path / "other"
    other.mkdir()
    plant(other / "git.exe")
    search(monkeypatch, other, installed)
    assert program("git") == str(other / "git.exe")


def test_a_batch_file_is_not_taken_for_the_program_unless_somebody_names_it(folders, monkeypatch, tmp_path):
    scripts = tmp_path / "scripts"
    scripts.mkdir()
    plant(scripts / "gh.cmd")
    search(monkeypatch, scripts, folders[1])
    assert program("gh") == str(folders[1] / "gh.exe")
    assert program("gh.cmd") == str(scripts / "gh.cmd")
    named = str(scripts / "gh.cmd")                      # --gh or FACTORY_GH with a folder: the choice of the user
    assert program(named) == named


@pytest.mark.skipif(sys.platform != "win32", reason="how Windows itself looks for a program")
def test_on_windows_a_bare_name_in_a_process_of_the_factory_does_not_run_the_planted_program(tmp_path, monkeypatch):
    """`merge_rule.py` starts `git` by its bare name; whoami.exe, planted as git.exe, answers with another text."""
    shutil.copy(Path(os.environ["SYSTEMROOT"]) / "System32" / "whoami.exe", tmp_path / "git.exe")
    monkeypatch.chdir(tmp_path)
    assert merge_rule._git(tmp_path, "--version").stdout.startswith(b"git version")
    assert subprocess.run([program("git"), "--version"], capture_output=True).stdout.startswith(b"git version")
    monkeypatch.delenv("NoDefaultCurrentDirectoryInExePath")                        # the defect: what Windows does without it
    assert not merge_rule._git(tmp_path, "--version").stdout.startswith(b"git version")


def test_every_process_of_the_factory_keeps_the_current_folder_out_of_what_it_starts():
    clean = {name: value for name, value in os.environ.items() if name.upper() != "NODEFAULTCURRENTDIRECTORYINEXEPATH"}
    done = subprocess.run([sys.executable, "-c", "import os, factory.merge_rule; print(os.environ['NoDefaultCurrentDirectoryInExePath'])"],
                          env=clean, capture_output=True, text=True)
    assert done.stdout.strip() == "1", done.stderr


# ------------------------------------------------------------ every start uses it

BY_NAME = {"git", "gh", "ssh-keygen", "ssh-add", "ssh", "gitleaks", "docker", "claude", "cmd", "powershell", "taskkill", "netstat"}
# These import nothing of the factory where they start Git; on Windows the variable keeps the current folder out.
ALONE = {"src/factory/merge_rule.py": "shipped to projects (ADR-0008)",
         "tools/check_protected_files.py": "standard library only, runs in the workflow",
         "tools/owner/common.py": "checks the checkout before anything of the package is imported",
         "tools/measure_load.py": "imports the factory first, and counts programs through PATH"}


def bare_starts(source):
    """The lists in a source text that begin with a program by its name: the command of a start."""
    first = [node.elts[0] for node in ast.walk(ast.parse(source)) if isinstance(node, ast.List) and len(node.elts) > 1]
    return [f"line {word.lineno}" for word in first
            if isinstance(word, ast.Constant) and word.value in BY_NAME or ast.unparse(word) == "self.executable"]


def test_no_file_starts_a_program_by_its_bare_name():
    assert bare_starts('run(["git", "-C", x])\nrun([self.executable, *args])\nrun([program("git"), "-C", x])') == ["line 1", "line 2"]
    files = [file for file in [*PACKAGE.rglob("*.py"), *(ROOT / "tools").rglob("*.py")] if "project_files" not in file.parts]
    found = {file.relative_to(ROOT).as_posix(): bare_starts(file.read_text(encoding="utf-8")) for file in files}
    assert {name for name, starts in found.items() if starts} == set(ALONE)
    for name in set(ALONE) - {"src/factory/merge_rule.py", "tools/measure_load.py"}:
        assert re.search(r'^os\.environ\["NoDefaultCurrentDirectoryInExePath"\] = "1"$', (ROOT / name).read_text(encoding="utf-8"), re.M), name
