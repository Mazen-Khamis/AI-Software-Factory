"""The adapter `claude-code`: Claude Code in a job of GitHub Actions in the project repository.

Specifications: docs/03-architecture/spec/adapter-contract.md, section 4;
docs/03-architecture/spec/model-provider.md, sections 2, 4 and 5.

The adapter dispatches the workflow `factory-agent.yml` of the project,
observes its runs and fetches the two artifacts of the authoritative run. It
writes to no repository. It holds no credential of the agent: the token of the
model exists only as a secret of the project repository, in one step of the
job. Everything the adapter asks of GitHub goes through the interface
`Platform`; `GhPlatform` implements it with `gh` and the login of the owner.

How the platform is read (section 4.3):

- only the first attempt of each platform run, so that a re-run changes nothing
  of the run, its job and its steps. The artifacts are the exception: after a
  re-run GitHub no longer hands out those of the first attempt (finding of
  28 Nov 2026). A run that needs them and cannot read them has no outcome
  here: its status is `Unresolved`;
- of the runs named `agent <run_id>`, the authoritative one: the run whose step
  "Claim the run" succeeded. While none has claimed, a run that has not ended
  is `Pending`; when all have ended without a claim, the start failed.

What is recorded about the model comes from `agent-report.json` only, and a
value that is missing or cannot be read is `not reported`, never zero and
never taken from elsewhere (IR-040). The names of the fields of Claude Code's
result that this module reads are in RESULT_TOKENS and MODEL_TOKENS; they are
written from the form seen in experiment E1 and are confirmed by the first
real run of work package 11.
"""

from __future__ import annotations

import io
import json
import math
import os
import re
import subprocess
import tempfile
import threading
import time
import zipfile
from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable

import yaml

from factory import gh_call
from factory.adapters.base import (
    COMPLETED, CONTRACT_VERSION, FAILED, INTERRUPTED, NOT_REPORTED, REPORT_INVALID, REPORT_MISSING, REPORT_OK,
    AgentAdapter, Clock, CollectRefused, Collected, Description, Ended, NotFound, Package, Pending, PlatformError, Running,
    StartRefused, Started, Status, TerminationRequested, Unresolved, collected,
)
from factory.programs import program

NAME = "claude-code"
VERSION = "1"
AGENT = "Claude Code"
PROVIDER = "anthropic"

WORKFLOW = "factory-agent.yml"
CLAIM_STEP = "Claim the run"
CLOCKS_APART = timedelta(minutes=5)        # how far the clock of this machine and the one of GitHub may be apart
WAITING = ("queued", "requested", "waiting", "pending")            # what GitHub says of a run that has not begun
ORDER_STEP = "Read the work order"
AGENT_STEP = "Run the agent"
REPORT_ARTIFACT, PACKAGE_ARTIFACT = "agent-report", "change-package"
REPORT_SCHEMA = "factory/agent-report/1"
TOOLS = ("Read", "Edit", "Write", "Glob", "Grep")
# E1, test 1.8: a job that reaches its time limit is reported as cancelled, with this annotation.
TIMEOUT_ANNOTATION = "has exceeded the maximum execution time"
USAGE_SOURCE = "reported by Claude Code in the job"
RECORDS_BRANCH = "factory-records"
MAX_ARTIFACT_FILE = 2 * 1024 * 1024
STALE_LOCK_SECONDS = 600
# Finding of 28 Nov 2026: after a re-run of a platform run, GitHub lists no artifact of its first attempt
# and answers 404 for each of them. Without them the outcome of the run cannot be told.
RERUN_REPLACED = "a re-run replaced the artifacts of the first attempt"

RUN_ID = re.compile(r"RUN-\d{8}T\d{6}Z-[0-9a-f]{6}")
MODEL_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:@\[\]-]{0,99}")
SESSION = re.compile(r"[0-9A-Za-z][0-9A-Za-z_-]{7,99}")
# What the result says of the end of the agent and of the access it used (model provider, section 5).
TERMINAL_REASON = re.compile(r"[a-z][a-z0-9_]{0,39}")
EXPIRES_AT = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d{1,6})?Z")
AGENT_VERSION = re.compile(r"(\d+\.\d+\.\d+)\b")

