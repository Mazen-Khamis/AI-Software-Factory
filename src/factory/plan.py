"""Plans: several tasks approved with one signature and run within a budget (RC-015, ADR-0019, proposed).

A plan is an artifact of the default branch, `plans/PLN-….yaml`, read at a
commit like a task. Its approval is the approval of states with the field
`plan`, whose `covers` hold the frame, the plan and the requirement, the task
and the tests of every task of the plan; a task whose states change afterwards
loses the cover of that task only, a plan file that changes loses it for every
task (FR-181). The budget of a plan is derived here from the limits of its
tasks and the recorded runs of the project; what the runs of a plan have used
of it is summed from the run records and the role run records of its team
(FR-182; RC-016, proposed). Nothing is written here.
"""

from __future__ import annotations

import json
import math
import statistics
import subprocess
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

from factory import roles
from factory.programs import program
from factory.records import state_of
from factory.records_branch import Record
from factory.status import FRAME_PATH, SIGNERS_PATH, ArtifactError, _artifact, at_commit, current_states, read_task, role_refusal
from factory.task_branch import branch_name

MAX_ATTEMPTS = 3                 # correction attempts a plan may allow at most (the owner's decision 3 of 13 Dec 2026)
EXPECTED_RUNS = 2                # one run and one correction attempt per task: what the budget plans for
ROLE_RUN_MINUTES = 2             # what a role run is expected to take while the project has none to go by (ADR-0020, point 6)
_TIME = "%Y-%m-%dT%H:%M:%SZ"


def plan_path(plan_id: str) -> str:
    return f"plans/{plan_id}.yaml"


def read_plan(repo, commit: str, plan_id: str) -> dict[str, Any]:
    """The plan at the commit, checked against its format. Raises ArtifactError, naming the file."""
    path = plan_path(plan_id)
    plan = _artifact(repo, commit, path, "plan")
    if plan["id"] != plan_id:
        raise ArtifactError(path, f"holds the plan {plan['id']}, not {plan_id}")
    return plan


@at_commit
def plans_of(repo, commit: str) -> list[str]:
    """The identifiers of the plans the project has at the commit."""
    listed = subprocess.run([program("git"), "-C", str(repo), "ls-tree", "--name-only", commit, "plans/"],
                            stdin=subprocess.DEVNULL, capture_output=True, text=True)
    names = [Path(line).name for line in listed.stdout.splitlines()]
    return sorted(name[:-5] for name in names if name.startswith("PLN-") and name.endswith(".yaml"))


@at_commit
def plan_state(repo, commit: str, plan_id: str) -> str:
    """The state identifier of the plan file at the commit. Raises ArtifactError if it is not there."""
    try:
        return state_of(repo, commit, [plan_path(plan_id)])
    except ValueError as exc:
        raise ArtifactError(plan_path(plan_id), str(exc)) from None


def task_ids(plan: dict[str, Any]) -> list[str]:
    return [task["id"] for task in plan["tasks"]]


def plan_covers(repo, commit: str, plan: dict[str, Any]) -> list[dict[str, str]]:
    """What the approval of the plan covers at the commit: the frame, the plan, then every task with its requirement and tests."""
    frame = _artifact(repo, commit, FRAME_PATH, "frame")
    covers = [{"kind": "frame", "ref": frame["project"], "state": state_of(repo, commit, [FRAME_PATH, SIGNERS_PATH])},
              {"kind": "plan", "ref": plan["id"], "state": plan_state(repo, commit, plan["id"])}]
    requirements_seen: set[str] = set()
    for task_id in task_ids(plan):
        states = current_states(repo, commit, task_id)
        if states.requirement_id not in requirements_seen:
            requirements_seen.add(states.requirement_id)
            covers.append({"kind": "requirement", "ref": states.requirement_id, "state": states.requirement})
        covers.append({"kind": "task", "ref": task_id, "state": states.task})
        covers.append({"kind": "tests", "ref": task_id, "state": states.tests})
    return covers


