"""A project that does not exist yet (FR-200, SR-058): what the person asked for, and what is there of it.

`looked_at` reads everything that would stop a step of `factory project create`, before the first one. One file per name in the
state of the human says which repository the command made; a repository or a folder of that name which it did not make is
refused, never taken over.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any

from factory import local_cache, project_init, project_setup, shell
from factory.adapters import adapter_names
from factory.application import registry, seams, setup
from factory.application.config import OPTION, PROJECTS_FOLDER, Config, config_file
from factory.application.context import Context
from factory.application.errors import Environment, Refused, Usage, action, command
from factory.merge_rule import GitHubError

OPEN = "open"
GITHUB_DESCRIPTION = 350                        # characters GitHub takes; the README holds the whole text


@dataclass(frozen=True)
class Wish:
    """What the person typed, checked."""
    name: str
    description: str
    confidentiality: str
    agent: str | None = None

    @property
    def private(self) -> bool:
        return self.confidentiality != OPEN

    @property
    def body(self) -> dict[str, Any]:
        """What GitHub is asked to create."""
        return {"name": self.name, "description": self.description[:GITHUB_DESCRIPTION].rstrip(), "private": self.private}

    @property
    def command(self) -> str:
        """The command for the terminal. No double quote gets through cmd inside an argument, so there it is a single one."""
        text = self.description.replace('"', "'") if shell.WINDOWS else self.description
        agent = f" --agent {self.agent}" if self.agent else ""
        return shell.line(f"factory project create {self.name} --confidentiality {self.confidentiality}{agent}") + f" --description={shell.quoted(text)}"


@dataclass
class Making:
    """The project while it is made: where it belongs, and the repository once GitHub has it."""
    context: Context
    wish: Wish
    name: str                                   # owner/name on GitHub
    folder: Path
    repository: dict[str, Any] | None = None

    @property
    def github(self):
        return seams.github_of(self.name, self.context.config.gh)

    @property
    def visibility(self) -> str:
        return "private" if self.wish.private else "public"


def config_of(context: Context, folder: Path, name: str | None = None) -> Config:
    """The configuration of this call, for one project."""
    return replace(context.config, project=folder, project_source=OPTION, project_option=str(folder), repo=name)


def looked_at(context: Context, wish: Wish) -> Making:
    """Everything that would stop a later step, looked at before the first one. Reads only."""
    folder = _projects_folder(context) / wish.name
    human, recording = (setup._public_key(context.config.key(role)) for role in ("human", "recording"))
    if not human or not recording:
        raise Environment("public_key_missing", "the public half of the human or of the recording key was not found: the path of the key, with .pub")
    try:
        project_setup.project_files(wish.name, human, recording, agent=agent_of(wish), confidentiality=wish.confidentiality)
    except ValueError as exc:
        raise Refused("project_not_possible", f"{exc}; nothing was created") from None
    registered = next((row["folder"] for row in registry.entries(registry.read()) if row["id"] == wish.name), None)
    if registered:
        raise Refused("name_registered", f"a project named {wish.name} is registered already: {registered}; nothing was created",
                      action("choose another name"))
    login = seams.github_of(f"owner/{wish.name}", context.config.gh).account()["login"]
    making = Making(context, wish, f"{login}/{wish.name}", folder)
    if human.split()[1] not in {entry["key"].split()[1] for entry in making.github.signing_keys(login)}:
        raise Refused("signing_key_not_on_github", f"the human key is no SSH signing key of the GitHub account {login}; nothing was created",
                      command(shell.line("gh ssh-key add --type signing", f"{os.path.abspath(context.config.human_key)}.pub")))
    making.repository = _own_repository(making)
    if making.repository and making.repository["private"] != wish.private:
        raise Refused("another_visibility", f"the repository {making.name} from an attempt before is no {making.visibility} one, as {wish.confidentiality} needs; "
                      "nothing was changed", action("name the confidentiality of the first attempt, or choose another name"))
    _require_own_folder(making)
    return making


def _projects_folder(context: Context) -> Path:
    given = context.config.projects_folder
    if not given or not Path(given).is_absolute() or not Path(given).is_dir():
        found = f"names {given}, which is no folder with its full path" if given else "does not say where new projects are cloned"
        raise Environment("projects_folder_missing", f"the configuration file {config_file()} {found}; nothing was created",
                          action(f"write {PROJECTS_FOLDER} = '<full path of an existing folder>' into {config_file()}, above the first line in [ ]"))
    return Path(given)


def agent_of(wish: Wish) -> str:
    """The adapter for the frame: the one named, else the only one there is beside the one of the tests."""
    known = [name for name in adapter_names() if name != seams.TEST_ADAPTER]
    if not wish.agent and len(known) != 1:
        raise Usage("agent_missing", f"name the adapter of the project with --agent: {', '.join(known)}")
    return wish.agent or known[0]


def _own_repository(making: Making) -> dict[str, Any] | None:
    """The repository of this name if this command made it, None if there is none. Any other one is refused.

    GitHub's number of the repository decides. Where the answer to its creation was lost, the note has no number: then it is
    the one asked for if it is empty and has the description and the visibility asked for; GitHub had none of the name before.
    """
    try:
        found = making.github.repository()
    except GitHubError as exc:
        if "HTTP 404" in str(exc):
            return None
        raise
    note = _note(making.wish.name)
    if note.get("repository") == making.name:
        if note["id"] == found["id"]:
            return found
        if note["id"] is None and (found["description"], found["private"]) == (note["description"], note["private"]) and not making.github.branches():
            write_note(making, found["id"])
            return found
    raise Refused("repository_taken", f"GitHub has a repository {making.name} that this command did not make; it was left as it is and nothing was created",
                  action("choose another name; or clone that repository yourself and set it up with " + shell.in_words("factory init")))


def _require_own_folder(making: Making) -> None:
    """Raises Refused if something of this name lies in the projects folder that is no clone of the repository made here."""
    if not os.path.lexists(making.folder) or making.repository is not None and _is_the_clone(making):
        return
    raise Refused("folder_taken", f"{making.folder} exists and is no clone this command made; it was left as it is and nothing was created",
                  action("choose another name, or move that folder away yourself"))


def _is_the_clone(making: Making) -> bool:
    clone = project_init.observe_clone(making.folder)
    return clone.is_repository and registry.same_folder(Path(clone.folder), making.folder) and (clone.repository or "").lower() == making.name.lower()


def _note_file(name: str) -> Path:
    return config_file().parent / "created-projects" / f"{name}.json"


def _note(name: str) -> dict[str, Any]:
    """Which repository this command asked for under the name; empty if none, or if the file cannot be read."""
    try:
        found = json.loads(local_cache.read_text(_note_file(name)))
    except (OSError, ValueError):
        return {}
    return found if isinstance(found, dict) and {"repository", "id", "description", "private"} <= set(found) else {}


def write_note(making: Making, number: int | None) -> None:
    """`number` is GitHub's own of the repository, None as long as GitHub has not answered."""
    file, body = _note_file(making.wish.name), making.wish.body
    try:
        local_cache.write_in_one_step(file, json.dumps(
            {"repository": making.name, "id": number, "description": body["description"], "private": body["private"]}))
    except OSError as exc:
        raise Environment("note_not_writable", f"{file}, which says that this command made the repository, cannot be written: {exc}") from None
