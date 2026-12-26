"""A platform for the adapter `claude-code` that needs no GitHub: runs of the agent job, simulated.

The answers have the form GitHub gave on 28 Nov 2026 (tests/fixtures/github/agent-runs.json): every
run, job, step and artifact is built from the recorded form, with the values of the agent job put in.
The report of a run is written by the script the factory ships for the job (`agent_job.py`), from the
files the job would leave behind, so the adapter is tested against what the job really writes. The
result of the agent comes from tests/fixtures/agent/results.json, recorded from Claude Code 2.1.330 on
28 Nov 2026 and cleaned. Results that could not be recorded are derived from the recorded `success`
in `_derived` below; they show how the mapping treats a form, not that the agent writes that form.

A run behaves by its scenario, on a clock the tests move:

    success              ends by itself, report and package
    max_turns            ends by itself, the result says error_max_turns
    agent_error          ends by itself, the result says another error
    model_not_available  ends by itself, the result is an error with subtype success
    secret_found         ends by itself with success, the scanner held the package back
    no_report            ends by itself as failed, no artifact
    invalid_report       ends by itself, the report artifact cannot be read
    result_unreadable    ends by itself, the agent wrote something that is not a result
    step_timeout         the step of the agent is ended at its time limit; the report is written
    order_refused        the job refuses the work order (the access identifier differs); no agent step
    install_failed       the agent could not be installed; no agent step
    duplicate            another run claimed before; this one runs nothing
    cancelled_waiting    cancelled by the concurrency group while it waited; no job
    queued               waits and never starts
    before_claim         has started, but has not claimed yet, and stays so
    slow                 runs until it is cancelled or until the time limit of the job
    ignores_terminate    runs for ever; a cancel has no effect

`timeout_as` says how GitHub reports a job that reached its time limit: `cancelled` with the
annotation E1 saw, or `timed_out`, which GitHub documents.
"""

from __future__ import annotations

import copy
import importlib.util
import io
import json
import os
import tempfile
import threading
import zipfile
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

from factory.adapters.claude_code import AGENT_STEP, CLAIM_STEP, ORDER_STEP, Platform, PlatformError
from factory.adapters.scripted import make_package

ROOT = Path(__file__).resolve().parents[2]
FORMS = json.loads((ROOT / "tests" / "fixtures" / "github" / "agent-runs.json").read_text(encoding="utf-8"))
RESULTS = json.loads((ROOT / "tests" / "fixtures" / "agent" / "results.json").read_text(encoding="utf-8"))
JOB_SCRIPT = ROOT / "src" / "factory" / "project_files" / ".factory" / "agent" / "agent_job.py"
REPO = "owner/trusscalc"
AGENT_VERSION = "2.1.330 (Claude Code)"
CREDENTIAL = "CRED-trusscalc-1"

RUN_FORM = FORMS["GET repos/{owner}/{repo}/actions/runs/{run}/attempts/1"]
JOB_FORM = FORMS["GET repos/{owner}/{repo}/actions/runs/{run}/attempts/1/jobs"]["jobs"][0]
STEP_FORM = JOB_FORM["steps"][0]
ARTIFACT_FORM = FORMS["GET repos/{owner}/{repo}/actions/runs/{run}/artifacts"]["artifacts"][0]
RERUN_FORM = FORMS["after a re-run"]              # what GitHub answered for a run that was re-run
ANNOTATION_FORM = FORMS["GET repos/{owner}/{repo}/check-runs/{job}/annotations"]["annotation_of_a_time_limit"]

# scenario -> the result of the agent it ends with (a name in results.json), or None if it writes none
ENDS_BY_ITSELF = {"success": "success", "max_turns": "max_turns", "agent_error": "error_during_execution",
                  "model_not_available": "model_not_available", "secret_found": "success", "no_report": "success",
                  "invalid_report": "success", "result_unreadable": None, "step_timeout": None, "order_refused": None,
                  "install_failed": None, "duplicate": None, "cancelled_waiting": None}
NEVER_ENDS = ("queued", "before_claim", "slow", "ignores_terminate")
SCENARIOS = tuple(ENDS_BY_ITSELF) + NEVER_ENDS

STEPS = ("Set up job", "Refuse every attempt but the first", "Look for an earlier claim", CLAIM_STEP,
         "Write the report of a duplicate", ORDER_STEP, "Install the agent in the pinned version", AGENT_STEP,
         "Make the package", "Write the report", "Upload the change package", "Upload the report", "Complete job")