def summary_lines(repo, commit: str, plan: dict[str, Any]) -> list[str]:
    """The summary the human reads before the one signature: the goal, every task with its purpose and allowed paths, the budget."""
    lines = [f"plan {plan['id']}: {plain(plan['goal'])}"]
    for entry in plan["tasks"]:
        task = read_task(repo, commit, entry["id"])
        after = f" (after {', '.join(entry['after'])})" if entry.get("after") else ""
        lines.append(f"  {entry['id']}{after}: {plain(entry['purpose'])}; may change {', '.join(task['allowed_paths'])}")
    budget = plan["budget"]
    lines.append(f"  budget: {budget['minutes']} minutes of runs, {money(budget['cost_usd'])}; up to {plan['attempts']['max']} "
                 f"correction attempts per task ({plain(budget['basis'])})")
    lines += [plain(line) for line in roles.team_lines(plan.get("team", []))]          # the roles the rules chose (FR-185)
    refusal = review_refusal(repo, commit, plan)
    return [*lines, f"  {refusal}"] if refusal else lines


def review_refusal(repo, commit: str, plan: dict[str, Any]) -> str | None:
    """Why the plan cannot be worked off: its team reviews every change, and no role may read this project (issue #195)."""
    refusal = role_refusal(repo, commit) if roles.reviewing(plan.get("team", [])) else None
    return refusal and f"the plan {plan['id']} does not run, because its team reviews every change: {refusal}"


def plain(text: str) -> str:
    """Text an agent wrote, as one line of printable characters: nothing that steers a terminal."""
    return "".join(ch if ch.isprintable() else " " for ch in str(text))


def money(amount: float | None) -> str:
    return "cost not estimable" if amount is None else f"{amount:.2f} USD"


# ------------------------------------------------------------------- approvals

def plan_approvals(records: Iterable[Record], plan_id: str) -> list[Record]:
    """The approvals of the plan, oldest first."""
    return [r for r in records if r.kind == "approval" and r.data.get("plan") == plan_id]


def plan_of_approval(records: Iterable[Record], approval_id: str) -> str | None:
    """The plan an approval of states belongs to, or None for the approval of a single task."""
    return next((r.data.get("plan") for r in records if r.kind == "approval" and r.id == approval_id), None)


# ---------------------------------------------------------------------- budget

def budget_for(tasks: list[dict[str, Any]], attempts_max: int, records: Iterable[Record],
               team: Iterable[dict[str, Any]] = ()) -> dict[str, Any]:
    """The budget of a plan: the estimate the human signs, derived from the tasks' limits, the recorded runs and the team.

    Two runs per task are expected (one run and one correction attempt), never
    more than the attempts allow. A run is expected to last the median of the
    completed runs of the project, at most the time limit of its task, or the
    time limit if the project has no completed run yet. A run is expected to
    cost the median of the costs the earlier runs reported; with none, the cost
    is not estimable and only the minutes bound the plan. Every reviewing role
    of the team adds one role run per expected run, at the median of the earlier
    role runs, or two minutes and no estimable cost without one (ADR-0020, point 6).
    """
    records = list(records)
    runs_each = min(EXPECTED_RUNS, 1 + attempts_max)
    durations, costs = _earlier(records, "run")
    median_minutes = statistics.median(durations) if durations else None
    minutes = sum(runs_each * min(median_minutes or task["limits"]["time_minutes"], task["limits"]["time_minutes"]) for task in tasks)
    cost = round(runs_each * len(tasks) * statistics.median(costs), 2) if costs else None
    basis = (f"{len(durations)} earlier run{'s' if len(durations) != 1 else ''}, median {median_minutes:g} minutes"
             + (f" and {statistics.median(costs):.2f} USD" if costs else ", no reported cost")
             if durations else "no earlier run: the time limits of the tasks") + f"; {runs_each} run{'s' if runs_each != 1 else ''} per task expected"
    reviewing = sum(1 for entry in team if entry["role"] in roles.REVIEWING_ROLES)
    if reviewing:
        role_minutes, role_costs = _earlier(records, "role-run")
        each = statistics.median(role_minutes) if role_minutes else ROLE_RUN_MINUTES
        minutes += reviewing * runs_each * len(tasks) * each
        if cost is not None and role_costs:
            cost = round(cost + reviewing * runs_each * len(tasks) * statistics.median(role_costs), 2)
        basis += f"; {reviewing} reviewing role{'s' if reviewing != 1 else ''} at {each:g} minutes per run"
    return {"minutes": max(1, math.ceil(minutes)), "cost_usd": cost, "basis": basis}


