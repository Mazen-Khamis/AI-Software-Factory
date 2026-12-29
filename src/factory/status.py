"""Approvals of states and the status derived from records.

Specification: docs/03-architecture/spec/record-formats.md, sections 3, 4 and 6; ADR-0005.

Every function takes the valid records of the project (the result of
`RecordsBranch.read_records()`), the project repository, and the commit of the
default branch whose artifacts count. Artifacts are read only at that commit,
with Git, never from a working tree. Nothing is written: no file, no record and
no Git reference (DR-043).

No status is stored anywhere. `derived_status` computes it from the artifacts
at the commit and from the records, every time it is asked; no record and no
artifact has a field for it (DR-020).

A start that waits for an approval keeps waiting. The only thing that turns
`Waiting` into `Permitted` is a new approval record, which only a human key can
sign (records_branch, SR-006). There is no time limit, no default answer and no
record of the factory that changes it (FR-028).
"""

from __future__ import annotations

import copy
import functools
import re
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable

from factory.programs import program
from factory.records import RecordError, load_record, state_of
from factory.records_branch import Record

FRAME_PATH = ".factory/frame.yaml"
SIGNERS_PATH = ".factory/allowed_signers"

OPEN = "open"                                # the one level whose content may reach the model provider of a role
SUPPORTED_LEVELS = (OPEN, "restricted")
STATE_KINDS = ("frame", "requirement", "task", "tests")
PLAN_PATH = "plans/{}.yaml"                  # the plan an approval of states may cover as well (RC-015, proposed)

NOT_APPROVED, APPROVED, IMPLEMENTED, VERIFIED, STALE = "not approved", "approved", "implemented", "verified", "stale"
STATUSES = (NOT_APPROVED, APPROVED, IMPLEMENTED, VERIFIED, STALE)

NO_APPROVAL = "no approval of the current states"


class ArtifactError(Exception):
    """An artifact of the project is missing or does not conform at the commit. Names the file."""

    def __init__(self, path: str, reason: str) -> None:
        self.path = path
        self.reason = reason
        super().__init__(f"{path}: {reason}")


class ProjectRefused(Exception):
    """The factory does not work on this project (SR-040)."""

    def __init__(self, reason: str) -> None:
        self.reason = reason
        super().__init__(reason)


@dataclass(frozen=True)
class States:
    """The current states of everything a start of one task depends on (record formats, section 4)."""
    project: str            # name of the project, the ref of the frame state
    requirement_id: str     # the requirement the task names
    task_id: str
    frame: str
    requirement: str
    task: str
    tests: str

    def as_dict(self) -> dict[str, str]:
        return {kind: getattr(self, kind) for kind in STATE_KINDS}

    def refs(self) -> dict[str, str]:
        """What an approval must name for each kind."""
        return {"frame": self.project, "requirement": self.requirement_id,
                "task": self.task_id, "tests": self.task_id}


@dataclass(frozen=True)
class Permitted:
    """A start is permitted by this approval of exactly these states."""
    approval_id: str
    states: dict[str, str]


@dataclass(frozen=True)
class Waiting:
    """A start waits for an approval. `reasons` say what is not covered."""
    reasons: tuple[str, ...]


@dataclass(frozen=True)
class Derived:
    """A derived status with the identifiers of the records it follows from, and why."""
    status: str
    records: tuple[str, ...]
    reasons: tuple[str, ...] = ()


# ------------------------------------------------------------------ artifacts

_FULL_COMMIT = re.compile(r"[0-9a-f]{40,64}")
_REMEMBERED_AT_MOST = 4096


def at_commit(function):
    """Remember what a function read at a commit, for the life of this process (FR-148, proposed).

    The content of a commit never changes, so what was read at a full commit
    identifier is read once. A branch name or a short identifier is read every
    time, and an error is never remembered. The caller gets its own copy.
    """
    remembered: dict[tuple, Any] = {}

    @functools.wraps(function)
    def read(repo: Path | str, commit: str, *more):
        if not _FULL_COMMIT.fullmatch(commit):
            return function(repo, commit, *more)
        key = (str(repo), commit, *(tuple(part) if isinstance(part, list) else part for part in more))
        if key not in remembered:
            if len(remembered) >= _REMEMBERED_AT_MOST:
                remembered.clear()
            remembered[key] = function(repo, commit, *more)
        return copy.deepcopy(remembered[key])

    return read


