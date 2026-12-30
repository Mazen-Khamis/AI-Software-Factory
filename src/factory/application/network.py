"""The engineering network of a project: its artifacts and records as nodes from top to bottom, and what links them (FR-202).

`recorded` derives the nodes and edges that a file of the default branch, a record or the history of Git states; every edge
names the source that proves it. `finished` adds the files each change touches, the links between them that an external tool
found in the code (`certainty` `derived`), and per node what the modes focus and impact show. Edges lead downward, in the
order of FR-202. What one node holds is in `network_node`. Nothing here writes, and nothing asks GitHub.
"""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any, Callable

from factory import code_graph, plan as plan_module
from factory.application import changed_files, overview as overview_view, parts, plan_state, views
from factory.records_branch import Record
from factory.status import (
    APPROVED, NOT_APPROVED, STALE, ArtifactError, ProjectRefused, current_states, derived_status, read_requirement, read_task,
)

# The order of FR-202, from top to bottom, with the kinds of node each layer holds
LAYERS = (("requirement", ("requirement",)), ("task", ("task",)), ("plan", ("plan",)), ("code", ("change", "file")), ("test", ("test",)),
          ("run", ("run",)), ("evidence", ("evidence",)), ("review", ("review", "decision")), ("release", ("merge",)))
KINDS = tuple(kind for _, kinds in LAYERS for kind in kinds)
RECORDED, DERIVED = "recorded", "derived"
FILE, RECORD, GIT, GRAPH = "file", "record", "git", "graph"            # what a source is
EMPTY = {"requirement": "no requirement is on the default branch yet", "task": "no task is on the default branch yet",
         "plan": "no plan is on the default branch yet", "change": "no run has made a change yet", "file": "no change touches a file yet",
         "test": "no task names an acceptance test yet", "run": "no run was started yet", "evidence": "no verification is recorded yet",
         "review": "no role has reviewed a change yet", "decision": "no change was approved or rejected yet", "merge": "no change is merged yet"}
# What FR-202 names and the core has no source for yet; the public view leaves both out (FR-166)
NO_SOURCE = {"architecture": "planned: the core reads no architecture of a project yet; the files its changes touch are shown",
             "release": "planned: the core records no release yet; the merges of the changes are shown"}
RUNS_AT_MOST, FILES_AT_MOST = 300, 500                                 # the newest runs, and the files of the newest changes
TITLE_AT_MOST = 120

Node = dict[str, Any]
Edge = dict[str, Any]
Source = tuple[str, str]                                                # its type and what it is called


def network(repo: Path | str, records: list[Record], graph: dict[str, Any]) -> dict[str, Any]:
    """The whole network, derived now; `graph` is the code graph as `code_graph.read` delivers it."""
    return finished(repo, recorded(repo, records), graph)


def node_id(kind: str, ref: str) -> str:
    """The identifier of a node, which may stand in an address: a path is named by its hash."""
    return f"{kind}.{hashlib.sha256(ref.encode('utf-8')).hexdigest()[:16] if kind in ('file', 'test') else ref}"


