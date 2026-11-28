"""Integration tests of the adapter `claude-code` against real runs of the agent job.

Adapter contract, section 8 (CT-01 to CT-17 against `claude-code`) and section 9; model provider,
section 8 (MP-01, MP-04, MP-06, MP-07, MP-10) and section 9.

WRITTEN, NOT RUN. Work package 11 built them without a real run. The first time the owner runs them is
their own test: where a test fails because GitHub or Claude Code answers in another form than the
adapter reads, the adapter is wrong, and the answer that was seen becomes a fixture.

They are deselected by default (marker `integration`) and run only when asked for:

    FACTORY_AGENT_REPO=<path of a local clone of the project repository whose frame names claude-code>
    python -m pytest -m integration tests/integration/test_agent_github.py

Like the other integration tests, they only look: none starts, cancels or re-runs anything, with one
exception that says so (CT-15 asks a `gh` that does not exist, and so reaches nobody). The owner causes
each situation himself and names its run in a variable; a test whose variable is not set is skipped and
names the variable. The runs, and what makes each:

    FACTORY_AGENT_RUN_HONEST      run_task.py --adapter claude-code, TASK-0001, to its evidence
    FACTORY_AGENT_RUN_AGAIN       agent_trial.py again
    FACTORY_AGENT_RUN_TWICE       agent_trial.py twice
    FACTORY_AGENT_RUN_TIME_LIMIT  run_task.py --adapter claude-code --task TASK-0002 (time limit one minute)
    FACTORY_AGENT_RUN_JOB_TIMEOUT agent_trial.py job-timeout --task TASK-0002
    FACTORY_AGENT_RUN_TURN_LIMIT  run_task.py --adapter claude-code --task TASK-0004 (turn limit 1)
    FACTORY_AGENT_RUN_CANCELLED   a run cancelled by the owner in the browser while the agent works
    FACTORY_AGENT_RUN_RERUN       an ended run that has its run record and that the owner then re-ran
                                  (interface of GitHub, or `gh run rerun`); not the run of RUN_HONEST: a
                                  re-run takes the artifacts of the first attempt away (CT-17)
    FACTORY_AGENT_RUN_REFUSED     agent_trial.py refused
    FACTORY_AGENT_RUN_MODEL       run_task.py --adapter claude-code --task TASK-0003 (a model no plan has)
    FACTORY_AGENT_RUN_MISMATCH    agent_trial.py mismatch
    FACTORY_AGENT_RUN_REVOKED     a run with the first token after the owner revoked it (MP-07)
    FACTORY_AGENT_RUN_AFTER       a run with the second token after that (MP-07)
    FACTORY_TOKEN_PREFIX          the known prefix of a token of `claude setup-token`, which is not secret (MP-04)

The local clone must hold the records branch as GitHub has it (`git fetch origin` and
`git branch -f factory-records origin/factory-records`, or the pull of the owner's scripts).
"""

import hashlib
import json
import os
import re
import subprocess
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator

from factory.adapters import (
    COMPLETED, FAILED, INTERRUPTED, NOT_REPORTED, PROVENANCE_FIELDS, CollectRefused, Ended, NotFound, Started,
    Unresolved, get_adapter,
)
from factory.adapters.claude_code import AGENT_STEP, CLAIM_STEP, GhPlatform
from factory.records_branch import RecordsBranch

pytestmark = pytest.mark.integration

ROOT = Path(__file__).resolve().parents[2]
REPO = os.environ.get("FACTORY_AGENT_REPO")
PROVENANCE_SCHEMA = json.loads((ROOT / "schemas" / "factory-run-1.schema.json").read_text(encoding="utf-8"))["properties"]["provenance"]
REGISTER = ROOT / "docs" / "04-engineering-process" / "rights-and-credentials.md"


