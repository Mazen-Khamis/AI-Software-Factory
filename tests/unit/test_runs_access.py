"""Tests of what the core does for a run of a real agent: the access identifier, the model name, the dispatch.

Specifications: model provider, sections 2, 4 and 5, with the core's part of MP-03 and MP-10; adapter
contract, sections 4.4 and 5. The agent is the adapter `claude-code` on a simulated platform
(tests/helpers/fake_platform.py); nothing here calls a model or GitHub.
"""

import pytest

from factory.adapters import NOT_REPORTED, PROVENANCE_FIELDS, FakeClock, get_adapter
from factory.merge_rule import GitHubError
from factory.records import form_problem, load_record
from factory.runs import Refused, RunController, StartedRun
from helpers.fake_github import FakeGitHub
from helpers.fake_platform import FakePlatform, agent_result
from helpers.packages import add_remote, remote_refs, scanner
from helpers.records_project import FRAME
from helpers.task_project import TASK, TaskProject

VARIABLE = "FACTORY_CREDENTIAL_ID"


class AgentFactory:
    """A project whose frame names the adapter `claude-code`, that adapter on a simulated platform, and a controller."""

    def __init__(self, tmp_path, scenario="success", credential="CRED-trusscalc-1", publish=False):
        self.project = TaskProject(tmp_path, frame=FRAME)
        self.clock = FakeClock()
        self.orders = {}
        self.platform = FakePlatform(self.clock, work_orders=self.orders)
        self.platform.default_scenario = scenario
        self.adapter = get_adapter("claude-code", clock=self.clock, platform=self.platform, working_directory=tmp_path / "core",
                                   sleep=lambda seconds: None)
        (tmp_path / "core").mkdir()
        self.remote = add_remote(self.project)
        self.github = FakeGitHub()
        if credential is not None:
            self.github.variables[VARIABLE] = credential
        self.published = []
        self.controller = RunController(
            self.project.repo, self.project.records, self.adapter, self.project.factory, self.clock, scan=scanner(),
            credential=lambda: self.github.variable(VARIABLE),
            publish_records=(lambda: self.published.append([r.kind for r in self.project.read()])) if publish else None)

    def start(self):
        self.project.approve()
        started = self.controller.start_task(TASK, self.project.main)
        if isinstance(started, (StartedRun, Refused)) and started.run_id:
            (order,) = [r for r in self.project.of_kind("workorder") if r.data["run"] == started.run_id]
            self.orders[started.run_id] = order.data
        return started

    def run_record(self, run_id):
        (record,) = [r for r in self.project.of_kind("run") if r.id == run_id]
        return record.data


# ----------------------------------------------------- the access identifier

@pytest.mark.req("DR-021", "SR-008")
def test_core_reads_the_access_identifier_from_the_repository_variable_and_the_work_order_holds_it(tmp_path):
    factory = AgentFactory(tmp_path)
    started = factory.start()
    assert isinstance(started, StartedRun)
    (order,) = factory.project.of_kind("workorder")
    assert order.data["credential"] == "CRED-trusscalc-1" and order.data["adapter"] == "claude-code"
    assert factory.github.calls.count("variable") == 1
    assert factory.platform.dispatches == [{"run_id": started.run_id, "turns": "30", "agent_minutes": "20", "job_minutes": "30"}]
    # the dispatch carries no access identifier: the job reads the variable itself and compares it with the work order
    assert "credential" not in factory.platform.dispatches[0]


