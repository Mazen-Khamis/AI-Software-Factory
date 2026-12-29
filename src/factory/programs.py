"""Where a program the factory starts lies: an absolute path from `PATH`, never the current folder (issue #184).

Windows looks for a program named without a folder in the current folder before `PATH`, and an empty or relative entry of
`PATH` means the current folder too. That folder is often a project, whose files a coding agent wrote; a `git.exe` there
would run with the rights and the credentials of the user. So every start names its program through `program`.

`merge_rule.py` is copied into projects and imports nothing of the factory: it holds the same rule as a text of its own.
A change here is a change there, and reaches the projects by shipping (ADR-0008); test_programs.py asks both.
"""

from __future__ import annotations

import os
import sys
from functools import lru_cache
from pathlib import Path

WINDOWS = sys.platform == "win32"


def program(name: str) -> str:
    """The absolute path of `name`, found once for each value of `PATH`. A name with a folder is somebody's own choice and
    is returned as it is. Raises FileNotFoundError, which the commands answer with `tool_missing`."""
    return name if os.path.dirname(name) else _find(name, os.environ.get("PATH", ""))


@lru_cache
def _find(name: str, path: str) -> str:
    # Only .exe is added, as Windows does for a start without a shell, not every ending of PATHEXT: a .cmd or .bat runs
    # through cmd.exe, which reads the arguments (a title, a branch name) by rules of its own.
    file = f"{name}.exe" if WINDOWS and not os.path.splitext(name)[1] else name
    for folder in path.split(os.pathsep):
        found = os.path.join(folder, file)
        # Path, not os.path.isabs: before Python 3.13 that one takes `\tools`, without a drive, for absolute
        if (Path(folder).is_absolute() and os.path.isfile(found) and os.access(found, os.X_OK)
                and not os.path.samefile(folder, os.curdir)):
            return found
    raise FileNotFoundError(f"{file} is in no folder of PATH; the current folder and relative entries of PATH do not count")
