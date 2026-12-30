"""Where the project, the keys and `gh` are (command-line.md, section 3).

None of it is secret: a key is only ever a path that is passed on. The first
found wins: an option of the command, then an environment variable, then the
file `.factory/config.toml` in the home folder of the user (paths only, and
the list `assistant_projects`, proposed with RC-009, and the tables
`[roles.<role>]` with the model, the provider and the credential name of a
role, proposed with RC-016, and with ADR-0029 `manager_model`, the model of the two managers,
`projects_folder`, where `factory project create` clones a new project, and the list `session_actions`;
the name of a credential is a variable or a path, never the key itself).

The project has one source more, between the variable and the file: the
working directory, if it is a project of the factory. A file in the home
folder must not move a command that is typed inside one project to another
one. Every call says which project it works on and where that came from.

A process that `factory serve` runs, and the server itself, carry the marker
FACTORY_NO_HUMAN_KEY=1: there the human key has no source at all (SR-055).
"""

from __future__ import annotations

import os
import re
import subprocess
import tomllib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from factory.application.errors import Environment, Usage, action
from factory.programs import program

# name in the configuration -> environment variable
VARIABLES = {"project": "FACTORY_PROJECT", "human_key": "FACTORY_HUMAN_KEY",
             "recording_key": "FACTORY_RECORDING_KEY", "gh": "FACTORY_GH"}
# Set by `factory serve` for itself and every process it starts: no human key is resolved there (SR-055, ADR-0022).
NO_HUMAN_KEY = "FACTORY_NO_HUMAN_KEY"
# The projects that are not open and that the owner lets the assistant of the command center answer for (SR-046, proposed).
ASSISTANT_PROJECTS = "assistant_projects"
# The model access of a role of the team (ADR-0020, point 5, proposed): one table per role, names only.
# The model of the two managers (ADR-0029, point 6); without it the model of the assistant.
MANAGER_MODEL = "manager_model"
PROJECTS_FOLDER = "projects_folder"
# The actions the owner lets the command center do in a session although no policy of a project can list them (SR-058).
SESSION_ACTIONS, PROJECT_CREATE = "session_actions", "project-create"
ROLES = "roles"
ROLE_SETTINGS = ("model", "provider", "credential")
LIMIT, LIMIT_SETTINGS = "limit", ("input_tokens", "output_tokens", "cost_usd")     # of the General Manager (RC-017, ADR-0021, point 6)
REMOTE = re.compile(r"github\.com[:/]+([\w.-]+/[\w.-]+?)(?:\.git)?/?$")


def config_file() -> Path:
    """`%USERPROFILE%\\.factory\\config.toml`; the home folder of the user where that variable is not set."""
    return Path(os.environ.get("USERPROFILE") or Path.home()) / ".factory" / "config.toml"


def read_file(path: Path | None = None) -> dict[str, Any]:
    """The paths of the configuration file and its list of projects for the assistant; empty if there is none.
    Refuses a file that holds anything else."""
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
        if name == ASSISTANT_PROJECTS and isinstance(value, list) and all(isinstance(one, str) for one in value):
            continue
        if name == ROLES and _roles_tables(value) or name in (MANAGER_MODEL, PROJECTS_FOLDER) and isinstance(value, str) and value.strip():
            continue
        if name == SESSION_ACTIONS and value in ([], [PROJECT_CREATE]):
            continue
        if name not in VARIABLES or not isinstance(value, str):
            raise Environment("config_unreadable",
                              f"the configuration file {path} holds {name!r}; it holds only the paths "
                              f"{', '.join(VARIABLES)}, each as text, the list {ASSISTANT_PROJECTS} of project identifiers, {MANAGER_MODEL} and {PROJECTS_FOLDER} as text, "
                              f"the list {SESSION_ACTIONS} with {PROJECT_CREATE} or nothing, "
                              f"and the tables [{ROLES}.<role>] with {', '.join(ROLE_SETTINGS)}, each as text, and {LIMIT} as a table "
                              f"of the numbers {', '.join(LIMIT_SETTINGS)}",
                              action(f"correct or remove {path}"))
    return found


def _roles_tables(value: Any) -> bool:
    """Whether `roles` holds only tables of the three settings of a role, each as text, and the limits of the General Manager as
    numbers: no team, nothing else (FR-185)."""
    return isinstance(value, dict) and all(
        isinstance(table, dict) and all(_role_setting(name, setting) for name, setting in table.items()) for table in value.values())


def _role_setting(name: str, setting: Any) -> bool:
    if name == LIMIT:
        return isinstance(setting, dict) and all(
            key in LIMIT_SETTINGS and isinstance(value, (int, float)) and not isinstance(value, bool) and value > 0 for key, value in setting.items())
    return name in ROLE_SETTINGS and isinstance(setting, str)


# where the project of a call came from, as the JSON form names it
OPTION, VARIABLE, WORKING_DIRECTORY, FILE = "--project", "FACTORY_PROJECT", "working directory", "configuration file"
PROJECT_SOURCES = (OPTION, VARIABLE, WORKING_DIRECTORY, FILE)
RECORDS_BRANCH = "factory-records"


