"""Whether a key agent of this machine holds keys, for `factory doctor`.

ADR-0005: the human key is never held unlocked by a key agent. This module
asks the agent only how many keys it holds, through `ssh-add -l`; it never
loads, uses or lists a key. A key that is held is a warning of `doctor`, not
a failure: the agent cannot tell whose key it is. Only the number is told, never a fingerprint or
a comment, which may name a person or a machine. It is the one module of the
factory that may call `ssh-add`; the inspection in tests/security names it.
"""

from __future__ import annotations

import subprocess

from factory.programs import program


def ask() -> tuple[int, str] | None:
    """The exit code and the output of `ssh-add -l`, or None if it cannot be run."""
    try:
        done = subprocess.run([program("ssh-add"), "-l"], stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return done.returncode, done.stdout


def check(asked: tuple[int, str] | None) -> tuple[bool, str]:
    """Whether no agent holds a key: ok and the detail, from what `ask` returned
    (0: keys listed, one per line; 1: an agent without keys; else: no agent)."""
    if asked is None:
        return True, "ssh-add cannot be run; no agent was asked"
    code, output = asked
    if code == 0:
        keys = len([line for line in output.splitlines() if line.strip()])
        return False, f"an ssh-agent holds {keys} key{'s' if keys != 1 else ''}; every process of this user could use them"
    if code == 1:
        return True, "an ssh-agent runs and holds no key"
    return True, "no ssh-agent can be reached"
