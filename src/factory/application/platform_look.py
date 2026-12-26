"""`factory look`: what GitHub says now about the open runs of a project (issue #149, W5; the real-time part of #141).

For each run that is not over: the job of its agent while the run is open, then its pull request and its two required
checks. Read with GET requests only and written nowhere. It is information for a person: no record, and no rule of the
factory reads it; what counts is what the core checks itself when it follows, verifies or merges the run.

One look costs one request for the jobs, one for the pull requests and one per open pull request for its checks, at most
CHECKED of them, whatever the number of runs. Without an open run nothing is asked.
"""

from __future__ import annotations

from typing import Any

from factory.adapters import PlatformError
from factory.application import seams, status_table, views
from factory.application.context import Context, Result, _time
from factory.application.errors import PlatformProblem, command
from factory.application.next_steps import OVER
from factory.application.recording import adapter_of
from factory.task_branch import branch_name
from factory.verification import GitHubError

CHECKED = 10                                    # pull requests whose checks one look asks for, the newest first
UNREACHABLE, LIMITED = "github_unreachable", "github_rate_limited"
UNKNOWN_JOB = {"state": "unknown", "since": None, "url": None, "text": "GitHub lists no job of this run"}


def look(context: Context) -> Result:
    """The open runs, each with its job, its pull request and its checks; what does not apply is null."""
    open_runs = _open_runs(context)
    data = {"at": _time(context.clock.now()), "runs": []}
    if not open_runs:
        return Result("nothing_to_do", data, context.next_from_inbox())
    try:
        jobs = _jobs(context, [view for view, phase in open_runs if phase == views.AGENT])
        pulls = _pull_requests(context, [view for view, _ in open_runs if view.record is not None])
    except (PlatformError, GitHubError) as exc:
        limited = "rate limit" in str(exc).lower()
        raise PlatformProblem(LIMITED if limited else UNREACHABLE, str(exc), command(context.command("look"))) from None
    data["runs"] = [{"run": view.run, "task": view.task, "agent_job": jobs.get(view.run), **pulls.get(view.run, NO_PULL)}
                    for view, _ in open_runs]
    return Result("done", data, context.next_from_inbox())


NO_PULL = {"pull_request": None, "checks": None}


def _open_runs(context: Context) -> list[tuple[views.RunView, str]]:
    """The latest run of each task that is not over, with its phase; the newest last."""
    latest = {view.task: view for view in views.run_views(context.read())}
    found = [(view, context.phase(view)) for view in latest.values()]
    return [(view, phase) for view, phase in found if phase not in OVER]


def _jobs(context: Context, runs: list[views.RunView]) -> dict[str, dict[str, Any]]:
    """The jobs of the agents, from the adapter each work order names."""
    found: dict[str, dict[str, Any]] = {}
    for name in {view.order.data["adapter"] for view in runs}:
        wanted = [view.run for view in runs if view.order.data["adapter"] == name]
        adapter = adapter_of(context.project, "" if name == seams.TEST_ADAPTER else context.name, name, clock=context.clock, gh=context.config.gh)
        found.update(dict.fromkeys(wanted, UNKNOWN_JOB))
        found.update({run: {**job, "url": _address(job["url"])} for run, job in adapter.jobs(wanted).items()})
    return found


def _pull_requests(context: Context, runs: list[views.RunView]) -> dict[str, dict[str, Any]]:
    """The pull request of each run with its state and head, and the checks of the open ones."""
    if not runs:
        return {}
    by_branch: dict[str, dict[str, Any]] = {}
    for pull in sorted(context.github.latest_pull_requests(), key=lambda pull: pull["number"]):
        by_branch[pull["head"]["ref"]] = pull                    # the latest pull request of a branch
    found, asked = {}, 0
    for view in reversed(runs):
        pull = by_branch.get(branch_name(view.order.data))
        if pull is None:
            continue
        state = "merged" if pull.get("merged_at") else pull["state"]
        checks = None
        if state == "open" and asked < CHECKED:
            asked += 1
            checks = _checks(context.github.check_runs(pull["head"]["sha"]))
        found[view.run] = {"pull_request": {"number": pull["number"], "state": state, "head": pull["head"]["sha"],
                                            "url": _address(pull.get("html_url"))}, "checks": checks}
    return found


def _checks(checks: list[dict[str, Any]]) -> list[dict[str, Any]]:
    made = []
    for name in views.CHECKS:
        latest = status_table.newest_check(checks, name) or {}
        made.append({"name": name, "state": latest.get("conclusion") or latest.get("status") or "not started",
                     "url": _address(latest.get("html_url"))})
    return made


def _address(url: Any) -> str | None:
    """The address if a page may link it: GitHub wrote it, and a link starts nothing but a secure page."""
    return url if isinstance(url, str) and url.startswith("https://") else None