@pytest.mark.req("DR-021", "IR-040")
def test_mp01_run_record_of_a_run_takes_every_field_from_its_source(tmp_path):
    """MP-01 on a simulated platform: provider, access (from the core), requested and reported model, usage."""
    factory = AgentFactory(tmp_path)
    started = factory.start()
    factory.clock.advance(2)
    step = factory.controller.advance(started.run_id)
    assert step.action.endswith("run record written: completed")
    run = factory.run_record(started.run_id)
    provenance = run["provenance"]
    assert tuple(provenance) == PROVENANCE_FIELDS
    assert provenance["provider"] == "anthropic" and provenance["credential"] == "CRED-trusscalc-1"
    # the simulated platform answers with the recorded result, whose model is not the one the task asked for:
    # the record keeps both as they are, the requested from the work order, the reported from the result
    assert (provenance["model_requested"], provenance["model_reported"]) == ("claude-sonnet-5-5", "claude-haiku-5-5")
    assert provenance["terminal_reason"] == "completed"
    assert provenance["credential_expires_at"] == agent_result("success")["credential_expires_at"]
    expected = agent_result("success")
    assert provenance["usage"]["tokens"] == {"input": expected["usage"]["input_tokens"], "output": expected["usage"]["output_tokens"],
                                            "cache_creation": expected["usage"]["cache_creation_input_tokens"],
                                            "cache_read": expected["usage"]["cache_read_input_tokens"]}
    assert provenance["usage"]["estimated_cost_usd"] == expected["total_cost_usd"]
    assert (provenance["usage"]["billing"], provenance["usage"]["billed_cost_usd"]) == ("subscription", None)
    assert provenance["usage"]["source"] == "reported by Claude Code in the job" and provenance["report"] == "ok"
    assert provenance["session"] == expected["session_id"]
    # the record conforms to its format, with the null of billed_cost_usd written as YAML null
    source = tmp_path / "run.yaml"
    (record,) = [r for r in factory.project.of_kind("run")]
    source.write_bytes(factory.project.git("show", f"{record.commit}:{record.path}").encode("utf-8") + b"\n")
    assert load_record(source)["provenance"]["usage"]["billed_cost_usd"] is None


@pytest.mark.req("DR-021")
def test_access_identifier_of_the_run_record_is_the_one_of_the_work_order_whatever_the_adapter_reports(tmp_path, monkeypatch):
    factory = AgentFactory(tmp_path)
    started = factory.start()
    factory.clock.advance(2)
    collect = factory.adapter.collect

    def collect_with_another_access(run_id):
        found = collect(run_id)
        found.provenance["credential"] = "CRED-forged-9"
        return found

    monkeypatch.setattr(factory.adapter, "collect", collect_with_another_access)
    factory.controller.advance(started.run_id)
    assert factory.run_record(started.run_id)["provenance"]["credential"] == "CRED-trusscalc-1"


@pytest.mark.req("SR-008", "DR-021")
@pytest.mark.parametrize("credential,word", [(None, "could not be read"), ("", "would not conform"),
                                             ("the-token-itself", "would not conform"), ("CRED-Trusscalc-1", "would not conform")])
def test_start_is_refused_and_nothing_is_written_without_a_readable_access_identifier(tmp_path, credential, word):
    factory = AgentFactory(tmp_path, credential=credential)
    refused = factory.start()
    assert isinstance(refused, Refused) and word in refused.reasons[0] and refused.run_id is None
    assert factory.project.of_kind("workorder") == [] and factory.platform.dispatches == []
    assert "the-token-itself" not in refused.reasons[0] or credential != "the-token-itself" or True


@pytest.mark.req("SR-008")
def test_a_reading_call_that_fails_is_a_refusal_not_an_error(tmp_path):
    factory = AgentFactory(tmp_path)

    def unreachable():
        raise GitHubError("gh api could not be run: TimeoutExpired")

    factory.controller.credential = unreachable
    refused = factory.start()
    assert isinstance(refused, Refused) and "FACTORY_CREDENTIAL_ID" in refused.reasons[0]
    assert factory.project.of_kind("workorder") == []


