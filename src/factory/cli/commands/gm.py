"""The General Manager: `factory gm run`, `proposals` and `dismiss` (RC-017, ADR-0021). Each calls `factory.application.gm`."""

from __future__ import annotations

from typing import Any

from factory import shell
from factory.application import gm as manager, managers
from factory.cli.commands._shared import Result, Session


def gm_run(session: Session, args) -> Result:
    """One run of the General Manager, or with --schedule the line of the task scheduler of this machine (FR-188, IR-034)."""
    out = session.out
    if args.schedule:
        result = manager.gm_schedule(session)
        out.show("the line of the task scheduler of this machine, once a day at 08:00; the factory ships no scheduler (ADR-0021, point 2):")
        for name, line in result.data["schedule"].items():
            out.show(f"  {name}: {line}")
        return result
    result = manager.gm_run(session)
    data = result.data
    out.show(f"run {data['run']}: {data['outcome']}; {data['candidates']} candidate(s), {len(data['proposals'])} proposal(s), "
             f"{data['left_out']} left out" + (f"; {data['reason']}" if data["reason"] else ""))
    _gm_table(out, data["proposals"])
    return result


def gm_proposals(session: Session, args) -> Result:
    """The open proposals of the General Manager, ranked, each with its fact, reason, links and prepared command (FR-189)."""
    result = manager.gm_proposals(session, args.all)
    last = result.data["last_run"]
    if last:
        session.out.show(f"last run {last['run']} at {last['created']}: {last['outcome']}")
    else:
        session.out.show(f"the General Manager has not run yet: {shell.in_words('factory gm run')}")
    _gm_table(session.out, result.data["proposals"])
    return result


def gm_dismiss(session: Session, args) -> Result:
    """Mark one proposal, or one prepared action, dismissed; nothing else changes, and nothing is acted on (FR-189, FR-199)."""
    if args.proposal.startswith("PRA-"):
        return managers.gm_dismiss_prepared(session, args.proposal)
    return manager.gm_dismiss(session, args.proposal)


def _gm_table(out, proposals: list[dict[str, Any]]) -> None:
    out.table(("rank", "proposal", "project", "kind", "since", "fact", "command"),
              [(str(p["rank"]), p["id"], p["project"] or "portfolio", p["kind"], p["since"] or "-", p["fact"],
                shell.in_terminal(p["command"] or "-"))
               for p in proposals], empty="no proposal")
