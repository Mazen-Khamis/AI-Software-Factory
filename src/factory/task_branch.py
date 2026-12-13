"""The task branch: one signed commit of the checked package on top of the base (FR-061).

Specification: docs/03-architecture/spec/github-and-ci.md, section 3; ADR-0002, point 4.

Only the core writes a task branch. It is named `factory/<TASK>/<RUN>`, has
exactly one commit, the checked tree with the base commit of the work order as
its parent, and that commit is signed with the recording key of the factory.
A correction attempt of a task of a plan (RC-015, proposed) continues the
branch of the failed attempt instead: one more signed commit on top of its
head, the branch and the pull request stay. The default branch is never
touched here.

The commit is made with the same controlled configuration as the check of the
package: no hooks, no configuration of the user. The push needs the user's
credentials for the remote and therefore reads the user's configuration; hooks
stay off for it as well.
"""

from __future__ import annotations

import re
import shutil
import tempfile
from pathlib import Path
from typing import Any

from factory.package_check import Accepted, ControlledGit, GitFailed, start_commit

DEFAULT_BRANCH = "main"
BRANCH_NAME = re.compile(r"^factory/TASK-[0-9]{4}/RUN-[0-9]{8}T[0-9]{6}Z-[0-9a-f]{6}$")
COMMITTER = ("factory", "factory@role-factory")


class TaskBranchError(Exception):
    """The task branch was not written."""


class BaseMoved(TaskBranchError):
    """The default branch is no longer at the base commit of the work order. Nothing was pushed."""

    def __init__(self, where: str, found: str, expected: str) -> None:
        self.where, self.found, self.expected = where, found, expected
        super().__init__(f"the default branch {where} is at {found}, not at the base commit {expected}")


class BranchExists(TaskBranchError):
    """The task branch exists already, locally or on the remote. It is never overwritten."""

    def __init__(self, branch: str, where: str) -> None:
        self.branch, self.where = branch, where
        super().__init__(f"the branch {branch} exists already {where}")


class BranchMoved(TaskBranchError):
    """The branch a correction attempt continues is no longer at the head the work order names. Nothing was pushed."""

    def __init__(self, branch: str, where: str, found: str, expected: str) -> None:
        super().__init__(f"the branch {branch} {where} is at {found}, not at the head {expected} the attempt continues")


def branch_name(work_order: dict[str, Any]) -> str:
    """Name of the task branch of a work order: its own, or the one a correction attempt continues.
    Raises TaskBranchError if it would not be well formed."""
    name = work_order.get("continues", {}).get("branch") or f"factory/{work_order['task']}/{work_order['run']}"
    if not BRANCH_NAME.match(name):
        raise TaskBranchError(f"{name} is not a well-formed name of a task branch")
    return name


def merges_cleanly(repo: Path | str, head: str, onto: str) -> bool:
    """Whether the change at `head` merges onto the commit `onto` without a conflict (FR-184, proposed)."""
    scratch = Path(tempfile.mkdtemp(prefix="factory-merge-"))
    try:
        tried = ControlledGit(repo, scratch).run("merge-tree", "--write-tree", "--no-messages", onto, head, check=False)
        return tried.returncode == 0
    finally:
        shutil.rmtree(scratch, ignore_errors=True)


def _remote_head(git: ControlledGit, remote: str, ref: str) -> str | None:
    listed = git.run("ls-remote", remote, ref, user_config=True, check=False)
    if listed.returncode != 0:
        raise TaskBranchError(f"the remote {remote} could not be asked: "
                              f"{listed.stderr.decode('utf-8', errors='replace').strip()}")
    lines = listed.stdout.decode().split()
    return lines[0] if lines else None


def task_branch_heads(repo: Path | str, remote: str, work_order: dict[str, Any]) -> tuple[str | None, str | None]:
    """The commits of the task branch of a work order, locally and on the remote; None where it does not exist."""
    branch = branch_name(work_order)
    scratch = Path(tempfile.mkdtemp(prefix="factory-branch-"))
    try:
        git = ControlledGit(repo, scratch)
        local = git.run("rev-parse", "--verify", "--quiet", f"refs/heads/{branch}", check=False)
        return (local.stdout.decode().strip() or None) if local.returncode == 0 else None, \
            _remote_head(git, remote, f"refs/heads/{branch}")
    finally:
        shutil.rmtree(scratch, ignore_errors=True)


