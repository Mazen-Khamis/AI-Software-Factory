"""The records branch and the changes of a project: what the operations and the scripts of tools/owner share.

Each function takes the folder of the project and what it needs, and returns what the core did; the operations of the
groups call them, and so do the scripts of tools/owner, through `factory.cli.commands`.
"""

from __future__ import annotations

import subprocess
import tempfile
from datetime import timedelta
from pathlib import Path
from typing import Any, Callable

import yaml

import factory.adapters
import factory.records_branch
from factory import draft as draft_module, plan as plan_module, project_setup
from factory.application import seams, views
from factory.application.context import _now, _time
from factory.application.errors import Refused, Usage, action, command
from factory.merge import ChangeRefused, Merge
from factory.programs import program
from factory.records import new_record_id
from factory.records_branch import ROLE_HUMAN, role_of
from factory.runs import RunController
from factory.status import ArtifactError, Permitted, current_states, read_task, start_permission

TEST_ADAPTER = seams.TEST_ADAPTER
CREDENTIAL_VARIABLE = "FACTORY_CREDENTIAL_ID"
REMOTE = "origin"
# what `RunController.advance` says while a run has not ended
STILL_OPEN = ("nothing: the run is pending", "nothing: the run is running", "start requested again",
              "termination requested", "not started")
NO_ANSWER = "no answer yet"             # what it says while a status nobody can tell is only asked again


def records_of(repo_dir, remember_checks: bool = False):
    """The records branch of a project. A reading command keeps the checks that passed in the local cache."""
    if not remember_checks:
        return factory.records_branch.RecordsBranch(repo_dir)
    return factory.records_branch.RecordsBranch(repo_dir, remember_checks=True)


def unpushed(repo_dir, branch: str = "factory-records", remote: str = REMOTE) -> bool:
    """Whether the local records branch holds a commit that `origin` does not have, as far as this clone knows.

    Compared with the remote-tracking branch, which every push and fetch of
    the records branch moves; nothing is asked of the remote. Without a
    remote-tracking branch there is nothing to compare with, and the answer is no.
    """
    counted = subprocess.run([program("git"), "-C", str(repo_dir), "rev-list", "--count",
                              f"refs/remotes/{remote}/{branch}..refs/heads/{branch}"],
                             stdin=subprocess.DEVNULL, capture_output=True, text=True)
    return counted.returncode == 0 and counted.stdout.strip() not in ("", "0")


def push_if_ahead(records, repo_dir) -> bool:
    """Push the records branch only if it has something to push. Returns whether it pushed.

    A command that wrote nothing does not touch the remote; a record that an
    earlier call wrote and could not push goes out with the repeat.
    """
    if not unpushed(repo_dir):
        return False
    records.push_records(REMOTE)
    return True


def _write(records, data: dict[str, Any], path: str, key) -> str:
    with tempfile.TemporaryDirectory(prefix="factory-cli-") as tmp:
        file = Path(tmp) / "record.yaml"
        file.write_bytes(yaml.safe_dump(data, sort_keys=False, allow_unicode=True).encode("utf-8"))
        return records.write_record(file, path, key)


def _human(records, key) -> str:
    """The principal of a human key. A record only a human signs is never written with another key (SR-006).

    Raises WriteRefused, as the records branch does for a record signed with the wrong key.
    """
    principal = records.principal_of(key)
    if role_of(principal) != ROLE_HUMAN:
        raise factory.records_branch.WriteRefused(
            f"an approval, a rejection or a decision is signed with a human key, not with the key of {principal}")
    return principal


def _signer(records, key, session) -> tuple[str, Any, dict[str, str]]:
    """Who signs a record of the owner's authority, with which key, and the fields that name the session: the human key, or
    the key of an open session (ADR-0022, b), whose record names the session and the hash of its policy."""
    if session is None:
        return _human(records, key), key, {}
    return session.principal, session.key, {"session": session.id, "policy": session.policy_hash}


def _as(principal: str, session) -> str:
    """How the line "signs:" names the signer."""
    return f"as {principal}" + (f" (session {session.id}, without the passphrase)" if session is not None else "")


def states_to_approve(repo_dir, task: str):
    """(records branch, its records, head of the default branch, current states, approval that covers them or None).

    The approval that is returned is one after which a start is still
    possible as far as approvals go: it covers exactly the current states,
    no decision `abandon` on the task is newer than it, and fewer work orders
    start from it than the limit `runs` of the task allows. Otherwise a new
    approval is the transition the owner authorises (principle 2), and None is returned.
    """
    head = views.default_head(repo_dir)
    records = records_of(repo_dir)
    found = records.read_records()
    states = current_states(repo_dir, head, task)
    permission = start_permission(found, repo_dir, head, task)
    existing = None
    if isinstance(permission, Permitted):
        existing = permission.approval_id
        position = {r.id: index for index, r in enumerate(found)}
        blockers = {r.id: r for r in found if r.kind == "blocker"}
        for decision in (r for r in found if r.kind == "decision" and r.data["decision"] == "abandon"):
            blocker = blockers.get(decision.data["blocker"])
            if blocker is not None and blocker.data["affects"]["task"] == task and position[existing] < position[decision.id]:
                existing = None
                break
        if existing and RunController.runs_from(found, task, existing) >= read_task(repo_dir, head, task)["limits"]["runs"]:
            existing = None
    return records, found, head, states, existing


