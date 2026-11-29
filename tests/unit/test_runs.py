"""Tests of the run lifecycle (src/factory/runs.py).

They use the test adapter with a clock the tests move, a temporary project
repository and throwaway keys. The table "the life of a run in records" of the
record formats (section 6) has one test per row, marked "row" in its name.
"""

import hashlib
import threading

import pytest
import yaml

from factory.adapters import (
    COMPLETED, NOT_REPORTED, PROVENANCE_FIELDS, AgentAdapter, FakeClock, Running, Unresolved,
    get_adapter,
)
from factory.records import load_record
from factory.runs import Refused, RunController, StartedRun, Step, UnknownRun
from factory.status import NO_APPROVAL, Waiting
from helpers.packages import add_remote, remote_refs, scanner
from helpers.records_project import FRAME
from helpers.task_project import OTHER_TASK, TASK, TEST_FILE, TaskProject

LIMIT = 20          # time limit of the task, in minutes
MARGIN = 10         # setup margin of the core


class Factory:
    """A project, a test adapter and a controller that share one clock."""

    def __init__(self, tmp_path, scenario="success", adapter_margin=MARGIN, frame=None):
        self.project = TaskProject(tmp_path, **({"frame": frame} if frame else {}))
        self.clock = FakeClock()
        self.adapter = get_adapter("test", clock=self.clock, default_scenario=scenario,
                                   setup_margin_minutes=adapter_margin)
        self.remote = add_remote(self.project)
        self.controller = RunController(self.project.repo, self.project.records, self.adapter,
                                        self.project.factory, self.clock, scan=scanner())

    def start(self, task=TASK):
        return self.controller.start_task(task, self.project.main)

    def approved_start(self, task=TASK):
        self.project.approve(task)
        started = self.start(task)
        assert isinstance(started, StartedRun), started
        return started

    def kinds(self):
        return [r.kind for r in self.project.read() if r.kind != "approval"]


@pytest.fixture
def factory(tmp_path):
    return Factory(tmp_path)


def run_record_of(factory, run_id):
    (record,) = [r for r in factory.project.of_kind("run") if r.id == run_id]
    return record


# ------------------------------------------------------------------ the start

@pytest.mark.req("FR-060", "DR-024")
def test_one_call_writes_the_work_order_and_starts_the_run(factory):
    approval = factory.project.approve()
    started = factory.start()
    assert isinstance(started, StartedRun) and started.unresolved is None
    (order,) = factory.project.of_kind("workorder")
    assert (order.id, order.data["run"], order.signer) == (started.work_order_id, started.run_id, "factory@role-factory")
    assert isinstance(factory.adapter.status(started.run_id), Running)
    assert factory.adapter.executions(started.run_id) == 1
    # DR-024: run, task and the approved states it starts from
    states = factory.project.read()[0].data["covers"]
    assert order.data["task"] == TASK
    assert order.data["base_commit"] == factory.project.main
    assert order.data["starts_from"] == {"approval": approval, "states": {c["kind"]: c["state"] for c in states}}
    # copied from the task and the frame, so that the work order can be read on its own
    assert order.data["instruction"] == "Implement the axial-force calculation so that the acceptance tests pass."
    assert order.data["allowed_paths"] == ["src/trusscalc/"]
    assert order.data["limits"] == {"time_minutes": LIMIT, "turns": 30}
    assert (order.data["adapter"], order.data["model_requested"]) == ("test", "claude-sonnet-5-5")


@pytest.mark.req("DR-024")
def test_work_order_is_on_the_records_branch_before_the_adapter_is_asked_to_start(tmp_path):
    factory = Factory(tmp_path)
    seen = []

    class Watching(AgentAdapter):
        """Passes everything on, and looks at the records branch at the moment of the start."""
        describe = staticmethod(factory.adapter.describe)
        status = staticmethod(factory.adapter.status)
        terminate = staticmethod(factory.adapter.terminate)
        collect = staticmethod(factory.adapter.collect)

        def start(self, work_order):
            seen.append([(r.kind, r.data.get("run")) for r in factory.project.read()])
            return factory.adapter.start(work_order)

    controller = RunController(factory.project.repo, factory.project.records, Watching(), factory.project.factory,
                               factory.clock, scan=scanner())
    factory.project.approve()
    started = controller.start_task(TASK, factory.project.main)
    assert seen == [[("approval", None), ("workorder", started.run_id)]]


