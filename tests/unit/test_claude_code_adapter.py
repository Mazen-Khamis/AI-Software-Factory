"""Tests of the adapter `claude-code` against a simulated platform and recorded forms.

Specifications: adapter contract, section 4 (the table of 4.3, the start of 4.4, `terminate`, `collect`);
model provider, section 5 and the tests MP-02, MP-06 (the part that needs no run), MP-08, MP-09, MP-11.

The platform is tests/helpers/fake_platform.py: answers in the form GitHub gave on 28 Nov 2026, reports
written by the shipped script of the job. The results of the agent were recorded from Claude Code 2.1.330 on
28 Nov 2026, outside the job, and cleaned; a few are derived from them (tests/helpers/fake_platform.py).
What GitHub and Claude Code do in the job is shown only by the integration tests of work package 11.
"""

import copy
import json
import math
import threading
from datetime import timedelta
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator

from factory.adapters import (
    COMPLETED, FAILED, INTERRUPTED, NOT_REPORTED, PROVENANCE_FIELDS, CollectRefused, Ended, FakeClock, NotFound,
    Pending, Running, StartRefused, Started, TerminationRequested, Unresolved, get_adapter,
)
from factory.adapters import claude_code
from factory.adapters.claude_code import (
    ClaudeCodeAdapter, GhPlatform, PlatformError, outcome_of, provenance_of, read_report, usage_of,
)
from factory.records import load_record
from helpers.fake_platform import CREDENTIAL, FORMS, FakePlatform, agent_result, as_archive, written_report

ROOT = Path(__file__).resolve().parents[2]
WORK_ORDER = load_record(ROOT / "tests" / "fixtures" / "records" / "valid" / "workorder.yaml")
PROVENANCE_SCHEMA = json.loads((ROOT / "schemas" / "factory-run-1.schema.json").read_text(encoding="utf-8"))["properties"]["provenance"]
RUN = WORK_ORDER["run"]
KINDS = ("input", "output", "cache_creation", "cache_read")
USAGE_FIELDS = ("billing", "source", "models", "tokens", "estimated_cost_usd", "billed_cost_usd", "turns")


@pytest.fixture
def clock():
    return FakeClock()


@pytest.fixture
def platform(clock):
    return FakePlatform(clock, work_orders={RUN: WORK_ORDER})


@pytest.fixture
def adapter(clock, platform, tmp_path):
    return ClaudeCodeAdapter(clock=clock, platform=platform, working_directory=tmp_path, sleep=lambda seconds: None,
                             work_orders=lambda run_id: WORK_ORDER if run_id == RUN else None)


def ended(adapter, platform, clock, scenario, **options):
    """A platform run of the scenario that has ended, and what the adapter says about it."""
    platform.add_run(RUN, scenario, **options)
    clock.advance(2)
    return adapter.status(RUN)


# ------------------------------------------------------------ describe

@pytest.mark.req("IR-002")
def test_describe_and_the_registry():
    described = get_adapter("claude-code", platform=FakePlatform(FakeClock())).describe()
    assert (described.name, described.agent, described.contract_version) == ("claude-code", "Claude Code", "1")
    with pytest.raises(ValueError, match="needs the project repository"):
        get_adapter("claude-code")


# ----------------------------------------------- the table of section 4.3

@pytest.mark.req("IR-007")
def test_no_run_with_the_name_is_not_found(adapter, platform):
    platform.add_run("RUN-20261124T201503Z-ffffff", "success")           # another identifier
    assert adapter.status(RUN) == NotFound()


@pytest.mark.req("IR-007")
@pytest.mark.parametrize("scenario", ["queued", "before_claim"])
def test_queued_or_in_progress_before_the_claim_is_pending(adapter, platform, scenario):
    platform.add_run(RUN, scenario)
    assert adapter.status(RUN) == Pending()


@pytest.mark.req("IR-007")
def test_authoritative_run_in_progress_is_running_with_the_time_the_job_started(adapter, platform, clock):
    started = clock.now()
    platform.add_run(RUN, "slow")
    clock.advance(3)
    assert adapter.status(RUN) == Running(started)


@pytest.mark.req("IR-005", "IR-007")
@pytest.mark.parametrize("scenario,expected", [
    ("success", (COMPLETED, "none")),                    # completed, report says success
    ("max_turns", (FAILED, "turn_limit")),               # completed, report says error_max_turns
    ("agent_error", (FAILED, "agent_error")),            # completed, report says another error
    ("model_not_available", (FAILED, "agent_error")),    # an error that carries the subtype success
    ("secret_found", (COMPLETED, "none")),               # collect then finds no package
    ("no_report", (FAILED, "agent_error")),              # completed or failed, no report artifact, no timeout
    ("invalid_report", (FAILED, "agent_error")),
    ("result_unreadable", (FAILED, "agent_error")),
    ("step_timeout", (INTERRUPTED, "time_limit")),       # the step of the agent reached its time limit
    ("order_refused", (FAILED, "start_failed")),         # step 3 failed
    ("install_failed", (FAILED, "start_failed")),        # the agent step was never reached
])
def test_ended_runs_map_to_execution_and_reason(adapter, platform, clock, scenario, expected):
    assert ended(adapter, platform, clock, scenario) == Ended(*expected)


@pytest.mark.req("IR-006")
@pytest.mark.parametrize("timeout_as", ["cancelled", "timed_out"])
def test_job_at_its_time_limit_is_interrupted_time_limit_with_either_report_of_github(clock, timeout_as, tmp_path):
    """E1, test 1.8, saw `cancelled` with an annotation; GitHub also documents `timed_out`. Both are accepted."""
    platform = FakePlatform(clock, timeout_as=timeout_as, work_orders={RUN: WORK_ORDER})
    adapter = ClaudeCodeAdapter(clock=clock, platform=platform, working_directory=tmp_path, work_orders=lambda run_id: WORK_ORDER)
    platform.add_run(RUN, "slow")
    clock.advance(29)
    assert isinstance(adapter.status(RUN), Running)
    clock.advance(1)                                                     # job_minutes = 20 + 10
    assert adapter.status(RUN) == Ended(INTERRUPTED, "time_limit")
    collected = adapter.collect(RUN)
    assert (collected.package, collected.provenance["report"], collected.provenance["usage"]) == (None, "missing", NOT_REPORTED)


