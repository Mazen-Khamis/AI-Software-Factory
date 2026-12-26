"""The adapter contract: how the core reaches a coding agent (IR-001).

Specification: docs/03-architecture/spec/adapter-contract.md, sections 2, 3, 5 and 6.
Contract version 1.

An adapter starts and observes the agent's run and fetches what it produced. It
never writes to a repository (ADR-0002). `status` reports the platform run; the
final outcome of a run is fixed by the core only after `collect` and its own
check of the package.
"""

from __future__ import annotations

import hashlib
from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any

CONTRACT_VERSION = "1"
NOT_REPORTED = "not reported"

COMPLETED, FAILED, INTERRUPTED = "completed", "failed", "interrupted"
EXECUTIONS = (COMPLETED, FAILED, INTERRUPTED)

# Reason codes of the run record that `status` may report. `package_rejected`
# arises only after collection (section 5) and is never reported by `status`.
STATUS_REASONS = ("none", "start_failed", "time_limit", "turn_limit", "agent_error", "cancelled")

# Exactly the fields of the provenance of a run record (factory/run/1).
PROVENANCE_FIELDS = ("adapter", "agent", "provider", "credential", "credential_expires_at", "model_requested",
                     "model_reported", "parameters", "usage", "report", "terminal_reason", "session", "platform_run")

# `provenance.report`: whether the report of the run could be read (model provider, section 5).
REPORT_OK, REPORT_MISSING, REPORT_INVALID = "ok", "missing", "invalid"

MAX_PATCH_BYTES = 1024 * 1024   # size limit of a change package (section 4.6)


def _check_outcome(execution: str, reason: str) -> None:
    if execution not in EXECUTIONS:
        raise ValueError(f"execution must be one of {', '.join(EXECUTIONS)}, not {execution!r}")
    if reason not in STATUS_REASONS:
        raise ValueError(f"reason {reason!r} is not a reason code that a status may carry")
    if (execution == COMPLETED) != (reason == "none"):
        raise ValueError("completed carries the reason none; failed and interrupted never do (IR-005)")


# ----------------------------------------------------------- results of start

@dataclass(frozen=True)
class Started:
    """A run with this identifier exists; nothing says it was started by this call (IR-008)."""
    run_id: str


@dataclass(frozen=True)
class StartRefused:
    """The platform refused the start. No run exists; `collect` is not called."""
    reason: str = "start_failed"


@dataclass(frozen=True)
class TerminationRequested:
    """Termination was requested. Whether it took effect is seen through `status` (IR-006)."""
    run_id: str


# ------------------------------------------------------------------- statuses

@dataclass(frozen=True)
class NotFound:
    """No run with this identifier exists, and the platform could be asked."""


@dataclass(frozen=True)
class Pending:
    """Requested, not yet running."""


@dataclass(frozen=True)
class Running:
    """The agent works."""
    started: datetime


@dataclass(frozen=True)
class Ended:
    """The end of the platform run is confirmed. Not the final outcome (section 5)."""
    execution: str
    reason: str

    def __post_init__(self) -> None:
        _check_outcome(self.execution, self.reason)


@dataclass(frozen=True)
class Unresolved:
    """The status cannot be established. Never to be read as an end (IR-007)."""
    reason: str


Status = NotFound | Pending | Running | Ended | Unresolved


# ------------------------------------------------------------------ collected

@dataclass(frozen=True)
class Package:
    """A change package: the patch and its manifest (ADR-0002, point 2).

    The manifest names `run_id`, `base_commit`, `sha256` and `size` of the patch,
    and `files`, the list of changed files.
    """
    patch: bytes
    manifest: dict[str, Any]


@dataclass(frozen=True)
class Collected:
    """What a run produced, fetched after its platform end was confirmed.

    `package` is None when no package was made or `collect` refused it;
    `package_refused` then names why. A refused package is not an error.
    """
    execution: str
    reason: str
    started: datetime
    ended: datetime
    provenance: dict[str, Any]
    package: Package | None
    package_refused: str | None

    def __post_init__(self) -> None:
        _check_outcome(self.execution, self.reason)
        if set(self.provenance) != set(PROVENANCE_FIELDS):
            raise ValueError("the provenance must have exactly the fields of the run record")
        if (self.package is None) == (self.package_refused is None):
            raise ValueError("either a package or the reason why there is none")


@dataclass(frozen=True)
class Description:
    """Who an adapter is (IR-002)."""
    name: str
    version: str
    contract_version: str
    agent: str


