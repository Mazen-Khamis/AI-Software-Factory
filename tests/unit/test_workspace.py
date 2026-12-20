"""Tests of the workspace of the command center (proposed with RC-007).

What the core adds for it is tested on records; the frontend is checked as
text, for what it must never do. No test opens a browser.
"""

import json
import re
from dataclasses import dataclass
from pathlib import Path

import jsonschema
import pytest

from factory import use
from factory.center import resources
from factory.center.adapters import LiveAdapter, MockAdapter
from factory.cli import commands
from factory.application import activity, views, workflow
from helpers.cli_project import CliProject
from helpers.task_project import OTHER_TASK, SUPPORT_FILE, TASK

ROOT = Path(__file__).resolve().parents[2]
STATIC = ROOT / "src" / "factory" / "center" / "static"
CONTRACT = ROOT / "docs" / "03-architecture" / "spec" / "command-center"
SOURCES = {path.relative_to(STATIC).as_posix(): path.read_text(encoding="utf-8") for path in STATIC.rglob("*.*")}
PREFIX = {"approval": "APR", "blocker": "BLK", "decision": "DEC", "rejection": "REJ", "run": "RUN", "evidence": "EV", "workorder": "WO"}


@dataclass
class Record:
    kind: str
    id: str
    data: dict


def record(kind: str, minute: int, **data) -> Record:
    return Record(kind, f"{PREFIX[kind]}-20261204T10{minute:02d}00Z-{minute:06x}", {"created": f"2026-12-04T10:{minute:02d}:00Z", **data})


def run_record(minute: int, usage="not reported", **data) -> Record:
    provenance = {"credential": "CRED-1", "model_requested": "m1", "model_reported": "m1", "usage": usage,
                  "adapter": {"name": "scripted", "version": "0"}, **data.pop("provenance", {})}
    return record("run", minute, provenance=provenance, **{"started": "not started", "ended": "2026-12-04T10:30:00Z", "outcome": "completed", **data})


@pytest.fixture
def made(tmp_path, monkeypatch, capsys):
    return CliProject(tmp_path, monkeypatch, capsys)


# ------------------------------------------------------------ the core: sums and events

@pytest.mark.req("FR-149")
def test_overview_carries_the_sums_the_records_as_events_and_the_latest_merged_change(made):
    before = made.factory("overview", "--json").json["data"]
    assert before["activity"] == {"events": [], "total": 0} and before["latest_completed"] is None
    assert before["summary"]["evidence"] == {"passed": 0, "failed": 0, "not executable": 0}
    assert before["summary"]["use"]["runs"] == 0 and before["summary"]["decisions_waiting"] == len(before["waiting"])
    run = made.to_evidence()
    data = made.factory("overview", "--json").json["data"]
    events = data["activity"]["events"]
    assert [(event["kind"], event["stage"], event["task"], event["run"]) for event in events] == [
        ("approval", "approval_of_states", TASK, None), ("workorder", "agent_run", TASK, run), ("run", "agent_run", TASK, run),
        ("evidence", "verification", TASK, run)]
    assert {event["record"] for event in events} == set(made.ids()) and data["activity"]["total"] == 4
    assert events[-1]["text"] == "verification passed" and events[-1]["at"] == made.records("evidence")[0].data["created"]
    assert data["summary"]["evidence"]["passed"] == 1 and data["summary"]["use"]["runs"] == 1
    assert data["latest_completed"] is None                                     # verified is not merged
    assert made.factory("approve", "change", run).code == 0 and made.factory("merge", run).code == 0
    made.pull_main()
    answer = made.factory("overview", "--json")
    done = answer.json["data"]["latest_completed"]
    assert done["task"] == TASK and done["run"] == run and done["evidence"] == [made.records("evidence")[0].id]
    assert done["approvals"] == [made.records("approval")[1].id] and done["merge_commit"] == answer.json["data"]["runs"][0]["merge_commit"]
    sums = answer.json["data"]["summary"]["use"]
    assert sums["runs_without_estimate"] == (1 if done["estimated_cost_usd"] is None else 0)       # no estimate is not zero
    text = made.factory("overview").out
    assert "verification: 1 passed, 0 failed, 0 not executable" in text and "not billed" in text


