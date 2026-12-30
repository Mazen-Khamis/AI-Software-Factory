"""Nothing secret leaves the factory (principle 4): what has the form of a token or of a private key is replaced.

No operation is given the content of a key, a token or the text of a model; this is a second line behind that, for
text that comes from GitHub or from a record. The command line and the command center both send their answers through it.

`without_paths` cuts the places of a machine out of a text that leaves it: the public snapshot, the record of a stop and
what the assistant sends to its model provider.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from factory import shell
from factory.secret_forms import SECRETS

REPLACED = "[removed: has the form of a secret]"      # what replaces a text of the form SECRETS names
PATH = "[a local path]"
# A web address keeps its scheme, host and path; no IP address and no name of this machine is one.
_WEB = re.compile(r"https?://(?:[\w-]+\.)+(?!local(?:host|domain)?(?![\w-]))[a-z][\w-]*(?::\d+)?(?:/[\w./-]*)?", re.IGNORECASE)
# What may name a place on a machine: a backslash, a percent escape, file:, a drive, a home folder, a loopback host, or a
# slash that begins a path, also in -I/usr/include; not /v0/, the routes of the contract, and not a slash after a name.
_SIGN = re.compile(r"\\|%[0-9a-f]{2}|\bfile:(?=\S)|(?<![a-z])[a-z]:/|~(?:[a-z_][\w.-]*)?/|localhost|\b127\.\d|0\.0\.0\.0|\[::1\]"
                   r"|(?:^[^\w.]*|[^\w.-]|(?<!\w)-[a-z])/(?!v0/)[^/]", re.IGNORECASE)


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


def folders(*folders: Path | str) -> re.Pattern[str]:
    """These folders of this machine with either slash, single or doubled, for a text that holds one after other
    letters or with a space before its first sign. A folder of a single name is left to _SIGN."""
    names = [[re.escape(part) for part in re.split(r"[\\/]+", str(folder)) if part and part[-1] != ":"] for folder in folders]
    return re.compile("|".join(r"(?<![\\/])[\\/]+" + r"[\\/]+".join(parts) + r"(?!\w)" for parts in names if len(parts) > 1) or "(?!)", re.IGNORECASE)


def without_paths(text: str, here: re.Pattern[str]) -> str:
    """The text without the folder option and the marks of its commands (`shell`), then with each line cut from the first word
    that may name a place on a machine to its end: a folder may hold spaces, so what follows is lost with it. A web address
    loses its query and fragment, whatever they hold."""
    return "".join(_cut(line, here) for line in shell.plain(shell.without_folder(text)).splitlines(keepends=True))


def for_a_provider(value: Any, here: re.Pattern[str]) -> Any:
    """A value that becomes JSON without a place on this machine: a key can be data as well (the name of a model), and
    `powershell` says no more than `command` once the folder is gone."""
    if isinstance(value, dict):
        return {without_paths(key, here): for_a_provider(inner, here) for key, inner in value.items() if key not in ("folder", "powershell")}
    if isinstance(value, (list, tuple)):
        return [for_a_provider(inner, here) for inner in value]
    return without_paths(value, here) if isinstance(value, str) else value


def _cut(line: str, here: re.Pattern[str]) -> str:
    kept, end = "", line[len(line.rstrip()):]
    folder = here.search(line)
    words = re.findall(r"\s+|\S+", line[:folder.start() + 1] if folder else line)
    for word in words[:-1] if folder else words:                 # the last word of the cut line is where the folder begins
        web = _WEB.search(word)
        before, rest = (word[:web.start()], word[web.end():]) if web else (word, "")
        rest, *query = re.split("[?#]", rest, maxsplit=1) if web else [rest]
        if _SIGN.search(before) or _SIGN.search(rest):
            return kept + PATH + end
        kept += before + (web[0] if web else "") + rest
        if query and _SIGN.search(query[0]):                     # the folder it names may go on after a space
            return f"{kept} {PATH}{end}"
    return kept + PATH + end if folder else kept
