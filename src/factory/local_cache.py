"""A local cache outside the repository: never committed, safe to delete (FR-148, proposed with RC-006).

One folder per project repository under the state folder of the user, the
same that keeps the last checked head of the records branch. A cache file
that is missing or cannot be read is an empty cache; a cache that cannot be
written is not an error. Nothing here decides anything: what is kept is the
result of a check that was made, under a key that changes when anything the
check depends on changes.
"""

from __future__ import annotations

import contextlib
import hashlib
import json
import os
import threading
import time
from pathlib import Path
from typing import Any

from factory import shell

# Windows refuses to move a file onto one that another program holds for a moment (a reader, a virus scanner),
# and to read one that is being replaced. Both are tried again after each of these waits, in seconds: five tries in all.
REPLACE_WAITS = (0.02, 0.04, 0.07, 0.1)
_LOCKS: dict[str, threading.Lock] = {}
_LOCKS_GUARD = threading.Lock()


def state_folder(repo_dir: Path | str) -> Path:
    """The folder of the local state of one repository."""
    repo = Path(repo_dir).resolve()
    base = os.environ.get("XDG_STATE_HOME") or str(Path.home() / ".local" / "state")
    return Path(base) / "factory" / f"{repo.name}-{hashlib.sha256(str(repo).encode('utf-8')).hexdigest()[:8]}"


def digest(*parts: bytes | str) -> str:
    """One hash over the parts, each with its length, so that no two lists of parts give the same."""
    made = hashlib.sha256()
    for part in parts:
        data = part.encode("utf-8") if isinstance(part, str) else part
        made.update(str(len(data)).encode("ascii") + b":" + data)
    return made.hexdigest()


def lock_of(path: Path | str) -> threading.Lock:
    """The one lock of this process for a file of the local state: its readers and writers take turns."""
    with _LOCKS_GUARD:
        return _LOCKS.setdefault(os.path.abspath(path), threading.Lock())


def _tried_again(operation, sleep):
    """Run an operation on a file; one refused with PermissionError is tried again after each of REPLACE_WAITS."""
    for wait in REPLACE_WAITS:
        try:
            return operation()
        except PermissionError:
            sleep(wait)
    return operation()


def read_text(path: Path, encoding: str = "utf-8", sleep=time.sleep) -> str:
    """The text of a file of the local state, read while no thread of this process writes it. Raises OSError."""
    with lock_of(path):
        return _tried_again(lambda: path.read_text(encoding=encoding), sleep)


def write_in_one_step(path: Path, text: str, encoding: str = "utf-8", sleep=time.sleep) -> None:
    """Write a file of the local state through a temporary file of this writer, moved into place. Raises OSError.

    The temporary file never stays behind.
    """
    temporary = path.with_name(f"{path.name}.{os.getpid()}.{threading.get_ident()}.tmp")
    with lock_of(path):
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            temporary.write_text(shell.plain(text), encoding=encoding)
            _tried_again(lambda: os.replace(temporary, path), sleep)
        finally:
            with contextlib.suppress(OSError):
                temporary.unlink(missing_ok=True)


def remove(path: Path, sleep=time.sleep) -> None:
    """Delete a file of the local state if it exists; one Windows holds for a moment is tried again. Raises OSError."""
    with lock_of(path):
        _tried_again(lambda: path.unlink(missing_ok=True), sleep)


def load(repo_dir: Path | str, name: str) -> dict[str, Any]:
    """The cache of that name, or an empty one if it is missing or not readable."""
    try:
        found = json.loads(read_text(state_folder(repo_dir) / f"{name}.json"))
    except (OSError, ValueError):
        return {}
    return found if isinstance(found, dict) else {}


def store(repo_dir: Path | str, name: str, content: dict[str, Any]) -> None:
    """Write the cache of that name in one step. A folder that cannot be written leaves the cache as it was."""
    try:
        write_in_one_step(state_folder(repo_dir) / f"{name}.json", json.dumps(content))
    except (OSError, TypeError, ValueError):
        pass
