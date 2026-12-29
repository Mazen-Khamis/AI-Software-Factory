"""The server carries on what a human would type next in the terminal (issue #139; W6, W11, W16, W18).

One `Watcher` per project whose session `factory serve --session` opened. Every few seconds it looks at the branches of
the clone; when they moved, it asks the core what goes on (`application.carry_on`, read only) and starts exactly that, in
a process of the core with the words of the command line, as a click does: a plan through the service of plans, a run or a
draft as a job of the server. So a click and the watcher never work on the same run twice, and the page sees the job. At
most every PULL seconds the core brings the local default branch to the one of GitHub (`factory pull`); the server calls
neither Git nor GitHub for it.

The watcher holds no key, signs nothing and decides nothing: the core checks every step again. It works only while the
session is open. What was refused is not tried again until the records, the default branch or what keeps it back
changed; what can pass by itself is tried again after growing pauses, TRIES times at most.
"""

from __future__ import annotations

import json
import subprocess
import threading
import time
from collections import deque
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

from factory import session as session_module, shell
from factory.application import alone, carry_on, default_branch, drafts, views
from factory.center import adapters, jobs, plans_service, resources, routes

TICK = 5.0                                  # seconds between two looks at the branches of the clone
PULL = 30.0                                 # seconds between two looks at GitHub, at least
PAUSES = (30, 60, 120, 240, 480, 600)       # seconds before the next try of what can pass by itself; the last one repeats
TRIES = 12                                  # then it waits for a change, or for a click
JOIN = 10.0                                 # seconds the stop waits for the thread of a watcher
MAY_PASS = (alone.AT_WORK, *default_branch.PASSES, *jobs.NOT_RUN)       # refusals that end by themselves
WORDS = {carry_on.RUN: ("resumeRun", ("resume",), ()), carry_on.DRAFT: ("continueDraft", ("intent",), ("--collect",))}


class Core:
    """Asks the core in processes of its own, and ends them when the server stops."""

    def __init__(self, timeout: float = routes.ACTION_TIMEOUT) -> None:
        self._timeout = timeout                 # seconds one answer may take
        self._processes: set[subprocess.Popen] = set()
        self._lock, self._ended = threading.Lock(), False

    def ask(self, project: Path, *words: str) -> dict[str, Any]:
        """The JSON answer of the core to the words, as for a click of the page (`adapters.run_core`)."""
        with self._lock:
            if self._ended:
                return _no_answer("the server stops")
            process = subprocess.Popen(plans_service.core_words(project, *words), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                       stderr=subprocess.DEVNULL, env=adapters.core_environment(), **plans_service.OWN_GROUP)
            self._processes.add(process)
        try:
            said, _ = process.communicate(timeout=self._timeout)
            return shell.received(json.loads(said))
        except subprocess.TimeoutExpired:
            process.terminate()
            process.communicate()
            return _no_answer(f"no answer within {self._timeout:.0f} seconds")
        except ValueError:
            return _no_answer(f"exit code {process.returncode} and no answer")
        finally:
            with self._lock:
                self._processes.discard(process)

    def end(self) -> None:
        """No process starts after this; those that run are ended. The records keep what they wrote, and the next start of
        the server, or the terminal, goes on from there."""
        with self._lock:
            self._ended = True
            for process in self._processes:
                process.terminate()


@dataclass
class Tried:
    """The last try of one step: for which state, and when it may be tried again (None: not before something changed)."""
    state: str
    tries: int = 0
    again: float | None = None