def _show(repo: Path | str, commit: str, path: str) -> bytes:
    result = subprocess.run([program("git"), "-C", str(repo), "show", f"{commit}:{path}"],
                            stdin=subprocess.DEVNULL, capture_output=True)
    if result.returncode != 0:
        raise ArtifactError(path, f"does not exist at commit {commit}")
    return result.stdout


@at_commit
def _artifact(repo: Path | str, commit: str, path: str, kind: str) -> dict[str, Any]:
    """Read one artifact at the commit and check it against its format (FR-007)."""
    content = _show(repo, commit, path)
    with tempfile.TemporaryDirectory(prefix="factory-artifact-") as tmp:
        file = Path(tmp) / Path(path).name
        file.write_bytes(content)
        try:
            data = load_record(file)
        except RecordError as exc:
            raise ArtifactError(path, exc.reason) from None
    if data["schema"] != f"factory/{kind}/1":
        raise ArtifactError(path, f"is not a {kind}; its schema is {data['schema']}")
    return data


def _state(repo: Path | str, commit: str, paths: Iterable[str]) -> str:
    return _state_of_files(repo, commit, list(paths))


@at_commit
def _state_of_files(repo: Path | str, commit: str, paths: list[str]) -> str:
    for path in paths:
        _show(repo, commit, path)             # a missing file is an error that names the file
    try:
        return state_of(repo, commit, paths)
    except ValueError as exc:
        raise ArtifactError(", ".join(paths), str(exc)) from None


@at_commit
def current_states(repo: Path | str, commit: str, task_id: str) -> States:
    """The four state identifiers of a task at the commit: frame, requirement, task and tests.

    Raises ArtifactError, naming the file, if an artifact is missing or does not conform.
    """
    frame = _artifact(repo, commit, FRAME_PATH, "frame")
    task_path = f"tasks/{task_id}.yaml"
    task = read_task(repo, commit, task_id)
    requirement_path = f"requirements/{task['requirement']}.yaml"
    requirement = _artifact(repo, commit, requirement_path, "requirement")
    if requirement["id"] != task["requirement"]:
        raise ArtifactError(requirement_path, f"holds the requirement {requirement['id']}, not {task['requirement']}")
    return States(
        project=frame["project"], requirement_id=requirement["id"], task_id=task_id,
        frame=_state(repo, commit, [FRAME_PATH, SIGNERS_PATH]),
        requirement=_state(repo, commit, [requirement_path]),
        task=_state(repo, commit, [task_path]),
        tests=_state(repo, commit, [*task["acceptance_tests"], *task["test_support"]]),
    )


def read_task(repo: Path | str, commit: str, task_id: str) -> dict[str, Any]:
    """The task at the commit, checked against its format. Raises ArtifactError, naming the file."""
    path = f"tasks/{task_id}.yaml"
    task = _artifact(repo, commit, path, "task")
    if task["id"] != task_id:
        raise ArtifactError(path, f"holds the task {task['id']}, not {task_id}")
    return task


def read_frame(repo: Path | str, commit: str) -> dict[str, Any]:
    """The frame at the commit, checked against its format. Raises ArtifactError, naming the file."""
    return _artifact(repo, commit, FRAME_PATH, "frame")


def read_requirement(repo: Path | str, commit: str, requirement_id: str) -> dict[str, Any]:
    """The requirement at the commit, checked against its format. Raises ArtifactError, naming the file."""
    return _artifact(repo, commit, f"requirements/{requirement_id}.yaml", "requirement")


