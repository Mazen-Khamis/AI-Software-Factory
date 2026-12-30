"""What the owner looks at, derived from records: the runs and their phases. The table of `status` is in
`status_table`, the inbox, the chain and the overview in `overview`.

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

import functools
import re
import subprocess
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from factory.application.errors import Environment, action
from factory.programs import program
from factory.records_branch import DEFAULT_BRANCH, RECORDS_BRANCH
from factory.verification import VERIFICATION_BLOCKERS

CHECKS = ("verify-trusted", "approval-gate")

# the phases of the life of a run (command-line.md, section 4.1), and how a run can have left it
AGENT, VERIFICATION, REVIEW, DECISION = "agent", "verification", "ready_for_review", "needs_decision"
TO_MERGE, MERGED, REJECTED, ENDED, CLOSED = "ready_to_merge", "merged", "rejected", "ended", "closed"
PHASES = (AGENT, VERIFICATION, REVIEW, DECISION, TO_MERGE, MERGED, REJECTED, ENDED, CLOSED)
PHASE_TEXT = {AGENT: "agent: open", VERIFICATION: "verification", REVIEW: "ready for review",
              DECISION: "needs a decision", TO_MERGE: "approved, ready to merge", MERGED: "merged",
              REJECTED: "rejected", ENDED: "ended, decided", CLOSED: "closed by a decision"}



def _git(repo: Path | str, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run([program("git"), "-C", str(repo), *args], stdin=subprocess.DEVNULL, capture_output=True, text=True)


def default_head(repo: Path | str, branch: str = DEFAULT_BRANCH) -> str:
    """The commit of the local default branch. Stops with exit 3 if the folder is no project of the factory."""
    wanted = f"refs/heads/{branch}", f"refs/heads/{RECORDS_BRANCH}"
    refs = dict(line.split() for line in _git(repo, "for-each-ref", "--format=%(refname) %(objectname)", *wanted).stdout.splitlines())
    if all(ref in refs for ref in wanted):                  # the usual case, with one call of Git; below, what is missing
        return refs[wanted[0]]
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

    The commits of the local default branch, of the records branch, of the drafts and of
    `origin/<default branch>` as it was fetched last, and the configuration of
    the clone, which holds the address of the remote. One call of Git.
    """
    refs = _git(repo, "for-each-ref", "--format=%(refname) %(objectname)", f"refs/heads/{branch}",
                f"refs/heads/{RECORDS_BRANCH}", f"refs/remotes/origin/{branch}", "refs/heads/draft/").stdout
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


class _History:
    """The commits one commit is made of, read with one call of Git: which of them merged a change, and where.

    It is remembered under the full identifier of that commit, whose history never changes: a branch that moved or was
    rewritten has another commit at its head, and with it another history (FR-148; issue #141).
    """

    def __init__(self, repo: str, tip: str) -> None:
        listed = _git(repo, "rev-list", "--timestamp", "--parents", tip)
        if listed.returncode != 0:                                 # not remembered: the next caller asks Git again
            raise ValueError(listed.stderr.strip())
        lines = [line.split() for line in listed.stdout.splitlines()]
        self.parents = {commit: parents for _, commit, *parents in lines}
        self.committed = {commit: int(seconds) for seconds, commit, *_ in lines}
        self.position: dict[str, int] = {}                         # the first parents from the tip, the newest is 0
        commit = tip
        while commit in self.parents:
            self.position[commit] = len(self.position)
            commit = next(iter(self.parents[commit]), "")
        self.merged_by: dict[str, list[str]] = {}                  # a change -> the first parents that brought it, oldest first
        for commit in reversed(self.position):
            for change in {commit, *self.parents[commit][1:]}:
                self.merged_by.setdefault(change, []).append(commit)

    def merge_commit(self, change: str, base: str) -> str:
        """The oldest first parent after `base` that brought the change; the change itself if none did."""
        return next((commit for commit in self.merged_by.get(change, []) if self.position[commit] < self.position[base]), change)


_history = functools.lru_cache(maxsize=32)(_History)


def _tips(repo: Path | str, branch: str) -> list[str]:
    """The commits of the local default branch and of `origin/<default branch>`, those that exist, in this order."""
    listed = _git(repo, "for-each-ref", "--format=%(objectname)", f"refs/heads/{branch}", f"refs/remotes/origin/{branch}")
    return listed.stdout.split()


def merge_commit(repo: Path | str, view: RunView, branch: str = DEFAULT_BRANCH, known: dict | None = None) -> str | None:
    """The commit of the default branch that merged the change of a run, as far as the local clone knows, or None.

    `known` keeps the answer per run for one derivation, and under None the heads of the branches it is made from, so
    that a view made of several views asks Git once for all runs.
    """
    if view.head is None:
        return None
    known = {} if known is None else known
    if view.run not in known:
        if None not in known:
            known[None] = _tips(repo, branch)
        known[view.run] = _merge_commit(repo, view, known[None])
    return known[view.run]


def commit_time(repo: Path | str, commit: str, known: dict) -> str | None:
    """When a commit `merge_commit` found was made, from the history that was read for it; `known` is the one of that call."""
    for tip in known[None]:
        try:
            seconds = _history(str(repo), tip).committed.get(commit)
        except ValueError:
            continue
        if seconds is not None:
            return datetime.fromtimestamp(seconds, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    return None


def _merge_commit(repo: Path | str, view: RunView, tips: list[str]) -> str | None:
    head, base = view.head, view.order.data["base_commit"]
    for tip in tips:
        try:
            history = _history(str(repo), tip)
        except ValueError:
            continue
        if head not in history.parents:
            continue
        if base in history.position:
            return history.merge_commit(head, base)
        return _merge_commit_asked(repo, head, base, tip)          # a base that is no first parent: Git walks the history
    return None


def _merge_commit_asked(repo: Path | str, head: str, base: str, tip: str) -> str:
    """The same answer as `_History.merge_commit`, for a base Git has to compare with the whole history."""
    listed = _git(repo, "rev-list", "--first-parent", "--parents", f"{base}..{tip}")
    for line in reversed(listed.stdout.splitlines()):
        commit, *parents = line.split()
        if head in parents[1:] or commit == head:
            return commit
    return head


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


def recorded_stop(records, subject: str) -> dict[str, Any] | None:
    """Why the plan or the task stopped last, as the last record `stop` about it says (ADR-0024); None without one,
    or if the task went on since."""
    for record in reversed(records):
        if record.kind == "stop" and subject in (record.data.get("plan"), record.data.get("task")):
            data = record.data
            return None if went_on(records, subject, data["created"]) else {
                "code": data["code"], "text": data["text"], "next_step": data.get("next"), "at": data["created"], "record": record.id}
    return None


def went_on(records, subject: str, at: str) -> bool:
    """Whether a run of the task began, ended or was verified after this time. A plan is always followed by `plan run`, which
    says its end again."""
    orders = {r.id for r in records if r.kind == "workorder" and r.data["task"] == subject}
    return any(r.data["created"] > at and (r.id in orders or r.data.get("work_order") in orders) for r in records)
