"""The conversations with the managers in `factory serve` (FR-197, FR-198; ADR-0029): what the page reads, and the environment of
the process that answers a question. The server asks no model itself: a question is `factory gm ask` or `factory ops ask` in a
process of its own, whose environment is built from the names below and from nothing else.
"""

from __future__ import annotations

import os
import site
from pathlib import Path
from typing import Any, Callable

from factory.application import manager_state
from factory.center import resources
from factory.model_access import KEY_VARIABLE, MODEL_VARIABLE

RESOURCE = "conversation"
GROUPS = ("gm", "ops")                          # the first word of the commands of the two managers
# What Python, Git and the state of the human need. Not here, so never there: every path of a key, the tokens and the folder of
# the GitHub login (APPDATA, GH_*, GITHUB_*), ANTHROPIC_API_KEY and whatever else this machine keeps in a variable.
PASSED = ("PATH", "PATHEXT", "SYSTEMROOT", "WINDIR", "COMSPEC", "TEMP", "TMP", "TMPDIR", "HOME", "USERPROFILE", "HOMEDRIVE", "HOMEPATH",
          "LANG", "LC_ALL", "LC_CTYPE", "XDG_STATE_HOME", "VIRTUAL_ENV", "PYTHONPATH", "PYTHONUTF8", "PYTHONIOENCODING", "SSL_CERT_FILE",
          "SSL_CERT_DIR", MODEL_VARIABLE, KEY_VARIABLE)
SET = {"FACTORY_NO_HUMAN_KEY": "1"}             # and no human key from the configuration file either (SR-055)


def environment() -> dict[str, str]:
    """The environment of the process of a manager: `FACTORY_ASSISTANT_API_KEY` is the only secret in it (SR-060). Windows keeps
    the packages of the user under APPDATA, so their folder is named instead."""
    held = {name: value for name, value in os.environ.items() if name.upper() in PASSED}
    return {**held, **SET, "PYTHONUSERBASE": site.getuserbase()}


def answer(run: Callable[..., dict[str, Any]], folder: Path | None = None, project: str | None = None) -> dict[str, Any]:
    """The resource `conversation` of the General Manager, or with a folder that of the Operations Manager of its project. It is
    never kept: a prepared action expires without any change of a branch."""
    found = run(folder, "ops" if folder else "gm", "show")
    if found["outcome"] not in resources.ANSWERED:
        return resources.envelope(RESOURCE, found)
    data = {key: value for key, value in found["data"].items() if key not in ("project", "speaks_for")}
    made = resources.envelope(RESOURCE, found, {**data, "project": project})
    made["derived"]["commits"] = []
    return made


def state(folder: Path) -> str:
    """What the conversation of a project is derived from beside its branches, so that an answer is a change (IR-026)."""
    return manager_state.of_project(folder).state()


def subject(folder: Path | str | None) -> str:
    """What a question acts on as a job: one at a time per conversation."""
    return f"{folder}/manager" if folder else "general-manager"