# kind of token in a run record -> name of the field in the result of Claude Code
RESULT_TOKENS = (("input", "input_tokens"), ("output", "output_tokens"),
                 ("cache_creation", "cache_creation_input_tokens"), ("cache_read", "cache_read_input_tokens"))
MODEL_TOKENS = (("input", "inputTokens"), ("output", "outputTokens"),
                ("cache_creation", "cacheCreationInputTokens"), ("cache_read", "cacheReadInputTokens"))


# ------------------------------------------------------------------- platform

class Platform(ABC):
    """What the adapter needs from GitHub. Implemented by `GhPlatform`, and by a fake in the unit tests.

    Every reading call looks at the first attempt of a platform run, except
    `runs`, whose entries are as GitHub lists them: of the latest attempt,
    with its number in `run_attempt`. A call that cannot be answered raises
    PlatformError.
    """

    @abstractmethod
    def runs(self, run_id: str) -> list[dict[str, Any]]:
        """The platform runs of `factory-agent.yml` named `agent <run_id>`, each with its `id`, `created_at` and `run_attempt`."""

    @abstractmethod
    def latest(self) -> list[dict[str, Any]]:
        """The newest hundred platform runs of the workflow, in one request, as `runs` gives each."""

    @abstractmethod
    def attempt(self, platform_run: int) -> dict[str, Any]:
        """The first attempt of a platform run, with `status`, `conclusion`, `html_url` and its times."""

    @abstractmethod
    def jobs(self, platform_run: int) -> list[dict[str, Any]]:
        """The jobs of the first attempt of a platform run, each with its `steps`."""

    @abstractmethod
    def annotations(self, job: int) -> list[dict[str, Any]]:
        """The annotations of a job, each with its `message`."""

    @abstractmethod
    def artifact(self, platform_run: int, name: str) -> dict[str, bytes] | None:
        """The files of an artifact of a platform run, name -> content, or None if the run has no such artifact."""

    @abstractmethod
    def dispatch(self, inputs: dict[str, str]) -> None:
        """Start `factory-agent.yml` on the default branch with these inputs."""

    @abstractmethod
    def cancel(self, platform_run: int) -> None:
        """Ask GitHub to cancel a platform run."""