def _earlier(records: Iterable[Record], kind: str) -> tuple[list[float], list[float]]:
    """Durations in minutes and reported costs of the completed runs, or role runs, of the project."""
    durations, costs = [], []
    for run in (r.data for r in records if r.kind == kind and r.data["outcome"] == "completed"):
        durations.append(_minutes(run))
        cost = _cost(run)
        if cost is not None:
            costs.append(cost)
    return durations, costs


def _minutes(run: dict[str, Any]) -> float:
    if run["started"] == "not started":
        return 0.0
    started, ended = (datetime.strptime(run[name], _TIME).replace(tzinfo=timezone.utc) for name in ("started", "ended"))
    return max(0.0, (ended - started).total_seconds() / 60)


def _cost(run: dict[str, Any]) -> float | None:
    """The reported cost of a run record, or of a role run record, which carries its usage at the top."""
    usage = run["provenance"].get("usage") if "provenance" in run else run.get("usage")
    if not isinstance(usage, dict):
        return None
    amount = usage.get("estimated_cost_usd", usage.get("cost_usd"))
    return float(amount) if isinstance(amount, (int, float)) and not isinstance(amount, bool) else None


def used_budget(records: Iterable[Record], plan_id: str) -> dict[str, Any]:
    """What the plan has used: the minutes and the reported cost of every run record and every role run record of the plan
    (every role run counts, ADR-0020 point 6), and how many runs of the Implementer there are."""
    records = list(records)
    approvals = {r.id for r in plan_approvals(records, plan_id)}
    orders = {r.data["run"] for r in records if r.kind == "workorder" and r.data["starts_from"]["approval"] in approvals}
    runs = [r.data for r in records if r.kind == "run" and r.id in orders]
    counted = runs + [r.data for r in records if r.kind == "role-run" and r.data["plan"] == plan_id]
    costs = [cost for cost in (_cost(run) for run in counted) if cost is not None]
    return {"minutes": round(sum(_minutes(run) for run in counted), 1), "cost_usd": round(sum(costs), 2) if costs else None,
            "runs": len(runs), "open_runs": len(orders) - len(runs), "role_runs": len(counted) - len(runs)}


def over_budget(plan: dict[str, Any], used: dict[str, Any]) -> str | None:
    """Why the plan is over its budget, or None while it is within it (FR-182)."""
    budget = plan["budget"]
    if used["minutes"] > budget["minutes"]:
        return f"the runs of the plan {plan['id']} have used {used['minutes']:g} minutes; its budget is {budget['minutes']} minutes"
    if budget["cost_usd"] is not None and used["cost_usd"] is not None and used["cost_usd"] > budget["cost_usd"]:
        return f"the runs of the plan {plan['id']} have cost {used['cost_usd']:.2f} USD; its budget is {budget['cost_usd']:.2f} USD"
    return None


# ---------------------------------------------------------------------- status

def open_blockers(records: Iterable[Record], task_id: str | None = None) -> list[Record]:
    """The blockers no decision names yet, of one task or of every task, oldest first."""
    records = list(records)
    decided = {r.data["blocker"] for r in records if r.kind == "decision"}
    return [r for r in records if r.kind == "blocker" and r.id not in decided
            and (task_id is None or r.data["affects"]["task"] == task_id)]