@pytest.mark.req("FR-060", "FR-028")
def test_start_without_an_approval_waits_and_writes_nothing(factory):
    head = factory.project.head()
    assert factory.start() == Waiting((NO_APPROVAL,))
    assert factory.project.head() == head
    factory.project.approve()
    factory.project.commit("main", {TEST_FILE: b"def test_forces():\n    assert True\n"})
    head = factory.project.head()
    assert isinstance(factory.start(), Waiting)                 # the approval is of an earlier state
    assert factory.project.head() == head


@pytest.mark.req("FR-060")
def test_start_is_refused_when_the_frame_names_another_adapter(tmp_path):
    factory = Factory(tmp_path, frame=FRAME)                    # the frame names claude-code
    factory.project.approve()
    head = factory.project.head()
    refused = factory.start()
    assert isinstance(refused, Refused) and "adapter" in refused.reasons[0]
    assert factory.project.head() == head


# -------------------------------------------- the life of a run, row by row

@pytest.mark.req("FR-067", "DR-024")
def test_row_work_order_written_run_may_be_active(factory):
    started = factory.approved_start()
    assert factory.kinds() == ["workorder"]                     # work order, no run record
    assert [o.data["run"] for o in factory.controller.open_runs()] == [started.run_id]
    refused = factory.start()
    assert isinstance(refused, Refused) and started.run_id in refused.reasons[0]
    assert factory.kinds() == ["workorder"]                     # no second work order
    assert factory.adapter.executions(started.run_id) == 1


@pytest.mark.req("DR-026", "DR-021")
def test_row_run_ended_completed_gives_a_run_record(factory):
    started = factory.approved_start()
    factory.clock.advance(1)
    step = factory.controller.advance(started.run_id)
    assert isinstance(step, Step) and step.branch == f"factory/{TASK}/{started.run_id}"
    assert factory.kinds() == ["workorder", "run"]              # a run record, and no blocker
    run = run_record_of(factory, started.run_id)
    assert (run.data["outcome"], run.data["reason"]) == ("completed", {"code": "none", "text": ""})
    assert run.data["work_order"] == started.work_order_id
    package = factory.adapter.collect(started.run_id).package
    assert run.data["package"] == {"sha256": package.manifest["sha256"], "files": package.manifest["files"]}
    assert run.data["implementation_commit"] == remote_refs(factory.remote)[f"refs/heads/{step.branch}"]
    assert factory.controller.open_runs() == [] and factory.controller.open_blockers() == []
    assert factory.controller.advance(started.run_id).action.startswith("nothing")


@pytest.mark.req("FR-066", "DR-026", "DR-021")
@pytest.mark.parametrize("scenario,outcome,reason", [
    ("agent_error", "failed", "agent_error"),
    ("turn_limit", "failed", "turn_limit"),
    ("no_report", "failed", "agent_error"),
])
def test_row_run_ended_failed_gives_a_run_record_and_a_blocker(tmp_path, scenario, outcome, reason):
    factory = Factory(tmp_path, scenario=scenario)
    started = factory.approved_start()
    start = factory.clock.now()
    factory.clock.advance(1)
    step = factory.controller.advance(started.run_id)
    assert isinstance(step, Step) and factory.kinds() == ["workorder", "run", "blocker"]

    run = run_record_of(factory, started.run_id)
    assert run.data["work_order"] == started.work_order_id       # linked to its work order
    assert (run.data["outcome"], run.data["reason"]["code"]) == (outcome, reason)
    assert run.data["reason"]["text"]
    assert (run.data["started"], run.data["ended"]) == (start.strftime("%Y-%m-%dT%H:%M:%SZ"),
                                                       factory.clock.now().strftime("%Y-%m-%dT%H:%M:%SZ"))
    assert (run.data["package"], run.data["implementation_commit"]) == ("none", "none")
    assert run.data["provenance"] == factory.adapter.collect(started.run_id).provenance   # what the adapter returned

    (blocker,) = factory.project.of_kind("blocker")
    assert blocker.id == step.written[1]
    assert blocker.data["reason"]["code"] == reason
    assert blocker.data["affects"] == {"task": TASK, "run": started.run_id}
    assert blocker.data["event"] == {"kind": "run_ended", "ref": started.run_id}
    assert factory.controller.open_runs() == []                 # the end is confirmed
    assert [b.id for b in factory.controller.open_blockers()] == [blocker.id]


