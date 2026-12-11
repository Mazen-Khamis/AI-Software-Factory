"""Inspection for IR-001 and CR-023: the core reaches a coding agent only through the adapter interface."""

import ast
import re
from pathlib import Path

import pytest

SRC = Path(__file__).resolve().parents[2] / "src" / "factory"
ADAPTERS = SRC / "adapters"
# The script the factory ships for the agent job of the adapter `claude-code`. It runs in the job on the
# platform, where the agent is, and never in the core; the core only copies it to a project. The script of
# the drafting job beside it (RC-013) is inspected like the rest: it names no agent and reaches the agent
# only through the workflow file.
AGENT_JOB = SRC / "project_files" / ".factory" / "agent" / "agent_job.py"
# The name of an agent, but not the folder `.claude/` or `.codex/`: the core may protect
# such a folder of a project (SR-020) without calling the agent.
AGENT_EXECUTABLE = re.compile(r"(?<![.\w-])(claude|codex)\b", re.IGNORECASE)


def core_modules():
    return [p for p in sorted(SRC.rglob("*.py")) if ADAPTERS not in p.parents and p != AGENT_JOB]


@pytest.mark.req("IR-001", "CR-023")
def test_the_files_of_the_agent_job_are_the_only_shipped_code_outside_the_inspection():
    """The gate script and the script of the verification stay inside it: neither may name an agent."""
    shipped = sorted(p.relative_to(SRC).as_posix() for p in (SRC / "project_files").rglob("*.py"))
    inspected = {p.relative_to(SRC).as_posix() for p in core_modules()}
    assert [p for p in shipped if p not in inspected] == ["project_files/.factory/agent/agent_job.py"]
    assert not any((SRC / name).exists() and "agent_job" in (SRC / name).read_text(encoding="utf-8")
                   for name in ("runs.py", "status.py", "merge.py", "verification.py", "records_branch.py"))


def problems_of(source, name="<source>"):
    """What a module of the core must not contain."""
    found = [f"{name}:{number}: names an agent executable: {line.strip()}"
             for number, line in enumerate(source.splitlines(), start=1) if AGENT_EXECUTABLE.search(line)]
    for node in ast.walk(ast.parse(source)):
        modules = []
        if isinstance(node, ast.Import):
            modules = [alias.name for alias in node.names]
        elif isinstance(node, ast.ImportFrom):
            base = ("." * node.level) + (node.module or "")
            modules = [base] + [f"{base}.{alias.name}" for alias in node.names if base.endswith("adapters") and
                                alias.name[:1].islower() and alias.name not in ("get_adapter", "adapter_names", "check_package")]
        for module in modules:
            if re.search(r"(^|\.)adapters\.\w+", module):
                found.append(f"{name}:{node.lineno}: imports the adapter module {module}; only the registry factory.adapters is allowed")
    return found


@pytest.mark.req("IR-001", "CR-023")
def test_core_names_no_agent_and_imports_adapters_only_through_the_registry():
    modules = core_modules()
    assert modules, "no module of the core was found"
    found = [p for module in modules for p in problems_of(module.read_text(encoding="utf-8"), module.name)]
    assert found == []


@pytest.mark.support
@pytest.mark.parametrize("source", [
    "import subprocess\nsubprocess.run(['claude', '-p'])\n",
    "COMMAND = 'codex exec'\n",
    "subprocess.run(['/usr/local/bin/claude'])\n",
    "AGENT = 'Claude'\n",
    "from factory.adapters.scripted import ScriptedAdapter\n",
    "import factory.adapters.scripted\n",
    "from factory.adapters import scripted\n",
    "from .adapters import base\n",
    "from .adapters.base import Ended\n",
])
def test_the_inspection_finds_what_it_must_find(source):
    assert problems_of(source)


@pytest.mark.support
@pytest.mark.parametrize("source", [
    "from factory.adapters import get_adapter, Ended, Started\n",
    "import factory.adapters\n",
    "from factory import adapters\n",
    "from factory.records import load_record\n",
    "PROTECTED_FOLDERS = ('.github/', '.claude/', '.codex/')\n",
])
def test_the_inspection_allows_the_registry(source):
    assert problems_of(source) == []
