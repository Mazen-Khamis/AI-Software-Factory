"""The reading subcommands: `inbox`, `status`, `chain`, `overview`, `portfolio`, `workflow`, `graph`, `use`, `roles`, `export` and `serve`."""

from __future__ import annotations

import re
from typing import Any

from factory import code_graph, local_cache, use as use_module
from factory import roles as roles_module
from factory.application import portfolio as portfolio_module, registry, views, workflow as workflow_module
from factory.application.config import ASSISTANT_PROJECTS, read_file
from factory.application.errors import Environment, Refused, Usage, action
from factory.cli.commands._shared import (
    _CODE,
    _epoch,
    _first_step,
    _plans_data,
    _task,
    names_a_project,
    records_of,
    Result,
    Session,
)

# The names the tests replace (`monkeypatch.setattr(commands, …)`) are looked up on the package at the time
# of the call, so that a replacement reaches every module of the package.
from factory.cli import commands as seams


STATUS_ROWS = 10                                     # how many runs `status` shows unless --all is given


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
WAITS = {"approve_states": "states to approve", "approve_change": "change to approve", "blocker": "blocker",
         "merge": "ready to merge", "open_run": "open run"}                             # what an inbox item says it waits for


def inbox(session: Session, args) -> Result:
    """Everything that waits for the owner, each with its reason and the command that resolves it (FR-146)."""
    items = views.inbox(session.project, session.read(), session.command)
    session.out.table(("waits", "task", "run", "reason", "command"),
                      [(WAITS[i["kind"]], i["task"], views.short(i["run"]) if i["run"] else "-", i["reason"], i["command"] or "-")
                       for i in items],
                      empty=None)                          # an empty inbox is said once, by the line Next:
    return Result("done", {"items": items, "count": len(items)}, _first_step(items))


def status(session: Session, args) -> Result:
    """The table of runs: what the records and GitHub say about each."""
    session.records                                        # a folder that is no project of the factory stops here
    records, pulls, checks = collect(session.project, session.github)
    rows = views.status_rows(records, pulls, checks, full=True)
    tasks = {r.data["run"]: r.data["task"] for r in records if r.kind == "workorder"}
    shown = rows if args.all else rows[-seams.STATUS_ROWS:]
    brief = views.status_rows(records, pulls, checks)[-len(shown):] if shown else []
    session.out.table(views.COLUMNS, [[views.short(row["run"]), *(row[c] for c in views.COLUMNS[1:])] for row in brief],
                      empty="no run on the records branch")
    if len(shown) < len(rows):
        session.out.show(f"the latest {len(shown)} of {len(rows)} runs; --all shows every run")
    return Result("done", {"runs": [{"task": tasks[row["run"]], **row} for row in shown], "total": len(rows)},
                  session.next_from_inbox())


def _kept(session: Session, name: str, derive) -> dict[str, Any]:
    """The answer of a reading view, kept in the local cache under everything it was derived from (FR-148).

    It is derived again when a branch, the configuration of the clone or the code of the factory moved.
    """
    key = local_cache.digest(views.snapshot(session.project), session.command(""), _CODE)
    data = local_cache.load(session.project, name).get(key)
    if data is None:
        data = derive(session.project, session.read(), session.command)
        local_cache.store(session.project, name, {key: data})
    return data


def workflow(session: Session, args) -> Result:
    """The stages of the work on each task, each with its state, its records and the next command (FR-150, proposed)."""
    data = _kept(session, "workflow", workflow_module.workflow)
    tasks = [task for requirement in data["requirements"] for task in requirement["tasks"]]
    if args.task:
        wanted = _task(args.task)
        tasks = [task for task in tasks if task["id"] == wanted]
        if not tasks:
            raise Usage("unknown_task", f"the project has no task {wanted} at the head of its default branch")
    session.out.table(("task", "stage", "state", "why", "next"),
                      [(task["id"], stage["id"], stage["state"], stage["text"], stage["command"] or "-")
                       for task in tasks for stage in task["stages"]], empty="no task on the default branch")
    for text in data["unreadable"]:
        session.out.show(text)
    return Result("done", data, session.next_from_inbox())