@pytest.mark.req("IR-006")
def test_cancelled_from_outside_without_the_annotation_is_interrupted_cancelled(adapter, platform, clock):
    run = platform.add_run(RUN, "slow")
    clock.advance(2)
    platform.cancel(run.id)
    assert adapter.status(RUN) == Ended(INTERRUPTED, "cancelled")


@pytest.mark.req("IR-008")
def test_every_run_ended_without_a_successful_claim_is_start_failed(adapter, platform, clock):
    platform.add_run(RUN, "cancelled_waiting")
    assert adapter.status(RUN) == Ended(FAILED, "start_failed")
    collected = adapter.collect(RUN)
    assert (collected.execution, collected.reason, collected.package) == (FAILED, "start_failed", None)
    assert collected.provenance["platform_run"] == NOT_REPORTED and collected.provenance["report"] == "missing"


@pytest.mark.req("IR-008")
def test_the_authoritative_run_is_the_one_that_claimed_whatever_else_exists(adapter, platform, clock):
    platform.add_run(RUN, "cancelled_waiting")
    authoritative = platform.add_run(RUN, "success")
    platform.add_run(RUN, "duplicate")
    clock.advance(2)
    assert adapter.status(RUN) == Ended(COMPLETED, "none")
    assert adapter.collect(RUN).provenance["platform_run"]["id"] == str(authoritative.id)


@pytest.mark.req("IR-007")
def test_two_claims_contradict_each_other_and_are_unresolved(adapter, platform, clock):
    platform.add_run(RUN, "success")
    platform.add_run(RUN, "success")
    clock.advance(2)
    status = adapter.status(RUN)
    assert isinstance(status, Unresolved) and "contradicts" in status.reason
    with pytest.raises(CollectRefused):
        adapter.collect(RUN)


@pytest.mark.req("IR-007")
def test_platform_that_does_not_answer_is_unresolved_never_ended(adapter, platform, clock):
    platform.add_run(RUN, "success")
    clock.advance(2)
    platform.reachable = False
    assert isinstance(adapter.status(RUN), Unresolved)
    platform.reachable = True
    assert adapter.status(RUN) == Ended(COMPLETED, "none")


@pytest.mark.req("IR-007")
def test_answer_of_another_form_is_unresolved(adapter, platform, clock, monkeypatch):
    platform.add_run(RUN, "success")
    clock.advance(2)
    monkeypatch.setattr(platform, "jobs", lambda platform_run: [{"steps": "not a list of steps"}])
    assert isinstance(adapter.status(RUN), Unresolved)
    monkeypatch.setattr(platform, "jobs", lambda platform_run: [])
    monkeypatch.setattr(platform, "attempt", lambda platform_run: {"id": platform_run})      # no status
    assert isinstance(adapter.status(RUN), Unresolved)


def fresh_adapter(clock, platform):
    """An adapter that has read nothing yet, as a core that starts after the re-run."""
    return ClaudeCodeAdapter(clock=clock, platform=platform, work_orders=lambda run_id: WORK_ORDER)


def rerun(platform, clock, scenario="success"):
    """A run of the scenario that ended and was then re-run. Returns the simulated platform run."""
    run = platform.add_run(RUN, scenario)
    clock.advance(2)
    platform.rerun(run.id)
    clock.advance(5)
    return run


@pytest.mark.req("IR-007", "IR-008")
def test_ct17_after_a_rerun_the_artifacts_cannot_be_read_and_the_adapter_reports_no_outcome(adapter, platform, clock):
    """CT-17 for the mapping, with the answers GitHub gave on 28 Nov 2026 after a re-run."""
    run = platform.add_run(RUN, "success")
    clock.advance(2)
    assert fresh_adapter(clock, platform).status(RUN) == Ended(COMPLETED, "none")
    platform.rerun(run.id)
    clock.advance(5)
    listed = platform.runs(RUN)[0]
    assert (listed["run_attempt"], listed["conclusion"]) == (2, "failure")
    assert (platform.attempt(run.id)["run_attempt"], platform.attempt(run.id)["conclusion"]) == (1, "success")
    assert platform.artifact(run.id, "agent-report") is None and platform.artifact(run.id, "change-package") is None
    fresh = fresh_adapter(clock, platform)
    status = fresh.status(RUN)
    assert status == Unresolved("a re-run replaced the artifacts of the first attempt")
    with pytest.raises(CollectRefused) as refused:
        fresh.collect(RUN)
    assert refused.value.status == status
    assert platform.executions(RUN) == 1                                 # the re-run ran nothing


@pytest.mark.req("IR-007")
@pytest.mark.parametrize("scenario", ["success", "max_turns", "agent_error", "secret_found", "no_report", "invalid_report",
                                      "result_unreadable", "step_timeout", "order_refused", "install_failed"])
def test_after_a_rerun_no_run_whose_outcome_is_read_from_an_artifact_gets_an_outcome(platform, clock, scenario):
    """Also a run that had no report before: with the artifacts gone, "no report" and "report replaced" look the same."""
    rerun(platform, clock, scenario)
    assert fresh_adapter(clock, platform).status(RUN) == Unresolved(claude_code.RERUN_REPLACED)


