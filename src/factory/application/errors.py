"""Why an operation of the factory did not do what was asked, by its outcome (command-line.md, section 5).

The command line turns the outcome into its exit code; the command center into the outcome of its envelope.
"""

from __future__ import annotations


class CommandError(Exception):
    """A command stops. `code` is a stable word for programs, `text` is for the owner, `next` lifts it."""

    outcome = "refused"

    def __init__(self, code: str, text: str, next: dict[str, str] | None = None, data: dict | None = None) -> None:
        self.code, self.text, self.next, self.data = code, text, next, data
        super().__init__(text)


class Refused(CommandError):
    """Refused or blocked by a rule of the factory (exit 1)."""
    outcome = "refused"


class Usage(CommandError):
    """Wrong use: unknown subcommand, missing argument, an identifier that matches no record or several (exit 2)."""
    outcome = "usage"


class Environment(CommandError):
    """A tool is missing, the checkout is not clean, a key file is missing, the project is not set up (exit 3)."""
    outcome = "environment"


class PlatformProblem(CommandError):
    """GitHub did not answer, or answered in a form the core does not read (exit 4)."""
    outcome = "platform"


def command(text: str) -> dict[str, str]:
    """`next` as a command the owner types."""
    return {"command": text}


def action(text: str) -> dict[str, str]:
    """`next` as an action outside the command line, in words."""
    return {"action": text}
