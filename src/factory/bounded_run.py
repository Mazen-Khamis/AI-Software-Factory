"""A program that ends within a limit, with every process it started, and that can ask nobody anything.

`subprocess.run(timeout=…)` ends only the program itself, and on Windows then waits without end for a child that still
holds its pipe. Here the output goes to files, so nothing waits for a child, and the whole tree of processes is ended:
on Windows by `taskkill /T` while the program still runs, elsewhere by the group of a session of its own. That session,
or the missing console on Windows, also keeps Ctrl+C and every question at the terminal away from it.
"""

from __future__ import annotations

import os
import signal
import subprocess
import sys
import tempfile
import time
from typing import Callable, Sequence

APART = {"creationflags": subprocess.CREATE_NO_WINDOW} if sys.platform == "win32" else {"start_new_session": True}
LOOK_EVERY = 0.1                               # seconds between two looks at the program


class Ended(subprocess.TimeoutExpired):
    """The program was ended, by its limit or because `stop` asked for it."""


def run(command: Sequence[str], seconds: float, env: dict[str, str] | None = None,
        stop: Callable[[], bool] = lambda: False) -> subprocess.CompletedProcess:
    """Run the command. Raises Ended when it is not done after `seconds`, or when `stop()` holds."""
    with tempfile.TemporaryFile() as out, tempfile.TemporaryFile() as err:
        process = subprocess.Popen(command, env=env, stdin=subprocess.DEVNULL, stdout=out, stderr=err, **APART)
        try:
            until = time.monotonic() + seconds
            while process.poll() is None:
                if stop() or time.monotonic() > until:
                    raise Ended(list(command), seconds)
                time.sleep(LOOK_EVERY)
        finally:
            if process.returncode is None:
                _end_tree(process)
        for file in (out, err):
            file.seek(0)
        return subprocess.CompletedProcess(list(command), process.returncode, out.read(), err.read())


def _end_tree(process: subprocess.Popen) -> None:
    """End the program and its children. Never raises and never waits long: the caller has something to put right."""
    try:
        if sys.platform == "win32":
            subprocess.Popen(["taskkill", "/F", "/T", "/PID", str(process.pid)], stdin=subprocess.DEVNULL,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, **APART).wait(timeout=10)
        else:
            os.killpg(process.pid, signal.SIGKILL)
    except (OSError, subprocess.TimeoutExpired):
        pass
    try:
        process.kill()
        process.wait(timeout=5)
    except (OSError, subprocess.TimeoutExpired):
        pass