@pytest.mark.req("IR-006", "IR-007")
def test_after_a_rerun_an_outcome_that_needs_no_artifact_stays(platform, clock):
    """A cancelled run, a job at its time limit and a start that never claimed are read from the first attempt alone."""
    run = platform.add_run(RUN, "slow")
    clock.advance(2)
    platform.cancel(run.id)
    platform.rerun(run.id)
    assert fresh_adapter(clock, platform).status(RUN) == Ended(INTERRUPTED, "cancelled")
    other = "RUN-20261124T201503Z-ffffff"
    waiting = platform.add_run(other, "cancelled_waiting")
    platform.rerun(waiting.id)
    late = ClaudeCodeAdapter(clock=clock, platform=platform, work_orders=lambda run_id: {**WORK_ORDER, "run": other})
    assert late.status(other) == Ended(FAILED, "start_failed")


@pytest.mark.req("IR-007")
def test_a_run_that_was_not_rerun_and_has_no_report_keeps_its_outcome(adapter, platform, clock):
    assert ended(adapter, platform, clock, "no_report") == Ended(FAILED, "agent_error")
    assert platform.runs(RUN)[0]["run_attempt"] == 1


@pytest.mark.req("IR-007")
def test_adapter_that_read_the_report_before_the_rerun_and_not_the_package_reports_no_outcome(adapter, platform, clock):
    """`status` read the report; the re-run came before `collect` asked for the package."""
    run = platform.add_run(RUN, "success")
    clock.advance(2)
    assert adapter.status(RUN) == Ended(COMPLETED, "none")
    platform.rerun(run.id)
    assert adapter.status(RUN) == Unresolved(claude_code.RERUN_REPLACED)
    with pytest.raises(CollectRefused):
        adapter.collect(RUN)


@pytest.mark.req("IR-007")
def test_adapter_that_read_both_artifacts_before_the_rerun_keeps_what_it_read(adapter, platform, clock):
    run = platform.add_run(RUN, "success")
    clock.advance(2)
    before, collected = adapter.status(RUN), adapter.collect(RUN)
    platform.rerun(run.id)
    clock.advance(5)
    assert adapter.status(RUN) == before == Ended(COMPLETED, "none")
    assert adapter.collect(RUN) == collected


@pytest.mark.req("IR-007")
def test_a_number_of_attempts_that_is_not_a_number_is_unresolved(adapter, platform, clock, monkeypatch):
    platform.add_run(RUN, "success")
    clock.advance(2)
    listed = platform.runs(RUN)
    listed[0]["run_attempt"] = None
    monkeypatch.setattr(platform, "runs", lambda run_id: listed)
    assert isinstance(adapter.status(RUN), Unresolved)


@pytest.mark.support
def test_simulated_rerun_answers_as_github_was_recorded_to_answer():
    recorded = FORMS["after a re-run"]
    run = recorded["GET repos/{owner}/{repo}/actions/runs/{run}"]
    first = recorded["GET repos/{owner}/{repo}/actions/runs/{run}/attempts/1"]
    assert (run["run_attempt"], run["status"], run["conclusion"]) == (2, "completed", "failure")
    assert (first["run_attempt"], first["status"], first["conclusion"]) == (1, "completed", "success")
    assert recorded["GET repos/{owner}/{repo}/actions/runs/{run}/artifacts"] == {"total_count": 0, "artifacts": []}
    assert "HTTP 404" in recorded["GET repos/{owner}/{repo}/actions/artifacts/{artifact of the first attempt}"]["error_of_gh"]


@pytest.mark.req("IR-007")
def test_status_reads_first_attempts_only(adapter, platform, clock):
    platform.add_run(RUN, "success")
    clock.advance(2)
    adapter.status(RUN)
    assert {call.split()[0] for call in platform.calls} == {"runs", "attempt", "jobs", "artifact"}


# ------------------------------------------------------------------ start

@pytest.mark.req("IR-008")
def test_start_dispatches_the_inputs_of_section_4_1_and_nothing_else(adapter, platform):
    assert adapter.start(WORK_ORDER) == Started(RUN)
    assert platform.dispatches == [{"run_id": RUN, "turns": "30", "agent_minutes": "20", "job_minutes": "30"}]
    assert all(isinstance(value, str) for value in platform.dispatches[0].values())


@pytest.mark.req("IR-008")
def test_second_start_dispatches_nothing(adapter, platform, clock):
    adapter.start(WORK_ORDER)
    clock.advance(1)
    assert adapter.start(WORK_ORDER) == Started(RUN)
    assert len(platform.dispatches) == 1


@pytest.mark.req("IR-008")
def test_start_right_after_a_dispatch_github_does_not_list_yet_dispatches_nothing(adapter, platform, clock, monkeypatch):
    """Between the dispatch and the moment GitHub lists the run, the status is NotFound. The adapter remembers."""
    listed = platform.runs
    monkeypatch.setattr(platform, "runs", lambda run_id: [])
    assert adapter.start(WORK_ORDER) == Started(RUN)
    clock.advance(1)
    assert adapter.status(RUN) == NotFound()
    assert adapter.start(WORK_ORDER) == Started(RUN)
    assert len(platform.dispatches) == 1
    clock.advance(2)                                                     # past the time the adapter waits for the list
    assert adapter.start(WORK_ORDER) == Started(RUN)
    assert len(platform.dispatches) == 2                                 # the first dispatch is taken as lost
    monkeypatch.setattr(platform, "runs", listed)
    clock.advance(2)
    assert adapter.status(RUN) == Ended(COMPLETED, "none")               # the claim made one of the two authoritative
    assert platform.executions(RUN) == 1


@pytest.mark.req("IR-008")
def test_eight_starts_at_once_give_one_dispatch(adapter, platform):
    barrier, results = threading.Barrier(8), []

    def start():
        barrier.wait()
        results.append(adapter.start(WORK_ORDER))

    threads = [threading.Thread(target=start) for _ in range(8)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=30)
    assert results == [Started(RUN)] * 8
    assert len(platform.dispatches) == 1


