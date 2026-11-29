"""Where the project, the keys and `gh` are (command-line.md, section 3).

None of it is secret: a key is only ever a path that is passed on. The first
found wins: an option of the command, then an environment variable, then the
file `.factory/config.toml` in the home folder of the user (paths only).
"""

from __future__ import annotations

import os
import re
import subprocess
import tomllib
from dataclasses import dataclass
from pathlib import Path

from factory.cli.errors import Environment, Usage, action

# name in the configuration -> environment variable
VARIABLES = {"project": "FACTORY_PROJECT", "human_key": "FACTORY_HUMAN_KEY",
             "recording_key": "FACTORY_RECORDING_KEY", "gh": "FACTORY_GH"}
REMOTE = re.compile(r"github\.com[:/]+([\w.-]+/[\w.-]+?)(?:\.git)?/?$")


def config_file() -> Path:
    """`%USERPROFILE%\\.factory\\config.toml`; the home folder of the user where that variable is not set."""
    return Path(os.environ.get("USERPROFILE") or Path.home()) / ".factory" / "config.toml"


def read_file(path: Path | None = None) -> dict[str, str]:
    """The paths of the configuration file; empty if there is none. Refuses a file that holds anything else."""
    path = path or config_file()
    try:
        content = path.read_bytes()
    except OSError:
        return {}
    try:
        found = tomllib.loads(content.decode("utf-8"))
    except (tomllib.TOMLDecodeError, UnicodeDecodeError) as exc:
        raise Environment("config_unreadable", f"the configuration file {path} cannot be read: {type(exc).__name__}",
                          action(f"correct or remove {path}")) from None
    for name, value in found.items():
        if name not in VARIABLES or not isinstance(value, str):
            raise Environment("config_unreadable",
                              f"the configuration file {path} holds {name!r}; it holds only the paths "
                              f"{', '.join(VARIABLES)}, each as text",
                              action(f"correct or remove {path}"))
    return found


@dataclass(frozen=True)
class Config:
    project: Path
    project_option: str | None          # the project as the owner typed it with --project, for "Next:"
    human_key: str | None
    recording_key: str | None
    gh: str | None
    repo: str | None                    # owner/name, if the owner named it

    def key(self, role: str) -> str:
        """The path of the human or the recording key. Stops with exit 3 if none is configured or the file is missing."""
        path = self.human_key if role == "human" else self.recording_key
        option, variable = f"--{role}-key", VARIABLES[f"{role}_key"]
        if not path:
            raise Environment("key_not_configured", f"no path of the {role} key: give {option}, or set {variable}",
                              action(f"set {variable} to the path of the {role} key"))
        if not Path(path).is_file():
            raise Environment("key_missing", f"the {role} key file {path} does not exist",
                              action(f"set {variable} to the path of the {role} key"))
        return path


def load(options) -> Config:
    """The configuration of one call: options first, then the environment, then the file."""
    from_file = None

    def value(name: str) -> str | None:
        nonlocal from_file
        given = getattr(options, name, None)
        if given:
            return given
        if os.environ.get(VARIABLES[name]):
            return os.environ[VARIABLES[name]]
        if from_file is None:
            from_file = read_file()
        return from_file.get(name) or None

    repo = getattr(options, "repo", None)
    if repo and not re.fullmatch(r"[\w.-]+/[\w.-]+", repo):
        raise Usage("repository_malformed", f"{repo!r} is not a repository of the form owner/name")
    return Config(project=Path(value("project") or "."), project_option=getattr(options, "project", None),
                  human_key=value("human_key"), recording_key=value("recording_key"), gh=value("gh"), repo=repo)


def name_from_remote(url: str) -> str:
    """`owner/name` from the address of a remote on GitHub. Raises ValueError for any other address."""
    match = REMOTE.search(url.strip())
    if not match:
        raise ValueError(f"{url.strip()!r} is not the address of a repository on GitHub")
    return match.group(1)


def repository_name(project: Path | str, given: str | None = None) -> str:
    """The name on GitHub: the one given, or the one of the remote `origin` of the project repository."""
    if given:
        return given
    shown = subprocess.run(["git", "-C", str(project), "remote", "get-url", "origin"], stdin=subprocess.DEVNULL,
                           capture_output=True, text=True)
    if shown.returncode != 0:
        raise Environment("project_without_remote", f"{project} has no remote origin",
                          action("add the remote origin of the project, or name the repository with --repo owner/name"))
    try:
        return name_from_remote(shown.stdout)
    except ValueError as exc:
        raise Environment("project_without_remote", f"{exc}",
                          action("name the repository with --repo owner/name")) from None
