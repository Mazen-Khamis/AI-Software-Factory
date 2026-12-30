"""The agents of the factory as the page shows them (FR-203; ADR-0026): every entry of `factory roles` unchanged, and beside it
its model, provider, tools, skills and use, each with where it comes from or why there is none.

It describes and grants nothing, and it changes nothing: the core has no operation that opens a draft change of the factory, so
an agent carries the file, its entry as it is now and the steps a person types.
"""

from __future__ import annotations

import ast
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from factory import adapters, general_manager, model_access, roles, shell
from factory.application import guard, managers, manager_tools, parts, views
from factory.application.agent_use import ASSISTANT, NOT_COUNTED
from factory.application.config import MANAGER_MODEL, read_file
from factory.center import assistant

CATALOG = "src/factory/roles.py"
MANAGERS = {manager.key: manager for manager in (managers.GENERAL, managers.OPERATIONS)}
AT_THE_KEY = (ASSISTANT, *MANAGERS)             # the agents that ask their model with FACTORY_ASSISTANT_API_KEY
TOOL_DEFAULT = "default of the tool"
NO_SKILLS = "planned: no agent of the factory carries a skill yet, so there is none to show with its version"
NOT_BUILT = "planned: the factory does not run this agent yet"
NO_OPERATION = "the core has no operation that opens a draft change of the factory; the steps are typed in a terminal"
IN_FORCE = "in force once the owner has merged it and the checkout of the factory holds it; a run that started before keeps the old revision"
SHIPPED = "; the instruction is a shipped file, so a project gets it with factory ship"
# Where the instruction of an agent stands, by its key or its stage.
INSTRUCTIONS = {ASSISTANT: "src/factory/center/assistant.py", **dict.fromkeys(MANAGERS, "src/factory/application/managers.py"),
                roles.DRAFTING: "src/factory/project_files/.factory/agent/draft_job.py",
                roles.IMPLEMENTING: "src/factory/project_files/.factory/agent/agent_job.py", roles.REVIEWING: "src/factory/role_runs.py"}


def data(catalog: list[dict[str, Any]], used: dict[str, Any]) -> dict[str, Any]:
    """The data of the resource, from `factory roles` and the use the core found."""
    problems = [f"{error['folder']}: {error['text']}" for error in used["errors"]]
    coding_agents = sorted(set(used["coding_agents"].values()))
    entries, revision = _entries(), _revision()
    return {"revision": revision, "agents": [_agent(role, used["use"], coding_agents, problems, entries.get(role["key"])) for role in catalog],
            "change": {"can_prepare": False, "reason": NO_OPERATION, "takes_effect": IN_FORCE},
            "parts": {"agents": parts.available(), "use": parts.part_of(used["use"], "no agent has recorded a use yet", problems),
                      "revision": parts.available() if revision else parts.unavailable("the factory does not run from a checkout of its repository"),
                      "skills": parts.unavailable(NO_SKILLS), "change": parts.unavailable(NO_OPERATION)}}


def _agent(role: dict[str, Any], uses: list[dict[str, Any]], coding_agents: list[str], problems: list[str], entry: str | None) -> dict[str, Any]:
    mine = [{name: value for name, value in row.items() if name != "agent"} for row in uses if row["agent"] == role["key"]]
    model, model_part = _model(role, coding_agents)
    provider, provider_part = _provider(role)
    tools, tools_part = _tools(role, coding_agents)
    instruction = INSTRUCTIONS.get(role["key"]) or INSTRUCTIONS.get(role["stage"]) if role["built"] else None
    return {**role, "model": model, "provider": provider, "tools": tools, "skills": [], "use": mine,
            "source": {"description": CATALOG, "entry": entry, "instruction": instruction}, "steps": _steps(role["key"], instruction),
            "parts": {"model": model_part, "provider": provider_part, "tools": tools_part, "skills": parts.unavailable(NO_SKILLS),
                      "use": _use(role, mine, problems)}}


def _use(role: dict[str, Any], mine: list[dict[str, Any]], problems: list[str]) -> parts.Part:
    if role["stage"] == roles.DRAFTING and role["built"]:
        return parts.unavailable(NOT_COUNTED)
    if role["stage"] == roles.CI:
        return parts.no_data("it asks no model")
    if not role["built"] and not mine:
        return parts.unavailable(NOT_BUILT)
    return parts.part_of(mine, "no use is recorded yet", problems)


