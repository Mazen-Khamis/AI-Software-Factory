"""ADR-0017 requires the reviewed frontend to reproduce in the keyless build container."""

import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
NEXT = Path("src/factory/center/next")
CONTRACT = Path("docs/03-architecture/spec/command-center")


def assets(folder):
    return {path.relative_to(folder): path.read_bytes() for path in folder.rglob("*") if path.is_file()}


@pytest.mark.req("FR-164", "FR-167", "IR-025", "IR-026", "QR-024")
@pytest.mark.skipif(sys.platform == "win32" or not Path("/.dockerenv").exists(),
                    reason="ADR-0017 builds only in the keyless development or CI container")
def test_next_build_matches_every_shipped_byte(tmp_path):
    build = tmp_path / NEXT
    shutil.copytree(ROOT / NEXT, build, ignore=shutil.ignore_patterns("node_modules", "dist", "generated"))
    shutil.copytree(ROOT / CONTRACT, tmp_path / CONTRACT)
    for command in (["ci", "--ignore-scripts"], ["run", "build"], ["test"]):
        subprocess.run(["npm", *command], cwd=build, check=True, timeout=180)
    assert assets(build / "dist") == assets(ROOT / NEXT / "dist")