def job_script():
    """The module the factory ships for the agent job."""
    spec = importlib.util.spec_from_file_location("agent_job", JOB_SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


RECORDED_MODEL = "claude-haiku-5-5"       # the model of the recorded results
OTHER_MODEL = "claude-sonnet-5-5"         # a second model, in a derived result only


def _derived() -> dict[str, Any]:
    """Results that were not recorded, each made from the recorded `success` by the change its name says."""
    def success(number: int) -> dict[str, Any]:
        result = copy.deepcopy(RESULTS["success"])
        result["session_id"] = f"00000000-0000-4000-8000-{number:012d}"
        return result

    two = success(2)                       # a second model with its own counts; the totals raised by them
    two["modelUsage"][OTHER_MODEL] = {**two["modelUsage"][RECORDED_MODEL], "inputTokens": 512, "outputTokens": 40,
                                      "cacheReadInputTokens": 0, "cacheCreationInputTokens": 0, "costUSD": 0.0039,
                                      "canonicalModel": OTHER_MODEL}
    two["usage"]["input_tokens"] += 512
    two["usage"]["output_tokens"] += 40
    two["total_cost_usd"] += 0.0039

    error = copy.deepcopy(RESULTS["max_turns"])     # the recorded error result under the other subtype
    error.update(subtype="error_during_execution", session_id="00000000-0000-4000-8000-000000000005")
    del error["terminal_reason"]

    without = success(6)                   # no count, no model, no cost
    for name in ("usage", "modelUsage", "num_turns", "total_cost_usd"):
        del without[name]

    zero = success(7)                      # every count reported as 0
    zero.update(num_turns=0, total_cost_usd=0)
    for name in ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens", "output_tokens"):
        zero["usage"][name] = 0
    for name in ("inputTokens", "outputTokens", "cacheReadInputTokens", "cacheCreationInputTokens", "costUSD"):
        zero["modelUsage"][RECORDED_MODEL][name] = 0

    broken = success(8)                    # values that cannot be counts
    broken.update(num_turns="three", total_cost_usd=-5)
    broken["usage"].update(input_tokens=-8, cache_creation_input_tokens="3157", cache_read_input_tokens=16839.5)
    broken["modelUsage"][RECORDED_MODEL].update(inputTokens=None, cacheReadInputTokens=True, cacheCreationInputTokens=[1])
    return {"two_models": two, "error_during_execution": error, "without_usage": without, "zero_usage": zero,
            "broken_usage": broken}


RECORDED = ("success", "max_turns", "denied_tool", "model_not_available")
DERIVED = _derived()


def agent_result(name: str) -> dict[str, Any]:
    """A result of the agent, as a copy: recorded (`RECORDED`), or derived from a recorded one."""
    return copy.deepcopy(RESULTS[name] if name in RECORDED else DERIVED[name])


_ENVIRONMENT = threading.Lock()


def written_report(run_id: str, platform_run: int, *, result: Any = None, raw_result: bytes | None = None,
                   began: bool = True, exit_code: int | None = 0, start_failed: str | None = None,
                   package: dict[str, Any] | None = None, order_outcome: str = "success", agent_outcome: str = "success",
                   credential: str = CREDENTIAL, version: str | None = AGENT_VERSION, attempt: int = 1) -> bytes:
    """`agent-report.json` as the shipped script writes it from the files the steps of the job leave behind."""
    script = job_script()
    with tempfile.TemporaryDirectory(prefix="fake-job-") as tmp:
        work = Path(tmp)
        if began:
            (work / "agent-began").write_bytes(b"")
        if exit_code is not None:
            (work / "agent-exit").write_text(f"{exit_code}\n", encoding="utf-8")
        if raw_result is not None:
            (work / "result.json").write_bytes(raw_result)
        elif result is not None:
            (work / "result.json").write_text(json.dumps(result), encoding="utf-8")
        if version is not None:
            (work / "agent-version").write_text(version + "\n", encoding="utf-8")
        if start_failed is not None:
            (work / "start-failed.txt").write_text(start_failed, encoding="utf-8")
        if package is not None:
            (work / "package-state.json").write_text(json.dumps(package), encoding="utf-8")
        values = {"RUN_ID": run_id, "PLATFORM_RUN": str(platform_run), "RUN_ATTEMPT": str(attempt), "CREDENTIAL_ID": credential,
                  "ORDER_OUTCOME": order_outcome, "AGENT_OUTCOME": agent_outcome}
        with _ENVIRONMENT:
            before = {name: os.environ.get(name) for name in values}
            os.environ.update(values)
            try:
                report = script.build_report(work)
            finally:
                for name, value in before.items():
                    if value is None:
                        os.environ.pop(name, None)
                    else:
                        os.environ[name] = value
    return (json.dumps(report, indent=2, sort_keys=True) + "\n").encode("utf-8")


def _time(moment: datetime) -> str:
    return moment.strftime("%Y-%m-%dT%H:%M:%SZ")


@dataclass
class SimulatedRun:
    """One platform run of the agent job."""
    id: int
    run_id: str
    scenario: str
    created: datetime
    inputs: dict[str, str]
    cancelled: datetime | None = None
    rerun_attempts: int = 0
    result: Any = None                       # replaces the result of the scenario
    package: Any = None                      # replaces the prepared package: (patch, manifest)
    report: bytes | None = None              # replaces the report artifact
    files: dict[str, dict[str, bytes]] = field(default_factory=dict)


class FakePlatform(Platform):
    """GitHub for the adapter, simulated. The methods under "test hooks" are not part of `Platform`."""

    def __init__(self, clock, *, run_minutes: float = 1, timeout_as: str = "cancelled", work_orders=None) -> None:
        self.clock = clock
        self.run_time = timedelta(minutes=run_minutes)
        self.timeout_as = timeout_as
        # run identifier -> work order, for the prepared package; the caller may fill it later
        self.work_orders = work_orders if work_orders is not None else {}
        self.reachable = True
        self.lost: set[str] = set()                      # run identifiers GitHub does not answer for
        self.scenarios: dict[str, str] = {}              # also `start_refused` and `lost`, which act at the dispatch
        self.packages: dict[str, tuple[bytes, dict[str, Any]]] = {}   # run identifier -> package that replaces the prepared one
        self.default_scenario: str | None = "success"
        self.refuse_dispatch = False
        self.lose_next_dispatch_answer = False
        self.dispatches: list[dict[str, str]] = []
        self.cancels: list[int] = []
        self.calls: list[str] = []
        self._runs: list[SimulatedRun] = []
        self._lock = threading.RLock()

    # ------------------------------------------------------------- platform

    def runs(self, run_id: str) -> list[dict[str, Any]]:
        with self._lock:
            self._asked(f"runs {run_id}", run_id)
            return [self._run_answer(sim, latest=True) for sim in self._runs if sim.run_id == run_id]

    def latest(self) -> list[dict[str, Any]]:
        with self._lock:
            self._asked("latest", "")
            return [self._run_answer(sim, latest=True) for sim in reversed(self._runs[-100:])]

    def attempt(self, platform_run: int) -> dict[str, Any]:
        with self._lock:
            sim = self._sim(platform_run)
            self._asked(f"attempt {platform_run}", sim.run_id)
            return self._run_answer(sim, latest=False)

    def jobs(self, platform_run: int) -> list[dict[str, Any]]:
        with self._lock:
            sim = self._sim(platform_run)
            self._asked(f"jobs {platform_run}", sim.run_id)
            return self._jobs_answer(sim)

    def annotations(self, job: int) -> list[dict[str, Any]]:
        with self._lock:
            sim = self._sim(job - 1_000_000_000)
            self._asked(f"annotations {job}", sim.run_id)
            state, conclusion, _ = self._state(sim)
            if state == "completed" and conclusion == "cancelled" and sim.cancelled is None and sim.scenario != "cancelled_waiting":
                note = copy.deepcopy(ANNOTATION_FORM)
                note["message"] = f"The job has exceeded the maximum execution time of {sim.inputs['job_minutes']}m0s"
                return [note]
            return []

    def artifact(self, platform_run: int, name: str) -> dict[str, bytes] | None:
        with self._lock:
            sim = self._sim(platform_run)
            self._asked(f"artifact {platform_run} {name}", sim.run_id)
            return copy.deepcopy(self._artifacts(sim).get(name))

    def dispatch(self, inputs: dict[str, str]) -> None:
        with self._lock:
            self._asked("dispatch", inputs["run_id"])
            scenario = self.scenarios.get(inputs["run_id"], self.default_scenario)
            if self.refuse_dispatch or scenario == "start_refused":
                raise PlatformError("gh workflow run failed: HTTP 422: Workflow does not have 'workflow_dispatch' trigger", refused=True)
            self.dispatches.append(dict(inputs))
            if scenario == "lost":                        # the run exists, and GitHub stops answering for it
                scenario = "success"
                self.lost.add(inputs["run_id"])
            earlier = [sim for sim in self._runs if sim.run_id == inputs["run_id"] and self._claimed(sim)]
            self.add_run(inputs["run_id"], "duplicate" if earlier else scenario, inputs=inputs)
            if self.lose_next_dispatch_answer:
                self.lose_next_dispatch_answer = False
                raise PlatformError("gh workflow run could not be run: TimeoutExpired")

    def cancel(self, platform_run: int) -> None:
        with self._lock:
            sim = self._sim(platform_run)
            self._asked(f"cancel {platform_run}", sim.run_id)
            self.cancels.append(platform_run)
            if sim.scenario != "ignores_terminate" and self._state(sim)[0] != "completed":
                sim.cancelled = self.clock.now()

    # ----------------------------------------------------------- test hooks

    def add_run(self, run_id: str, scenario: str, *, inputs: dict[str, str] | None = None, created: datetime | None = None,
                result: Any = None, package: Any = None, report: bytes | None = None) -> SimulatedRun:
        """A platform run named `agent <run_id>` that behaves as the scenario says. Returns it."""
        if scenario not in SCENARIOS:
            raise ValueError(f"unknown scenario {scenario!r}; known: {', '.join(SCENARIOS)}")
        with self._lock:
            order = self.work_orders.get(run_id)
            limits = order["limits"] if order else {"turns": 30, "time_minutes": 20}
            inputs = inputs or {"run_id": run_id, "turns": str(limits["turns"]), "agent_minutes": str(limits["time_minutes"]),
                                "job_minutes": str(limits["time_minutes"] + 10)}
            sim = SimulatedRun(1_000_000_001 + len(self._runs), run_id, scenario, created or self.clock.now(), dict(inputs),
                               result=result, package=package, report=report)
            self._runs.append(sim)
            return sim

    def rerun(self, platform_run: int) -> None:
        """Someone re-runs an ended platform run: a later attempt, refused in its first step, that uploads nothing.

        As GitHub did on 28 Nov 2026 (tests/fixtures/github/agent-runs.json, "after a re-run"): the run, the
        job and the steps of the first attempt stay as they were, and its artifacts are not handed out any more.
        """
        with self._lock:
            sim = self._sim(platform_run)
            if self._state(sim)[0] != "completed":
                raise ValueError("only an ended run can be re-run")
            sim.rerun_attempts += 1

    def platform_runs(self, run_id: str) -> list[SimulatedRun]:
        with self._lock:
            return [sim for sim in self._runs if sim.run_id == run_id]

    def executions(self, run_id: str) -> int:
        """How many platform runs of this identifier reached the step that runs the agent."""
        with self._lock:
            return sum(1 for sim in self._runs if sim.run_id == run_id and self._agent_ran(sim))

    # ------------------------------------------------------------ internals

    def _asked(self, call: str, run_id: str) -> None:
        self.calls.append(call)
        if not self.reachable or run_id in self.lost:
            raise PlatformError("gh api could not be run: TimeoutExpired")

    def _sim(self, platform_run: int) -> SimulatedRun:
        for sim in self._runs:
            if sim.id == int(platform_run):
                return sim
        raise PlatformError("gh api failed: gh: Not Found (HTTP 404)", refused=True)

    def _claimed(self, sim: SimulatedRun) -> bool:
        return sim.scenario not in ("queued", "before_claim", "duplicate", "cancelled_waiting")

    def _agent_ran(self, sim: SimulatedRun) -> bool:
        return self._claimed(sim) and sim.scenario not in ("order_refused", "install_failed")

    def _state(self, sim: SimulatedRun) -> tuple[str, str | None, datetime | None]:
        """(status, conclusion, time of the end) of the first attempt, now."""
        now = self.clock.now()
        if sim.scenario == "queued":
            return ("completed", "cancelled", sim.cancelled) if sim.cancelled else ("queued", None, None)
        if sim.scenario == "cancelled_waiting":
            return "completed", "cancelled", sim.created
        if sim.scenario == "ignores_terminate":
            return "in_progress", None, None
        ends: list[tuple[datetime, str]] = []
        if sim.scenario in ENDS_BY_ITSELF:
            failure = sim.scenario in ("no_report", "step_timeout", "order_refused", "install_failed")
            ends.append((sim.created + self.run_time, "failure" if failure else "success"))
        ends.append((sim.created + timedelta(minutes=int(sim.inputs["job_minutes"])),
                     "timed_out" if self.timeout_as == "timed_out" else "cancelled"))
        if sim.cancelled is not None:
            ends.append((sim.cancelled, "cancelled"))
        when, conclusion = min(ends, key=lambda end: end[0])
        return ("completed", conclusion, when) if when <= now else ("in_progress", None, None)

    def _run_answer(self, sim: SimulatedRun, latest: bool) -> dict[str, Any]:
        state, conclusion, ended = self._state(sim)
        answer = copy.deepcopy(RUN_FORM)
        answer.update(id=sim.id, name="factory-agent", path=".github/workflows/factory-agent.yml",
                      display_title=f"agent {sim.run_id}", event="workflow_dispatch", status=state, conclusion=conclusion,
                      html_url=f"https://github.com/{REPO}/actions/runs/{sim.id}", head_branch="main",
                      repository={"full_name": REPO}, head_repository={"full_name": REPO}, created_at=_time(sim.created),
                      updated_at=_time(ended or self.clock.now()), run_started_at=_time(sim.created), run_attempt=1)
        if latest and sim.rerun_attempts:
            # the list of runs shows the latest attempt: refused in its first step
            later = RERUN_FORM["GET repos/{owner}/{repo}/actions/runs/{run}"]
            answer.update(run_attempt=1 + sim.rerun_attempts, status=later["status"], conclusion=later["conclusion"],
                          updated_at=_time(self.clock.now()), run_started_at=_time(self.clock.now()),
                          previous_attempt_url=f"https://api.github.com/repos/{REPO}/actions/runs/{sim.id}/attempts/{sim.rerun_attempts}")
        return answer

    def _jobs_answer(self, sim: SimulatedRun) -> list[dict[str, Any]]:
        state, conclusion, ended = self._state(sim)
        if sim.scenario in ("queued", "cancelled_waiting"):
            return []
        done = state == "completed"
        by_itself = done and sim.cancelled is None and conclusion in ("success", "failure")

        def outcome(name: str) -> tuple[str, str | None]:
            """(status, conclusion) of one step."""
            claimed = self._claimed(sim)
            if name in ("Set up job", "Refuse every attempt but the first", "Look for an earlier claim"):
                return "completed", "success"
            if name == CLAIM_STEP:
                if sim.scenario == "before_claim":
                    return "queued", None
                return "completed", "success" if claimed else "skipped"
            if name == "Write the report of a duplicate":
                return "completed", "success" if sim.scenario == "duplicate" else "skipped"
            if not claimed:
                return ("completed", "success" if sim.scenario == "duplicate" else "skipped") if name in ("Upload the report", "Complete job") \
                    else ("completed", "skipped")
            if name == ORDER_STEP:
                return "completed", "failure" if sim.scenario == "order_refused" else "success"
            if sim.scenario == "order_refused":
                return "completed", "success" if name in ("Write the report", "Upload the report", "Complete job") else "skipped"
            if name == "Install the agent in the pinned version":
                return "completed", "failure" if sim.scenario == "install_failed" else "success"
            if sim.scenario == "install_failed":
                return "completed", "success" if name in ("Write the report", "Upload the report", "Complete job") else "skipped"
            if name == AGENT_STEP:
                if not done:
                    return "in_progress", None
                if not by_itself:
                    return "completed", "cancelled"
                return "completed", "failure" if sim.scenario == "step_timeout" else "success"
            if not done:
                return "queued", None
            if not by_itself:
                return "completed", "cancelled" if name != "Complete job" else "success"
            artifacts = self._uploaded(sim)
            if name == "Make the package":
                return "completed", "skipped" if sim.scenario == "step_timeout" else "success"
            if name == "Upload the change package":
                return "completed", "success" if "change-package" in artifacts else "skipped"
            if name == "Upload the report":
                return "completed", "failure" if sim.scenario == "no_report" else "success"
            return "completed", "success"

        job = copy.deepcopy(JOB_FORM)
        job.update(id=sim.id + 1_000_000_000, run_id=sim.id, run_attempt=1, workflow_name="factory-agent", name="agent",
                   html_url=f"https://github.com/{REPO}/actions/runs/{sim.id}/job/{sim.id + 1_000_000_000}",
                   status="completed" if done else "in_progress", conclusion=conclusion,
                   created_at=_time(sim.created), started_at=_time(sim.created), completed_at=_time(ended) if ended else None)
        job["steps"] = []
        for number, name in enumerate(STEPS, start=1):
            step = copy.deepcopy(STEP_FORM)
            status, result = outcome(name)
            step.update(name=name, number=number, status=status, conclusion=result,
                        started_at=_time(sim.created), completed_at=_time(ended) if ended and status == "completed" else None)
            job["steps"].append(step)
        return [job]

    def _artifacts(self, sim: SimulatedRun) -> dict[str, dict[str, bytes]]:
        """What the first attempt uploaded, as far as GitHub hands it out now.

        Nothing before it ended; nothing if the job itself was ended; nothing after a re-run.
        """
        if sim.rerun_attempts:
            return {}                                     # the recorded list of artifacts after a re-run is empty
        return self._uploaded(sim)

    def _uploaded(self, sim: SimulatedRun) -> dict[str, dict[str, bytes]]:
        """What the first attempt uploaded."""
        state, conclusion, _ = self._state(sim)
        if state != "completed" or sim.scenario in ("queued", "cancelled_waiting", "no_report"):
            return {}
        if sim.scenario == "duplicate":
            return {"agent-report": {"agent-report.json": json.dumps(
                {"schema": "factory/agent-report/1", "run_id": sim.run_id, "platform_run": {"id": sim.id, "attempt": 1},
                 "duplicate": True}).encode("utf-8")}}
        if conclusion in ("cancelled", "timed_out"):
            return {}                                     # the job was ended: the step that writes the report did not run
        if sim.scenario == "invalid_report":
            return {"agent-report": {"agent-report.json": sim.report or b"{ this is not JSON"}}
        common = dict(run_id=sim.run_id, platform_run=sim.id)
        made: dict[str, dict[str, bytes]] = {}
        if sim.scenario == "order_refused":
            report = written_report(began=False, exit_code=None, order_outcome="failure", agent_outcome="skipped", version=None,
                                    start_failed="the access identifier of the repository is not the one of the work order: "
                                                 "the access was replaced after the run was dispatched", **common)
        elif sim.scenario == "install_failed":
            report = written_report(began=False, exit_code=None, agent_outcome="skipped", version=None, **common)
        elif sim.scenario == "step_timeout":
            report = written_report(began=True, exit_code=None, agent_outcome="failure", **common)
        elif sim.scenario == "result_unreadable":
            report = written_report(raw_result=b"Killed\n", exit_code=137, **common)
        else:
            result = sim.result if sim.result is not None else agent_result(ENDS_BY_ITSELF[sim.scenario])
            succeeded = result.get("subtype") == "success" and result.get("is_error") is not True
            exit_code = 0 if succeeded else 1
            state_of_package = {"made": False, "reason": "the agent did not end with success", "secret_found": False}
            if succeeded and sim.scenario == "secret_found":
                state_of_package = {"made": False, "reason": "the secret scanner found a possible secret in the changes", "secret_found": True}
            elif succeeded:
                patch, manifest = sim.package or self.packages.get(sim.run_id) or self._prepared(sim)
                made["change-package"] = {"change.patch": patch, "manifest.json": json.dumps(manifest).encode("utf-8")}
                state_of_package = {"made": True, "reason": None, "secret_found": False, "sha256": manifest.get("sha256"),
                                    "files": len(manifest.get("files", []))}
            report = written_report(result=result, exit_code=exit_code, package=state_of_package, **common)
        made["agent-report"] = {"agent-report.json": sim.report or report}
        return made

    def _prepared(self, sim: SimulatedRun) -> tuple[bytes, dict[str, Any]]:
        order = self.work_orders.get(sim.run_id)
        base = order["base_commit"] if order else "3f2c1a9b8e7d6c5b4a3928170615f4e3d2c1b0a9"
        first = order["allowed_paths"][0] if order else "src/trusscalc/"
        path = first + f"changed_by_{sim.run_id}.txt" if first.endswith("/") else first
        package = make_package(sim.run_id, base, path, f"prepared change of the simulated agent job\nrun {sim.run_id}\n")
        return package.patch, package.manifest


def as_archive(files: dict[str, bytes]) -> bytes:
    """The files of an artifact as the archive GitHub hands out."""
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as zipped:
        for name, content in files.items():
            zipped.writestr(name, content)
    return buffer.getvalue()
