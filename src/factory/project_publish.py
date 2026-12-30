"""Publishing the files of the factory: the signed commit, the push, and the owner branch of ADR-0009 (FR-175, SR-048).

Every signature is made by Git and `ssh-keygen` with the path of the human key;
the factory never reads the key or a passphrase, and `ssh-keygen` asks for the
passphrase at the terminal. On a repository whose default branch is protected,
the files go through a branch `owner/factory-init` and a pull request (ADR-0009);
the temporary lift of ADR-0008 stays outside `init`.

    commit_signed       commit exactly the named files, signed with the human key, on main or the owner branch
    clone               clone a repository of GitHub into a folder that does not exist yet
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
import time
from pathlib import Path
from typing import Callable

from factory import bounded_run
from factory.programs import program
from factory.records_branch import SIGNERS_PATH

OWNER_BRANCH = "owner/factory-init"
COMMIT_MESSAGE = "Set up the factory"
REMOTE = "origin"
PUSH_LIMIT = 80                                # seconds a push of `factory ship` may take, whatever the transport
PROTOCOLS = "https:ssh"                        # by which `factory ship` reaches origin
SSH_UNASKED = "-o BatchMode=yes -o ConnectTimeout=20 -o ServerAliveInterval=15 -o ServerAliveCountMax=2"
# What the configuration of a clone may hold for `factory ship`: what Git, `factory init` and an editor write into it and what
# neither names a program nor leads a push elsewhere. Every other key is refused, so an unknown one too.
PLAIN = re.compile(r"core\.(repositoryformatversion|filemode|bare|logallrefupdates|symlinks|ignorecase|precomposeunicode|longpaths"
                   r"|autocrlf|eol|safecrlf)|extensions\.(worktreeconfig|objectformat|refstorage|relativeworktrees)"
                   r"|remote\..+\.(url|fetch|pushurl)|branch\..+\.(remote|merge|rebase|vscode-merge-base)|user\.(name|email|signingkey)"
                   r"|gpg\.format|(commit|tag)\.gpgsign|pull\.(rebase|ff)|fetch\.prune|lfs\.repositoryformatversion")
# Allowed with this value and in the clone's own configuration only (issue #180). Git reads it to show a signature; it names no
# program, and `factory ship` judges its commit by the list of the head before, never by this file.
SIGNERS_SETTING = ("local", "gpg.ssh.allowedsignersfile", SIGNERS_PATH)
# The whole address, so that no part of it is read otherwise than Git reads it: `https://github.com:x@host/…` leads to `host`.
ON_GITHUB = re.compile(r"(?:https://(?:[\w.:%~+-]+@)?github\.com/|ssh://git@github\.com/|git@github\.com:)([\w.-]+/[\w.-]+?)(?:\.git)?/?",
                       re.ASCII | re.IGNORECASE)


class PublishError(Exception):
    """A step of publishing failed; the message says which and why, and what stays."""


class NotPlain(PublishError):
    """The configuration of the clone holds what a push of the owner must not follow."""


class PushEnded(PublishError):
    """The push was ended before it was done: whether the commit arrived is not known here."""


def _git(repo: Path | str, *args: str, interactive: bool = False) -> subprocess.CompletedProcess:
    # Interactive: ssh-keygen may ask the passphrase and Git the credentials; standard input stays with the terminal.
    return subprocess.run([program("git"), "-C", str(repo), *args], stdin=None if interactive else subprocess.DEVNULL,
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=dict(os.environ, LC_ALL="C"))


def _text(done: subprocess.CompletedProcess) -> str:
    return (done.stderr or done.stdout).decode("utf-8", errors="replace").strip()


def clone(name: str, folder: Path) -> None:
    """Clone the repository `owner/name` of GitHub into the folder; Git asks the terminal for credentials, never the factory.
    The first commit of an empty repository is made on main, whatever its account names a first branch."""
    done = _git(folder.parent, "clone", "--quiet", f"https://github.com/{name}.git", str(folder), interactive=True)
    if done.returncode == 0 and _git(folder, "rev-parse", "--verify", "--quiet", "HEAD").returncode != 0:
        done = _git(folder, "symbolic-ref", "HEAD", "refs/heads/main")
    if done.returncode != 0:
        raise PublishError(f"{name} could not be cloned into {folder}: {_text(done)}")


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


def push_commit(repo: Path | str, commit: str, branch: str, name: str, *, rehearse: bool = False,
                stop: Callable[[], bool] = lambda: False, until: float = float("inf")) -> None:
    """Push the commit as the head of the branch of `name` on GitHub, never by force. With `rehearse`, nothing is pushed.

    Both run under the same conditions, so that what stops the push is found by the rehearsal: a plain clone, no hook, no
    question to anybody, at most PUSH_LIMIT seconds and not beyond the moment `until` of `time.monotonic()`. Raises PushEnded when the
    time is over, or when `stop()` holds.
    """
    settings = require_plain_clone(repo, name)
    command, environment = _draft().git_call(
        repo, "push", "--no-verify", "--quiet", "--no-follow-tags", "--recurse-submodules=no", *(["--dry-run"] if rehearse else []),
        REMOTE, f"{commit}:refs/heads/{branch}", env=origin_protocols(), user_config=True)
    seconds = min(PUSH_LIMIT, until - time.monotonic())
    if seconds <= 0:
        raise PublishError(f"the push of {commit[:7]} to {branch} was not started: no time was left for it")
    try:
        done = bounded_run.run(command, seconds, _unasked(environment, settings), stop)
    except bounded_run.Ended:
        raise PushEnded(f"the push of {commit[:7]} to {branch} was ended: "
                        + ("it was interrupted" if stop() else f"it was not done after {seconds:.0f} seconds")) from None
    except OSError as exc:
        raise PublishError(f"the push of {commit[:7]} to {branch} could not be started: {exc}") from None
    if done.returncode != 0:
        raise PublishError(f"the push of {commit[:7]} to {branch} was refused: {_text(done)}")


def _unasked(environment: dict[str, str], settings: list[tuple[str, str, str]]) -> dict[str, str]:
    """The environment in which neither Git, a credential helper nor ssh can ask anybody (GIT_TERMINAL_PROMPT=0 is set)."""
    own = [value for _, key, value in settings if key == "core.sshcommand"]
    ssh = environment.get("GIT_SSH_COMMAND") or "".join(own[-1:]) or shlex.quote(environment.get("GIT_SSH") or "ssh")
    try:
        program = re.split(r"[\\/]", shlex.split(ssh)[0])[-1].lower()
    except (ValueError, IndexError):
        program = ""
    if program in ("ssh", "ssh.exe"):          # another program, such as plink, takes other options: the limit bounds it
        ssh = f"{ssh} {SSH_UNASKED}"
    # an empty GIT_ASKPASS: Git looks for no other program that asks
    return dict(environment, GIT_ASKPASS="", GCM_INTERACTIVE="never", GIT_SSH_COMMAND=ssh)


def require_plain_clone(repo: Path | str, name: str) -> list[tuple[str, str, str]]:
    """Raises NotPlain unless the clone's own configuration is PLAIN and its origin is `name` on GitHub and nothing else.

    A push has the credentials of the owner, so the clone may not name a program for it or lead it elsewhere. The message
    names keys, never a value, and leaves out a password inside a key. Returns every setting as scope, key and value; the
    configuration of the user and of the machine is the owner's and may hold anything.
    """
    done = _draft()._git(repo, "config", "--show-scope", "--includes", "--null", "--list", user_config=True)
    if done.returncode != 0:
        raise PublishError(f"the configuration of Git could not be read: {_text(done)}")
    fields = done.stdout.decode("utf-8", errors="backslashreplace").split("\0")
    settings = [(scope, *entry.partition("\n")[::2]) for scope, entry in zip(fields[::2], fields[1::2])]

    def values(wanted: str) -> list[str]:
        return [value for _, key, value in settings if key == wanted]
    refused = {key for scope, key, value in settings if scope in ("local", "worktree") and (scope, key, value) != SIGNERS_SETTING and
               (not PLAIN.fullmatch(key) or key.endswith(".pushurl") and values(key) != values(key.removesuffix("pushurl") + "url"))}
    if refused:
        shown = ", ".join(sorted(re.sub(r"//[^/]*@", "//…@", key) for key in refused))
        raise NotPlain(f"the configuration of the clone sets {shown}, which could name a program for a push with your credentials "
                       "or lead it elsewhere")
    urls = values(f"remote.{REMOTE}.url")
    if len(urls) != 1 or not _is_origin(urls[0], name):
        raise NotPlain(f"the remote {REMOTE} of the clone must have one address, the one of {name} on GitHub by https or ssh")
    return settings


def _is_origin(url: str, name: str) -> bool:
    """Whether the address is the one of this repository on GitHub. The tests replace it, and PROTOCOLS, for their folders."""
    found = ON_GITHUB.fullmatch(url)
    return found is not None and found[1].lower() == name.lower()


def origin_protocols() -> dict[str, str]:
    """The variable that keeps Git to these protocols, whatever a configuration allows: `ext::` would run a program."""
    return {"GIT_ALLOW_PROTOCOL": PROTOCOLS}


def _draft():
    from factory import draft                  # late: it reads modules of the application, which read this one
    return draft


def forward(repo: Path | str, commit: str, name: str) -> None:
    """Move the branch that is checked out, and its files, forward to the commit. No hook and no filter of the clone runs."""
    require_plain_clone(repo, name)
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
            + "\nMerge it and bring the clone up to date. cmd and PowerShell:\n\n```\nfactory merge owner NUMBER\ngit switch main\ngit pull\n```\n")
    return github.create_pull_request(branch, "main", "Set up the factory", body)