def write_task_branch(repo: Path | str, remote: str, work_order: dict[str, Any], accepted: Accepted,
                      recording_key: Path | str, default_branch: str = DEFAULT_BRANCH) -> str:
    """Commit the checked tree on top of the base commit, push it as the task branch, return the commit.

    Raises `BaseMoved` if the default branch, locally or on the remote, is not
    at the base commit of the work order, and `BranchExists` if the task branch
    exists already. In both cases, and after a failed push, nothing is left
    behind: no branch locally and none on the remote. A correction attempt
    (`continues` in the work order) commits on top of the head it continues
    and raises `BranchMoved` if the branch is elsewhere, locally or remotely.
    """
    branch = branch_name(work_order)
    base = work_order["base_commit"]
    parent = start_commit(work_order)
    continued = "continues" in work_order
    recording_key = Path(recording_key).absolute()      # Git runs inside the repository; the key is named from here
    scratch = Path(tempfile.mkdtemp(prefix="factory-branch-"))
    git = ControlledGit(repo, scratch)
    try:
        local = git.run("rev-parse", "--verify", "--quiet", f"refs/heads/{default_branch}", check=False)
        local_head = local.stdout.decode().strip()
        if local_head != base:
            raise BaseMoved("in the local repository", local_head or "(missing)", base)
        remote_head = _remote_head(git, remote, f"refs/heads/{default_branch}")
        if remote_head != base:
            raise BaseMoved(f"on {remote}", remote_head or "(missing)", base)

        local_branch = git.run("rev-parse", "--verify", "--quiet", f"refs/heads/{branch}", check=False)
        local_branch_head = local_branch.stdout.decode().strip() if local_branch.returncode == 0 else None
        remote_branch_head = _remote_head(git, remote, f"refs/heads/{branch}")
        if continued:
            if local_branch_head != parent:
                raise BranchMoved(branch, "in the local repository", local_branch_head or "(missing)", parent)
            if remote_branch_head != parent:
                raise BranchMoved(branch, f"on {remote}", remote_branch_head or "(missing)", parent)
        else:
            if local_branch_head is not None:
                raise BranchExists(branch, "in the local repository")
            if remote_branch_head is not None:
                raise BranchExists(branch, f"on {remote}")

        message = (f"Change of {work_order['task']} by run {work_order['run']}\n\n"
                   f"Task: {work_order['task']}\nRun: {work_order['run']}\nWork order: {work_order['id']}\n")
        if continued:
            message += f"Attempt: {work_order['attempt']}, after the run {work_order['after']}\n"
        name, email = COMMITTER
        signed = git.run("-c", "gpg.format=ssh", "-c", f"user.signingkey={recording_key}",
                         "-c", f"user.name={name}", "-c", f"user.email={email}",
                         "commit-tree", "-S", "-p", parent, "-m", message, accepted.tree,
                         check=False, interactive=True)
        if signed.returncode != 0:
            raise TaskBranchError("the commit could not be signed: "
                                  + signed.stderr.decode("utf-8", errors="replace").strip())
        commit = signed.stdout.decode().strip()

        pushed = git.run("push", "--no-verify", "--quiet", remote, f"{commit}:refs/heads/{branch}",
                         user_config=True, check=False)
        if pushed.returncode != 0:
            raise TaskBranchError(f"the push of {branch} to {remote} was refused: "
                                  + pushed.stderr.decode("utf-8", errors="replace").strip())
        # A local branch of the same name keeps the commit reachable here as well.
        git.run("update-ref", f"refs/heads/{branch}", commit, parent if continued else "0" * 40)
        return commit
    except GitFailed as exc:
        raise TaskBranchError(str(exc)) from None
    finally:
        shutil.rmtree(scratch, ignore_errors=True)