@pytest.mark.req("FR-066")
def test_row_run_ended_interrupted_gives_a_run_record_and_a_blocker(tmp_path):
    factory = Factory(tmp_path, scenario="slow")
    started = factory.approved_start()
    factory.clock.advance(3)
    factory.adapter.terminate(started.run_id)                   # cancelled from outside, long before the limit
    factory.controller.advance(started.run_id)
    run = run_record_of(factory, started.run_id)
    assert (run.data["outcome"], run.data["reason"]["code"]) == ("interrupted", "cancelled")
    (blocker,) = factory.project.of_kind("blocker")
    assert (blocker.data["reason"]["code"], blocker.data["event"]["kind"]) == ("cancelled", "run_ended")


@pytest.mark.req("FR-066", "DR-026", "DR-021")
def test_row_start_refused_by_the_platform(tmp_path):
    factory = Factory(tmp_path, scenario="start_refused")
    factory.project.approve()
    refused = factory.start()
    assert isinstance(refused, Refused)
    assert factory.kinds() == ["workorder", "run", "blocker"]
    run = run_record_of(factory, refused.run_id)
    assert run.data["work_order"] == refused.work_order_id
    assert (run.data["outcome"], run.data["reason"]["code"], run.data["started"]) == ("failed", "start_failed", "not started")
    assert (run.data["package"], run.data["implementation_commit"]) == ("none", "none")
    provenance = run.data["provenance"]
    assert provenance["adapter"] == {"name": "test", "version": "1"}
    assert provenance["model_requested"] == "claude-sonnet-5-5"
    assert provenance["agent"]["version"] == provenance["provider"] == provenance["model_reported"] == NOT_REPORTED
    assert provenance["usage"] == provenance["session"] == provenance["platform_run"] == NOT_REPORTED
    (blocker,) = factory.project.of_kind("blocker")
    assert blocker.id == refused.blocker_id
    assert (blocker.data["reason"]["code"], blocker.data["event"]) == ("start_failed", {"kind": "start_refused", "ref": refused.run_id})
    assert factory.adapter.executions(refused.run_id) == 0
    assert factory.controller.advance(refused.run_id).action.startswith("nothing")


@pytest.mark.req("FR-066", "FR-067")
def test_row_status_cannot_be_established(tmp_path):
    factory = Factory(tmp_path, scenario="lost")
    started = factory.approved_start()
    step = factory.controller.advance(started.run_id)
    assert factory.kinds() == ["workorder", "blocker"]          # a blocker, and no run record
    (blocker,) = factory.project.of_kind("blocker")
    assert step.written == (blocker.id,)
    assert blocker.data["reason"]["code"] == "status_unknown"
    assert blocker.data["affects"] == {"task": TASK, "run": started.run_id}
    assert blocker.data["event"] == {"kind": "status_unknown", "ref": started.run_id}
    assert [o.id for o in factory.controller.open_runs()] == [started.work_order_id]   # the run stays open
    assert isinstance(factory.start(), Refused)


# ---------------------------------------------------- FR-067 and CR-024

@pytest.mark.req("CR-024")
def test_start_for_another_task_is_refused_while_one_run_is_open(factory):
    started = factory.approved_start()
    factory.project.approve(OTHER_TASK)
    refused = factory.start(OTHER_TASK)
    assert isinstance(refused, Refused)
    assert started.run_id in refused.reasons[0] and "one run executes at a time" in refused.reasons[0]
    assert len(factory.project.of_kind("workorder")) == 1


