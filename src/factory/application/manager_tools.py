"""The tools of the model of a manager (ADR-0029, point 5): read-only entries of the action catalog, answered from the local
clones, and `prepare`. The lists are closed: another name, project, input or subject gets an error and reads and writes nothing.
"""

from __future__ import annotations

import importlib
import json
import re
from pathlib import Path
from typing import Any

from factory.application import actions, gm, prepared
from factory.application.context import Context
from factory.application.errors import CommandError
from factory.application.manager_reach import Reach, UNREADABLE
from factory.application.manager_state import State
from factory.application.manager_text import cleaned
from factory.application.scrub import folders, for_a_provider, scrubbed

PREPARE = "prepare"
MAX_RESULT = 60_000                             # characters of one tool result
CUT = "\n[cut here: the answer is longer than a manager may read; ask for a narrower part]"


class NotAnswered(Exception):
    """Why a tool gives nothing, in words for the model."""


def _workspace(tools: Tools) -> dict[str, Any]:
    """Every registered project with its state and the counts of what waits; never more of one that is not open (SR-060)."""
    return {"open": tools.reach.summaries, "not_open": tools.reach.closed, "cannot_be_read": tools.reach.unreadable,
            "note": "of a project under not_open nothing else may be told"}


def _proposals(tools: Tools) -> dict[str, Any]:
    """The open proposals of `gm run` that name one of the open projects."""
    found = [one for one in gm.gm_proposals(tools.context).data["proposals"] if one["project"] in tools.reach.open]
    tools.read |= {one["project"] for one in found}
    return {"proposals": found}


OF_THE_WORKSPACE = {"portfolio": _workspace, "gm-proposals": _proposals}