def overview(session: Session, args) -> Result:
    """The state of the project in one answer, from local records and the local clone only (FR-147, proposed)."""
    data = _kept(session, "overview", views.overview)
    out, light = session.out, data["light"]
    out.show(f"{data['frame']['project']}  {light['status']}  ({light['rule']}): {light['text']}")
    out.table(("requirement", "task", "status", "runs", "latest run"),
              [(r["id"], t["id"], t["status"], str(t["runs"]), views.short(t["latest_run"] or "-"))
               for r in data["requirements"] for t in r["tasks"]], empty="no task on the default branch")
    out.table(("run", "task", "outcome", "phase", "evidence", "approval"),
              [(views.short(r["run"]), r["task"], r["outcome"], views.PHASE_TEXT[r["phase"]],
                ", ".join(e["result"] for e in r["evidence"]) or "-", "approved" if r["approvals"] else "-")
               for r in data["runs"]], empty="no run on the records branch")
    for text in data["unreadable"]:
        out.show(text)
    sums, use = data["summary"], data["summary"]["use"]
    out.show("verification: " + ", ".join(f"{count} {result}" for result, count in sums["evidence"].items())
             + f"; estimated cost {use['estimated_cost_usd']:.4f} USD over {use['runs']} runs, an estimate of the agent's tool, "
             f"not billed ({use['runs_without_estimate']} without estimate)")
    out.show(f"{len(data['waiting'])} waiting (factory inbox). Not shown, because only GitHub knows it: "
             + "; ".join(data["needs_github"]))
    return Result("done", data, _first_step(data["waiting"]))


def graph(session: Session, args) -> Result:
    """The graph of the code as an external tool wrote it into the project folder (FR-165, proposed). Runs no tool."""
    try:
        data = code_graph.read(session.project)
    except code_graph.GraphRefused as exc:
        raise Refused("graph_refused", str(exc), action(f"make the graph again: {code_graph.HOW_TO_MAKE}")) from None
    if not data["available"]:
        session.out.show("no graph of the code: the project folder has no graphify-out/graph.json")
        return Result("nothing_to_do", data, action(f"make a graph: {code_graph.HOW_TO_MAKE}"))
    origin = data["origin"]
    session.out.show(f"{len(data['nodes'])} nodes, {len(data['links'])} links, made by {origin['tool']} {origin['version']} "
                     f"at {origin['generated_at']}, from the commit {origin.get('commit', 'not recorded')[:12]}"
                     + ("; more than one answer carries, the rest is left out" if data["truncated"] else ""))
    return Result("done", data, session.next_from_inbox())


def export(session: Session, args) -> Result:
    """Write a static, read-only snapshot of the command center of an open project (FR-166). Writes no record."""
    from factory.center import export as public
    try:
        records = session.read()
        files = public.write(args.public, public.answers(session.project, records, _plans_data(session, records)))
    except public.ExportRefused as exc:
        raise Refused("export_refused", str(exc), action("nothing was written")) from None
    session.out.show(f"{len(files)} files written to {args.public}; open index.html in a browser, or host the folder as it is")
    return Result("done", {"folder": str(args.public), "files": files}, session.next_from_inbox())


def serve(session: Session, args) -> Result:
    """The command center on 127.0.0.1, read-only, until Ctrl+C (IR-025, proposed). Signs nothing, writes no record.

    With a project named by --project, FACTORY_PROJECT or the working directory
    it shows that project; without one it shows the registered projects (IR-030).
    """
    from factory.center import adapters, assistant, server
    if args.mock and not adapters.FIXTURES.is_dir():
        raise Environment("fixtures_missing", f"the fixtures of the contract are not at {adapters.FIXTURES}",
                          action("install the factory again, or run it from a checkout of its repository"))
    named = names_a_project(session.config)
    if args.mock:
        adapter, use_log = adapters.MockAdapter(), None            # the mock has no project and keeps no use
    elif named:
        adapter, use_log = adapters.LiveAdapter(session.project), local_cache.state_folder(session.project) / assistant.USE_LOG
    else:                                                          # the use of the assistant is kept beside the registry
        adapter, use_log = adapters.RegistryAdapter(), local_cache.state_folder(registry.registry_file().parent) / assistant.USE_LOG
        session.out.note("name a project with --project to show that one")
    try:
        listed = tuple(read_file().get(ASSISTANT_PROJECTS, ()))
        address = server.serve(adapter, args.port, session.out.note, assistant.access_from_environment(use_log, listed))
    except OSError as exc:
        raise Environment("port_not_usable", f"the port {args.port} on 127.0.0.1 cannot be used: {exc}",
                          action("name another port with --port")) from None
    return Result("done", {"address": address, "mock": args.mock, "registry": not (args.mock or named)})


def portfolio(session: Session, args) -> Result:
    """Every registered project in one answer, from the local clones only; GitHub is never asked (FR-178)."""
    folders = registry.read()
    data = portfolio_module.read(folders, _epoch(session), _CODE)
    out = session.out

    def setup(found: dict[str, Any] | None) -> str:
        return f"{found['result']} {found['at']}" if found else "-"

    out.table(("project", "light", "waits", "blockers", "session", "doctor", "init", "last activity"),
              [(p["project"]["id"], f"{p['light']['status']} ({p['light']['rule']})", str(len(p["waiting"])), str(len(p["blockers"])),
                "open" if p["session"]["open"] else "-", setup(p["setup"]["doctor"]), setup(p["setup"]["init"]),
                p["last_activity"]["at"] if p["last_activity"] else "-") for p in data["projects"]],
              empty=f"no project is registered in {data['registry']}")
    for problem in data["errors"]:
        out.show(f"{problem['folder']}: cannot be read ({problem['code']}): {problem['text']}", "red")
    out.table(("project", "waits", "task", "run", "reason", "command"),
              [(i["project"], WAITS[i["kind"]], i["task"], views.short(i["run"]) if i["run"] else "-", i["reason"], i["command"] or "-")
               for i in data["inbox"]], empty=None)
    if not folders:
        return Result("done", data, action("register a project: factory projects add FOLDER"))
    return Result("done", data, _first_step(data["inbox"]))