class GhPlatform(Platform):
    """`Platform` through `gh` with the login the owner gave `gh`."""

    def __init__(self, repo: str, executable: str = "gh", default_branch: str = "main", *, workflow: str = WORKFLOW,
                 title: str = "agent {}") -> None:
        """`workflow` and `title` name another job that is dispatched and found the same way: the drafting job (RC-013)."""
        if not re.fullmatch(r"[\w.-]+/[\w.-]+", repo):
            raise ValueError(f"{repo!r} is not a repository of the form owner/name")
        if not re.fullmatch(r"[\w./-]+", default_branch) or default_branch.startswith("-"):
            raise ValueError(f"{default_branch!r} is not the name of a branch")
        if not re.fullmatch(r"[\w.-]+\.ya?ml", workflow):
            raise ValueError(f"{workflow!r} is not the file name of a workflow")
        self.repo, self.executable, self.default_branch, self.workflow, self.title = repo, executable, default_branch, workflow, title

    def _run(self, *args: str, binary: bool = False) -> Any:
        try:
            result = subprocess.run([program(self.executable), *args], stdin=subprocess.DEVNULL, capture_output=True, timeout=300)
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise PlatformError(gh_call.not_run(args, exc)) from None
        if result.returncode != 0:
            error = result.stderr.decode("utf-8", errors="replace")       # what gh said, not the endpoint: a number in it is no status
            raise PlatformError(gh_call.failed(args, result.returncode, result.stderr), refused=bool(re.search(r"HTTP 4\d\d", error)))
        return result.stdout if binary else result.stdout.decode("utf-8", errors="replace")

    def _get(self, path: str, *args: str) -> Any:
        try:
            return json.loads(self._run("api", "--method", "GET", "-H", "Accept: application/vnd.github+json",
                                        f"repos/{self.repo}/{path}", *args))
        except ValueError:
            raise PlatformError(f"the answer for {path} is not JSON") from None

    def runs(self, run_id: str) -> list[dict[str, Any]]:
        pages = self._get(f"actions/workflows/{self.workflow}/runs", "--paginate", "--slurp",
                          "-f", "event=workflow_dispatch", "-F", "per_page=100")
        try:
            return [run for page in pages for run in page["workflow_runs"] if run.get("display_title") == self.title.format(run_id)]
        except (KeyError, TypeError, AttributeError):
            raise PlatformError("the list of runs has another form than expected") from None

    def latest(self) -> list[dict[str, Any]]:
        found = self._get(f"actions/workflows/{self.workflow}/runs", "-f", "event=workflow_dispatch", "-F", "per_page=100")
        try:
            return list(found["workflow_runs"])
        except (KeyError, TypeError):
            raise PlatformError("the list of runs has another form than expected") from None

    def attempt(self, platform_run: int) -> dict[str, Any]:
        return self._get(f"actions/runs/{int(platform_run)}/attempts/1")

    def jobs(self, platform_run: int) -> list[dict[str, Any]]:
        found = self._get(f"actions/runs/{int(platform_run)}/attempts/1/jobs", "-F", "per_page=100")
        try:
            return list(found["jobs"])
        except (KeyError, TypeError):
            raise PlatformError("the list of jobs has another form than expected") from None

    def annotations(self, job: int) -> list[dict[str, Any]]:
        found = self._get(f"check-runs/{int(job)}/annotations", "-F", "per_page=100")
        if not isinstance(found, list):
            raise PlatformError("the list of annotations has another form than expected")
        return found

    def artifact(self, platform_run: int, name: str) -> dict[str, bytes] | None:
        listed = self._get(f"actions/runs/{int(platform_run)}/artifacts", "-F", "per_page=100")
        try:
            named = [a for a in listed["artifacts"] if a.get("name") == name and not a.get("expired")]
        except (KeyError, TypeError, AttributeError):
            raise PlatformError("the list of artifacts has another form than expected") from None
        if not named:
            return None
        # The first attempt uploads; a re-run is refused in its first step and uploads nothing. After a
        # re-run this list is empty (finding of 28 Nov 2026); the adapter then reports no outcome.
        first = min(named, key=lambda a: (a.get("created_at", ""), a.get("id", 0)))
        archive = self._run("api", f"repos/{self.repo}/actions/artifacts/{int(first['id'])}/zip", binary=True)
        try:
            with zipfile.ZipFile(io.BytesIO(archive)) as zipped:
                if any(info.file_size > MAX_ARTIFACT_FILE for info in zipped.infolist()):
                    raise PlatformError(f"the artifact {name} holds a file above {MAX_ARTIFACT_FILE} bytes")
                return {info.filename: zipped.read(info) for info in zipped.infolist() if not info.is_dir()}
        except zipfile.BadZipFile:
            raise PlatformError(f"the artifact {name} is not an archive") from None

    def dispatch(self, inputs: dict[str, str]) -> None:
        args = ["workflow", "run", self.workflow, "--repo", self.repo, "--ref", self.default_branch]
        for name, value in inputs.items():
            args += ["-f", f"{name}={value}"]
        self._run(*args)

    def cancel(self, platform_run: int) -> None:
        self._run("run", "cancel", str(int(platform_run)), "--repo", self.repo)


# ---------------------------------------------------------------------- mapping

def _moment(text: Any) -> datetime:
    return datetime.strptime(text, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)


def _started_by_the_core(listed: dict[str, Any], ordered: str, repository: str, branch: str) -> bool:
    """Whether a platform run can be the one the core dispatched: its name is free text to whoever writes a workflow, so it
    also has to be a dispatch in this repository, on the default branch, after the work order."""
    where = [((listed.get(name) or {}).get("full_name") or "").lower() for name in ("repository", "head_repository")]
    return (where == [repository.lower()] * 2 and listed["event"] == "workflow_dispatch" and listed["head_branch"] == branch
            and _moment(listed["created_at"]) >= _moment(ordered) - CLOCKS_APART)


