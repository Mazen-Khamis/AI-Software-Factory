"""What the owner looks at: the table of runs, the inbox and the chain, derived from records.

Nothing here writes, and nothing here asks GitHub: every function takes the
records of the records branch as they are locally, and reads the artifacts of
the project with Git at the head of the local default branch. No status is
stored (DR-043); every view is derived again each time it is asked for.

Whether a change is merged is read from the local clone: the implementation
commit is part of the local default branch, or of `origin/<default branch>` as
it was fetched last. A clone that was not pulled shows a merged change as
ready to merge until it is.
"""

from __future__ import annotations

import re
import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

from factory.application import activity
from factory.application.config import repository_name
from factory.application.errors import Environment, Usage, action
from factory.records_branch import DEFAULT_BRANCH, RECORDS_BRANCH
from factory.status import (
    ArtifactError, ProjectRefused, Waiting, at_commit, current_states, derived_status, read_frame, read_requirement,
    read_task, start_permission,
)
from factory.verification import VERIFICATION_BLOCKERS

COLUMNS = ("run", "outcome", "pr", "state", "head", "evidence", "approval", "rejection", "blocker",
           "verify-trusted", "approval-gate")
CHECKS = ("verify-trusted", "approval-gate")
ACTIONS_APP = "github-actions"

# the phases of the life of a run (command-line.md, section 4.1), and how a run can have left it
AGENT, VERIFICATION, REVIEW, DECISION = "agent", "verification", "ready_for_review", "needs_decision"
TO_MERGE, MERGED, REJECTED, ENDED, CLOSED = "ready_to_merge", "merged", "rejected", "ended", "closed"
PHASES = (AGENT, VERIFICATION, REVIEW, DECISION, TO_MERGE, MERGED, REJECTED, ENDED, CLOSED)
PHASE_TEXT = {AGENT: "agent: open", VERIFICATION: "verification", REVIEW: "ready for review",
              DECISION: "needs a decision", TO_MERGE: "approved, ready to merge", MERGED: "merged",
              REJECTED: "rejected", ENDED: "ended, decided", CLOSED: "closed by a decision"}