def project_here(folder: Path | str = ".") -> Path | None:
    """The top folder of the project of the factory this folder lies in, or None.

    A project of the factory is a Git repository with a branch
    `factory-records`, local or on `origin` as it was fetched last. Nothing
    is asked of the remote.
    """
    def git(*args: str) -> subprocess.CompletedProcess:
        return subprocess.run([program("git"), "-C", str(folder), *args], stdin=subprocess.DEVNULL, capture_output=True, text=True)

    try:
        top = git("rev-parse", "--show-toplevel")
        if top.returncode != 0 or not top.stdout.strip():
            return None
        for ref in (f"refs/heads/{RECORDS_BRANCH}", f"refs/remotes/origin/{RECORDS_BRANCH}"):
            if git("rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}").returncode == 0:
                return Path(top.stdout.strip())
    except OSError:
        return None
    return None


@dataclass(frozen=True)
class Config:
    project: Path
    project_source: str                 # one of PROJECT_SOURCES
    project_option: str | None          # the project as the owner typed it with --project, for "Next:"
    human_key: str | None
    recording_key: str | None
    gh: str | None
    repo: str | None                    # owner/name, if the owner named it
    roles: dict[str, dict[str, Any]] = field(default_factory=dict)     # [roles.<role>] of the file: model, provider, credential name, limit
    projects_folder: str | None = None
    session_actions: tuple[str, ...] = ()

    def project_line(self) -> str:
        """The first line of every output: the project, and where it came from."""
        where = {OPTION: "--project", VARIABLE: "FACTORY_PROJECT", WORKING_DIRECTORY: "the working directory",
                 FILE: f"the configuration file {config_file()}"}[self.project_source]
        return f"project: {self.project_folder()} ({where})"

    def project_folder(self) -> str:
        try:
            return str(self.project.resolve())
        except OSError:
            return str(self.project)

    def key(self, role: str) -> str:
        """The path of the human or the recording key. Stops with exit 3 if none is configured or the file is missing."""
        path = self.human_key if role == "human" else self.recording_key
        option, variable = f"--{role}-key", VARIABLES[f"{role}_key"]
        if not path and role == "human" and os.environ.get(NO_HUMAN_KEY) == "1":
            raise Environment("key_not_configured", f"this process runs under factory serve ({NO_HUMAN_KEY}=1), where the human key "
                              "is never used; nothing was signed", action("run this command yourself, in your terminal"))
        if not path:
            raise Environment("key_not_configured", f"no path of the {role} key: give {option}, or set {variable}",
                              action(f"set {variable} to the path of the {role} key"))
        if not Path(path).is_file():
            raise Environment("key_missing", f"the {role} key file {path} does not exist",
                              action(f"set {variable} to the path of the {role} key"))
        return path


def load(options) -> Config:
    """The configuration of one call: options first, then the environment, then the file.

    The project: `--project`, then FACTORY_PROJECT, then the working directory
    if it is a project of the factory, then the file. If none of them names
    one, it is the working directory, and the command says what it lacks.
    A subcommand whose parser sets `project_from_file` to False (`init`, which
    sets up a folder that is no project yet) never takes it from the file.
    """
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
    option = getattr(options, "project", None)
    if option:
        project, source = Path(option), OPTION
    elif os.environ.get(VARIABLES["project"]):
        project, source = Path(os.environ[VARIABLES["project"]]), VARIABLE
    else:
        here = project_here()
        if from_file is None:
            from_file = read_file()
        if here is not None:
            project, source = here, WORKING_DIRECTORY
        elif from_file.get("project") and getattr(options, "project_from_file", True):
            project, source = Path(from_file["project"]), FILE
        else:
            project, source = Path("."), WORKING_DIRECTORY
    if from_file is None:
        from_file = read_file()
    if getattr(options, "without_keys", False):          # the managers hold no path of a key and no GitHub login (SR-054, SR-060)
        return Config(project, source, option, human_key=None, recording_key=None, gh=None, repo=repo)
    human_key = None if os.environ.get(NO_HUMAN_KEY) == "1" else value("human_key")     # SR-055: none under factory serve
    return Config(project=project, project_source=source, project_option=option,
                  human_key=human_key, recording_key=value("recording_key"), gh=value("gh"), repo=repo,
                  roles=from_file.get(ROLES, {}), projects_folder=from_file.get(PROJECTS_FOLDER),
                  session_actions=tuple(from_file.get(SESSION_ACTIONS, ())))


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
    shown = subprocess.run([program("git"), "-C", str(project), "remote", "get-url", "origin"], stdin=subprocess.DEVNULL,
                           capture_output=True, text=True)
    if shown.returncode != 0:
        raise Environment("project_without_remote", f"{project} has no remote origin",
                          action("add the remote origin of the project, or name the repository with --repo owner/name"))
    try:
        return name_from_remote(shown.stdout)
    except ValueError as exc:
        raise Environment("project_without_remote", f"{exc}",
                          action("name the repository with --repo owner/name")) from None
