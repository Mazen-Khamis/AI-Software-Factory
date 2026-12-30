"""Adapters to coding agents, and the registry that hands them out.

The core gets an adapter only from here, by its name (IR-001): it imports this
package and nothing below it. The contract types are re-exported for that.

Stage A knows the adapters `test` and `claude-code`.
"""

from __future__ import annotations

from importlib import import_module
from typing import Any

from factory.adapters.base import (
    COMPLETED, CONTRACT_VERSION, FAILED, INTERRUPTED, NOT_REPORTED, PROVENANCE_FIELDS, AgentAdapter, Clock,
    Collected, CollectRefused, Description, Ended, FakeClock, NotFound, Package, Pending, PlatformError, Running,
    StartRefused, Started, Status, TerminationRequested, Unresolved, check_package,
)

__all__ = [
    "COMPLETED", "CONTRACT_VERSION", "FAILED", "INTERRUPTED", "NOT_REPORTED", "PROVENANCE_FIELDS",
    "AgentAdapter", "Clock", "Collected", "CollectRefused", "Description", "Ended", "FakeClock", "NotFound",
    "Package", "Pending", "PlatformError", "Running", "StartRefused", "Started", "Status", "TerminationRequested",
    "Unresolved", "check_package", "UnknownAdapter", "adapter_names", "agent_tools", "drafting_model", "drafting_platform", "get_adapter",
    "get_role_adapter",
]

# name of the adapter -> (module, class). The module is imported only when the adapter is asked for.
_REGISTRY = {
    "test": ("factory.adapters.scripted", "ScriptedAdapter"),
    "claude-code": ("factory.adapters.claude_code", "ClaudeCodeAdapter"),
}


# name of the adapter -> the drafting agent of RC-013 (ADR-0016, option A): the module and class of the platform
# that runs its job, and the model it drafts with unless `factory intent --model` names another. The core names
# no model of its own (IR-001). The scripted adapter stands in for `claude-code` in the tests, which bring a
# platform of their own; it has none here.
_DRAFTING = {
    "claude-code": ("factory.adapters.claude_code", "GhPlatform", "claude-sonnet-5-5"),
    "test": (None, None, "claude-sonnet-5-5"),
}


# name of a role adapter -> (module, class): how the core reaches the model of a role (RC-016, ADR-0020, proposed). The
# adapter `test` answers with prepared verdicts and needs no model; an adapter per provider follows with the Reviewer.
_ROLE_REGISTRY = {
    "test": ("factory.adapters.scripted_role", "ScriptedRoleAdapter"),
    "anthropic": ("factory.adapters.http_role", "HttpRoleAdapter"),
    "openai": ("factory.adapters.http_role", "HttpRoleAdapter"),
}


class UnknownAdapter(LookupError):
    """No adapter with this name is registered."""


def adapter_names() -> tuple[str, ...]:
    """Names of the registered adapters."""
    return tuple(sorted(_REGISTRY))


def get_adapter(name: str, **options: Any) -> AgentAdapter:
    """A new adapter by its name, as the frame of a project names it."""
    try:
        module, cls = _REGISTRY[name]
    except KeyError:
        raise UnknownAdapter(f"unknown adapter {name!r}; registered: {', '.join(adapter_names())}") from None
    adapter = getattr(import_module(module), cls)(**options)
    if adapter.describe().name != name:
        raise UnknownAdapter(f"the adapter registered as {name!r} describes itself as {adapter.describe().name!r}")
    return adapter


def get_role_adapter(name: str, **options: Any):
    """A new adapter for role runs by its name (`factory.role_runs.RoleAdapter`)."""
    try:
        module, cls = _ROLE_REGISTRY[name]
    except KeyError:
        raise UnknownAdapter(f"unknown role adapter {name!r}; registered: {', '.join(sorted(_ROLE_REGISTRY))}") from None
    return getattr(import_module(module), cls)(**options)


def agent_tools(name: str) -> tuple[str, ...]:
    """The tools the coding agent of this adapter may use, for its runs and its drafts; empty where the adapter names none."""
    if name not in _REGISTRY:
        raise UnknownAdapter(f"unknown adapter {name!r}; registered: {', '.join(adapter_names())}")
    return tuple(getattr(import_module(_REGISTRY[name][0]), "TOOLS", ()))


def drafting_model(name: str) -> str:
    """The model the drafting agent of this adapter uses unless the human names another (RC-013)."""
    return _drafting(name)[2]


def drafting_platform(name: str, repo: str, executable: str, *, workflow: str, title: str) -> Any:
    """The platform that runs the drafting job of this adapter: dispatches it, lists its runs, fetches its artifacts."""
    module, cls, _ = _drafting(name)
    if module is None:
        raise UnknownAdapter(f"the adapter {name!r} has no drafting agent")
    return getattr(import_module(module), cls)(repo, executable, workflow=workflow, title=title)


def _drafting(name: str) -> tuple[str | None, str | None, str]:
    try:
        return _DRAFTING[name]
    except KeyError:
        raise UnknownAdapter(f"unknown adapter {name!r}; registered: {', '.join(adapter_names())}") from None