@pytest.mark.req("FR-149")
def test_a_record_outside_a_run_is_an_event_of_its_task_and_a_decision_has_the_stage_of_its_blocker():
    approval = record("approval", 1, covers=[{"kind": "frame", "ref": "frame"}, {"kind": "task", "ref": "TASK-0001"}])
    blocker = record("blocker", 2, reason={"code": "verification_failed", "text": "one test failed"},
                     affects={"task": "TASK-0001", "run": "none"})
    decision = record("decision", 3, blocker=blocker.id, decision="retry")
    moved = record("blocker", 4, reason={"code": "base_moved", "text": "main moved"},
                   affects={"task": "TASK-0001", "run": "RUN-20261204T100000Z-aaaaaa"})
    events = activity.events([approval, blocker, decision, moved], [])
    assert [(event["record"], event["run"], event["stage"], event["text"]) for event in events] == [
        (approval.id, None, "approval_of_states", "approval of the states"),
        (blocker.id, None, "verification", "blocker verification_failed"),
        (decision.id, None, "verification", "decision retry"),
        (moved.id, "RUN-20261204T100000Z-aaaaaa", "merge", "blocker base_moved")]
    assert {event["task"] for event in events} == {"TASK-0001"} and {event["stage"] for event in events} <= set(activity.STAGES)


@pytest.mark.req("FR-149")
def test_the_sum_of_the_use_counts_a_run_once_and_a_run_without_estimate_as_unknown_never_as_zero():
    tokens = {"input": 1, "output": 2, "cache_creation": 3, "cache_read": 4}
    records = [run_record(1), run_record(2, {"models": {"m1": tokens, "m2": tokens}, "estimated_cost_usd": 0.5}),
               run_record(3, {"tokens": tokens, "cost_usd": 0.25}), run_record(4, {"tokens": tokens})]
    sums = use.totals(records)
    assert (sums["runs"], sums["runs_without_estimate"], sums["estimated_cost_usd"]) == (4, 2, 0.75)
    assert sum(row["runs"] for row in sums["rows"]) > 4                 # the rows count a run under each of its models
    assert sums["rows"] == use.as_data(use.use_by_access(records)) and use.estimate_of("not reported") is None


@pytest.mark.req("FR-149")
def test_the_sums_count_the_records_by_kind_and_the_time_of_the_runs_that_have_a_start_and_an_end():
    records = [run_record(1, started="2026-12-04T10:20:00Z"), run_record(2, started="2026-12-04T10:29:30Z"), run_record(3),
               record("approval", 4, covers=[{"kind": "task", "ref": "TASK-0001"}])]
    sums = activity.summary(records, [])
    assert sums["records"] == {"approval": 1, "rejection": 0, "decision": 0, "evidence": 0, "workorder": 0, "run": 3, "blocker": 0}
    assert sums["run_seconds"] == {"runs": 2, "total": 630, "shortest": 30, "longest": 600}          # the run that never started counts for none
    assert activity.summary([], [])["run_seconds"] == {"runs": 0, "total": 0, "shortest": None, "longest": None}


