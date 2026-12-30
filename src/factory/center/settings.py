"""The settings of the workspace (FR-204): every connection with its state and the step that fixes it, as `factory doctor` sees it.

`factory doctor` runs in a process of its own, so no request waits for it: a request gets the last answer at once, and one that is
missing, older than KEPT or asked for with `refresh` starts a new look, one at a time. The end of a look is a change of the
picture, so an open page reads again (IR-026).

GitHub is asked only for a project whose session this server was started with and that is still open; otherwise doctor runs with
`--local`, because a reading route makes no call of GitHub (IR-025). No key is passed on: whether the variable of the assistant
is set is told with a word in its place, and the human key is not visible here (SR-055).
"""

from __future__ import annotations

import json
import os
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

from factory import shell
from factory.application import parts, registry, setup, views
from factory.application.config import PROJECTS_FOLDER, read_file
from factory.application.errors import CommandError
from factory.center import adapters, carry_on, resources
from factory.model_access import KEY_VARIABLE
from factory.status import ArtifactError, read_frame

RESOURCE = "settings"
KEPT = 300.0                                    # seconds an answer of doctor is shown before the next request looks again
AT_LEAST = 15.0                                 # seconds between two looks, however often the page asks for one
TIMEOUT = 120.0                                 # seconds one doctor may take
RECORDING = "FACTORY_RECORDING_KEY"
OF_DOCTOR = {"machine": "machine", "github": "github", "key": "keys", "model": "models", "project": "projects", "shipped": "projects",
             "verification": "verification"}    # what a check is about -> the part it stands in
OF_A_PROJECT = ("project", "shipped", "verification")
NOT_YET = "the first look at the environment runs now; the answer appears here"
ONLY_IN_A_SESSION = "not asked: this server asks GitHub only while a session it was started with is open; factory doctor in the terminal asks it"


@dataclass(frozen=True)
class Look:
    """What doctor said last for one project."""
    at: str
    clock: float
    asked_github: bool
    checks: list[dict[str, Any]] | None
    problem: str | None


def environment() -> dict[str, str]:
    """The environment of the process of doctor: that of every process of the core, with the path of the recording key, whose file
    doctor looks for, and with a word where the assistant's key is set."""
    held = {RECORDING: os.environ.get(RECORDING), KEY_VARIABLE: "set" if os.environ.get(KEY_VARIABLE) else None}
    return {**adapters.core_environment(), **{name: value for name, value in held.items() if value}}


