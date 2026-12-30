"""The reading subcommands: `inbox`, `status`, `look`, `chain`, `overview`, `portfolio`, `workflow`, `graph`, `use` and `roles`.
Each calls its operation of `factory.application.read` and prints the result."""

from __future__ import annotations

import re

from factory import shell, use as use_module
from factory.application import platform_look, read as reading, status_table, views
from factory.cli.commands._shared import Result, Session, show_stop

WAITS = {"approve_states": "states to approve", "approve_change": "change to approve", "blocker": "blocker",
         "merge": "ready to merge", "open_run": "open run", "approve_plan": "plan to approve", "run_plan": "plan to run",
         "answer_draft": "questions to answer", "approve_draft": "draft to approve", "renew_draft": "intent to renew"}      # what an inbox item says it waits for


def inbox(session: Session, args) -> Result:
    """Everything that waits for the owner, each with its reason and the command that resolves it (FR-146)."""
    result = reading.inbox(session)
    session.out.table(("waits", "task", "run", "reason", "command"),
                      [(WAITS[i["kind"]], i["task"], views.short(i["run"]) if i["run"] else "-", i["reason"],
                        shell.in_terminal(i["command"] or "-"))
                       for i in result.data["items"]],
                      empty=None)                          # an empty inbox is said once, by the line Next:
    return result


def status(session: Session, args) -> Result:
    """The table of runs: what the records and GitHub say about each."""
    result = reading.status(session, args.all)
    brief, total = result.shown["brief"], result.data["total"]
    session.out.table(status_table.COLUMNS, [[views.short(row["run"]), *(row[c] for c in status_table.COLUMNS[1:])] for row in brief],
                      empty="no run on the records branch")
    if len(result.data["runs"]) < total:
        session.out.show(f"the latest {len(result.data['runs'])} of {total} runs; --all shows every run")
    return result


def look(session: Session, args) -> Result:
    """What GitHub says now about the runs that are not over (issue #149, W5)."""
    result = platform_look.look(session)
    dash = {"state": "-", "number": "-"}
    session.out.table(("run", "task", "agent job", "pr", "state", *views.CHECKS),
                      [(views.short(row["run"]), row["task"], (row["agent_job"] or dash)["state"], str((row["pull_request"] or dash)["number"]),
                        (row["pull_request"] or dash)["state"], *(check["state"] for check in row["checks"] or [dash] * len(views.CHECKS)))
                       for row in result.data["runs"]], empty="no run is open; GitHub was not asked")
    return result


def workflow(session: Session, args) -> Result:
    """The stages of the work on each task, each with its state, its records and the next command (FR-150, proposed)."""
    result = reading.workflow(session, args.task)
    session.out.table(("task", "stage", "state", "why", "next"),
                      [(task["id"], stage["id"], stage["state"], stage["text"], shell.in_terminal(stage["command"] or "-"))
                       for task in result.shown["tasks"] for stage in task["stages"]], empty="no task on the default branch")
    for task in result.shown["tasks"]:
        show_stop(session.out, task["last_stop"], f"{task['id']} ")
    for text in result.data["unreadable"]:
        session.out.show(text)
    return result


def overview(session: Session, args) -> Result:
    """The state of the project in one answer, from local records and the local clone only (FR-147, proposed)."""
    result = reading.overview(session)
    data, out = result.data, session.out
    light = data["light"]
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
    return result


def graph(session: Session, args) -> Result:
    """The graph of the code as an external tool wrote it into the project folder (FR-165, proposed). Runs no tool."""
    result = reading.graph(session)
    data = result.data
    if not data["available"]:
        session.out.show("no graph of the code: the project folder has no graphify-out/graph.json")
        return result
    origin = data["origin"]
    session.out.show(f"{len(data['nodes'])} nodes, {len(data['links'])} links, made by {origin['tool']} {origin['version']} "
                     f"at {origin['generated_at']}, from the commit {origin.get('commit', 'not recorded')[:12]}"
                     + ("; more than one answer carries, the rest is left out" if data["truncated"] else ""))
    return result


def portfolio(session: Session, args) -> Result:
    """Every registered project in one answer, from the local clones only; GitHub is never asked (FR-178)."""
    result = reading.portfolio(session)
    data, out = result.data, session.out

    def setup(found) -> str:
        return f"{found['result']} {found['at']}" if found else "-"

    out.table(("project", "light", "waits", "blockers", "session", "doctor", "init", "last activity"),
              [(p["project"]["id"], f"{p['light']['status']} ({p['light']['rule']})", str(len(p["waiting"])), str(len(p["blockers"])),
                "open" if p["session"]["open"] else "-", setup(p["setup"]["doctor"]), setup(p["setup"]["init"]),
                p["last_activity"]["at"] if p["last_activity"] else "-") for p in data["projects"]],
              empty=f"no project is registered in {data['registry']}")
    for problem in data["errors"]:
        out.show(f"{problem['folder']}: cannot be read ({problem['code']}): {problem['text']}", "red")
    out.table(("project", "waits", "task", "run", "reason", "command"),
              [(i["project"], WAITS[i["kind"]], i["task"], views.short(i["run"]) if i["run"] else "-", i["reason"],
                shell.in_terminal(i["command"] or "-"))
               for i in data["inbox"]], empty=None)
    return result


def _state(text: str) -> str:
    return text[:19] + "…" if text.startswith("sha256:") else text


def chain(session: Session, args) -> Result:
    """The chain of a requirement, as a tree (FR-120)."""
    result = reading.chain(session, args.requirement)
    data = result.data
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
    return result


def use(session: Session, args) -> Result:
    """Use per access and model; a run that reported no usage counts as unknown, never as zero (CR-009)."""
    result = reading.use(session)
    rows = result.shown["rows"]
    text = use_module.use_table(rows)
    if session.out.fancy and rows:
        lines = text.splitlines()
        session.out.table(use_module.COLUMNS, [line.split("  ") for line in _cells(lines[2:lines.index("")])])
        for line in lines[lines.index("") + 1:]:
            session.out.show(line)
    else:
        for line in text.splitlines():
            session.out.show(line)
    return result


def roles_catalog(session: Session, args) -> Result:
    """The catalog of roles and the rules that pick the team of a plan (FR-185, IR-033, proposed). Reads nothing of a project."""
    result = reading.roles_catalog(session)
    session.out.table(("role", "stage", "built", "selected when", "model"),
                      [(r["name"], r["stage"], "yes" if r["built"] else "not yet", r["rule"], r["configured"]["model"] or "-")
                       for r in result.data["roles"]])
    return result


def _cells(lines: list[str]) -> list[str]:
    """The lines of an aligned text table with exactly two spaces between their cells."""
    return [re.sub(r" {2,}", "  ", line.strip()) for line in lines]