class Watcher:
    """Carries on the work of one project while its session is open."""

    def __init__(self, project: Path, plans: plans_service.PlanService, running: jobs.Jobs, announce: Callable[[str], None],
                 ask: Callable[..., dict[str, Any]], *, read: Callable[..., dict[str, Any]] = adapters.run_command,
                 clock: Callable[[], float] = time.monotonic, now: Callable[[], datetime] = lambda: datetime.now(timezone.utc)) -> None:
        self.project, self.plans, self.jobs, self.announce = project, plans, running, announce
        self._ask, self._read, self._clock, self._now = ask, read, clock, now
        self._seen: str | None = None               # the branches at the last look
        self._valid_until: str | None = None        # the end of the session, as the core said it
        self._pull_at, self._pull_failures, self._kept_back = 0.0, 0, None      # `_kept_back`: why main is not the one of GitHub
        self._tried: dict[str, Tried] = {}
        self._working: dict[str, Callable[[], dict | None]] = {}      # by subject, how to ask for its answer
        self._said: deque[str] = deque(maxlen=50)

    def look(self) -> None:
        """One look: takes the answers that came, and starts what goes on."""
        answered = self._take_answers()
        branches = self._branches()
        if branches == self._seen and self._session_over():
            return
        pulled = self._follow_default_branch()
        branches = self._branches()
        if branches == self._seen and not (answered or pulled or self._due()):
            return
        found = self._read(self.project, "carry-on")
        self._seen = branches
        if found["outcome"] not in resources.ANSWERED:
            self._say(f"nothing goes on by itself: {found['error']['text']}")
            return
        self._valid_until = found["data"]["valid_until"]
        if self._kept_back == default_branch.UNREACHABLE:
            return                                  # nothing is asked of a GitHub that does not answer
        for step in found["data"]["steps"]:
            self._begin(step)

    def _branches(self) -> str:
        return views.snapshot(self.project) + drafts.state(self.project) + session_module.key_state(self.project)

    def _session_over(self) -> bool:
        """Whether the session of the last look has ended, or there was none: then the server only reads."""
        return self._valid_until is None or self._now().strftime("%Y-%m-%dT%H:%M:%SZ") >= self._valid_until

    def _follow_default_branch(self) -> bool:
        """`factory pull` when it is due and no plan runs, which follows the branch itself. True if what keeps main back changed."""
        if self._clock() < self._pull_at or self._session_over() or self.plans.running(self.project):
            return False
        answer = self._ask(self.project, "pull")
        before, self._kept_back = self._kept_back, (answer.get("error") or {}).get("code")
        self._pull_failures = self._pull_failures + 1 if self._kept_back else 0
        self._pull_at = self._clock() + max(PULL, PAUSES[min(self._pull_failures, len(PAUSES)) - 1] if self._pull_failures else 0)
        if self._kept_back != before:
            self._say(answer["error"]["text"] if self._kept_back else "main follows GitHub again")
        return self._kept_back != before

    def _due(self) -> bool:
        return any(tried.again is not None and self._clock() >= tried.again for tried in self._tried.values())

    def _begin(self, step: dict[str, Any]) -> None:
        """Starts the step, unless it runs, was tried for this state, or is a plan nobody started yet."""
        kind, subject, state = step["kind"], step["subject"], f"{step['state']} {self._kept_back}"
        if subject in self._working or (kind == carry_on.PLAN and not (step["ran"] or self.plans.answer(subject))):
            return
        tried = self._tried.get(subject)
        if tried is not None and tried.state == state and (tried.again is None or self._clock() < tried.again):
            return
        if tried is None or tried.state != state:
            self._tried[subject] = Tried(state)
        try:
            self._working[subject] = self._start_plan(subject) if kind == carry_on.PLAN else self._start_job(kind, subject)
        except (plans_service.PlanRefused, jobs.Busy):
            self._try_later(subject)                # a click was first, or another plan of the project runs
            return
        self.announce(f"goes on: {kind} {subject}")

    def _start_plan(self, plan: str) -> Callable[[], dict | None]:
        self.plans.start(self.project, plan)
        return lambda: self.plans.answer(plan)

    def _start_job(self, kind: str, subject: str) -> Callable[[], dict | None]:
        operation, before, after = WORDS[kind]
        work = lambda: routes.in_envelope(self._ask(self.project, *before, subject, *after))       # noqa: E731
        job = self.jobs.start(operation, jobs.subject_of(self.project, run=subject if kind == carry_on.RUN else None, task=subject), work)
        return lambda: job.answer

    def _take_answers(self) -> bool:
        """Takes the answers of the steps that ended, also of a plan a click started. True if there was one."""
        clicked = self.plans.running(self.project)
        if clicked and clicked not in self._working:
            self._tried[clicked] = Tried("")
            self._working[clicked] = lambda: self.plans.answer(clicked)
        ended = {subject: answer for subject, ask in self._working.items() if (answer := ask()) is not None}
        for subject, answer in ended.items():
            del self._working[subject]
            data, error = answer.get("data") or {}, answer.get("error") or {}
            if "state" in data:                     # what a plan saw last; the owner may have approved since
                self._tried[subject].state = f"{data['state']} {self._kept_back}"
            if answer["outcome"] == "platform" or error.get("code") in MAY_PASS:
                self._try_later(subject)
            else:
                self._tried[subject] = Tried(self._tried[subject].state)
            why = error.get("text") or (data.get("end") or {}).get("text")
            if why:
                self._say(f"{subject}: {why}")
        return bool(ended)

    def _try_later(self, subject: str) -> None:
        tried = self._tried[subject]
        tried.again = self._clock() + PAUSES[min(tried.tries, len(PAUSES) - 1)] if tried.tries < TRIES else None
        tried.tries += 1

    def _say(self, text: str) -> None:
        """Says it in the terminal of the server; the same words once."""
        if text not in self._said:
            self._said.append(text)
            self.announce(text)


class Watchers:
    """The watchers of one server, each in a thread of its own."""

    def __init__(self, projects: list[Path], plans: plans_service.PlanService, running: jobs.Jobs, announce: Callable[[str], None]) -> None:
        self._stopping, self._core = threading.Event(), Core()
        self._threads = [threading.Thread(target=self._watch, args=(Watcher(project, plans, running, _named(project, announce), self._core.ask),),
                                          name=f"carry-on {project.name}", daemon=True) for project in projects]
        for thread in self._threads:
            thread.start()

    def _watch(self, watcher: Watcher) -> None:
        while not self._stopping.is_set():
            try:
                watcher.look()
            except Exception as exc:                # noqa: BLE001 - one failed look must not end the watcher; it is said, once
                watcher._say(f"a look failed and is repeated: {type(exc).__name__}: {exc}")
            self._stopping.wait(TICK)

    def stop(self) -> None:
        """Nothing starts after this. Called before the sessions and the plans of the server end."""
        self._stopping.set()
        self._core.end()
        for thread in self._threads:
            thread.join(JOIN)


def _named(project: Path, announce: Callable[[str], None]) -> Callable[[str], None]:
    return lambda text: announce(f"{project.name}: {text}")


def _no_answer(text: str) -> dict[str, Any]:
    return {"outcome": "environment", "data": {}, "next": None, "error": {"code": "core_not_answered", "text": f"the core gave no answer: {text}"}}
