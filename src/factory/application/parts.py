"""Whether a part of an answer has a value, and if not, why (FR-161): the same three states in every resource, under `parts`.

An error is never `no_data`. Where only a piece could not be read, the part is `available`, what was read is delivered, and
the reason begins with "not complete"; where nothing could be read, it is `unavailable`.
"""

from __future__ import annotations

from typing import Any

AVAILABLE, NO_DATA, UNAVAILABLE = "available", "no_data", "unavailable"
Part = dict[str, "str | None"]


def available(reason: str | None = None) -> Part:
    """There is a value; `reason` says what is missing from it, if something is."""
    return {"state": AVAILABLE, "reason": reason}


def no_data(reason: str) -> Part:
    """The source was read and holds nothing yet."""
    return {"state": NO_DATA, "reason": reason}


def unavailable(reason: str) -> Part:
    """The source cannot be read now, or does not exist yet."""
    return {"state": UNAVAILABLE, "reason": reason}


def part_of(found: Any, empty: str, problems: list[str] | None = None) -> Part:
    """The part for what was found: `problems` say what could not be read, `empty` says why there may be nothing."""
    named = "; ".join(problems or [])
    if found:
        return available(f"not complete: {named}" if named else None)
    return unavailable(named) if named else no_data(empty)