@pytest.mark.req("FR-150")
def test_the_agents_are_those_the_run_and_evidence_records_name_and_no_others(made):
    named = {"agent": {"name": "claude-code", "version": "2.1"}}
    records = [run_record(1, provenance=named, started="2026-12-04T10:20:00Z"), run_record(2, provenance=named, outcome="failed"),
               run_record(3), record("workorder", 4, adapter="another-agent"),
               record("evidence", 5, result="passed", verification={"definition": "verify.yml@" + "a" * 40}),
               record("evidence", 6, result="failed", verification={"definition": "verify.yml@" + "b" * 40})]
    found = activity.agents(records)
    assert [(agent["id"], agent["role"], len(agent["runs"]), len(agent["evidence"]), agent["outcomes"], agent["duration_seconds"])
            for agent in found] == [("claude-code 2.1", "coding agent", 2, 0, {"completed": 1, "failed": 1}, 600),
                                    ("scripted 0", "coding agent", 1, 0, {"completed": 1}, None),      # before work package 11: the adapter
                                    ("verify.yml", "verification", 0, 2, {"passed": 1, "failed": 1}, None)]
    assert activity.agents(records[3:4]) == []                                  # a work order asks for an agent; it names none that ran
    run = made.to_evidence()
    coding, verification = made.factory("workflow", "--json").json["data"]["agents"]
    assert coding["runs"] == [run] and verification["evidence"] == [made.records("evidence")[0].id] and verification["role"] == "verification"


# ------------------------------------------------------------ the core: the workflow of a task

def stages(made, task=TASK) -> dict[str, dict]:
    data = made.factory("workflow", "--json").json["data"]
    (found,) = [entry for requirement in data["requirements"] for entry in requirement["tasks"] if entry["id"] == task]
    assert [stage["id"] for stage in found["stages"]] == data["stages"] == list(activity.STAGES)
    return {stage["id"]: stage for stage in found["stages"]} | {"task": found}


def states(found: dict) -> list[str]:
    return [found[name]["state"] for name in activity.STAGES]


@pytest.mark.req("FR-150")
def test_workflow_derives_every_stage_of_a_task_from_its_records_from_the_first_approval_to_the_merge(made):
    first = stages(made)
    assert states(first) == ["completed", "completed", "waiting", "waiting", "waiting", "waiting", "waiting"]
    assert first["approval_of_states"]["command"] == f"factory approve task {TASK}" and first["approval_of_states"]["key"] == "human"
    assert first["agent_run"]["command"] is None and first["task"]["runs"] == []
    assert made.factory("approve", "task", TASK).code == 0
    approved = stages(made)
    assert states(approved)[2:4] == ["completed", "waiting"] and approved["approval_of_states"]["records"] == [made.records("approval")[0].id]
    assert approved["agent_run"]["command"] == f"factory run {TASK}" and approved["agent_run"]["key"] == "recording"
    assert made.factory("run", TASK).code == 0
    run, evidence = made.run_id(), made.records("evidence")[0].id
    verified = stages(made)
    assert states(verified) == ["completed"] * 5 + ["waiting", "waiting"]
    assert verified["agent_run"]["records"] == [made.records("workorder")[0].id, run] and verified["verification"]["records"] == [evidence]
    assert verified["change_approval"] | {"text": ""} == {"id": "change_approval", "state": "waiting", "text": "", "records": [evidence],
                                                         "command": f"factory approve change {run}", "key": "human"}
    assert verified["merge"]["command"] is None and verified["merge"]["key"] is None
    assert made.factory("approve", "change", run).code == 0
    to_merge = stages(made)
    assert to_merge["change_approval"]["state"] == "completed" and to_merge["merge"]["command"] == f"factory merge {run}"
    assert to_merge["merge"]["key"] == "recording" and to_merge["merge"]["records"] == [made.records("approval")[1].id]
    assert made.factory("merge", run).code == 0
    made.pull_main()
    merged = stages(made)
    assert states(merged) == ["completed"] * 7 and all(merged[name]["command"] is None for name in activity.STAGES)
    assert states(stages(made, OTHER_TASK))[2:] == ["waiting"] * 5                   # the other task is not touched by it