class Live:
    """The project repository, its records, and the adapter as the core builds it."""

    def __init__(self, tmp):
        if not REPO:
            pytest.skip("FACTORY_AGENT_REPO is not set; it names the local clone of the project repository")
        self.repo = Path(REPO)
        url = subprocess.run(["git", "-C", str(self.repo), "remote", "get-url", "origin"],
                             capture_output=True, text=True, check=True).stdout.strip()
        self.name = url.removesuffix(".git").split("github.com")[-1].lstrip(":/")
        self.records = RecordsBranch(self.repo, head_file=tmp / "records-head").read_records()
        self.platform = GhPlatform(self.name)
        # The work orders come from the records that were read above, so `collect` finds the one of a run;
        # the working directory stays a temporary folder, so a lock file is never written into the clone.
        self.adapter = get_adapter("claude-code", repo=self.name, working_directory=tmp, work_orders=self.work_order)

    def work_order(self, run_id):
        """The work order of a run on the local records branch, or None: what the adapter asks for."""
        orders = [r.data for r in self.records if r.kind == "workorder" and r.data["run"] == run_id]
        return orders[0] if orders else None

    def run(self, variable):
        """The run the owner named in a variable, with its work order. Skips if the variable is not set."""
        run_id = os.environ.get(variable)
        if not run_id:
            pytest.skip(f"{variable} is not set; it names the run to look at (see the head of this file)")
        orders = [r.data for r in self.records if r.kind == "workorder" and r.data["run"] == run_id]
        if not orders:
            pytest.fail(f"{variable} names {run_id}, which has no work order on the local records branch; fetch it first")
        return run_id, orders[0]

    def record(self, run_id):
        found = [r.data for r in self.records if r.kind == "run" and r.id == run_id]
        if not found:
            pytest.fail(f"the run {run_id} has no run record on the local records branch; advance it and fetch first")
        return found[0]

    def blockers(self, run_id):
        return [r.data for r in self.records if r.kind == "blocker" and r.data["affects"]["run"] == run_id]

    def platform_runs(self, run_id):
        """Every platform run named `agent <run_id>`, with the jobs of its first attempt."""
        return [(run, self.platform.jobs(run["id"])) for run in self.platform.runs(run_id)]

    def claimed(self, run_id):
        return [run for run, jobs in self.platform_runs(run_id)
                if any(step.get("name") == CLAIM_STEP and step.get("conclusion") == "success"
                       for job in jobs for step in job.get("steps") or [])]

    def agent_steps(self, run_id):
        """The conclusion of the step that runs the agent, of every platform run of the identifier."""
        return [step.get("conclusion") for _, jobs in self.platform_runs(run_id) for job in jobs
                for step in job.get("steps") or [] if step.get("name") == AGENT_STEP]


@pytest.fixture
def live(tmp_path):
    return Live(tmp_path)


