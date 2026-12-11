"""Tests of the test adapter and of the shared parts of the contract that the
conformance tests do not cover: every scenario once, the clock, the test hooks,
the check of a package and the registry."""

import ast
import copy
import hashlib
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from factory.adapters import (
    COMPLETED, CONTRACT_VERSION, FAILED, INTERRUPTED, AgentAdapter, Clock, CollectRefused, Ended, FakeClock,
    NotFound, Package, Running, StartRefused, Started, TerminationRequested, UnknownAdapter, Unresolved,
    adapter_names, check_package, get_adapter,
)
from factory.adapters.scripted import (
    OTHER_RUN, OUTSIDE_PATH, PROTECTED_PATH, SCENARIOS, AnswerLost, ScenarioMissing, ScriptedAdapter, make_package,
)
from factory.records import load_record

ROOT = Path(__file__).resolve().parents[2]
WORK_ORDER = load_record(ROOT / "tests" / "fixtures" / "records" / "valid" / "workorder.yaml")
RUN = WORK_ORDER["run"]
LIMIT = WORK_ORDER["limits"]["time_minutes"] + 10      # time limit plus the setup margin


@pytest.fixture
def clock():
    return FakeClock()


@pytest.fixture
def adapter(clock):
    return ScriptedAdapter(clock)


def started(adapter, scenario, package=None):
    adapter.set_scenario(RUN, scenario, package)
    return adapter.start(WORK_ORDER)


# ------------------------------------------------------------------ scenarios

@pytest.mark.req("IR-004")
def test_there_are_exactly_the_eleven_scenarios_of_the_contract():
    assert SCENARIOS == ("success", "start_refused", "agent_error", "turn_limit", "slow", "ignores_terminate",
                         "lost", "no_report", "protected_change", "outside_paths", "wrong_manifest")


@pytest.mark.req("IR-004")
@pytest.mark.parametrize("scenario,end,has_package", [
    ("success", Ended(COMPLETED, "none"), True),
    ("agent_error", Ended(FAILED, "agent_error"), False),
    ("turn_limit", Ended(FAILED, "turn_limit"), False),
    ("no_report", Ended(FAILED, "agent_error"), False),
    ("protected_change", Ended(COMPLETED, "none"), True),
    ("outside_paths", Ended(COMPLETED, "none"), True),
    ("wrong_manifest", Ended(COMPLETED, "none"), False),
])
def test_scenario_that_ends_by_itself(adapter, clock, scenario, end, has_package):
    assert started(adapter, scenario) == Started(RUN)
    assert adapter.status(RUN) == Running(clock.now())
    start = clock.now()
    clock.advance(1)
    assert adapter.status(RUN) == end
    result = adapter.collect(RUN)
    assert (result.started, result.ended) == (start, start + timedelta(minutes=1))
    assert (result.package is not None) == has_package


@pytest.mark.req("IR-004", "FR-066")
def test_scenario_start_refused_starts_nothing(adapter):
    assert started(adapter, "start_refused") == StartRefused("start_failed")
    assert adapter.status(RUN) == NotFound()
    assert adapter.executions(RUN) == 0


@pytest.mark.req("IR-004", "IR-006")
def test_scenario_slow_runs_until_its_time_limit_on_the_fake_clock(adapter, clock):
    started(adapter, "slow")
    start = clock.now()
    clock.advance(LIMIT - 0.5)
    assert adapter.status(RUN) == Running(start)
    clock.advance(0.5)
    assert adapter.status(RUN) == Ended(INTERRUPTED, "time_limit")
    assert adapter.collect(RUN).ended == start + timedelta(minutes=LIMIT)


