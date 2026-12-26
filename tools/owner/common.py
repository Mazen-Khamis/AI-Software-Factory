"""What the scripts of the owner share: how the project repository and its repository on GitHub are named.

Every script runs in the environment of the factory. The project repository is
the working directory unless `--repo-dir` names it; its name on GitHub is
`--repo owner/name`, or is read from the remote `origin` of that folder.
Nothing here reads a key: a key is only ever a path that a script passes on.

A script that takes a key runs the code of the checkout it lies in. It calls
`require_released_checkout` first and stops unless that checkout is on the
branch `main` with nothing uncommitted, and the package `factory` it would
import is the one of that checkout (finding of 28 Nov 2026: a script of the
owner ran the uncommitted code of a work branch).
"""

import argparse
import os
import re
import subprocess
from pathlib import Path

FACTORY = Path(__file__).resolve().parents[2]      # the checkout of the factory this script lies in
RELEASED_BRANCH = "main"


def name_from_remote(url: str) -> str:
    """`owner/name` from the address of a remote on GitHub. Raises ValueError for any other address.

    The function of `factory.application.config`, which the command `factory` uses as well.
    """
    from factory.application.config import name_from_remote as read
    return read(url)


def repository_name(repo_dir: Path | str, given: str | None = None) -> str:
    """The name on GitHub: the one given, or the one of the remote `origin` of the project repository."""
    if given:
        return given
    shown = subprocess.run(["git", "-C", str(repo_dir), "remote", "get-url", "origin"], capture_output=True, text=True)
    if shown.returncode != 0:
        raise SystemExit(f"{repo_dir} has no remote origin; name the repository with --repo owner/name")
    try:
        return name_from_remote(shown.stdout)
    except ValueError as exc:
        raise SystemExit(f"{exc}; name the repository with --repo owner/name") from None


def checkout_problem(folder: Path | str | None = None) -> str | None:
    """Why the scripts of the owner must not run from this checkout of the factory, or None.

    Allowed is only: the top folder of a Git repository, on the branch `main`
    (a detached HEAD is refused, also one at the commit of `main`), with no
    change that is not committed and no file Git does not know. Ignored
    files do not count.
    """
    folder = Path(folder) if folder is not None else FACTORY

    def git(*args: str, env: dict[str, str] | None = None) -> subprocess.CompletedProcess:
        return subprocess.run(["git", "-C", str(folder), *args], stdin=subprocess.DEVNULL, capture_output=True, env=env,
                              encoding="utf-8", errors="replace")

    try:
        top = git("rev-parse", "--show-toplevel")
        if top.returncode != 0 or Path(top.stdout.strip()).resolve() != folder.resolve():
            return "it is not the top folder of a Git repository"
        branch = git("symbolic-ref", "--short", "-q", "HEAD")
        if branch.returncode != 0:
            return "it is on no branch (detached HEAD)"
        if branch.stdout.strip() != RELEASED_BRANCH:
            return f"it is on the branch {branch.stdout.strip()!r}, not on {RELEASED_BRANCH}"
        listed = git("config", "--show-scope", "--null", "--list")
        if listed.returncode != 0:
            return "its Git configuration could not be read"
        # no index is written, and no fsmonitor command and no filter of the clone is asked: none runs or answers for it
        status = git("--no-optional-locks", "-c", "core.fsmonitor=false", "status", "--porcelain", "--untracked-files=all",
                     env=_without_filters_of_the_clone(listed.stdout))
        if status.returncode != 0:
            return "git status failed"
        changed = [line[3:] for line in status.stdout.splitlines() if line.strip()]
    except OSError as exc:
        return f"git could not be run ({type(exc).__name__})"
    if changed:
        more = f" and {len(changed) - 3} more" if len(changed) > 3 else ""
        return f"it has changes that are not committed: {', '.join(changed[:3])}{more}"
    return None


def _without_filters_of_the_clone(listed: str) -> dict[str, str]:
    """The environment in which each `filter.*` setting of the clone has the value of the owner's own configuration, as for
    Git LFS, or an empty one. In variables and not with `-c`, which would cut a name that holds "="."""
    fields = listed.split("\0")
    own, of_the_clone = {}, set()
    for scope, entry in zip(fields[::2], fields[1::2]):
        key, given, value = entry.partition("\n")
        if key.startswith("filter.") and scope in ("local", "worktree"):
            of_the_clone.add(key)
        elif key.startswith("filter."):
            own[key] = value if given else "true"                          # a key without a value is a true one
    environment = dict(os.environ)
    first = int(environment.get("GIT_CONFIG_COUNT") or 0)
    for number, key in enumerate(sorted(of_the_clone), first):
        environment.update({f"GIT_CONFIG_KEY_{number}": key, f"GIT_CONFIG_VALUE_{number}": own.get(key, "")})
    environment["GIT_CONFIG_COUNT"] = str(first + len(of_the_clone))
    return environment


def package_problem(folder: Path | str | None = None) -> str | None:
    """Why the package `factory` of this Python environment is not the one of this checkout, or None."""
    folder = Path(folder) if folder is not None else FACTORY
    try:
        import factory
        imported = Path(next(iter(factory.__path__))).resolve()
    except Exception as exc:                            # not installed, or installed in a form without a folder
        return f"the package factory cannot be found ({type(exc).__name__})"
    expected = (folder / "src" / "factory").resolve()
    if imported != expected:
        return f"this Python environment takes the package factory from {imported}, not from {expected}"
    return None


def require_released_checkout(folder: Path | str | None = None) -> None:
    """End the script unless it runs from a clean checkout of `main` and imports the factory of that checkout."""
    folder = Path(folder) if folder is not None else FACTORY
    problem = checkout_problem(folder) or package_problem(folder)
    if problem:
        raise SystemExit(f"REFUSED: the factory checkout {folder}: {problem}.\n"
                         f"The scripts of the owner run only from a clean checkout of {RELEASED_BRANCH}. Nothing was done.")


def parser(description: str) -> argparse.ArgumentParser:
    """An argument parser with the option every script of the owner has."""
    made = argparse.ArgumentParser(description=description, formatter_class=argparse.RawDescriptionHelpFormatter)
    made.add_argument("--repo-dir", default=".", metavar="FOLDER",
                      help="the local clone of the project repository (default: the working directory)")
    return made


def run_identifier(text: str) -> str:
    if not re.fullmatch(r"RUN-\d{8}T\d{6}Z-[0-9a-f]{6}", text):
        raise argparse.ArgumentTypeError(f"{text!r} is not the identifier of a run (RUN-…)")
    return text


def blocker_identifier(text: str) -> str:
    if not re.fullmatch(r"BLK-\d{8}T\d{6}Z-[0-9a-f]{6}", text):
        raise argparse.ArgumentTypeError(f"{text!r} is not the identifier of a blocker (BLK-…)")
    return text