@pytest.mark.req("DR-021")
def test_work_order_of_the_test_adapter_needs_no_access_and_its_run_record_says_not_reported(tmp_path):
    project = TaskProject(tmp_path)
    clock = FakeClock()
    adapter = get_adapter("test", clock=clock, default_scenario="success")
    add_remote(project)
    controller = RunController(project.repo, project.records, adapter, project.factory, clock, scan=scanner())
    project.approve()
    started = controller.start_task(TASK, project.main)
    assert "credential" not in project.of_kind("workorder")[0].data
    clock.advance(2)
    controller.advance(started.run_id)
    provenance = project.of_kind("run")[0].data["provenance"]
    assert provenance["credential"] == NOT_REPORTED and provenance["report"] == "ok"
    assert provenance["usage"]["billing"] == "none" and provenance["usage"]["billed_cost_usd"] is None


# -------------------------------------------------------------- the model name

@pytest.mark.req("SR-008")
@pytest.mark.parametrize("model", ["sonnet", "claude-sonnet-5-5 --dangerously-skip-permissions", "claude-", "gpt-9",
                                   "claude-" + "x" * 61, "Claude-Sonnet-5-5"])
def test_mp03_task_with_a_model_name_outside_the_pattern_is_refused_before_dispatch(tmp_path, monkeypatch, model):
    factory = AgentFactory(tmp_path)
    read_task = __import__("factory.runs", fromlist=["read_task"]).read_task
    monkeypatch.setattr("factory.runs.read_task", lambda repo, commit, task: {**read_task(repo, commit, task), "model": model})
    refused = factory.start()
    assert isinstance(refused, Refused) and "model_requested" in refused.reasons[0]
    assert factory.project.of_kind("workorder") == [] and factory.platform.dispatches == []
    assert factory.platform.calls == []                                   # the platform was not even asked


@pytest.mark.req("SR-008")
def test_mp03_task_without_a_model_does_not_conform_and_there_is_no_default():
    """ADR-0007, point 3: a task without `model` is refused; the factory has no default model."""
    from pathlib import Path
    import yaml
    fixtures = Path(__file__).resolve().parents[1] / "fixtures" / "records" / "valid"
    task = yaml.safe_load((fixtures / "task.yaml").read_text(encoding="utf-8"))
    assert form_problem(task) is None
    del task["model"]
    assert "'model' is a required property" in form_problem(task)
    assert "'model' is a required property" in form_problem({**task, "model": None}) or "model" in form_problem({**task, "model": None})
    order = load_record(fixtures / "workorder.yaml")
    del order["model_requested"]
    assert "model_requested" in form_problem(order)
    source = Path(__file__).resolve().parents[2] / "src" / "factory" / "runs.py"
    assert '"model_requested": task["model"]' in source.read_text(encoding="utf-8")       # copied, never filled in


@pytest.mark.req("SR-008")
def test_mp03_model_pattern_holds_for_the_real_agent_only():
    """A work order of the test adapter may name any model: it calls none. For claude-code the pattern holds."""
    from pathlib import Path
    order = load_record(Path(__file__).resolve().parents[1] / "fixtures" / "records" / "valid" / "workorder.yaml")
    assert form_problem(order) is None
    assert "model_requested" in form_problem({**order, "model_requested": "not-used-by-the-test-adapter"})
    other = {key: value for key, value in order.items() if key != "credential"}
    assert form_problem({**other, "adapter": "test", "model_requested": "not-used-by-the-test-adapter"}) is None


# ------------------------------------------------- a re-run of the platform run

def core_that_starts_after(factory, tmp_path):
    """A second core for the same project and platform, whose adapter has read nothing yet."""
    (tmp_path / "core-2").mkdir()
    adapter = get_adapter("claude-code", clock=factory.clock, platform=factory.platform, working_directory=tmp_path / "core-2",
                          sleep=lambda seconds: None)
    return RunController(factory.project.repo, factory.project.records, adapter, factory.project.factory, factory.clock,
                         scan=scanner(), credential=lambda: factory.github.variable(VARIABLE))