def check_project(repo: Path | str, commit: str) -> dict[str, Any]:
    """Refuse a project whose confidentiality level the factory does not support (SR-040).

    Returns the frame. `open` and `restricted` are supported; `local only` is
    refused, because the agent runs in the cloud. A frame without a level does
    not conform to its format and raises ArtifactError.

    Not checked here: whether a `restricted` project is on a plan of the
    platform that has the protection rules of ADR-0005 and ADR-0006. That is
    the check of the rules before work starts (package 10).
    """
    frame = read_frame(repo, commit)
    level = frame["confidentiality"]
    if level not in SUPPORTED_LEVELS:
        raise ProjectRefused(
            f"the project {frame['project']} has the confidentiality level '{level}'; "
            f"the factory works only on projects of the levels {' and '.join(SUPPORTED_LEVELS)}")
    return frame


def role_refusal(repo: Path | str, commit: str) -> str | None:
    """Why no role may read the project whose frame lies at the commit, or None if one may (ADR-0020, remaining risks;
    issue #195). A role sends what it reads to a model provider, and only the level `open` allows that. A level that
    cannot be read counts as not open.
    """
    try:
        level = read_frame(repo, commit)["confidentiality"]
    except ArtifactError as exc:
        why = f"cannot be read ({exc})"
    else:
        if level == OPEN:
            return None
        why = f"is '{level}'"
    return f"the confidentiality of the project {why}; a role sends what it reads to its model provider, so it reads only a project that is '{OPEN}'"


# ------------------------------------------------------------------ approvals

def _state_approvals(records: Iterable[Record]) -> list[Record]:
    return [r for r in records if r.kind == "approval" and r.data["covers"][0].get("kind") != "change"]


def _concerns(approval: Record, task_id: str) -> bool:
    return any(c.get("kind") in ("task", "tests") and c.get("ref") == task_id for c in approval.data["covers"])


def _gaps(approval: Record, states: States) -> list[str]:
    """Why this approval does not cover exactly the current states; empty if it does.

    The approval of a plan covers several tasks (RC-015, proposed): of its
    entries, the frame and those of this task, its requirement and its tests
    count here; the plan itself is checked by `_plan_gaps`.
    """
    gaps = []
    wanted, refs = states.as_dict(), states.refs()
    covers = approval.data["covers"]
    in_plan = "plan" in approval.data
    if in_plan:
        covers = [c for c in covers if c.get("kind") == "frame" or c.get("ref") == refs.get(c.get("kind"))]
    for kind in STATE_KINDS:
        entries = [c for c in covers if c.get("kind") == kind]
        if len(entries) != 1:
            gaps.append(f"{approval.id} has {len(entries)} entries for the {kind}; exactly one is needed")
            continue
        entry = entries[0]
        if entry.get("ref") != refs[kind]:
            gaps.append(f"{approval.id} approves the {kind} of {entry.get('ref')}, not of {refs[kind]}")
        elif entry.get("state") != wanted[kind]:
            gaps.append(f"{approval.id} approves the {kind} of {refs[kind]} in the state {entry.get('state')}; "
                        f"its current state is {wanted[kind]}")
    if len(covers) != len(STATE_KINDS) and not in_plan:
        gaps.append(f"{approval.id} has {len(covers)} entries; exactly the four of frame, requirement, task and tests are needed")
    return gaps


def _plan_gaps(approval: Record, repo: Path | str, commit: str) -> list[str]:
    """Why the approval of a plan does not cover the plan in its current state; empty if it does, or for no plan."""
    plan_id = approval.data.get("plan")
    if plan_id is None:
        return []
    entries = [c for c in approval.data["covers"] if c.get("kind") == "plan"]
    if len(entries) != 1 or entries[0].get("ref") != plan_id:
        return [f"{approval.id} names the plan {plan_id} but does not cover exactly it"]
    try:
        current = _state(repo, commit, [PLAN_PATH.format(plan_id)])
    except ArtifactError as exc:
        return [f"{approval.id} approves the plan {plan_id}, whose file {exc.reason}"]
    if entries[0].get("state") != current:
        return [f"{approval.id} approves the plan {plan_id} in the state {entries[0].get('state')}; its current state is {current}"]
    return []


def _all_gaps(approval: Record, states: States, repo: Path | str, commit: str) -> list[str]:
    return _gaps(approval, states) + _plan_gaps(approval, repo, commit)


