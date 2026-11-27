"""What the scripts of the owner share: how the project repository and its repository on GitHub are named.

Every script runs in the environment of the factory. The project repository is
the working directory unless `--repo-dir` names it; its name on GitHub is
`--repo owner/name`, or is read from the remote `origin` of that folder.
Nothing here reads a key: a key is only ever a path that a script passes on.
"""

import argparse
import re
import subprocess
from pathlib import Path

REMOTE = re.compile(r"github\.com[:/]+([\w.-]+/[\w.-]+?)(?:\.git)?/?$")


def name_from_remote(url: str) -> str:
    """`owner/name` from the address of a remote on GitHub. Raises ValueError for any other address."""
    match = REMOTE.search(url.strip())
    if not match:
        raise ValueError(f"{url.strip()!r} is not the address of a repository on GitHub")
    return match.group(1)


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
