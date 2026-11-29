"""Conformance tests CT-01 to CT-17 of the adapter contract.

Specification: docs/03-architecture/spec/adapter-contract.md, section 8.
Every adapter passes the same tests (IR-002). They take the adapter through a
harness that knows how to cause each situation for that adapter.

The adapter `claude-code` is taken through a simulated platform
(tests/helpers/fake_platform.py): its answers have the form GitHub gave, and
the reports are written by the script the factory ships for the agent job.
This shows that the adapter keeps the contract for every answer the
specification names. It does not show what GitHub and Claude Code really do;
that is the work of the integration tests in
tests/integration/test_agent_github.py, which need real runs.

CT-11 and CT-13 are named in the specification with ADR-0002 only, which is not
a requirement identifier; they carry `support`. CT-05, CT-10 and CT-16 need the
core for their full statement and test here only the part of the adapter; each
says in its docstring what the later package adds.
"""

import copy
import hashlib
import itertools
import json
import subprocess
import threading
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator

from factory.adapters import (
    COMPLETED, FAILED, INTERRUPTED, NOT_REPORTED, PROVENANCE_FIELDS, Collected, CollectRefused, Ended,
    FakeClock, NotFound, Package, Running, StartRefused, Started, TerminationRequested, Unresolved,
    get_adapter,
)
from factory.adapters.scripted import OTHER_RUN, OUTSIDE_PATH, PROTECTED_PATH, make_package
from factory.records import load_record
from helpers.fake_platform import FakePlatform

ROOT = Path(__file__).resolve().parents[2]
WORK_ORDER = load_record(ROOT / "tests" / "fixtures" / "records" / "valid" / "workorder.yaml")
PROVENANCE_SCHEMA = json.loads((ROOT / "schemas" / "factory-run-1.schema.json").read_text(encoding="utf-8"))["properties"]["provenance"]

ALL_SCENARIOS = ("success", "start_refused", "agent_error", "turn_limit", "slow", "ignores_terminate",
                 "lost", "no_report", "protected_change", "outside_paths", "wrong_manifest")


class TestAdapterHarness:
    """Causes the situations of the conformance tests for the adapter `test`."""

    __test__ = False
    setup_margin = 10
    termination_timeout = 5

    def __init__(self, working_directory=None):
        self.clock = FakeClock()
        self.adapter = get_adapter("test", clock=self.clock, working_directory=working_directory)
        self._numbers = itertools.count(1)

    def work_order(self, scenario, package=None):
        """A work order for a new run that will behave as the scenario says."""
        order = copy.deepcopy(WORK_ORDER)
        number = next(self._numbers)
        order["run"] = f"RUN-20261124T2015{number:02d}Z-{number:06x}"
        self.adapter.set_scenario(order["run"], scenario, package)
        return order

    def advance(self, minutes):
        self.clock.advance(minutes)

    def let_it_end(self):
        """Enough time for a run that ends by itself."""
        self.clock.advance(1)

    def pass_time_limit(self, order):
        self.clock.advance(order["limits"]["time_minutes"] + self.setup_margin)

    def start_whose_answer_is_lost(self, order):
        """The run is registered and the answer of `start` never arrives: here, an error of the connection."""
        self.adapter.drop_next_start_answer()
        with pytest.raises(ConnectionError):
            self.adapter.start(order)

    def set_package(self, run_id, package):
        self.adapter.set_scenario(run_id, "success", package)

    def disconnect(self):
        self.adapter.set_platform_reachable(False)

    def reconnect(self):
        self.adapter.set_platform_reachable(True)

    def rerun(self, run_id):
        self.adapter.rerun(run_id)

    # The test adapter keeps what a run produced; a re-run takes nothing away.
    rerun_takes_the_results_away = False

    def adapter_that_looks_only_now(self):
        return self.adapter

    def executions(self, run_id):
        return self.adapter.executions(run_id)