@pytest.mark.req("IR-007", "IR-008")
def test_start_while_the_status_is_unresolved_dispatches_nothing(adapter, platform):
    """CT-15 for the mapping."""
    platform.reachable = False
    assert isinstance(adapter.start(WORK_ORDER), Unresolved)
    assert platform.dispatches == []


@pytest.mark.req("FR-066")
def test_dispatch_that_github_refuses_is_start_refused(adapter, platform):
    platform.refuse_dispatch = True
    assert adapter.start(WORK_ORDER) == StartRefused("start_failed")
    assert adapter.status(RUN) == NotFound()


@pytest.mark.req("IR-007", "IR-008")
def test_dispatch_whose_answer_is_lost_is_unresolved_and_the_run_is_found(adapter, platform):
    """CT-04 for the mapping: a lost answer is not a refusal, and it never becomes a second run of the agent."""
    platform.scenarios[RUN] = "slow"
    platform.lose_next_dispatch_answer = True
    answer = adapter.start(WORK_ORDER)
    assert isinstance(answer, Unresolved) and "not known" in answer.reason
    assert isinstance(adapter.status(RUN), Running)
    assert adapter.start(WORK_ORDER) == Started(RUN)
    assert platform.executions(RUN) == 1


@pytest.mark.req("IR-008")
def test_lock_of_the_working_directory_is_taken_before_the_status_is_checked_and_removed(adapter, platform, tmp_path, monkeypatch):
    lock = tmp_path / f".factory-start-{RUN}.lock"
    seen = []
    runs = platform.runs
    monkeypatch.setattr(platform, "runs", lambda run_id: (seen.append(lock.exists()), runs(run_id))[1])
    adapter.start(WORK_ORDER)
    assert seen == [True] and not lock.exists()
    assert list(tmp_path.iterdir()) == []


@pytest.mark.req("IR-008")
def test_start_does_not_go_on_while_another_process_holds_the_lock(clock, platform, tmp_path):
    waited = []
    adapter = ClaudeCodeAdapter(clock=clock, platform=platform, working_directory=tmp_path, lock_wait_seconds=2,
                                sleep=waited.append)
    (tmp_path / f".factory-start-{RUN}.lock").write_bytes(b"")
    answer = adapter.start(WORK_ORDER)
    assert isinstance(answer, Unresolved) and "holds the lock" in answer.reason
    assert platform.dispatches == [] and sum(waited) == 2
    assert (tmp_path / f".factory-start-{RUN}.lock").exists()            # the lock of the other process is left alone


@pytest.mark.support
def test_a_run_identifier_of_another_form_is_refused_before_anything_is_asked(adapter, platform):
    for call in (adapter.status, adapter.terminate, adapter.collect):
        with pytest.raises(ValueError):
            call("RUN-1 -f x=y")
    assert platform.calls == []


# -------------------------------------------------------------- terminate

@pytest.mark.req("IR-006")
def test_terminate_cancels_the_authoritative_run_and_every_run_still_waiting(adapter, platform, clock):
    running = platform.add_run(RUN, "slow")
    waiting = platform.add_run(RUN, "queued")
    assert adapter.terminate(RUN) == TerminationRequested(RUN)
    assert platform.cancels == [running.id, waiting.id]
    assert adapter.status(RUN) == Ended(INTERRUPTED, "cancelled")


@pytest.mark.req("IR-006", "IR-007")
def test_termination_that_is_not_confirmed_becomes_unresolved_after_the_timeout(adapter, platform, clock):
    platform.add_run(RUN, "ignores_terminate")
    adapter.terminate(RUN)
    clock.advance(4.9)
    assert isinstance(adapter.status(RUN), Running)
    clock.advance(0.2)
    assert isinstance(adapter.status(RUN), Unresolved)
    with pytest.raises(CollectRefused):
        adapter.collect(RUN)


# ---------------------------------------------------------------- collect

@pytest.mark.req("IR-005", "DR-026")
def test_collect_returns_the_package_the_times_of_the_job_and_a_conforming_provenance(adapter, platform, clock):
    started = clock.now()
    run = platform.add_run(RUN, "success")
    clock.advance(2)
    collected = adapter.collect(RUN)
    assert (collected.execution, collected.reason) == (COMPLETED, "none")
    assert (collected.started, collected.ended) == (started, started + timedelta(minutes=1))
    assert collected.package_refused is None and collected.package.manifest["run_id"] == RUN
    assert tuple(collected.provenance) == PROVENANCE_FIELDS
    assert list(Draft202012Validator(PROVENANCE_SCHEMA).iter_errors(collected.provenance)) == []
    assert collected.provenance["platform_run"] == {"id": str(run.id), "url": f"https://github.com/owner/trusscalc/actions/runs/{run.id}"}
    assert collected.provenance["parameters"] == {"max_turns": 30, "allowed_tools": ["Read", "Edit", "Write", "Glob", "Grep"],
                                                  "restricted": True, "permission_prompts": "none"}


@pytest.mark.req("IR-005")
@pytest.mark.parametrize("scenario", ["queued", "slow"])
def test_collect_is_refused_while_the_end_is_not_confirmed(adapter, platform, scenario):
    platform.add_run(RUN, scenario)
    with pytest.raises(CollectRefused):
        adapter.collect(RUN)


@pytest.mark.support
@pytest.mark.parametrize("wrong,word", [("run_id", "names the run"), ("base_commit", "base commit"), ("sha256", "SHA-256"),
                                        ("size", "bytes")])
def test_package_that_does_not_match_its_manifest_or_its_work_order_is_refused(adapter, platform, clock, wrong, word):
    """CT-11 and CT-16 for the mapping (ADR-0002, point 5)."""
    patch, manifest = platform._prepared(platform.add_run(RUN, "success"))
    manifest = {**manifest, wrong: {"run_id": "RUN-20000101T000000Z-000000", "base_commit": "1" * 40, "sha256": "0" * 64, "size": 1}[wrong]}
    platform.packages[RUN] = (patch, manifest)
    clock.advance(2)
    collected = adapter.collect(RUN)
    assert (collected.execution, collected.reason) == (COMPLETED, "none")        # the platform run; not the final outcome
    assert collected.package is None and word in collected.package_refused


