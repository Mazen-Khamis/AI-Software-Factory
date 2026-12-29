"""What `factory` writes, and where (command-line.md, section 5, "Output").

Three forms of the same content:

    terminal    tables with a frame, colour for outcomes, a line that changes in place while waiting
    plain       the same content without colour, frames or spinner: when the output is not a
                terminal, when NO_COLOR is set, or with --plain
    JSON        with --json standard output holds exactly one JSON object, written at the end by
                `main`; everything a person reads on the way goes to standard error

Nothing secret is printed (principle 4). No command is given the content of a
key, a token or the text of a model; `scrub` is a second line behind that, for
text that comes from GitHub or from a record: it replaces what has the form of
a token or of a private key.
"""

from __future__ import annotations

import os
import re
import sys
import time
from contextlib import contextmanager
from itertools import zip_longest
from typing import Iterable

from factory import shell
from factory.application.scrub import REPLACED, scrub, scrubbed  # noqa: F401  what is printed is scrubbed as well
from factory.secret_forms import SECRETS  # noqa: F401  `output.SECRETS`, which tests read

GREEN, YELLOW, RED = "green", "yellow", "red"
COLOURS = {
    GREEN: ("completed", "passed", "success", "merged", "ok", "verified", "approved", "implemented", "retry", "current",
            "ready to merge", "approved, ready to merge", "done"),
    YELLOW: ("open", "waiting", "pending", "running", "collecting", "verifying", "in_progress", "queued", "stale",
             "not approved", "ready for review", "verification", "agent: open", "needs a decision", "nothing to do",
             "attention"),
    RED: ("failed", "failure", "refused", "rejected", "interrupted", "cancelled", "timed_out", "MISSING", "FAILED",
          "abandon", "not executable", "blocked"),
}
_COLOUR_OF = {word: colour for colour, words in COLOURS.items() for word in words}
_TIME = re.compile(r"\b(\d{4}-\d\d-\d\d)T(\d\d:\d\d:\d\d)Z")


def said(text: str) -> str:
    """The text as a person reads it: scrubbed, a time of a record with its zone in words (issue #179), a command below its
    sentence with the name of its shell (issue #171). With --json the object keeps the texts and the times as the core gives them."""
    return shell.apart(_TIME.sub(r"\1 \2 UTC", scrub(text)))


def is_terminal(stream) -> bool:
    """Whether a stream is a terminal. The tests replace this to see the output of a terminal."""
    try:
        return bool(stream.isatty())
    except (AttributeError, ValueError):
        return False


def colour_of(text: str) -> str | None:
    """The colour of an outcome: green for completed and passed, yellow for open and waiting, red for failed and refused."""
    if not text:
        return None
    words = text.split(" ")
    return _COLOUR_OF.get(text) or _COLOUR_OF.get(words[0]) or _COLOUR_OF.get(words[-1])