class ClaudeCodeHarness:
    """Causes the situations of the conformance tests for the adapter `claude-code`, on a simulated platform."""

    __test__ = False
    setup_margin = 10
    termination_timeout = 5
    # scenario of the contract (section 7) -> how the simulated agent job behaves
    JOB = {"success": "success", "start_refused": "start_refused", "agent_error": "agent_error", "turn_limit": "max_turns",
           "slow": "slow", "ignores_terminate": "ignores_terminate", "lost": "lost", "no_report": "no_report",
           "protected_change": "success", "outside_paths": "success", "wrong_manifest": "success"}

    def __init__(self, working_directory=None):
        self.clock = FakeClock()
        self.orders = {}
        self.platform = FakePlatform(self.clock, work_orders=self.orders)
        self.adapter = get_adapter("claude-code", clock=self.clock, platform=self.platform,
                                   working_directory=working_directory, sleep=lambda seconds: None)
        self._numbers = itertools.count(1)

    def work_order(self, scenario, package=None):
        order = copy.deepcopy(WORK_ORDER)
        number = next(self._numbers)
        order["run"] = run_id = f"RUN-20261124T2015{number:02d}Z-{number:06x}"
        self.orders[run_id] = order
        self.platform.scenarios[run_id] = self.JOB[scenario]
        prepared = {"protected_change": (run_id, PROTECTED_PATH), "outside_paths": (run_id, OUTSIDE_PATH),
                    "wrong_manifest": (OTHER_RUN, "src/trusscalc/changed.txt")}.get(scenario)
        if package is None and prepared is not None:
            package = make_package(prepared[0], order["base_commit"], prepared[1], f"prepared change of scenario {scenario}\n")
        if package is not None:
            self.set_package(run_id, package)
        return order

    def advance(self, minutes):
        self.clock.advance(minutes)

    def let_it_end(self):
        self.clock.advance(1)

    def pass_time_limit(self, order):
        self.clock.advance(order["limits"]["time_minutes"] + self.setup_margin)

    def start_whose_answer_is_lost(self, order):
        """The run is dispatched and the answer never arrives: the adapter says that it does not know."""
        self.platform.lose_next_dispatch_answer = True
        assert isinstance(self.adapter.start(order), Unresolved)

    def set_package(self, run_id, package):
        self.platform.packages[run_id] = (package.patch, package.manifest)

    def disconnect(self):
        self.platform.reachable = False

    def reconnect(self):
        self.platform.reachable = True

    def rerun(self, run_id):
        for run in self.platform.platform_runs(run_id):
            self.platform.rerun(run.id)

    # GitHub does not hand out the artifacts of the first attempt after a re-run (finding of 28 Nov 2026).
    rerun_takes_the_results_away = True

    def adapter_that_looks_only_now(self):
        """An adapter that has read nothing of the run: a core that looks for the first time after the re-run."""
        return get_adapter("claude-code", clock=self.clock, platform=self.platform, sleep=lambda seconds: None,
                           work_orders=self.orders.get)

    def executions(self, run_id):
        return self.platform.executions(run_id)


HARNESSES = {"test": TestAdapterHarness, "claude-code": ClaudeCodeHarness}


@pytest.fixture(params=sorted(HARNESSES))
def harness(request):
    return HARNESSES[request.param]()


def ended(harness, scenario):
    """Start a run of a scenario that ends by itself and return (work order, status after its end)."""
    order = harness.work_order(scenario)
    assert harness.adapter.start(order) == Started(order["run"])
    harness.let_it_end()
    return order, harness.adapter.status(order["run"])


@pytest.mark.req("IR-007")
def test_ct01_status_finds_the_run_by_its_identifier_only(harness):
    order = harness.work_order("slow")
    assert isinstance(harness.adapter.status(order["run"]), NotFound)
    harness.adapter.start(order)
    status = harness.adapter.status(str(order["run"]))        # nothing but the identifier
    assert status == Running(harness.clock.now())
    harness.advance(3)
    assert isinstance(harness.adapter.status(order["run"]), Running)   # retrievable while the run continues


@pytest.mark.req("IR-008")
def test_ct02_two_starts_with_the_same_identifier_give_one_run(harness):
    order = harness.work_order("slow")
    first_start = harness.clock.now()
    first = harness.adapter.start(order)
    harness.advance(1)
    second = harness.adapter.start(order)
    assert first == second == Started(order["run"])
    assert harness.executions(order["run"]) == 1
    assert harness.adapter.status(order["run"]) == Running(first_start)   # still the run of the first start


@pytest.mark.req("IR-008")
def test_ct03_two_starts_at_the_same_time_give_one_run_that_runs_the_agent(harness):
    order = harness.work_order("slow")
    barrier = threading.Barrier(8)
    results = []

    def start():
        barrier.wait()
        results.append(harness.adapter.start(order))

    threads = [threading.Thread(target=start) for _ in range(8)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=30)
    assert results == [Started(order["run"])] * 8
    assert harness.executions(order["run"]) == 1