@pytest.mark.req("FR-146", "FR-150")
def test_a_merged_task_whose_states_changed_afterwards_is_stale_and_asks_nothing_of_the_owner(made):
    """Finding of 6 Dec 2026 in trusscalc: the re-keying of the owner changed the frame state of three merged tasks, and the
    inbox asked a new approval of their states, which permits nothing anybody waits for."""
    made.factory("approve", "task", TASK)
    made.factory("run", TASK)
    run = made.run_id()
    made.factory("approve", "change", run)
    made.factory("merge", run)
    made.pull_main()
    made.project.commit("main", {SUPPORT_FILE: b"# fixtures of the acceptance tests, changed after the merge\n"})
    found = stages(made)
    assert found["task"]["status"] == "stale"                                          # the information stays
    assert states(found) == ["completed"] * 7 and all(found[name]["command"] is None for name in activity.STAGES)
    assert "no longer current" in found["approval_of_states"]["text"]
    assert found["approval_of_states"]["records"] == [made.records("approval")[0].id]
    items = made.factory("inbox", "--json").json["data"]["items"]
    assert [(item["kind"], item["task"]) for item in items] == [("approve_states", OTHER_TASK)]    # the task never run still waits


@pytest.mark.req("FR-146", "FR-150")
def test_an_abandoned_task_asks_nothing_of_the_owner_until_its_states_are_approved_again_by_hand(tmp_path, monkeypatch, capsys):
    """Finding of 8 Dec 2026 in trusscalc: TASK-0002, whose blocker was decided abandon, asked a new approval of its states in the
    inbox and said "needs you" in the workflow; and a run it offered, the core refuses after an abandonment (FR-066)."""
    failing = CliProject(tmp_path, monkeypatch, capsys, verification="failed")
    failing.to_evidence()
    blocker = failing.records("blocker")[0].id
    assert failing.factory("decide", blocker, "abandon", "--note", "REQ-0001 is met by another task.").code == 0
    decision = failing.records("decision")[0].id
    found = stages(failing)
    assert found["approval_of_states"]["state"] == "waiting" and found["approval_of_states"]["text"].startswith(f"abandoned by the decision {decision}")
    assert found["approval_of_states"]["records"][-1] == decision and all(found[name]["command"] is None for name in activity.STAGES)
    failing.project.commit("main", {SUPPORT_FILE: b"# fixtures of the acceptance tests, changed after the abandonment\n"})
    found = stages(failing)                                                                # stale, as TASK-0002 after the re-keying
    assert found["task"]["status"] == "stale" and all(found[name]["command"] is None for name in activity.STAGES)
    items = failing.factory("inbox", "--json").json["data"]["items"]
    assert [(item["kind"], item["task"]) for item in items] == [("approve_states", OTHER_TASK)]    # the task never run still waits
    assert failing.factory("approve", "task", TASK).code == 0                              # by hand, the task is taken up again
    found = stages(failing)
    assert found["approval_of_states"]["state"] == "completed" and found["verification"]["command"] == f"factory run {TASK}"


@pytest.mark.req("FR-150")
def test_workflow_lists_each_run_with_agent_model_duration_use_and_its_trace_of_records(made):
    run = made.to_evidence()
    (shown,) = stages(made)["task"]["runs"]
    record, order = made.records("run")[0].data, made.records("workorder")[0]
    assert (shown["run"], shown["work_order"], shown["outcome"], shown["phase"]) == (run, order.id, "completed", "ready_for_review")
    assert shown["agent"] == record["provenance"]["agent"] and shown["model_reported"] == record["provenance"]["model_reported"]
    assert shown["model_requested"] == order.data["model_requested"] and shown["limits"] == order.data["limits"]
    assert shown["started"] == record["started"] and shown["ended"] == record["ended"] and shown["duration_seconds"] >= 0
    assert shown["estimated_cost_usd"] is None or shown["estimated_cost_usd"] >= 0          # none reported is None, never zero
    assert [(event["kind"], event["stage"]) for event in shown["trace"]] == [
        ("workorder", "agent_run"), ("run", "agent_run"), ("evidence", "verification")]


