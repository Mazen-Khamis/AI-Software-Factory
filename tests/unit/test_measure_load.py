"""The tool that measures the load time (issue #141) runs on a small project and prints a row per case."""

import subprocess
import sys
from pathlib import Path

import pytest

TOOL = Path(__file__).resolve().parents[2] / "tools" / "measure_load.py"


@pytest.mark.req("QR-025")
@pytest.mark.skipif(sys.platform == "win32", reason="the processes are counted through scripts of a POSIX shell")
def test_the_tool_measures_every_resource_in_every_case():
    done = subprocess.run([sys.executable, str(TOOL), "--records", "8", "--rounds", "1"], capture_output=True, text=True)
    rows = [line.split(" | ") for line in done.stdout.splitlines() if line.startswith("| this |")]
    assert done.returncode == 0 and len(rows) == 16, done.stdout + done.stderr
    assert {row[2] for row in rows} == {"cold", "second", "record", "warm"}
    assert all(int(row[5]) > 0 for row in rows) and all(int(row[6].strip(" |")) > 0 for row in rows if row[2] == "cold")