@pytest.mark.support
def test_package_above_the_size_limit_and_a_manifest_that_is_not_json_are_refused(adapter, platform, clock):
    patch, manifest = platform._prepared(platform.add_run(RUN, "success"))
    platform.packages[RUN] = (b"x" * (1024 * 1024 + 1), manifest)
    clock.advance(2)
    assert "limit" in adapter.collect(RUN).package_refused
    again = ClaudeCodeAdapter(clock=clock, platform=platform, work_orders=lambda run_id: WORK_ORDER)
    platform.packages[RUN] = (patch, manifest)
    files = platform.artifact(platform.platform_runs(RUN)[0].id, "change-package")
    platform.artifact = lambda platform_run, name: {**files, "manifest.json": b"not json"} if name == "change-package" else \
        FakePlatform.artifact(platform, platform_run, name)
    assert "not a mapping" in again.collect(RUN).package_refused


@pytest.mark.req("SR-001")
def test_run_whose_package_the_scanner_held_back_completes_without_a_package(adapter, platform, clock):
    assert ended(adapter, platform, clock, "secret_found") == Ended(COMPLETED, "none")
    collected = adapter.collect(RUN)
    assert collected.package is None and collected.package_refused == "the run produced no package"


@pytest.mark.support
def test_work_order_is_read_from_the_records_branch_of_the_working_directory(clock, platform, tmp_path):
    import subprocess

    def git(*args):
        subprocess.run(["git", "-C", str(tmp_path), "-c", "user.name=T", "-c", "user.email=t@example.invalid",
                        "-c", "commit.gpgsign=false", *args], check=True, capture_output=True)

    git("init", "--quiet", "--initial-branch=factory-records")
    (tmp_path / "workorders").mkdir()
    (tmp_path / "workorders" / f"{WORK_ORDER['id']}.yaml").write_bytes(
        (ROOT / "tests" / "fixtures" / "records" / "valid" / "workorder.yaml").read_bytes())
    git("add", "--all")
    git("commit", "--quiet", "--message", "work order")
    adapter = ClaudeCodeAdapter(clock=clock, platform=platform, working_directory=tmp_path)
    platform.add_run(RUN, "success")
    clock.advance(2)
    assert adapter.collect(RUN).provenance["credential"] == "CRED-trusscalc-1"
    platform.add_run("RUN-20261124T201503Z-aaaaaa", "success")
    clock.advance(2)
    with pytest.raises(LookupError, match="no work order"):
        adapter.collect("RUN-20261124T201503Z-aaaaaa")


# ------------------------------------------- what is recorded (section 5)

def provenance(result=None, **report_options):
    report, state = read_report({"agent-report.json": written_report(RUN, 7, result=result, **report_options)}, RUN, 7)
    return provenance_of(WORK_ORDER, report, state, {"id": "7", "url": "https://github.com/owner/trusscalc/actions/runs/7"})


@pytest.mark.req("IR-040", "DR-021")
def test_every_field_of_a_reported_run_equals_its_source():
    """MP-01 for the mapping: each field of section 5 is taken from the source the specification names."""
    result = agent_result("success")
    found = provenance(result)
    assert found["provider"] == "anthropic" and found["adapter"] == {"name": "claude-code", "version": "1"}
    assert found["agent"] == {"name": "Claude Code", "version": "2.1.330"}                  # claude --version in the report
    assert found["credential"] == WORK_ORDER["credential"] == "CRED-trusscalc-1"            # the work order, not the job
    assert found["model_requested"] == WORK_ORDER["model_requested"]
    assert found["model_reported"] == "claude-haiku-5-5"
    assert found["session"] == result["session_id"] and found["report"] == "ok"
    assert tuple(found["usage"]) == USAGE_FIELDS
    assert found["usage"] == {
        "billing": "subscription", "source": "reported by Claude Code in the job",
        "models": {"claude-haiku-5-5": {"input": 6, "output": 420, "cache_creation": 3157, "cache_read": 16839}},
        "tokens": {"input": 6, "output": 420, "cache_creation": 3157, "cache_read": 16839},
        "estimated_cost_usd": 0.00101039, "billed_cost_usd": None, "turns": 3}
    assert list(Draft202012Validator(PROVENANCE_SCHEMA).iter_errors(found)) == []


@pytest.mark.req("IR-040")
def test_mp02_report_without_usage_gives_not_reported_in_every_usage_field():
    usage = provenance(agent_result("without_usage"))["usage"]
    assert usage["models"] == usage["tokens"] == usage["estimated_cost_usd"] == usage["turns"] == NOT_REPORTED
    # nothing is filled from elsewhere: no token count, no model, and no zero
    assert provenance(agent_result("without_usage"))["model_reported"] == NOT_REPORTED
    assert 0 not in [value for value in usage.values() if not isinstance(value, dict)]
    # what is not reported by the agent keeps its own source: the kind of billing, and that nothing was billed
    assert (usage["billing"], usage["billed_cost_usd"], usage["source"]) == ("subscription", None, "reported by Claude Code in the job")


@pytest.mark.req("IR-040")
def test_mp02_a_reported_zero_stays_zero():
    found = provenance(agent_result("zero_usage"))
    assert found["usage"]["tokens"] == {kind: 0 for kind in KINDS}
    assert found["usage"]["models"] == {"claude-haiku-5-5": {kind: 0 for kind in KINDS}}
    assert found["usage"]["estimated_cost_usd"] == 0 and found["usage"]["turns"] == 0
    assert found["model_reported"] == "claude-haiku-5-5"


