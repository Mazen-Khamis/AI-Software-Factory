"""Nothing secret leaves the factory (principle 4): what has the form of a token or of a private key is replaced.

No operation is given the content of a key, a token or the text of a model; this is a second line behind that, for
text that comes from GitHub or from a record. The command line and the command center both send their answers through it.
"""

from __future__ import annotations

from typing import Any

from factory.secret_forms import SECRETS

REPLACED = "[removed: has the form of a secret]"      # what replaces a text of the form SECRETS names


def scrub(text: str) -> str:
    """The text without anything that has the form of a token or of a private key."""
    return SECRETS.sub(REPLACED, text)


def scrubbed(value: Any) -> Any:
    """`scrub` for every text inside a value that becomes JSON."""
    if isinstance(value, str):
        return scrub(value)
    if isinstance(value, dict):
        return {key: scrubbed(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [scrubbed(item) for item in value]
    return value
