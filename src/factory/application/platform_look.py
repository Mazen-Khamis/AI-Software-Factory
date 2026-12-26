"""`factory look`: what GitHub says now about the open runs of a project (issue #149, W5; the real-time part of #141).

For each run that is not over: the job of its agent while the run is open, then its pull request and its two required
checks. Read with GET requests only and written nowhere. It is information for a person: no record, and no rule of the
factory reads it; what counts is what the core checks itself when it follows, verifies or merges the run.

GitHub lists what others may name: a pull request of a fork can have the branch of a run, and any workflow run can have the
name of a job. So a pull request counts only if its head is in the repository of the project, checks are shown only for the
commit the run record names, a job only if the core can have started it (`AgentAdapter.jobs`), and an address only if it is
a page of the project.

One look costs one request for the jobs, one for the pull requests and one per open pull request for its checks, at most
CHECKED of them, whatever the number of runs. Without an open run nothing is asked.
"""

from __future__ import annotations

from typing import Any

from factory.adapters import PlatformError
from factory.application import seams, status_table, views
from factory.application.activity import link_to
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
        pulls = _pull_requests(context, [view for view, _ in open_runs if view.head])
    except (PlatformError, GitHubError) as exc:
        limited = "rate limit" in str(exc).lower()
        raise PlatformProblem(LIMITED if limited else UNREACHABLE, str(exc), command(context.command("look"))) from None
    data["runs"] = [{"run": view.run, "task": view.task, "agent_job": jobs.get(view.run), **(pulls.get(view.run, NO_PULL) if view.head else NOT_KNOWN_YET)}
                    for view, _ in open_runs]
    return Result("done", data, context.next_from_inbox())


NOT_KNOWN_YET = {"pull_request": None, "checks": None, "text": "no commit of the run is known yet, so no pull request and no checks are shown"}
NO_PULL = {"pull_request": None, "checks": None, "text": "GitHub lists no pull request of this repository for the branch of the run"}


def _open_runs(context: Context) -> list[tuple[views.RunView, str]]:
    """The latest run of each task that is not over, with its phase; the newest last."""
    latest = {view.task: view for view in views.run_views(context.read())}
    found = [(view, context.phase(view)) for view in latest.values()]
    return [(view, phase) for view, phase in found if phase not in OVER]


def _jobs(context: Context, runs: list[views.RunView]) -> dict[str, dict[str, Any]]:
    """The jobs of the agents, from the adapter each work order names."""
    found: dict[str, dict[str, Any]] = {}
    for name in {view.order.data["adapter"] for view in runs}:
        ordered = {view.run: view.order.data["created"] for view in runs if view.order.data["adapter"] == name}
        adapter = adapter_of(context.project, "" if name == seams.TEST_ADAPTER else context.name, name, clock=context.clock, gh=context.config.gh)
        found.update(dict.fromkeys(ordered, UNKNOWN_JOB))
        found.update({run: {**job, "url": link_to(context.name, job["url"])} for run, job in adapter.jobs(ordered, context.name).items()})
    return found


def _pull_requests(context: Context, runs: list[views.RunView]) -> dict[str, dict[str, Any]]:
    """The pull request of each run with its state and head, and the checks of the open ones at the commit of the run."""
    if not runs:
        return {}
    by_branch: dict[str, dict[str, Any]] = {}
    for pull in sorted(context.github.latest_pull_requests(), key=lambda pull: pull["number"]):
        if _of_the_project(pull, context.name):
            by_branch[pull["head"]["ref"]] = pull                    # the latest pull request of a branch
    found, asked = {}, 0
    for view in reversed(runs):
        pull = by_branch.get(branch_name(view.order.data))
        if pull is None:
            continue
        state, head = "merged" if pull.get("merged_at") else pull["state"], pull["head"]["sha"]
        checks, text = None, None
        if head != view.head:
            text = (f"the pull request is at the commit {head[:7]}, not at {view.head[:7]}, the one the records name for the run; "
                    "its checks are not those of the run and are not shown")
        elif state == "open" and asked < CHECKED:
            asked += 1
            checks = _checks(context, view.head)
        found[view.run] = {"pull_request": {"number": pull["number"], "state": state, "head": head,
                                            "url": link_to(context.name, pull.get("html_url"))}, "checks": checks, "text": text}
    return found


def _of_the_project(pull: dict[str, Any], name: str) -> bool:
    """Whether the head of the pull request is a branch of the project itself; a fork that was deleted has no repository."""
    return ((pull["head"].get("repo") or {}).get("full_name") or "").lower() == name.lower()


def _checks(context: Context, commit: str) -> list[dict[str, Any]]:
    made, listed = [], context.github.check_runs(commit)
    for name in views.CHECKS:
        latest = status_table.newest_check(listed, name) or {}
        made.append({"name": name, "state": latest.get("conclusion") or latest.get("status") or "not started",
                     "url": link_to(context.name, latest.get("html_url"))})
    return made
