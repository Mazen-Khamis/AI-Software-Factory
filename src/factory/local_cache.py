"""A local cache outside the repository: never committed, safe to delete (FR-148, proposed with RC-006).

One folder per project repository under the state folder of the user, the
same that keeps the last checked head of the records branch. A cache file
that is missing or cannot be read is an empty cache; a cache that cannot be
written is not an error. Nothing here decides anything: what is kept is the
result of a check that was made, under a key that changes when anything the
check depends on changes.
"""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
from typing import Any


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


def load(repo_dir: Path | str, name: str) -> dict[str, Any]:
    """The cache of that name, or an empty one if it is missing or not readable."""
    try:
        found = json.loads((state_folder(repo_dir) / f"{name}.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return found if isinstance(found, dict) else {}


def store(repo_dir: Path | str, name: str, content: dict[str, Any]) -> None:
    """Write the cache of that name in one step. A folder that cannot be written leaves the cache as it was."""
    path = state_folder(repo_dir) / f"{name}.json"
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        temporary = path.with_name(f"{path.name}.{os.getpid()}.tmp")
        temporary.write_text(json.dumps(content), encoding="utf-8")
        os.replace(temporary, path)
    except (OSError, TypeError, ValueError):
        pass
