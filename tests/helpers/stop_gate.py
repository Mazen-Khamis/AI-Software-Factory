"""The gate before ADR-0024, which does not know the record of a stop, and a project that still holds it.

`NEW` is the gate this checkout ships, `OLD` the same without what ADR-0024 added: byte for byte the gate of v0.4.0.
"""

import sys
import types

from factory import project_setup
from helpers import cli_project

GATE = ".factory/gate/approval_gate.py"
KIND_LINE = '                 "stop": (ROLE_FACTORY,)}                                 # why a plan or a run stopped; no rule reads it (ADR-0024)\n'
PATH_LINE = '    ("stop", re.compile(rf"^stops/(STP-{_ID})\\.yaml$")),\n'
REVIEW = '"review": (ROLE_FACTORY,){}  # a role holds no key'

NEW = project_setup.shipped_files()[GATE].decode("utf-8")
assert [NEW.count(added) for added in (KIND_LINE, PATH_LINE, REVIEW.format(","))] == [1, 1, 1]
OLD = NEW.replace(KIND_LINE, "").replace(PATH_LINE, "").replace(REVIEW.format(","), REVIEW.format("}"))


def module(text):
    """The gate script as a module."""
    made = types.ModuleType("gate_under_test")
    made.__file__ = GATE
    sys.modules[made.__name__] = made                     # its dataclasses look their module up
    exec(compile(text, GATE, "exec"), made.__dict__)
    return made


def before(monkeypatch):
    """The projects made after this hold the gate of v0.4.0, and this core takes it for the one it ships, so that it works
    on them: what is left to keep a stop off their records branch is the look at the gate alone."""
    shipped = {**project_setup.shipped_files(), GATE: OLD.encode("utf-8")}
    for module_of in (project_setup, cli_project):
        monkeypatch.setattr(module_of, "shipped_files", lambda: shipped)
