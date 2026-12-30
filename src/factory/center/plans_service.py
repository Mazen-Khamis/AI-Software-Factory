"""The plans the local server runs in the background (FR-191, SR-055; RC-018, ADR-0018, ADR-0022).

The server owns one service. It starts `factory plan run` of a plan, and `factory plan resume`, as a process of the core
of its own: fixed words of the command line, no shell. At most one plan runs per project. The plan goes on while
no page is open, because nothing of it waits for a page; its answer is kept in the state folder of the project.

When the server stops, the service first asks the core to end each session `factory serve --session` opened
(`factory session close`: the end record, then the key deleted; ADR-0022, e, SR-056). Then it asks the core to pause
every running plan (`factory plan pause`), with the standard input of the server: the core writes the pause only at the
word of a person at the terminal (ADR-0019, point 3), so a server stopped with Ctrl+C in the owner's terminal leaves a
recorded pause, and `factory plan resume` with `plan run` go on from it. Then the service waits a bounded time for each plan to see the pause and end, and ends it only then.

The process of the core gets the environment of the server without the path of the human key and without the key of
the assistant (SR-055). What `plan run` needs stays: the path of the recording key, with which it signs work orders,
runs, evidence, blockers, role runs and reviews; the variables the configuration names as credentials of the roles;
and the way to `gh`. The server itself holds no key and reads no key file.

What the service remembers is a process, never the state of a plan: the state comes from the records and the default
branch (`factory.application.plan_state`; FR-164, issue #148), so it is the same after a restart of the server and for a
plan another process runs.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

from factory import local_cache, shell
from factory.application.recording import records_of
from factory.center import resources

POLL = 10.0                         # seconds between two looks of a running plan: it sees a pause within this time
STOP_WAIT = 60.0                    # seconds the stop waits for the pause, and then for each plan to end by itself
NOT_PASSED = ("FACTORY_HUMAN_KEY", "FACTORY_ASSISTANT_API_KEY")     # SR-055: the human key, and a key plan run never uses
PAUSE_REASON = "factory serve was stopped; the plan pauses so that it can be resumed (FR-191)"
# A process of its own: Ctrl+C in the terminal of the server reaches the server only, which pauses the plan first.
OWN_GROUP = ({"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP} if sys.platform == "win32" else {"start_new_session": True})


# The projects whose session `factory serve --session` opened in this process before the server started (ADR-0022, a);
# their sessions end when the server stops. Set by the command line, which starts the server; empty for `factory serve`.
_SESSIONS: list[Path] = []


def end_sessions_at_stop(projects: list[Path]) -> None:
    """Names the projects whose sessions the stop of the server ends (SR-056)."""
    _SESSIONS[:] = projects


NO_ANSWER = {"outcome": "environment", "data": {}, "error": {"code": "core_not_answered", "text": "the plan ended without an answer"}}


class PlanRefused(Exception):
    """A plan the service does not start: another plan of the project runs, or the server stops."""


def child_environment(environment: dict[str, str]) -> dict[str, str]:
    """The environment of a process of the core: the server's, without what SR-055 keeps from it."""
    return {name: value for name, value in environment.items() if name not in NOT_PASSED}


def core_words(project: Path | None, *words: str) -> list[str]:
    """The command line of the core for one operation, of a project or of the workspace, as a list: no shell reads it."""
    named = ["--project", str(project)] if project else []
    return [sys.executable, "-m", "factory.cli", *words, *named, "--json", "--plain"]


def spawn(words: list[str], answer: Path | None, terminal: bool) -> subprocess.Popen:
    """Starts a process of the core. Its answer goes to the file `answer`; with `terminal` it reads the server's standard input."""
    output = answer.open("wb") if answer else subprocess.DEVNULL
    try:
        return subprocess.Popen(words, stdin=None if terminal else subprocess.DEVNULL, stdout=output,
                                env=child_environment(dict(os.environ)), **OWN_GROUP)
    finally:
        if answer:
            output.close()                          # the process holds its own handle


@dataclass
class Running:
    """One plan the service started, and what it knew when it started it."""

    project: Path
    plan: str
    process: Any
    answer: Path
    started: str
    records_before: frozenset[str] = field(default_factory=frozenset)
    ended: str | None = None


