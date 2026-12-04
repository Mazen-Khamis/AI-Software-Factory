"""The built package carries the frontend and the fixtures, and serves the mock mode without a checkout.

A newcomer installs the package and starts `factory serve --mock`; nothing else may be needed: no project, no key,
no configuration. The package is built here as pip builds it, from a copy of the sources, without the network.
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

pytestmark = pytest.mark.support

ROOT = Path(__file__).resolve().parents[2]
STATIC = ROOT / "src" / "factory" / "center" / "static"
FIXTURES = ROOT / "docs" / "03-architecture" / "spec" / "command-center" / "fixtures"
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
    shutil.copy(ROOT / "pyproject.toml", source)
    built = subprocess.run([sys.executable, "-m", "pip", "wheel", "--quiet", "--no-deps", "--no-build-isolation", "--no-index",
                            "--wheel-dir", str(folder), str(source)], capture_output=True, text=True)
    assert built.returncode == 0, built.stderr[-2000:]
    (made,) = folder.glob("*.whl")
    return made


def test_the_built_package_holds_every_file_of_the_frontend_and_every_fixture(wheel):
    names = set(zipfile.ZipFile(wheel).namelist())
    missing = [name for name in files_under(STATIC) if f"factory/center/static/{name}" not in names]
    missing += [name for name in files_under(FIXTURES) if f"factory/center/fixtures/{name}" not in names]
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
        assert get(address, "/", tries=60)[0] == 200
        not_served = [name for name in files_under(STATIC) if get(address, "/" + name)[0] != 200]
        assert not not_served, f"files of the frontend the installed package does not serve: {not_served}"
        for route in ROUTES:
            status, body = get(address, route)
            assert status == 200 and json.loads(body)["derived"]["source"] == "mock", route
    finally:
        server.terminate()
        server.wait(timeout=10)
