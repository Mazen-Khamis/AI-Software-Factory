"""The reading operations: inbox, status, chain, overview, portfolio, workflow, graph, use and the roles. They write no record."""

from __future__ import annotations

import re
from typing import Any

from factory import code_graph, local_cache, shell, use as use_module
from factory import roles as roles_module
from factory.application import drafts, lifecycle as lifecycle_module, network as network_module, network_node as node_module, overview as overview_view, portfolio as portfolio_module, registry, seams, status_table, stops, views, workflow as workflow_module
from factory.application.context import _CODE, _epoch, _first_step, _task, Context, Result
from factory.application.errors import Refused, Usage, action
from factory.application.recording import records_of


def collect(repo_dir, github):
    """Read the records branch and, with GET requests only, the pull requests and check runs on GitHub."""
    records = records_of(repo_dir).read_records()
    pulls = {}
    for pull in sorted(github.pull_requests(), key=lambda p: p["number"]):
        pulls[pull["head"]["ref"]] = pull                      # the latest pull request of a branch
    heads = {r.data["implementation_commit"] for r in records if r.kind == "run"} - {"none"}
    checks = {head: github.check_runs(head) for head in sorted(heads)}
    return records, pulls, checks


def use_rows(repo_dir):
    """The use per access identifier and model, from the run records of the local records branch (CR-009)."""
    return use_module.use_by_access(records_of(repo_dir).read_records())


def inbox(context: Context) -> Result:
    """Everything that waits for the owner, each with its reason and the command that resolves it (FR-146)."""
    items = overview_view.inbox(context.project, context.read(), context.command)
    return Result("done", {"items": items, "count": len(items)}, _first_step(items))


def status(context: Context, every_run: bool = False) -> Result:
    """The table of runs: what the records and GitHub say about each; the latest STATUS_ROWS unless `every_run`.
    `shown["brief"]` holds the rows as the table shows them."""
    context.records                                        # a folder that is no project of the factory stops here
    records, pulls, checks = collect(context.project, context.github)
    rows = status_table.status_rows(records, pulls, checks, full=True)
    tasks = {r.data["run"]: r.data["task"] for r in records if r.kind == "workorder"}
    shown = rows if every_run else rows[-seams.STATUS_ROWS:]
    brief = status_table.status_rows(records, pulls, checks)[-len(shown):] if shown else []
    return Result("done", {"runs": [{"task": tasks[row["run"]], **row} for row in shown], "total": len(rows)},
                  context.next_from_inbox(), shown={"brief": brief})


def _kept(context: Context, name: str, derive) -> dict[str, Any]:
    """The answer of a reading view, kept in the local cache under everything it was derived from (FR-148).

    It is derived again when a branch, the configuration of the clone or the code of the factory moved.
    """
    key = local_cache.digest(views.snapshot(context.project), context.command(""), _CODE)
    data = local_cache.load(context.project, name).get(key)
    if data is None:
        data = derive(context.project, context.read(), context.command)
        local_cache.store(context.project, name, {key: data})
    return data


def _add_notes(context: Context, tasks: list[dict[str, Any]]) -> None:
    """Why the run of a task stopped last, where this machine knows more than the records. No part of what is kept: it
    changes with no branch."""
    for one in tasks:
        if stops.noted(context, one["id"]):
            one["last_stop"] = stops.last(context, one["id"], context.read())


def workflow(context: Context, task: str | None = None) -> Result:
    """The stages of the work on each task, each with its state, its records and the next command (FR-150, proposed).
    `shown["tasks"]` holds the tasks the command line shows: all, or the one named."""
    data = _kept(context, "workflow", workflow_module.workflow)
    tasks = [one for requirement in data["requirements"] for one in requirement["tasks"]]
    _add_notes(context, tasks)
    if task:
        wanted = _task(task)
        tasks = [one for one in tasks if one["id"] == wanted]
        if not tasks:
            raise Usage("unknown_task", f"the project has no task {wanted} at the head of its default branch")
    return Result("done", data, context.next_from_inbox(), shown={"tasks": tasks})


