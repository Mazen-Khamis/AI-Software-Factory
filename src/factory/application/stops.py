"""Why a plan, or the run of a single task, stopped (issue #151): no end is silent. ADR-0024, proposed.

Every stop of `plan run`, and every refusal or error of `run`, `resume` and `verify` that wrote no blocker, is kept twice:

- as a note in the state folder of this machine, always, also without a key and before anything could be checked;
- as a record `stop` on the records branch, signed with the recording key, once for the same reason in the same state of the
  project, so that the watcher of the server, which tries again, fills nothing. An older gate refuses every merge of a branch
  that holds a kind it does not know (ADR-0006, point 3). So the record is written only where the gate of the project, here
  and on origin, and the rule of this core know the kind; until then the note is all there is.

A process that was killed says nothing. What it began stays noted, and its lock (`application.alone`) is free: whoever reads
says so, and the next process that takes the lock writes it down.

A stop is no approval and no decision. No rule reads it: not the gate, not the look at a plan, not the start of a run.
"""

from __future__ import annotations

import json
import re
import subprocess
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Callable

from factory import local_cache, merge_rule, plan as plan_module
from factory.application import plan_run as looks, views
from factory.application.alone import alone, AT_WORK, is_free
from factory.application.answer import completed, failed
from factory.application.context import _time, Context
from factory.application.default_branch import MAIN, THERE
from factory.application.recording import _write, REMOTE
from factory.application.scrub import folders, scrub, scrubbed, without_paths
from factory.records import new_record_id

KIND = "stop"
DIED, INTERRUPTED = "ended_without_answer", "interrupted"      # beside the codes of `plan_run.End` and of the errors
GATE = ".factory/gate/approval_gate.py"
KNOWS_THE_KIND = f'("{KIND}", re.compile('.encode()            # the line of the rule for a merge that names the path of the kind
BEGUN = "begun"                                                # the note of what the process that holds the lock works on


class Following:
    """One command that follows a plan or a task. `about` gives the plan or the task, `again` is the command without its first word."""

    def __init__(self, context: Context, about: Callable[[], str], again: str) -> None:
        self.context, self.about, self.again, self.key = context, about, again, None
        self.said = self.failed = False

    @contextmanager
    def alone(self):
        """The lock of the project, with what is begun noted while it is held. A stop is written before the lock is given back."""
        with alone(self.context):
            self._take_over()
            local_cache.store(self.context.project, BEGUN, {"subject": self.about(), "at": _now(self.context), "again": self.again})
            try:
                yield
            except BaseException as exc:
                self.raised(exc)
                raise
            finally:
                local_cache.store(self.context.project, BEGUN, {})

    def _take_over(self) -> None:
        """What the process before began and did not end: it was killed."""
        begun = local_cache.load(self.context.project, BEGUN)
        if begun:
            self._put(begun["subject"], _died(self.context, begun))

    def ended(self, end: looks.End) -> None:
        """The end of `plan run`. A later word about the same end (the push failed) changes the note only."""
        self._put(self.about(), _stop(self.context, end.code, end.text, end.next), record=not self.said)
        self.said = True
        local_cache.store(self.context.project, BEGUN, {})

    def raised(self, exc: BaseException) -> None:
        """An error or a refusal, once. One that wrote a blocker is on record by it."""
        if self.failed:
            return
        self.said = self.failed = True
        try:
            subject = self.about()
        except Exception:                                      # noqa: BLE001 - it names no plan and no run: nothing stopped
            return
        if not isinstance(exc, Exception):
            again = {"command": self.context.command(self.again)}
            self._put(subject, _stop(self.context, INTERRUPTED, "interrupted; no record is half written", again), push=False)
            return
        result = completed(failed(exc), self.again.rsplit(" ", 1)[0])
        if not result.data.get("blocker"):
            self._put(subject, _stop(self.context, result.error["code"], result.error["text"], result.next), push=True)

    def _put(self, subject: str, stop: dict[str, Any], *, record: bool = True, push: bool = False) -> None:
        """Notes the stop and writes its record. What cannot be recorded stays a note and is said: it hides no other error."""
        _note(self.context, subject, stop)
        if not record or self.key is None or stop["code"] == AT_WORK:      # the plan or run goes on in the other process
            return
        try:
            if gate_takes_stops(self.context):
                stop["record"] = _record(self.context, subject, stop, self.key)
                _note(self.context, subject, stop)
                if push:
                    self.context.records.push_records(REMOTE, signing_key=self.key)
        except Exception as exc:                               # noqa: BLE001 - see above; the next push takes a record along
            self.context.report.note(f"the reason of the stop is kept on this machine only for now: {scrub(str(exc))}")


@contextmanager
def recorded(context: Context, about: str | Callable[[], str], again: str):
    """Around a command that follows a plan or a task: whatever ends it is noted, also before it holds a key or the lock."""
    following = Following(context, about if callable(about) else lambda: about, again)
    try:
        yield following
    except BaseException as exc:
        following.raised(exc)
        raise
    if not following.said:                                     # a task went to its evidence or its blocker: that is on record
        _note(context, following.about(), {})


