"""The rule for a merge that knows the record of a stop, as ADR-0024 proposes it, and the gate of a project that holds it.

The rule of this checkout and the gate it ships do not know the kind until the owner accepts ADR-0024 and ships the gate.
`OLD` is the gate as it is today, `NEW` the same with the two lines of the proposal.
"""

import sys
import types

from factory import merge_rule, project_setup

GATE = ".factory/gate/approval_gate.py"
KIND_LINE = '                 "stop": (ROLE_FACTORY,),                                  # why a plan or a run stopped; no rule reads it (ADR-0024)\n'
PATH_LINE = '    ("stop", re.compile(rf"^stops/(STP-{_ID})\\.yaml$")),\n'
BEFORE_KIND = '                 "role-run": (ROLE_FACTORY,), "review": (ROLE_FACTORY,)}'
AFTER_PATH = '    ("review", re.compile(rf"^reviews/(REV-{_ID})\\.yaml$")),\n'

OLD = project_setup.shipped_files()[GATE].decode("utf-8").replace(KIND_LINE, "").replace(PATH_LINE, "")
assert OLD.count(BEFORE_KIND) == OLD.count(AFTER_PATH) == 1 and '"stop"' not in OLD
NEW = OLD.replace(BEFORE_KIND, KIND_LINE + BEFORE_KIND).replace(AFTER_PATH, AFTER_PATH + PATH_LINE)


def module(text):
    """The gate script as a module."""
    made = types.ModuleType("gate_under_test")
    made.__file__ = GATE
    sys.modules[made.__name__] = made                     # its dataclasses look their module up
    exec(compile(text, GATE, "exec"), made.__dict__)
    return made


def accept(monkeypatch, made=None):
    """As if the owner had accepted the proposal: this core holds the rule, and the gate of the project `made` is shipped."""
    shipped = {**project_setup.shipped_files(), GATE: NEW.encode("utf-8")}
    monkeypatch.setattr(project_setup, "shipped_files", lambda: shipped)
    rule = module(NEW)
    monkeypatch.setattr(merge_rule, "ROLES_OF_KIND", rule.ROLES_OF_KIND)
    monkeypatch.setattr(merge_rule, "_PATHS", rule._PATHS)
    if made is not None:
        made.project.commit("main", {GATE: shipped[GATE]})
        made.project.git("push", "--quiet", "origin", "main")
