"""A command the owner copies, written for the shell it is typed in (issue #154).

On Windows that is cmd or PowerShell 5.1. One text is right in both as long as no value holds a sign only one of them reads:
`%` in cmd; `$`, a backtick, a curly double quote or a last backslash in PowerShell. Then there are two texts: the one for cmd is
the command, and `in_powershell` derives the other from it. Elsewhere the text is for a POSIX shell, named bash.

A value in a command (a folder, a branch, an identifier of a record) is data. `line` takes the text apart into words and
quotes each word again, so whatever a value holds, the text stays one command with other arguments. What no shell can take
inside an argument (a line break, a control sign; on Windows also a double quote) becomes `?`, which no file and no branch holds.
"""

from __future__ import annotations

import re
import shlex
import sys
from typing import Any

WINDOWS = sys.platform == "win32"
CMD, POWERSHELL, BOTH, POSIX = "cmd", "PowerShell", "cmd and PowerShell", "bash"

_WORD = re.compile(r'"([^"]*)"(?=\s|$)|(\S+)')
_BARE = re.compile(r"[\w./:=…-]+")                             # what every shell takes as it is
# control signs, and the signs that turn the direction of a text: it would read as another command than it is
_NOT_TYPED = re.compile("[\x00-\x1f\x7f-\x9f\u200e\u200f\u2028\u2029\u202a-\u202e\u2066-\u2069]")
_POWERSHELL_READS = re.compile(r"[$`\u201c\u201d\u201e]")      # inside double quotes; the curly ones end the text
_SINGLE_QUOTES = re.compile("(['\u2018\u2019\u201a\u201b])")   # PowerShell takes each of them as a single quote
# `line` always puts the folder in quotes. The argument goes on while one quoted part follows another; a quote that does not end
# (a text that was cut) takes the rest of its line along.
_FOLDER_OPTION = re.compile(r"""(?: --project|(?<=\bgit) -C)[ =](?=["'])(?:"[^"\n]*"|'[^'\n]*'|\^%)*(?:["'][^\n]*)?""")
# a command inside a sentence, as `in_words` marks it; what a value holds stands in quotes, so a mark in it ends nothing
_INSIDE = r"""((?:"[^"\n]*"|'[^'\n]*'|[^"'\n›])+)"""
MARKED = re.compile(f"‹{_INSIDE}›(?:‹{_INSIDE}›)?")
_CMD_WORD = re.compile(r'(?:"[^"]*"|\^%|[^\s"])+')             # one word as `_for_cmd` writes it


def line(text: str, folder: str | None = None, after: str = "") -> str:
    """The command `text`, then `folder` as one argument, then `after`; on Windows in the form for cmd. `text` and `after` are
    words with spaces between them, one with a space in double quotes."""
    words = [*_words(text), *([] if folder is None else [quoted(_no_option(folder))]), *_words(after)]
    return " ".join(words)


def in_powershell(command: str) -> str | None:
    """The command for PowerShell, from its form for cmd; None where one text is right in both, and where the shell is another."""
    if not WINDOWS:
        return None
    other = _CMD_WORD.sub(lambda word: _for_powershell(_value_of(word[0])) if '"' in word[0] else word[0], command)
    return None if other == command else other


def in_words(command: str) -> str:
    """The command inside a sentence, marked and without the name of a shell (issue #171): ‹command›, and right behind it the form
    for PowerShell where that differs. `apart` and the page draw it on a line of its own, with its shell as the label."""
    other = in_powershell(command)
    return f"‹{command}›" + (f"‹{other}›" if other else "")


def in_terminal(command: str) -> str:
    """The command where the terminal shows it alone, as after `Next:`: as it is if one form is right, else as `in_words`."""
    return in_words(command) if in_powershell(command) else command


def apart(text: str) -> str:
    """The text as a person reads it in the terminal: every sentence without a mark and without the name of a shell, and below it
    each of its commands alone, after the name of its shell. A command that ends its sentence stands below only."""
    return "\n".join(_sentence_apart(line) for line in text.split("\n"))


def _sentence_apart(sentence: str) -> str:
    found = list(MARKED.finditer(sentence))
    if not found:
        return sentence
    before, after = sentence[:found[-1].start()].rstrip(), sentence[found[-1].end():]
    if (not before or before.endswith(":")) and not after.strip(" ."):
        sentence = before
    said = MARKED.sub(r"\1", sentence)
    rows = [row for command, other in (part.groups() for part in found)
            for row in ([f"{CMD}: {command}", f"{POWERSHELL}: {other}"] if other else [f"{name()}: {command}"])]
    below = " " * (len(said) - len(said.lstrip()) + 2) if said else ""
    return "\n".join([*([said] if said else []), *(below + row for row in dict.fromkeys(rows))])


def step_in_words(step: dict[str, str] | None) -> str | None:
    """A next step as one text: its command, marked, or its action."""
    if not step:
        return None
    return in_words(step["command"]) if step.get("command") else step.get("action")


def without_folder(text: str) -> str:
    """The text with the folder option taken out of its commands: what leaves the machine names no place on it. The argument is
    found by where it ends, never by what it holds, so no way to write a folder is missed."""
    # without the folder, the two forms of a command are mostly one again
    return MARKED.sub(lambda part: f"‹{part[1]}›" if part[1] == part[2] else part[0], _FOLDER_OPTION.sub("", text))


def name() -> str:
    """The shell of a command that has one form."""
    return BOTH if WINDOWS else POSIX


def with_powershell(value: Any) -> Any:
    """The same data; beside each `command` of the factory or of Git that differs there, `powershell` holds the other form."""
    if isinstance(value, list):
        return [with_powershell(part) for part in value]
    if not isinstance(value, dict):
        return value
    made = {key: with_powershell(part) for key, part in value.items()}
    command = made.get("command")
    if isinstance(command, str) and command.startswith(("factory ", "git ")) and (other := in_powershell(command)):
        made["powershell"] = other
    return made


def quoted(value: str) -> str:
    """One argument in quotes, whatever it holds; on Windows in the form for cmd."""
    value = _NOT_TYPED.sub("?", value)
    if WINDOWS:
        return _for_cmd(value.replace('"', "?"))
    return shlex.quote(value) if re.search(r'["$`\\!]', value) else f'"{value}"'


def _words(text: str) -> list[str]:
    return [quoted(inside or bare) if inside or not _BARE.fullmatch(bare) else bare for inside, bare in _WORD.findall(text)]


def _no_option(folder: str) -> str:
    return f"./{folder}" if folder.startswith("-") else folder


def _for_cmd(value: str) -> str:
    # cmd replaces %NAME% inside quotes too: each % stands outside them, behind ^, and the name between two is then none.
    # A backslash before a quote is doubled, or the program reads the quote as part of the argument.
    return '"' + re.sub(r"(\\*)%", r'\1\1"^%"', re.sub(r"(\\+)$", r"\1\1", value)) + '"'


def _value_of(word: str) -> str:
    """The argument a word of `_for_cmd` stands for."""
    parts = re.findall(r'"([^"]*)"|\^(%)|([^\s"])', word)
    return "".join(re.sub(r"(\\+)$", lambda run: run[1][:(len(run[1]) + 1) // 2], inside) + percent + bare for inside, percent, bare in parts)


def _for_powershell(value: str) -> str:
    # PowerShell 5.1 puts an argument with a space in quotes for the program and does not double a last backslash itself.
    if re.search(r"\s", value):
        value += value[len(value.rstrip("\\")):]
    return "'" + _SINGLE_QUOTES.sub(r"\1\1", value) + "'" if _POWERSHELL_READS.search(value) else f'"{value}"'