def _job_of(listed: dict[str, Any]) -> dict[str, Any]:
    """A platform run as GitHub lists it, in the words of `AgentAdapter.jobs`."""
    status, conclusion = listed["status"], listed.get("conclusion")
    if status == "completed":
        state = "finished" if conclusion == "success" else "failed" if conclusion else "unknown"
    else:
        state = "running" if status == "in_progress" else "queued" if status in WAITING else "unknown"
    since = listed["updated_at"] if status == "completed" else listed.get("run_started_at") if state == "running" else listed["created_at"]
    said = conclusion if state == "failed" else None if state != "unknown" else f"GitHub says {status}, {conclusion}"
    return {"state": state, "since": since, "url": listed.get("html_url"), "text": said}


def _step(job: dict[str, Any], name: str) -> dict[str, Any] | None:
    return next((step for step in job.get("steps") or [] if step.get("name") == name), None)


def _count(value: Any) -> int | str:
    """A count as reported, or `not reported` for anything that is not a whole number of zero or more."""
    return value if type(value) is int and value >= 0 else NOT_REPORTED


def _per_kind(source: dict[str, Any], names: tuple[tuple[str, str], ...]) -> dict[str, int | str]:
    return {kind: _count(source.get(name)) for kind, name in names}


def read_report(files: dict[str, bytes] | None, run_id: str, platform_run: int) -> tuple[dict[str, Any] | None, str]:
    """The report of a platform run and whether it could be read: `ok`, `missing` or `invalid`.

    A report counts only if it has the form the job writes, names this run and
    this platform run, and its result, if the agent wrote one, could be read.
    Of a report that does not count, nothing is used.
    """
    if files is None or "agent-report.json" not in files:
        return None, REPORT_MISSING
    try:
        report = json.loads(files["agent-report.json"].decode("utf-8"))
        agent, result, package = report["agent"], report["result"], report["package"]
        fits = (report["schema"] == REPORT_SCHEMA and report["run_id"] == run_id and report["duplicate"] is False
                and report["platform_run"]["id"] == int(platform_run) and report["platform_run"]["attempt"] == 1
                and type(agent["began"]) is bool and (agent["exit_code"] is None or type(agent["exit_code"]) is int)
                and (agent["version"] is None or isinstance(agent["version"], str))
                and (result is None or isinstance(result, dict)) and type(package["made"]) is bool
                and (report["start_failed"] is None or isinstance(report["start_failed"], str))
                and report["result_readable"] is not False)
    except (ValueError, UnicodeDecodeError, KeyError, TypeError):
        return None, REPORT_INVALID
    return (report, REPORT_OK) if fits else (None, REPORT_INVALID)


def outcome_of(report: dict[str, Any] | None, state: str) -> tuple[str, str]:
    """Execution and reason of a platform run that completed by itself, from its report (section 4.3)."""
    if report is None or state != REPORT_OK:
        return FAILED, "agent_error"                       # no report and no timeout, or a report that cannot be read
    if report["start_failed"]:
        return FAILED, "start_failed"
    agent, result = report["agent"], report["result"]
    if agent["exit_code"] is None:
        # The step began and never wrote its exit code: its time limit ended it. If it never began, nothing ran.
        return (INTERRUPTED, "time_limit") if agent["began"] else (FAILED, "start_failed")
    if result is None:
        return FAILED, "agent_error"
    subtype = result.get("subtype")
    if subtype == "error_max_turns":
        return FAILED, "turn_limit"
    if subtype == "success" and result.get("is_error") is not True and agent["exit_code"] == 0:
        return COMPLETED, "none"                           # also with `secret_found`: collect then finds no package
    return FAILED, "agent_error"


