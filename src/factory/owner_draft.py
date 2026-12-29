"""The owner commit of a draft: the tree of the draft as one commit of the owner, on a branch of its own (FR-180, ADR-0009).

An approval that is interrupted leaves this commit behind. The next approval of the draft goes on with it, once the commit
proves to be the one this approval would make: the same parent, tree and message, and a signature of a key that may approve
(issue #174). Any other commit under the name of the branch is refused, and never used, overwritten or deleted.
"""

from __future__ import annotations

import tempfile
from dataclasses import dataclass
from pathlib import Path

from factory import merge_rule
from factory.draft import _git, _out, _push, _remote_head, _show, _sign, Draft, DraftError, fetch, remove_branch
from factory.records_branch import Record
from factory.status import read_frame

NOTHING = "0" * 40


class ForeignCommit(DraftError):
    """The branch holds a commit this approval did not make. `here` and `there`: whether the clone and the remote have it."""

    def __init__(self, text: str, here: bool, there: bool) -> None:
        super().__init__(text)
        self.here, self.there = here, there


@dataclass(frozen=True)
class OwnerCommit:
    commit: str
    signer: str               # the principal of the owner, or `<grant id>@role-session`


def branch_of(task: str) -> str:
    return f"owner/draft-{task}"


def heads(repo: Path | str, remote: str, task: str) -> tuple[str | None, str | None]:
    """The commit of the owner branch in this clone and on the remote; None where the branch does not exist."""
    here = _git(repo, "rev-parse", "--verify", "--quiet", f"refs/heads/{branch_of(task)}^{{commit}}")
    return here.stdout.decode().strip() or None, _remote_head(repo, remote, branch_of(task))


def make(repo: Path | str, remote: str, draft: Draft, key: Path | str, principal: str) -> None:
    """The owner commit on top of the default branch, signed and pushed as a new branch."""
    commit = _sign(repo, _tree(repo, draft.head), draft.base, _message(draft), key, principal)
    _push(repo, remote, branch_of(draft.task), commit, NOTHING)


def left_behind(repo: Path | str, remote: str, draft: Draft, grants: list[Record], now: int) -> OwnerCommit | None:
    """The owner commit an interrupted approval of exactly this draft left, or None if the branch is free. Raises
    ForeignCommit for any other commit under that name."""
    here, there = heads(repo, remote, draft.task)
    if there:
        fetch(repo, remote, there)
    signers, found = _signers(repo, draft.base, grants, now), None
    for commit in dict.fromkeys(filter(None, (here, there))):          # the one of the remote last: it is the one that counts
        signer = _signer(repo, commit, signers)
        problems = _differences(repo, draft, commit)
        if signer is None:
            problems.append("it has no good signature of a key that may approve")
        if problems:
            raise ForeignCommit(f"nothing merged, nothing signed: the branch {branch_of(draft.task)} exists, and its commit {commit} "
                                f"is not the one this approval makes: {'; '.join(problems)}", commit == here, commit == there)
        found = OwnerCommit(commit, signer)
    return found


def take_up(repo: Path | str, remote: str, task: str, left: OwnerCommit) -> None:
    """The commit that was left stands on the remote and in this clone again, wherever it is missing."""
    branch, (here, there) = branch_of(task), heads(repo, remote, task)
    if there is None:
        _git(repo, "update-ref", "-d", f"refs/heads/{branch}", left.commit)
        _push(repo, remote, branch, left.commit, NOTHING)
    elif here != left.commit:
        _out(repo, "update-ref", f"refs/heads/{branch}", left.commit, here or NOTHING)


def withdraw(repo: Path | str, remote: str, task: str, left: OwnerCommit) -> None:
    """The branch of a commit that no longer counts is removed, only while it is still at that commit."""
    remove_branch(repo, remote, branch_of(task), left.commit)


def _message(draft: Draft) -> str:
    return f"Draft of {draft.task} approved\n\nFrom {draft.branch} at {draft.head}"


def _tree(repo: Path | str, commit: str) -> str:
    return _out(repo, "rev-parse", f"{commit}^{{tree}}")


def _differences(repo: Path | str, draft: Draft, commit: str) -> list[str]:
    parents, message = _out(repo, "log", "-1", "--format=%P%x00%B", commit).split("\0")
    found = []
    if message.strip() != _message(draft):
        found.append(f"it is not made from {draft.branch} at {draft.head}")
    if parents != draft.base:
        found.append(f"it does not lie directly on {draft.base}")
    if _tree(repo, commit) != _tree(repo, draft.head):
        found.append("its files are not those of the draft")
    return found


def _signers(repo: Path | str, base: str, grants: list[Record], now: int) -> bytes:
    """Who may sign an owner commit, as a list of signers: the keys of the owner that are valid now, and the sessions."""
    owner = read_frame(repo, base)["owner"]
    keys = merge_rule.keys_valid_now(_show(repo, base, merge_rule.SIGNERS_PATH), owner, now)
    lines = [f'{owner} namespaces="git" {kind} {key}\n'.encode() for kind, key in keys]
    return b"".join([*lines, *map(merge_rule.session_signer_line, grants)])


def _signer(repo: Path | str, commit: str, signers: bytes) -> str | None:
    """The principal of the list whose good signature the commit carries, or None."""
    with tempfile.TemporaryDirectory(prefix="factory-owner-") as tmp:
        file = Path(tmp) / "allowed_signers"
        file.write_bytes(signers)
        state, principal = _out(repo, "-c", "gpg.format=ssh", "-c", f"gpg.ssh.allowedSignersFile={file}", "-c", "gpg.minTrustLevel=fully",
                                "log", "-1", "--format=%G?%x00%GS", commit).split("\0")
    return principal if state == "G" else None
