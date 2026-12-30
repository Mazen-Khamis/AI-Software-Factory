"""Which key an operation signs with, and the checks before it: the guard, a person at the terminal, an open session.

Nothing is read before the guard has passed. An operation with the human key signs nothing without a person at
standard input; an operation of the command center signs with the key of an open session only, never with the human
key (ADR-0013, FR-174, ADR-0022).
"""

from __future__ import annotations

import dataclasses
from pathlib import Path

from factory import role_runs, session as session_module
from factory.application import guard, seams
from factory.application.context import _epoch
from factory.application.errors import Environment, Refused, Usage, action, command
from factory.merge import REASON_LENGTH


def _with_key(context, role: str) -> str:
    """The first thing every operation with a key does: the guard, then the terminal, then the path of the key."""
    _person_present(role)
    return context.config.key(role)


def _person_present(role: str) -> None:
    guard.require()
    if role != "recording" and not seams.stdin_is_terminal():
        raise Environment("no_terminal", f"a subcommand with the {role} key signs only with a terminal on standard input; "
                                         "nothing was signed",
                          action("run this command yourself, in a terminal"))


def _held_session(context) -> session_module.OpenSession | None:
    """The session whose key file lies in the state folder, or None: to read it, not to sign with it. A key file without a
    grant is refused."""
    try:
        return session_module.find_open(context.project, context.read())
    except session_module.SessionRefused as exc:
        raise Refused("session_without_grant", str(exc), command(context.command("session close"))) from None


def _open_session(context) -> session_module.OpenSession | None:
    """The session an operation signs with, for the project (owner/name) every check of the policy needs (SR-056), or None."""
    held = _held_session(context)
    return dataclasses.replace(held, project=context.name) if held is not None else None


def _session_lasts(context) -> bool:
    """Whether a session is open now: its key is there, and neither its end record nor its time has ended it."""
    held = _held_session(context)
    return held is not None and not held.over(context.read(), _epoch(context))


def _approving_key(context, session_only: bool = False) -> tuple[str | None, session_module.OpenSession | None]:
    """The key an approval of a change is signed with: the session key while a session is open, else the human key.

    The guard and the terminal come first in both cases (ADR-0013, point 6,
    RC-005). The path of the human key is not asked for while
    a session is open. With `session_only` the human key is never asked for.
    """
    if session_only:
        return None, _session_only(context, command(context.command("session open")))
    _person_present("human")
    opened = _open_session(context)
    if opened is None:
        return context.config.key("human"), None
    return None, opened


def _rejecting_key(context, run: str, reason: str | None, session_only: bool) -> tuple[str | None, session_module.OpenSession | None]:
    """The key a rejection is signed with: the human key, or with `session_only` the key of an open session (RC-005, O-8).

    The reason is checked first, before any key is asked for: plain text the
    human types, not empty and at most REASON_LENGTH characters.
    """
    if not isinstance(reason, str) or not reason.strip():
        raise Usage("reason_missing", "a rejection needs its reason: --reason \"<why>\"")
    if len(reason.strip()) > REASON_LENGTH:
        raise Usage("reason_too_long", f"the reason of a rejection has at most {REASON_LENGTH} characters; "
                                       f"this one has {len(reason.strip())}")
    if session_only:
        return None, _session_only(context, command(context.command(f'reject {run} --reason "<why>"')))
    return _with_key(context, "human"), None


def _session_only(context, without_a_session: dict[str, str]) -> session_module.OpenSession:
    """The open session that --session signs with, the way of the command center (FR-174, proposed).

    The human key is never asked for: without an open session the command is
    refused, and `without_a_session` is the next step. No terminal is needed:
    the session key asks nobody for anything.
    """
    guard.require()
    opened = _open_session(context)
    if opened is None:
        raise Refused("no_session", "no session is open; --session signs with the key of an open session only, never with "
                                    "the human key, and nothing was signed", without_a_session)
    return opened


def _session_for(context, kind: str, without_a_session: dict[str, str], *, task: str | None = None, plan: str | None = None,
                 cost: float | None = None) -> session_module.OpenSession:
    """The open session that --session signs a record of one of the kinds of ADR-0022 with, after every check of the core:
    the grant (time, count, end) and the policy at the head of the default branch with its scope (SR-056). Refused with
    every reason otherwise, and nothing is signed. `cost` is the budget of the plan an approval of a plan covers."""
    opened = _session_only(context, without_a_session)
    try:
        policy = session_module.read_policy(context.project, context.head)
    except session_module.PolicyInvalid as exc:
        raise Refused("policy_invalid", f"{exc}; nothing was signed", without_a_session) from None
    problems = opened.problems(context.read(), _epoch(context), policy) + policy.refusals(kind, context.name, task, plan, cost)
    if problems:
        raise Refused("outside_policy", "; ".join(dict.fromkeys(problems)) + "; nothing was signed", without_a_session)
    return opened


def _forbidden_credentials(context, *folders: Path) -> frozenset[str]:
    """What no role's credential may name (SR-053, SR-054): the owner's key variables and files, the gh login, and the session
    key of the project, or of every registered project for the General Manager, which belongs to none."""
    projects = folders or ((context.project,) if context.project else ())
    return role_runs.forbidden_credentials(context.config.human_key, context.config.recording_key,
                                           *(session_module.key_file(folder) for folder in projects))