def _model(role: dict[str, Any], coding_agents: list[str]) -> tuple[dict[str, str | None], parts.Part]:
    """The model as configured, or the default with where it comes from."""
    def named(name: str, source: str, reason: str | None = None) -> tuple[dict[str, str | None], parts.Part]:
        return {"name": name, "source": source}, parts.available(reason)

    nothing = {"name": None, "source": None}
    if role["key"] in AT_THE_KEY:
        return named(*_model_at_the_key(role["key"]), _of_gm_run(role))
    if not role["built"]:
        return nothing, parts.unavailable(NOT_BUILT)
    if role["stage"] == roles.CI:
        return nothing, parts.no_data("deterministic: the checks run in CI and ask no model")
    if role["stage"] == roles.IMPLEMENTING:
        return {"name": None, "source": "the field model of each task"}, parts.available("each task names its model; the use shows which ones ran")
    if role["stage"] == roles.DRAFTING:
        if not coding_agents:
            return nothing, parts.unavailable("no project that can be read names a coding agent")
        return named(", ".join(sorted({adapters.drafting_model(agent) for agent in coding_agents})), TOOL_DEFAULT,
                     "factory intent can name another with --model")
    if role["configured"]["model"]:
        return named(role["configured"]["model"], _table(role["key"]))
    return nothing, parts.unavailable(f"no model is configured: set model in the table {_table(role['key'])}")


def _model_at_the_key(key: str) -> tuple[str, str]:
    access, chosen = model_access.access_from_environment(), read_file().get(MANAGER_MODEL)
    if chosen and key in MANAGERS:
        return chosen, f"{MANAGER_MODEL} of config.toml"
    return access.model, TOOL_DEFAULT if access.model == model_access.DEFAULT_MODEL else model_access.MODEL_VARIABLE


def _of_gm_run(role: dict[str, Any]) -> str | None:
    """`factory gm run` asks with an access of its own (SR-054)."""
    if role["key"] != general_manager.ROLE:
        return None
    return f"factory gm run asks {role['configured']['model'] or 'no model yet: none is set'} ({_table(role['key'])})"


def _table(key: str) -> str:
    return f"[roles.{key}] of config.toml"


def _provider(role: dict[str, Any]) -> tuple[str | None, parts.Part]:
    if role["key"] in AT_THE_KEY:
        return urlsplit(model_access.API_URL).hostname, parts.available()
    if role["configured"]["provider"]:
        return role["configured"]["provider"], parts.available()
    if not role["built"]:
        return None, parts.unavailable(NOT_BUILT)
    if role["stage"] == roles.CI:
        return None, parts.no_data("it asks no model")
    if role["stage"] == roles.REVIEWING:
        return None, parts.unavailable(f"none is set in {_table(role['key'])}; the core then takes another than the Implementer's")
    return None, parts.unavailable("the coding agent of the project reaches its own provider; no record names it")


def _tools(role: dict[str, Any], coding_agents: list[str]) -> tuple[list[str], parts.Part]:
    if role["key"] in MANAGERS:
        return [*MANAGERS[role["key"]].readings, manager_tools.PREPARE], parts.available()
    if role["key"] == ASSISTANT:
        return [tool["name"] for tool in assistant.TOOLS], parts.available()
    if not role["built"]:
        return [], parts.unavailable(NOT_BUILT)
    if role["stage"] == roles.CI:
        return [], parts.no_data("no agent: it runs the acceptance tests")
    if role["stage"] == roles.REVIEWING:
        return [], parts.no_data("it has none: the core hands it its inputs as text and takes one answer")
    tools = sorted({tool for agent in coding_agents for tool in adapters.agent_tools(agent)})
    return tools, parts.part_of(tools, "no coding agent of a project names its tools")


def _entries() -> dict[str, str]:
    """The entry of every agent in the catalog as it stands in the file now, by its key."""
    text = Path(roles.__file__).read_text(encoding="utf-8")
    calls = (node for node in ast.walk(ast.parse(text)) if isinstance(node, ast.Call) and getattr(node.func, "id", None) == "Role")
    return {call.args[0].value: ast.get_source_segment(text, call) for call in calls}


def _revision() -> str | None:
    """The commit of the factory this server runs from; None where it is not a checkout of its repository."""
    if not (guard.FACTORY / CATALOG).is_file():
        return None
    said = views._git(guard.FACTORY, "rev-parse", "--verify", "HEAD")
    return said.stdout.strip() if said.returncode == 0 else None


def _steps(key: str, instruction: str | None) -> list[dict[str, str | None]]:
    """What a person types to change the agent today: a draft pull request of the factory, which changes nothing until its merge."""
    branch, folder = f"owner/agent-{key}", str(guard.FACTORY)
    shipped = SHIPPED if instruction and "/project_files/" in instruction else ""
    files = CATALOG + (f" (description), {instruction} (instruction)" if instruction else " (description)")
    return [{"text": "Start a branch from the newest main.", "command": shell.line("git -C", folder, "fetch origin main")},
            {"text": None, "command": shell.line("git -C", folder, f"switch -c {branch} origin/main")},
            {"text": f"Change {files}.", "command": None},
            {"text": "Commit and push it.", "command": shell.line("git -C", folder, f'commit -a -m "Change the agent {key}"')},
            {"text": None, "command": shell.line("git -C", folder, f"push -u origin {branch}")},
            {"text": "In that folder, open it as a draft pull request.", "command": f"gh pr create --draft --fill --base main --head {branch}"},
            {"text": f"Read and merge it. It is {IN_FORCE}{shipped}.", "command": None}]