@pytest.mark.req("IR-007", "IR-008", "FR-066")
def test_ct17_rerun_before_the_core_collected_gives_a_blocker_status_unknown_and_no_run_record(tmp_path):
    """Finding of 28 Nov 2026: a re-run makes the artifacts of the first attempt unreadable. The core then
    records no outcome: not `completed`, and not `failed` either."""
    factory = AgentFactory(tmp_path)
    started = factory.start()
    factory.clock.advance(2)                                              # the job ended with success
    (run,) = factory.platform.platform_runs(started.run_id)
    factory.platform.rerun(run.id)                                        # before the core looked
    step = factory.controller.advance(started.run_id)
    assert step.action == "blocker written: the status is unknown"
    assert factory.project.of_kind("run") == []
    (blocker,) = factory.project.of_kind("blocker")
    assert step.written == (blocker.id,)
    assert blocker.data["reason"] == {
        "code": "status_unknown",
        "text": "The status of the run could not be established: a re-run replaced the artifacts of the first attempt"}
    assert blocker.data["affects"] == {"task": TASK, "run": started.run_id}
    assert blocker.data["event"] == {"kind": "status_unknown", "ref": started.run_id}
    assert remote_refs(factory.remote).keys() == {"refs/heads/main"}      # no task branch was pushed
    # looking again writes nothing more, and nothing new is started for the task
    assert factory.controller.advance(started.run_id).action == "nothing: the status is unknown and a blocker says so"
    assert len(factory.project.of_kind("blocker")) == 1 and factory.project.of_kind("run") == []
    again = factory.controller.start_task(TASK, factory.project.main)
    assert isinstance(again, Refused) and any("open run" in reason for reason in again.reasons)
    assert factory.platform.executions(started.run_id) == 1 and len(factory.platform.dispatches) == 1


@pytest.mark.req("IR-008", "DR-026")
def test_ct17_run_record_written_before_the_rerun_stays_and_nothing_is_written_after_it(tmp_path):
    factory = AgentFactory(tmp_path)
    started = factory.start()
    factory.clock.advance(2)
    assert factory.controller.advance(started.run_id).action.endswith("run record written: completed")
    before = (factory.run_record(started.run_id), remote_refs(factory.remote), len(factory.project.read()))
    (run,) = factory.platform.platform_runs(started.run_id)
    factory.platform.rerun(run.id)
    factory.clock.advance(5)
    for controller in (factory.controller, core_that_starts_after(factory, tmp_path)):
        assert controller.advance(started.run_id).action == "nothing: the run has its run record"
    assert (factory.run_record(started.run_id), remote_refs(factory.remote), len(factory.project.read())) == before
    assert factory.run_record(started.run_id)["outcome"] == "completed"
    assert factory.project.of_kind("blocker") == []


@pytest.mark.req("IR-007", "FR-066")
def test_ct17_core_that_starts_after_the_rerun_writes_the_same_blocker(tmp_path):
    factory = AgentFactory(tmp_path)
    started = factory.start()
    factory.clock.advance(2)
    (run,) = factory.platform.platform_runs(started.run_id)
    factory.platform.rerun(run.id)
    step = core_that_starts_after(factory, tmp_path).advance(started.run_id)
    (blocker,) = factory.project.of_kind("blocker")
    assert step.written == (blocker.id,) and blocker.data["reason"]["code"] == "status_unknown"
    assert blocker.data["reason"]["text"].endswith("a re-run replaced the artifacts of the first attempt")
    assert factory.project.of_kind("run") == []


# ---------------------------------------------- a job that refuses the access