def _state(text: str) -> str:
    return text[:19] + "…" if text.startswith("sha256:") else text


def chain(session: Session, args) -> Result:
    """The chain of a requirement, as a tree (FR-120)."""
    if not re.fullmatch(r"REQ-\d{4}", args.requirement):
        raise Usage("identifier_malformed", f"{args.requirement!r} is not the identifier of a requirement (REQ-0001)")
    data = views.chain(session.project, session.read(), args.requirement)
    tasks = []
    for task in data["tasks"]:
        tests = (["acceptance tests  state ", _state(task["tests"]["state"])],
                 [([path], []) for path in task["tests"]["acceptance_tests"] + task["tests"]["test_support"]])
        below = [tests]
        for approval in task["approvals"]:
            below.append(([f"approval of the states {approval['id']}  ", ("current" if approval["current"] else "stale", None),
                           "  " + "  ".join(f"{kind} {_state(state)}" for kind, state in approval["states"].items())], []))
        for run in task["runs"]:
            links = [([f"evidence {e['id']}  ", (e["result"], None), f"  test state {_state(e['test_state'])}"
                       f"  commit {e['implementation_commit'][:7]}"], []) for e in run["evidence"]]
            links += [([f"approval of the change {a['id']}  commit {a['commit'][:7]}  evidence {a['evidence']}"], [])
                      for a in run["approvals"]]
            links += [([f"rejection {r['id']}  commit {r['commit'][:7]}  ", ("rejected", None)], []) for r in run["rejections"]]
            links += [([f"blocker {b['id']}  {b['code']}  ", (b["decision"] or "open", None)], []) for b in run["blockers"]]
            if run["merge_commit"]:
                links.append(([f"merge commit {run['merge_commit'][:7]} on the default branch  ", ("merged", None)], []))
            commit = f"  commit {run['implementation_commit'][:7]}" if run["implementation_commit"] else ""
            below.append(([f"work order {run['work_order']}  base {run['base_commit'][:7]}  from {run['approval_of_states']}"],
                          [([f"run {run['run']}  ", (run["outcome"], None), commit, "  ",
                             (views.PHASE_TEXT[run["phase"]], None)], links)]))
        tasks.append(([f"task {task['id']}  ", (task["status"], None), f"  state {_state(task['state'])}"], below))
    if not tasks:
        tasks = [(["no task names this requirement"], [])]
    session.out.tree(([f"requirement {data['requirement']['id']}  state {_state(data['requirement']['state'])}"
                       f"  at {data['commit'][:7]}"], tasks))
    return Result("done", data, session.next_from_inbox())


def use(session: Session, args) -> Result:
    """Use per access and model; a run that reported no usage counts as unknown, never as zero (CR-009)."""
    rows = use_module.use_by_access(session.read())
    text = use_module.use_table(rows)
    if session.out.fancy and rows:
        lines = text.splitlines()
        session.out.table(use_module.COLUMNS, [line.split("  ") for line in _cells(lines[2:lines.index("")])])
        for line in lines[lines.index("") + 1:]:
            session.out.show(line)
    else:
        for line in text.splitlines():
            session.out.show(line)
    return Result("done", {"rows": use_module.as_data(rows)}, session.next_from_inbox())


def roles_catalog(session: Session, args) -> Result:
    """The catalog of roles and the rules that pick the team of a plan (FR-185, IR-033, proposed). Reads nothing of a project;
    the configured model and provider of each role come from the configuration file, never a credential's value."""
    found = []
    for role in roles_module.CATALOG:
        configured = session.config.roles.get(role.key, {})
        found.append({**roles_module.as_data(role), "configured": {
            "model": configured.get("model"), "provider": configured.get("provider"),
            "credential": "set" if configured.get("credential") else "not set"}})
    session.out.table(("role", "stage", "built", "selected when", "model"),
                      [(r["name"], r["stage"], "yes" if r["built"] else "not yet", r["rule"], r["configured"]["model"] or "-") for r in found])
    return Result("done", {"roles": found})


def _cells(lines: list[str]) -> list[str]:
    """The lines of an aligned text table with exactly two spaces between their cells."""
    return [re.sub(r" {2,}", "  ", line.strip()) for line in lines]