@pytest.mark.req("IR-040")
def test_mp02_a_missing_kind_of_token_is_not_reported_while_the_others_stay():
    result = agent_result("success")
    del result["usage"]["cache_read_input_tokens"]
    del result["modelUsage"]["claude-haiku-5-5"]["outputTokens"]
    usage = provenance(result)["usage"]
    assert usage["tokens"] == {"input": 6, "output": 420, "cache_creation": 3157, "cache_read": NOT_REPORTED}
    assert usage["models"]["claude-haiku-5-5"] == {"input": 6, "output": NOT_REPORTED, "cache_creation": 3157, "cache_read": 16839}


@pytest.mark.req("DR-021")
def test_mp08_result_with_more_than_one_model_reports_no_model_and_lists_every_model():
    found = provenance(agent_result("two_models"))
    assert found["model_reported"] == NOT_REPORTED
    assert found["usage"]["models"] == {
        "claude-haiku-5-5": {"input": 6, "output": 420, "cache_creation": 3157, "cache_read": 16839},
        "claude-sonnet-5-5": {"input": 512, "output": 40, "cache_creation": 0, "cache_read": 0}}
    assert found["usage"]["tokens"]["input"] == 518                      # the totals of the result, as reported
    assert list(Draft202012Validator(PROVENANCE_SCHEMA).iter_errors(found)) == []


@pytest.mark.req("DR-021")
def test_mp08_the_requested_model_is_never_written_as_the_reported_one():
    result = agent_result("success")
    del result["modelUsage"]
    found = provenance(result)
    assert found["model_reported"] == NOT_REPORTED and found["model_requested"] == "claude-sonnet-5-5"
    assert found["usage"]["models"] == NOT_REPORTED and found["usage"]["tokens"]["output"] == 420


@pytest.mark.req("IR-040")
def test_mp09_run_interrupted_at_the_time_limit_of_the_step_has_usage_not_reported(adapter, platform, clock):
    """No result was written: the run may have used tokens, and its usage is `not reported`, not zero."""
    assert ended(adapter, platform, clock, "step_timeout") == Ended(INTERRUPTED, "time_limit")
    found = adapter.collect(RUN).provenance
    assert found["usage"] == found["model_reported"] == found["session"] == NOT_REPORTED
    assert found["report"] == "ok" and found["agent"]["version"] == "2.1.330"         # the report itself was written
    assert "0" not in json.dumps(found["usage"])


@pytest.mark.req("IR-040")
def test_mp09_run_interrupted_at_the_time_limit_keeps_its_usage_if_the_result_was_written():
    found = provenance(agent_result("max_turns"), exit_code=1, agent_outcome="success")
    assert found["usage"]["tokens"]["output"] == 133 and found["usage"]["turns"] == 2
    report, state = read_report({"agent-report.json": written_report(RUN, 7, result=agent_result("success"), exit_code=None,
                                                                    agent_outcome="failure")}, RUN, 7)
    assert outcome_of(report, state) == (INTERRUPTED, "time_limit")                    # ended at the limit after the result
    assert provenance_of(WORK_ORDER, report, state, NOT_REPORTED)["usage"]["turns"] == 3


@pytest.mark.req("IR-040")
def test_mp09_job_ended_by_its_timeout_has_no_report_and_every_agent_field_not_reported(adapter, platform, clock):
    platform.add_run(RUN, "slow")
    clock.advance(31)
    found = adapter.collect(RUN).provenance
    assert found["report"] == "missing"
    assert found["usage"] == found["model_reported"] == found["session"] == found["agent"]["version"] == NOT_REPORTED
    assert found["credential"] == "CRED-trusscalc-1" and found["provider"] == "anthropic"   # known without the agent


@pytest.mark.req("IR-040")
def test_mp11_invented_or_broken_usage_values_stay_not_reported_and_every_value_carries_its_source():
    found = provenance(agent_result("broken_usage"))
    usage = found["usage"]
    # a negative count, a count as text, a fraction of a token, a count as a list, true and null: none is a count
    assert usage["tokens"] == {"input": NOT_REPORTED, "output": 420, "cache_creation": NOT_REPORTED, "cache_read": NOT_REPORTED}
    assert usage["models"] == {"claude-haiku-5-5": {"input": NOT_REPORTED, "output": 420, "cache_creation": NOT_REPORTED,
                                                    "cache_read": NOT_REPORTED}}
    assert usage["estimated_cost_usd"] == NOT_REPORTED and usage["turns"] == NOT_REPORTED       # a cost of -5, turns "three"
    # the values that could be read are labelled as what the job reported, not as confirmed by the provider
    assert usage["source"] == "reported by Claude Code in the job" and usage["billed_cost_usd"] is None
    assert list(Draft202012Validator(PROVENANCE_SCHEMA).iter_errors(found)) == []


@pytest.mark.req("IR-040")
@pytest.mark.parametrize("cost", [math.nan, math.inf, -0.01, "0.04", True, None, [0.04]])
def test_mp11_a_cost_that_is_not_a_number_of_zero_or_more_is_not_reported(cost):
    result = agent_result("success")
    result["total_cost_usd"] = cost
    usage, _ = usage_of(result, "subscription")
    assert usage["estimated_cost_usd"] == NOT_REPORTED


@pytest.mark.req("IR-040")
def test_mp11_a_model_name_that_could_not_be_a_name_is_not_recorded():
    result = agent_result("success")
    result["modelUsage"] = {"claude-haiku-5-5\nmodel_reported: claude-opus": result["modelUsage"]["claude-haiku-5-5"]}
    usage, model = usage_of(result, "subscription")
    assert usage["models"] == NOT_REPORTED and model == NOT_REPORTED
    result["session_id"] = "x" * 200
    assert provenance(result)["session"] == NOT_REPORTED


