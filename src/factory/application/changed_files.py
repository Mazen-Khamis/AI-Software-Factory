"""What the network reads from the local clone with Git: the files and commits of a change, and files (FR-202). GitHub is never asked.

A change is the implementation commit of a run against the base commit of its work order. `files_of_changes` reads the
names for many changes with two processes of Git; the rest reads one change for the inspector.
"""

from __future__ import annotations

import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable
from urllib.parse import quote

from factory.programs import program
from factory.records import state_id

Change = tuple[str, str]                        # the base commit and the implementation commit
STATUS = {"A": "added", "M": "modified", "D": "deleted", "T": "modified"}


def _git(repo: Path | str, *args: str, given: str | None = None) -> subprocess.CompletedProcess:
    return subprocess.run([program("git"), "-C", str(repo), *args], input=(given or "").encode("ascii"), capture_output=True)


def _text(raw: bytes) -> str:
    return raw.decode("utf-8", errors="replace")


def files_of_changes(repo: Path | str, changes: Iterable[Change]) -> dict[Change, list[str]]:
    """The paths each change touches. A change whose commits this clone does not hold is left out."""
    changes = list(dict.fromkeys(changes))
    if not changes:
        return {}
    asked = "".join(f"{commit}^{{tree}}\n" for change in changes for commit in change)
    found = _text(_git(repo, "cat-file", "--batch-check", given=asked).stdout).splitlines()
    trees = [line.split()[0] if line.split()[1:2] == ["tree"] else None for line in found]
    pairs = {change: pair for change, pair in zip(changes, zip(trees[::2], trees[1::2])) if None not in pair}
    asked = "".join(f"{base} {head}\n" for base, head in dict.fromkeys(pairs.values()))
    listed = _git(repo, "diff-tree", "--stdin", "-r", "-z", "--name-only", "--no-renames", given=asked)
    if listed.returncode != 0:
        return {}
    # with -z the line that names the two trees keeps its line end, and every path ends with a zero byte
    paths, current = {pair: [] for pair in pairs.values()}, None
    for entry in _text(listed.stdout).split("\0"):
        *header, path = entry.split("\n", 1)
        if header:
            current = tuple(header[0].split(" "))
        if path:
            paths[current].append(path)
    return {change: paths[pair] for change, pair in pairs.items()}


def states_in(repo: Path | str, commit: str, folder: str) -> dict[str, str]:
    """The state identifier of every single file in a folder at a commit, as `records.state_of` gives it, with one process."""
    listed = _text(_git(repo, "ls-tree", "-z", commit, "--", folder).stdout)
    rows = (entry.split("\t", 1) for entry in listed.split("\0") if entry)
    return {path: state_id([(about.split()[0], path, about.split()[2])]) for about, path in rows if about.split()[1] == "blob"}


def files_of(repo: Path | str, base: str, head: str) -> list[dict[str, Any]] | None:
    """The files of one change with the lines added and deleted, both None for a binary file; None if it cannot be read."""
    done = _git(repo, "diff", "--raw", "--numstat", "-z", "--no-renames", "--no-ext-diff", "--no-textconv", base, head, "--")
    if done.returncode != 0:
        return None
    entries, rows = iter(_text(done.stdout).split("\0")), {}
    for entry in entries:
        if entry.startswith(":"):
            path = next(entries)
            rows[path] = {"path": path, "status": STATUS.get(entry[-1], "modified")}
        elif entry:
            added, deleted, path = entry.split("\t", 2)
            rows[path].update(added=None if added == "-" else int(added), deleted=None if deleted == "-" else int(deleted))
    return list(rows.values())


def commits_of(repo: Path | str, base: str, head: str) -> list[dict[str, str]] | None:
    """The commits of one change, the newest first; None if they cannot be read."""
    return _log(repo, f"{base}..{head}")


def commit_of(repo: Path | str, identifier: str) -> dict[str, str] | None:
    """One commit with its time and subject; None if this clone does not hold it."""
    return next(iter(_log(repo, "--max-count=1", identifier) or []), None)


def _log(repo: Path | str, *words: str) -> list[dict[str, str]] | None:
    done = _git(repo, "log", "--format=%H%x00%ct%x00%s", *words, "--")
    if done.returncode != 0:
        return None
    rows = (line.split("\0") for line in _text(done.stdout).split("\n") if line)
    return [{"commit": identifier, "at": datetime.fromtimestamp(int(seconds), timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
             "subject": subject} for identifier, seconds, subject in rows]


def text_of(repo: Path | str, commit: str, path: str) -> str | None:
    """The text of a file at a commit; None if it is not there."""
    done = _git(repo, "show", f"{commit}:{path}")
    return _text(done.stdout) if done.returncode == 0 else None


def address(repository: str | None, *path: str) -> str | None:
    """An address of the project on GitHub, made from the name of the repository; None if the clone names none."""
    return repository and f"https://github.com/{repository}/" + "/".join(quote(part) for part in path)