@pytest.mark.req("IR-004", "IR-006")
def test_scenario_slow_ends_cancelled_when_terminated(adapter, clock):
    started(adapter, "slow")
    clock.advance(2)
    assert adapter.terminate(RUN) == TerminationRequested(RUN)
    assert adapter.status(RUN) == Ended(INTERRUPTED, "cancelled")
    clock.advance(LIMIT)
    assert adapter.status(RUN) == Ended(INTERRUPTED, "cancelled")     # a later limit does not change the end
    assert adapter.terminate(RUN) == TerminationRequested(RUN)        # terminating again changes nothing
    assert adapter.collect(RUN).reason == "cancelled"


@pytest.mark.req("IR-006")
def test_terminate_after_the_end_does_not_change_the_end(adapter, clock):
    started(adapter, "success")
    clock.advance(1)
    adapter.terminate(RUN)
    assert adapter.status(RUN) == Ended(COMPLETED, "none")
    assert adapter.terminate("RUN-20261124T000000Z-ffffff") == TerminationRequested("RUN-20261124T000000Z-ffffff")


@pytest.mark.req("IR-004", "IR-006", "IR-007")
def test_scenario_ignores_terminate_stays_running_and_becomes_unresolved(adapter, clock):
    started(adapter, "ignores_terminate")
    clock.advance(LIMIT + 60)
    assert isinstance(adapter.status(RUN), Running)                   # not even its time limit ends it
    adapter.terminate(RUN)
    clock.advance(4.9)
    assert isinstance(adapter.status(RUN), Running)
    clock.advance(0.1)
    assert isinstance(adapter.status(RUN), Unresolved)


@pytest.mark.req("IR-004", "IR-007")
def test_scenario_lost_is_unresolved_until_the_connection_is_restored(adapter, clock):
    assert started(adapter, "lost") == Started(RUN)
    clock.advance(1)
    assert isinstance(adapter.status(RUN), Unresolved)
    assert isinstance(adapter.start(WORK_ORDER), Unresolved)
    with pytest.raises(CollectRefused):
        adapter.collect(RUN)
    adapter.restore_connection(RUN)
    assert adapter.status(RUN) == Ended(COMPLETED, "none")            # found again by its identifier
    assert adapter.executions(RUN) == 1


@pytest.mark.req("IR-004")
def test_packages_of_the_prepared_changes(adapter, clock):
    """The adapter returns them and does not judge them; the core's check is package 07."""
    expected = {"success": "src/trusscalc/changed_by_RUN-20261124T201500Z-000000.txt",
                "protected_change": PROTECTED_PATH, "outside_paths": OUTSIDE_PATH}
    for number, (scenario, path) in enumerate(expected.items()):
        order = {**copy.deepcopy(WORK_ORDER), "run": f"RUN-20261124T20150{number}Z-00000{number}"}
        adapter.set_scenario(order["run"], scenario)
        adapter.start(order)
        clock.advance(1)
        package = adapter.collect(order["run"]).package
        assert package.manifest["files"] == [path]
        assert f"+++ b/{path}".encode() in package.patch
        assert package.manifest["sha256"] == hashlib.sha256(package.patch).hexdigest()
    assert not OUTSIDE_PATH.startswith(tuple(WORK_ORDER["allowed_paths"]))
    assert PROTECTED_PATH.startswith("tests/")


@pytest.mark.req("IR-004")
def test_scenario_wrong_manifest_names_another_run(adapter, clock):
    started(adapter, "wrong_manifest")
    clock.advance(1)
    result = adapter.collect(RUN)
    assert result.package is None and OTHER_RUN in result.package_refused


@pytest.mark.support
def test_a_prepared_package_replaces_the_one_of_the_scenario(adapter, clock):
    own = make_package(RUN, WORK_ORDER["base_commit"], "src/trusscalc/forces.py", "def forces():\n    return []\n")
    started(adapter, "protected_change", own)
    clock.advance(1)
    assert adapter.collect(RUN).package == own


# ------------------------------------------------------------ rules of start

