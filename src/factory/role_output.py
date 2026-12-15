"""Reading the answer of a role tolerantly, with its meaning kept strict, and keeping an answer no review came of
(RC-016, FR-186, FR-187; the acceptance of 15 Dec 2026, in which four of five role runs failed at the parser).

A model answers the one object it was asked for in many forms: in a code fence, after a sentence of prose, as YAML, with
the verdict `OK` or `Changes requested`, with a path in the spelling of Windows or with a line number. The form is read
here; the meaning is not widened: any other verdict value, any path the diff does not touch and any severity outside
the forms still fail the role run (`factory.role_runs._review_problem`).

The raw answer of a failed role run is kept under `%USERPROFILE%\\.factory\\role-outputs\\<RR-id>.txt`: a file of the
human's state, never a record and never committed, so that the owner can read what the model said.
"""

from __future__ import annotations

import json
import os
import re
from dataclasses import replace
from pathlib import Path
from typing import Any

import yaml

OK, CHANGES_REQUESTED = "ok", "changes_requested"   # the two verdicts of a review (factory.role_runs imports them from here)
NO_PATH = "none"
NOT_REPORTED = "not reported"
OUTPUTS_FOLDER = "role-outputs"                     # beside config.toml in the state of the human
_FENCE = re.compile(r"```[A-Za-z]*[ \t]*\r?\n(.*?)```", re.S)
_FIELD_LINE = re.compile(r"^(verdict|findings)\s*:", re.M)
_LINE_SUFFIX = re.compile(r"(?::\d+(?:-\d+)?|#L\d+(?:-L?\d+)?)$")
_WORD_BREAK = re.compile(r"[\s-]+")
_NO_PATH_WORDS = ("", "none", "null", "n/a", "-")


# ------------------------------------------------------------------ the text of the model

def read_document(text: str, required: str) -> dict[str, Any] | None:
    """The one object the answer holds, known by its required field (`verdict` for a review, `ranked` for the General Manager):
    the first code fence that is such an object, else the whole text as JSON or YAML, else the text between the outermost
    braces, else the YAML from the first line `verdict:` or `findings:`. None when nothing is one. An object without the field
    is passed over: prose before a colon reads as YAML (`{"Looking at the diff": {...}}`), and a fence that quotes the diff is
    not the answer (the review of #116)."""
    for candidate in _candidates(text):
        data = _parse(candidate)
        if isinstance(data, dict) and required in data:
            return data
    return None


def _candidates(text: str):
    for match in _FENCE.finditer(text):
        yield match.group(1)
    yield text.strip()
    first, last = text.find("{"), text.rfind("}")
    if 0 <= first < last:
        yield text[first:last + 1]
    field = _FIELD_LINE.search(text)
    if field:
        yield text[field.start():]


def _parse(text: str) -> Any:
    try:
        return json.loads(text)
    except ValueError:
        pass
    try:
        return yaml.safe_load(text)
    except yaml.YAMLError:
        return None


# ------------------------------------------------------------------ the forms of the record

def conform(answer, checkout: Path | str):
    """The answer (`factory.role_runs.Answer`) with its verdict, severities and paths in the spelling of the record; nothing else
    changes."""
    return replace(answer, verdict=verdict_of(answer.verdict),
                   findings=tuple(replace(f, severity=f.severity.strip().lower(), path=path_of(f.path, checkout)) for f in answer.findings))


def verdict_of(value: Any) -> Any:
    """`ok` or `changes_requested` from the verdict as written, in any case, with spaces or hyphens for the underscore; any
    other value is returned as it is, so that the refusal names it."""
    if not isinstance(value, str):
        return value
    spelled = _WORD_BREAK.sub("_", value.strip().lower())
    return spelled if spelled in (OK, CHANGES_REQUESTED) else value


def path_of(path: str, checkout: Path | str) -> str:
    """A finding's path as the diff spells it: forward slashes, no `./`, relative to the checkout where it was absolute, without
    a trailing `:12`, `:12-20` or `#L12-L20` (the review record has no field for the line)."""
    text = _LINE_SUFFIX.sub("", str(path).strip().replace("\\", "/"))
    if text.lower() in _NO_PATH_WORDS:
        return NO_PATH
    root = Path(checkout).resolve().as_posix().rstrip("/") + "/"
    if os.path.normcase(text).startswith(os.path.normcase(root)):
        text = text[len(root):]
    while text.startswith("./"):
        text = text[2:]
    return text


# ------------------------------------------------------------------ the usage of two answers

def summed_usage(first: Any, second: Any) -> Any:
    """The usage of a role run that asked twice: the tokens and the estimate added where both answers report them, else
    `not reported`; two turns."""
    if not (isinstance(first, dict) and isinstance(second, dict)):
        return NOT_REPORTED
    tokens = _added(first.get("tokens"), second.get("tokens"))
    models = NOT_REPORTED
    if isinstance(first.get("models"), dict) and isinstance(second.get("models"), dict):
        models = {name: _added(first["models"].get(name), second["models"].get(name)) for name in {*first["models"], *second["models"]}}
    cost = _sum(first.get("estimated_cost_usd"), second.get("estimated_cost_usd"))
    return {**first, "models": models, "tokens": tokens, "estimated_cost_usd": cost, "turns": 2}


def _added(first: Any, second: Any) -> Any:
    if not (isinstance(first, dict) and isinstance(second, dict)):
        return NOT_REPORTED
    return {kind: _sum(first.get(kind), second.get(kind)) for kind in {*first, *second}}


def _sum(first: Any, second: Any) -> Any:
    numbers = all(type(value) in (int, float) for value in (first, second))
    return first + second if numbers else NOT_REPORTED


# ------------------------------------------------------------------ what is kept of a failed role run

def kept_path(role_run_id: str) -> Path:
    """Where the answers of a failed role run are kept: `.factory/role-outputs` in the home folder, beside the configuration file."""
    return Path(os.environ.get("USERPROFILE") or Path.home()) / ".factory" / OUTPUTS_FOLDER / f"{role_run_id}.txt"


def keep(role_run_id: str, texts: list[str], problems: list[str]) -> Path:
    """Writes every answer of the role run as the model gave it, each under the problem it had; returns the file.
    Raises OSError when the folder or the file cannot be written."""
    file = kept_path(role_run_id)
    file.parent.mkdir(parents=True, exist_ok=True)
    parts = [f"# answer {number}: {problem}\n{text.rstrip()}\n" for number, (text, problem) in enumerate(zip(texts, problems), 1)]
    file.write_text(f"# role run {role_run_id}: the answers of the model as they came, unsigned, not a record\n\n" + "\n".join(parts),
                    encoding="utf-8")
    return file


def kept_sentence(role_run_id: str, texts: list[str], problems: list[str]) -> str:
    """Keeps the answers and says where; when the file cannot be written, says that instead, so that the role run still ends."""
    try:
        return f"the answer of the model is kept at {keep(role_run_id, texts, problems)}"
    except OSError as exc:
        return f"the answer of the model could not be kept at {kept_path(role_run_id)}: {exc.strerror or exc}"