@pytest.mark.req("CR-024", "FR-067")
def test_two_starts_at_the_same_time_give_one_run(factory):
    factory.project.approve()
    factory.project.approve(OTHER_TASK)
    barrier = threading.Barrier(2)
    results = []

    def start(task):
        barrier.wait()
        results.append(factory.start(task))

    threads = [threading.Thread(target=start, args=(task,)) for task in (TASK, OTHER_TASK)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=120)
    assert sorted(type(r).__name__ for r in results) == ["Refused", "StartedRun"]
    (order,) = factory.project.of_kind("workorder")
    assert factory.adapter.executions(order.data["run"]) == 1


# ------------------------------------------------------------------- FR-066

def blocked(tmp_path, scenario):
    """A project whose task has one blocker of the given cause. Returns (factory, blocker id)."""
    factory = Factory(tmp_path, scenario={"interrupted": "slow", "failed": "agent_error",
                                          "start_refused": "start_refused", "status_unknown": "lost"}[scenario])
    factory.project.approve()
    started = factory.start()
    if scenario == "interrupted":
        factory.adapter.terminate(started.run_id)
    factory.clock.advance(1)
    if scenario != "start_refused":
        factory.controller.advance(started.run_id)
    (blocker,) = factory.controller.open_blockers()
    factory.adapter.set_default_scenario("slow")                 # what a later start would run
    return factory, blocker.id


@pytest.mark.req("FR-066")
@pytest.mark.parametrize("cause", ["failed", "interrupted", "start_refused", "status_unknown"])
def test_no_new_start_while_a_blocker_is_open_and_a_new_start_after_retry(tmp_path, cause):
    factory, blocker = blocked(tmp_path, cause)
    orders = len(factory.project.of_kind("workorder"))
    refused = factory.start()
    assert isinstance(refused, Refused)
    assert any(blocker in reason for reason in refused.reasons)
    assert len(factory.project.of_kind("workorder")) == orders   # nothing was started

    factory.project.decide(blocker, "retry")
    if cause == "status_unknown":
        factory.adapter.set_platform_reachable(True)
    again = factory.start()
    assert isinstance(again, StartedRun), again
    assert len(factory.project.of_kind("workorder")) == orders + 1
    assert factory.controller.open_blockers() == []


@pytest.mark.req("FR-066")
def test_after_abandon_a_start_needs_a_newer_approval_of_states(tmp_path):
    factory, blocker = blocked(tmp_path, "failed")
    decision = factory.project.decide(blocker, "abandon")
    refused = factory.start()
    assert isinstance(refused, Refused)
    assert decision in refused.reasons[0] and "newer" in refused.reasons[0]
    for _ in range(2):
        assert isinstance(factory.start(), Refused)             # asking again changes nothing
    factory.project.approve()
    assert isinstance(factory.start(), StartedRun)


@pytest.mark.req("FR-066", "CR-024")
def test_run_a_human_declared_ended_still_blocks_while_the_adapter_sees_it_running(tmp_path):
    factory = Factory(tmp_path, scenario="slow")
    factory.adapter.drop_next_start_answer()
    started = factory.approved_start()
    (blocker,) = factory.controller.open_blockers()             # status unknown: the answer was lost
    factory.project.decide(blocker.id, "retry")
    refused = factory.start()
    assert isinstance(refused, Refused)
    assert f"{started.run_id} is still executing" in refused.reasons[0]


# ----------------------------------------------------------- DR-026, DR-021

def _filled_or_not_reported(value, name=""):
    if isinstance(value, dict):
        return all(_filled_or_not_reported(v, key) for key, v in value.items())
    if name == "billed_cost_usd" and value is None:
        return True                    # filled: null says that the run has no cost of its own
    return value == NOT_REPORTED or value not in ("", None)