@pytest.mark.req("IR-007", "IR-008")
def test_ct04_run_is_found_after_the_answer_to_start_was_dropped(harness):
    order = harness.work_order("slow")
    harness.start_whose_answer_is_lost(order)
    assert isinstance(harness.adapter.status(order["run"]), Running)
    assert harness.adapter.start(order) == Started(order["run"])     # the repeated start starts nothing
    assert harness.executions(order["run"]) == 1


@pytest.mark.req("IR-005")
def test_ct05_completed_run_gives_exactly_one_outcome_and_a_conforming_provenance(harness):
    """Part of the adapter. Package 06 adds: the run record written from this result conforms to factory/run/1 (DR-026)."""
    order, status = ended(harness, "success")
    assert status == Ended(COMPLETED, "none")
    result = harness.adapter.collect(order["run"])
    assert isinstance(result, Collected)
    assert (result.execution, result.reason) == (COMPLETED, "none")
    assert result.started <= result.ended
    assert list(Draft202012Validator(PROVENANCE_SCHEMA).iter_errors(result.provenance)) == []
    assert result.package is not None and result.package_refused is None
    assert harness.adapter.collect(order["run"]) == result          # one outcome, the same every time
    harness.advance(60)
    assert harness.adapter.status(order["run"]) == status


@pytest.mark.req("IR-005")
@pytest.mark.parametrize("scenario,how", [("agent_error", "by itself"), ("turn_limit", "by itself"),
                                          ("no_report", "by itself"), ("slow", "time limit"), ("slow", "terminated")])
def test_ct06_failed_and_interrupted_always_carry_a_reason(harness, scenario, how):
    order = harness.work_order(scenario)
    harness.adapter.start(order)
    if how == "time limit":
        harness.pass_time_limit(order)
    elif how == "terminated":
        harness.adapter.terminate(order["run"])
    harness.let_it_end()
    status = harness.adapter.status(order["run"])
    assert isinstance(status, Ended) and status.execution in (FAILED, INTERRUPTED)
    assert status.reason != "none"
    result = harness.adapter.collect(order["run"])
    assert (result.execution, result.reason) == (status.execution, status.reason)
    for execution in (FAILED, INTERRUPTED):
        with pytest.raises(ValueError):
            Ended(execution, "none")                                 # the contract cannot even express it
    with pytest.raises(ValueError):
        Ended(COMPLETED, "agent_error")
    with pytest.raises(ValueError):
        Ended(FAILED, "package_rejected")                            # never reported by status


@pytest.mark.req("IR-006")
def test_ct07_run_that_exceeds_its_time_limit_ends_interrupted_time_limit(harness):
    order = harness.work_order("slow")
    harness.adapter.start(order)
    harness.advance(order["limits"]["time_minutes"] + harness.setup_margin - 1)
    assert isinstance(harness.adapter.status(order["run"]), Running)
    harness.advance(1)
    assert harness.adapter.status(order["run"]) == Ended(INTERRUPTED, "time_limit")
    result = harness.adapter.collect(order["run"])
    assert (result.execution, result.reason, result.package) == (INTERRUPTED, "time_limit", None)


@pytest.mark.req("IR-006", "IR-007")
def test_ct08_run_whose_termination_is_not_confirmed_is_unresolved_never_ended(harness):
    order = harness.work_order("ignores_terminate")
    harness.adapter.start(order)
    assert harness.adapter.terminate(order["run"]) == TerminationRequested(order["run"])
    harness.advance(harness.termination_timeout - 1)
    assert isinstance(harness.adapter.status(order["run"]), Running)
    for _ in range(5):
        harness.advance(order["limits"]["time_minutes"])
        status = harness.adapter.status(order["run"])
        assert isinstance(status, Unresolved) and not isinstance(status, Ended)
    with pytest.raises(CollectRefused):
        harness.adapter.collect(order["run"])