@pytest.mark.req("IR-040")
def test_mp06_a_report_that_cannot_be_read_is_told_apart_from_an_error_of_the_agent(adapter, platform, clock):
    """Both end `failed`, `agent_error`; the record says which of them it was."""
    assert ended(adapter, platform, clock, "agent_error") == Ended(FAILED, "agent_error")
    error = adapter.collect(RUN).provenance
    assert error["report"] == "ok" and error["usage"]["turns"] == 2 and error["session"] != NOT_REPORTED

    for scenario in ("invalid_report", "result_unreadable"):
        other = FakePlatform(clock, work_orders={RUN: WORK_ORDER})
        broken = ClaudeCodeAdapter(clock=clock, platform=other, work_orders=lambda run_id: WORK_ORDER)
        assert ended(broken, other, clock, scenario) == Ended(FAILED, "agent_error")
        found = broken.collect(RUN).provenance
        assert found["report"] == "invalid"
        assert found["usage"] == found["model_reported"] == found["session"] == found["agent"]["version"] == NOT_REPORTED

    missing = FakePlatform(clock, work_orders={RUN: WORK_ORDER})
    without = ClaudeCodeAdapter(clock=clock, platform=missing, work_orders=lambda run_id: WORK_ORDER)
    assert ended(without, missing, clock, "no_report") == Ended(FAILED, "agent_error")
    assert without.collect(RUN).provenance["report"] == "missing"


@pytest.mark.req("IR-040")
def test_mp06_model_that_is_not_available_ends_failed_agent_error_with_the_error_in_the_report():
    """The unit part of MP-06: an error result maps to `agent_error`. That a real model the plan cannot
    use gives such a result is shown by the integration test."""
    report, state = read_report({"agent-report.json": written_report(RUN, 7, result=agent_result("model_not_available"),
                                                                    exit_code=1)}, RUN, 7)
    assert outcome_of(report, state) == (FAILED, "agent_error")
    assert report["result"]["error_text"] == "TEXT OF THE ERROR REMOVED"


@pytest.mark.req("IR-040")
@pytest.mark.parametrize("change,value", [("schema", "factory/agent-report/2"), ("run_id", "RUN-20261124T201503Z-ffffff"),
                                          ("duplicate", True), ("result", "text"), ("agent", {"began": "yes"}),
                                          ("platform_run", {"id": 8, "attempt": 1}), ("platform_run", {"id": 7, "attempt": 2}),
                                          ("result_readable", False), ("start_failed", 3)])
def test_a_report_of_another_form_or_of_another_run_does_not_count(change, value):
    report = json.loads(written_report(RUN, 7, result=agent_result("success")))
    assert read_report({"agent-report.json": json.dumps(report).encode()}, RUN, 7)[1] == "ok"
    report[change] = value
    assert read_report({"agent-report.json": json.dumps(report).encode()}, RUN, 7) == (None, "invalid")
    assert read_report(None, RUN, 7) == (None, "missing") and read_report({}, RUN, 7) == (None, "missing")
    assert read_report({"agent-report.json": b"\xff\xfe"}, RUN, 7) == (None, "invalid")


@pytest.mark.support
def test_a_duplicate_run_never_supplies_the_report(adapter, platform, clock):
    platform.add_run(RUN, "duplicate")
    clock.advance(2)
    assert adapter.status(RUN) == Ended(FAILED, "start_failed")          # it ended, and nothing claimed


# ------------------------------------------------- GhPlatform, without gh

class Gh:
    """Stands in for `gh`: records the arguments and answers from a table."""

    def __init__(self, answers=None, fail=None):
        self.answers, self.fail, self.calls = answers or {}, fail, []

    def __call__(self, command, **options):
        import subprocess
        self.calls.append(command[1:])
        if self.fail:
            return subprocess.CompletedProcess(command, 1, b"", self.fail.encode())
        for part, answer in self.answers.items():
            if any(part in argument for argument in command):
                return subprocess.CompletedProcess(command, 0, answer if isinstance(answer, bytes) else json.dumps(answer).encode(), b"")
        return subprocess.CompletedProcess(command, 0, b"", b"")


@pytest.mark.req("IR-008")
def test_gh_platform_dispatches_on_the_default_branch_with_the_inputs_as_fields(monkeypatch):
    gh = Gh()
    monkeypatch.setattr(claude_code.subprocess, "run", gh)
    GhPlatform("owner/trusscalc").dispatch({"run_id": RUN, "turns": "30", "agent_minutes": "20", "job_minutes": "30"})
    assert gh.calls == [["workflow", "run", "factory-agent.yml", "--repo", "owner/trusscalc", "--ref", "main",
                         "-f", f"run_id={RUN}", "-f", "turns=30", "-f", "agent_minutes=20", "-f", "job_minutes=30"]]
    GhPlatform("owner/trusscalc").cancel(45472727831)
    assert gh.calls[-1] == ["run", "cancel", "45472727831", "--repo", "owner/trusscalc"]
    for name in ("owner", "owner/name; rm", "-x/y z"):
        with pytest.raises(ValueError):
            GhPlatform(name)


