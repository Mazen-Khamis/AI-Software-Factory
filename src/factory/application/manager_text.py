"""What the core does with the text of a manager before the human sees it (FR-197): a command that is no command of the action
catalog is taken out, and a source is a link only if the core found its identifier in the records. The model is told both;
this module does not rely on it.
"""

from __future__ import annotations

import re
from typing import Any

from factory.application import actions
from factory.application.manager_reach import Reach

REMOVED = "[removed: no command of the action catalog]"
_CODE = re.compile(r"```.*?```|`[^`\n]+`", re.S)
_PLACE = re.compile(r'("<[^"]*>"|"\{\w+\}"|\{\w+\})')
_PROJECT = r'(?: --project (?:"[^"\n]*"|[^\s"]+))?'
_GOES_ON = re.compile(r"[ \t]*(?:--|[|&;<>])|[\w-]")                       # after a command of the catalog: an option it has not, a second command
_END = re.compile(r"[^\n`]*?(?=[.?!](?:\s|$)|[\n`]|$)")
_FACTORY = re.compile(r"\bfactory(?:\.exe)?[ \t]+(?=-|[a-z])|\bFactory[ \t]+(?=--)")
_ABOUT = re.compile(r"\b(?:the|a|this|that|your|our|my|its|software|whole|of)[ \t]+$", re.I)      # "the factory waits": no command
_TYPED = re.compile(r"factory(?:\.exe)?[ \t]+[a-z-]+(?:[ \t]+[a-z-]+)?[ \t]+(?:--|[A-Z]{2,4}-\d)")
_OTHER = re.compile(r"(?<![\w./-])(?:(?:git|gh|npm|pip|docker|python|py)[ \t]+(?:--?\w|(?:push|pull|merge|commit|reset|rebase|revert|clone|"
                    r"checkout|switch|branch|fetch|tag|add|rm|pr|api|auth|repo|run|workflow|secret|install|exec|publish)\b)"
                    r"|(?:curl|wget|sudo|ssh|ssh-keygen|powershell|pwsh|cmd|bash|rm|del|rmdir|Remove-Item|Invoke-\w+)[ \t]+[-/\w\"'.~$])")
IDENTIFIER = re.compile(r"(?<![\w-])(?:(?P<project>[a-z0-9][a-z0-9-]*)/)?(?P<ref>(?:REQ|TASK)-\d{4}|(?P<kind>[A-Z]{2,3})-\d{8}T\d{6}Z-[0-9a-f]{6})(?![\w-])")
OF_THE_MANAGERS = ("PRA", "ANS", "PRP", "GMR")                          # files of this machine, no records


def cleaned(text: str) -> str:
    """The text without any command that is not one the catalog names, with exactly its inputs."""
    allowed = [_typed_form(entry) for entry in actions.CATALOG if entry.typed]
    made, end = [], 0
    for code in _CODE.finditer(text):
        made += [_prose(text[end:code.start()], allowed), _code(code[0], allowed)]
        end = code.end()
    return "".join([*made, _prose(text[end:], allowed)])


def _typed_form(entry: actions.Action) -> re.Pattern[str]:
    """The command of an entry as a pattern: every identifier in its form, every typed text in quotation marks."""
    forms = {given.name: given.pattern or r'[^\s"]+' for given in entry.inputs}
    parts = [r'"[^"\n]*"' if part.startswith('"') else f"(?:{forms[part[1:-1]]})" if part.startswith("{") else re.escape(part)
             for part in _PLACE.split(entry.typed) if part]
    return re.compile("factory " + "".join(parts) + _PROJECT)


def _of_the_catalog(text: str, allowed: list[re.Pattern[str]]) -> int:
    """How many characters at the start of the text are one command of the catalog; 0 if it is none, or goes on as another one."""
    ends = [found.end() for form in allowed if (found := form.match(text)) and not _GOES_ON.match(text, found.end())]
    return max(ends, default=0)


def _code(span: str, allowed: list[re.Pattern[str]]) -> str:
    """Code stays if it is one word, or if each of its lines is a command of the catalog."""
    lines = [line.strip() for line in span.strip("`").splitlines() if line.strip()]
    kept = all(" " not in line or _of_the_catalog(line, allowed) == len(line) for line in lines)
    return span if kept else REMOVED


def _prose(text: str, allowed: list[re.Pattern[str]]) -> str:
    made, end = "", 0
    for start in sorted(found.start() for pattern in (_FACTORY, _OTHER) for found in pattern.finditer(text)):
        if start < end or _ABOUT.search(text, 0, start) and not _TYPED.match(text, start) and not _OTHER.match(text, start):
            continue
        length = _of_the_catalog(text[start:], allowed)
        made += text[end:start] + (text[start:start + length] or REMOVED)
        end = start + length if length else _END.match(text, start).end()
    return made + text[end:]


def sources(text: str, reach: Reach) -> list[dict[str, str]]:
    """The links of an answer: each identifier in it that one project of the manager holds. An identifier no project holds, and
    one that several hold and the text does not say which (`project/TASK-0001`), is no source."""
    found = {}
    for named in IDENTIFIER.finditer(text):
        holders = _holders(named, reach)
        if len(holders) == 1:
            found[holders[0], named["ref"]] = {"kind": reach.refs(holders[0])[named["ref"]], "ref": named["ref"], "project": holders[0]}
    return list(found.values())


def not_held(text: str, reach: Reach) -> list[str]:
    """The records, plans and requirements the text names that no project of the manager holds. A task may be one to come."""
    return list(dict.fromkeys(named["ref"] for named in IDENTIFIER.finditer(text)
                              if named["kind"] not in OF_THE_MANAGERS and not named["ref"].startswith("TASK-") and not _holders(named, reach)))


def _holders(named: re.Match[str], reach: Reach) -> list[str]:
    projects = [named["project"]] if named["project"] in reach.open else list(reach.open)
    return [project for project in projects if named["ref"] in reach.refs(project)]


def as_shown(answer: dict[str, Any]) -> str:
    """An answer with its sources as the terminal prints it."""
    links = "".join(f"\n  source: {link['kind']} {link['ref']} ({link['project']})" for link in answer["sources"])
    return answer["answer"] + links
