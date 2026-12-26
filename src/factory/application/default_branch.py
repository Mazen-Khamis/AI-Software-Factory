"""The local default branch follows the one of origin (issue #139, W18): fetched, then moved forward, and nothing else.

A merge on GitHub leaves the local `main` behind, and every start reads the artifacts of the project from it. `bring`
fetches it and moves it forward. It never merges, never resets and never touches a commit or a file the human has only
here: what stands in the way is returned as `Apart`, with a stable code, the reason and what lifts it.
"""

from __future__ import annotations

import os
import subprocess
from dataclasses import dataclass
from datetime import timedelta
from pathlib import Path

from factory.application import guard
from factory.application.context import Context, Result
from factory.application.errors import PlatformProblem, Refused, action, command
from factory.records_branch import DEFAULT_BRANCH as MAIN

REMOTE = "origin"
THERE = f"refs/remotes/{REMOTE}/{MAIN}"
ANSWER_WITHIN = 60                       # seconds one call of the remote may take: an origin that swallows packets is no answer
OUTAGE = timedelta(minutes=10)           # how long a failure that may pass by itself is tried again before it is a reason to end
UNREACHABLE, HELD, DIRTY = "origin_unreachable", "main_held", "main_dirty"
AHEAD, DIVERGED, ELSEWHERE = "main_ahead", "main_diverged", "main_in_another_worktree"
PASSES = (UNREACHABLE, HELD)             # what may pass by itself within minutes


@dataclass(frozen=True)
class Apart:
    """Why the local default branch is not the one of origin, and what lifts it."""
    code: str
    text: str
    lift: dict[str, str]


class Patience:
    """How long a failure that may pass by itself is tried again: until it has lasted for OUTAGE."""

    def __init__(self, clock) -> None:
        self.clock, self.since = clock, None

    def lasts(self) -> bool:
        """After one more failure: whether to try again."""
        self.since = self.since or self.clock.now()
        return self.clock.now() - self.since < OUTAGE

    def over(self) -> None:
        self.since = None


def bring(context: Context) -> Apart | None:
    """Fetches the default branch and moves the local one forward to it; None if both are at the same commit then. A clone
    without this remote has nothing to follow."""
    repo = context.project
    if _git(repo, "remote", "get-url", REMOTE).returncode != 0:
        return None
    fetched = _git(repo, "fetch", "--quiet", "--no-tags", REMOTE, f"+refs/heads/{MAIN}:{THERE}")
    if fetched.returncode != 0:
        return Apart(UNREACHABLE, f"{MAIN} could not be fetched from {REMOTE}: {_said(fetched)}",
                     command(context.git_command(f"fetch {REMOTE} {MAIN}")))
    ahead, behind = map(int, _git(repo, "rev-list", "--left-right", "--count", f"refs/heads/{MAIN}...{THERE}").stdout.split())
    if ahead:
        return Apart(DIVERGED if behind else AHEAD, f"the local {MAIN} has {ahead} commit{'s' if ahead > 1 else ''} that {REMOTE} does not have"
                     + (f", and lacks {behind}" if behind else "") + "; it is not moved, and nothing of it is thrown away",
                     command(context.git_command(f"log --oneline {REMOTE}/{MAIN}..{MAIN}")))
    return _forward(context) if behind else None


def _forward(context: Context) -> Apart | None:
    """Moves the local default branch, which is behind and holds nothing of its own. While another branch is checked out only
    the reference moves; the files of the human stay as they are."""
    repo, by_hand = context.project, command(context.git_command(f"pull --ff-only {REMOTE} {MAIN}"))
    behind = f"the local {MAIN} is behind {REMOTE} and could not be moved forward: "
    if _git(repo, "symbolic-ref", "--quiet", "HEAD").stdout.strip() != f"refs/heads/{MAIN}":
        moved = _git(repo, "fetch", "--quiet", ".", f"{THERE}:refs/heads/{MAIN}")
        return None if moved.returncode == 0 else Apart(ELSEWHERE, behind + _said(moved), action(
            f"in the folder where {MAIN} is checked out: git pull --ff-only {REMOTE} {MAIN}"))
    held = _held_file(repo)
    if held:
        return Apart(HELD, f"{behind}another program holds the file {held}", action(f"close the program that holds {held}"))
    moved = _git(repo, "merge", "--ff-only", "--quiet", THERE)
    if moved.returncode == 0:
        return None
    said = _said(moved)
    if any(sign in said for sign in ("Permission denied", "unable to unlink", "index.lock")):
        return Apart(HELD, behind + said, by_hand)
    return Apart(DIRTY, f"{behind}{said}", action(f"commit, stash or move away what git names, then: {by_hand['command']}"))


def _held_file(repo: Path) -> str | None:
    """A file the move would replace and another program holds (Windows). Git finds out half way through and leaves files of
    two commits behind, so it is asked before: renaming a file to its own name needs the same right and changes nothing."""
    changed = _git(repo, "diff", "--name-only", "--no-renames", "-z", f"refs/heads/{MAIN}", THERE).stdout.split("\0")
    for name in filter(None, changed):
        path = repo / name
        try:
            if path.is_file():
                os.rename(path, path)
        except PermissionError:
            return name
    return None


def pull(context: Context) -> Result:
    """`factory pull`: brings the local default branch to the one of origin, forward only. Needs no key and writes no record."""
    guard.require()
    before = context.head
    apart = bring(context)
    after = context.head
    data = {"branch": MAIN, "before": before, "after": after}
    if apart is not None:
        raise (PlatformProblem if apart.code == UNREACHABLE else Refused)(apart.code, apart.text, apart.lift, data)
    if before == after:
        context.report.show(f"{MAIN} is at {after[:7]}, as on {REMOTE}; nothing was moved")
        return Result("nothing_to_do", data, context.next_from_inbox())
    context.report.show(f"{MAIN} moved forward from {before[:7]} to {after[:7]}", "green")
    return Result("done", data, context.next_from_inbox())


def after_a_merge(context: Context) -> dict[str, str] | None:
    """The next step after the core merged on GitHub: the local default branch follows at once, or what keeps it back is shown."""
    apart = bring(context)
    if apart is None:
        return context.next_from_inbox()
    context.report.show(f"merged on GitHub, but not yet here: {apart.text}", "yellow")
    return apart.lift


def _git(repo: Path, *words: str) -> subprocess.CompletedProcess:
    """A call of Git that asks nobody for a password and ends in time."""
    environment = dict(os.environ, LC_ALL="C", GIT_TERMINAL_PROMPT="0")
    try:
        return subprocess.run(["git", "-C", str(repo), *words], stdin=subprocess.DEVNULL, capture_output=True, encoding="utf-8",
                              errors="replace", env=environment, timeout=ANSWER_WITHIN)
    except subprocess.TimeoutExpired:
        return subprocess.CompletedProcess(words, 1, "", f"no answer within {ANSWER_WITHIN} seconds")


def _said(done: subprocess.CompletedProcess) -> str:
    return " ".join(done.stderr.split()) or f"git ended with {done.returncode}"