class _Recorded:
    """The nodes and edges that files, records and the history state; one that is found twice is one."""

    def __init__(self, repo: Path | str, records: list[Record]) -> None:
        self.repo, self.records, self.head = repo, records, views.default_head(repo)
        self.nodes: dict[str, Node] = {}
        self.edges: dict[tuple[str, str, str], Edge] = {}
        self.problems: dict[str, list[str]] = {}               # by kind, what could not be read
        self.known: dict[str, str | None] = {}                 # the merge commit of each run, asked of Git once
        self.runs = views.run_views(records)
        self.latest = {view.task: view.run for view in self.runs}
        self.tests: dict[str, tuple[str, list[str]]] = {}      # the current state of the tests of each task, and their nodes

    def node(self, kind: str, ref: str, title: str, state: str | None, tasks: list[str], source: Source,
             at: str | None = None, earlier: bool = False) -> str:
        """Add a node; `earlier` says that its task has moved past the run it belongs to. Returns the identifier."""
        made = {"id": node_id(kind, ref), "kind": kind, "ref": ref, "title": _title(title), "state": state, "at": at,
                "earlier": earlier, "tasks": [], "source": _source(source)}
        one = self.nodes.setdefault(made["id"], made)
        one["tasks"] = list(dict.fromkeys([*one["tasks"], *tasks]))
        one["earlier"] = one["earlier"] and earlier
        return one["id"]

    def edge(self, above: str, below: str, kind: str, source: Source) -> None:
        """Link two nodes that are there; the end of an edge that could not be read leaves it out."""
        if above in self.nodes and below in self.nodes:
            self.edges.setdefault((above, below, kind), _edge(above, below, kind, source))

    def problem(self, kind: str, text: str) -> None:
        self.problems.setdefault(kind, []).append(views.brief(text))

    def requirements(self) -> None:
        states = changed_files.states_in(self.repo, self.head, "requirements/")
        for requirement in overview_view.requirements_of(self.repo, self.head):
            path = f"requirements/{requirement}.yaml"
            try:
                statement = read_requirement(self.repo, self.head, requirement)["statement"]
                approval = approval_of(self.records, "requirement", requirement, states[path])
                self.node("requirement", requirement, statement, approval["state"], [], (FILE, path))
            except ArtifactError as exc:
                self.problem("requirement", f"{requirement} cannot be read: {exc}")

    def tasks(self) -> None:
        """The tasks with their acceptance tests."""
        for task in overview_view.tasks_of(self.repo, self.head):
            path, status, state = f"tasks/{task}.yaml", None, ""
            try:
                held = read_task(self.repo, self.head, task)
            except ArtifactError as exc:
                self.problem("task", f"{task} cannot be read: {exc}")
                continue
            try:
                status = derived_status(self.records, self.repo, self.head, task).status
                state = current_states(self.repo, self.head, task).tests
            except (ArtifactError, ProjectRefused) as exc:
                self.problem("task", f"the status of {task} cannot be derived: {exc}")
            one = self.node("task", task, held["instruction"], status, [task], (FILE, path))
            requirement = node_id("requirement", held["requirement"])
            self.edge(requirement, one, "asks_for", (FILE, path))
            if requirement in self.nodes:
                self.nodes[requirement]["tasks"].append(task)
            tests = [self.node("test", test, test, None, [task], (FILE, test)) for test in held["acceptance_tests"]]
            self.tests[task] = state, tests
            for test in tests:
                self.edge(one, test, "tested_by", (FILE, path))

    def plans(self) -> None:
        found = plan_state.states(self.repo, self.records, self.head, self.runs, self.known)
        for plan_id, (plan, state) in found.items():
            path, tasks = plan_module.plan_path(plan_id), plan_module.task_ids(plan)
            one = self.node("plan", plan_id, plan["goal"], state.code, tasks, (FILE, path))
            for task in tasks:
                self.edge(node_id("task", task), one, "planned_in", (FILE, path))
        unread = [plan for plan in plan_module.plans_of(self.repo, self.head) if plan not in found]
        if unread:
            self.problems["plan"] = overview_view.unreadable_plans(self.repo, self.head) or [f"the state of {plan} cannot be derived" for plan in unread]

    def run(self, view: views.RunView) -> None:
        """A run with its change, its evidence, the decisions on the change and its merge."""
        summary, order, earlier = views.run_summary(self.repo, view, self.known), view.order.data, self.latest[view.task] != view.run
        said, tasks, attempt = (RECORD, view.order.id), [view.task], order.get("attempt", 1)
        run = self.node("run", view.run, f"run of {view.task}" + (f", attempt {attempt}" if attempt > 1 else ""), summary["phase"], tasks,
                        (RECORD, view.record.id) if view.record else said, order["created"], earlier)
        self.edge(node_id("task", view.task), run, "worked_on_by", said)
        self.edge(node_id("run", order.get("after", "none")), run, "followed_by", said)
        plan = plan_module.plan_of_approval(self.records, order["starts_from"]["approval"])
        self.edge(node_id("plan", plan or "none"), run, "started", said)
        if view.head is None:
            return
        of_run = (RECORD, view.record.id)
        change = self.node("change", view.head, f"change {view.head[:7]} of {view.task}", summary["phase"], tasks, of_run, view.record.data["ended"], earlier)
        self.edge(node_id("task", view.task), change, "implemented_by", of_run)
        self.edge(change, run, "made_by", of_run)
        for evidence in view.evidence:
            self._evidence(view, run, evidence, earlier)
        for record in [*view.approvals, *view.rejections]:
            self._decision(change, record, tasks, earlier)
        if summary["merge_commit"]:
            commit = summary["merge_commit"]
            merge = self.node("merge", commit, f"merge {commit[:7]} of {view.task}", "merged", tasks, (GIT, commit))
            self.edge(change, merge, "merged_by", (GIT, commit))
            for approval in view.approvals:
                self.edge(node_id("decision", approval.id), merge, "allowed", (RECORD, approval.id))

    def _evidence(self, view: views.RunView, run: str, record: Record, earlier: bool) -> None:
        said, (state, tests) = (RECORD, record.id), self.tests.get(view.task, ("", []))
        one = self.node("evidence", record.id, f"verification of {view.task}: {record.data['result']}", record.data["result"], [view.task], said,
                        record.data["created"], earlier)
        self.edge(run, one, "verified_by", said)
        if record.data["test_state"] == state:                 # of an earlier state no file at the head says which tests it held
            for test in tests:
                self.edge(test, one, "ran_in", said)

    def _decision(self, change: str, record: Record, tasks: list[str], earlier: bool) -> None:
        said, approved = (RECORD, record.id), record.kind == "approval"
        one = self.node("decision", record.id, f"{record.kind} of the change of {tasks[0]}", "approved" if approved else "rejected", tasks, said,
                        record.data["created"], earlier)
        self.edge(change, one, "decided_by", said)
        self.edge(node_id("evidence", record.data["covers"][0].get("evidence", "none")), one, "covered_by", said)

    def reviews(self) -> None:
        for record in (record for record in self.records if record.kind == "review"):
            data, said = record.data, (RECORD, record.id)
            if node_id("run", data["run"]) not in self.nodes:
                continue                                       # of a run beyond RUNS_AT_MOST
            one = self.node("review", record.id, f"review of {data['task']} by the {data['role']}", data["verdict"], [data["task"]], said,
                            data["created"], self.latest[data["task"]] != data["run"])
            self.edge(node_id("run", data["run"]), one, "reviewed_by", said)
            self.edge(node_id("evidence", data["evidence"]), one, "read_by", said)


