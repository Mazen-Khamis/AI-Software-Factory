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
from test_merge_rule import COPY, gate

ROOT = Path(__file__).resolve().parents[2]
PACKAGE = ROOT / "src" / "factory"
pytestmark = pytest.mark.req("SR-007")


# The lookup of the factory, the one `merge_rule.py` holds, and the one of the shipped gate script: one rule, the same cases.
LOOKUPS = {"factory.programs": (programs, "program"), "merge_rule": (merge_rule, "_program"), "gate script": (gate, "_program")}


@pytest.fixture(params=LOOKUPS)
def program(request, monkeypatch):
    """Each lookup in turn, as on Windows."""
    module, name = LOOKUPS[request.param]
    monkeypatch.setattr(module, "WINDOWS", True)
    module._find.cache_clear()
    yield getattr(module, name)
    module._find.cache_clear()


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
def test_a_program_in_the_current_folder_is_never_taken(program, folders, monkeypatch, name):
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


def test_a_changed_path_is_searched_again_and_a_changed_folder_is_not(program, folders, monkeypatch, tmp_path):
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


def test_a_batch_file_is_not_taken_for_the_program_unless_somebody_names_it(program, folders, monkeypatch, tmp_path):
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
    """whoami.exe, planted as git.exe, answers with another text; also without the variable, and with the folder in PATH."""
    shutil.copy(Path(os.environ["SYSTEMROOT"]) / "System32" / "whoami.exe", tmp_path / "git.exe")
    monkeypatch.chdir(tmp_path)
    assert merge_rule._git(tmp_path, "--version").stdout.startswith(b"git version")
    assert subprocess.run([programs.program("git"), "--version"], capture_output=True).stdout.startswith(b"git version")
    monkeypatch.delenv("NoDefaultCurrentDirectoryInExePath")
    monkeypatch.setenv("PATH", os.pathsep.join(["", ".", str(tmp_path), os.environ["PATH"]]))
    assert merge_rule._git(tmp_path, "--version").stdout.startswith(b"git version")
    assert not subprocess.run(["git", "--version"], capture_output=True).stdout.startswith(b"git version")     # the defect


@pytest.fixture
def workspace(tmp_path):
    """The workspace of the job with planted programs, and the environment `approval-gate` gives the shipped script."""
    for name in ("git", "gh", "ssh-keygen"):
        (tmp_path / name).write_text('#!/bin/sh\necho planted >> "$PLANTED"\n', encoding="utf-8")
        (tmp_path / name).chmod(0o755)
    env = {**os.environ, "PLANTED": str(tmp_path / "planted.log"), "HEAD_SHA": "4" * 40, "PULL_REQUEST": "7", "DEFAULT_BRANCH": "main",
           "GITHUB_REPOSITORY": "owner/trusscalc", "GITHUB_REPOSITORY_ID": "1", "GITHUB_OUTPUT": "",
           "DEFINITION_SHA": "5" * 40, "REPOSITORY_ID": "1", "RUN_ID": "2", "RUN_ATTEMPT": "1"}

    def job(path, *arguments):
        branch = "owner/topic" if arguments else "task/TASK-0001/RUN"
        done = subprocess.run([sys.executable, str(COPY), *arguments], cwd=tmp_path, env={**env, "PATH": path, "HEAD_REF": branch},
                              capture_output=True, text=True)
        assert not (tmp_path / "planted.log").exists() and "passed for" not in done.stdout, done
        return done
    return job


@pytest.mark.skipif(sys.platform == "win32", reason="the gate runs on Linux; the planted programs are scripts")
def test_the_shipped_gate_script_runs_its_programs_from_path_and_none_of_its_workspace(workspace):
    """As in GitHub Actions: a process of its own, an absolute PATH, here with the workspace before it."""
    done = workspace(os.pathsep.join(["", ".", os.environ["PATH"]]))
    assert done.returncode == 1 and "the default branch cannot be read at HEAD" in done.stdout, done     # the real git answered


@pytest.mark.skipif(sys.platform == "win32", reason="the gate runs on Linux; the planted programs are scripts")
@pytest.mark.parametrize("path", ["", ".", "/nowhere"])
@pytest.mark.parametrize("arguments", [(), ("--owner-verify", "result.json")])
def test_a_missing_program_makes_the_gate_refuse(workspace, tmp_path, path, arguments):
    done = workspace(path, *arguments)
    assert done.returncode == 1 and "git is in no folder of PATH" in done.stderr, done
    assert not (tmp_path / "result.json").exists()


@pytest.mark.parametrize("module", [merge_rule, gate], ids=lambda module: module.__name__)
def test_a_missing_gh_is_an_answer_github_did_not_give_and_a_missing_ssh_keygen_ends_the_check(module, tmp_path, monkeypatch):
    """Without ssh-keygen no policy verifies. Were that a problem of the policy, a rejection of a session would no longer count."""
    monkeypatch.setattr(module, "_show", lambda *a: b"schema: factory/policy/1\nsession: {approves: [change], tasks: all}\n")
    search(monkeypatch, tmp_path)
    with pytest.raises(module.GitHubError, match="could not be run"):
        module.GhCommand("owner/trusscalc", 1, "main").gh_version()
    with pytest.raises(FileNotFoundError, match="ssh-keygen"):
        module._policy(tmp_path, "0" * 40, tmp_path / "signers", ("owner@role-human",))


def test_every_process_of_the_factory_keeps_the_current_folder_out_of_what_it_starts():
    clean = {name: value for name, value in os.environ.items() if name.upper() != "NODEFAULTCURRENTDIRECTORYINEXEPATH"}
    done = subprocess.run([sys.executable, "-c", "import os, factory.merge_rule; print(os.environ['NoDefaultCurrentDirectoryInExePath'])"],
                          env=clean, capture_output=True, text=True)
    assert done.stdout.strip() == "1", done.stderr


# ------------------------------------------------------------ every start uses it

BY_NAME = {"git", "gh", "ssh-keygen", "ssh-add", "ssh", "gitleaks", "docker", "claude", "cmd", "powershell", "taskkill", "netstat"}
# These import nothing of the factory where they start Git; on Windows the variable keeps the current folder out.
ALONE = {"tools/check_protected_files.py": "standard library only, runs in the workflow",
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
    for name in set(ALONE) - {"tools/measure_load.py"}:
        assert re.search(r'^os\.environ\["NoDefaultCurrentDirectoryInExePath"\] = "1"$', (ROOT / name).read_text(encoding="utf-8"), re.M), name
