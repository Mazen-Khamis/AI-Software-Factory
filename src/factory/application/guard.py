"""The check of the factory checkout before a subcommand uses a key (command-line.md, principle 5).

The guard is the one of `tools/owner/common.py`, reused and not written a
second time: this module loads that file from the checkout the package
`factory` lies in and asks it. A subcommand with a key runs only if that
checkout is on the branch `main` with nothing uncommitted, and the Python
environment takes the package from it.

The limit of this check: it is made by the code it checks. It finds a checkout
on a work branch and uncommitted changes, which is the finding of 28 Nov 2026;
it cannot find a package that was changed so that it no longer asks.
"""

from __future__ import annotations

import importlib.util
from pathlib import Path

from factory import shell
from factory.application.errors import Environment, action

FACTORY = Path(__file__).resolve().parents[3]          # the checkout of the factory this package lies in
COMMON = ("tools", "owner", "common.py")


def _common():
    """The module `tools/owner/common.py` of the checkout of this package."""
    path = Path(__file__).resolve().parents[3].joinpath(*COMMON)
    if not path.is_file():
        raise Environment("factory_not_a_checkout",
                          f"the package factory is not loaded from a checkout of the factory: {path} does not exist",
                          action("install the factory from its repository, in its folder: " + shell.in_words("python -m pip install -e .")))
    spec = importlib.util.spec_from_file_location("factory_owner_common", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def problem(folder: Path | str | None = None) -> str | None:
    """Why a subcommand with a key must not run from this checkout of the factory, or None."""
    folder = Path(folder) if folder is not None else FACTORY
    common = _common()
    return common.checkout_problem(folder) or common.package_problem(folder)


def require() -> None:
    """Stop with exit 3 unless the factory runs from a clean checkout of `main`. Reads no record and asks nobody."""
    found = problem()
    if found:
        raise Environment("checkout_not_released",
                          f"the factory checkout {FACTORY}: {found}. A subcommand with a key runs only from a clean "
                          "checkout of main. Nothing was done.",
                          action(f"bring the factory checkout {FACTORY} to a clean main, in that folder: "
                                 f"{shell.in_words('git switch main')}, then {shell.in_words('git status')}"))