def usage_of(result: dict[str, Any] | None, billing: str) -> tuple[dict[str, Any] | str, str]:
    """`provenance.usage` and `provenance.model_reported` from the result of the agent (model provider, section 5).

    Without a result the usage is `not reported`: a run that ended without one
    may have used tokens. A value the result does not hold, or holds in a form
    that cannot be a count, is `not reported`; a reported 0 stays 0. The model
    is reported only if the result names exactly one.
    """
    if result is None:
        return NOT_REPORTED, NOT_REPORTED
    totals, per_model = result.get("usage"), result.get("modelUsage")
    models: dict[str, Any] | str = NOT_REPORTED
    model = NOT_REPORTED
    if isinstance(per_model, dict) and per_model:
        named = {name: _per_kind(values, MODEL_TOKENS) for name, values in per_model.items()
                 if isinstance(name, str) and MODEL_NAME.fullmatch(name) and isinstance(values, dict)}
        if named:
            models = named
        if len(per_model) == 1 and len(named) == 1:
            model = next(iter(named))
    cost = result.get("total_cost_usd")
    estimate = cost if type(cost) in (int, float) and math.isfinite(cost) and cost >= 0 else NOT_REPORTED
    return {
        "billing": billing,
        "source": USAGE_SOURCE,
        "models": models,
        "tokens": _per_kind(totals, RESULT_TOKENS) if isinstance(totals, dict) else NOT_REPORTED,
        "estimated_cost_usd": estimate,
        "billed_cost_usd": None,
        "turns": _count(result.get("num_turns")),
    }, model


def provenance_of(order: dict[str, Any], report: dict[str, Any] | None, state: str,
                  platform_run: dict[str, str] | str, billing: str = "subscription") -> dict[str, Any]:
    """The provenance of a run for its run record (adapter contract, section 5; model provider, section 5).

    Only what the work order, the platform or the report say. With a report
    that is missing or cannot be read, every field of the agent is `not reported`.
    """
    usable = report if state == REPORT_OK and report is not None else None
    result = usable["result"] if usable else None
    version = AGENT_VERSION.match(usable["agent"]["version"] or "") if usable else None
    session = result.get("session_id") if result else None
    expires = result.get("credential_expires_at") if result else None
    terminal = result.get("terminal_reason") if result else None
    usage, model = usage_of(result, billing)
    return {
        "adapter": {"name": NAME, "version": VERSION},
        "agent": {"name": AGENT, "version": version.group(1) if version else NOT_REPORTED},
        "provider": PROVIDER,
        "credential": order.get("credential", NOT_REPORTED),
        # as the agent reported it: when the access of the run ends, never the access itself
        "credential_expires_at": expires if isinstance(expires, str) and EXPIRES_AT.fullmatch(expires) else NOT_REPORTED,
        "model_requested": order["model_requested"],
        "model_reported": model,
        "parameters": {"max_turns": order["limits"]["turns"], "allowed_tools": list(TOOLS),
                       "restricted": True, "permission_prompts": "none"},
        "usage": usage,
        "report": state,
        "terminal_reason": terminal if isinstance(terminal, str) and TERMINAL_REASON.fullmatch(terminal) else NOT_REPORTED,
        "session": session if isinstance(session, str) and SESSION.fullmatch(session) else NOT_REPORTED,
        "platform_run": platform_run,
    }


@dataclass(frozen=True)
class _View:
    """What one look at the platform found for a run identifier."""
    status: Status
    seen: tuple = ()                 # every platform run of the identifier: (run, first attempt, jobs)
    run: dict[str, Any] | None = None       # the authoritative run, its first attempt and its job
    first: dict[str, Any] | None = None
    job: dict[str, Any] | None = None
    report: dict[str, Any] | None = None
    report_state: str = REPORT_MISSING


# ---------------------------------------------------------------------- adapter