@pytest.mark.req("DR-026", "DR-021")
@pytest.mark.parametrize("scenario", ["agent_error", "no_report", "start_refused", "slow"])
def test_every_run_record_conforms_and_has_a_provenance_that_is_filled_or_not_reported(tmp_path, scenario):
    factory = Factory(tmp_path, scenario=scenario)
    factory.project.approve()
    started = factory.start()
    factory.clock.advance(LIMIT + MARGIN)
    if scenario != "start_refused":
        factory.controller.advance(started.run_id)
    run = run_record_of(factory, started.run_id)
    (order,) = factory.project.of_kind("workorder")
    assert (run.id, run.data["work_order"]) == (order.data["run"], order.id)     # both name the same run

    source = tmp_path / "run-record.yaml"
    source.write_bytes(factory.project.git("show", f"{run.commit}:{run.path}").encode("utf-8") + b"\n")
    assert load_record(source)["schema"] == "factory/run/1"                       # conforms to factory/run/1

    assert run.data["outcome"] in ("failed", "interrupted") and run.data["reason"]["code"] != "none"
    assert tuple(run.data["provenance"]) == PROVENANCE_FIELDS
    assert _filled_or_not_reported(run.data["provenance"])
    assert run.data["provenance"]["model_requested"] == order.data["model_requested"]


@pytest.mark.req("DR-024", "DR-026")
def test_work_order_is_unchanged_after_the_run(tmp_path):
    factory = Factory(tmp_path, scenario="agent_error")
    started = factory.approved_start()
    (before,) = factory.project.of_kind("workorder")
    blob = hashlib.sha256(factory.project.git("show", f"{before.commit}:{before.path}").encode()).hexdigest()
    factory.clock.advance(1)
    factory.controller.advance(started.run_id)
    (after,) = factory.project.of_kind("workorder")
    assert (after.commit, after.data) == (before.commit, before.data)
    assert hashlib.sha256(factory.project.git("show", f"{factory.project.head()}:{before.path}").encode()).hexdigest() == blob


# ------------------------------------------------------------------ time limit

@pytest.mark.req("FR-066", "DR-026")
def test_slow_run_is_terminated_by_the_core_at_its_time_limit(tmp_path):
    factory = Factory(tmp_path, scenario="slow", adapter_margin=60)   # here the platform's own limit comes later
    started = factory.approved_start()
    factory.clock.advance(LIMIT + MARGIN - 1)
    assert factory.controller.advance(started.run_id).action.startswith("nothing")
    factory.clock.advance(1)
    assert factory.controller.advance(started.run_id).action.startswith("termination requested")
    factory.controller.advance(started.run_id)
    run = run_record_of(factory, started.run_id)
    assert (run.data["outcome"], run.data["reason"]["code"]) == ("interrupted", "time_limit")   # not "cancelled"
    assert f"{LIMIT} minutes" in run.data["reason"]["text"]
    (blocker,) = factory.project.of_kind("blocker")
    assert (blocker.data["reason"]["code"], blocker.data["event"]["kind"]) == ("time_limit", "run_ended")


@pytest.mark.req("FR-066")
def test_slow_run_ended_by_the_platform_at_its_time_limit(tmp_path):
    factory = Factory(tmp_path, scenario="slow")                # the platform ends it at the same limit
    started = factory.approved_start()
    factory.clock.advance(LIMIT + MARGIN)
    factory.controller.advance(started.run_id)
    run = run_record_of(factory, started.run_id)
    assert (run.data["outcome"], run.data["reason"]["code"]) == ("interrupted", "time_limit")


@pytest.mark.req("FR-066", "FR-067")
def test_run_that_ignores_its_termination_gets_one_blocker_and_no_run_record(tmp_path):
    factory = Factory(tmp_path, scenario="ignores_terminate")
    started = factory.approved_start()
    factory.clock.advance(LIMIT + MARGIN)
    assert factory.controller.advance(started.run_id).action.startswith("termination requested")
    factory.clock.advance(4)
    assert factory.controller.advance(started.run_id).action.startswith("termination requested")   # still running
    factory.clock.advance(1)                                    # the termination timeout has passed
    step = factory.controller.advance(started.run_id)
    assert factory.kinds() == ["workorder", "blocker"]
    (blocker,) = factory.project.of_kind("blocker")
    assert step.written == (blocker.id,) and blocker.data["reason"]["code"] == "status_unknown"
    for _ in range(3):
        factory.clock.advance(5)
        assert factory.controller.advance(started.run_id).written == ()
    assert factory.kinds() == ["workorder", "blocker"]          # no second blocker, no run record