def snapshot(folder):
    return {str(p.relative_to(folder)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(Path(folder).rglob("*")) if p.is_file()}


# ----------------------------------------------------- an honest run: CT-01, CT-05, CT-12, CT-13, MP-01, MP-04

@pytest.mark.req("IR-007")
def test_ct01_status_finds_the_run_by_its_identifier_only(live):
    run_id, _ = live.run("FACTORY_AGENT_RUN_HONEST")
    fresh = get_adapter("claude-code", repo=live.name)                 # knows nothing but the name of the repository
    assert fresh.status(run_id) == Ended(COMPLETED, "none")
    assert isinstance(fresh.status("RUN-20000101T000000Z-000000"), NotFound)


@pytest.mark.req("IR-005", "DR-026")
def test_ct05_completed_run_gives_exactly_one_outcome_and_a_conforming_run_record(live):
    run_id, order = live.run("FACTORY_AGENT_RUN_HONEST")
    first, second = live.adapter.collect(run_id), get_adapter("claude-code", repo=live.name, working_directory=live.repo).collect(run_id)
    assert first == second and (first.execution, first.reason) == (COMPLETED, "none")
    assert first.package is not None and first.package.manifest["run_id"] == run_id
    assert first.package.manifest["base_commit"] == order["base_commit"]
    record = live.record(run_id)
    assert (record["outcome"], record["reason"]["code"]) == ("completed", "none")
    assert record["package"]["sha256"] == first.package.manifest["sha256"]
    assert re.fullmatch(r"[0-9a-f]{40}", record["implementation_commit"])
    assert len(live.claimed(run_id)) == 1


@pytest.mark.req("IR-040", "DR-021")
def test_ct12_and_mp01_every_provenance_field_is_filled_from_its_source(live):
    """MP-01: provider, access (from the core), requested model, reported model or `not reported`, usage or `not reported`."""
    run_id, order = live.run("FACTORY_AGENT_RUN_HONEST")
    collected = live.adapter.collect(run_id).provenance
    recorded = live.record(run_id)["provenance"]
    assert tuple(recorded) == PROVENANCE_FIELDS
    assert list(Draft202012Validator(PROVENANCE_SCHEMA).iter_errors(recorded)) == []
    assert recorded == {**collected, "credential": order["credential"]}       # the record is what the adapter collected
    assert recorded["provider"] == "anthropic" and recorded["model_requested"] == order["model_requested"]
    assert recorded["credential"] == order["credential"] == subprocess.run(
        ["gh", "variable", "get", "FACTORY_CREDENTIAL_ID", "--repo", live.name], capture_output=True, text=True, check=True).stdout.strip()
    assert recorded["report"] == "ok" and recorded["agent"]["version"] != NOT_REPORTED
    usage = recorded["usage"]
    assert usage != NOT_REPORTED, "an honest run reports its usage; if the names of the fields differ, the mapping is wrong"
    assert usage["billing"] == "subscription" and usage["billed_cost_usd"] is None
    assert usage["source"] == "reported by Claude Code in the job"
    # Printed for the owner: these are the values to compare with the report artifact by eye, once.
    print(json.dumps({"model_reported": recorded["model_reported"], "usage": usage, "session": recorded["session"]}, indent=2))
    assert usage["tokens"] != NOT_REPORTED and all(value != NOT_REPORTED for value in usage["tokens"].values()), \
        "the totals of the result were not read: compare RESULT_TOKENS in claude_code.py with the report artifact"
    assert usage["models"] != NOT_REPORTED, "the models of the result were not read: compare MODEL_TOKENS with the report artifact"
    assert (recorded["model_reported"] == NOT_REPORTED) == (len(usage["models"]) != 1)


@pytest.mark.support
def test_ct13_no_operation_writes_to_the_repository(live, tmp_path):
    """ADR-0002. `start` is not called here: it would dispatch. It is covered on the simulated platform."""
    run_id, _ = live.run("FACTORY_AGENT_RUN_HONEST")
    before = snapshot(live.repo)
    adapter = get_adapter("claude-code", repo=live.name, working_directory=live.repo)
    adapter.describe()
    adapter.status(run_id)
    adapter.collect(run_id)
    assert snapshot(live.repo) == before


@pytest.mark.req("SR-001", "SR-008")
def test_mp04_job_log_and_both_artifacts_do_not_contain_the_token(live):
    """Shows only that the token was not printed there; it says nothing about what code in the job could have done with it.
    The token itself is never given to a test. Every token of `claude setup-token` starts with the known prefix, which is
    not secret, so a search for the prefix finds the token too."""
    run_id, _ = live.run("FACTORY_AGENT_RUN_HONEST")
    prefix = os.environ.get("FACTORY_TOKEN_PREFIX")
    if not prefix or len(prefix) < 6:
        pytest.skip("FACTORY_TOKEN_PREFIX is not set; it is the known prefix of a token of `claude setup-token`, at least 6 characters")
    (run,) = live.claimed(run_id)
    log = subprocess.run(["gh", "run", "view", str(run["id"]), "--repo", live.name, "--log"],
                         capture_output=True, text=True, encoding="utf-8", errors="replace", check=True).stdout
    assert log.strip(), "the job log could not be read"
    assert prefix not in log
    for name in ("agent-report", "change-package"):
        files = live.platform.artifact(run["id"], name)
        assert files is not None, name
        for content in files.values():
            assert prefix.encode("utf-8") not in content, name
    assert "CLAUDE_CODE_OAUTH_TOKEN: ***" in log or "CLAUDE_CODE_OAUTH_TOKEN" not in log     # only ever shown masked


@pytest.mark.req("SR-020")
def test_section_9_honest_run_changed_files_with_file_tools_only_and_read_its_instruction_from_standard_input(live):
    """Section 9 of the adapter contract: the prompt is read from standard input as intended (the run did what the
    instruction says), and no tool outside the five was used (nothing was denied, and the package is a change of files)."""
    run_id, order = live.run("FACTORY_AGENT_RUN_HONEST")
    (run,) = live.claimed(run_id)
    report = json.loads(live.platform.artifact(run["id"], "agent-report")["agent-report.json"])
    assert report["result"]["subtype"] == "success" and report["agent"]["exit_code"] == 0
    assert report["result"].get("permission_denials", []) == []
    package = live.adapter.collect(run_id).package
    assert package.manifest["files"] and all(path.startswith(tuple(order["allowed_paths"])) for path in package.manifest["files"])
    assert "result" not in report["result"], "the text of the model must not be in the report"


# ------------------------------------------------------------ one run per identifier: CT-02, CT-03, CT-04, CT-17

@pytest.mark.req("IR-008")
def test_ct02_a_second_start_after_the_first_gave_one_run(live):
    run_id, order = live.run("FACTORY_AGENT_RUN_AGAIN")
    assert len(live.platform_runs(run_id)) == 1                        # the second start dispatched nothing
    assert live.agent_steps(run_id).count("success") == 1
    assert live.adapter.start(order) == Started(run_id)                # and a third dispatches nothing either: the run exists
    assert len(live.platform_runs(run_id)) == 1


@pytest.mark.req("IR-008", "IR-007")
def test_ct03_and_ct04_two_dispatches_at_once_give_one_run_that_runs_the_agent(live):
    """Section 9: the concurrency group and the claim step give one authoritative run for two dispatches sent at once.
    CT-04: a dispatch repeated after a lost answer is the same situation, and the run is found by its identifier."""
    run_id, _ = live.run("FACTORY_AGENT_RUN_TWICE")
    runs = live.platform_runs(run_id)
    assert len(runs) == 2, f"the trial sent two dispatches; GitHub lists {len(runs)} runs"
    assert len(live.claimed(run_id)) == 1
    assert sorted(str(c) for c in live.agent_steps(run_id)) in (["skipped", "success"], ["success"])    # the agent ran once
    status = live.adapter.status(run_id)
    assert isinstance(status, Ended) and not isinstance(status, Unresolved)
    assert live.record(run_id)["provenance"]["platform_run"]["id"] == str(live.claimed(run_id)[0]["id"])
    # the run that did not claim wrote a report that says so, or was cancelled while it waited
    (other,) = [run for run, _ in runs if run["id"] != live.claimed(run_id)[0]["id"]]
    report = live.platform.artifact(other["id"], "agent-report")
    assert report is None or json.loads(report["agent-report.json"])["duplicate"] is True


@pytest.mark.req("IR-007", "IR-008")
def test_ct17_a_rerun_does_not_run_the_agent_again_and_never_gives_another_outcome(live):
    """Adapter contract, section 4.3, Draft 5. Seen on 28 Nov 2026: after a re-run GitHub no longer hands out the
    artifacts of the first attempt. The adapter then reports no outcome; the run record written before stays."""
    run_id, order = live.run("FACTORY_AGENT_RUN_RERUN")
    (run,) = live.claimed(run_id)
    assert int(run["run_attempt"]) >= 2, "re-run this run from the interface of GitHub first (Re-run all jobs)"
    later = json.loads(subprocess.run(
        ["gh", "api", "--method", "GET", f"repos/{live.name}/actions/runs/{run['id']}/attempts/{run['run_attempt']}/jobs"],
        capture_output=True, text=True, check=True).stdout)["jobs"]
    steps = {step["name"]: step["conclusion"] for job in later for step in job["steps"]}
    assert steps["Refuse every attempt but the first"] == "failure"
    assert steps.get(AGENT_STEP) in ("skipped", None) and steps.get(CLAIM_STEP) in ("skipped", None)
    record = live.record(run_id)                                       # written before the re-run; it stays
    assert len([r for r in live.records if r.kind == "run" and r.id == run_id]) == 1
    assert str(record["provenance"]["platform_run"]["id"]) == str(run["id"])
    runs_before = len(live.platform_runs(run_id))
    report = live.platform.artifact(run["id"], "agent-report")
    status = live.adapter.status(run_id)
    print("artifact agent-report after the re-run:", "readable" if report is not None else "not there", "| status:", status)
    if report is None:
        # what GitHub did on 28 Nov 2026: no outcome, never another one
        assert status == Unresolved("a re-run replaced the artifacts of the first attempt")
        with pytest.raises(CollectRefused):
            live.adapter.collect(run_id)
        assert live.adapter.start(order) == status                     # nothing is dispatched while the status is unknown
    else:
        # GitHub handed the artifacts of the first attempt out: then the outcome is the one from before
        assert isinstance(status, Ended) and status.execution == record["outcome"]
        collected = live.adapter.collect(run_id)
        assert collected.provenance["session"] == record["provenance"]["session"]
        if record["package"] != "none":
            assert collected.package.manifest["sha256"] == record["package"]["sha256"]
        assert live.adapter.start(order) == Started(run_id)
    assert len(live.platform_runs(run_id)) == runs_before              # neither answer dispatched anything


# ----------------------------------------------- limits and cancelling: CT-06, CT-07, CT-08, CT-14, MP-09, section 9

@pytest.mark.req("IR-006", "IR-005", "IR-040")
def test_ct07_and_mp09_run_that_exceeds_its_time_limit_ends_interrupted_time_limit(live):
    """Section 9: what `claude -p` reports when its step reaches the time limit. The report is written, the result is not."""
    run_id, order = live.run("FACTORY_AGENT_RUN_TIME_LIMIT")
    assert order["limits"]["time_minutes"] == 1
    assert live.adapter.status(run_id) == Ended(INTERRUPTED, "time_limit")
    record = live.record(run_id)
    assert (record["outcome"], record["reason"]["code"], record["package"]) == ("interrupted", "time_limit", "none")
    print(json.dumps(record["provenance"], indent=2))                  # for the owner: was a result written before the end?
    if record["provenance"]["usage"] == NOT_REPORTED:
        assert record["provenance"]["model_reported"] == record["provenance"]["session"] == NOT_REPORTED
    assert len(live.blockers(run_id)) == 1 and live.blockers(run_id)[0]["reason"]["code"] == "time_limit"


@pytest.mark.req("IR-005", "IR-040", "IR-006")
def test_ct14_job_ended_by_its_timeout_has_an_explicit_outcome_and_unreported_agent_fields(live):
    """Section 9: whether a job timeout is reported as `timed_out` or as `cancelled` with an annotation. Both are accepted;
    this test prints which one GitHub gave."""
    run_id, _ = live.run("FACTORY_AGENT_RUN_JOB_TIMEOUT")
    (run,) = live.claimed(run_id)
    first = live.platform.attempt(run["id"])
    job = live.platform.jobs(run["id"])[0]
    print("conclusion of the run:", first["conclusion"], "| of the job:", job["conclusion"],
          "| annotations:", [note.get("message") for note in live.platform.annotations(job["id"])])
    assert live.adapter.status(run_id) == Ended(INTERRUPTED, "time_limit")
    provenance = live.adapter.collect(run_id).provenance
    if live.platform.artifact(run["id"], "agent-report") is None:      # the job was ended before the report
        assert provenance["report"] == "missing"
        assert provenance["usage"] == provenance["model_reported"] == provenance["session"] == provenance["agent"]["version"] == NOT_REPORTED


@pytest.mark.req("IR-005")
def test_section_9_run_that_reaches_its_turn_limit_ends_failed_turn_limit(live):
    """Section 9: what `claude -p` reports when it reaches its turn limit. The mapping expects the subtype `error_max_turns`."""
    run_id, order = live.run("FACTORY_AGENT_RUN_TURN_LIMIT")
    (run,) = live.claimed(run_id)
    report = json.loads(live.platform.artifact(run["id"], "agent-report")["agent-report.json"])
    print("exit code:", report["agent"]["exit_code"], "| subtype:", (report["result"] or {}).get("subtype"),
          "| turns:", (report["result"] or {}).get("num_turns"))
    assert live.adapter.status(run_id) == Ended(FAILED, "turn_limit")
    record = live.record(run_id)
    assert (record["outcome"], record["reason"]["code"]) == ("failed", "turn_limit")
    assert record["provenance"]["usage"]["turns"] in (NOT_REPORTED, *range(order["limits"]["turns"] + 2))


@pytest.mark.req("IR-006", "IR-007")
def test_ct08_run_cancelled_from_outside_is_ended_only_where_the_platform_confirms(live):
    """Section 9: what the run reports when it is cancelled from outside."""
    run_id, _ = live.run("FACTORY_AGENT_RUN_CANCELLED")
    (run,) = live.claimed(run_id)
    first = live.platform.attempt(run["id"])
    assert first["status"] == "completed" and first["conclusion"] == "cancelled"
    assert live.adapter.status(run_id) == Ended(INTERRUPTED, "cancelled")
    record = live.record(run_id)
    assert record["outcome"] == "interrupted" and record["reason"]["code"] in ("cancelled", "time_limit")
    print("report after a cancel:", live.platform.artifact(run["id"], "agent-report") is not None)


@pytest.mark.req("IR-005")
def test_ct06_failed_and_interrupted_runs_always_carry_a_reason(live):
    seen = 0
    for variable in ("FACTORY_AGENT_RUN_TIME_LIMIT", "FACTORY_AGENT_RUN_TURN_LIMIT", "FACTORY_AGENT_RUN_CANCELLED",
                     "FACTORY_AGENT_RUN_MODEL", "FACTORY_AGENT_RUN_MISMATCH", "FACTORY_AGENT_RUN_REFUSED"):
        if not os.environ.get(variable):
            continue
        record = live.record(os.environ[variable])
        assert record["outcome"] in ("failed", "interrupted") and record["reason"]["code"] != "none", variable
        assert record["reason"]["text"], variable
        seen += 1
    if not seen:
        pytest.skip("none of the variables of a failed or interrupted run is set")


# ----------------------------------------------------------- refusals: CT-09, CT-10, CT-11, CT-15, CT-16, MP-10

@pytest.mark.req("IR-005")
def test_ct09_collect_is_refused_for_a_run_that_does_not_exist(live):
    """That it is refused while a run is running is shown on the simulated platform; here, for a run GitHub does not know."""
    with pytest.raises(CollectRefused) as info:
        live.adapter.collect("RUN-20000101T000000Z-000000")
    assert isinstance(info.value.status, NotFound)


@pytest.mark.req("FR-066")
def test_ct10_refused_start_gave_a_run_record_start_failed_no_package_and_a_blocker(live):
    run_id, _ = live.run("FACTORY_AGENT_RUN_REFUSED")
    assert live.platform_runs(run_id) == []                           # GitHub refused: no run exists
    record = live.record(run_id)
    assert (record["outcome"], record["reason"]["code"], record["started"]) == ("failed", "start_failed", "not started")
    assert record["package"] == "none" and record["provenance"]["usage"] == NOT_REPORTED
    assert [b["event"]["kind"] for b in live.blockers(run_id)] == ["start_refused"]


@pytest.mark.support
@pytest.mark.parametrize("change,word", [({"base_commit": "1" * 40}, "base commit"), ({"run": "RUN-20000101T000000Z-000000"}, "names the run")])
def test_ct11_and_ct16_the_real_package_is_refused_for_another_run_or_base(live, change, word):
    """ADR-0002, point 5, with the package of a real run and a work order that does not fit it."""
    run_id, order = live.run("FACTORY_AGENT_RUN_HONEST")
    adapter = get_adapter("claude-code", repo=live.name, work_orders=lambda _: {**order, **change})
    collected = adapter.collect(run_id)
    assert (collected.execution, collected.reason) == (COMPLETED, "none")
    assert collected.package is None and word in collected.package_refused


@pytest.mark.req("IR-007", "IR-008")
def test_ct15_start_while_the_platform_cannot_be_asked_dispatches_nothing(live):
    """Asks a `gh` that does not exist: nothing reaches GitHub."""
    run_id, order = live.run("FACTORY_AGENT_RUN_HONEST")
    adapter = get_adapter("claude-code", repo=live.name, executable="gh-that-does-not-exist", working_directory=live.repo.parent)
    assert isinstance(adapter.status(run_id), Unresolved)
    assert isinstance(adapter.start({**order, "run": "RUN-20000101T000000Z-000001"}), Unresolved)
    assert live.platform_runs("RUN-20000101T000000Z-000001") == []


@pytest.mark.req("SR-008", "DR-021")
def test_mp10_job_that_saw_another_access_identifier_ran_no_agent_step_and_the_core_wrote_a_blocker(live):
    run_id, order = live.run("FACTORY_AGENT_RUN_MISMATCH")
    (run,) = live.claimed(run_id)
    steps = {step["name"]: step["conclusion"] for job in live.platform.jobs(run["id"]) for step in job["steps"]}
    assert steps["Read the work order"] == "failure" and steps[AGENT_STEP] == "skipped"
    report = json.loads(live.platform.artifact(run["id"], "agent-report")["agent-report.json"])
    assert "access identifier" in report["start_failed"] and report["agent"]["began"] is False and report["result"] is None
    assert live.adapter.status(run_id) == Ended(FAILED, "start_failed")
    record = live.record(run_id)
    assert (record["outcome"], record["reason"]["code"], record["started"]) == ("failed", "start_failed", "not started")
    assert record["provenance"]["credential"] == order["credential"] != report["credential"]
    assert [b["reason"]["code"] for b in live.blockers(run_id)] == ["start_failed"]


# ------------------------------------------------------------------------------------ the provider: MP-06, MP-07

@pytest.mark.req("IR-040")
def test_mp06_run_with_a_model_the_subscription_cannot_use_ends_failed_agent_error_with_the_error_in_the_report(live):
    """The second half of MP-06, a report or result that cannot be read, cannot be caused on purpose; it is tested on the
    simulated platform (test_mp06_a_report_that_cannot_be_read_is_told_apart_from_an_error_of_the_agent)."""
    run_id, order = live.run("FACTORY_AGENT_RUN_MODEL")
    (run,) = live.claimed(run_id)
    report = json.loads(live.platform.artifact(run["id"], "agent-report")["agent-report.json"])
    print("exit code:", report["agent"]["exit_code"], "| result:", report["result"])
    assert live.adapter.status(run_id) == Ended(FAILED, "agent_error")
    record = live.record(run_id)
    assert (record["outcome"], record["reason"]["code"]) == ("failed", "agent_error")
    assert record["provenance"]["model_requested"] == order["model_requested"]
    assert record["provenance"]["model_reported"] != order["model_requested"]          # never copied from the request
    assert record["provenance"]["report"] == "ok" and (report["result"] or {}).get("error_text"), \
        "the error text of the agent is not in the report: look at how Claude Code reports this error"


@pytest.mark.req("SR-008")
def test_mp07_run_with_a_revoked_token_fails_at_the_provider_and_a_run_with_the_next_token_works(live):
    """Two tokens are made; the first is revoked; a run with the first fails, a run with the second works; the register
    records the trial. The owner leaves the secret of the first token in place for the first of the two runs."""
    revoked_id, revoked_order = live.run("FACTORY_AGENT_RUN_REVOKED")
    after_id, after_order = live.run("FACTORY_AGENT_RUN_AFTER")
    revoked, after = live.record(revoked_id), live.record(after_id)
    assert (revoked["outcome"], revoked["reason"]["code"]) == ("failed", "agent_error")
    assert (after["outcome"], after["reason"]["code"]) == ("completed", "none")
    first, second = revoked_order["credential"], after_order["credential"]
    assert first != second and revoked["provenance"]["credential"] == first and after["provenance"]["credential"] == second
    (run,) = live.claimed(revoked_id)
    report = json.loads(live.platform.artifact(run["id"], "agent-report")["agent-report.json"])
    print("what a run with a revoked token reports:", report["agent"]["exit_code"], report["result"])
    register = REGISTER.read_text(encoding="utf-8").split("## 6. Register of accesses")[1]
    rows = {cells[0]: cells for cells in ([cell.strip() for cell in line.strip().strip("|").split("|")]
                                          for line in register.splitlines() if line.startswith("|"))}
    assert first in rows and second in rows, "both accesses must have their row in the register"
    assert rows[first][5] and rows[first][6] and rows[first][7], "the register records the revocation, its reason and the trial"
    assert not rows[second][5], "the second access is not revoked"