class ClaudeCodeAdapter(AgentAdapter):
    """The adapter `claude-code`.

    `repo` is the project repository on GitHub, `owner/name`. `platform`
    replaces the access to GitHub, for tests. `working_directory` is the
    folder of the core: the lock of a start lies there, and the work orders
    are read from its records branch unless `work_orders` is given, a callable
    that returns the work order of a run identifier or None.
    """

    def __init__(self, repo: str | None = None, clock: Clock | None = None, *, platform: Platform | None = None,
                 working_directory: Path | str | None = None,
                 work_orders: Callable[[str], dict[str, Any] | None] | None = None,
                 setup_margin_minutes: int = 10, termination_timeout_minutes: float = 5,
                 dispatch_grace_seconds: float = 120, lock_wait_seconds: float = 60, default_branch: str = "main",
                 executable: str = "gh", billing: str = "subscription",
                 sleep: Callable[[float], None] = time.sleep) -> None:
        if platform is None:
            if repo is None:
                raise ValueError("the adapter claude-code needs the project repository on GitHub: repo='owner/name'")
            platform = GhPlatform(repo, executable, default_branch)
        if billing not in ("subscription", "api"):
            raise ValueError("billing is 'subscription' or 'api'")
        self.platform = platform
        self.default_branch = default_branch
        self.clock = clock or Clock()
        self.working_directory = Path(working_directory) if working_directory is not None else None
        self.work_orders = work_orders
        self.setup_margin = int(setup_margin_minutes)
        self.termination_timeout = timedelta(minutes=termination_timeout_minutes)
        self.dispatch_grace = timedelta(seconds=dispatch_grace_seconds)
        self.lock_wait = lock_wait_seconds
        self.billing = billing
        self._sleep = sleep
        self._guard = threading.Lock()
        self._locks: dict[str, threading.Lock] = {}
        self._orders: dict[str, dict[str, Any]] = {}
        self._dispatched: dict[str, datetime] = {}
        self._terminations: dict[str, datetime] = {}
        self._artifacts: dict[tuple[int, str], dict[str, bytes] | None] = {}

    # ------------------------------------------------------------- contract

    def describe(self) -> Description:
        return Description(name=NAME, version=VERSION, contract_version=CONTRACT_VERSION, agent=AGENT)

    def start(self, work_order: dict[str, Any]) -> Started | StartRefused | Unresolved:
        run_id = self._checked(work_order["run"])
        with self._guard:
            self._orders[run_id] = work_order
            lock = self._locks.setdefault(run_id, threading.Lock())
        with lock:                                         # starts of this process, one after the other
            held = self._take_lock_file(run_id)            # starts of another process of the same core
            if held is None:
                return Unresolved(f"another start of the run {run_id} holds the lock of the working directory")
            try:
                status = self.status(run_id)
                if isinstance(status, Unresolved):
                    return status                          # nothing is dispatched while the status is unknown
                if not isinstance(status, NotFound):
                    return Started(run_id)                 # a run exists; dispatch nothing
                sent = self._dispatched.get(run_id)
                if sent is not None and self.clock.now() - sent < self.dispatch_grace:
                    return Started(run_id)                 # dispatched a moment ago; GitHub does not list it yet
                limits = work_order["limits"]
                inputs = {"run_id": run_id, "turns": str(int(limits["turns"])),
                          "agent_minutes": str(int(limits["time_minutes"])),
                          "job_minutes": str(int(limits["time_minutes"]) + self.setup_margin)}
                try:
                    self.platform.dispatch(inputs)
                except PlatformError as exc:
                    if exc.refused:
                        return StartRefused("start_failed")
                    return Unresolved(f"whether the run {run_id} was dispatched is not known: {exc}")
                self._dispatched[run_id] = self.clock.now()
                return Started(run_id)
            finally:
                self._release_lock_file(held)

    def status(self, run_id: str) -> Status:
        return self._look(self._checked(run_id)).status

    def jobs(self, ordered: dict[str, str], repository: str) -> dict[str, dict[str, Any]]:
        """See `AgentAdapter.jobs`. Two jobs of one run exist when a dispatch was repeated: the one that runs is named, else
        the one that waits, else one that succeeded (a second one is refused in its first step and ends as failed)."""
        wanted = {f"agent {self._checked(run_id)}": run_id for run_id in ordered}
        order = ("running", "queued", "finished", "failed", "unknown")
        found: dict[str, dict[str, Any]] = {}
        try:
            for listed in self.platform.latest() if wanted else ():
                run_id = wanted.get(listed.get("display_title"))
                if run_id is None or not _started_by_the_core(listed, ordered[run_id], repository, self.default_branch):
                    continue
                job = _job_of(listed)
                if run_id not in found or order.index(job["state"]) < order.index(found[run_id]["state"]):
                    found[run_id] = job
        except (KeyError, TypeError, AttributeError) as exc:
            raise PlatformError(f"the list of runs has another form than expected ({type(exc).__name__})") from None
        return found

    def terminate(self, run_id: str) -> TerminationRequested:
        view = self._look(self._checked(run_id))
        for run, first, _ in view.seen:
            if first.get("status") != "completed":
                try:
                    self.platform.cancel(run["id"])
                except PlatformError:
                    pass                                   # whether it took effect is seen through `status`
        with self._guard:
            self._terminations.setdefault(run_id, self.clock.now())
        return TerminationRequested(run_id)

    def collect(self, run_id: str) -> Collected:
        view = self._look(self._checked(run_id))
        status = view.status
        if not isinstance(status, Ended):
            raise CollectRefused(run_id, status)
        order = self._order(run_id)
        if view.run is None:                               # every run ended without a claim
            started = min(_moment(run["created_at"]) for run, _, _ in view.seen)
            ended = max(_moment(first["updated_at"]) for _, first, _ in view.seen)
            return collected(status.execution, status.reason, started, ended,
                             provenance_of(order, None, REPORT_MISSING, NOT_REPORTED, self.billing), None, order)
        job, first = view.job, view.first
        started = _moment(job.get("started_at") or first["run_started_at"])
        ended = max(started, _moment(job.get("completed_at") or first["updated_at"]))
        address = first.get("html_url")
        platform_run = ({"id": str(view.run["id"]), "url": address}
                        if isinstance(address, str) and address.startswith("https://") else NOT_REPORTED)
        package = None
        if status.execution == COMPLETED:
            files = self._artifact(view.run["id"], PACKAGE_ARTIFACT)
            if files is not None and "change.patch" in files and "manifest.json" in files:
                try:
                    manifest = json.loads(files["manifest.json"].decode("utf-8"))
                except (ValueError, UnicodeDecodeError):
                    manifest = None                        # refused by the shared check: not a mapping
                package = Package(files["change.patch"], manifest)
        return collected(status.execution, status.reason, started, ended,
                         provenance_of(order, view.report, view.report_state, platform_run, self.billing), package, order)

    # ------------------------------------------------------------ internals

    @staticmethod
    def _checked(run_id: Any) -> str:
        if not isinstance(run_id, str) or not RUN_ID.fullmatch(run_id):
            raise ValueError(f"{run_id!r} is not the identifier of a run")
        return run_id

    def _artifact(self, platform_run: int, name: str) -> dict[str, bytes] | None:
        """An artifact of a platform run that has completed. One that was read is kept and not fetched again.

        An artifact that was not there is asked for again: it does not appear later, but the answer
        "none" is only as old as the last look, so a re-run in between is seen.
        """
        key = (int(platform_run), name)
        if self._artifacts.get(key) is None:
            self._artifacts[key] = self.platform.artifact(platform_run, name)
        return self._artifacts[key]

    def _look(self, run_id: str) -> _View:
        try:
            runs = sorted(self.platform.runs(run_id), key=lambda run: (run.get("created_at", ""), run["id"]))
            if not runs:
                return _View(NotFound())
            seen = tuple((run, self.platform.attempt(run["id"]), self.platform.jobs(run["id"])) for run in runs)
            return self._mapped(run_id, seen)
        except PlatformError as exc:
            return _View(Unresolved(f"the platform does not answer: {exc}"))
        except (KeyError, TypeError, ValueError, AttributeError) as exc:
            return _View(Unresolved(f"the answer of the platform has another form than expected ({type(exc).__name__})"))

    def _mapped(self, run_id: str, seen: tuple) -> _View:
        """The table of section 4.3."""
        claimed = [(run, first, job) for run, first, jobs in seen for job in jobs
                   if (_step(job, CLAIM_STEP) or {}).get("conclusion") == "success"]
        if len(claimed) > 1:
            return _View(Unresolved(f"{len(claimed)} platform runs claimed the run {run_id}; the answer contradicts itself"), seen)
        if not claimed:
            if any(first["status"] != "completed" for _, first, _ in seen):
                return _View(Pending(), seen)              # queued, or in progress before the claim
            return _View(Ended(FAILED, "start_failed"), seen)          # every run ended without a successful claim
        run, first, job = claimed[0]
        view = dict(seen=seen, run=run, first=first, job=job)
        if first["status"] != "completed":
            requested = self._terminations.get(run_id)
            if requested is not None and self.clock.now() >= requested + self.termination_timeout:
                return _View(Unresolved("termination was requested and not confirmed within the termination timeout"), **view)
            return _View(Running(_moment(job["started_at"])), **view)
        conclusions = {first["conclusion"], job.get("conclusion")}
        if not isinstance(first["conclusion"], str) or job.get("status") != "completed":
            return _View(Unresolved("the platform run is completed, but its conclusion or its job is not; the answer contradicts itself"), **view)
        if "timed_out" in conclusions:
            return _View(Ended(INTERRUPTED, "time_limit"), **view)
        if "cancelled" in conclusions:
            limit = any(TIMEOUT_ANNOTATION in str(note.get("message", "")) for note in self.platform.annotations(job["id"]))
            return _View(Ended(INTERRUPTED, "time_limit" if limit else "cancelled"), **view)
        # From here on the outcome is read from the artifacts of the first attempt. After a re-run GitHub
        # does not hand them out any more; then no outcome is reported, whatever the steps say.
        rerun = int(run.get("run_attempt", 1)) > 1
        files = self._artifact(run["id"], REPORT_ARTIFACT)
        if rerun and files is None:
            return _View(Unresolved(RERUN_REPLACED), **view)
        report, state = read_report(files, run_id, run["id"])
        if (_step(job, ORDER_STEP) or {}).get("conclusion") != "success":
            # step 3 failed, or was never reached; the report, if there is one, says why
            return _View(Ended(FAILED, "start_failed"), report=report, report_state=state, **view)
        outcome = outcome_of(report, state)
        if (rerun and outcome[0] == COMPLETED and report["package"]["made"]
                and self._artifact(run["id"], PACKAGE_ARTIFACT) is None):
            return _View(Unresolved(RERUN_REPLACED), **view)       # the report was read before the re-run, the package not
        return _View(Ended(*outcome), report=report, report_state=state, **view)

    def _order(self, run_id: str) -> dict[str, Any]:
        """The work order of a run: the one given to `start`, or the one of the records branch."""
        if run_id in self._orders:
            return self._orders[run_id]
        order = self.work_orders(run_id) if self.work_orders is not None else self._order_from_git(run_id)
        if order is None:
            raise LookupError(f"no work order of the run {run_id} was found; fetch the records branch first")
        self._orders[run_id] = order
        return order

    def _order_from_git(self, run_id: str) -> dict[str, Any] | None:
        folder = self.working_directory or Path.cwd()

        def git(*args: str) -> bytes | None:
            done = subprocess.run([program("git"), "-C", str(folder), *args], stdin=subprocess.DEVNULL, capture_output=True)
            return done.stdout if done.returncode == 0 else None

        listed = git("ls-tree", "-r", "--name-only", f"refs/heads/{RECORDS_BRANCH}", "--", "workorders")
        for path in (listed or b"").decode("utf-8", errors="replace").splitlines():
            shown = git("show", f"refs/heads/{RECORDS_BRANCH}:{path}")
            try:
                data = yaml.safe_load(shown.decode("utf-8")) if shown is not None else None
            except (yaml.YAMLError, UnicodeDecodeError):
                continue
            if isinstance(data, dict) and data.get("run") == run_id:
                return data
        return None

    # The lock of section 4.4, step 1: one file per run identifier in the working directory of the
    # core, created exclusively and removed after the start. It covers two processes of the same core.

    def _take_lock_file(self, run_id: str) -> Path | None:
        folder = self.working_directory or Path(tempfile.gettempdir())
        path = folder / f".factory-start-{run_id}.lock"
        waited = 0.0
        while True:
            try:
                os.close(os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY))
                return path
            except FileExistsError:
                try:                                       # a lock left behind by a start that never finished
                    if time.time() - path.stat().st_mtime > STALE_LOCK_SECONDS:
                        path.unlink()
                        continue
                except OSError:
                    pass
                if waited >= self.lock_wait:
                    return None
                self._sleep(0.5)
                waited += 0.5
            except OSError:
                return None

    @staticmethod
    def _release_lock_file(path: Path) -> None:
        try:
            path.unlink()
        except OSError:
            pass
