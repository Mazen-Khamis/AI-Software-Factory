"""What every subcommand shares: the session of one call, which is the context of its operation with the output of the
command line, and which calls read only, or span the registry."""

from __future__ import annotations

from factory.application import registry
from factory.application.config import Config
from factory.application.context import READING, Context, names_a_project, Result  # noqa: F401  what every group uses
from factory.cli.output import Output

REGISTRY = ("project create", "projects add", "projects list", "projects remove", "portfolio", "gm run", "gm proposals", "gm dismiss",
            "gm ask", "gm show", "gm new")   # all registered projects


class Session(Context):
    """One call of `factory`: the context of its operation, whose messages go to the output of the command line."""

    def __init__(self, config: Config, out: Output, reading: bool = False) -> None:
        super().__init__(config, out, reading)
        self.out = out


def spans_registry(label: str, config: Config, args) -> bool:
    """Whether the call answers for every registered project and not for one (FR-177, FR-178, IR-030)."""
    if label == "serve":
        return not args.mock and not names_a_project(config)
    return label in REGISTRY


def registry_line() -> str:
    """The first line of the output of a call that spans the registry; it names no single project (VR-018, finding)."""
    return f"projects: all registered projects ({registry.registry_file()})"


def show_stop(out: Output, stop: dict | None, of: str = "") -> None:
    """Why a plan or a task stopped last, with its next step (issue #151)."""
    if stop:
        out.show(f"{of}stopped last: {stop['at']}, {stop['code']}: {stop['text']}" + (f"; next: {stop['next_step']}" if stop["next_step"] else ""))