# -------------------------------------------------- lost connection and answer

@pytest.mark.req("FR-066", "DR-026")
def test_lost_run_gets_a_blocker_and_its_run_record_after_the_connection_is_restored(tmp_path):
    factory = Factory(tmp_path, scenario="lost")
    started = factory.approved_start()
    factory.clock.advance(1)
    factory.controller.advance(started.run_id)
    assert factory.kinds() == ["workorder", "blocker"]
    factory.adapter.restore_connection(started.run_id)
    step = factory.controller.advance(started.run_id)            # the scenario ends completed
    assert step.branch == f"factory/{TASK}/{started.run_id}"
    assert factory.kinds() == ["workorder", "blocker", "run"]
    assert run_record_of(factory, started.run_id).data["outcome"] == COMPLETED


@pytest.mark.req("FR-066", "DR-026")
def test_lost_run_that_failed_gets_its_run_record_after_the_connection_is_restored(tmp_path):
    factory = Factory(tmp_path, scenario="agent_error")
    started = factory.approved_start()
    factory.clock.advance(1)
    factory.adapter.set_platform_reachable(False)
    factory.controller.advance(started.run_id)
    assert factory.kinds() == ["workorder", "blocker"]
    factory.adapter.set_platform_reachable(True)
    factory.controller.advance(started.run_id)
    assert factory.kinds() == ["workorder", "blocker", "run", "blocker"]
    assert run_record_of(factory, started.run_id).data["reason"]["code"] == "agent_error"


@pytest.mark.req("FR-066", "FR-067")
def test_lost_answer_to_the_start_gives_a_blocker_and_no_second_run(tmp_path):
    factory = Factory(tmp_path, scenario="slow")
    factory.project.approve()
    factory.adapter.drop_next_start_answer()
    started = factory.start()
    assert isinstance(started, StartedRun) and started.unresolved
    (blocker,) = factory.project.of_kind("blocker")
    assert (blocker.id, blocker.data["reason"]["code"]) == (started.unresolved, "status_unknown")
    assert factory.kinds() == ["workorder", "blocker"]

    step = factory.controller.advance(started.run_id)            # the run is found by its identifier
    assert step.action == "nothing: the run is running"
    assert factory.adapter.executions(started.run_id) == 1
    assert isinstance(factory.start(), Refused)                  # and no second run is started
    assert len(factory.project.of_kind("workorder")) == 1


@pytest.mark.req("FR-066")
def test_start_while_the_platform_cannot_be_reached_gives_a_blocker_and_is_repeated_by_advance(tmp_path):
    factory = Factory(tmp_path, scenario="slow")
    factory.project.approve()
    factory.adapter.set_platform_reachable(False)
    started = factory.start()
    assert started.unresolved and factory.adapter.executions(started.run_id) == 0
    assert factory.controller.advance(started.run_id).written == ()      # still unknown; one blocker is enough
    factory.adapter.set_platform_reachable(True)
    assert factory.controller.advance(started.run_id).action == "start requested again"
    assert factory.adapter.executions(started.run_id) == 1
    assert isinstance(factory.adapter.status(started.run_id), Running)


# ---------------------------------------------------------------------- other

@pytest.mark.support
def test_advance_for_an_unknown_run_is_an_error(factory):
    with pytest.raises(UnknownRun):
        factory.controller.advance("RUN-20261124T000000Z-ffffff")