def lifecycle(context: Context) -> Result:
    """The chain of every task in nine links, from its intent to its merge (A-4 of the proposal for vision 1.4)."""
    return Result("done", lifecycle_module.lifecycle(context.project, context.read(), drafts.draft_list(context).data))


def overview(context: Context) -> Result:
    """The state of the project in one answer, from local records and the local clone only (FR-147, proposed)."""
    data = _kept(context, "overview", overview_view.overview)
    _add_notes(context, [task for requirement in data["requirements"] for task in requirement["tasks"]])
    return Result("done", data, _first_step(data["waiting"]))


def graph(context: Context) -> Result:
    """The graph of the code as an external tool wrote it into the project folder (FR-165, proposed). Runs no tool."""
    try:
        data = code_graph.read(context.project)
    except code_graph.GraphRefused as exc:
        raise Refused("graph_refused", str(exc), action(f"make the graph again: {code_graph.HOW_TO_MAKE}")) from None
    if not data["available"]:
        return Result("nothing_to_do", data, action(f"make a graph: {code_graph.HOW_TO_MAKE}"))
    return Result("done", data, context.next_from_inbox())


def _code_graph(context: Context) -> tuple[dict[str, Any] | None, str | None]:
    """The graph of the code, or None and why its file is not taken: the network is shown without it."""
    try:
        return code_graph.read(context.project), None
    except code_graph.GraphRefused as exc:
        return None, str(exc)


def network(context: Context) -> Result:
    """The engineering network of the project, from top to bottom, with what focus and impact show (FR-202)."""
    data = network_module.finished(context.project, _kept(context, "network", network_module.recorded), *_code_graph(context))
    if not data["nodes"]:
        return Result("nothing_to_do", data, action("the network begins with the first requirement on the default branch"))
    return Result("done", data)


def network_node(context: Context, node: str) -> Result:
    """What one node of the network holds, for the inspector (FR-202); `not_found` for a node the network has not."""
    found = next((one for one in network(context).data["nodes"] if one["id"] == node), None)
    if found is None:
        raise Usage("not_found", f"the network of this project has no node {node}", action("choose a node of the network"))
    project = node_module.Project(context.project, context.read(), context.head, overview_view.repository_or_none(context.project), *_code_graph(context))
    return Result("done", node_module.content(project, found))


def portfolio(context: Context) -> Result:
    """Every registered project in one answer, from the local clones only; GitHub is never asked (FR-178)."""
    folders = registry.read()
    data = portfolio_module.read(folders, _epoch(context), _CODE)
    if not folders:
        return Result("done", data, action(f"register a project: {shell.in_words('factory projects add FOLDER')}"))
    return Result("done", data, _first_step(data["inbox"]))


def chain(context: Context, requirement: str) -> Result:
    """The chain of a requirement: its tasks, their approvals, runs, evidence, decisions and merges (FR-120)."""
    if not re.fullmatch(r"REQ-\d{4}", requirement):
        raise Usage("identifier_malformed", f"{requirement!r} is not the identifier of a requirement (REQ-0001)")
    return Result("done", overview_view.chain(context.project, context.read(), requirement), context.next_from_inbox())


def use(context: Context) -> Result:
    """Use per access and model; a run that reported no usage counts as unknown, never as zero (CR-009).
    `shown["rows"]` holds the rows as `use_module.use_table` takes them."""
    rows = use_module.use_by_access(context.read())
    return Result("done", {"rows": use_module.as_data(rows)}, context.next_from_inbox(), shown={"rows": rows})


def roles_catalog(context: Context) -> Result:
    """The catalog of roles and the rules that pick the team of a plan (FR-185, IR-033, proposed). Reads nothing of a project;
    the configured model and provider of each role come from the configuration file, never a credential's value."""
    found = []
    for role in roles_module.CATALOG:
        configured = context.config.roles.get(role.key, {})
        found.append({**roles_module.as_data(role), "configured": {
            "model": configured.get("model"), "provider": configured.get("provider"),
            "credential": "set" if configured.get("credential") else "not set"}})
    return Result("done", {"roles": found})