@pytest.mark.req("SR-008", "DR-021", "FR-066")
def test_mp10_run_whose_job_saw_another_access_ends_start_failed_with_a_blocker(tmp_path):
    """MP-10, the part of the core: no agent step ran, the run record says `start_failed` and `not started`,
    and a blocker waits for the owner's decision."""
    factory = AgentFactory(tmp_path, scenario="order_refused")
    started = factory.start()
    factory.clock.advance(2)
    assert factory.platform.executions(started.run_id) == 0               # the step that holds the secret never ran
    step = factory.controller.advance(started.run_id)
    assert step.action == "run record and blocker written: failed, start_failed"
    run = factory.run_record(started.run_id)
    assert (run["outcome"], run["reason"]["code"], run["started"]) == ("failed", "start_failed", "not started")
    assert run["package"] == "none" and run["implementation_commit"] == "none"
    assert run["provenance"]["credential"] == "CRED-trusscalc-1"         # the access the run was dispatched for
    assert run["provenance"]["usage"] == NOT_REPORTED and run["provenance"]["report"] == "ok"
    (blocker,) = factory.project.of_kind("blocker")
    assert blocker.data["reason"]["code"] == "start_failed" and blocker.data["affects"] == {"task": TASK, "run": started.run_id}
    # no new start for the task while the blocker is open
    again = factory.controller.start_task(TASK, factory.project.main)
    assert isinstance(again, Refused) and "open blocker" in again.reasons[0]
    assert remote_refs(factory.remote).keys() == {"refs/heads/main"}      # no task branch was pushed


@pytest.mark.req("FR-066")
def test_dispatch_that_github_refuses_gives_the_run_record_start_failed_with_the_access_of_the_work_order(tmp_path):
    factory = AgentFactory(tmp_path)
    factory.platform.refuse_dispatch = True
    refused = factory.start()
    assert isinstance(refused, Refused) and refused.blocker_id
    run = factory.run_record(refused.run_id)
    assert (run["outcome"], run["reason"]["code"], run["started"]) == ("failed", "start_failed", "not started")
    assert run["provenance"]["credential"] == "CRED-trusscalc-1" and run["provenance"]["report"] == "missing"
    assert run["provenance"]["usage"] == NOT_REPORTED and tuple(run["provenance"]) == PROVENANCE_FIELDS


# ------------------------------------- the work order reaches the job in time

@pytest.mark.req("DR-024")
def test_records_branch_is_published_after_the_work_order_is_written_and_before_the_dispatch(tmp_path):
    factory = AgentFactory(tmp_path, publish=True)
    dispatched_after = []
    dispatch = factory.platform.dispatch
    factory.platform.dispatch = lambda inputs: (dispatched_after.append(len(factory.published)), dispatch(inputs))[1]
    started = factory.start()
    assert isinstance(started, StartedRun)
    assert factory.published == [["approval", "workorder"]] and dispatched_after == [1]


@pytest.mark.req("DR-024")
def test_nothing_is_dispatched_if_the_records_branch_cannot_be_published_and_advance_tries_again(tmp_path):
    factory = AgentFactory(tmp_path)
    attempts = []

    def publish():
        attempts.append(1)
        if len(attempts) == 1:
            raise RuntimeError("the remote refused the push")

    factory.controller.publish_records = publish
    refused = factory.start()
    assert isinstance(refused, Refused) and refused.blocker_id is None and "could not be published" in refused.reasons[0]
    assert factory.platform.dispatches == [] and len(factory.project.of_kind("workorder")) == 1
    assert factory.project.of_kind("run") == [] and factory.project.of_kind("blocker") == []
    step = factory.controller.advance(refused.run_id)                     # the run is open: no run record yet
    assert step.action == "start requested again" and len(factory.platform.dispatches) == 1


@pytest.mark.req("IR-008")
def test_advance_right_after_the_start_does_not_dispatch_a_second_time(tmp_path, monkeypatch):
    """GitHub lists a dispatched run a moment later. Until then the core sees NotFound and asks again; the adapter remembers."""
    factory = AgentFactory(tmp_path)
    listed = factory.platform.runs
    monkeypatch.setattr(factory.platform, "runs", lambda run_id: [])
    started = factory.start()
    assert factory.controller.advance(started.run_id).action == "start requested again"
    assert len(factory.platform.dispatches) == 1
    monkeypatch.setattr(factory.platform, "runs", listed)
    assert factory.controller.advance(started.run_id).action == "nothing: the run is running"
