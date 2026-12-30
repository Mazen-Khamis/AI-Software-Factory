"""Whether a part of a resource has a value, and if not, why (FR-161): the same three states in every resource, under `parts`."""

from __future__ import annotations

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


def of(values: object, problems: list[str], nothing: str) -> Part:
    """The state of some values: what could not be read is named, and it never looks like no data."""
    named = "; ".join(problems) or None
    if values:
        return available(named and f"not complete: {named}")
    return unavailable(named) if named else no_data(nothing)