@pytest.mark.req("FR-150")
def test_a_failed_verification_fails_its_stage_names_its_blocker_and_leaves_the_other_task_alone(tmp_path, monkeypatch, capsys):
    failing = CliProject(tmp_path, monkeypatch, capsys, verification="failed")
    failing.to_evidence()
    found, blocker = stages(failing), failing.records("blocker")[0]
    assert states(found) == ["completed"] * 4 + ["failed", "waiting", "waiting"]
    assert found["verification"]["records"] == [record.id for record in failing.records("evidence")] + [blocker.id]
    assert found["verification"]["command"].startswith(f"factory decide {blocker.id} ") and found["verification"]["key"] == "human"
    assert found["task"]["blockers"] == [{"record": blocker.id, "code": blocker.data["reason"]["code"], "stage": "verification",
                                          "text": views.brief(blocker.data["reason"]["text"]), "run": failing.run_id(), "decision": None}]
    other = stages(failing, OTHER_TASK)
    assert "failed" not in states(other) and "blocked" not in states(other) and other["task"]["blockers"] == []


def chained(runs=(), approvals=(), status="approved") -> dict:
    """A task as `views.chain` gives it."""
    return {"id": "TASK-0001", "status": status, "tests": {"state": "sha256:" + "1" * 64, "acceptance_tests": ["tests/test_a.py"]},
            "approvals": list(approvals), "runs": list(runs), "abandoned": None}


def a_run(**changes) -> dict:
    return {"run": "RUN-1", "work_order": "WO-1", "outcome": "completed", "phase": views.REVIEW, "implementation_commit": "a" * 40,
            "evidence": [], "approvals": [], "rejections": [], "blockers": [], "merge_commit": None} | changes


@pytest.mark.req("FR-150")
@pytest.mark.parametrize("task, waiting, blockers, stage, expected", [
    (chained([a_run(outcome="open", phase=views.AGENT)]), [{"kind": "open_run", "record": "WO-1", "command": "factory resume RUN-1"}], [],
     "agent_run", ("active", "factory resume RUN-1", "recording")),
    (chained([a_run(outcome="open", phase=views.DECISION)]), [{"kind": "blocker", "record": "BLK-1", "command": "factory decide BLK-1"}],
     [{"record": "BLK-1", "code": "status_unknown", "text": "no status", "stage": "agent_run", "run": "RUN-1", "decision": None}],
     "agent_run", ("failed", "factory decide BLK-1", "human")),
    (chained([a_run(outcome="failed", phase=views.ENDED)]), [],
     [{"record": "BLK-1", "code": "turn_limit", "text": "40 turns", "stage": "agent_run", "run": "RUN-1", "decision": "retry"}],
     "agent_run", ("failed", "factory run TASK-0001", "recording")),                       # decided: a new run may start
    (chained([a_run(phase=views.ENDED)]), [],
     [{"record": "BLK-1", "code": "verification_failed", "text": "1 failed", "stage": "verification", "run": "RUN-1", "decision": "retry"}],
     "verification", ("failed", "factory run TASK-0001", "recording")),
    (chained([a_run()]), [], [{"record": "BLK-0", "code": "turn_limit", "text": "40 turns", "stage": "agent_run", "run": "RUN-0",
                               "decision": "retry"}], "agent_run", ("completed", None, None)),       # a blocker of an earlier run
    (chained([a_run(phase=views.VERIFICATION)]), [{"kind": "open_run", "record": "WO-1", "command": "factory resume RUN-1"}], [],
     "verification", ("active", "factory resume RUN-1", "recording")),
    (chained([a_run(phase=views.REJECTED, rejections=[{"id": "REJ-1"}])], status="implemented"), [], [],
     "change_approval", ("failed", None, None)),
    (chained([a_run(phase=views.TO_MERGE, approvals=[{"id": "APR-2"}])]), [],
     [{"record": "BLK-2", "code": "base_moved", "text": "main moved", "stage": "merge", "run": "RUN-1", "decision": None}],
     "merge", ("blocked", None, None)),
    (chained(status="not approved"), [], [], "approval_of_states", ("waiting", None, None)),
])
def test_stage_states_of_an_open_run_a_blocker_a_rejection_and_a_decided_failure(task, waiting, blockers, stage, expected):
    found = {entry["id"]: entry for entry in workflow.stages_of(task, "sha256:" + "0" * 64, waiting, blockers, "factory {}".format)}
    assert (found[stage]["state"], found[stage]["command"], found[stage]["key"]) == expected
    assert {entry["state"] for entry in found.values()} <= set(workflow.STATES) and "sha256:" + "0" * 64 not in found["requirement"]["text"]