class PlanService:
    """Starts, follows and, at the stop of the server, pauses the plans of the local server."""

    def __init__(self, start_process: Callable[[list[str], Path | None, bool], Any] = spawn,
                 read_records: Callable[[Path], list] = lambda project: records_of(project, remember_checks=True).read_records(),
                 sessions: Callable[[], list[Path]] = lambda: list(_SESSIONS)) -> None:
        self._start, self._records, self.sessions = start_process, read_records, sessions
        self._plans: dict[str, Running] = {}
        self._lock, self._closed = threading.Lock(), False

    def start(self, project: Path, plan: str) -> dict[str, Any]:
        """Starts `plan run` of the plan. Raises PlanRefused while another plan of the project runs."""
        with self._lock:
            busy = [p.plan for p in self._plans.values() if p.project == project and p.process.poll() is None]
            if self._closed:
                raise PlanRefused("the server stops; no plan starts any more")
            if busy:
                raise PlanRefused(f"the plan {busy[0]} of this project runs; one plan runs at a time per project")
            answer = local_cache.state_folder(project) / "plans" / f"{plan}.json"
            answer.parent.mkdir(parents=True, exist_ok=True)
            before = frozenset(record.id for record in self._records(project))
            process = self._start(core_words(project, "plan", "run", plan, "--poll", str(POLL)), answer, False)
            self._plans[plan] = Running(project, plan, process, answer, resources.now(), before)
        return live(plan, None, self.process(plan), str(project))

    def resume(self, project: Path, plan: str) -> dict[str, Any]:
        """`plan resume`, which the core writes at the word of a person at the terminal only, then `plan run`."""
        resumed = self._ask_core(project, "plan", "resume", plan)
        if resumed.get("outcome") not in resources.ANSWERED:
            return resumed
        return self.start(project, plan)

    def process(self, plan: str) -> dict[str, Any] | None:
        """The process of `plan run` this server started last for the plan; None if it started none."""
        running = self._plans.get(plan)
        if running is None:
            return None
        if running.process.poll() is not None and running.ended is None:
            running.ended = resources.now()
        answer = _answer_of(running.answer) if running.ended else None
        if running.ended and answer is None:
            answer = NO_ANSWER
        return {"running": running.ended is None, "started": running.started, "ended": running.ended,
                "stopped_by": answer["data"].get("stopped_by") if answer else None,
                "last_record": _last_new(self._records(running.project), running.records_before), "error": answer["error"] if answer else None}

    def running(self, project: Path) -> str | None:
        """The plan of the project that runs in a process of this server."""
        return next((p.plan for p in list(self._plans.values()) if p.project == project and p.process.poll() is None), None)

    def all_running(self) -> list[str]:
        """Every plan that runs in a process of this server."""
        return [p.plan for p in list(self._plans.values()) if p.process.poll() is None]

    def answer(self, plan: str) -> dict[str, Any] | None:
        """What `plan run` answered when the plan this server started last ended; None while it runs, or if it never started it."""
        running = self._plans.get(plan)
        if running is None or running.process.poll() is None:
            return None
        return _answer_of(running.answer) or NO_ANSWER

    def stop(self, wait: float = STOP_WAIT, sleep: Callable[[float], None] = time.sleep) -> list[dict[str, Any]]:
        """At the stop of the server: the core ends each session of the server, then pauses each running plan; each plan is
        given `wait` seconds to end, then ended. No plan starts after it. Returns the answers of the pauses."""
        with self._lock:
            self._closed = True                     # nothing starts beside the stop, neither a click nor the watcher
        for project in self.sessions():
            self._ask_core(project, "session", "close", terminal=True)
        running = [p for p in self._plans.values() if p.process.poll() is None]
        paused = [self._ask_core(p.project, "plan", "pause", p.plan, "--reason", PAUSE_REASON, terminal=True) for p in running]
        deadline = time.monotonic() + wait
        while any(p.process.poll() is None for p in running) and time.monotonic() < deadline:
            sleep(0.2)
        for plan in running:
            if plan.process.poll() is None:
                plan.process.terminate()
        return paused

    def _ask_core(self, project: Path, *words: str, terminal: bool = False) -> dict[str, Any]:
        answer = local_cache.state_folder(project) / "plans" / f"{'-'.join(words[1:3])}.json"
        answer.parent.mkdir(parents=True, exist_ok=True)
        process = self._start(core_words(project, *words), answer, terminal)
        try:
            process.wait(timeout=STOP_WAIT)
        except subprocess.TimeoutExpired:
            process.terminate()
        return _answer_of(answer) or {"outcome": "environment", "data": {}, "next": None,
                                      "error": {"code": "core_not_answered", "text": f"factory {' '.join(words[:2])} gave no answer"}}


def live(plan: str, row: dict[str, Any] | None, process: dict[str, Any] | None, folder: str | None) -> dict[str, Any]:
    """The data of `plan-live`: the state and the last activity from the row of `plan list`, None where it was not read, and
    beside them the process of this server."""
    return {"plan": plan, "folder": folder, "state": row and row["state"], "last_activity": row and row["last_activity"],
            "last_stop": row and row["last_stop"], "process": process}


def _answer_of(path: Path) -> dict[str, Any] | None:
    """The JSON answer the core wrote, or None while there is none."""
    try:
        return shell.received(json.loads(path.read_text(encoding="utf-8")))
    except (OSError, ValueError):
        return None


def _last_new(records: list, before: frozenset[str]) -> dict[str, str] | None:
    """The newest record of the branch that was not there when the plan was started."""
    new = [record for record in records if record.id not in before]
    return {"id": new[-1].id, "kind": new[-1].kind} if new else None
