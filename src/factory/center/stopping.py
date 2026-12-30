"""What `factory serve` does with the work that runs when its human presses Ctrl+C (issue #175, FR-191, ADR-0022).

The first Ctrl+C names everything that runs and what the stop does to it, before anything is ended. A click that acts for
the owner (an approval, a decision, a merge) gets FINISH_WAIT seconds to end by itself, because its session is still open
until then; a second Ctrl+C ends it at once, and it is said what was left. What only follows a job on GitHub ends at once:
the next start with a session goes on with it. The plans pause as FR-191 says (`plans_service`).

The processes of the clicks run apart from the terminal: on Windows, Ctrl+C reaches every process of its console otherwise,
and Ctrl+Break also those of another process group; both would end an approval before the server could say a word. So a
click also survives the closed window, and ends by itself.
"""

from __future__ import annotations

import itertools
import json
import signal
import subprocess
import sys
import threading
import time
from dataclasses import dataclass
from typing import Any, Callable, Iterable

FINISH_WAIT = 300.0                         # seconds a click of the owner may take after the first Ctrl+C: it waits for checks on GitHub
END_WAIT = 5.0                              # seconds for the end of a process that was told to end
APART = ({"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.CREATE_NO_WINDOW} if sys.platform == "win32"
         else {"start_new_session": True})
FOLLOWS = ("intent", "resume", "verify", "gm", "ops")    # they follow a job on GitHub and write its result, or answer a question; nothing is lost


class Closed(Exception):
    """The server stops; no click starts anything any more."""


def name_of(words: list[str]) -> str:
    """The operation as its command is typed, without the options: `factory approve plan PLN-…`."""
    return "factory " + " ".join(itertools.takewhile(lambda word: not word.startswith("-"), words[3:]))


@dataclass
class Click:
    """One operation the page asked for, while the core works on it."""
    name: str
    process: subprocess.Popen
    said: str = ""
    over: bool = False

    @property
    def follows(self) -> bool:
        return self.name.split()[1] in FOLLOWS

    def end(self) -> str:
        """How it ended. Nobody else says it: the page got no answer after the stop."""
        if self.process.returncode == 0:
            return "finished"
        try:
            why = json.loads(self.said)["error"]["text"]
        except (ValueError, KeyError, TypeError):
            return "ended unfinished; what it wrote on GitHub and in the records stays. Look at factory inbox, then give it again"
        return f"ended: {why}"


class Clicks:
    """The processes of the core that work on a click."""

    def __init__(self) -> None:
        self._running: list[Click] = []
        self._lock, self._closed = threading.Lock(), False

    def run(self, words: list[str], *, timeout: float, **options: Any) -> subprocess.CompletedProcess:
        """`subprocess.run` with the output as text, for a process the stop of the server can name and end. Raises Closed."""
        with self._lock:
            if self._closed:
                raise Closed
            process = subprocess.Popen(words, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, encoding="utf-8",
                                       **options, **APART)
            click = Click(name_of(words), process)
            self._running.append(click)
        try:
            click.said, _ = process.communicate(timeout=timeout)
            return subprocess.CompletedProcess(words, process.returncode, click.said)
        except subprocess.TimeoutExpired:
            process.kill()
            process.communicate()
            raise
        finally:
            click.over = True
            with self._lock:
                self._running.remove(click)

    def open(self) -> None:
        """A server starts."""
        self._closed = False

    def close(self) -> list[Click]:
        """Nothing starts after this. Returns what runs."""
        with self._lock:
            self._closed = True
            return list(self._running)


CLICKS = Clicks()                           # of the one server of this process


class Interrupts:
    """Ctrl+C, Ctrl+Break (Windows) and SIGTERM while the server runs: the first ends serving, a later one only asks the stop
    to hurry. It never breaks the stop off, which closes the sessions and pauses the plans."""

    def __init__(self) -> None:
        self._count, self._earlier = 0, {}

    def __enter__(self) -> Interrupts:
        if threading.current_thread() is threading.main_thread():      # else a server of a test, in a thread of its own
            for name in ("SIGINT", "SIGTERM", "SIGBREAK"):
                if hasattr(signal, name):
                    number = getattr(signal, name)
                    self._earlier[number] = signal.signal(number, self._received)
        return self

    def __exit__(self, *_: object) -> None:
        for number, handler in self._earlier.items():
            signal.signal(number, handler)

    def _received(self, number: int, frame: object) -> None:
        self._count += 1
        if self._count == 1:
            raise KeyboardInterrupt

    def hurry(self) -> bool:
        return self._count > 1


def say_what_runs(clicks: list[Click], followed: Iterable[str], plans: Iterable[str], announce: Callable[[str], None]) -> None:
    """Before anything is ended: each thing that runs, and what the stop does to it."""
    for click in clicks:
        if not click.follows:
            announce(f"the server stops, but {click.name} still runs: it gets up to {FINISH_WAIT / 60:.0f} minutes to end by itself; "
                     "Ctrl+C again ends it at once")
    for name in sorted({*(click.name for click in clicks if click.follows), *followed}):
        announce(f"{name} ends now; a job it started on GitHub runs on, and factory serve --session goes on with it at the next start")
    for plan in plans:
        announce(f"the plan {plan} pauses, so that it can be resumed")


def finish(clicks: list[Click], hurry: Callable[[], bool], announce: Callable[[str], None],
           sleep: Callable[[float], None] = time.sleep, clock: Callable[[], float] = time.monotonic) -> None:
    """Ends what follows a job, waits for the rest, and says how each ended. The wait is made of short sleeps: a wait for a
    lock does not see Ctrl+C on Windows."""
    def wait(some: list[Click], until: float, stop: Callable[[], bool] = lambda: False) -> None:
        while not all(click.over for click in some) and clock() < until and not stop():
            sleep(0.1)

    for click in clicks:
        if click.follows and not click.over:
            click.process.terminate()
    waited_for = [click for click in clicks if not click.follows]
    wait(waited_for, clock() + FINISH_WAIT, hurry)
    for click in waited_for:
        if not click.over:
            click.process.terminate()
    wait(clicks, clock() + END_WAIT)
    for click in waited_for:
        announce(f"{click.name}: {click.end()}")
