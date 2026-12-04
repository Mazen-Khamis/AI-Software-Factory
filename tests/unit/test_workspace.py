"""Tests of the workspace of the command center (proposed with RC-007).

What the core adds for it is tested on records; the frontend is checked as
text, for what it must never do. No test opens a browser.
"""

import re
from dataclasses import dataclass
from pathlib import Path

import pytest

from factory import use
from factory.cli import activity
from helpers.cli_project import CliProject
from helpers.task_project import TASK

ROOT = Path(__file__).resolve().parents[2]
STATIC = ROOT / "src" / "factory" / "center" / "static"
SOURCES = {path.relative_to(STATIC).as_posix(): path.read_text(encoding="utf-8") for path in STATIC.rglob("*.*")}
PREFIX = {"approval": "APR", "blocker": "BLK", "decision": "DEC", "rejection": "REJ", "run": "RUN"}


@dataclass
class Record:
    kind: str
    id: str
    data: dict


def record(kind: str, minute: int, **data) -> Record:
    return Record(kind, f"{PREFIX[kind]}-20261204T10{minute:02d}00Z-{minute:06x}", {"created": f"2026-12-04T10:{minute:02d}:00Z", **data})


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
    def run(minute: int, usage) -> Record:
        return record("run", minute, provenance={"credential": "CRED-1", "model_requested": "m1", "model_reported": "m1", "usage": usage})

    tokens = {"input": 1, "output": 2, "cache_creation": 3, "cache_read": 4}
    records = [run(1, "not reported"), run(2, {"models": {"m1": tokens, "m2": tokens}, "estimated_cost_usd": 0.5}),
               run(3, {"tokens": tokens, "cost_usd": 0.25}), run(4, {"tokens": tokens})]
    sums = use.totals(records)
    assert (sums["runs"], sums["runs_without_estimate"], sums["estimated_cost_usd"]) == (4, 2, 0.75)
    assert sum(row["runs"] for row in sums["rows"]) > 4                 # the rows count a run under each of its models
    assert sums["rows"] == use.as_data(use.use_by_access(records)) and use.estimate_of("not reported") is None


# ------------------------------------------------------------ the frontend, read as text

def scripts() -> dict[str, str]:
    return {name: text for name, text in SOURCES.items() if name.endswith(".js")}


@pytest.mark.req("FR-167")
def test_data_access_state_and_drawing_are_separate_modules_of_the_frontend():
    for name, text in scripts().items():
        assert ("fetch(" in text or "EventSource" in text) == (name == "data.js"), name          # one module talks to the server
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
    assert re.findall(r'"([A-Z][A-Za-z ]+)"', titles) == ["Mission Control", "Projects", "Workflows", "Decisions", "Evidence",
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
        assert "method:" not in text and "POST" not in text and "sendBeacon" not in text and "WebSocket" not in text, name
        for call in re.findall(r"clipboard\.\w+", text):
            assert call == "clipboard.writeText", (name, call)                 # text goes out to the clipboard, nothing comes in
    assert "<form" not in SOURCES["index.html"] and "disabled" in SOURCES["inspector.js"]          # the tab "Ask" is not built yet