@pytest.mark.req("IR-005")
def test_ct09_collect_is_refused_while_a_run_is_not_ended(harness):
    never_started = harness.work_order("success")
    with pytest.raises(CollectRefused) as info:
        harness.adapter.collect(never_started["run"])
    assert isinstance(info.value.status, NotFound)

    running = harness.work_order("slow")
    harness.adapter.start(running)
    with pytest.raises(CollectRefused) as info:
        harness.adapter.collect(running["run"])
    assert isinstance(info.value.status, Running)

    harness.disconnect()
    with pytest.raises(CollectRefused) as info:
        harness.adapter.collect(running["run"])
    assert isinstance(info.value.status, Unresolved)


@pytest.mark.support
def test_ct10_refused_start_gives_start_refused_and_nothing_to_collect(harness):
    """Part of the adapter. Package 06 adds: the core writes the run record `failed`, `start_failed`,
    without a package, and a blocker `start_refused` (FR-066)."""
    order = harness.work_order("start_refused")
    assert harness.adapter.start(order) == StartRefused("start_failed")
    assert isinstance(harness.adapter.status(order["run"]), NotFound)
    assert harness.executions(order["run"]) == 0
    with pytest.raises(CollectRefused):
        harness.adapter.collect(order["run"])


def _package(run_id, base_commit, patch=b"diff --git a/src/trusscalc/x.py b/src/trusscalc/x.py\n"):
    return Package(patch, {"run_id": run_id, "base_commit": base_commit, "files": ["src/trusscalc/x.py"],
                           "sha256": hashlib.sha256(patch).hexdigest(), "size": len(patch)})


@pytest.mark.support
@pytest.mark.parametrize("wrong", ["run", "base"])
def test_ct11_package_whose_manifest_names_another_run_or_base_is_refused(harness, wrong):
    """ADR-0002, point 5: the package is matched to the run and the base commit."""
    run = "RUN-20261124T201599Z-999999" if wrong == "run" else None
    base = "1" * 40 if wrong == "base" else WORK_ORDER["base_commit"]
    order = harness.work_order("success")
    harness.set_package(order["run"], _package(run or order["run"], base))
    harness.adapter.start(order)
    harness.let_it_end()
    result = harness.adapter.collect(order["run"])
    assert result.package is None
    assert ("run" if wrong == "run" else "base commit") in result.package_refused

    matching = harness.work_order("success")
    harness.set_package(matching["run"], _package(matching["run"], WORK_ORDER["base_commit"]))
    harness.adapter.start(matching)
    harness.let_it_end()
    assert harness.adapter.collect(matching["run"]).package_refused is None


def _filled_or_not_reported(value, name=""):
    if isinstance(value, dict):
        return all(_filled_or_not_reported(v, key) for key, v in value.items())
    if name == "billed_cost_usd" and value is None:
        return True                    # filled: null says that a run under a subscription has no cost of its own
    return value == NOT_REPORTED or value not in ("", None)


@pytest.mark.req("IR-040", "DR-021")
@pytest.mark.parametrize("scenario", ["success", "agent_error", "turn_limit", "no_report", "protected_change",
                                      "outside_paths", "wrong_manifest", "slow"])
def test_ct12_every_provenance_field_is_filled_or_not_reported(harness, scenario):
    order = harness.work_order(scenario)
    harness.adapter.start(order)
    harness.pass_time_limit(order)
    provenance = harness.adapter.collect(order["run"]).provenance
    assert tuple(provenance) == PROVENANCE_FIELDS
    assert _filled_or_not_reported(provenance)
    assert list(Draft202012Validator(PROVENANCE_SCHEMA).iter_errors(provenance)) == []
    description = harness.adapter.describe()
    assert provenance["adapter"] == {"name": description.name, "version": description.version}
    assert provenance["model_requested"] == order["model_requested"]