@pytest.mark.req("FR-150")
def test_workflow_is_a_reading_subcommand_it_shows_one_task_and_refuses_a_task_that_does_not_exist(made, monkeypatch):
    made.to_evidence()
    head = made.project.git("rev-parse", "refs/heads/factory-records")
    monkeypatch.delenv("FACTORY_HUMAN_KEY")
    monkeypatch.delenv("FACTORY_RECORDING_KEY")
    text = made.factory("workflow", TASK).out                                        # without a key
    assert "verification" in text and OTHER_TASK not in text and "factory approve change" in text
    refused = made.factory("workflow", "TASK-9999", "--json")
    assert refused.code == 2 and refused.json["error"]["code"] == "unknown_task"
    assert made.project.git("rev-parse", "refs/heads/factory-records") == head and "workflow" in commands.READING


# ------------------------------------------------------------ the workflow on its way to the screen

def conforms(answer: dict) -> list[str]:
    schema = json.loads((CONTRACT / "schemas" / f"{answer['resource']}.schema.json").read_text(encoding="utf-8"))
    return [error.message for error in jsonschema.Draft202012Validator(schema).iter_errors(answer["data"])]


@pytest.mark.req("FR-168")
def test_the_server_adds_the_project_to_the_workflow_of_the_core_and_makes_no_state(made):
    made.to_evidence()
    adapter = LiveAdapter(made.project.repo)
    name = adapter.get("overview")["data"]["projects"][0]["project"]["id"]
    served = adapter.get("workflow", project=name)
    assert served["outcome"] == "done" and conforms(served) == [] and served["data"]["project"]["id"] == name
    core = made.factory("workflow", "--json").json["data"]
    without = lambda data: json.loads(re.sub(r' --project \\"[^"]*\\"', "", json.dumps({**data, "project": None})))
    assert without(served["data"]) == without(core)                    # the same answer, but for the folder named in a command
    data = {"commit": "c" * 40, "stages": [], "requirements": [], "unreadable": [], "project": {"folder": "x", "source": "--project"}}
    overview = {"frame": {"project": "p", "confidentiality": "open"}, "repository": None, "project": {}}
    assert resources.workflow(overview, data) == {**data, "project": {"id": "p", "repository": None, "confidentiality": "open"}}


@pytest.mark.req("FR-168")
def test_the_mock_serves_a_normal_an_empty_a_failing_and_an_error_case_of_the_workflow():
    mock = MockAdapter()
    normal, empty = mock.get("workflow", project="trusscalc"), mock.get("workflow", project="beamcheck")
    warning, error = mock.get("workflow", project="trusscalc", case="warning"), mock.get("workflow", project="trusscalc", case="error")
    assert conforms(normal) == conforms(empty) == conforms(warning) == [] and empty["data"]["requirements"] == []
    seen = {stage["state"] for answer in (normal, warning) for requirement in answer["data"]["requirements"]
            for task in requirement["tasks"] for stage in task["stages"]}
    assert {"completed", "active", "waiting", "failed"} <= seen <= set(workflow.STATES)
    assert error["outcome"] not in ("done", "nothing_to_do") and error["data"] == {} and error["error"]["code"]


