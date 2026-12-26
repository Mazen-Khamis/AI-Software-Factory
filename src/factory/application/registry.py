"""The registry of the projects of the human: paths of local clones, in the state of the human (FR-177, SR-050; RC-012).

`%USERPROFILE%\\.factory\\projects.toml`, beside the configuration file, holds
`[[project]]` tables with the one key `folder` and nothing else: no identifier,
no key, no setting. The identifier, the repository and the confidentiality of
a project are read from its clone each time it is asked for, so the registry
can never disagree with the project. Nothing here deletes anything on disk or
on GitHub: `remove` forgets a path.
"""

from __future__ import annotations

import json
import tomllib
from pathlib import Path
from typing import Any

from factory import local_cache, shell
from factory.application import guard, views
from factory.application.config import config_file, repository_name
from factory.application.errors import CommandError, Environment, Refused, action
from factory.status import ArtifactError, read_frame

KEY = "folder"                                  # the one key of a [[project]] table
SOURCE = "registry"                             # where the command center found a project of the registry


def registry_file() -> Path:
    return config_file().with_name("projects.toml")


def read(path: Path | None = None) -> list[Path]:
    """The registered folders in their order; empty if there is no file. Refuses a file that holds anything else."""
    path = path or registry_file()
    try:
        content = path.read_bytes()
    except OSError:
        return []
    try:
        found = tomllib.loads(content.decode("utf-8"))
    except (tomllib.TOMLDecodeError, UnicodeDecodeError) as exc:
        raise Environment("registry_unreadable", f"the registry {path} cannot be read: {type(exc).__name__}",
                          action(f"correct or remove {path}")) from None
    entries = found.pop("project", [])
    well_formed = isinstance(entries, list) and all(
        isinstance(entry, dict) and set(entry) == {KEY} and isinstance(entry[KEY], str) for entry in entries)
    if found or not well_formed:
        raise Environment("registry_unreadable", f"the registry {path} holds something other than [[project]] tables with the "
                          f"one key {KEY}; it holds the paths of local clones and nothing else", action(f"correct or remove {path}"))
    return [Path(entry[KEY]) for entry in entries]


def write(folders: list[Path], path: Path | None = None) -> None:
    """Write the registry in one step: paths and nothing else."""
    path = path or registry_file()
    text = "".join(f"[[project]]\n{KEY} = {json.dumps(str(folder))}\n\n" for folder in folders)
    try:
        local_cache.write_in_one_step(path, text)
    except OSError as exc:
        raise Environment("registry_not_writable", f"the registry {path} cannot be written: {exc}",
                          action("close the program that holds the file, or free the folder, and run the command again")) from None


def same_folder(one: Path, other: Path) -> bool:
    try:
        return one.resolve() == other.resolve()
    except OSError:
        return False


def describe(folder: Path) -> dict[str, Any]:
    """What a registered project is, read from its clone: identifier, repository, confidentiality, folder.

    The local part of `factory doctor`: a Git repository with the branch
    `factory-records` and a frame that conforms at the head of the default
    branch. Raises Refused for anything else, and for the clone of the factory
    itself, which is not a project of the factory.
    """
    if same_folder(folder, guard.FACTORY):
        raise Refused("factory_itself", f"{folder} is the clone of the factory, which is not a project of the factory")
    try:
        head = views.default_head(folder)
        frame = read_frame(folder, head)
    except ArtifactError as exc:
        raise Refused("not_a_project", f"{folder} is not a project the factory can read: {exc}",
                      action(f"set the project up, in its folder: {shell.in_words('factory init')}, or name another folder")) from None
    except Environment as exc:
        raise Refused("not_a_project", f"{folder} is not a project the factory can read: {exc.text}", exc.next) from None
    try:
        repository = repository_name(folder)
    except CommandError:
        repository = None
    return {"id": frame["project"], "repository": repository, "confidentiality": frame["confidentiality"],
            "folder": str(folder.resolve())}


def entries(folders: list[Path]) -> list[dict[str, Any]]:
    """Every registered folder with what its clone says, or with the reason it cannot be read; nothing stops the list."""
    rows = []
    for folder in folders:
        try:
            rows.append({**describe(folder), "readable": True, "error": None})
        except CommandError as exc:
            rows.append({"id": None, "repository": None, "confidentiality": None, "folder": str(folder), "readable": False,
                         "error": exc.text})
    return rows
