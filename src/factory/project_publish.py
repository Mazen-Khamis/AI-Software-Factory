"""Publishing the files of the factory: the signed commit, the push, and the owner branch of ADR-0009 (FR-175, SR-048).

Every signature is made by Git and `ssh-keygen` with the path of the human key;
the factory never reads the key or a passphrase, and `ssh-keygen` asks for the
passphrase at the terminal. On a repository whose default branch is protected,
the files go through a branch `owner/factory-init` and a pull request (ADR-0009);
the temporary lift of ADR-0008 stays outside `init`.

    commit_signed       commit exactly the named files, signed with the human key, on main or the owner branch
    push                push one branch to origin, with the owner's credentials at the terminal
    push_commit         push one commit as the head of a branch, or rehearse it (`factory ship`)
    forward             move the branch that is checked out forward to a commit, as `git pull --ff-only` would
    fetch               bring one branch of origin here
    configure_signing   gpg.format ssh and user.signingkey the .pub file of the human key, in the clone
    open_pull_request   the pull request of the owner branch
    switch              switch the working tree to a branch
"""

from __future__ import annotations

import os
import re
import shlex
import subprocess
from pathlib import Path
from typing import Callable

from factory import bounded_run
from factory.records_branch import SIGNERS_PATH

OWNER_BRANCH = "owner/factory-init"
COMMIT_MESSAGE = "Set up the factory"
REMOTE = "origin"
PUSH_LIMIT = 120                               # seconds a push of `factory ship` may take, whatever the transport
SSH_UNASKED = "-o BatchMode=yes -o ConnectTimeout=20 -o ServerAliveInterval=15 -o ServerAliveCountMax=2"
OF_THE_CLONE = ("local", "worktree")           # the scopes of a setting that a clone brings along
REDIRECTS = re.compile(r"core\.(sshcommand|gitproxy|askpass)|credential\..+|remote\..+\.(receivepack|uploadpack|vcs|proxy)"
                       r"|url\..*\.(insteadof|pushinsteadof)|http\.(.*\.)?([a-z]*proxy[a-z]*|sslverify)|gpg\.(.*\.)?[a-z]*program"
                       r"|include(if\..*)?\.path", re.DOTALL)


class PublishError(Exception):
    """A step of publishing failed; the message says which and why, and what stays."""


class PushEnded(PublishError):
    """The push was ended before it was done: whether the commit arrived is not known here."""


def _git(repo: Path | str, *args: str, interactive: bool = False) -> subprocess.CompletedProcess:
    # Interactive: ssh-keygen may ask the passphrase and Git the credentials; standard input stays with the terminal.
    return subprocess.run(["git", "-C", str(repo), *args], stdin=None if interactive else subprocess.DEVNULL,
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=dict(os.environ, LC_ALL="C"))


def _text(done: subprocess.CompletedProcess) -> str:
    return (done.stderr or done.stdout).decode("utf-8", errors="replace").strip()


def switch(repo: Path | str, branch: str) -> None:
    """Switch to the branch; create it from HEAD if it does not exist. Staged files come along."""
    if _git(repo, "rev-parse", "--verify", "--quiet", f"refs/heads/{branch}").returncode == 0:
        done = _git(repo, "switch", "--quiet", branch)
    else:
        done = _git(repo, "switch", "--quiet", "-c", branch)
    if done.returncode != 0:
        raise PublishError(f"could not switch to {branch}: {_text(done)}")


def commit_signed(repo: Path | str, human_key: Path | str, paths: list[str], branch: str | None = None) -> str:
    """Commit exactly `paths`, signed with the human key; returns the commit.

    With `branch`, the commit is made on that branch, created from HEAD if it
    does not exist (the owner branch of ADR-0009). The signature is checked
    against the list of signers of the tree: a commit no key of the list
    signed is reported, and stays for the owner to look at.
    """
    if branch:
        switch(repo, branch)
    key = Path(os.path.abspath(human_key))
    done = _git(repo, "-c", "gpg.format=ssh", "-c", f"user.signingkey={key}", "commit", "--quiet", "-S", "-m", COMMIT_MESSAGE,
                "--", *paths, interactive=True)
    if done.returncode != 0:
        raise PublishError(f"the commit was not made: {_text(done)}")
    commit = _git(repo, "rev-parse", "HEAD").stdout.decode().strip()
    signers = Path(repo) / SIGNERS_PATH
    verified = _git(repo, "-c", "gpg.format=ssh", "-c", f"gpg.ssh.allowedSignersFile={signers}", "-c", "gpg.minTrustLevel=fully",
                    "verify-commit", commit)
    if verified.returncode != 0:
        raise PublishError(f"the commit {commit[:7]} is made, but no key of {SIGNERS_PATH} signed it: {_text(verified)}. "
                           "The human key must be the one on the list; the commit stays for you to look at")
    return commit


def push(repo: Path | str, branch: str) -> None:
    """Push the branch to origin and set it as upstream. Git asks the terminal for credentials, never the factory."""
    done = _git(repo, "push", "--quiet", "--set-upstream", REMOTE, f"refs/heads/{branch}:refs/heads/{branch}", interactive=True)
    if done.returncode != 0:
        raise PublishError(f"the push of {branch} was refused: {_text(done)}")


