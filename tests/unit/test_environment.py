"""Tests of the packages of the development environment (development workflow, section 6).

Finding of stage A: the devcontainer installed the project when it was created
and never again. A container made before `rich` became a dependency failed
four tests of the command line with "No module named 'rich'" (finding O-11).
Now `tools/check_packages.py` compares an environment with `pyproject.toml`,
and the container runs it at every start and installs the project again only
if it finds a difference.
"""

import importlib.util
import re
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
INSTALL = 'python -m pip install -e ".[dev]"'


def load_check():
    spec = importlib.util.spec_from_file_location("check_packages_for_test", ROOT / "tools" / "check_packages.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


check_packages = load_check()


@pytest.mark.req("IR-043")
def test_this_environment_has_the_packages_pyproject_names_with_the_development_packages():
    """One failure that says what to install, instead of the failures of whatever needed the package."""
    assert check_packages.problems() == [], f"run: {INSTALL}"


@pytest.mark.req("IR-043")
def test_devcontainer_starts_with_an_init_process_to_reap_orphaned_git_processes():
    text = (ROOT / ".devcontainer" / "devcontainer.json").read_text(encoding="utf-8")
    assert re.search(r'^\s*"runArgs": \[.*"--init".*\]', text, re.MULTILINE)


@pytest.mark.req("IR-043")
def test_devcontainer_installs_the_project_with_its_development_packages_when_made_and_at_every_start():
    text = (ROOT / ".devcontainer" / "devcontainer.json").read_text(encoding="utf-8")
    created = re.search(r'^\s*"postCreateCommand": "(.*)",?$', text, re.MULTILINE).group(1)
    started = re.search(r'^\s*"postStartCommand": "(.*)",?$', text, re.MULTILINE).group(1)
    for command in (created, started):
        assert '/home/vscode/.venv/bin/python -m pip install' in command and r'-e \".[dev]\"' in command
    # At a start: check first, install only if the check finds a difference, and check the environment in any case.
    # So a start without network works while nothing is missing (decision of the owner, 30 Nov 2026).
    compare, rest = started.split(" || ", 1)
    install, check_all = rest.split("; ", 1)
    assert compare == "/home/vscode/.venv/bin/python tools/check_packages.py >/dev/null 2>&1"
    assert install.startswith("/home/vscode/.venv/bin/python -m pip install") and "&&" not in started
    assert check_all == "bash tools/check_devcontainer.sh"
    check = (ROOT / "tools" / "check_devcontainer.sh").read_text(encoding="utf-8")
    assert 'check_packages.py' in check and INSTALL.replace('"', '\\"') in check
    ci = (ROOT / ".github" / "workflows" / "tests.yml").read_text(encoding="utf-8")
    assert "devcontainers/ci@" in ci and "pip install" not in ci.split("devcontainers/ci@")[1]   # CI installs nothing of its own
    assert INSTALL in (ROOT / "docs" / "04-engineering-process" / "development-workflow.md").read_text(encoding="utf-8")


@pytest.mark.support
def test_check_names_a_missing_package_a_wrong_version_and_an_installation_older_than_pyproject(tmp_path):
    name, requirements = check_packages.named()
    assert name == "ai-software-factory" and any(text.startswith("pytest") for text in requirements)
    assert any(text.startswith("rich==") for text in requirements)

    other = tmp_path / "pyproject.toml"
    other.write_text('[project]\nname = "ai-software-factory"\n'
                     'dependencies = ["pyyaml>=6", "rich==0.0.1", "no-such-package-of-the-factory>=1"]\n'
                     '[project.optional-dependencies]\ndev = ["pytest>=8", "pytest>=9999; python_version < \'3\'"]\n',
                     encoding="utf-8")
    found = check_packages.problems(other)
    assert len(found) == 3, found
    assert re.fullmatch(r"rich is \S+; pyproject.toml names rich==0.0.1", found[0])
    assert found[1] == "no-such-package-of-the-factory is not installed; pyproject.toml names no-such-package-of-the-factory>=1"
    assert found[2].startswith("the project ai-software-factory was installed before pyproject.toml named rich==0.0.1, no-such-package")

    other.write_text('[project]\nname = "not-installed-project-of-the-factory"\n', encoding="utf-8")
    assert check_packages.problems(other) == ["the project not-installed-project-of-the-factory is not installed in this environment"]


@pytest.mark.support
def test_check_run_as_the_devcontainer_runs_it_prints_ok_and_ends_with_zero():
    done = subprocess.run([sys.executable, str(ROOT / "tools" / "check_packages.py")], capture_output=True, text=True)
    assert (done.returncode, done.stdout.strip(), done.stderr) == (0, "ok", "")
