"""What GitHub says about the open runs, for the open page (issue #149, W5; the real-time part of #141).

The server never calls GitHub (IR-025). One `GitHubWatch` per project asks the core instead, with `factory look` in a
process of its own, and keeps the last answer in memory: information for the page, never a record and never the basis of
a decision. What it says is part of what the event stream compares, so a change reaches every open page.

The pace. One look at a time and one per EVERY seconds for a project, however many pages are open. No look while no page
listens, while the session of the project is not open, or while no run is open. After a failure the pauses grow, and a rate limit
begins with a long one; the last answer stays, marked as stale with its age.

Only a server started with a session looks. IR-025 has the server without one make no call of GitHub whatever route is
asked, and `/v0/events` is such a route.
"""

from __future__ import annotations

import json
import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

from factory import session as session_module
from factory.application import platform_look, views
from factory.center import adapters, carry_on

EVERY = 25.0                                # seconds between two looks; with the interval of the stream a change is seen in about 30
PAUSES = (60, 120, 240, 480, 600)           # seconds after a failure; the last one repeats
LIMITED_FROM = 4                            # the failure a rate limit counts as, at least: GitHub lifts it within the hour
STALE = 3 * EVERY                           # an answer older than this says its age
TICK = 1.0                                  # seconds between two questions whether a look is due
LOOK_TIMEOUT = 60.0                         # seconds one look may take
NO_SESSION = "GitHub is not asked: this server does it only while the session of the project is open"
ASKED_SOON = "GitHub is asked while this page is open; the answer appears here"


NOT_ASKED = {"at": None, "stale": False, "age_seconds": None, "text": NO_SESSION, "agent_job": None, "pull_request": None, "checks": None}


class GitHubWatch:
    """The last look at GitHub for one project, and when the next one is due."""

    def __init__(self, project: Path, ask: Callable[..., dict[str, Any]], listeners: Callable[[], int], *,
                 read: Callable[..., dict[str, Any]] = adapters.run_command, clock: Callable[[], float] = time.monotonic,
                 now: Callable[[], datetime] = lambda: datetime.now(timezone.utc)) -> None:
        self.project, self._ask, self._listeners = project, ask, listeners
        self._read, self._clock, self._now = read, clock, now
        self._due = 0.0
        self._runs: dict[str, dict[str, Any]] = {}  # what the last answer said, by run
        self._at: datetime | None = None            # when GitHub answered last
        self._problem: str | None = None            # why the last look failed
        self._failures = 0
        self._idle_at: str | None = None            # the branches at which no run was open
        self._key: str | None = None                # the state of the key file at which the session was read
        self._valid_until: str | None = None

    def look(self) -> bool:
        """One look, if it is due and somebody would see it. True if the core was asked."""
        if not self._listeners() or self._clock() < self._due or not self.session_open():
            return False
        self._due = self._clock() + EVERY
        branches = views.snapshot(self.project)
        if branches == self._idle_at:
            return False
        answer = self._ask(self.project, "look")
        if answer["outcome"] not in ("done", "nothing_to_do"):
            self.failed(answer.get("error") or {})
            return True
        self._runs = {row["run"]: row for row in answer["data"]["runs"]}
        self._at, self._problem, self._failures = self._now(), None, 0
        self._idle_at = None if self._runs else branches
        return True

    def failed(self, error: dict[str, Any]) -> None:
        """The last answer stays, and the pause before the next look grows."""
        limited = error.get("code") == platform_look.LIMITED
        self._problem = "GitHub refuses more questions for now (rate limit)" if limited else "GitHub did not answer"
        self._failures = max(self._failures + 1, LIMITED_FROM if limited else 0)
        self._due = self._clock() + PAUSES[min(self._failures, len(PAUSES)) - 1]

    def session_open(self) -> bool:
        """Whether the session of the project is open; read again only when its key file changed."""
        key = session_module.key_state(self.project)
        if key != self._key:
            status = self._read(self.project, "session", "status")
            self._key, self._valid_until = key, (status["data"] or {}).get("valid_until") if (status["data"] or {}).get("open") else None
        return self._valid_until is not None and self._now().strftime("%Y-%m-%dT%H:%M:%SZ") < self._valid_until

    def _stale(self) -> bool:
        return self._at is not None and (self._problem is not None or (self._now() - self._at).total_seconds() > STALE)

    def of_run(self, run: str) -> dict[str, Any]:
        """What GitHub said of the run, how old that is, and why there is nothing or nothing newer."""
        row = self._runs.get(run)
        said = row or {"agent_job": None, "pull_request": None, "checks": None, "text": None}
        stale = self._stale()
        text = said["text"] if row and not stale else self._problem or (ASKED_SOON if self.session_open() else NO_SESSION)
        return {"at": self._at.strftime("%Y-%m-%dT%H:%M:%SZ") if row else None, "stale": stale if row else False,
                "age_seconds": int((self._now() - self._at).total_seconds()) if row else None, "text": text,
                "agent_job": said["agent_job"], "pull_request": said["pull_request"], "checks": said["checks"]}

    def state(self) -> str:
        """What a page shows of it, as one text: it changes when GitHub said something new or stopped answering."""
        return json.dumps([self._runs, self._problem, self._stale()])


class GitHubWatches:
    """The watches of one server, one per project with a session, each in a thread of its own."""

    def __init__(self, projects: list[Path], listeners: Callable[[], int]) -> None:
        self._stopping, self._core = threading.Event(), carry_on.Core(LOOK_TIMEOUT)
        self._watches = {project: GitHubWatch(project, self._core.ask, listeners) for project in projects}
        self._threads = [threading.Thread(target=self._follow, args=(watch,), name=f"github {watch.project.name}", daemon=True)
                         for watch in self._watches.values()]
        for thread in self._threads:
            thread.start()

    def _follow(self, watch: GitHubWatch) -> None:
        while not self._stopping.wait(TICK):
            try:
                watch.look()
            except Exception:                   # noqa: BLE001 - one failed look must not end the thread; the page says it failed
                watch.failed({})

    def of(self, project: Path) -> GitHubWatch | None:
        return self._watches.get(project)

    def state(self) -> str:
        return "".join(watch.state() for watch in list(self._watches.values()))

    def stop(self) -> None:
        """No look starts after this, and one that runs is ended."""
        self._stopping.set()
        self._core.end()
        for thread in self._threads:
            thread.join(carry_on.JOIN)