def last(context: Context, subject: str, records: list) -> dict[str, Any] | None:
    """Why the plan or the task stopped last: `code`, `text`, `next`, `at` and `record`, its identifier or None. None if
    nothing is known, or if a task went on since. Reads only."""
    begun = local_cache.load(context.project, BEGUN)
    if begun.get("subject") == subject and is_free(context):
        return {**_died(context, begun), "at": begun["at"]}
    known = [stop for stop in (_recorded(records, subject), local_cache.load(context.project, _name(subject))) if stop]
    stop = max(known, key=lambda one: one["at"], default=None)     # the note, unless another machine wrote later
    if stop is None or _went_on(records, subject, stop["at"]):
        return None
    return {"code": stop["code"], "text": stop["text"], "next": stop["next"], "at": stop["at"], "record": stop["record"]}


def gate_takes_stops(context: Context) -> bool:
    """Whether every check of the records branch of this project knows the kind: the rule of this core and the shipped gate,
    on the local default branch and on the one of origin, which GitHub runs."""
    if KIND not in merge_rule.ROLES_OF_KIND:
        return False
    heads = [f"refs/heads/{MAIN}", *([THERE] if _git(context, "rev-parse", "--verify", "--quiet", THERE) else [])]
    return all(KNOWS_THE_KIND in _git(context, "show", f"{head}:{GATE}") for head in heads)


def _record(context: Context, subject: str, stop: dict[str, Any], key: str) -> str:
    """The identifier of the record of this stop: a new one, or the last one if it says the same in the same state."""
    records, here = context.read(), folders(context.project, Path(context.project).resolve(), Path.home())
    option = context.config.project_option
    told = {name: without_paths(stop[name].replace(f' --project "{option}"', "").replace(f' -C "{option}"', ""), here)[:most].strip()
            for name, most in (("text", 2000), ("next", 500)) if stop[name]}
    told = {"code": stop["code"], **told, "state": _state(context, subject, records)}
    before = next((r for r in reversed(records) if r.kind == KIND and subject in (r.data.get("plan"), r.data.get("task"))), None)
    if before is not None and _same(before.data, told):
        return before.id
    record = {"schema": f"factory/{KIND}/1", "id": new_record_id("STP", [r.id for r in records], context.clock.now()),
              "created": stop["at"], "by": "factory", "plan" if subject.startswith("PLN") else "task": subject, **told}
    _write(context.records, record, f"stops/{record['id']}.yaml", key)
    return record["id"]


def _same(before: dict[str, Any], told: dict[str, Any]) -> bool:
    """The same reason in the same state; numbers in the text, such as seconds waited, make no new reason."""
    return all(before[name] == told[name] for name in ("code", "state")) and \
        re.sub(r"\d+", "#", before["text"]) == re.sub(r"\d+", "#", told["text"])


def _state(context: Context, subject: str, records: list) -> str:
    """What the next step of the plan or the task depends on, as one word. No stop is part of it."""
    head = context.head
    if subject.startswith("PLN"):
        try:
            word = looks.look(context.project, records, head, plan_module.read_plan(context.project, head, subject)).state(head)
        except Exception:                                      # noqa: BLE001 - the plan cannot be read: that is the stop
            word = local_cache.digest(head)
    else:
        view = next((view for view in reversed(views.run_views(records)) if view.task == subject), None)
        word = local_cache.digest(json.dumps([head, view and [view.run, views.phase_of(view)]]))
    return f"sha256:{word}"


def _recorded(records: list, subject: str) -> dict[str, Any] | None:
    record = next((r for r in reversed(records) if r.kind == KIND and subject in (r.data.get("plan"), r.data.get("task"))), None)
    return None if record is None else {"code": record.data["code"], "text": record.data["text"], "next": record.data.get("next"),
                                        "at": record.data["created"], "record": record.id}


def _went_on(records: list, subject: str, at: str) -> bool:
    """Whether a run of the task began, ended or was verified after this time. A plan is always followed by `plan run`, which
    says its end again."""
    orders = {r.id for r in records if r.kind == "workorder" and r.data["task"] == subject}
    return any(r.data["created"] > at and (r.id in orders or r.data.get("work_order") in orders) for r in records)


def _died(context: Context, begun: dict[str, Any]) -> dict[str, Any]:
    text = f"the process that followed it since {begun['at']} ended without an answer: it was stopped, or its window or the machine was closed"
    return _stop(context, DIED, text, {"command": context.command(begun["again"])})


def _stop(context: Context, code: str, text: str, next_step: dict[str, str] | None) -> dict[str, Any]:
    step = next_step or {}
    return scrubbed({"code": code, "text": text, "next": step.get("command") or step.get("action"), "at": _now(context), "record": None})


def _name(subject: str) -> str:
    return f"stop-{subject}"


def _note(context: Context, subject: str, stop: dict[str, Any]) -> None:
    local_cache.store(context.project, _name(subject), stop)


def _now(context: Context) -> str:
    return _time(context.clock.now())


def _git(context: Context, *words: str) -> bytes:
    """What Git says, or nothing if it fails."""
    done = subprocess.run(["git", "-C", str(context.project), *words], stdin=subprocess.DEVNULL, capture_output=True)
    return done.stdout if done.returncode == 0 else b""
