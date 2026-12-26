"""One process at a time follows the work of a project (issue #139): the server carries on what a terminal may be following too.

Two processes that follow one run would collect it twice, and two that follow one plan would start its next task twice.
The lock is one of the operating system on a file of the state folder: it ends with the process that holds it, however
that ends, so nothing has to be cleaned up.
"""

from __future__ import annotations

import sys
from contextlib import contextmanager
from typing import BinaryIO

from factory import local_cache
from factory.application.context import Context
from factory.application.errors import Refused, action

AT_WORK = "at_work"                      # the code of the refusal: it passes when the other process has ended
RUNS = "runs"                            # the runs and the plans of a project: one run executes at a time (CR-024)


@contextmanager
def alone(context: Context, work: str = RUNS):
    """Holds the lock of this work of the project. Raises Refused while another process holds it."""
    path = local_cache.state_folder(context.project) / "at-work" / f"{work}.lock"
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a+b") as file:
        try:
            _take(file)
        except OSError:
            what = "a run or a plan" if work == RUNS else work
            raise Refused(AT_WORK, f"another process of the factory follows {what} of this project already (a terminal, or "
                          "factory serve); nothing was done twice",
                          action("wait until it has ended, or follow it where it runs")) from None
        try:
            yield
        finally:
            _give_back(file)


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