@pytest.mark.req("DR-043")
def test_no_record_is_written_while_a_run_is_only_running(factory):
    started = factory.approved_start()
    head, main = factory.project.head(), factory.project.main
    status = factory.project.git("status", "--porcelain")
    for _ in range(3):
        factory.clock.advance(0.2)
        assert isinstance(factory.adapter.status(started.run_id), Running)
        factory.controller.advance(started.run_id)
        factory.controller.open_runs()
        factory.controller.open_blockers()
    assert (factory.project.head(), factory.project.main) == (head, main)
    assert factory.project.git("status", "--porcelain") == status     # index and working tree as before


# ------------------------------------------------------- the limit of runs (SR-008)

RUNS = 3            # limits.runs of the task of the test project


def run_to_its_end(factory, scenario):
    """One start of the task with this scenario, to the end of its run, and whatever keeps the next start
    waiting is closed by the owner with `retry`. Returns the answer to the start."""
    factory.adapter.set_default_scenario(scenario)
    answer = factory.start()
    if isinstance(answer, StartedRun):
        factory.clock.advance(1)
        step = factory.controller.advance(answer.run_id)
        if step.branch is not None:
            # A completed run keeps the next start waiting until its verification has ended. Here it ends
            # with a blocker of the factory, as after a failed verification.
            now = factory.clock.now().strftime("%Y%m%dT%H%M%SZ")
            blocker = {"schema": "factory/blocker/1", "id": f"BLK-{now}-{len(factory.project.read()):06x}",
                       "created": factory.clock.now().strftime("%Y-%m-%dT%H:%M:%SZ"), "by": "factory",
                       "reason": {"code": "verification_failed", "text": "The acceptance tests failed."},
                       "affects": {"task": TASK, "run": answer.run_id},
                       "event": {"kind": "verification_failed", "ref": answer.run_id}}
            source = factory.project.tmp / "input" / f"{blocker['id']}.yaml"
            source.parent.mkdir(exist_ok=True)
            source.write_bytes(yaml.safe_dump(blocker, sort_keys=False).encode("utf-8"))
            factory.project.records.write_record(source, f"blockers/{blocker['id']}.yaml", factory.project.factory)
    for blocker in factory.controller.open_blockers():
        factory.project.decide(blocker.id, "retry")
    factory.clock.advance(1)
    return answer


OUTCOMES = {"success": ("completed", "none"), "agent_error": ("failed", "agent_error"), "start_refused": ("failed", "start_failed")}


@pytest.mark.req("SR-008")
@pytest.mark.parametrize("scenarios", [("success",) * RUNS, ("agent_error",) * RUNS, ("start_refused",) * RUNS,
                                       ("success", "agent_error", "start_refused")],
                         ids=["completed", "failed", "refused", "one of each"])
def test_start_beyond_the_limit_of_runs_is_refused_with_a_blocker_whatever_became_of_the_runs(tmp_path, scenarios):
    factory = Factory(tmp_path)
    approval = factory.project.approve()
    for scenario in scenarios:
        answer = run_to_its_end(factory, scenario)
        assert isinstance(answer, Refused if scenario == "start_refused" else StartedRun), answer
        assert answer.work_order_id is not None                    # each of them has a work order, and so counts
    runs = factory.project.of_kind("run")
    assert [(r.data["outcome"], r.data["reason"]["code"]) for r in runs] == [OUTCOMES[s] for s in scenarios]
    assert len(factory.project.of_kind("workorder")) == RUNS and factory.controller.open_blockers() == []

    factory.adapter.set_default_scenario("success")
    before = len(factory.project.read())
    refused = factory.start()
    assert isinstance(refused, Refused) and refused.run_id is None and refused.work_order_id is None
    assert len(factory.project.of_kind("workorder")) == RUNS           # no fourth work order
    assert len(factory.project.read()) == before + 1                    # one record: the blocker
    (blocker,) = factory.controller.open_blockers()
    assert blocker.id == refused.blocker_id and blocker.signer == "factory@role-factory"
    assert blocker.data["reason"]["code"] == "run_limit"
    assert blocker.data["affects"] == {"task": TASK, "run": "none"}
    assert blocker.data["event"] == {"kind": "run_limit", "ref": approval}
    # the blocker names the limit and the count
    text = blocker.data["reason"]["text"]
    assert text == refused.reasons[0]
    assert f"limit of {RUNS} runs" in text and f"{RUNS} work orders" in text and approval in text and TASK in text