class Settings:
    """The connections of one server, and the last look at them."""

    def __init__(self, adapter: Any, sessions: Callable[[], list[Path]], core: carry_on.Core | None = None,
                 clock: Callable[[], float] = time.monotonic) -> None:
        self._adapter, self._sessions, self._core, self._clock = adapter, sessions, core or carry_on.Core(TIMEOUT, environment), clock
        self._looks: dict[Path | None, Look] = {}
        self._lock, self._thread, self._started = threading.Lock(), None, None

    def answer(self, refresh: bool = False) -> dict[str, Any]:
        """The resource as it is known now. It starts a look where one is due, and never waits for it."""
        folders, unreadable = self._folders()
        sessions = {folder: self._session(folder) for folder in folders}
        asks = {folder: folder in sessions and sessions[folder]["asks_github"] for folder in folders or [None]}
        self._look(asks, refresh)
        looks = {folder: self._looks.get(folder) for folder in asks}
        rows = [*_registry(folders, unreadable, one_project=self._one_project is not None), *_checks(looks), *_projects_folder(),
                *(row for folder in folders for row in (_coding_agent(folder), sessions[folder]["row"]))]
        data = {"connections": rows, "parts": _parts(rows, looks), "checked": self._checked(looks)}
        made = resources.envelope(RESOURCE, {"outcome": "done", "next": None, "error": None}, data)
        made["derived"]["commits"] = []
        return made

    def state(self) -> str:
        """When each look ended: the end of a look is a change of the picture."""
        with self._lock:
            return json.dumps(sorted(look.at for look in self._looks.values()))

    def stop(self) -> None:
        self._core.end()

    @property
    def _one_project(self) -> Path | None:
        return getattr(self._adapter, "project", None)

    def _folders(self) -> tuple[list[Path], str | None]:
        if self._one_project is not None:
            return [self._one_project], None
        try:
            return registry.read(), None
        except CommandError as exc:
            return [], exc.text

    def _session(self, folder: Path) -> dict[str, Any]:
        """Whether the session of the project is open, as `factory session status` says it, and whether GitHub may be asked."""
        found = self._adapter.run(folder, "session", "status")
        name = _name(folder)
        if found["outcome"] not in resources.ANSWERED:
            return {"row": _row("sessions", "session", "failed", found["error"]["text"], found["next"], name), "asks_github": False}
        if not found["data"]["open"]:
            return {"row": _row("sessions", "session", "off", "no session is open: an approval is given in the terminal",
                                {"command": "factory serve --session"}, name), "asks_github": False}
        text = f"open until {found['data']['valid_until']}, {found['data']['approvals_left']} approvals left"
        return {"row": _row("sessions", "session", "ok", text, None, name),
                "asks_github": any(registry.same_folder(folder, mine) for mine in self._sessions())}

    def _look(self, asks: dict[Path | None, bool], refresh: bool) -> None:
        """Starts a look at every project, unless one runs or none is due."""
        with self._lock:
            now, looks = self._clock(), [self._looks.get(folder) for folder in asks]
            due = any(look is None or now - look.clock > KEPT or look.asked_github != asks[folder] for folder, look in zip(asks, looks))
            soon = self._started is not None and now - self._started < AT_LEAST
            if self._running() or not (due or refresh) or soon and all(looks):
                return
            self._started = now
            self._thread = threading.Thread(target=self._ask_all, args=(asks,), name="settings", daemon=True)
            self._thread.start()

    def _ask_all(self, asks: dict[Path | None, bool]) -> None:
        for folder, github in asks.items():
            try:
                said = self._core.ask(folder, "doctor", *([] if github else ["--local"]))
            except OSError as exc:
                said = {"data": {}, "error": {"text": f"factory doctor could not be started: {exc}"}}
            checks = said["data"].get("checks")          # a failed check is an answer too
            look = Look(resources.now(), self._clock(), github, checks, None if checks else (said["error"] or {}).get("text") or "doctor gave no answer")
            with self._lock:
                self._looks[folder] = look

    def _running(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    def _checked(self, looks: dict[Path | None, Look | None]) -> dict[str, Any]:
        """The oldest look shown, whether a new one runs, and how long an answer is kept."""
        return {"at": min((look.at for look in looks.values() if look), default=None), "running": self._running(), "kept_for_seconds": int(KEPT)}


def _name(folder: Path) -> str:
    """The identifier of the project; the name of its folder where its clone cannot be read."""
    try:
        return read_frame(folder, views.default_head(folder))["project"]
    except (CommandError, ArtifactError):
        return folder.name


def _row(part: str, name: str, state: str, detail: str, fix: dict[str, str] | None = None, project: str | None = None) -> dict[str, Any]:
    return {"part": part, "project": project, "name": name, "state": state, "detail": detail, "fix": fix}


def _checks(looks: dict[Path | None, Look | None]) -> list[dict[str, Any]]:
    """The checks of doctor as it answered them: those of a project per project, those of this machine once."""
    rows, answered = [], [(folder, look) for folder, look in looks.items() if look and look.checks]
    for number, (folder, look) in enumerate(answered):
        for check in look.checks:
            own = check["about"] in OF_A_PROJECT
            if own and folder is not None or not own and number == 0:
                detail = ONLY_IN_A_SESSION if check["state"] == setup.NOT_VISIBLE and check["detail"] == setup.LOCAL_ONLY else check["detail"]
                rows.append(_row(OF_DOCTOR[check["about"]], check["name"], check["state"], detail, check["fix"], _name(folder) if own else None))
    return rows


def _registry(folders: list[Path], unreadable: str | None, one_project: bool) -> list[dict[str, Any]]:
    if one_project:
        return []
    if unreadable:
        return [_row("registry", "registry of the projects", "failed", unreadable, {"action": "correct the registry"})]
    if not folders:
        return [_row("registry", "registry of the projects", "off", "no project is registered", {"command": "factory projects add FOLDER"})]
    return [_row("registry", "registered project", "ok" if entry["readable"] else "failed", entry["error"] or entry["folder"],
                 None if entry["readable"] else {"command": shell.line("factory projects remove", entry["folder"])}, entry["id"] or Path(entry["folder"]).name)
            for entry in registry.entries(folders)]


def _projects_folder() -> list[dict[str, Any]]:
    """The folder a new project is cloned into (FR-200)."""
    name = "folder for new projects"
    try:
        folder = read_file().get(PROJECTS_FOLDER)
    except CommandError as exc:
        return [_row("projects", name, "failed", exc.text, exc.next)]
    if not folder:
        return [_row("projects", name, "off", "not set", {"action": f"set {PROJECTS_FOLDER} in config.toml"})]
    there = Path(folder).is_dir()
    return [_row("projects", name, "ok" if there else "failed", folder if there else f"{folder}: no such folder",
                 None if there else {"action": f"create it, or correct {PROJECTS_FOLDER} in config.toml"})]


def _coding_agent(folder: Path) -> dict[str, Any]:
    """The coding agent of a project. Its key is a secret on GitHub, which nobody can read back."""
    try:
        frame = read_frame(folder, views.default_head(folder))
    except (CommandError, ArtifactError) as exc:
        return _row("models", "coding agent", "failed", getattr(exc, "text", None) or str(exc), None, folder.name)
    return _row("models", "coding agent", "not_visible", f"{frame['agent']}; its key is a secret of the repository on GitHub, and no check reads it",
                None, frame["project"])


def _parts(rows: list[dict[str, Any]], looks: dict[Path | None, Look | None]) -> dict[str, parts.Part]:
    """What doctor did not answer is missing from its parts; a part of which nothing could be seen is unavailable with the reason."""
    problems = [NOT_YET if look is None else look.problem for look in looks.values() if look is None or look.problem]
    made = {}
    for part in (*dict.fromkeys(OF_DOCTOR.values()), "registry", "sessions"):
        mine = [row for row in rows if row["part"] == part]
        hidden = list(dict.fromkeys(row["detail"] for row in mine if row["state"] == "not_visible"))
        missing = problems if part in OF_DOCTOR.values() else []
        if mine and all(row["state"] == "not_visible" for row in mine):
            made[part] = parts.unavailable("; ".join(missing or hidden))
        else:
            made[part] = parts.part_of(mine, "this server shows one project; the registry is shown without a named project"
                                  if part == "registry" else "no project is registered", missing)
    return made
