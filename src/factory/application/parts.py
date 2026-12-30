"""What a part of an answer is: there, empty, or not readable (FR-161). One shape for every resource.

A resource holds `parts`: per named part its state and, in words, why there is nothing. An error is `unavailable` with its
reason and never `no_data`; a part of which only a piece could not be read is `unavailable` as well, and what was read is
delivered beside it.
"""

from __future__ import annotations

from typing import Any

AVAILABLE, NO_DATA, UNAVAILABLE = "available", "no_data", "unavailable"

Part = dict[str, Any]


def available() -> Part:
    return {"state": AVAILABLE, "reason": None}


def no_data(reason: str | None = None) -> Part:
    return {"state": NO_DATA, "reason": reason}


def unavailable(reason: str) -> Part:
    return {"state": UNAVAILABLE, "reason": reason}


def part_of(found: Any, empty: str, problems: list[str] | None = None) -> Part:
    """The part for what was found: `problems` say what could not be read, `empty` says why there may be nothing."""
    if problems:
        return unavailable("; ".join(problems))
    return available() if found else no_data(empty)