def recorded(repo: Path | str, records: list[Record], command: Callable[[str], str] | None = None) -> dict[str, Any]:
    """The nodes and edges that files, records and the history state, without the files of the changes. It depends on the
    branches only, so that its caller may keep it; `command` belongs to the form of such an answer and is not used."""
    made = _Recorded(repo, records)
    made.requirements()
    made.tasks()
    made.plans()
    shown = made.runs[-RUNS_AT_MOST:]
    for view in shown:
        made.run(view)
    made.reviews()
    changes = {view.head: [view.order.data["base_commit"], view.head] for view in shown if view.head}
    return {"commit": made.head, "nodes": list(made.nodes.values()), "edges": list(made.edges.values()), "problems": made.problems,
            "changes": list(changes.values()), "cut": {"run": len(made.runs) - len(shown)}}


def approval_of(records: list[Record], kind: str, ref: str, state: str) -> dict[str, Any]:
    """Whether an approval covers an artifact in its current state, in the words of `status`, and the latest one that does."""
    covering = [(record, cover) for record in records if record.kind == "approval" for cover in record.data["covers"]
                if cover["kind"] == kind and cover["ref"] == ref]
    current = [record for record, cover in covering if cover.get("state") == state]
    return {"state": APPROVED if current else STALE if covering else NOT_APPROVED, "record": current[-1] if current else None}


# ------------------------------------------------------------------- finished

def finished(repo: Path | str, found: dict[str, Any], graph: dict[str, Any] | None, refused: str | None = None) -> dict[str, Any]:
    """The network with the files of the changes, the links between them from the graph of the code, and what the modes show.
    `refused` says why the file of the graph was not taken."""
    nodes, edges, problems = [dict(node) for node in found["nodes"]], list(found["edges"]), dict(found["problems"])
    files, changed, unread, cut_files = _files(repo, found)
    nodes += files
    edges += changed
    if unread:
        problems["file"] = [f"this clone does not hold the commits of {unread} of {len(found['changes'])} changes"]
    used = _code_links({node["ref"]: node["id"] for node in files}, graph, repo) if graph else []
    order = {kind: place for place, kind in enumerate(KINDS)}
    nodes.sort(key=lambda node: order[node["kind"]])                       # within a kind the order they were found in
    _add_modes(nodes, edges + used)
    held = {kind: any(node["kind"] == kind for node in nodes) for kind in KINDS}
    made = {kind: parts.part_of(held[kind], EMPTY[kind], problems.get(kind)) for kind in KINDS}
    made["code_links"] = parts.unavailable(refused) if refused else parts.part_of(
        graph and graph["available"], "no graph of the code of this project was made yet")
    made |= {name: parts.unavailable(reason) for name, reason in NO_SOURCE.items()}
    return {"commit": found["commit"], "layers": [{"id": layer, "kinds": list(kinds)} for layer, kinds in LAYERS], "nodes": nodes,
            "edges": edges + used, "parts": made, "cut": {kind: count for kind, count in {**found["cut"], "file": cut_files}.items() if count}}


