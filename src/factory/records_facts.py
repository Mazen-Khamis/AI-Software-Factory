"""What Git says about many commits of the records branch, asked for all of them with few processes (issue #141).

A check of one commit asks Git three things: which files it adds, who signed it, and what its record holds. Asked commit
by commit this is five processes per record. Here the changes and the contents are read with one process each, and the
signatures are verified by several processes at once, each for many commits, while the commits before them are judged.

Nothing here judges a commit. What could not be read, does not have the hash it is named by, or has no good signature is
left out, and the check in `records_branch` then asks Git about that one commit, as it does without this module: every
refusal and its reason come from there. A signature is kept with the list of signers it was verified against, and is
given only to a check that uses exactly that list.
"""

from __future__ import annotations

import hashlib
import os
import re
from concurrent.futures import Future, ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path
from subprocess import CompletedProcess
from typing import Callable, Iterable

DIFF_WORDS = ("diff-tree", "--no-renames", "-r", "--root", "--no-commit-id", "-z")
GOOD_SIGNATURE = re.compile(r'^Good "git" signature for (\S+) with \S+ key \S+\s*$', re.MULTILINE)
# Commits per process: few enough that every processor gets a share, and that the command line stays short on Windows.
COMMITS_PER_PROCESS = 32
Git = Callable[..., CompletedProcess]


def verify_words(signers_file: Path) -> tuple[str, ...]:
    """How signatures are verified: with keys of SSH, against the list of signers named, and against nothing else."""
    return ("-c", "gpg.format=ssh", "-c", f"gpg.ssh.allowedSignersFile={signers_file}", "-c", "gpg.minTrustLevel=fully", "verify-commit")


@dataclass(frozen=True)
class CommitFacts:
    """What is known about one commit; None, or a content that is not here, has to be asked for."""

    changes: bytes | None = None                      # the answer of DIFF_WORDS
    signer: str | None = None                         # the principal of its good signature
    contents: dict[str, bytes] = field(default_factory=dict)      # object identifier -> content of a file


@dataclass
class Facts:
    """What is known about many commits. A signature is named by its commit and the list of signers, and may still be verified."""

    changes: dict[str, bytes] = field(default_factory=dict)
    contents: dict[str, bytes] = field(default_factory=dict)
    signers: dict[tuple[str, bytes], Future[dict[str, str]]] = field(default_factory=dict)

    def of(self, commit: str, signers_text: bytes) -> CommitFacts:
        """The facts about one commit; waits for its signature."""
        verified = self.signers.get((commit, signers_text))
        return CommitFacts(self.changes.get(commit), verified and verified.result().get(commit), self.contents)


class Verifiers(ThreadPoolExecutor):
    """The threads that verify signatures, each with one process. At the end what has not begun is dropped: a commit was refused."""

    def __init__(self) -> None:
        super().__init__(max_workers=os.cpu_count() or 1)

    def __exit__(self, *raised) -> None:
        self.shutdown(cancel_futures=True)


def read_changes(git: Git, commits: list[str]) -> dict[str, bytes]:
    """The changes of each commit, in the form `git diff-tree -z` gives them for one."""
    words = [word for word in DIFF_WORDS if word != "--no-commit-id"]
    answer = git(*words, "--stdin", stdin="".join(f"{commit}\n" for commit in commits).encode("ascii"))
    if answer.returncode != 0:
        return {}
    found: dict[str, list[bytes]] = {}
    commit, parts = "", iter(answer.stdout.split(b"\0")[:-1])
    for part in parts:
        if part.startswith(b":"):
            found[commit] += [part, next(parts, b"")]             # what follows the meta data is a path, whatever it looks like
        else:
            commit = part.decode("ascii", errors="replace")
            found[commit] = []
    return {commit: b"".join(part + b"\0" for part in changes) for commit, changes in found.items()}


def added_files(changes: bytes) -> Iterable[tuple[str, str, str, str]]:
    """Mode, object identifier, status and path of each change of one commit."""
    fields = changes.decode("utf-8", errors="surrogateescape").split("\0")
    for meta, path in zip(fields[0::2], fields[1::2]):
        _, mode, _, blob, status = meta.lstrip(":").split(" ")
        yield mode, blob, status, path


def read_contents(git: Git, blobs: list[str]) -> dict[str, bytes]:
    """The files with these identifiers. One whose content does not have the hash it is named by is left out:
    `git show`, which is asked instead, refuses it; `git cat-file --batch` does not look."""
    answer = git("cat-file", "--batch", stdin="".join(f"{blob}\n" for blob in blobs).encode("ascii")).stdout
    found, at = {}, 0
    while (end := answer.find(b"\n", at)) >= 0:
        name, *more = answer[at:end].decode("ascii", errors="replace").split(" ")
        at = end + 1
        if len(more) == 2:                                        # "<name> blob <size>"; else "<name> missing"
            content = answer[at:at + int(more[1])]
            at += len(content) + 1
            if more[0] == "blob" and _hash_of(content, len(name)) == name:
                found[name] = content
    return found


def _hash_of(content: bytes, length: int) -> str:
    """The identifier Git gives a file: SHA-1, or SHA-256 in a repository with identifiers of 64 characters."""
    return hashlib.new("sha256" if length == 64 else "sha1", b"blob %d\0" % len(content) + content).hexdigest()


def read_signers(git: Git, commits_of: dict[bytes, list[str]], folder: Path, threads: Verifiers) -> dict[tuple[str, bytes], Future]:
    """The principals of the good signatures, each commit verified against the list of signers it is named under."""
    found = {}
    for number, (signers_text, commits) in enumerate(commits_of.items()):
        signers_file = folder / f"allowed_signers-{number}"       # one file per list, never written again while it is read
        signers_file.write_bytes(signers_text)
        for at in range(0, len(commits), COMMITS_PER_PROCESS):
            some = commits[at:at + COMMITS_PER_PROCESS]
            verified = threads.submit(_verified, git, signers_file, some)
            found |= {(commit, signers_text): verified for commit in some}
    return found


def _verified(git: Git, signers_file: Path, commits: list[str]) -> dict[str, str]:
    """The signer of each commit, or nothing unless Git found every signature good and said so once per commit, in order."""
    try:
        answer = git(*verify_words(signers_file), *commits)
    except OSError:                                               # too many processes: asked again, one by one
        return {}
    lines = (answer.stderr + b"\n" + answer.stdout).decode("utf-8", errors="replace").split("\n")
    signers = [GOOD_SIGNATURE.fullmatch(line.strip()) for line in lines if line.strip()]
    if answer.returncode != 0 or len(signers) != len(commits) or not all(signers):
        return {}
    return {commit: match.group(1) for commit, match in zip(commits, signers)}