class Output:
    """The two channels of one call of `factory`."""

    def __init__(self, *, json_mode: bool = False, plain: bool = False, stdout=None, stderr=None) -> None:
        self.json_mode = json_mode
        self.stdout = stdout if stdout is not None else sys.stdout
        self.stderr = stderr if stderr is not None else sys.stderr
        for stream in (self.stdout, self.stderr):          # a character the console cannot show never ends a command
            if hasattr(stream, "reconfigure"):
                try:
                    stream.reconfigure(errors="replace")
                except (ValueError, OSError):
                    pass
        # what a person reads: standard output, or standard error when standard output is kept for the JSON object
        self.stream = self.stderr if json_mode else self.stdout
        no_colour = plain or bool(os.environ.get("NO_COLOR"))
        self.fancy = is_terminal(self.stream) and not no_colour
        self._console = None
        self._waiting = None

    # ----------------------------------------------------------------- rich

    @property
    def console(self):
        """The console of `rich`, made only for a terminal."""
        if self._console is None:
            from rich.console import Console
            self._console = Console(file=self.stream, force_terminal=True, highlight=False, markup=False, emoji=False,
                                    soft_wrap=False)
        return self._console

    def _styled(self, text: str, colour: str | None = None):
        from rich.text import Text
        return Text(text, style=colour or colour_of(text) or "")

    # ---------------------------------------------------------------- lines

    def note(self, text: str = "", colour: str | None = None) -> None:
        """One line a person reads: progress, a hint, what is about to be signed."""
        text = said(text)
        if self.fancy:
            self.console.print(self._styled(text, colour or ""), soft_wrap=True)
        else:
            print(text, file=self.stream, flush=True)

    def show(self, text: str = "", colour: str | None = None) -> None:
        """One line of the result. With --json the result is the object, and this writes nothing."""
        if not self.json_mode:
            self.note(text, colour)

    def error(self, text: str, own_channel: bool = True) -> None:
        """Why the command stopped. Wrong use, the environment and the platform are reported on standard error;
        a refusal of the factory is the answer of the command and stays with what a person reads."""
        if own_channel and not self.json_mode:
            print(said(text), file=self.stderr, flush=True)
        else:
            self.note(text, RED)

    def next(self, step: dict[str, str] | None) -> None:
        """The last line of every command: what the owner most likely does next."""
        if self.json_mode:
            return
        if step is None:
            text = "Nothing waits for you."
        else:
            text = shell.in_terminal(step["command"]) if step.get("command") else step.get("action") or ""
        text = said(f"next: {text}").removeprefix("next:")       # small: a line of the text itself that begins with Next: is marked
        if self.fancy:
            from rich.text import Text
            self.console.print(Text.assemble(("Next:", "bold"), (text, "bold cyan" if step and "command" in step else "")),
                               soft_wrap=True)
        else:
            print(f"Next:{text}", file=self.stream, flush=True)

    # --------------------------------------------------------------- tables

    def table(self, columns: Iterable[str], rows: Iterable[Iterable[str]], empty: str | None = "nothing") -> None:
        """A table of the result: with a frame and coloured outcomes in a terminal, aligned text otherwise.

        Without rows it is the one line `empty`, or nothing at all if that is None.
        """
        if self.json_mode:
            return
        columns = list(columns)
        rows = [[said(str(cell)) for cell in row] for row in rows]
        if not rows:
            if empty is not None:
                self.note(empty)
            return
        if self.fancy:
            from rich import box
            from rich.table import Table
            made = Table(box=box.ROUNDED, header_style="bold")
            for column in columns:
                made.add_column(column, overflow="fold")
            for row in rows:
                made.add_row(*(self._styled(cell) for cell in row))
            self.console.print(made)
            return
        rows = [line for row in rows for line in zip_longest(*(cell.split("\n") for cell in row), fillvalue="")]
        widths = [max(len(columns[i]), *(len(row[i]) for row in rows)) for i in range(len(columns))]
        print("  ".join(name.ljust(width) for name, width in zip(columns, widths)).rstrip(), file=self.stream)
        print("  ".join("-" * width for width in widths), file=self.stream)
        for row in rows:
            print("  ".join(cell.ljust(width) for cell, width in zip(row, widths)).rstrip(), file=self.stream)
        self.stream.flush()

    def tree(self, node: tuple) -> None:
        """A tree of the result. A node is (parts, children); a part is a text or (text, colour)."""
        if self.json_mode:
            return
        if self.fancy:
            from rich.text import Text
            from rich.tree import Tree

            def label(parts):
                return Text.assemble(*((said(p), "") if isinstance(p, str) else (said(p[0]), p[1] or colour_of(p[0]) or "")
                                       for p in parts))

            def grow(branch, children):
                for parts, below in children:
                    grow(branch.add(label(parts)), below)

            parts, children = node
            made = Tree(label(parts))
            grow(made, children)
            self.console.print(made)
            return

        def write(entry, prefix, last, top=False):
            parts, children = entry
            text = "".join(p if isinstance(p, str) else p[0] for p in parts)
            print(said(text if top else f"{prefix}{'`- ' if last else '|- '}{text}"), file=self.stream)
            below = "" if top else prefix + ("   " if last else "|  ")
            for number, child in enumerate(children):
                write(child, below, number == len(children) - 1)

        write(node, "", True, top=True)
        self.stream.flush()

    # -------------------------------------------------------------- waiting

    @contextmanager
    def waiting(self, run: str, limit_minutes: int | None, started: float | None = None):
        """The line that changes in place while a run is followed. Yields the object the phases are told to."""
        line = Waiting(self, run, limit_minutes, started)
        self._waiting = line
        try:
            yield line
        finally:
            line.stop()
            self._waiting = None


class Waiting:
    """One line with the run, its phase, the time since the start, the time limit of the task, and a spinner.

    Every change of phase is also written as a line of its own, so that the
    history stays readable. Without a terminal only those lines are written.
    """

    def __init__(self, output: Output, run: str, limit_minutes: int | None, started: float | None = None) -> None:
        self.output, self.run, self.limit = output, run, limit_minutes
        self.started = started if started is not None else time.time()
        self.phase = None
        self._status = None

    def _elapsed(self) -> str:
        seconds = max(0, int(time.time() - self.started))
        return f"{seconds // 60}:{seconds % 60:02d}"

    def __rich__(self):
        from rich.text import Text
        limit = f" of {self.limit} min" if self.limit else ""
        return Text.assemble((self.run, "bold"), "  ", (self.phase or "", colour_of(self.phase or "") or ""),
                             f"  {self._elapsed()}{limit}")

    def to(self, phase: str, detail: str = "") -> None:
        """The run is in this phase now. A phase that did not change writes nothing."""
        if phase == self.phase:
            return
        self.phase = phase
        limit = f", time limit {self.limit} min" if self.limit else ""
        self.line(f"{self.run}  {phase}  (after {self._elapsed()}{limit}){'  ' + detail if detail else ''}", colour_of(phase))
        if self.output.fancy and self._status is None:
            self._status = self.output.console.status(self, spinner="dots")
            self._status.start()

    def line(self, text: str, colour: str | None = None) -> None:
        """A line of the history: what the core did in one look at the run."""
        self.output.note(text, colour)

    def stop(self) -> None:
        if self._status is not None:
            self._status.stop()
            self._status = None
