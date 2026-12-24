"""The built package carries the frontend, the fixtures and the schemas of the records, and works without a checkout.

A newcomer installs the package and starts `factory serve --mock`; nothing else may be needed: no project, no key,
no configuration. A package installed without `-e` must also check the records of a project (FR-007). The package
is built here as pip builds it, from a copy of the sources, without the network.
"""

import json
import os
import shutil
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

import pytest

from helpers.cli_project import REPO, CliProject

pytestmark = pytest.mark.support

ROOT = Path(__file__).resolve().parents[2]
FRONTEND = ROOT / "src" / "factory" / "center" / "next" / "dist"
FIXTURES = ROOT / "docs" / "03-architecture" / "spec" / "command-center" / "fixtures"
SCHEMAS = ROOT / "schemas"
ROUTES = ("/v0/overview", "/v0/inbox", "/v0/projects/trusscalc", "/v0/projects/trusscalc/chains/REQ-0001",
          "/v0/projects/trusscalc/graph", "/v0/projects/trusscalc/workflow")


def files_under(folder):
    return sorted(path.relative_to(folder).as_posix() for path in folder.rglob("*") if path.is_file() and "__pycache__" not in path.parts)


@pytest.fixture(scope="module")
def wheel(tmp_path_factory):
    """The wheel of the package, built from a copy so that the build leaves nothing in the checkout."""
    folder = tmp_path_factory.mktemp("package")
    source = folder / "source"
    shutil.copytree(ROOT / "src", source / "src", ignore=shutil.ignore_patterns("__pycache__", "*.egg-info"))
    shutil.copytree(FIXTURES, source / FIXTURES.relative_to(ROOT))
    shutil.copytree(SCHEMAS, source / "schemas")
    shutil.copy(ROOT / "pyproject.toml", source)
    built = subprocess.run([sys.executable, "-m", "pip", "wheel", "--quiet", "--no-deps", "--no-build-isolation", "--no-index",
                            "--wheel-dir", str(folder), str(source)], capture_output=True, text=True)
    assert built.returncode == 0, built.stderr[-2000:]
    (made,) = folder.glob("*.whl")
    return made


def test_the_built_package_holds_every_file_of_the_frontend_every_fixture_and_every_record_schema(wheel):
    names = set(zipfile.ZipFile(wheel).namelist())
    missing = [name for name in files_under(FRONTEND) if f"factory/center/next/dist/{name}" not in names]
    missing += ["tokens.css"] if "factory/center/tokens.css" not in names else []
    missing += [name for name in files_under(FIXTURES) if f"factory/center/fixtures/{name}" not in names]
    missing += [file.name for file in SCHEMAS.glob("*.schema.json") if f"factory/schemas/{file.name}" not in names]
    missing += [name for name in ("factory/center/assistant-provider.json", "factory/model-prices.json") if name not in names]
    assert not missing, f"not in the package; see package-data in pyproject.toml: {missing}"


def free_port():
    with socket.socket() as found:
        found.bind(("127.0.0.1", 0))
        return found.getsockname()[1]


def get(address, path, tries=1):
    for attempt in range(tries):
        try:
            with urllib.request.urlopen(address + path, timeout=10) as answer:
                return answer.status, answer.read()
        except urllib.error.HTTPError as exc:
            return exc.code, exc.read()
        except OSError:
            if attempt + 1 == tries:
                raise
            time.sleep(0.25)


def test_the_installed_package_serves_every_screen_of_the_mock_without_a_project_or_a_key(wheel, tmp_path):
    site, empty = tmp_path / "site", tmp_path / "empty"
    zipfile.ZipFile(wheel).extractall(site)
    empty.mkdir()
    # Only the unpacked package and what it depends on: no project, no key, no configuration, no variable of the factory.
    env = {"PYTHONPATH": str(site), "HOME": str(empty), "USERPROFILE": str(empty), "XDG_STATE_HOME": str(empty / "state"),
           "PATH": os.environ.get("PATH", ""), "SYSTEMROOT": os.environ.get("SYSTEMROOT", "")}
    where = subprocess.run([sys.executable, "-c", "import factory; print(factory.__file__)"], cwd=empty, env=env,
                           capture_output=True, text=True).stdout.strip()
    assert Path(where).is_relative_to(site), f"the package under test is not the built one: {where}"
    port = free_port()
    server = subprocess.Popen([sys.executable, "-m", "factory.cli", "serve", "--mock", "--port", str(port)], cwd=empty, env=env,
                              stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    try:
        address = f"http://127.0.0.1:{port}"
        assert get(address, "/", tries=60)[0] == 200 and get(address, "/tokens.css")[0] == 200
        assert get(address, "/next")[0] == 200                                       # followed to / by urllib
        for asset in (FRONTEND / "assets").iterdir():
            assert get(address, "/assets/" + asset.name) == get(address, "/next/assets/" + asset.name) == (200, asset.read_bytes())
        assert get(address, "/next/package.json")[0] == 404
        for route in ROUTES:
            status, body = get(address, route)
            assert status == 200 and json.loads(body)["derived"]["source"] == "mock", route
    finally:
        server.terminate()
        server.wait(timeout=10)


def answer_of(command, **options):
    done = subprocess.run([str(part) for part in command], capture_output=True, text=True, **options)
    assert done.returncode == 0, done.stdout[-2000:] + done.stderr[-2000:]
    return done.stdout.strip()


@pytest.fixture
def installed(wheel, tmp_path):
    """The Python of a new virtual environment that holds the built package, installed without `-e`."""
    venv = tmp_path / "venv"
    answer_of([sys.executable, "-m", "venv", venv])
    python = venv / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    answer_of([python, "-m", "pip", "install", "--quiet", "--no-index", "--no-deps", wheel])
    # Without the network pip cannot fetch what the factory depends on. Those packages are taken from the environment
    # of the tests, placed behind the folder of the new environment, so that `factory` itself is the installed one.
    own = Path(answer_of([python, "-c", "import sysconfig; print(sysconfig.get_paths()['purelib'])"]))
    (own / "dependencies.pth").write_text("\n".join(path for path in sys.path if path.endswith("site-packages")) + "\n", encoding="utf-8")
    return python


def test_a_package_installed_without_e_checks_the_signed_records_of_a_project(installed, tmp_path, monkeypatch, capsys):
    """Backlog B-18: the schemas of the records come with the package, so a plain install reads a project (FR-007)."""
    (tmp_path / "made").mkdir()
    made = CliProject(tmp_path / "made", monkeypatch, capsys)
    run = made.to_evidence()
    empty = tmp_path / "empty"
    empty.mkdir()
    # No checkout, no key, no configuration and no variable of the factory: only the installed package and the project.
    env = {"HOME": str(empty), "USERPROFILE": str(empty), "XDG_STATE_HOME": str(empty / "state"),
           "PATH": os.environ.get("PATH", ""), "SYSTEMROOT": os.environ.get("SYSTEMROOT", "")}
    where = answer_of([installed, "-c", "import factory.records as r; print(r.__file__); print(r.SCHEMA_DIR)"], cwd=empty, env=env)
    assert all(Path(line).is_relative_to(installed.parents[1]) for line in where.splitlines()), where

    inbox = json.loads(answer_of([installed, "-m", "factory.cli", "inbox", "--json", "--project", made.project.repo, "--repo", REPO],
                                 cwd=empty, env=env))

    assert inbox["outcome"] == "done", inbox
    assert run in json.dumps(inbox["data"]), "the change of the run waits for the human, as its signed records say"
