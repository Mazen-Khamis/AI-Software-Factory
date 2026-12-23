"""FR-195: the command line and the command center reach the same operations through the same application functions, and
neither imports the other's interface code.

The command center imports `factory.application` and the core, never `factory.cli`; the command line imports
`factory.application` and the core, and `factory.center` only in `cli/commands/center.py`, which starts the server
(`factory serve`) and writes its static snapshot (`factory export`). The application imports neither interface.
"""

import ast
import io
import sys
from pathlib import Path

import pytest

from factory.application import errors
from factory.center import adapters
from factory.cli import app
from factory.cli.output import Output
from helpers.cli_project import CliProject

ROOT = Path(__file__).resolve().parents[2]
PACKAGE = ROOT / "src" / "factory"
STARTS_THE_CENTER = PACKAGE / "cli" / "commands" / "center.py"
# plans_service: `serve --session` names the sessions the stop of the server ends (ADR-0022, SR-056)
CENTER_STARTED_WITH = {"factory.center.server", "factory.center.export", "factory.center.plans_service"}


def imported(path: Path) -> set[str]:
    """Every module a file imports, at its top or inside a function, as a dotted name."""
    found = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            found |= {alias.name for alias in node.names}
        elif isinstance(node, ast.ImportFrom) and node.module:
            found |= {node.module} | {f"{node.module}.{alias.name}" for alias in node.names}
    return found


def modules_of(folder: str) -> list[Path]:
    return sorted((PACKAGE / folder).rglob("*.py"))


def reaches(path: Path, package: str) -> set[str]:
    return {name for name in imported(path) if name == package or name.startswith(package + ".")}


@pytest.mark.req("FR-195")
def test_no_module_of_the_command_center_imports_the_command_line():
    found = {path.relative_to(PACKAGE).as_posix(): reaches(path, "factory.cli") for path in modules_of("center")}
    assert {name: names for name, names in found.items() if names} == {}


@pytest.mark.req("FR-195")
def test_the_command_line_imports_the_command_center_only_where_it_starts_it():
    found = {path.relative_to(PACKAGE).as_posix(): reaches(path, "factory.center") for path in modules_of("cli")
             if path != STARTS_THE_CENTER}
    assert {name: names for name, names in found.items() if names} == {}
    assert reaches(STARTS_THE_CENTER, "factory.center") - {"factory.center"} <= CENTER_STARTED_WITH


@pytest.mark.req("FR-195")
def test_the_application_imports_neither_interface():
    found = {path.relative_to(PACKAGE).as_posix(): reaches(path, "factory.cli") | reaches(path, "factory.center")
             for path in modules_of("application")}
    assert {name: names for name, names in found.items() if names} == {}


class Reached(errors.Usage):
    """What the spy raises: the operation was reached, and nothing else was done."""


@pytest.mark.req("FR-195")
@pytest.mark.parametrize("words", sorted(adapters.OPERATIONS))
def test_every_answer_of_the_command_center_is_the_operation_its_command_calls(words, monkeypatch, tmp_path, capsys):
    operation = adapters.OPERATIONS[words]
    assert getattr(sys.modules[operation.__module__], operation.__name__) is operation      # the table holds the function itself
    assert operation.__module__.startswith("factory.application.")
    made = CliProject(tmp_path, monkeypatch, capsys)
    monkeypatch.setenv("USERPROFILE", str(tmp_path / "home"))       # an empty registry: portfolio and gm proposals read it

    def spy(context, *arguments):
        raise Reached("reached", f"{operation.__module__}.{operation.__name__}")

    for loaded in [loaded for name, loaded in sys.modules.items() if name.startswith("factory.")]:
        for name, member in list(vars(loaded).items()):
            if member is operation:                  # wherever it is held by name: the command line reaches it through its module
                monkeypatch.setattr(loaded, name, spy)
    monkeypatch.setitem(adapters.OPERATIONS, words, spy)              # the table of the server holds it too
    arguments = ["REQ-0001"] if words == ("chain",) else []
    out = Output(json_mode=True, stdout=io.StringIO(), stderr=io.StringIO())
    by_the_command_line = app.answer([*words, *arguments, "--json", "--project", str(made.project.repo)], out)[1]
    by_the_center = adapters.run_command(made.project.repo, *words, *arguments)
    for answer in (by_the_command_line, by_the_center):
        assert answer["error"] == {"code": "reached", "text": f"{operation.__module__}.{operation.__name__}"}, answer
