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
    Collected, CollectRefused, Description, Ended, FakeClock, NotFound, Package, Pending, Running,
    StartRefused, Started, Status, TerminationRequested, Unresolved, check_package,
)

__all__ = [
    "COMPLETED", "CONTRACT_VERSION", "FAILED", "INTERRUPTED", "NOT_REPORTED", "PROVENANCE_FIELDS",
    "AgentAdapter", "Clock", "Collected", "CollectRefused", "Description", "Ended", "FakeClock", "NotFound",
    "Package", "Pending", "Running", "StartRefused", "Started", "Status", "TerminationRequested",
    "Unresolved", "check_package", "UnknownAdapter", "adapter_names", "get_adapter",
]

# name of the adapter -> (module, class). The module is imported only when the adapter is asked for.
_REGISTRY = {
    "test": ("factory.adapters.scripted", "ScriptedAdapter"),
    "claude-code": ("factory.adapters.claude_code", "ClaudeCodeAdapter"),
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