@pytest.mark.req("FR-168")
def test_the_canvas_knows_exactly_the_stages_and_states_of_the_core_and_holds_no_rule_over_records():
    canvas = SOURCES["viz/workflow.js"]
    labels = re.search(r"export const LABELS = \{(.*?)\};", canvas, flags=re.S)[1]
    assert re.findall(r"(\w+): \"", labels) == list(activity.STAGES)
    glyphs = re.search(r"export const GLYPHS = \{(.*?)\};", canvas, flags=re.S)[1]
    assert re.findall(r'"?([a-z][a-z ]*[a-z])"?: "', glyphs) == list(workflow.STATES)
    for name in ("viz/workflow.js", "screens/workflows.js"):
        for word in ("outcome", "phase", "result", "merge_commit", "approvals", "evidence"):         # what a state is derived from
            assert word not in SOURCES[name], (name, word)
    assert "stage.state" in canvas and "<canvas" not in canvas and "import(" not in canvas          # hand-written SVG, no library


@pytest.mark.req("FR-168")
def test_the_inspector_follows_the_selection_and_has_the_tab_ask_only_where_its_module_is_loaded():
    inspector, state = SOURCES["inspector.js"], SOURCES["state.js"]
    for words in ("Stage: ", "Key it needs", "Next command", "Failures", "Model as recorded", "Duration", "Trace of records", "Rests on"):
        assert words in inspector, words
    assert 'askTab ? button("ask", askTab.label) : []' in inspector and '"Ask"' not in inspector     # the tab comes with ask.js
    assert 'if (tab === "ask" && askTab) return [head, askTab.render()];' in inspector
    assert "thing.stage === selection.stage" in state                        # a selected stage marks its records wherever they are listed
    assert 'tab("graph", "Code graph")' in SOURCES["screens/project.js"] and "role: \"button\"" in SOURCES["viz/graph.js"]


@pytest.mark.req("FR-169")
def test_the_bottom_panel_draws_a_chart_only_from_two_real_times_and_otherwise_says_why():
    bottom, chart = SOURCES["bottom.js"], SOURCES["viz/timeline.js"]
    assert "distinctTimes(events) < 2" in bottom and "No chart: a timeline needs records at two different times" in bottom
    assert "new Set(events.map((event) => event.at)).size" in chart
    for name, text in scripts().items():
        assert "Math.random" not in text and "setInterval" not in text, name                 # nothing is made up and nothing ticks
    assert re.findall(r'(\w+): "([A-Z][a-z ]+)"', re.search(r"const TABS = \{(.*?)\};", bottom)[1]) == [
        ("timeline", "Timeline"), ("verification", "Verification history"), ("counts", "Durations and counts"), ("cost", "Cost and use")]
    assert "sums.records" in bottom and "sums.run_seconds" in bottom and "estimated, not billed" in SOURCES["shared.js"]


@pytest.mark.req("FR-169")
def test_the_agents_screen_lists_the_agents_of_the_workflow_and_the_fixtures_name_only_runs_that_exist():
    lists = SOURCES["screens/lists.js"]
    assert "picture.workflows[project]?.agents" in lists and "No agent yet" in lists and "function agent(" in SOURCES["inspector.js"]
    for case in ("normal", "warning"):
        data = MockAdapter().get("workflow", project="trusscalc", case=case)["data"]
        tasks = [task for requirement in data["requirements"] for task in requirement["tasks"]]
        runs = {run["run"] for task in tasks for run in task["runs"]}
        evidence = {event["record"] for task in tasks for run in task["runs"] for event in run["trace"] if event["kind"] == "evidence"}
        assert data["agents"] and all(set(agent["runs"]) <= runs and set(agent["evidence"]) <= evidence for agent in data["agents"]), case


# ------------------------------------------------------------ the frontend, read as text

def scripts() -> dict[str, str]:
    return {name: text for name, text in SOURCES.items() if name.endswith(".js")}