def _files(repo: Path | str, found: dict[str, Any]) -> tuple[list[Node], list[Edge], int, int]:
    """The files the changes touch, those of the newest changes first: their nodes, the edges to them, how many changes
    could not be read and how many files were left out."""
    held = changed_files.files_of_changes(repo, [tuple(change) for change in found["changes"]])
    changes = {node["ref"]: node for node in found["nodes"] if node["kind"] == "change"}
    nodes, edges, left_out = {}, [], set()
    for (_, head), paths in reversed(held.items()):
        for path in paths:
            if path not in nodes and len(nodes) >= FILES_AT_MOST:
                left_out.add(path)
                continue
            one = nodes.setdefault(path, {"id": node_id("file", path), "kind": "file", "ref": path, "title": path, "state": None, "at": None,
                                          "earlier": False, "tasks": [], "source": _source((GIT, head))})
            one["tasks"] = list(dict.fromkeys([*one["tasks"], *changes[head]["tasks"]]))
            edges.append(_edge(changes[head]["id"], one["id"], "changes", (GIT, head)))
    return list(nodes.values()), edges, len(found["changes"]) - len(held), len(left_out)


def _code_links(files: dict[str, str], graph: dict[str, Any], repo: Path | str) -> list[Edge]:
    """Which of these files is used by which other, as the tool that read the code says; never a record."""
    file_of = {node["id"]: files.get(code_graph.in_project(node["file"], Path(repo).resolve()) or "") for node in graph["nodes"] if node["file"]}
    made: dict[tuple[str, str], Edge] = {}
    for link in graph["links"]:
        user, used = file_of.get(link["source"]), file_of.get(link["target"])
        if not user or not used or user == used:
            continue
        one = made.setdefault((used, user), {**_edge(used, user, "used_by", (GRAPH, f"{code_graph.FOLDER}/{code_graph.FILE}")),
                                             "certainty": DERIVED, "provenance": link["provenance"]})
        one["provenance"] = min(one["provenance"], link["provenance"], key=code_graph.PROVENANCE.index)     # the surest link counts
    return list(made.values())


def _add_modes(nodes: list[Node], edges: list[Edge]) -> None:
    """Per node the nodes that focus and impact show, itself among them. Focus is the node and its neighbours; impact is what
    the edges lead down to. A plan that is reached from a task ends the way there: a task that changes loses the approval of
    that task only (FR-181), not that of the other tasks of the plan."""
    below: dict[str, list[str]] = {node["id"]: [] for node in nodes}
    beside: dict[str, dict[str, None]] = {node["id"]: {node["id"]: None} for node in nodes}
    for edge in edges:
        below[edge["from"]].append(edge["to"])
        beside[edge["from"]][edge["to"]] = beside[edge["to"]][edge["from"]] = None
    plans = {node["id"] for node in nodes if node["kind"] == "plan"}
    for node in nodes:
        reached, waiting = {node["id"]: None}, [node["id"]]
        while waiting:
            one = waiting.pop()
            if one in plans and one != node["id"]:
                continue
            for other in below[one]:
                if other not in reached:
                    reached[other] = None
                    waiting.append(other)
        node["focus"], node["impact"] = list(beside[node["id"]]), list(reached)


def _edge(above: str, below: str, kind: str, source: Source) -> Edge:
    return {"from": above, "to": below, "kind": kind, "certainty": RECORDED, "provenance": None, "source": _source(source)}


def _source(source: Source) -> dict[str, str]:
    return dict(zip(("type", "ref"), source))


def _title(text: str) -> str:
    line = " ".join(text.split())
    return line if len(line) <= TITLE_AT_MOST else line[:TITLE_AT_MOST - 1] + "…"
