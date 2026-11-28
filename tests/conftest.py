"""Test frame of the repository (development workflow, section 4).

Every collected test must carry the marker `req` with at least one requirement
ID, or the marker `support`. A test without either stops the run.
"""

import re

import pytest

# `pytester` is used by the tests of this hook in tests/unit/test_markers.py.
pytest_plugins = ["pytester"]

# The minimal project of the integration tests has an acceptance test of its own. It belongs
# to that project, is copied to the integration repository, and is not a test of the factory.
collect_ignore = ["integration/project", "integration/project-agent"]

REQUIREMENT_ID = re.compile(r"^(FR|IR|DR|SR|QR|CR)-[0-9]{3}$")


def marker_problems(item):
    """Return the reasons why the markers of one test break the rule."""
    req_markers = list(item.iter_markers(name="req"))
    if not req_markers and item.get_closest_marker("support") is None:
        return ["has neither the marker `req` nor the marker `support`"]
    problems = []
    for marker in req_markers:
        if not marker.args:
            problems.append("`req` names no requirement ID")
        for arg in marker.args:
            if not isinstance(arg, str) or not REQUIREMENT_ID.match(arg):
                problems.append(f"`req` has the argument {arg!r}, which is not a requirement ID such as \"FR-007\"")
    return problems


def pytest_collection_modifyitems(config, items):
    offending = []
    for item in items:
        for problem in marker_problems(item):
            offending.append(f"  {item.nodeid}: {problem}")
    if offending:
        raise pytest.UsageError(
            "Tests must name their requirement (docs/04-engineering-process/development-workflow.md, section 4):\n"
            + "\n".join(offending)
        )