def _git(repo: Path | str, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", str(repo), *args], stdin=subprocess.DEVNULL, capture_output=True, text=True)


def default_head(repo: Path | str, branch: str = DEFAULT_BRANCH) -> str:
    """The commit of the local default branch. Stops with exit 3 if the folder is no project of the factory."""
    if _git(repo, "rev-parse", "--git-dir").returncode != 0:
        raise Environment("project_not_found", f"{Path(repo).resolve()} is not a Git repository",
                          action("go to the clone of the project, or name it with --project"))
    found = _git(repo, "rev-parse", "--verify", "--quiet", f"refs/heads/{branch}^{{commit}}")
    if found.returncode != 0:
        raise Environment("project_not_set_up", f"the project {Path(repo).resolve()} has no branch {branch}",
                          action("set up the project (integration-setup.md, sections 1 to 4)"))
    if _git(repo, "rev-parse", "--verify", "--quiet", f"refs/heads/{RECORDS_BRANCH}^{{commit}}").returncode != 0:
        raise Environment("project_not_set_up", f"the project {Path(repo).resolve()} has no local branch {RECORDS_BRANCH}",
                          {"command": f"git fetch origin {RECORDS_BRANCH}:{RECORDS_BRANCH}"})
    return found.stdout.strip()


def snapshot(repo: Path | str, branch: str = DEFAULT_BRANCH) -> str:
    """What a view of a project is derived from, as one text: it changes when a view could change.

    The commits of the local default branch, of the records branch and of
    `origin/<default branch>` as it was fetched last, and the configuration of
    the clone, which holds the address of the remote. One call of Git.
    """
    refs = _git(repo, "for-each-ref", "--format=%(refname) %(objectname)", f"refs/heads/{branch}",
                f"refs/heads/{RECORDS_BRANCH}", f"refs/remotes/origin/{branch}").stdout
    try:
        configuration = (Path(repo) / ".git" / "config").read_text(encoding="utf-8", errors="replace")
    except OSError:
        configuration = ""
    return refs + configuration


# ------------------------------------------------------------------- status

_LONG_HASH = re.compile(r"sha256:[0-9a-f]{64}|\b[0-9a-f]{40}\b")


def brief(text: str) -> str:
    """A text for a person, with every commit cut to seven characters and every state to `sha256:` and twelve."""
    return _LONG_HASH.sub(lambda found: found[0][:19] + "…" if found[0].startswith("sha256:") else found[0][:7], text)


def short(identifier: str, full: bool = False) -> str:
    """`EV-20261126T224016Z-195f06` -> `EV…195f06`, so that a table fits a window."""
    if full or not identifier or "-" not in identifier:
        return identifier
    kind, *_, tail = identifier.split("-")
    return f"{kind}…{tail}"


def latest_check(checks: list[dict[str, Any]], name: str) -> str:
    """Conclusion of the latest check run of that name by GitHub Actions, or its status while it runs."""
    mine = [c for c in checks if c.get("name") == name and (c.get("app") or {}).get("slug") == ACTIONS_APP]
    if not mine:
        return "-"
    latest = max(mine, key=lambda c: (c.get("started_at") or "", c.get("id") or 0))
    return latest.get("conclusion") or latest.get("status") or "-"


def status_rows(records, pulls, checks, full: bool = False) -> list[dict[str, str]]:
    """One row per work order, oldest first.

    `records` are the records of the records branch (objects with `kind`,
    `id` and `data`), `pulls` maps a task branch to its pull request as the
    API reports it, and `checks` maps a commit to its check runs. Nothing is
    asked of anyone here, so the table can be made from recorded data.
    """
    by_kind: dict[str, list] = {}
    for record in records:
        by_kind.setdefault(record.kind, []).append(record)
    decided = {r.data["blocker"]: r.data["decision"] for r in by_kind.get("decision", [])}
    runs = {r.id: r.data for r in by_kind.get("run", [])}
    rows = []
    for order in by_kind.get("workorder", []):
        run_id, task = order.data["run"], order.data["task"]
        run = runs.get(run_id)
        head = run["implementation_commit"] if run and run["implementation_commit"] != "none" else None
        pull = pulls.get(f"factory/{task}/{run_id}")
        evidence = [r for r in by_kind.get("evidence", []) if r.data["agent_run"] == run_id]
        approvals = [r for r in by_kind.get("approval", []) if r.data["covers"][0].get("kind") == "change"
                     and r.data["covers"][0].get("commit") == head]
        rejections = [r for r in by_kind.get("rejection", []) if r.data["covers"][0].get("commit") == head]
        blockers = [r for r in by_kind.get("blocker", []) if r.data["affects"]["run"] == run_id]
        if pull is None:
            state = "-"
        elif pull.get("merged_at"):
            state = "merged"
        else:
            state = pull.get("state") or "-"
        commit_checks = checks.get(head, []) if head else []
        rows.append({
            "run": run_id,
            "outcome": run["outcome"] if run else "open",
            "pr": str(pull["number"]) if pull else "-",
            "state": state,
            "head": (head if full else head[:7]) if head else "-",
            "evidence": ", ".join(f"{short(e.id, full)} {e.data['result']}" for e in evidence) or "-",
            "approval": ", ".join(short(a.id, full) for a in approvals) or "-",
            "rejection": ", ".join(short(r.id, full) for r in rejections) or "-",
            "blocker": ", ".join(f"{short(b.id, full)} {b.data['reason']['code']} ({decided.get(b.id, 'open')})"
                                 for b in blockers) or "-",
            "verify-trusted": latest_check(commit_checks, "verify-trusted"),
            "approval-gate": latest_check(commit_checks, "approval-gate"),
        })
    return rows


def table(rows: list[dict[str, str]], columns: tuple[str, ...] = COLUMNS, empty: str = "no run on the records branch") -> str:
    """The rows as text, one line per run under one line of headings."""
    if not rows:
        return empty
    widths = {c: max(len(c), *(len(row[c]) for row in rows)) for c in columns}
    lines = ["  ".join(c.ljust(widths[c]) for c in columns).rstrip(),
             "  ".join("-" * widths[c] for c in columns)]
    lines += ["  ".join(row[c].ljust(widths[c]) for c in columns).rstrip() for row in rows]
    return "\n".join(lines)


# --------------------------------------------------------------------- runs

@dataclass
class RunView:
    """Everything the records say about one run."""
    run: str
    task: str
    order: Any                                             # the work order record
    record: Any = None                                     # the run record, if the run has one
    evidence: list = field(default_factory=list)
    approvals: list = field(default_factory=list)          # approvals of the change, for its head
    rejections: list = field(default_factory=list)
    blockers: list = field(default_factory=list)           # (blocker, its decision or None)
    closed: bool = False                                   # a human decided on its blocker `status_unknown`

    @property
    def head(self) -> str | None:
        commit = self.record.data["implementation_commit"] if self.record is not None else "none"
        return None if commit == "none" else commit

    @property
    def open_blockers(self) -> list:
        return [blocker for blocker, decision in self.blockers if decision is None]

    @property
    def passed(self) -> list:
        """The passed evidence for the head of the run, oldest first."""
        return [e for e in self.evidence if e.data["result"] == "passed" and e.data["implementation_commit"] == self.head]


def run_views(records) -> list[RunView]:
    """One view per work order, oldest first."""
    by_kind: dict[str, list] = {}
    for record in records:
        by_kind.setdefault(record.kind, []).append(record)
    decisions = {r.data["blocker"]: r for r in by_kind.get("decision", [])}
    runs = {r.id: r for r in by_kind.get("run", [])}
    views = []
    for order in by_kind.get("workorder", []):
        view = RunView(order.data["run"], order.data["task"], order, runs.get(order.data["run"]))
        head = view.head
        view.evidence = [r for r in by_kind.get("evidence", []) if r.data["agent_run"] == view.run]
        view.approvals = [r for r in by_kind.get("approval", []) if r.data["covers"][0].get("kind") == "change"
                          and head and r.data["covers"][0].get("commit") == head]
        view.rejections = [r for r in by_kind.get("rejection", []) if head and r.data["covers"][0].get("commit") == head]
        view.blockers = [(r, decisions.get(r.id)) for r in by_kind.get("blocker", []) if r.data["affects"]["run"] == view.run]
        view.closed = view.record is None and any(
            decision is not None and blocker.data["reason"]["code"] == "status_unknown" for blocker, decision in view.blockers)
        views.append(view)
    return views


def abandoned_tasks(records) -> dict[str, str]:
    """Each task whose latest blocker was decided `abandon`, with that decision: nothing of it waits for the owner (FR-146).

    An approval of its states that is newer than the decision takes the task up
    again, by hand, as a start needs one then (FR-066); such a task is not here.
    """
    task_of_blocker = {r.id: r.data["affects"]["task"] for r in records if r.kind == "blocker"}
    abandoned: dict[str, str] = {}
    for record in records:
        if record.kind == "decision" and record.data["decision"] == "abandon" and record.data["blocker"] in task_of_blocker:
            abandoned[task_of_blocker[record.data["blocker"]]] = record.id
        elif record.kind == "blocker":
            abandoned.pop(record.data["affects"]["task"], None)
        elif record.kind == "approval":
            for covered in record.data["covers"]:
                if covered.get("kind") == "task":
                    abandoned.pop(covered["ref"], None)
    return abandoned


def merge_commit(repo: Path | str, view: RunView, branch: str = DEFAULT_BRANCH, known: dict | None = None) -> str | None:
    """The commit of the default branch that merged the change of a run, as far as the local clone knows, or None.

    `known` keeps the answer per run for one derivation, so that a view made of several views asks Git once.
    """
    if known is None:
        return _merge_commit(repo, view, branch)
    if view.run not in known:
        known[view.run] = _merge_commit(repo, view, branch)
    return known[view.run]


def _merge_commit(repo: Path | str, view: RunView, branch: str) -> str | None:
    head = view.head
    if head is None:
        return None
    for ref in (f"refs/heads/{branch}", f"refs/remotes/origin/{branch}"):
        if _git(repo, "merge-base", "--is-ancestor", head, ref).returncode != 0:
            continue
        listed = _git(repo, "rev-list", "--first-parent", "--parents", f"{view.order.data['base_commit']}..{ref}")
        for line in reversed(listed.stdout.splitlines()):
            commit, *parents = line.split()
            if head in parents[1:] or commit == head:
                return commit
        return head
    return None


def phase_of(view: RunView, merged: bool = False) -> str:
    """Where a run is in its life (section 4.1), from its records alone and from whether its change is merged."""
    if merged:
        return MERGED
    if view.open_blockers:
        return DECISION
    if view.record is None:
        return CLOSED if view.closed else AGENT
    if view.record.data["outcome"] != "completed":
        return ENDED
    if view.rejections:
        return REJECTED
    if any(blocker.data["reason"]["code"] in (*VERIFICATION_BLOCKERS, "base_moved") for blocker, _ in view.blockers):
        return ENDED                                       # decided: the task goes on with a new run
    if any(e.data["result"] == "failed" and e.data["implementation_commit"] == view.head for e in view.evidence):
        return ENDED                                       # a task of a plan: a correction attempt follows (RC-015, proposed)
    if not view.passed:
        return VERIFICATION
    latest = view.passed[-1].id
    if any(a.data["covers"][0].get("evidence") == latest for a in view.approvals):
        return TO_MERGE
    return REVIEW


def run_summary(repo: Path | str, view: RunView, known: dict | None = None) -> dict[str, Any]:
    """One run with everything the records say about it, identifiers in full."""
    merged = merge_commit(repo, view, known=known)
    return {
        "run": view.run, "task": view.task, "work_order": view.order.id,
        "base_commit": view.order.data["base_commit"],
        "approval_of_states": view.order.data["starts_from"]["approval"],
        "outcome": view.record.data["outcome"] if view.record is not None else "open",
        "phase": phase_of(view, merged is not None),
        "implementation_commit": view.head,
        "evidence": [{"id": e.id, "result": e.data["result"], "test_state": e.data["test_state"],
                      "implementation_commit": e.data["implementation_commit"]} for e in view.evidence],
        "approvals": [{"id": a.id, "commit": a.data["covers"][0]["commit"], "evidence": a.data["covers"][0]["evidence"],
                       "grade": a.data.get("grade")} for a in view.approvals],      # grade 1: signed by the core (RC-015, proposed)
        "rejections": [{"id": r.id, "commit": r.data["covers"][0]["commit"]} for r in view.rejections],
        "blockers": [{"id": b.id, "code": b.data["reason"]["code"], "decision": d.data["decision"] if d is not None else None}
                     for b, d in view.blockers],
        "merge_commit": merged,
    }


# -------------------------------------------------------------------- inbox

@at_commit
def tasks_of(repo: Path | str, commit: str) -> list[str]:
    """The identifiers of the tasks the project has at the commit."""
    listed = _git(repo, "ls-tree", "--name-only", commit, "tasks/")
    names = [Path(line).name for line in listed.stdout.splitlines()]
    return sorted(name[:-5] for name in names if name.startswith("TASK-") and name.endswith(".yaml"))


def inbox(repo: Path | str, records, command: Callable[[str], str] = lambda text: f"factory {text}",
          known: dict | None = None) -> list[dict[str, Any]]:
    """Everything that waits for the owner, each with its reason and the command that resolves it (FR-146).

    In this order: states to approve, changes with passed evidence and no
    approval, open blockers, changes approved and ready to merge, open runs.
    `command` makes the text of a command from its arguments.
    """
    head = default_head(repo)
    views = run_views(records)
    phases = {view.run: phase_of(view, merge_commit(repo, view, known=known) is not None) for view in views}
    latest = {view.task: view for view in views}                      # the latest run of each task; views are oldest first
    merged = {task for task, view in latest.items() if phases[view.run] == MERGED}
    abandoned = abandoned_tasks(records)
    items: list[dict[str, Any]] = []

    def item(kind: str, task: str, run: str | None, record: str | None, reason: str, text: str) -> None:
        items.append({"kind": kind, "task": task, "run": run, "record": record, "reason": brief(reason), "command": command(text)})

    for task in tasks_of(repo, head):
        if task in merged or task in abandoned:
            continue                              # merged or abandoned: a new approval of states permits nothing it waits for
        try:
            permission = start_permission(records, repo, head, task)
        except (ArtifactError, ProjectRefused) as exc:
            item("approve_states", task, None, None, f"the states of {task} cannot be read: {exc}", f"chain {task}")
            items[-1]["command"] = None
            continue
        if isinstance(permission, Waiting):
            item("approve_states", task, None, None, "; ".join(permission.reasons[:2]), f"approve task {task}")
    for view in views:
        if phases[view.run] == REVIEW:
            evidence = view.passed[-1]
            item("approve_change", view.task, view.run, evidence.id,
                 f"the change {view.head} of {view.task} has the passed evidence {evidence.id} and no approval",
                 f"approve change {view.run}")
    decided = {r.data["blocker"] for r in records if r.kind == "decision"}
    for blocker in (r for r in records if r.kind == "blocker" and r.id not in decided):
        run = blocker.data["affects"]["run"]
        item("blocker", blocker.data["affects"]["task"], None if run == "none" else run, blocker.id,
             f"{blocker.data['reason']['code']}: {blocker.data['reason']['text']}",
             f'decide {blocker.id} retry --note "<why>"')
    for view in views:
        if phases[view.run] == TO_MERGE:
            item("merge", view.task, view.run, view.approvals[-1].id,
                 f"the change {view.head} of {view.task} is approved with {view.approvals[-1].id} and not merged",
                 f"merge {view.run}")
    for view in views:
        if phases[view.run] in (AGENT, VERIFICATION):
            what = "has no run record yet" if phases[view.run] == AGENT else "is completed and its verification is not recorded"
            item("open_run", view.task, view.run, view.order.id, f"the run of {view.task} {what}", f"resume {view.run}")
    return items


# -------------------------------------------------------------------- chain

def chain(repo: Path | str, records, requirement: str, known: dict | None = None) -> dict[str, Any]:
    """The chain of a requirement, each link with the state or commit it refers to (FR-120).

    requirement -> tasks -> approved states -> work orders and runs ->
    evidence -> approval of the change -> merge commit. The states are those
    of the artifacts at the head of the local default branch.
    """
    head = default_head(repo)
    if _git(repo, "cat-file", "-e", f"{head}:requirements/{requirement}.yaml").returncode != 0:
        raise Usage("unknown_requirement", f"the project has no requirement {requirement} at the head {head[:7]} of its default branch")
    views = run_views(records)
    tasks = []
    state_of_requirement = None
    for task_id in tasks_of(repo, head):
        task = read_task(repo, head, task_id)
        if task["requirement"] != requirement:
            continue
        states = current_states(repo, head, task_id)
        state_of_requirement = states.requirement
        derived = derived_status(records, repo, head, task_id)
        approvals = []
        for approval in records:
            covers = approval.data["covers"] if approval.kind == "approval" else []
            if not any(c.get("kind") in ("task", "tests") and c.get("ref") == task_id for c in covers):
                continue
            approved = {c["kind"]: c["state"] for c in covers}
            approvals.append({"id": approval.id, "states": approved, "current": approved == states.as_dict()})
        tasks.append({
            "id": task_id, "state": states.task, "status": derived.status, "frame_state": states.frame,
            "tests": {"state": states.tests, "acceptance_tests": list(task["acceptance_tests"]),
                      "test_support": list(task["test_support"])},
            "approvals": approvals,
            "runs": [run_summary(repo, view, known) for view in views if view.task == task_id],
        })
    if state_of_requirement is None:                       # no task names it: its state is that of its file alone
        from factory.records import state_of
        state_of_requirement = state_of(repo, head, [f"requirements/{requirement}.yaml"])
    return {"requirement": {"id": requirement, "state": state_of_requirement}, "commit": head, "tasks": tasks}


# ----------------------------------------------------------------- overview

LATEST_RUNS = 10
# What `overview` leaves out, because only GitHub knows it.
NEEDS_GITHUB = ("the number and the state of the pull request of a run",
                "the check runs verify-trusted and approval-gate as GitHub reports them")
# The traffic light of a project (command-line.md, section 4.2): the first rule that holds decides.
LIGHT_RULES = (("blocker_open", "blocked"), ("states_unreadable", "unknown"), ("decision_waiting", "attention"),
               ("run_in_progress", "attention"))
DECISIONS_WAITING = ("approve_states", "approve_change", "merge")


def exceptions(items: list[dict[str, Any]], unreadable: list[str]) -> list[dict[str, Any]]:
    """Everything that keeps the light from `ok`, one entry per waiting item, in the order of the rules of section 4.2."""
    found = [{"rule": "states_unreadable", "text": text, "record": None, "command": None} for text in unreadable]
    for item in items:
        if item["kind"] in DECISIONS_WAITING:
            rule = "decision_waiting" if item["command"] else "states_unreadable"
        else:
            rule = "blocker_open" if item["kind"] == "blocker" else "run_in_progress"
        found.append({"rule": rule, "text": item["reason"], "record": item["record"], "command": item["command"]})
    order, status = [rule for rule, _ in LIGHT_RULES], dict(LIGHT_RULES)
    return [{**entry, "status": status[entry["rule"]]} for entry in sorted(found, key=lambda entry: order.index(entry["rule"]))]


def light(items: list[dict[str, Any]], unreadable: list[str]) -> dict[str, Any]:
    """The traffic light of a project: the rule of its first exception, with the reason and the records of that rule."""
    found = exceptions(items, unreadable)
    if not found:
        return {"status": "ok", "rule": "nothing_waits", "text": "nothing waits for the human", "records": []}
    same = [entry for entry in found if entry["rule"] == found[0]["rule"]]
    more = f" (and {len(same) - 1} more)" if len(same) > 1 else ""
    return {"status": same[0]["status"], "rule": same[0]["rule"], "text": same[0]["text"] + more,
            "records": [entry["record"] for entry in same if entry["record"]]}


@at_commit
def requirements_of(repo: Path | str, commit: str) -> list[str]:
    """The identifiers of the requirements the project has at the commit."""
    listed = _git(repo, "ls-tree", "--name-only", commit, "requirements/")
    names = [Path(line).name for line in listed.stdout.splitlines()]
    return sorted(name[:-5] for name in names if name.startswith("REQ-") and name.endswith(".yaml"))


def overview(repo: Path | str, records, command: Callable[[str], str] = lambda text: f"factory {text}") -> dict[str, Any]:
    """The state of a project in one answer, from the local records and the local clone only (FR-147, proposed).

    Requirements with their tasks, the latest runs, what waits, and the
    traffic light, and (FR-149, proposed) the sums, the latest merged change and
    the records as events. Nothing is asked of GitHub; `needs_github` names what is
    therefore left out. A requirement or task that cannot be read is named in
    `unreadable` and turns the light to `unknown`. `repository` is the name in
    the address of the remote `origin`, or None if that is no address of GitHub.
    """
    head = default_head(repo)
    frame = read_frame(repo, head)
    known: dict[str, str | None] = {}                      # the merge commit of each run, asked of Git once
    items = inbox(repo, records, command, known)
    requirements, unreadable = [], []
    for requirement_id in requirements_of(repo, head):
        try:
            chained = chain(repo, records, requirement_id, known)
            statement = read_requirement(repo, head, requirement_id)["statement"]
        except (ArtifactError, ProjectRefused) as exc:
            unreadable.append(brief(f"{requirement_id} cannot be read: {exc}"))
            continue
        requirements.append({"id": requirement_id, "state": chained["requirement"]["state"], "statement": statement,
                             "tasks": [{"id": task["id"], "status": task["status"], "runs": len(task["runs"]),
                                        "latest_run": task["runs"][-1]["run"] if task["runs"] else None}
                                       for task in chained["tasks"]]})
    try:
        repository = repository_name(repo)
    except Environment:
        repository = None
    views = run_views(records)
    runs = [run_summary(repo, view, known) for view in views]
    events = activity.events(records, views)
    newest = max(records, key=lambda record: record.data["created"], default=None)
    return {"frame": {key: frame[key] for key in ("project", "confidentiality", "agent")}, "repository": repository,
            "commit": head, "light": light(items, unreadable), "exceptions": exceptions(items, unreadable),
            "requirements": requirements, "unreadable": unreadable,
            "runs": runs[-LATEST_RUNS:],
            "run_counts": {"total": len(runs), "open": sum(run["phase"] in (AGENT, VERIFICATION) for run in runs),
                           "merged": sum(run["phase"] == MERGED for run in runs)},
            "last_activity": {"at": newest.data["created"], "record": newest.id} if newest else None,
            "waiting": items, "needs_github": list(NEEDS_GITHUB),
            "summary": activity.summary(records, items), "latest_completed": activity.latest_completed(records, runs),
            "activity": {"events": events[-activity.EVENTS_AT_MOST:], "total": len(events)}}
