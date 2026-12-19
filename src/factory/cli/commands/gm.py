"""The General Manager: `factory gm run`, `proposals` and `dismiss` (RC-017, ADR-0021)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import factory.records_branch
from factory import general_manager
from factory import role_runs
from factory.application import portfolio as portfolio_module, registry, views
from factory.application.errors import Refused, action, command
from factory.cli.commands._shared import _CODE, _epoch, _forbidden_credentials, resolve, Result, Session

# The names the tests replace (`monkeypatch.setattr(commands, …)`) are looked up on the package at the time
# of the call, so that a replacement reaches every module of the package.
from factory.cli import commands as seams


# ------------------------------------------------------------------ the General Manager (RC-017, ADR-0021, proposed)

GM_SCHEDULE = {"windows": 'schtasks /Create /SC DAILY /ST 08:00 /TN "factory gm run" /TR "factory gm run"',
               "cron": "0 8 * * * factory gm run"}


def gm_run(session: Session, args) -> Result:
    """One run of the General Manager: the portfolio of every registered project, one request to its own model, proposals as
    files of the human's state (FR-188, SR-054). Reads the clones only; holds no key; starts nothing; writes only its folder."""
    out = session.out
    if args.schedule:
        out.show("the line of the task scheduler of this machine, once a day at 08:00; the factory ships no scheduler (ADR-0021, point 2):")
        for name, line in GM_SCHEDULE.items():
            out.show(f"  {name}: {line}")
        return Result("done", {"schedule": dict(GM_SCHEDULE)})
    store = general_manager.Store(general_manager.folder())
    configured = session.config.roles.get(general_manager.ROLE, {})
    limit = general_manager.limit_of(configured)
    try:
        access = role_runs.access_for(general_manager.ROLE, configured, "")
        if role_runs.names_the_owner(access.credential, _forbidden_credentials(session, *registry.read())):
            raise role_runs.RoleRefused("the credential of the General Manager names the owner's own key or login; a role never uses it")
        refusal = general_manager.refusal_before(store, limit)
        if refusal:
            raise role_runs.RoleRefused(refusal)
        now = session.clock.now()
        portfolio = portfolio_module.read(registry.read(), _epoch(session), _CODE)
        details = {p["project"]["id"]: general_manager.Details(
            Path(p["project"]["folder"]), factory.records_branch.RecordsBranch(p["project"]["folder"], remember_checks=True).read_records(),
            views.default_head(p["project"]["folder"])) for p in portfolio["projects"]}
        found = general_manager.candidates(portfolio, details, now)
        outcome = general_manager.run(store, found, access, seams._role_adapter(access, session.clock), limit, session.clock,
                                      str(registry.registry_file()))
    except role_runs.RoleRefused as exc:
        raise Refused("general_manager_refused", f"the General Manager did not run: {exc}",
                      action(f"set the table [roles.{general_manager.ROLE}] of the configuration file, then run factory gm run again")) from None
    record = outcome.run
    out.show(f"run {record['id']}: {record['outcome']}; {record['candidates']} candidate(s), {len(outcome.proposals)} proposal(s), "
             f"{len(record['left_out'])} left out" + (f"; {record['reason']}" if record.get("reason") else ""))
    _gm_table(out, outcome.proposals)
    return Result("done", {"run": record["id"], "outcome": record["outcome"], "candidates": record["candidates"],
                           "left_out": len(record["left_out"]), "reason": record.get("reason"), "proposals": outcome.proposals},
                  command("factory gm proposals"))


def gm_proposals(session: Session, args) -> Result:
    """The open proposals of the General Manager, ranked, each with its fact, reason, links and prepared command (FR-189). Reads only."""
    store = general_manager.Store(general_manager.folder())
    runs = store.runs()
    found = [p for p in store.proposals() if args.all or p["state"] == general_manager.OPEN]
    found.sort(key=lambda p: (p["created"], p["rank"]), reverse=False)
    found.sort(key=lambda p: p["created"], reverse=True)
    last = {"run": runs[-1]["id"], "created": runs[-1]["created"], "outcome": runs[-1]["outcome"]} if runs else None
    if last:
        session.out.show(f"last run {last['run']} at {last['created']}: {last['outcome']}")
    else:
        session.out.show("the General Manager has not run yet: factory gm run")
    _gm_table(session.out, found)
    return Result("done", {"proposals": found, "last_run": last})


def gm_dismiss(session: Session, args) -> Result:
    """Mark one proposal dismissed; nothing else changes, and nothing is acted on (FR-189)."""
    store = general_manager.Store(general_manager.folder())
    proposals = store.proposals()
    proposal_id = resolve(args.proposal, "PRP", [p["id"] for p in proposals])
    proposal = next(p for p in proposals if p["id"] == proposal_id)
    if proposal["state"] == general_manager.DISMISSED:
        return Result("nothing_to_do", {"proposal": proposal_id, "state": proposal["state"]})
    changed = general_manager.dismiss(store, proposal, session.clock.now())
    session.out.show(f"{proposal_id} dismissed; the fact stays in the portfolio until the human acts on it")
    return Result("done", {"proposal": proposal_id, "state": changed["state"]})


def _gm_table(out, proposals: list[dict[str, Any]]) -> None:
    out.table(("rank", "proposal", "project", "kind", "since (UTC)", "fact", "command"),
              [(str(p["rank"]), p["id"], p["project"] or "portfolio", p["kind"], p["since"] or "-", p["fact"], p["command"] or "-")
               for p in proposals], empty="no proposal")