@pytest.mark.req("IR-007", "IR-008")
def test_gh_platform_reads_runs_by_their_name_and_only_first_attempts(monkeypatch):
    listed = copy.deepcopy(FORMS["GET repos/{owner}/{repo}/actions/workflows/{workflow}/runs"])
    listed["workflow_runs"][0]["display_title"] = f"agent {RUN}"
    listed["workflow_runs"].append({**listed["workflow_runs"][0], "id": 5, "display_title": "agent RUN-20261124T201503Z-ffffff"})
    jobs = FORMS["GET repos/{owner}/{repo}/actions/runs/{run}/attempts/1/jobs"]
    gh = Gh({"/workflows/factory-agent.yml/runs": [listed], "/attempts/1/jobs": jobs,
             "/attempts/1": FORMS["GET repos/{owner}/{repo}/actions/runs/{run}/attempts/1"], "/annotations": []})
    monkeypatch.setattr(claude_code.subprocess, "run", gh)
    platform = GhPlatform("owner/trusscalc")
    assert [run["id"] for run in platform.runs(RUN)] == [1000000001]
    assert platform.attempt(1000000001)["status"] == "completed"
    assert platform.jobs(1000000001)[0]["steps"][0]["name"] == "Set up job"
    assert platform.annotations(2000000001) == []
    paths = [next(argument for argument in call if argument.startswith("repos/")) for call in gh.calls]
    assert paths == ["repos/owner/trusscalc/actions/workflows/factory-agent.yml/runs",
                     "repos/owner/trusscalc/actions/runs/1000000001/attempts/1",
                     "repos/owner/trusscalc/actions/runs/1000000001/attempts/1/jobs",
                     "repos/owner/trusscalc/check-runs/2000000001/annotations"]
    assert all(call[:3] == ["api", "--method", "GET"] for call in gh.calls)            # reading calls only
    assert "event=workflow_dispatch" in gh.calls[0]


@pytest.mark.support
def test_gh_platform_takes_the_artifact_of_the_first_attempt_and_refuses_what_is_not_an_archive(monkeypatch):
    form = FORMS["GET repos/{owner}/{repo}/actions/runs/{run}/artifacts"]["artifacts"][0]
    listed = {"total_count": 3, "artifacts": [
        {**form, "id": 12, "name": "agent-report", "created_at": "2026-11-28T10:09:00Z"},      # of a later attempt
        {**form, "id": 11, "name": "agent-report", "created_at": "2026-11-28T10:01:00Z"},
        {**form, "id": 13, "name": "agent-report", "created_at": "2026-11-28T10:00:00Z", "expired": True}]}
    gh = Gh({"/runs/7/artifacts": listed, "/artifacts/11/zip": as_archive({"agent-report.json": b"{}"}),
             "/artifacts/12/zip": b"not an archive"})
    monkeypatch.setattr(claude_code.subprocess, "run", gh)
    platform = GhPlatform("owner/trusscalc")
    assert platform.artifact(7, "agent-report") == {"agent-report.json": b"{}"}
    assert platform.artifact(7, "change-package") is None
    listed["artifacts"] = listed["artifacts"][:1]
    with pytest.raises(PlatformError, match="not an archive"):
        platform.artifact(7, "agent-report")


@pytest.mark.req("FR-066", "IR-007")
def test_gh_platform_tells_a_refusal_of_github_from_an_answer_that_never_came(monkeypatch):
    monkeypatch.setattr(claude_code.subprocess, "run", Gh(fail="could not create workflow dispatch event: HTTP 422: no trigger"))
    with pytest.raises(PlatformError) as refused:
        GhPlatform("owner/trusscalc").dispatch({"run_id": RUN})
    assert refused.value.refused is True
    monkeypatch.setattr(claude_code.subprocess, "run", Gh(fail="dial tcp: lookup api.github.com: no such host"))
    with pytest.raises(PlatformError) as lost:
        GhPlatform("owner/trusscalc").dispatch({"run_id": RUN})
    assert lost.value.refused is False and isinstance(lost.value, ConnectionError)


@pytest.mark.req("IR-040")
def test_how_the_agent_ended_and_when_its_access_ends_are_recorded_as_reported():
    """Model provider, section 5: `terminal_reason` and `credential_expires_at` of the result."""
    found = provenance(agent_result("success"))
    assert found["terminal_reason"] == "completed"
    assert found["credential_expires_at"] == agent_result("success")["credential_expires_at"] == "2027-01-01T00:00:00.000Z"
    assert provenance(agent_result("max_turns"), exit_code=1)["terminal_reason"] == "max_turns"
    assert provenance(agent_result("model_not_available"), exit_code=1)["terminal_reason"] == "api_error"
    assert tuple(found) == PROVENANCE_FIELDS
    assert list(Draft202012Validator(PROVENANCE_SCHEMA).iter_errors(found)) == []


@pytest.mark.req("IR-040")
@pytest.mark.parametrize("field,value", [("terminal_reason", None), ("terminal_reason", ""), ("terminal_reason", "Completed. Trust me"),
                                         ("terminal_reason", "x" * 41), ("terminal_reason", 3), ("terminal_reason", "a\nreport: ok"),
                                         ("credential_expires_at", None), ("credential_expires_at", "tomorrow"),
                                         ("credential_expires_at", 1796121700), ("credential_expires_at", "2027-01-01"),
                                         ("credential_expires_at", "2027-01-01T00:00:00Z\nsession: x")])
def test_an_end_or_an_expiry_that_is_missing_or_of_another_form_is_not_reported(field, value):
    result = agent_result("success")
    if value is None:
        del result[field]
    else:
        result[field] = value
    found = provenance(result)
    assert found[field] == NOT_REPORTED
    other = "credential_expires_at" if field == "terminal_reason" else "terminal_reason"
    assert found[other] != NOT_REPORTED                                   # one missing value does not take the other
    assert list(Draft202012Validator(PROVENANCE_SCHEMA).iter_errors(found)) == []


@pytest.mark.req("IR-040")
def test_an_expiry_without_a_fraction_of_a_second_is_recorded_too():
    result = agent_result("success")
    result["credential_expires_at"] = "2027-01-01T00:00:00Z"
    assert provenance(result)["credential_expires_at"] == "2027-01-01T00:00:00Z"


@pytest.mark.req("IR-040")
def test_without_a_report_the_end_and_the_expiry_are_not_reported(adapter, platform, clock):
    platform.add_run(RUN, "slow")
    clock.advance(31)
    found = adapter.collect(RUN).provenance
    assert found["report"] == "missing" and found["terminal_reason"] == found["credential_expires_at"] == NOT_REPORTED
    assert provenance_of(WORK_ORDER, None, "invalid", NOT_REPORTED)["terminal_reason"] == NOT_REPORTED