def _snapshot(folder):
    """Every file below the folder, the Git folder included, with the hash of its content."""
    return {str(p.relative_to(folder)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(folder.rglob("*")) if p.is_file()}


@pytest.mark.support
@pytest.mark.parametrize("name", sorted(HARNESSES))
def test_ct13_no_operation_writes_to_a_repository(name, tmp_path, monkeypatch):
    """ADR-0002: the adapter never writes to a repository. Refs, index and working tree stay as they are."""
    repo = tmp_path / "project"
    repo.mkdir()

    def git(*args):
        return subprocess.run(["git", "-C", str(repo), "-c", "user.name=Test", "-c", "user.email=test@example.invalid",
                               "-c", "commit.gpgsign=false", *args], check=True, capture_output=True, text=True).stdout

    git("init", "--quiet", "--initial-branch=main")
    (repo / "src").mkdir()
    (repo / "src" / "module.py").write_text("x = 1\n", encoding="utf-8", newline="\n")
    git("add", "--all")
    git("commit", "--quiet", "--message", "start")
    (repo / "untracked.txt").write_text("left alone\n", encoding="utf-8", newline="\n")
    refs, status = git("for-each-ref"), git("status", "--porcelain")
    before = _snapshot(repo)

    monkeypatch.chdir(repo)
    harness = HARNESSES[name](working_directory=repo)
    for scenario in ALL_SCENARIOS:
        order = harness.work_order(scenario)
        harness.adapter.start(order)
        harness.adapter.status(order["run"])
        harness.let_it_end()
        harness.adapter.terminate(order["run"])
        harness.pass_time_limit(order)
        harness.adapter.status(order["run"])
        try:
            harness.adapter.collect(order["run"])
        except CollectRefused:
            pass
        harness.adapter.describe()

    assert _snapshot(repo) == before                 # nothing created, changed or removed, also not under .git
    assert (git("for-each-ref"), git("status", "--porcelain")) == (refs, status)


@pytest.mark.req("IR-005", "IR-040")
def test_ct14_run_without_a_report_has_an_explicit_outcome_and_unreported_agent_fields(harness):
    order, status = ended(harness, "no_report")
    assert status == Ended(FAILED, "agent_error")
    result = harness.adapter.collect(order["run"])
    assert (result.execution, result.reason) == (FAILED, "agent_error")
    assert result.package is None and result.package_refused
    provenance = result.provenance
    assert provenance["agent"]["version"] == NOT_REPORTED
    assert provenance["model_reported"] == provenance["usage"] == provenance["session"] == NOT_REPORTED


@pytest.mark.req("IR-007", "IR-008")
def test_ct15_start_while_the_status_is_unresolved_dispatches_nothing(harness):
    order = harness.work_order("success")
    harness.disconnect()
    assert isinstance(harness.adapter.status(order["run"]), Unresolved)
    assert isinstance(harness.adapter.start(order), Unresolved)
    harness.reconnect()
    assert isinstance(harness.adapter.status(order["run"]), NotFound)
    assert harness.executions(order["run"]) == 0


@pytest.mark.req("IR-005")
def test_ct16_completed_run_whose_package_is_refused_reports_the_refusal(harness):
    """Part of the adapter: `collect` reports the refused package. Package 07 adds: the core fixes the
    final outcome `failed`, `package_rejected`, also when its own check refuses the package (ADR-0002)."""
    order, status = ended(harness, "wrong_manifest")
    assert status == Ended(COMPLETED, "none")
    result = harness.adapter.collect(order["run"])
    assert (result.execution, result.reason) == (COMPLETED, "none")   # the platform run; not the final outcome
    assert result.package is None
    assert "manifest names the run" in result.package_refused


@pytest.mark.req("IR-007", "IR-008")
def test_ct17_rerun_does_not_run_the_agent_again_and_never_gives_another_outcome(harness):
    """After a re-run the outcome is the one from before, or none (`Unresolved`), never another one.

    None is the case of an adapter whose platform no longer hands out what the first attempt produced
    (adapter contract, section 4.3): it then reports no outcome, and `collect` is refused.
    """
    order, status = ended(harness, "success")
    collected = harness.adapter.collect(order["run"])
    harness.rerun(order["run"])
    harness.advance(5)
    assert harness.executions(order["run"]) == 1
    # the adapter that collected before the re-run keeps what it read
    assert harness.adapter.status(order["run"]) == status
    assert harness.adapter.collect(order["run"]) == collected
    assert harness.adapter.start(order) == Started(order["run"])
    # an adapter that looks for the first time after the re-run
    late = harness.adapter_that_looks_only_now()
    after = late.status(order["run"])
    if harness.rerun_takes_the_results_away:
        assert after == Unresolved("a re-run replaced the artifacts of the first attempt")
        with pytest.raises(CollectRefused):
            late.collect(order["run"])
        assert late.start(order) == after                  # CT-15: nothing is dispatched while the status is unknown
    else:
        assert after == status and late.collect(order["run"]) == collected
        assert late.start(order) == Started(order["run"])
    assert harness.executions(order["run"]) == 1
