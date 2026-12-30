"""The General Manager: candidates from the portfolio, one request to its own model, proposals as files in the human's
state (RC-017, ADR-0021, proposed; FR-188, FR-189, SR-054).

The core finds the facts and prepares every command; the model only ranks and explains, and an answer that names what the
candidates do not name is refused. Nothing here holds a key, starts anything or writes outside the folder
`general-manager` beside the configuration file: a proposal is advice to the human, and the human runs the command.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import yaml

from factory import local_cache, plan as plan_module, shell
from factory.application.config import config_file
from factory.secret_forms import SECRETS
from factory.records import new_record_id
from factory.role_runs import Access, Input, Ranking, Request, RoleAdapter, RoleRefused

ROLE = "general-manager"
KINDS = ("approval", "decision", "blocker", "budget", "review", "setup", "session", "portfolio")
KIND_OF_ITEM = {"approve_plan": "approval", "approve_states": "approval", "approve_change": "approval", "merge": "decision", "open_run": "decision",
                "run_plan": "decision", "blocker": "blocker", "answer_draft": "decision", "approve_draft": "approval", "renew_draft": "decision"}
COMPLETED, REFUSED, OVER_LIMIT, NOTHING = "completed", "refused", "over_limit", "nothing_to_propose"
OUTCOMES = (COMPLETED, REFUSED, OVER_LIMIT, NOTHING)
OPEN, DISMISSED = "open", "dismissed"
DEFAULT_LIMIT: dict[str, float] = {"input_tokens": 60000, "output_tokens": 4000, "cost_usd": 1.0}
CHARS_PER_TOKEN = 4
REASON_LENGTH = 600
INSTRUCTION = ("You are the General Manager of the factory: proposals across projects. The candidates are facts the core found in the "
               "portfolio of every registered project, one per line: identifier, project, kind, how long it waits, the fact, and the "
               "command the human would run. Rank them: the first is what the human should do first. Give each a reason of at most "
               "three sentences. Name only the identifiers given; add nothing and change no command. You decide nothing, approve "
               "nothing and start nothing.")
_STAMP = re.compile(r"-(\d{8}T\d{6}Z)-")
_TIME = "%Y-%m-%dT%H:%M:%SZ"


@dataclass(frozen=True)
class Candidate:
    """One fact of the portfolio the General Manager may propose, with the command the core prepared for it."""
    id: str
    project: str | None            # None for a fact about the portfolio itself
    kind: str
    fact: str
    since: str | None              # when what it describes began, UTC; None when unknown
    evidence: tuple[dict[str, str | None], ...]
    command: str | None

    def age_minutes(self, now: datetime) -> int:
        if not self.since:
            return 0
        began = datetime.strptime(self.since, _TIME).replace(tzinfo=timezone.utc)
        return max(0, int((now - began).total_seconds() // 60))

    def line(self, now: datetime) -> str:
        return f"{self.id} | {self.project or 'portfolio'} | {self.kind} | waiting {self.age_minutes(now)} min | {self.fact} | command: {self.command or 'none'}"


@dataclass(frozen=True)
class Details:
    """What the General Manager reads of one project beside the portfolio: its records and the head of its default branch."""
    folder: Path
    records: list
    head: str


@dataclass(frozen=True)
class Outcome:
    run: dict[str, Any]
    proposals: list[dict[str, Any]]


# ------------------------------------------------------------ the candidates

def candidates(portfolio: dict[str, Any], details: dict[str, Details], now: datetime) -> list[Candidate]:
    """The facts of the portfolio, each with its command: what waits with its age, the blockers, the paused plans, the plans
    over their budget, a failed doctor, an idle session, an unreadable project. The core prepares every command (ADR-0021, point 3)."""
    found: list[Candidate] = []

    def add(project: str | None, kind: str, fact: str, since: str | None, evidence: list[dict], command: str | None) -> None:
        found.append(Candidate(f"C{len(found) + 1}", project, kind, fact, since, tuple(evidence), command))

    for project in portfolio["projects"]:
        pid, folder = project["project"]["id"], project["project"]["folder"]
        detail = details[pid]
        last = project["last_activity"]["at"] if project["last_activity"] else None
        for item in project["waiting"]:
            kind, fact = KIND_OF_ITEM[item["kind"]], item["reason"]
            requested = _changes_requested(detail.records, item["run"])
            if requested:
                kind, fact = "review", f"{fact}; {requested}"
            evidence = [{"kind": "task", "ref": item["task"], "project": pid}]
            evidence += [{"kind": "record", "ref": ref, "project": pid} for ref in (item["run"], item["record"]) if ref]
            add(pid, kind, fact, _stamp_of(item["record"]) or _stamp_of(item["run"]) or last, evidence, item["command"])
        for plan_id in plan_module.plans_of(folder, detail.head):
            control = plan_module.paused_by(detail.records, plan_id)
            if control is not None:
                add(pid, "budget", f"the plan {plan_id} is paused by {control.id}: {control.data['reason']}", control.data["created"],
                    [{"kind": "plan", "ref": plan_id, "project": pid}, {"kind": "record", "ref": control.id, "project": pid}],
                    _command(folder, f"plan resume {plan_id}"))
            exceeded = _budget_exceeded(pid, folder, detail, plan_id)
            if exceeded:
                add(pid, "budget", *exceeded, _command(folder, f"approve plan {plan_id}"))
        doctor = project["setup"]["doctor"]
        if doctor and doctor["result"] == "failed":
            add(pid, "setup", f"factory doctor failed at {doctor['at']}: {', '.join(doctor.get('failed', [])) or 'see the checks'}",
                doctor["at"], [{"kind": "check", "ref": "doctor", "project": pid}], _command(folder, "doctor"))
        session = project["session"]
        if session["open"] and not (project["waiting"] or project["blockers"]):   # an open blocker waits, whatever its run
            add(pid, "session", f"the session {session['session']} is open until {session['valid_until']} and nothing of the project waits",
                None, [{"kind": "record", "ref": session["session"], "project": pid}], _command(folder, "session close"))
    for problem in portfolio["errors"]:
        add(None, "portfolio", f"the registered project at {problem['folder']} cannot be read: {problem['text']}", None,
            [{"kind": "folder", "ref": problem["folder"], "project": None}], "factory projects list")
    return found


def _budget_exceeded(pid: str, folder: str, detail: Details, plan_id: str) -> tuple[str, str | None, list[dict]] | None:
    """The fact, the time and the links when the runs and the role runs of the plan have used more than its budget; None while
    they are within it. The human may raise the budget, which changes the plan file and needs one new approval of the plan,
    so the command is `approve plan` (ADR-0021, decided point 4). Raises ArtifactError for a plan file that is not a plan."""
    plan = plan_module.read_plan(folder, detail.head, plan_id)
    used = plan_module.used_budget(detail.records, plan_id)
    over = plan_module.over_budget(plan, used)
    if not over:
        return None
    role_runs = [r for r in detail.records if r.kind == "role-run" and r.data["plan"] == plan_id]
    approvals = plan_module.plan_approvals(detail.records, plan_id)
    fact = f"{over}; {used['role_runs']} role run(s) of its team count toward it; raising the budget changes the plan file and needs one new signature"
    since = role_runs[-1].data["created"] if role_runs else None
    links = [{"kind": "plan", "ref": plan_id, "project": pid}] + [{"kind": "record", "ref": a.id, "project": pid} for a in approvals[-1:]]
    return fact, since, links


def _changes_requested(records: list, run: str | None) -> str | None:
    """What the latest review of each reviewing role says when one requests changes for the run; None otherwise."""
    if not run:
        return None
    latest: dict[str, Any] = {}
    for record in records:
        if record.kind == "review" and record.data["run"] == run:
            latest[record.data["role"]] = record
    requesting = [r for r in latest.values() if r.data["verdict"] == "changes_requested"]
    if not requesting:
        return None
    texts = [f["text"] for r in requesting for f in r.data["findings"] if f["severity"] == "blocking"]
    return f"the review {requesting[0].id} requests changes: {'; '.join(texts)}"


def _stamp_of(identifier: str | None) -> str | None:
    found = _STAMP.search(identifier or "")
    return datetime.strptime(found[1], "%Y%m%dT%H%M%SZ").strftime(_TIME) if found else None


def _command(folder: str, text: str) -> str:
    return shell.line(f"factory {text} --project", folder)


# --------------------------------------------------------------- the request

def request_for(found: list[Candidate], access: Access, limit: dict[str, float], now: datetime,
                registry: str) -> tuple[Request, list[Candidate], list[Candidate]]:
    """The one input of the General Manager, cut to the input limit (the oldest candidates are kept first), scanned for the
    form of a secret. Returns the request, the candidates it holds and those left out for the limit."""
    by_age = sorted(found, key=lambda one: one.age_minutes(now), reverse=True)
    kept, left, used = [], [], 0
    for one in by_age:
        cost = len(one.line(now)) // CHARS_PER_TOKEN + 1
        if used + cost <= limit["input_tokens"]:
            kept.append(one)
            used += cost
        else:
            left.append(one)
    kept.sort(key=lambda one: int(one.id[1:]))
    text = "\n".join(one.line(now) for one in kept)
    if SECRETS.search(text):
        raise RoleRefused("a candidate has the form of a secret; the General Manager sees none of the portfolio until it is removed")
    return Request(ROLE, access.model, INSTRUCTION, (Input("portfolio", registry, text),)), kept, left


def still_dismissed(found: list[Candidate], proposals: list[dict[str, Any]]) -> tuple[list[Candidate], list[dict[str, str]]]:
    """The candidates without those a dismissed proposal already names for the same item and the same records, and why each
    was left out: a dismissed proposal stays dismissed; a new record is a new proposal (ADR-0021, decided point 3)."""
    dismissed = {_item_of(one["project"], one["kind"], one["evidence"]): one for one in proposals if one["state"] == DISMISSED}
    kept, left = [], []
    for one in found:
        before = dismissed.get(_item_of(one.project, one.kind, one.evidence))
        if before is None:
            kept.append(one)
        else:
            left.append({"fact": one.fact, "why": f"dismissed as {before['id']} on {before['dismissed']}: the same item and the same records"})
    return kept, left


def _item_of(project: str | None, kind: str, evidence) -> tuple:
    return project, kind, tuple(sorted((link["kind"], link["ref"], link["project"] or "") for link in evidence))


def ranking_problem(ranking: Ranking, kept: list[Candidate]) -> str | None:
    """Why the answer is no ranking: an identifier that is no candidate, or one named twice (ADR-0021, point 3)."""
    known = {one.id for one in kept}
    named = [cid for cid, _ in ranking.ranked] + [cid for cid, _ in ranking.left_out]
    for cid in named:
        if cid not in known:
            return f"the answer names {cid}, which is no candidate; no proposal is written"
    if len(named) != len(set(named)):
        return "the answer names a candidate twice; no proposal is written"
    return None


# ------------------------------------------------------------------ the run

class Store:
    """The folder of the General Manager in the state of the human: its runs and its proposals, files with the form of records."""

    def __init__(self, folder: Path) -> None:
        self.folder = Path(folder)

    def runs(self) -> list[dict[str, Any]]:
        return self._read(self.folder / "runs")

    def proposals(self) -> list[dict[str, Any]]:
        return self._read(self.folder / "proposals")

    def state(self) -> str:
        """What is derived from the folder: the names and times of its files, so that a run or a dismissal is a change."""
        if not self.folder.is_dir():
            return ""
        return ";".join(f"{file.relative_to(self.folder).as_posix()}:{file.stat().st_mtime_ns}" for file in sorted(self.folder.rglob("*.yaml")))

    def write(self, data: dict[str, Any], where: str) -> None:
        local_cache.write_in_one_step(self.folder / where / f"{data['id']}.yaml",
                                      yaml.safe_dump(data, sort_keys=False, allow_unicode=True))

    def _read(self, folder: Path) -> list[dict[str, Any]]:
        if not folder.is_dir():
            return []
        found = [yaml.safe_load(local_cache.read_text(file)) for file in sorted(folder.glob("*.yaml"))]
        return sorted((one for one in found if isinstance(one, dict)), key=lambda one: one["created"])


def refusal_before(store: Store, limit: dict[str, float]) -> str | None:
    """Why no run may start: the last run exceeded its cost limit and the limit was not raised above its cost (point 6)."""
    runs = store.runs()
    last = runs[-1] if runs else None
    if last is None or last["outcome"] != OVER_LIMIT:
        return None
    cost = _cost_of(last["usage"])
    if cost is not None and cost > limit["cost_usd"]:
        return (f"the last run {last['id']} cost {cost:.3f} USD, over its limit of {limit['cost_usd']:.3f} USD; raise cost_usd in "
                f"[roles.{ROLE}].limit of the configuration file before the General Manager runs again")
    return None


def run(store: Store, found: list[Candidate], access: Access, adapter: RoleAdapter, limit: dict[str, float], clock,
        registry: str, not_open: list[dict[str, str]]) -> Outcome:
    """One run of the General Manager: the request if there are candidates, the check of the answer, the files. Nothing else.
    `not_open` are the projects left out of the candidates, each with why. A project that cannot be read has no level, so the
    model hears nothing of it: the core proposes it itself, after what the model ranked (issue #195)."""
    started = clock.now()
    earlier = store.proposals()
    ids = {one["id"] for one in store.runs()} | {one["id"] for one in earlier}
    run_id = new_record_id("GMR", ids, started)
    record = {"schema": "factory/gm-run/1", "id": run_id, "created": None, "by": "factory", "role": ROLE,
              "adapter": adapter.describe(), "provider": access.provider, "credential": access.credential,
              "model_requested": access.model, "model_reported": "not reported", "inputs": [], "outputs": [],
              "candidates": len(found), "left_out": [], "limit": dict(limit), "usage": "not reported",
              "started": _time(started), "ended": None, "outcome": NOTHING}
    found, record["left_out"] = still_dismissed(found, earlier)
    record["left_out"] += [{"fact": f"the project {one['project']}", "why": one["why"]} for one in not_open]
    if not found:
        return _finish(store, record, [], clock.now())
    unread, found = [one for one in found if one.project is None], [one for one in found if one.project is not None]
    kept, ranking = [], Ranking("not reported", "not reported", ())
    if found:
        request, kept, left = request_for(found, access, limit, started, registry)
        record["inputs"] = [{"kind": one.kind, "ref": one.ref, "state": one.state()} for one in request.inputs]
        record["left_out"] += [{"fact": one.fact, "why": "left out for the input limit of the run"} for one in left]
        ranking = adapter.propose(request, int(limit["output_tokens"]))
    ended = clock.now()
    record.update({"model_reported": ranking.model_reported, "usage": ranking.usage})
    problem = ranking_problem(ranking, kept)
    if problem:
        record.update({"outcome": REFUSED, "reason": problem})
        return _finish(store, record, [], ended)
    by_id = {one.id: one for one in kept}
    record["left_out"] += [{"fact": by_id[cid].fact, "why": why[:REASON_LENGTH]} for cid, why in ranking.left_out]
    named = {cid for cid, _ in ranking.ranked} | {cid for cid, _ in ranking.left_out}
    record["left_out"] += [{"fact": one.fact, "why": "not named by the model"} for one in kept if one.id not in named]
    proposals = []
    ranked = [(by_id[cid], reason) for cid, reason in ranking.ranked] + [(one, one.fact) for one in unread]
    for rank, (one, reason) in enumerate(ranked, start=1):
        proposal_id = new_record_id("PRP", ids | {run_id} | {p["id"] for p in proposals}, ended)
        proposals.append({"schema": "factory/proposal/1", "id": proposal_id, "created": _time(ended), "by": "factory", "run": run_id,
                          "project": one.project, "kind": one.kind, "rank": rank, "fact": one.fact, "reason": reason[:REASON_LENGTH] or one.fact,
                          "since": one.since, "evidence": [dict(e) for e in one.evidence], "command": one.command, "state": OPEN})
    record["outputs"] = [p["id"] for p in proposals]
    cost = _cost_of(ranking.usage)
    if cost is not None and cost > limit["cost_usd"]:
        record.update({"outcome": OVER_LIMIT, "reason": f"the run cost {cost:.3f} USD, over its limit of {limit['cost_usd']:.3f} USD"})
    else:
        record["outcome"] = COMPLETED
    return _finish(store, record, proposals, ended)


def _finish(store: Store, record: dict[str, Any], proposals: list[dict[str, Any]], ended: datetime) -> Outcome:
    record.update({"created": _time(ended), "ended": _time(ended)})
    for proposal in proposals:
        store.write(proposal, "proposals")
    store.write(record, "runs")
    return Outcome(record, proposals)


def dismiss(store: Store, proposal: dict[str, Any], now: datetime) -> dict[str, Any]:
    """The proposal marked dismissed with the time; nothing else changes (FR-189)."""
    changed = {**proposal, "state": DISMISSED, "dismissed": _time(now)}
    store.write(changed, "proposals")
    return changed


def folder() -> Path:
    """The folder of the General Manager: `general-manager` beside the configuration file of the human."""
    return config_file().with_name("general-manager")


def limit_of(configured: dict[str, Any]) -> dict[str, float]:
    """The limits of the General Manager from its table, the defaults where the owner says nothing."""
    return {**DEFAULT_LIMIT, **{name: float(value) for name, value in (configured.get("limit") or {}).items()}}


def _cost_of(usage: Any) -> float | None:
    cost = usage.get("estimated_cost_usd") if isinstance(usage, dict) else None
    return float(cost) if isinstance(cost, (int, float)) and not isinstance(cost, bool) else None


def _time(moment: datetime) -> str:
    return moment.astimezone(timezone.utc).strftime(_TIME)