class Tools:
    """The tools of one answer, and what they did: the projects whose content the model read, the actions it prepared."""

    def __init__(self, manager, reach: Reach, state: State, context: Context, answer: str) -> None:
        self.manager, self.reach, self.state, self.context, self.answer = manager, reach, state, context, answer
        self.read: set[str] = set()
        self.prepared: list[str] = []
        self._places = folders(*reach.folders, Path.home())

    def declared(self) -> list[dict[str, Any]]:
        """The tools as the provider takes them. Without an open project only the workspace is left to read."""
        readings = [actions.BY_ID[name] for name in self.manager.readings if name in OF_THE_WORKSPACE or self.reach.open]
        return [*(self._reading(entry) for entry in readings), self._preparing()]

    def _project(self) -> dict[str, Any]:
        """The project as an input, where the manager speaks for several."""
        return {"project": {"type": "string", "enum": list(self.reach.open)}} if self.manager.of_workspace and self.reach.open else {}

    def _reading(self, entry: actions.Action) -> dict[str, Any]:
        properties = {} if entry.id in OF_THE_WORKSPACE else {
            **self._project(), **{given.name: {"type": "string", "pattern": f"^{given.pattern}$"} for given in entry.inputs}}
        return _tool(entry.id, entry.effect, properties, [name for name in properties if name == "project" or _needed(entry, name)])

    def _preparing(self) -> dict[str, Any]:
        open_to_it = prepared.entries(self.manager.key)
        lines = [f"{entry.id}: {entry.effect} Inputs: " + ", ".join(
            given.name + (f" (text, at most {given.longest} characters)" if given.longest else f" ({', '.join(given.choices)})" if given.choices else "") for given in prepared.inputs_of(entry))
            for entry in open_to_it.values()]
        return _tool(PREPARE, "Prepares one action for the human, who alone opens and confirms it; nothing is done. " + "\n".join(lines),
                     {"action": {"type": "string", "enum": list(open_to_it)}, **self._project(),
                      "inputs": {"type": "object", "additionalProperties": {"type": "string"}},
                      "reason": {"type": "string", "description": "why, in at most three sentences"}}, ["action", "inputs", "reason"])

    def run(self, content: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """The results of the tools one answer of the model asked for."""
        results = []
        for block in content:
            if block.get("type") == "tool_use":
                text, failed = self._answered(block["name"], block.get("input"))
                results.append({"type": "tool_result", "tool_use_id": block["id"], "content": text, **({"is_error": True} if failed else {})})
        return results

    def _answered(self, name: str, given: Any) -> tuple[str, bool]:
        try:
            if not isinstance(given, dict):
                raise NotAnswered("the input of a tool is an object")
            if name == PREPARE:
                found = self._prepare(given)
            elif name in self.manager.readings:
                found = self._read(actions.BY_ID[name], given)
            else:
                raise NotAnswered(f"no tool is named {name}; the tools are fixed")
        except (NotAnswered, prepared.NotPrepared) as exc:
            return self._told({"error": str(exc)}), True
        except UNREADABLE as exc:
            return self._told({"error": exc.text if isinstance(exc, CommandError) else str(exc)}), True
        return self._told(found), False

    def _told(self, value: Any) -> str:
        """What goes to the provider: without the form of a secret, without a place on this machine, and bounded."""
        text = json.dumps(for_a_provider(scrubbed(value), self._places), ensure_ascii=False)
        return text if len(text) <= MAX_RESULT else text[:MAX_RESULT] + CUT

    def _of_project(self, given: dict[str, Any]) -> tuple[str, Context]:
        """The open project a call speaks for."""
        if not self.manager.of_workspace:
            ((only, context),) = self.reach.open.items()
            if given.get("project") not in (None, only):
                raise NotAnswered(f"not in this project: you speak for {only} alone")
            return only, context
        name = given.get("project")
        if not isinstance(name, str) or name not in self.reach.open:
            raise NotAnswered(f"{name!r} is no open project; the open ones are {', '.join(self.reach.open) or 'none'}, and of another one "
                              "only its name, its state and the counts of what waits are told")
        return name, self.reach.open[name]

    def _read(self, entry: actions.Action, given: dict[str, Any]) -> Any:
        if entry.id in OF_THE_WORKSPACE:
            return OF_THE_WORKSPACE[entry.id](self)
        project, context = self._of_project(given)
        inputs = {name: value for name, value in given.items() if name != "project"}
        forms = {one.name: one.pattern for one in entry.inputs}
        wrong = [name for name, value in inputs.items() if name not in forms or not isinstance(value, str) or not re.fullmatch(forms[name], value)]
        if wrong or any(_needed(entry, name) and name not in inputs for name in forms):
            raise NotAnswered(f"not in this project, or no input of {entry.id}: it takes {', '.join(forms) or 'nothing'}")
        self.read.add(project)
        module, _, function = entry.function.rpartition(".")
        return getattr(importlib.import_module(module), function)(context, **inputs).data

    def _prepare(self, given: dict[str, Any]) -> dict[str, Any]:
        inputs, reason = given.get("inputs"), given.get("reason")
        if not isinstance(inputs, dict) or not isinstance(reason, str) or not set(given) <= {"action", "project", "inputs", "reason"}:
            raise NotAnswered("prepare takes an action, inputs as an object of texts, a reason and, for an action of a project, the project")
        entry = prepared.entries(self.manager.key).get(str(given.get("action")))
        project, context = self._of_project(given) if entry is None or prepared.of_a_project(entry) else (None, None)
        others = self.read - {project}
        if entry and project and prepared.writes_text(entry) and others:         # ADR-0027: a text for a project is written from it alone
            raise NotAnswered(f"this conversation read {', '.join(sorted(others))} as well, so no text for {project} is prepared here; the human "
                              "asks the Operations Manager of the project, or starts a new conversation")
        wish = prepared.Wish(str(given.get("action")), project, inputs, cleaned(reason))
        made = prepared.prepare(self.state, self.manager.key, wish, context, self.answer, self.context.clock.now())
        self.prepared.append(made["id"])
        return {"prepared": made["id"], "action": made["action"], "subject": made["subject"], "note": "nothing was done; the human opens and confirms it"}


def _needed(entry: actions.Action, name: str) -> bool:
    """An input the command of the entry names is needed; one it leaves out is optional."""
    return entry.typed is None or f"{{{name}}}" in entry.typed


def _tool(name: str, description: str, properties: dict[str, Any], required: list[str]) -> dict[str, Any]:
    return {"name": name, "description": description,
            "input_schema": {"type": "object", "properties": properties, "required": required, "additionalProperties": False}}