@pytest.mark.support
def test_start_without_a_scenario_is_an_error(adapter):
    with pytest.raises(ScenarioMissing):
        adapter.start(WORK_ORDER)
    with pytest.raises(ValueError):
        adapter.set_scenario(RUN, "something else")


@pytest.mark.support
def test_scenario_cannot_change_after_the_start(adapter):
    started(adapter, "slow")
    with pytest.raises(ValueError):
        adapter.set_scenario(RUN, "success")


# ----------------------------------------------------------------- test hooks

@pytest.mark.req("IR-007", "IR-008")
def test_hook_drop_next_start_answer_drops_exactly_one_answer(adapter):
    adapter.set_scenario(RUN, "slow")
    adapter.drop_next_start_answer()
    with pytest.raises(AnswerLost):
        adapter.start(WORK_ORDER)
    assert isinstance(adapter.status(RUN), Running)
    assert adapter.start(WORK_ORDER) == Started(RUN)
    assert adapter.executions(RUN) == 1


@pytest.mark.req("IR-007")
def test_hook_unreachable_platform_makes_every_status_unresolved(adapter):
    started(adapter, "slow")
    adapter.set_platform_reachable(False)
    assert isinstance(adapter.status(RUN), Unresolved)
    assert isinstance(adapter.status("RUN-20261124T000000Z-ffffff"), Unresolved)   # not NotFound: it could not be asked
    adapter.set_platform_reachable(True)
    assert isinstance(adapter.status(RUN), Running)
    assert adapter.status("RUN-20261124T000000Z-ffffff") == NotFound()


@pytest.mark.req("IR-008")
def test_hook_rerun_is_refused_and_only_possible_for_an_ended_run(adapter, clock):
    started(adapter, "success")
    with pytest.raises(ValueError):
        adapter.rerun(RUN)
    clock.advance(1)
    adapter.rerun(RUN)
    adapter.rerun(RUN)
    assert (adapter.executions(RUN), adapter.reruns_refused(RUN)) == (1, 2)


# ---------------------------------------------------------------------- clock

@pytest.mark.support
def test_fake_clock_moves_only_when_told_and_never_back():
    clock = FakeClock(datetime(2026, 1, 1, tzinfo=timezone.utc))
    assert clock.now() == clock.now() == datetime(2026, 1, 1, tzinfo=timezone.utc)
    clock.advance(90)
    assert clock.now() == datetime(2026, 1, 1, 1, 30, tzinfo=timezone.utc)
    with pytest.raises(ValueError):
        clock.advance(-1)


@pytest.mark.support
def test_clock_gives_utc_without_fractions_of_a_second():
    now = Clock().now()
    assert now.tzinfo == timezone.utc and now.microsecond == 0


# -------------------------------------------------------------- package check

def package(patch=b"diff --git a/a b/a\n", **changes):
    manifest = {"run_id": RUN, "base_commit": WORK_ORDER["base_commit"], "files": ["a"],
                "sha256": hashlib.sha256(patch).hexdigest(), "size": len(patch), **changes}
    return Package(patch, manifest)


@pytest.mark.support
def test_check_package_accepts_a_package_that_matches_run_base_hash_and_size():
    assert check_package(package(), WORK_ORDER) is None
    assert check_package(package(b"x" * (1024 * 1024)), WORK_ORDER) is None        # exactly 1 MiB


@pytest.mark.support
@pytest.mark.parametrize("candidate,word", [
    (None, "no package"),
    (package(run_id=OTHER_RUN), "run"),
    (package(base_commit="2" * 40), "base commit"),
    (package(sha256="0" * 64), "SHA-256"),
    (package(size=1), "bytes"),
    (package(b"x" * (1024 * 1024 + 1)), "limit"),
], ids=["missing", "run", "base", "hash", "size", "too large"])
def test_check_package_refuses_with_a_reason(candidate, word):
    assert word in check_package(candidate, WORK_ORDER)


# ------------------------------------------------------------------- registry