def start_permission(records: Iterable[Record], repo: Path | str, commit: str, task_id: str) -> Permitted | Waiting:
    """Whether the implementation of the task may start (FR-030, FR-031).

    Permitted only if one approval of states covers exactly the frame of the
    project, the requirement of the task, the task and its tests, each in its
    current state at the commit. Raises ProjectRefused for a project the
    factory does not work on, and ArtifactError for a missing or invalid artifact.

    `Waiting` is an answer, not a state that is kept: asked again with the same
    records and files, the answer is the same. Records of the factory (work
    orders, runs, blockers, evidence) are not looked at here at all (FR-028).
    """
    check_project(repo, commit)
    states = current_states(repo, commit, task_id)
    reasons: list[str] = []
    permitting = None
    for approval in _state_approvals(records):
        gaps = _all_gaps(approval, states, repo, commit)
        if not gaps:
            permitting = approval                  # the latest approval of the current states
        elif _concerns(approval, task_id):
            reasons.extend(gaps)
    if permitting is not None:
        return Permitted(permitting.id, states.as_dict())
    return Waiting((NO_APPROVAL, *reasons))


# --------------------------------------------------------------------- status

def derived_status(records: Iterable[Record], repo: Path | str, commit: str, task_id: str) -> Derived:
    """The status of a task, derived from records and from the artifacts at the commit (DR-020, FR-082).

    - `approved`: `start_permission` is `Permitted`.
    - `implemented`: in addition, a run record with the outcome `completed`
      exists whose work order starts from an approval of the current states.
    - `verified`: in addition, an evidence record with `result: passed` exists
      for that work order, whose `test_state` is the current test state and
      whose `implementation_commit` is that of the run.
    - `stale`: an approval, a work order, a run or evidence exists for the task,
      but not for the states that are current now.
    - `not approved`: none of these.

    For `verified`, the evidence record must say `attestation.verified: true`.
    This trusts the record of the factory. The full rule, in which the
    attestation is verified again against GitHub and a change approval is
    needed for a merge, belongs to verification and evidence (package 08) and
    to the approval gate (package 09).

    The status is never read from a field; no record and no artifact carries one.
    """
    records = list(records)
    permission = start_permission(records, repo, commit, task_id)
    states = current_states(repo, commit, task_id)
    current = states.as_dict()

    valid = {a.id for a in _state_approvals(records) if not _all_gaps(a, states, repo, commit)}
    by_kind = {kind: [r for r in records if r.kind == kind] for kind in ("workorder", "run", "evidence")}
    orders = [o for o in by_kind["workorder"] if o.data["task"] == task_id]
    order_ids = {o.id for o in orders}

    if isinstance(permission, Waiting):
        earlier = [a.id for a in _state_approvals(records) if _concerns(a, task_id)]
        earlier += [r.id for r in records if r.kind == "approval" and r.data["covers"][0].get("kind") == "change"
                    and r.data["covers"][0].get("ref") == task_id]
        earlier += [o.id for o in orders]
        earlier += [r.id for r in by_kind["run"] if r.data["work_order"] in order_ids]
        earlier += [e.id for e in by_kind["evidence"] if e.data["task"] == task_id]
        if earlier:
            return Derived(STALE, tuple(earlier), permission.reasons)
        return Derived(NOT_APPROVED, (), permission.reasons)

    best = Derived(APPROVED, (permission.approval_id,))
    for order in orders:
        start = order.data["starts_from"]
        if start["approval"] not in valid or start["states"] != current:
            continue                               # started from states that are no longer current
        for run in by_kind["run"]:
            if run.data["work_order"] != order.id or run.id != order.data["run"] or run.data["outcome"] != "completed":
                continue
            if best.status == APPROVED:
                best = Derived(IMPLEMENTED, (start["approval"], order.id, run.id))
            for evidence in by_kind["evidence"]:
                data = evidence.data
                if (data["task"] == task_id and data["work_order"] == order.id and data["agent_run"] == run.id
                        and data["result"] == "passed" and data["attestation"].get("verified") is True
                        and data["test_state"] == states.tests
                        and data["implementation_commit"] == run.data["implementation_commit"]):
                    return Derived(VERIFIED, (start["approval"], order.id, run.id, evidence.id))
    return best