def attempts_of(records: Iterable[Record], plan_id: str, task_id: str) -> int:
    """How many work orders of the task start from an approval of the plan."""
    records = list(records)
    approvals = {r.id for r in plan_approvals(records, plan_id)}
    return sum(1 for r in records if r.kind == "workorder" and r.data["task"] == task_id
               and r.data["starts_from"]["approval"] in approvals)


# ------------------------------------------------------------- pause and resume

def paused_by(records: Iterable[Record], plan_id: str) -> Record | None:
    """The plan control that pauses the plan, or None: the latest control of the plan, if it is a pause (FR-182)."""
    controls = [r for r in records if r.kind == "plan-control" and r.data["plan"] == plan_id]
    return controls[-1] if controls and controls[-1].data["action"] == "pause" else None


# -------------------------------------------------------------- parallel tasks

def paths_overlap(some: Iterable[str], other: Iterable[str]) -> bool:
    """Whether two lists of allowed paths name a common file or folder (FR-184): one is a prefix of the other."""
    def folders(paths):
        return [p if p.endswith("/") else p + "/" for p in paths]
    return any(a.startswith(b) or b.startswith(a) for a in folders(some) for b in folders(other))


# --------------------------------------------------------- correction attempts

def result_of(repo, evidence: Record) -> dict[str, Any]:
    """The result file of the evidence, as the verification stored it; {} if it cannot be read."""
    folder = evidence.path.rsplit("/", 1)[0]
    shown = subprocess.run([program("git"), "-C", str(repo), "show", f"{evidence.commit}:{folder}/result.json"],
                           stdin=subprocess.DEVNULL, capture_output=True)
    try:
        result = json.loads(shown.stdout.decode("utf-8")) if shown.returncode == 0 else {}
    except ValueError:
        return {}
    return result if isinstance(result, dict) else {}


@dataclass(frozen=True)
class FollowUp:
    """What a new start of a task of a plan continues: a correction attempt or a restart after the default branch moved."""
    kind: str                     # attempt | restart
    after: str                    # the run it follows
    fields: dict[str, Any]        # what the work order gains: attempt, after, continues
    text: str                     # what the coding agent is told besides the task


@dataclass(frozen=True)
class NoStart:
    """Why no new run of the task of a plan starts from this approval."""
    reason: str