@pytest.mark.req("FR-167")
def test_data_access_state_and_drawing_are_separate_modules_of_the_frontend():
    for name, text in scripts().items():
        assert ("fetch(" in text or "EventSource" in text) == (name in ("data.js", "ask.js", "approve.js")), name    # one reads, one asks, one decides
        assert ("localStorage" in text or "sessionStorage" in text) == (name == "state.js"), name      # one module remembers
        if name.startswith("screens/") or name in ("shared.js", "inspector.js"):
            assert "location.hash =" not in text and '"/app.js"' not in text, name               # a screen draws, it does not steer
    assert '"/shared.js"' not in SOURCES["data.js"] + SOURCES["state.js"]                        # and neither of them draws
    for name, text in SOURCES.items():
        if name != "tokens.css":
            assert not re.search(r"#[0-9a-fA-F]{6}\b|#[0-9a-fA-F]{3}\b|rgba?\(", text), name     # every colour is a token


@pytest.mark.req("FR-167")
def test_the_shell_has_navigation_inspector_bottom_panel_and_palette_and_every_selection_has_an_address():
    page, state = SOURCES["index.html"], SOURCES["state.js"]
    for part in ('<nav id="nav"', '<aside id="inspector"', '<section id="bottom"', '<dialog id="palette"', '<select id="project"'):
        assert part in page, part
    titles = re.search(r"export const TITLES = \{(.*?)\};", state, flags=re.S)[1]
    assert re.findall(r'"([A-Z][A-Za-z ]+)"', titles) == ["Mission Control", "Projects", "Workflows", "Plans", "Decisions", "Evidence",
                                                         "Activity", "Agents", "Costs"]
    assert re.search(r"const KEYS = \{[^}]*tasks: \"task\"[^}]*runs: \"run\"[^}]*records: \"record\"", state)
    assert "hashchange" in SOURCES["app.js"] and 'event.key.toLowerCase() === "k"' in SOURCES["app.js"]


@pytest.mark.req("FR-167")
def test_the_last_visit_is_kept_in_the_browser_only_and_a_browser_without_storage_is_said_to_remember_nothing():
    state = SOURCES["state.js"]
    for function in ("stored", "keep"):
        body = state[state.index(f"function {function}("):].split("\n}\n")[0]
        assert "try {" in body and "catch" in body, function                  # storage that is switched off is no error
    assert "remembered" in state and "this browser keeps no time of the last visit" in SOURCES["screens/mission.js"]
    assert "estimated, not billed" in SOURCES["screens/mission.js"] and "The factory is idle" in SOURCES["screens/mission.js"]


@pytest.mark.req("FR-167")
def test_no_control_of_the_frontend_approves_signs_or_writes_and_a_command_is_only_ever_copied():
    for name, text in scripts().items():
        if name not in ("ask.js", "approve.js"):      # one can only ask (IR-027, proposed); one sends a confirmed click (FR-174, proposed)
            assert "method:" not in text and "POST" not in text, name
        assert "sendBeacon" not in text and "WebSocket" not in text, name
        for call in re.findall(r"clipboard\.\w+", text):
            assert call == "clipboard.writeText", (name, call)                 # text goes out to the clipboard, nothing comes in
    assert "<form" not in SOURCES["index.html"] and "<form" not in SOURCES["ask.js"] and '"form"' not in SOURCES["ask.js"]
    assert "<form" not in SOURCES["approve.js"] and '"form"' not in SOURCES["approve.js"]
    # the click (FR-174, proposed): the request names the run, the token comes from the page; a rejection carries its reason and nothing else
    assert SOURCES["approve.js"].count("fetch(") == 1 and SOURCES["approve.js"].count("body:") == 1
    assert "body: JSON.stringify({ reason })" in SOURCES["approve.js"]
    assert 'meta[name="factory-token"]' in SOURCES["approve.js"] and 'name="factory-token" content=""' in SOURCES["index.html"]
    assert "decisionControl ? decisionControl(item, picture) : command(item.command)" in SOURCES["shared.js"]
