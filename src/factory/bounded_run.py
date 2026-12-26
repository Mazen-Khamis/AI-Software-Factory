"""A program that ends within a limit, with every process it started, and that can ask nobody anything.

`subprocess.run(timeout=…)` ends only the program itself, and on Windows then waits without end for a child that still
holds its pipe. Here the output goes to files, so nothing waits for a child, and all its processes are ended: on Windows
by a job (`windows_job.py`), elsewhere by the group of a session of its own. That session, or the missing console on
Windows, also keeps Ctrl+C and every question at the terminal away from it.

On Windows the job is closed also after a normal end, so a helper that the program left running ends with it: a daemon
that keeps credentials, or a shared `ssh` connection (ControlPersist). Such a helper only saves time, and the next call
starts it again; one that ran before the call is not in the job and lives on. Elsewhere it is left running.
"""

from __future__ import annotations

import os
import signal
import subprocess
import sys
import tempfile
import time
from contextlib import contextmanager
from typing import Callable, Iterator, Sequence

from factory import windows_job

LOOK_EVERY = 0.1                               # seconds between two looks at the program


class Ended(subprocess.TimeoutExpired):
    """The program was ended, by its limit or because `stop` asked for it."""


def run(command: Sequence[str], seconds: float, env: dict[str, str] | None = None,
        stop: Callable[[], bool] = lambda: False) -> subprocess.CompletedProcess:
    """Run the command. Raises Ended when it is not done after `seconds`, or when `stop()` holds; OSError if it did not start."""
    with tempfile.TemporaryFile() as out, tempfile.TemporaryFile() as err:
        with _started(command, env=env, stdin=subprocess.DEVNULL, stdout=out, stderr=err) as process:
            until = time.monotonic() + seconds
            while process.poll() is None:
                if stop() or time.monotonic() > until:
                    raise Ended(list(command), seconds)
                time.sleep(LOOK_EVERY)
        for file in (out, err):
            file.seek(0)
        return subprocess.CompletedProcess(list(command), process.returncode, out.read(), err.read())


@contextmanager
def _started(command: Sequence[str], **options) -> Iterator[subprocess.Popen]:
    """The running program. At the end of the block it does not run any more, and none of its processes if it was ended."""
    job = windows_job.Job() if sys.platform == "win32" else None
    process = None
    try:
        process = job.start(command, **options) if job else subprocess.Popen(command, start_new_session=True, **options)
        yield process
    finally:
        if job:
            job.close()
        elif process and process.returncode is None:
            _end_group(process)
        if process:
            _reap(process)


def _end_group(process: subprocess.Popen) -> None:
    try:
        os.killpg(process.pid, signal.SIGKILL)
    except OSError:
        pass


def _reap(process: subprocess.Popen) -> None:
    """Never raises and never waits long: the caller has something to put right."""
    try:
        process.kill()
        process.wait(timeout=5)
    except (OSError, subprocess.TimeoutExpired):
        pass