class PlatformError(ConnectionError):
    """The platform did not do what was asked. `refused` is true if it answered and said no."""

    def __init__(self, message: str, refused: bool = False) -> None:
        self.refused = refused
        super().__init__(message)


class CollectRefused(Exception):
    """`collect` was called for a run whose platform end is not confirmed."""

    def __init__(self, run_id: str, status: Status) -> None:
        self.run_id = run_id
        self.status = status
        super().__init__(f"run {run_id} is {type(status).__name__}; collect needs a confirmed end")


# ------------------------------------------------------------------- contract

class AgentAdapter(ABC):
    """The contract. The core gets adapters only from the registry `factory.adapters`."""

    @abstractmethod
    def start(self, work_order: dict[str, Any]) -> Started | StartRefused | Unresolved:
        """Start the run named in the work order record, unless it already exists.

        `work_order` is the loaded record (`factory/workorder/1`), already written.
        Idempotent, also for requests at the same time (IR-008).
        """

    @abstractmethod
    def status(self, run_id: str) -> Status:
        """Status of the platform run, found by its identifier only (IR-007)."""

    @abstractmethod
    def terminate(self, run_id: str) -> TerminationRequested:
        """Request the termination of the run (IR-006)."""

    @abstractmethod
    def collect(self, run_id: str) -> Collected:
        """Fetch report and package. Raises CollectRefused unless the status is `Ended`."""

    def jobs(self, ordered: dict[str, str], repository: str) -> dict[str, dict[str, Any]]:
        """Where the jobs of these runs are, for the eyes of a person only, in as few requests as possible. `ordered` gives the
        time of the work order of each run, `repository` the project on GitHub: a job that is older, or not started there from
        the default branch, is not the one the core started, whatever its name. Per run `state`
        (queued, running, finished, failed or unknown), `since`, `url` and `text`. A run it knows no job of is left out; an
        adapter without jobs on a platform knows none. No outcome is read from it: that is what `status` is for."""
        return {}

    @abstractmethod
    def describe(self) -> Description:
        """Name and version of the adapter, contract version, agent name."""


# ------------------------------------------------------- shared package check

def check_package(package: Package | None, work_order: dict[str, Any],
                  max_bytes: int = MAX_PATCH_BYTES) -> str | None:
    """Why `collect` refuses this package, or None if it accepts it (section 4.6).

    Used by every adapter in `collect`. It matches the package to the run and
    the base commit; it does not look at what the patch changes. That is the
    core's check of the resulting tree (ADR-0002, point 3).
    """
    if package is None:
        return "the run produced no package"
    manifest = package.manifest
    if not isinstance(manifest, dict):
        return "the manifest of the package is not a mapping"
    if manifest.get("run_id") != work_order["run"]:
        return f"the manifest names the run {manifest.get('run_id')}, not {work_order['run']}"
    started_from = work_order.get("continues", {}).get("commit") or work_order["base_commit"]    # a correction attempt (RC-015)
    if manifest.get("base_commit") != started_from:
        return f"the manifest names the base commit {manifest.get('base_commit')}, not {started_from}"
    if len(package.patch) > max_bytes:
        return f"the patch has {len(package.patch)} bytes; the limit is {max_bytes}"
    if manifest.get("size") != len(package.patch):
        return f"the manifest states {manifest.get('size')} bytes, the patch has {len(package.patch)}"
    if manifest.get("sha256") != hashlib.sha256(package.patch).hexdigest():
        return "the SHA-256 in the manifest does not match the patch"
    return None


def collected(execution: str, reason: str, started: datetime, ended: datetime,
              provenance: dict[str, Any], package: Package | None,
              work_order: dict[str, Any]) -> Collected:
    """Build the result of `collect`, with the shared check of the package applied."""
    refused = check_package(package, work_order)
    return Collected(execution, reason, started, ended, provenance,
                     package if refused is None else None, refused)


# ---------------------------------------------------------------------- clock

class Clock:
    """The time, in UTC."""

    def now(self) -> datetime:
        return datetime.now(timezone.utc).replace(microsecond=0)


class FakeClock(Clock):
    """A clock that the tests move, so that time limits are tested without waiting."""

    def __init__(self, start: datetime | None = None) -> None:
        self._now = start or datetime(2026, 11, 24, 20, 15, 3, tzinfo=timezone.utc)

    def now(self) -> datetime:
        return self._now

    def advance(self, minutes: float) -> None:
        if minutes < 0:
            raise ValueError("a clock does not go back")
        self._now += timedelta(minutes=minutes)