@pytest.mark.req("SR-008", "FR-066")
def test_limit_of_runs_is_not_lifted_by_asking_again_or_by_a_retry(tmp_path):
    factory = Factory(tmp_path)
    factory.project.approve()
    for _ in range(RUNS):
        run_to_its_end(factory, "agent_error")
    first = factory.start()
    assert isinstance(first, Refused) and first.blocker_id is not None
    # while the blocker is open, a start is refused for the blocker, and no second blocker is written
    again = factory.start()
    assert isinstance(again, Refused) and again.blocker_id is None and first.blocker_id in again.reasons[0]
    assert [b.id for b in factory.controller.open_blockers()] == [first.blocker_id]
    # `retry` closes the blocker, not the count: the next start reaches the limit again
    factory.project.decide(first.blocker_id, "retry")
    factory.clock.advance(1)
    second = factory.start()
    assert isinstance(second, Refused) and second.blocker_id not in (None, first.blocker_id)
    assert "limit of 3 runs" in second.reasons[0]
    assert len(factory.project.of_kind("workorder")) == RUNS


@pytest.mark.req("SR-008", "FR-030")
def test_new_approval_of_the_states_starts_the_count_of_runs_again(tmp_path):
    factory = Factory(tmp_path)
    first = factory.project.approve()
    for _ in range(RUNS):
        run_to_its_end(factory, "agent_error")
    refused = factory.start()
    assert isinstance(refused, Refused)
    factory.project.decide(refused.blocker_id, "retry")
    factory.clock.advance(1)

    second = factory.project.approve()                              # the same states, approved once more
    records = factory.project.read()
    assert (RunController.runs_from(records, TASK, first), RunController.runs_from(records, TASK, second)) == (RUNS, 0)
    for number in range(1, RUNS + 1):
        started = run_to_its_end(factory, "agent_error")
        assert isinstance(started, StartedRun), started
        assert RunController.runs_from(factory.project.read(), TASK, second) == number
    assert len(factory.project.of_kind("workorder")) == 2 * RUNS
    assert all(o.data["starts_from"]["approval"] == second for o in factory.project.of_kind("workorder")[RUNS:])
    again = factory.start()                                         # and the new count has the same limit
    assert isinstance(again, Refused) and second in again.reasons[0]
    assert factory.project.of_kind("blocker")[-1].data["event"] == {"kind": "run_limit", "ref": second}


@pytest.mark.req("SR-008")
def test_start_the_core_refused_without_a_work_order_does_not_count_and_runs_of_another_task_do_not_either(tmp_path):
    factory = Factory(tmp_path)
    assert isinstance(factory.start(), Waiting)                     # not approved: nothing is written, nothing counts
    approval = factory.project.approve()
    factory.adapter.set_default_scenario("slow")
    started = factory.start()
    for _ in range(4):
        assert isinstance(factory.start(), Refused)                 # the open run refuses; no work order is written
    assert RunController.runs_from(factory.project.read(), TASK, approval) == 1
    assert RunController.runs_from(factory.project.read(), OTHER_TASK, approval) == 0
    assert [b for b in factory.controller.open_blockers() if b.data["reason"]["code"] == "run_limit"] == []
    assert isinstance(started, StartedRun)


@pytest.mark.support
def test_default_scenario_of_the_test_adapter():
    clock = FakeClock()
    adapter = get_adapter("test", clock=clock, default_scenario="agent_error")
    order = {"run": "RUN-20261124T000000Z-ffffff", "limits": {"time_minutes": 5, "turns": 3},
             "base_commit": "1" * 40, "allowed_paths": ["src/"], "model_requested": "model"}
    adapter.start(order)
    clock.advance(1)
    assert adapter.status(order["run"]).reason == "agent_error"
    with pytest.raises(ValueError):
        adapter.set_default_scenario("something else")
    assert isinstance(Unresolved("x"), Unresolved)