def refuse_unless_shown(covers: list[dict[str, str]], shown: list[str] | None) -> None:
    """Raises WriteRefused if an approval would cover other states than those `shown` before an earlier signature, each as
    `<kind> <ref> <state>`; None: nothing was shown before (issue #174)."""
    now = [f"{cover['kind']} {cover['ref']} {cover['state']}" for cover in covers]
    if shown is not None and now != shown:
        raise factory.records_branch.WriteRefused(
            f"states on the default branch are not as they were shown: {_moved(now, shown)}; read them and approve them by themselves")


def state_lines(repo_dir, commit: str, task: str) -> list[str]:
    """The states of a task at the commit, each as `<kind> <ref> <state>`."""
    states = current_states(repo_dir, commit, task)
    return [f"{kind} {states.refs()[kind]} {state}" for kind, state in states.as_dict().items()]


def _moved(now: list[str], shown: list[str]) -> str:
    """What differs between two lists of states, by kind and reference; empty where they are the same."""
    return ", ".join(dict.fromkeys(line.rsplit(" ", 1)[0] for line in [*now, *shown] if line not in now or line not in shown))


def not_with_a_draft(shown: str | None) -> None:
    """Raises Usage: `--shown` is for states on the default branch; a draft has `--draft-head`."""
    if shown is not None:
        raise Usage("shown_invalid", "--shown names a commit of the default branch; with --from, name the draft you read with --draft-head")


def states_shown(commit: str | None, now: str, states_at: Callable[[str], list[str]]) -> list[str] | None:
    """The states the human was shown, as `states_at` gives them for the commit of `--shown` and for the head `now`; None
    without the option. Raises Refused `states_moved`, before anything is signed, when one of them moved since (SR-059)."""
    if commit is None:
        return None
    if not draft_module.COMMIT.fullmatch(commit):
        raise Usage("shown_invalid", "--shown takes the full commit of the default branch you read (40 hexadecimal digits)")
    look = action("read the states again, then approve them as they are now")
    try:
        shown = states_at(commit)
    except ArtifactError as exc:
        raise Refused("states_moved", f"nothing signed: the commit {commit} you read does not hold these states: {exc}", look) from None
    moved = _moved(states_at(now), shown)
    if moved:
        raise Refused("states_moved", f"nothing signed: changed on the default branch since the commit {commit} you read: {moved}", look)
    return shown


def approve_states(repo_dir, key, task: str, note: str | None = None, show: Callable[[str], None] = print,
                   again: bool = False, session=None, shown: list[str] | None = None) -> dict[str, Any]:
    """Approve the current states of a task with the human key, or the key of an open `session` (ADR-0022), and push the
    records branch (FR-030).

    Shows the four states before the record is written. Writes nothing if an
    approval of exactly these states exists after which a start is still
    possible, unless `again` asks for a new one in every case. With `shown` only exactly these states are approved.
    """
    records, found, head, states, existing = states_to_approve(repo_dir, task)
    covers = [{"kind": kind, "ref": states.refs()[kind], "state": state} for kind, state in states.as_dict().items()]
    refuse_unless_shown(covers, shown)
    if existing and not again:
        return {"task": task, "approval": existing, "written": False, "commit": None, "covers": covers,
                "pushed": push_if_ahead(records, repo_dir)}
    principal, key, named = _signer(records, key, session)
    show(f"signs: approval of the states of {task} at the commit {head} of the default branch, {_as(principal, session)}")
    for cover in covers:
        show(f"approves: {cover['kind']} {cover['ref']} {cover['state']}")
    now = _now()
    approval = {"schema": "factory/approval/1", "id": new_record_id("APR", [r.id for r in found], now),
                "created": _time(now), "by": principal, **named, "covers": covers}
    if note:
        approval["note"] = note
    commit = _write(records, approval, f"approvals/states/{approval['id']}.yaml", key)
    records.push_records(REMOTE)
    return {"task": task, "approval": approval["id"], "written": True, "commit": commit, "covers": covers, "pushed": True}


def approve_change(repo_dir, github, key, run: str, note: str | None = None, *, session=None, default_head=None, clock=None, graded=None):
    """Approve the change of a run with the human key, or with the session key of an open session (FR-033). Returns the step of the core."""
    return Merge(repo_dir, records_of(repo_dir), github, clock).approve_change(run, key, note=note, session=session,
                                                                               default_head=default_head, graded=graded)