def push_commit(repo: Path | str, commit: str, branch: str, *, rehearse: bool = False,
                stop: Callable[[], bool] = lambda: False) -> None:
    """Push the commit as the head of the branch, never by force. With `rehearse`, origin is asked and nothing is pushed.

    Both run under the same conditions, so that what stops the push is found by the rehearsal: no hook, no question to
    anybody, at most PUSH_LIMIT seconds. Raises PushEnded at the limit, or when `stop()` holds.
    """
    git_call = _draft().git_call
    try:
        done = bounded_run.run(*_unasked(*git_call(repo, "push", "--no-verify", "--quiet", "--no-follow-tags",
                                                   "--recurse-submodules=no", *(["--dry-run"] if rehearse else []),
                                                   REMOTE, f"{commit}:refs/heads/{branch}", user_config=True), repo), stop=stop)
    except bounded_run.Ended:
        raise PushEnded(f"the push of {commit[:7]} to {branch} was ended: "
                        + ("it was interrupted" if stop() else f"it was not done after {PUSH_LIMIT} seconds")) from None
    except OSError as exc:
        raise PublishError(f"the push of {commit[:7]} to {branch} could not be started: {exc}") from None
    if done.returncode != 0:
        raise PublishError(f"the push of {commit[:7]} to {branch} was refused: {_text(done)}")


def _unasked(command: list[str], environment: dict[str, str], repo: Path | str) -> tuple[list[str], int, dict[str, str]]:
    """The call with its limit, where neither Git, a credential helper nor ssh can ask anybody (GIT_TERMINAL_PROMPT=0 is set)."""
    environment = dict(environment, GIT_ASKPASS="", GCM_INTERACTIVE="never")      # empty: Git looks for no other program that asks
    own = [value for scope, key, value in _configuration(repo) if key == "core.sshcommand" and scope not in OF_THE_CLONE]
    ssh = (environment.get("GIT_SSH_COMMAND") or "".join(own[-1:])
           or shlex.quote(environment.get("GIT_SSH") or "ssh"))
    try:
        program = re.split(r"[\\/]", shlex.split(ssh)[0])[-1].lower()
    except (ValueError, IndexError):
        program = ""
    if program in ("ssh", "ssh.exe"):          # another program, such as plink, takes other options: the limit bounds it
        ssh = f"{ssh} {SSH_UNASKED}"
    environment["GIT_SSH_COMMAND"] = ssh       # always set, so that Git does not read the one of the clone
    return command, PUSH_LIMIT, environment


def _configuration(repo: Path | str) -> list[tuple[str, str, str]]:
    """Every setting Git would use, as scope, key and value, in its order, with the included files. Values can be secret."""
    done = _draft()._git(repo, "config", "--show-scope", "--includes", "--null", "--list", user_config=True)
    if done.returncode != 0:
        raise PublishError(f"the configuration of Git could not be read: {_text(done)}")
    fields = done.stdout.decode("utf-8", errors="replace").split("\0")
    return [(scope, *entry.partition("\n")[::2]) for scope, entry in zip(fields[::2], fields[1::2])]


def redirecting_settings(repo: Path | str) -> list[str]:
    """The keys of the clone's own configuration that name a program for a push or lead it elsewhere. Never a value; a name
    and password inside a key are left out. The configuration of the user and of the machine is the owner's and may hold them."""
    local = [(key, value) for scope, key, value in _configuration(repo) if scope in OF_THE_CLONE]
    urls = {key: [value for other, value in local if other == key] for key, _ in local if key.startswith("remote.")}
    found = {key for key, _ in local if REDIRECTS.fullmatch(key)}
    found |= {key for key, pushed in urls.items() if key.endswith(".pushurl") and pushed != urls.get(key.removesuffix("pushurl") + "url")}
    return sorted(re.sub(r"//[^/]*@", "//…@", key) for key in found)


def _draft():
    from factory import draft                  # late: it reads modules of the application, which read this one
    return draft


def forward(repo: Path | str, commit: str) -> None:
    """Move the branch that is checked out, and its files, forward to the commit. No hook of the clone runs."""
    done = _draft()._git(repo, "merge", "--ff-only", "--quiet", commit, user_config=True)
    if done.returncode != 0:
        raise PublishError(f"the local branch could not be moved to {commit[:7]}: {_text(done)}")


def fetch(repo: Path | str, branch: str) -> None:
    """Fetch the branch of origin into the local branch of the same name, which must not exist yet."""
    done = _git(repo, "fetch", "--quiet", REMOTE, f"refs/heads/{branch}:refs/heads/{branch}", interactive=True)
    if done.returncode != 0:
        raise PublishError(f"{branch} could not be fetched: {_text(done)}")


def configure_signing(repo: Path | str, public_key_file: str) -> None:
    """Set `gpg.format ssh` and `user.signingkey <public_key_file>` in the configuration of the clone. The file is only named."""
    for name, value in (("gpg.format", "ssh"), ("user.signingkey", public_key_file)):
        done = _git(repo, "config", "--local", name, value)
        if done.returncode != 0:
            raise PublishError(f"{name} could not be set: {_text(done)}")


def open_pull_request(github, branch: str, files: list[str]) -> dict:
    """The pull request of the owner branch (ADR-0009): the owner's signed commits are its approval."""
    body = ("The files of the factory, written by `factory init` and signed with the human key (ADR-0009):\n\n"
            + "".join(f"- `{path}`\n" for path in files)
            + "\nMerge with `factory merge owner <number>`; then `git switch main` and `git pull` in the clone.")
    return github.create_pull_request(branch, "main", "Set up the factory", body)
