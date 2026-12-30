"""Load and check project files against the record formats.

Specification: docs/03-architecture/spec/record-formats.md.
"""

from __future__ import annotations

import functools
import hashlib
import json
import re
import secrets
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

import yaml
from jsonschema import Draft202012Validator

from factory.programs import program

# An installed package carries the schemas beside this module (pyproject.toml). In a checkout they lie in schemas/ at its root.
_WITH_THE_PACKAGE = Path(__file__).resolve().parent / "schemas"
SCHEMA_DIR = _WITH_THE_PACKAGE if _WITH_THE_PACKAGE.is_dir() else Path(__file__).resolve().parents[2] / "schemas"

# SES (the grant of a session) and END (its end) come with RC-005 (ADR-0013).
RECORD_KINDS = ("APR", "REJ", "WO", "RUN", "EV", "BLK", "DEC", "SES", "END", "PLN", "PLC", "RR", "REV", "GMR", "PRP", "STP", "ANS", "PRA")   # PLN: a plan, an artifact with the form of a record identifier; PLC: a plan control (RC-015); RR, REV: a role run and a review (RC-016); GMR, PRP: a run and a proposal of the General Manager, files of the human's state (RC-017); STP: why a plan or a run stopped (ADR-0024); ANS, PRA: an answer of a manager and an action it prepared, files of the human's state (ADR-0027)
_SCHEMA_VALUE = re.compile(r"^factory/([a-z]+(?:-[a-z]+)?)/(\d+)$")


class RecordError(Exception):
    """A project file that does not conform to its format (FR-007)."""

    def __init__(self, path: Path | str, reason: str) -> None:
        self.path = str(path)
        self.reason = reason
        super().__init__(f"{self.path}: {reason}")


@functools.lru_cache(maxsize=None)              # one per format; a read of a records branch asks for each many times
def _validator(kind: str, version: str, schema_dir: Path) -> Draft202012Validator:
    file = schema_dir / f"factory-{kind}-{version}.schema.json"
    if not file.is_file():
        raise FileNotFoundError(file)
    return Draft202012Validator(json.loads(file.read_text(encoding="utf-8")))


def _describe(error) -> str:
    where = "/".join(str(p) for p in error.absolute_path) or "the file"
    if error.validator in ("oneOf", "anyOf"):
        return f"{where}: does not match any of the allowed forms"
    message = error.message if len(error.message) <= 200 else error.message[:197] + "..."
    return f"{where}: {message}"


def load_record(path: Path | str, schema_dir: Path | None = None) -> dict[str, Any]:
    """Read one project file, check its form, and return its content.

    Raises RecordError with the path and a reason if anything is wrong.
    """
    try:
        raw = Path(path).read_bytes()
    except OSError as exc:
        raise RecordError(path, f"cannot be read: {exc.strerror}") from None
    return parse_record(raw, path, schema_dir)


def parse_record(raw: bytes, path: Path | str, schema_dir: Path | None = None) -> dict[str, Any]:
    """The content of a project file from its bytes, checked as `load_record` checks a file; `path` names it in an error."""
    if raw.startswith(b"\xef\xbb\xbf"):
        raise RecordError(path, "starts with a byte order mark; files must be UTF-8 without one")
    if b"\r" in raw:
        raise RecordError(path, "contains a carriage return; line endings must be LF only")
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        raise RecordError(path, "is not valid UTF-8") from None
    try:
        data = yaml.safe_load(text)
    except yaml.YAMLError as exc:
        raise RecordError(path, f"is not valid YAML: {exc}") from None
    reason = form_problem(data, schema_dir)
    if reason:
        raise RecordError(path, reason)
    return data


def form_problem(data: Any, schema_dir: Path | None = None) -> str | None:
    """Why the content of a project file does not conform to its format, or None if it does (FR-007).

    The same check as `load_record` applies to a file, for content that is not
    written yet: the core asks before it writes a work order.
    """
    schema_dir = schema_dir or SCHEMA_DIR
    if not isinstance(data, dict):
        return "must contain a mapping of fields"
    value = data.get("schema")
    match = _SCHEMA_VALUE.match(value) if isinstance(value, str) else None
    if not match:
        return "field 'schema' is missing or not of the form factory/<kind>/<version>"
    kind, version = match.groups()
    try:
        validator = _validator(kind, version, schema_dir)
    except FileNotFoundError:
        return f"unknown kind or version in field 'schema': {value}"
    errors = sorted(validator.iter_errors(data), key=lambda e: list(e.absolute_path))
    if errors:
        return "; ".join(_describe(e) for e in errors)
    return None


def state_id(entries: Iterable[tuple[str, str, str]]) -> str:
    """Identifier of a state from (mode, path, blob) entries (DR-005)."""
    rows = sorted(entries, key=lambda e: e[1].encode("utf-8"))
    paths = [r[1] for r in rows]
    if len(paths) != len(set(paths)):
        raise ValueError("a path occurs more than once")
    text = "".join(f"{mode}\t{path}\t{blob}\n" for mode, path, blob in rows)
    return "sha256:" + hashlib.sha256(text.encode("utf-8")).hexdigest()


def state_of(repo_dir: Path | str, commit: str, paths: Iterable[str]) -> str:
    """State identifier of the given files at a commit, read with git ls-tree."""
    paths = list(paths)
    if not paths:
        raise ValueError("a state needs at least one file")
    entries = []
    for p in paths:
        result = subprocess.run(
            [program("git"), "-C", str(repo_dir), "ls-tree", "-z", commit, "--", p],
            capture_output=True, check=False,
        )
        if result.returncode != 0:
            raise ValueError(f"git ls-tree failed for {p}: {result.stderr.decode(errors='replace').strip()}")
        items = [i for i in result.stdout.split(b"\0") if i]
        found = [i for i in items if i.split(b"\t", 1)[1].decode("utf-8") == p]
        if len(found) != 1:
            raise ValueError(f"{p} is not a file at {commit}")
        meta, _ = found[0].split(b"\t", 1)
        mode, kind, blob = meta.decode("ascii").split(" ")
        if kind != "blob":
            raise ValueError(f"{p} is not a file at {commit}")
        entries.append((mode, p, blob))
    return state_id(entries)


def new_record_id(kind: str, existing_ids: Iterable[str], now: datetime | None = None) -> str:
    """A new identifier of a record that is not among the existing ones."""
    if kind not in RECORD_KINDS:
        raise ValueError(f"unknown kind of record: {kind}")
    now = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
    stamp = now.strftime("%Y%m%dT%H%M%SZ")
    existing = set(existing_ids)
    while True:
        candidate = f"{kind}-{stamp}-{secrets.token_hex(3)}"
        if candidate not in existing:
            return candidate