@pytest.mark.req("IR-001", "CR-023")
def test_registry_hands_out_the_drafting_agent_of_an_adapter_so_that_the_core_names_no_model():
    """RC-013: the model and the platform of the drafting job come from the registry, by the adapter the frame names."""
    from factory.adapters import drafting_model, drafting_platform
    assert drafting_model("test").startswith("claude-") and drafting_model("claude-code") == drafting_model("test")
    platform = drafting_platform("claude-code", "owner/name", "gh", workflow="factory-draft.yml", title="draft {}")
    assert type(platform).__name__ == "GhPlatform" and (platform.workflow, platform.title) == ("factory-draft.yml", "draft {}")
    with pytest.raises(UnknownAdapter, match="no drafting agent"):
        drafting_platform("test", "owner/name", "gh", workflow="factory-draft.yml", title="draft {}")
    with pytest.raises(UnknownAdapter):
        drafting_model("no-such-adapter")


@pytest.mark.req("IR-002")
def test_registry_returns_the_test_adapter_by_its_name(clock):
    adapter = get_adapter("test", clock=clock)
    assert isinstance(adapter, AgentAdapter)
    description = adapter.describe()
    assert (description.name, description.contract_version, description.agent) == ("test", CONTRACT_VERSION, "none")
    assert "test" in adapter_names()
    assert get_adapter("test") is not adapter                 # a new adapter each time
    with pytest.raises(UnknownAdapter):
        get_adapter("no-such-adapter")


@pytest.mark.req("IR-004", "CR-023")
def test_test_adapter_imports_nothing_that_could_call_a_model_a_network_or_a_process():
    """The test adapter makes no model call and has no access to a network or a repository."""
    forbidden = {"socket", "ssl", "http", "urllib", "requests", "httpx", "subprocess", "os", "shutil",
                 "pathlib", "tempfile", "asyncio", "multiprocessing", "anthropic", "openai"}
    tree = ast.parse((ROOT / "src" / "factory" / "adapters" / "scripted.py").read_text(encoding="utf-8"))
    imported = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported |= {alias.name.split(".")[0] for alias in node.names}
        elif isinstance(node, ast.ImportFrom):
            imported.add((node.module or "").split(".")[0])
        elif isinstance(node, ast.Call) and getattr(node.func, "id", "") in ("open", "exec", "eval", "__import__"):
            imported.add(node.func.id)
    assert imported & (forbidden | {"open", "exec", "eval", "__import__"}) == set()
    assert imported == {"__future__", "hashlib", "threading", "dataclasses", "datetime", "typing", "factory"}


@pytest.mark.support
def test_two_runs_make_distinct_changes_unless_the_adapter_is_told_to_repeat_itself(clock):
    """Found on GitHub, 27 Nov 2026: two runs with the identical change gave two commits with the same tree."""
    def package_of(adapter, number):
        order = {**copy.deepcopy(WORK_ORDER), "run": f"RUN-20261124T20150{number}Z-00000{number}"}
        adapter.start(order)
        clock.advance(1)
        return order["run"], adapter.collect(order["run"]).package

    distinct = get_adapter("test", clock=clock, default_scenario="success")
    (first_run, first), (second_run, second) = package_of(distinct, 1), package_of(distinct, 2)
    assert first.manifest["files"] == [f"src/trusscalc/changed_by_{first_run}.txt"]
    assert second.manifest["files"] == [f"src/trusscalc/changed_by_{second_run}.txt"]
    assert first.patch != second.patch and f"+run {first_run}".encode() in first.patch

    same = get_adapter("test", clock=clock, default_scenario="success", distinct_changes=False)
    (_, third), (_, fourth) = package_of(same, 3), package_of(same, 4)
    assert third.manifest["files"] == fourth.manifest["files"] == ["src/trusscalc/changed_by_the_test_adapter.txt"]
    assert third.patch == fourth.patch
