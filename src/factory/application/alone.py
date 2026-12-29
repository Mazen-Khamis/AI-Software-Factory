"""One process at a time follows the work of a project (issue #139): the server carries on what a terminal may be following too.

Two processes that follow one run would collect it twice, and two that follow one plan would start its next task twice.
The lock is one of the operating system on a file of the state folder: it ends with the process that holds it, however
that ends, so nothing has to be cleaned up.
"""

from __future__ import annotations

import sys
import time
from contextlib import contextmanager
from pathlib import Path
from typing import BinaryIO

from factory import local_cache
from factory.application.context import Context
from factory.application.errors import Refused, action

AT_WORK = "at_work"                      # the code of the refusal: it passes when the other process has ended
RUNS = "runs"                            # the runs and the plans of a project: one run executes at a time (CR-024)
SHIP = "ship"                            # `factory ship`, which also holds RUNS while it replaces the files
DOES = {RUNS: "follows a run or a plan of this project, or replaces its shipped files,", SHIP: "replaces the shipped files of this project"}
SERVER = "server-"                       # and its port: a `factory serve` of this user, whatever projects it shows


@contextmanager
def alone(context: Context, work: str = RUNS):
    """Holds the lock of this work of the project. Raises Refused while another process holds it."""
    does = DOES.get(work, f"follows {work} of this project")
    with _held(_lock_file(context.project, work), Refused(
            AT_WORK, f"another process of the factory {does} already (a terminal, or factory serve); nothing was done twice",
            action("wait until it has ended, or follow it where it runs"))):
        yield


@contextmanager
def serving(port: int):
    """Holds the sign that a server of the factory runs, which `factory ship` looks for (SR-057). It is one for all projects,
    because the registry a server shows can grow while it runs. Raises Refused while the server before it on the port ends."""
    with _held(_lock_file(Path.home(), f"{SERVER}{port}"), Refused(
            AT_WORK, f"the server that ran on the port {port} still ends its sessions and plans; no server was started",
            action("wait until it has ended, then run the same command again"))):
        yield


def ports_served() -> list[int]:
    """The ports of the servers that run now, started by this user from a factory that knows `serving`."""
    files = _lock_file(Path.home(), SERVER).parent.glob(f"{SERVER}*.lock")
    ports = sorted(int(file.stem.removeprefix(SERVER)) for file in files)
    return [port for port in ports if not is_free_in(Path.home(), f"{SERVER}{port}")]


def _lock_file(folder: Path | str, work: str) -> Path:
    return local_cache.state_folder(folder) / "at-work" / f"{work}.lock"


@contextmanager
def _held(path: Path, refusal: Refused):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a+b") as file:
        if not _taken(file):
            raise refusal
        try:
            yield
        finally:
            _give_back(file)


def _taken(file: BinaryIO) -> bool:
    """Takes the lock. One that `is_free` holds for a moment is asked for again."""
    for wait in (0.05, 0.1, None):
        try:
            _take(file)
            return True
        except OSError:
            if wait is not None:
                time.sleep(wait)
    return False


def is_free(context: Context, work: str = RUNS) -> bool:
    """Whether no process holds the lock now: what began and did not say its end has then ended without an answer."""
    return is_free_in(context.project, work)


def is_free_in(project: Path | str, work: str = RUNS) -> bool:
    """`is_free` for whoever has the folder of the project only."""
    path = _lock_file(project, work)
    if not path.exists():
        return True
    try:
        with path.open("a+b") as file:
            _take(file)
            _give_back(file)
            return True
    except OSError:
        return False


if sys.platform == "win32":
    import msvcrt

    def _take(file: BinaryIO) -> None:
        file.seek(0)
        msvcrt.locking(file.fileno(), msvcrt.LK_NBLCK, 1)

    def _give_back(file: BinaryIO) -> None:
        file.seek(0)
        msvcrt.locking(file.fileno(), msvcrt.LK_UNLCK, 1)
else:
    import fcntl

    def _take(file: BinaryIO) -> None:
        fcntl.flock(file, fcntl.LOCK_EX | fcntl.LOCK_NB)

    def _give_back(file: BinaryIO) -> None:
        fcntl.flock(file, fcntl.LOCK_UN)
