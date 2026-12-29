"""What the tests replace: the clock, the pause, the terminal, GitHub, the adapters of the roles and of the drafting job.

Every operation looks these names up on this module at the time of the call (`seams.sleep(…)`), so that a test that
replaces one (`monkeypatch.setattr(seams, …)`) reaches every module of the application.
"""

from __future__ import annotations

import subprocess
import sys
import time

import factory.adapters
import factory.verification
from factory import draft as draft_module
from factory.programs import program

TEST_ADAPTER = "test"
STATUS_ROWS = 10                                     # how many runs `status` shows unless --all is given


def sleep(seconds: float) -> None:
    """The pause between two looks at a run."""
    time.sleep(seconds)


def new_clock():
    """The clock of the core and of the adapter."""
    return factory.adapters.Clock()


def stdin_is_terminal() -> bool:
    """Whether a person sits at standard input. An operation with the human key signs nothing otherwise."""
    try:
        return bool(sys.stdin is not None and sys.stdin.isatty())
    except (AttributeError, ValueError):
        return False


def package_scanner():
    """The secret scanner of the package check; None is the one of the core (Gitleaks)."""
    return None


def github_of(name: str, executable: str | None = None):
    """GitHub for a repository, through `gh` with the login the owner gave it."""
    return factory.verification.GhCli(name, executable) if executable else factory.verification.GhCli(name)


def tool_version(executable: str, *arguments: str) -> str | None:
    """The first line a tool prints about its version, or None if it cannot be run."""
    try:
        done = subprocess.run([program(executable), *arguments], stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.TimeoutExpired):
        return None
    lines = (done.stdout or done.stderr).strip().splitlines()
    return lines[0].strip() if done.returncode == 0 and lines else None


def _role_adapter(access, clock):
    """The adapter that reaches the model of a role: the test adapter needs nothing; a provider is reached with the access."""
    if access.provider == TEST_ADAPTER:
        return factory.adapters.get_role_adapter(TEST_ADAPTER, clock=clock)
    return factory.adapters.get_role_adapter(access.provider, access=access)


def draft_platform(context):
    """The platform of the drafting job, from the registry by the adapter the frame names."""
    from factory.application.recording import adapter_name
    return factory.adapters.drafting_platform(adapter_name(context, context.head), context.name, context.config.gh or "gh",
                                              workflow=draft_module.WORKFLOW, title=draft_module.RUN_TITLE)