class PlanPaused(ChangeRefused):
    """The change belongs to a paused plan: nothing of it is merged until the owner resumes it (FR-182, proposed)."""

    def __init__(self, plan: str, paused) -> None:
        super().__init__(f"the plan {plan} is paused by {paused.id} ({paused.data['reason']}); nothing of it is merged until it is resumed")
        self.plan = plan


def merge_change(repo_dir, github, key, run: str, known: list | None = None):
    """Merge the approved change of a run, by the core (FR-032). Returns the step of the core. Every caller comes through here,
    so the pause of its plan is asked here; `known` are the records as they are now, if the caller has read them."""
    branch = records_of(repo_dir)
    records = branch.read_records() if known is None else known
    order = next((r for r in records if r.kind == "workorder" and r.data["run"] == run), None)
    plan_id = plan_module.plan_of_approval(records, order.data["starts_from"]["approval"]) if order else None
    paused = plan_module.paused_by(records, plan_id) if plan_id else None
    if paused is not None:
        raise PlanPaused(plan_id, paused)
    return Merge(repo_dir, branch, github).merge(run, key)


def merge_owner_change(repo_dir, github, branch: str, project: str | None = None):
    """Merge a change of the owner (ADR-0009); with `project` (owner/name) also one signed in a session (ADR-0022, decision 1).
    Returns the step of the core."""
    return Merge(repo_dir, records_of(repo_dir), github).merge_owner_change(branch, project)


def adapter_of(repo_dir, name: str, adapter_name: str, *, clock=None, gh: str | None = None):
    """The adapter of the agent the frame or the work order names. The test adapter needs nothing of GitHub."""
    options: dict[str, Any] = {"clock": clock} if clock is not None else {}
    if adapter_name == TEST_ADAPTER:
        return factory.adapters.get_adapter(TEST_ADAPTER, default_scenario="success", run_minutes=0, **options)
    if gh:
        options["executable"] = gh
    return factory.adapters.get_adapter(adapter_name, repo=name, working_directory=repo_dir, **options)


def controller_of(repo_dir, records, github, name: str, key, adapter_name: str, *, clock=None, gh: str | None = None,
                  check_project: bool = False, base: str | None = None, scan=None) -> RunController:
    """The controller of the runs of a project, with the adapter the frame or the work order names.

    The test adapter calls no model and needs nothing of GitHub. Every other
    adapter runs its agent on the platform: the work order then names the
    access identifier, read from the repository variable, and the records
    branch is pushed before the dispatch, because the job reads its work
    order there. With `check_project` the checks of github-and-ci.md, section
    8.3, are asked before a start.
    """
    adapter = adapter_of(repo_dir, name, adapter_name, clock=clock, gh=gh)
    more: dict[str, Any] = {}
    if adapter_name != TEST_ADAPTER:
        more = {"credential": lambda: github.variable(CREDENTIAL_VARIABLE),
                "publish_records": lambda: records.push_records(REMOTE, signing_key=key)}
    if check_project:
        more["project_check"] = lambda: project_setup.check_project(repo_dir, github, base, clock)
    if scan is not None:
        more["scan"] = scan
    return RunController(repo_dir, records, adapter, key, clock, **more)


def _merged_owner_change(context, branch: str, poll: float):
    """The merge of the owner change, asked again while a required check has not ended."""
    deadline = context.clock.now() + timedelta(minutes=30)
    while True:
        step = merge_owner_change(context.project, context.github, branch, context.name)
        waiting = step.reasons and all("has not run" in reason or "still running" in reason for reason in step.reasons)
        if step.merged or not waiting or context.clock.now() > deadline:
            return step
        seams.sleep(poll)


def _pushed_or_not(pushed: bool) -> str:
    """What a repeated command says about the remote: it is touched only for a record that was not pushed yet."""
    return ("; the records branch was ahead of origin and is pushed now" if pushed else
            "; nothing to push, the remote was not touched")


def _decide_command(context, blocker_id: str) -> dict[str, str]:
    return command(context.command(f'decide {blocker_id} retry --note "<why>"'))


def adapter_name(context, head: str) -> str:
    """The adapter the frame of the project names at this commit of the default branch (ADR-0007)."""
    frame = yaml.safe_load(subprocess.run([program("git"), "-C", str(context.project), "show", f"{head}:.factory/frame.yaml"],
                                          stdin=subprocess.DEVNULL, capture_output=True).stdout.decode("utf-8", errors="replace"))
    adapter_name = frame.get("agent") if isinstance(frame, dict) else None
    if not isinstance(adapter_name, str):
        raise Refused("frame_unreadable", "the frame of the project names no adapter (.factory/frame.yaml, agent)")
    return adapter_name
