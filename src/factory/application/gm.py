"""The General Manager (RC-017, ADR-0021): one run, its proposals, the dismissal of one. It holds no key and acts on nothing."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import factory.records_branch
from factory import general_manager
from factory import role_runs, shell, status
from factory.application import portfolio as portfolio_module, registry, views
from factory.application.context import _CODE, _epoch, Context, Result, resolve
from factory.application.errors import Refused, action, command
from factory.application.keys import _forbidden_credentials
from factory.application.plan_run import NOT_OPEN

from factory.application import seams

GM_SCHEDULE = {"windows": 'schtasks /Create /SC DAILY /ST 08:00 /TN "factory gm run" /TR "factory gm run"',
               "cron": "0 8 * * * factory gm run"}


def gm_schedule(context: Context) -> Result:
    """The line of the task scheduler of this machine; it runs nothing (IR-034)."""
    return Result("done", {"schedule": dict(GM_SCHEDULE)})


def gm_run(context: Context) -> Result:
    """One run of the General Manager: the portfolio of every registered project, one request to its own model, proposals as
    files of the human's state (FR-188, SR-054). Reads the clones only; holds no key; starts nothing; writes only its folder.
    A project that is not open is left out and named; if there is no other, the run is refused (issue #195)."""
    store = general_manager.Store(general_manager.folder())
    configured = context.config.roles.get(general_manager.ROLE, {})
    limit = general_manager.limit_of(configured)
    try:
        access = role_runs.access_for(general_manager.ROLE, configured, "")
        if role_runs.names_the_owner(access.credential, _forbidden_credentials(context, *registry.read())):
            raise role_runs.RoleRefused("the credential of the General Manager names the owner's own key or login; a role never uses it")
        refusal = general_manager.refusal_before(store, limit)
        if refusal:
            raise role_runs.RoleRefused(refusal)
        now = context.clock.now()
        portfolio, not_open = _only_open(portfolio_module.read(registry.read(), _epoch(context), _CODE))
        for project in not_open:
            context.report.note(f"left out: {project['project']}: {project['why']}", "yellow")
        if not_open and not (portfolio["projects"] or portfolio["errors"]):
            raise Refused(NOT_OPEN, "the General Manager did not run, every registered project is left out: "
                          + "; ".join(f"{project['project']}: {project['why']}" for project in not_open),
                          command("factory portfolio"))
        details = {p["project"]["id"]: general_manager.Details(
            Path(p["project"]["folder"]), factory.records_branch.RecordsBranch(p["project"]["folder"], remember_checks=True).read_records(),
            views.default_head(p["project"]["folder"])) for p in portfolio["projects"]}
        found = general_manager.candidates(portfolio, details, now)
        outcome = general_manager.run(store, found, access, seams._role_adapter(access, context.clock), limit, context.clock,
                                      str(registry.registry_file()), not_open)
    except role_runs.RoleRefused as exc:
        raise Refused("general_manager_refused", f"the General Manager did not run: {exc}",
                      action(f"set the table [roles.{general_manager.ROLE}] of the configuration file, then run {shell.in_words('factory gm run')} again")) from None
    record = outcome.run
    return Result("done", {"run": record["id"], "outcome": record["outcome"], "candidates": record["candidates"],
                           "left_out": len(record["left_out"]), "reason": record.get("reason"), "proposals": outcome.proposals,
                           "not_open": not_open},
                  command("factory gm proposals"))


def _only_open(portfolio: dict[str, Any]) -> tuple[dict[str, Any], list[dict[str, str]]]:
    """The portfolio with the open projects only, and the others, each with why its content reaches no model provider."""
    projects, not_open = [], []
    for project in portfolio["projects"]:
        folder = project["project"]["folder"]
        why = status.role_refusal(folder, views.default_head(folder))
        if why:
            not_open.append({"project": project["project"]["id"], "why": why})
        else:
            projects.append(project)
    return {**portfolio, "projects": projects}, not_open


def gm_proposals(context: Context, every: bool = False) -> Result:
    """The open proposals of the General Manager, ranked, each with its fact, reason, links and prepared command (FR-189);
    with `every` the dismissed ones too. Reads only."""
    store = general_manager.Store(general_manager.folder())
    runs = store.runs()
    found = [p for p in store.proposals() if every or p["state"] == general_manager.OPEN]
    found.sort(key=lambda p: (p["created"], p["rank"]), reverse=False)
    found.sort(key=lambda p: p["created"], reverse=True)
    last = {"run": runs[-1]["id"], "created": runs[-1]["created"], "outcome": runs[-1]["outcome"]} if runs else None
    return Result("done", {"proposals": found, "last_run": last})


def gm_dismiss(context: Context, proposal: str) -> Result:
    """Mark one proposal dismissed; nothing else changes, and nothing is acted on (FR-189)."""
    store = general_manager.Store(general_manager.folder())
    proposals = store.proposals()
    proposal_id = resolve(proposal, "PRP", [p["id"] for p in proposals])
    found = next(p for p in proposals if p["id"] == proposal_id)
    if found["state"] == general_manager.DISMISSED:
        return Result("nothing_to_do", {"proposal": proposal_id, "state": found["state"]})
    changed = general_manager.dismiss(store, found, context.clock.now())
    context.report.show(f"{proposal_id} dismissed; the fact stays in the portfolio until the human acts on it")
    return Result("done", {"proposal": proposal_id, "state": changed["state"]})
