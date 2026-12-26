"""A platform for the drafting job that needs no GitHub, with a fake of the drafting agent (RC-013).

A dispatch clones the remote of the project at the draft commit, lets the
fake agent write into that checkout, and cuts the patch to the allowed paths
of the phase the way the shipped script does (`draft_job.allowed_paths`).
Nothing of the records branch or of any other branch is read: the clone is of
one commit, as the job checks it out.
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import subprocess
import tempfile
from pathlib import Path
from typing import Any, Callable

from factory.adapters.claude_code import Platform, PlatformError

ROOT = Path(__file__).resolve().parents[2]
JOB_SCRIPT = ROOT / "src" / "factory" / "project_files" / ".factory" / "agent" / "draft_job.py"


def job_script():
    """The module the factory ships for the drafting job."""
    spec = importlib.util.spec_from_file_location("draft_job", JOB_SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _git(folder: Path, *args: str) -> bytes:
    return subprocess.run(["git", "-C", str(folder), "-c", "user.name=Agent", "-c", "user.email=agent@example.invalid",
                           "-c", "core.autocrlf=false", "-c", "commit.gpgsign=false", *args], check=True, capture_output=True).stdout


def scripted_agent(folder: Path, inputs: dict[str, str]) -> None:
    """The drafting agent, as far as the tests need it: two questions, then a requirement, a task and one test."""
    task, requirement = inputs["task"], inputs["requirement"]
    intents = folder / ".factory" / "intents" / task
    if inputs["phase"] == "questions":
        (intents / "questions.md").write_text("1. Which members are reported?\n   Assumption if not answered: every member.\n"
                                              "2. Is the report a file or a return value?\n   Assumption if not answered: a return value.\n",
                                              encoding="utf-8", newline="\n")
        return
    answers = (intents / "answers.md").read_text(encoding="utf-8") if (intents / "answers.md").is_file() else ""
    rejected = (intents / "rejected.md").read_text(encoding="utf-8") if (intents / "rejected.md").is_file() else ""
    attempt = rejected.count("## Rejected ") + 1
    (folder / "requirements").mkdir(exist_ok=True)
    (folder / "requirements" / f"{requirement}.yaml").write_text(
        f"schema: factory/requirement/1\nid: {requirement}\nstatement: The calculator reports the force of every member (draft {attempt}).\n"
        f"acceptance_criteria:\n  - 'Assumption: the report is a list of (member, force) pairs. {answers.strip()[:60]}'\n",
        encoding="utf-8", newline="\n")
    (folder / "tasks").mkdir(exist_ok=True)
    (folder / "tasks" / f"{task}.yaml").write_text(
        f"schema: factory/task/1\nid: {task}\nrequirement: {requirement}\nacceptance_tests: [tests/acceptance/test_report.py]\n"
        f"test_support: []\nallowed_paths: [src/trusscalc/]\ninstruction: Implement the report so that the acceptance tests pass.\n"
        f"limits: {{time_minutes: 20, turns: 30, runs: 3}}\nmodel: {inputs['model']}\n", encoding="utf-8", newline="\n")
    (folder / "tests" / "acceptance").mkdir(parents=True, exist_ok=True)
    (folder / "tests" / "acceptance" / "test_report.py").write_text(
        f'import pytest\n\n\n@pytest.mark.req("{requirement}")\ndef test_report():\n    assert False, "draft {attempt}"\n',
        encoding="utf-8", newline="\n")


class FakeDraftPlatform(Platform):
    """GitHub for the drafting job, simulated: a run ends at once with the patch of the fake agent."""

    def __init__(self, clock, remote: Path, agent: Callable[[Path, dict[str, str]], None] = scripted_agent) -> None:
        self.clock, self.remote, self.agent = clock, remote, agent
        self.dispatches: list[dict[str, str]] = []
        self.calls: list[str] = []
        self.fail_with: str | None = None            # the next run ends in failure with this reason and no package
        self.refuse_dispatch = False
        self._runs: list[dict[str, Any]] = []

    # ------------------------------------------------------------- platform

    def runs(self, run_id: str) -> list[dict[str, Any]]:
        self.calls.append(f"runs {run_id}")
        return [{"id": run["id"], "display_title": f"draft {run_id}", "created_at": run["created"], "run_attempt": 1,
                 "status": "completed", "conclusion": run["conclusion"]} for run in reversed(self._runs) if run["run_id"] == run_id]

    def latest(self) -> list[dict[str, Any]]:
        return []

    def attempt(self, platform_run: int) -> dict[str, Any]:
        run = self._run(platform_run)
        return {"id": run["id"], "run_attempt": 1, "status": "completed", "conclusion": run["conclusion"],
                "html_url": f"https://github.com/owner/trusscalc/actions/runs/{run['id']}", "created_at": run["created"]}

    def jobs(self, platform_run: int) -> list[dict[str, Any]]:
        return []

    def annotations(self, job: int) -> list[dict[str, Any]]:
        return []

    def artifact(self, platform_run: int, name: str) -> dict[str, bytes] | None:
        self.calls.append(f"artifact {platform_run} {name}")
        return self._run(platform_run)["artifacts"].get(name)

    def dispatch(self, inputs: dict[str, str]) -> None:
        self.calls.append("dispatch")
        if self.refuse_dispatch:
            raise PlatformError("gh workflow run failed: HTTP 422: Workflow does not have 'workflow_dispatch' trigger", refused=True)
        self.dispatches.append(dict(inputs))
        run = {"id": 2_000_000_001 + len(self._runs), "run_id": f"{inputs['task']} {inputs['draft_commit']}", "inputs": dict(inputs),
               "created": self.clock.now().strftime("%Y-%m-%dT%H:%M:%SZ"), "conclusion": "success", "artifacts": {}}
        if self.fail_with:
            run.update(conclusion="failure", artifacts={"draft-report": {"draft-report.json": json.dumps(
                {"schema": "factory/draft-report/1", "steps": {"check": "failure", "agent": "skipped"},
                 "package": {"made": False, "reason": self.fail_with, "secret_found": False}}).encode("utf-8")}})
            self.fail_with = None
        else:
            run["artifacts"] = self._made(inputs)
        self._runs.append(run)

    def cancel(self, platform_run: int) -> None:
        self.calls.append(f"cancel {platform_run}")

    # ------------------------------------------------------------ internals

    def _run(self, platform_run: int) -> dict[str, Any]:
        for run in self._runs:
            if run["id"] == int(platform_run):
                return run
        raise PlatformError("gh api failed: gh: Not Found (HTTP 404)", refused=True)

    def _made(self, inputs: dict[str, str]) -> dict[str, dict[str, bytes]]:
        """The artifacts of a run that ended well: the patch of the allowed paths and a report of numbers."""
        allowed = job_script().allowed_paths(inputs)
        with tempfile.TemporaryDirectory(prefix="fake-draft-") as tmp:
            folder = Path(tmp) / "project"
            subprocess.run(["git", "clone", "--quiet", "--no-checkout", str(self.remote), str(folder)], check=True, capture_output=True)
            _git(folder, "checkout", "--quiet", "--detach", inputs["draft_commit"])
            self.agent(folder, inputs)
            for path in allowed:
                if (folder / path).exists() or _git(folder, "ls-files", "--", path).strip():
                    _git(folder, "add", "--all", "--", path)
            patch = _git(folder, "diff", "--cached", "--binary", "--no-color", inputs["draft_commit"])
            names = sorted(n for n in _git(folder, "diff", "--cached", "--name-only", "-z", inputs["draft_commit"]).decode().split("\0") if n)
        if not patch:
            return {"draft-report": {"draft-report.json": json.dumps({"schema": "factory/draft-report/1", "package": {
                "made": False, "reason": "the agent changed nothing inside the allowed paths", "secret_found": False}}).encode("utf-8")}}
        manifest = {"run_id": f"{inputs['task']} {inputs['draft_commit']}", "base_commit": inputs["draft_commit"],
                    "sha256": hashlib.sha256(patch).hexdigest(), "size": len(patch), "files": names}
        report = {"schema": "factory/draft-report/1", "task": inputs["task"], "phase": inputs["phase"],
                  "steps": {"check": "success", "agent": "success"}, "package": {"made": True, "reason": None, "secret_found": False}}
        return {"draft-package": {"change.patch": patch, "manifest.json": json.dumps(manifest).encode("utf-8")},
                "draft-report": {"draft-report.json": json.dumps(report).encode("utf-8")}}