def follow_up(repo, records: Iterable[Record], task_id: str, approval_id: str, plan: dict[str, Any],
              base_commit: str, merged: bool | None = None) -> FollowUp | NoStart | None:
    """For a task of a plan, what a start from this approval would continue (RC-015, proposed):

    a correction attempt, if the latest run from the approval ended with a
    failed verification and the plan allows one more (FR-182); a restart, if
    its change passed but the default branch has left its base, so that the
    verified change can no longer be merged (FR-032, FR-184);
    None for a first run, or a run after one that ended without a package.
    `NoStart` says why nothing starts: the attempts are used up, or the change
    is merged already. `merged` says it if the caller knows; else Git is asked.
    """
    records = list(records)
    orders = [r for r in records if r.kind == "workorder" and r.data["task"] == task_id and r.data["starts_from"]["approval"] == approval_id]
    if not orders:
        return None
    latest = orders[-1].data
    run = next((r.data for r in records if r.kind == "run" and r.id == latest["run"]), None)
    if run is None or run["implementation_commit"] == "none":
        return None
    head = run["implementation_commit"]
    evidence = [r for r in records if r.kind == "evidence" and r.data["agent_run"] == latest["run"] and r.data["implementation_commit"] == head]
    failed = [e for e in evidence if e.data["result"] == "failed"]
    if failed:
        attempt = len(orders) + 1
        if attempt > 1 + plan["attempts"]["max"]:
            return NoStart(f"the task {task_id} has used its {plan['attempts']['max']} correction attempts of the plan {plan['id']}; a human decides")
        text = correction_text(attempt, latest["run"], result_of(repo, failed[-1]))
        return FollowUp("attempt", latest["run"], {"attempt": attempt, "after": latest["run"],
                                                   "continues": {"branch": branch_name(latest), "commit": head}}, text)
    if not any(e.data["result"] == "passed" for e in evidence):
        return None
    if is_ancestor(repo, head, base_commit) if merged is None else merged:
        return NoStart(f"the change {head[:7]} of the run {latest['run']} of {task_id} is merged in the default branch; nothing starts")
    requested = [r for r in latest_reviews(records, plan.get("team", []), head).values() if r.data["verdict"] == "changes_requested"]
    if requested:                                       # a review requests changes (FR-187, proposed)
        attempt = len(orders) + 1
        if attempt > 1 + plan["attempts"]["max"]:
            return NoStart(f"the review {requested[0].id} requests changes, and the task {task_id} has used its {plan['attempts']['max']} "
                           f"correction attempts of the plan {plan['id']}; a human decides on the change")
        return FollowUp("attempt", latest["run"], {"attempt": attempt, "after": latest["run"], "review": requested[0].id,
                                                   "continues": {"branch": branch_name(latest), "commit": head}},
                        review_text(attempt, latest["run"], requested[0]))
    if base_commit == latest["base_commit"]:
        return None
    return FollowUp("restart", latest["run"], {"after": latest["run"]},
                    f"Restart after the run {latest['run']}: its change passed its verification on the base {latest['base_commit'][:7]}, "
                    f"but the default branch has moved to {base_commit[:7]}, and only a change verified on the current default "
                    "branch is merged. Do the task again on the default branch as it is now.")


def is_ancestor(repo, commit: str, of: str) -> bool:
    """Whether the commit is reachable from `of`: a change whose head is one is merged."""
    return subprocess.run([program("git"), "-C", str(repo), "merge-base", "--is-ancestor", commit, of],
                          stdin=subprocess.DEVNULL, capture_output=True).returncode == 0


def latest_reviews(records: Iterable[Record], team: list[dict[str, str]], head: str | None) -> dict[str, Record]:
    """The latest review of each reviewing role of the team for exactly this head, by the key of the role."""
    wanted = {role.key for role in roles.reviewing(team)}
    return {r.data["role"]: r for r in records if r.kind == "review" and r.data["head"] == head and r.data["role"] in wanted}


def review_text(attempt: int, after: str, review: Record) -> str:
    """What the coding agent of a correction attempt after a review is told besides the task: the blocking findings, each
    with the path it concerns (FR-187)."""
    findings = "; ".join(f"{f['path']}: {f['text']}" if f["path"] != "none" else f["text"]
                         for f in review.data["findings"] if f["severity"] == "blocking")
    return (f"Correction attempt {attempt}. The review {review.id} of the {roles.BY_KEY[review.data['role']].name} requests changes "
            f"to the change of the run {after}: {findings}. You continue the task branch of that run as it is: address every "
            "finding, keep what passes, within the allowed paths.")


def correction_text(attempt: int, after: str, result: dict[str, Any]) -> str:
    """What the coding agent of a correction attempt is told besides the task: the failed acceptance tests as the result
    names them, and nothing of the verifier's environment (FR-182)."""
    failed = [plain(name) for name in result.get("failed_tests", []) if isinstance(name, str)]
    counts = result.get("tests")
    named = ("; ".join(failed) if failed else
             f"{counts['failed']} failed and {counts['errors']} errored of {counts['total']} tests, their names not reported"
             if isinstance(counts, dict) else "the names of the failed tests were not reported")
    return (f"Correction attempt {attempt}. The verification of the run {after} failed: {named}. You continue the task "
            f"branch of that run as it is: keep what passes, change what fails, within the allowed paths.")
