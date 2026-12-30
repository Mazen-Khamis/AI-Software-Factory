"""The two managers in the terminal: `factory gm ask|show|new` and `factory ops ask|show|new|dismiss` (FR-197, FR-198). Each
calls `factory.application.managers`; the General Manager and the Operations Manager are printed by the same functions."""

from __future__ import annotations

import sys
from pathlib import Path

from factory.application import managers, seams
from factory.application.errors import Usage
from factory.application.manager_text import as_shown
from factory.cli.commands._shared import Result, Session


def gm_ask(session: Session, args) -> Result:
    """Ask the General Manager about the registered projects."""
    return _answered(session, managers.gm_ask(session, _question(session, args)))


def ops_ask(session: Session, args) -> Result:
    """Ask the Operations Manager about this project."""
    return _answered(session, managers.ops_ask(session, _question(session, args)))


def gm_show(session: Session, args) -> Result:
    return _conversation(session, managers.gm_show(session))


def ops_show(session: Session, args) -> Result:
    return _conversation(session, managers.ops_show(session))


def gm_new(session: Session, args) -> Result:
    return managers.gm_new(session)


def ops_new(session: Session, args) -> Result:
    return managers.ops_new(session)


def ops_dismiss(session: Session, args) -> Result:
    return managers.ops_dismiss(session, args.prepared)


def _question(session: Session, args) -> str:
    """The question from the file, or from standard input: never an argument, which other programs of the machine can read."""
    if args.file:
        try:
            return Path(args.file).read_text(encoding="utf-8-sig")
        except (OSError, UnicodeDecodeError) as exc:
            raise Usage("question_unreadable", f"the file {args.file} cannot be read: {type(exc).__name__}") from None
    if seams.stdin_is_terminal():
        session.out.show("your question, on one line:")
        return sys.stdin.readline()
    return sys.stdin.read()


def _answered(session: Session, result: Result) -> Result:
    turn = result.data["turn"]
    session.out.show(as_shown(turn))
    for one in turn["prepared"]:
        session.out.show(f"  prepared, not done: {one}", "yellow")
    _use(session, result.data["meter"])
    return result


def _conversation(session: Session, result: Result) -> Result:
    data, out = result.data, session.out
    if data["refused"]:
        out.show(f"the {data['name']} does not answer here: {data['refused']}", "yellow")
    for turn in data["turns"]:
        out.show(f"{turn['at']}  {turn['question']}")
        out.show(as_shown(turn) if turn["answer"] else f"no answer: {turn['error']['text']}")
    if not data["turns"]:
        out.show("no question yet; for example: " + " ".join(one["text"] for one in data["suggestions"]))
    out.table(("prepared", "action", "project", "subject", "state"),
              [(one["id"], one["title"], one["project"] or "-", one["subject"], one["state"]) for one in data["prepared"]], empty="nothing prepared")
    _use(session, data["meter"])
    return result


def _use(session: Session, meter: dict) -> None:
    parts = []
    for name, used in meter.items():
        cost = "cost not known" if used["estimated_cost_usd"] is None else f"about {used['estimated_cost_usd']:.4f} USD"
        more = f", {used['without_estimate']} without a price" if used["without_estimate"] and used["estimated_cost_usd"] is not None else ""
        parts.append(f"{name}: {used['questions']} question(s), {used['input_tokens'] + used['output_tokens']} tokens, {cost}{more}")
    session.out.show("; ".join(parts))
