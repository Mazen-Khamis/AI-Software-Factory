"""Tests of the plans the local server runs in the background (FR-191, SR-055; C.1b-2).

The service starts `factory plan run` as a process of the core and pauses it through the core when the server stops.
Here a stand-in process runs the same command line in a thread of the test, so that the core works on the temporary
project with the test adapter and the fake of GitHub; what the real process gets, its words and its environment, is
checked on `subprocess.Popen` itself, and one test starts the real process. Nothing calls GitHub or a model.
"""

import http.client
import io
import json
import signal
import subprocess
import sys
import threading
import time

import pytest
from jsonschema import Draft202012Validator

from factory.application import seams
from factory.center import plans_service
from factory.center.adapters import LiveAdapter, MockAdapter
from factory.center.plans_service import PlanRefused, PlanService
from factory.center.server import HOST, make_server
from factory.cli import app
from factory.cli.output import Output
from helpers.cli_project import REPO
from test_command_center_contract import CONTRACT
from test_plan_run import PLAN, project_with_plan

SCHEMA = json.loads((CONTRACT / "schemas" / "plan-live.schema.json").read_text(encoding="utf-8"))


class CoreInThread:
    """Stands in for the process of the core: the same words, answered by the command line in a thread of the test."""

    def __init__(self, words, answer, terminal):
        assert words[:3] == [sys.executable, "-m", "factory.cli"]
        self.words, self.terminated, self.returncode = words[3:], False, None
        self.thread = threading.Thread(target=self._run, args=(answer,), daemon=True)
        self.thread.start()

    def _run(self, answer):
        out = Output(json_mode=True, stdout=io.StringIO(), stderr=io.StringIO())
        code, made = app.answer([*self.words, "--repo", REPO], out)
        if answer:
            answer.write_text(json.dumps(made), encoding="utf-8")
        self.returncode = code

    def poll(self):
        return None if self.thread.is_alive() else self.returncode

    def wait(self, timeout=None):
        self.thread.join(timeout)
        if self.thread.is_alive():
            raise subprocess.TimeoutExpired(self.words, timeout)
        return self.returncode

    def terminate(self):
        self.terminated = True


def until(condition, seconds=60):
    deadline = time.monotonic() + seconds
    while not condition():
        assert time.monotonic() < deadline, "waited in vain"
        time.sleep(0.05)


def get(server, path):
    connection = http.client.HTTPConnection(HOST, server.server_address[1], timeout=30)
    connection.request("GET", path, headers={"Host": f"{HOST}:{server.server_address[1]}"})
    response = connection.getresponse()
    return response.status, json.loads(response.read())


def serving(adapter, plans=None):
    server = make_server(adapter, port=0, plans=plans)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


@pytest.mark.req("FR-191")
def test_a_plan_started_by_the_service_runs_to_its_end_with_no_client_connected(tmp_path, monkeypatch, capsys):
    made = project_with_plan(tmp_path, monkeypatch, capsys)
    service = PlanService(start_process=CoreInThread)
    started = service.start(made.project.repo, PLAN)
    assert started["process"]["running"] and started["state"] is None    # no record is read for the answer of the start
    until(lambda: not service.process(PLAN)["running"])                  # no page, no request: nothing waits for one
    live = service.process(PLAN)
    assert live["ended"] and live["error"] is None and live["stopped_by"] is None
    assert {order.data["task"] for order in made.records("workorder")} >= {"TASK-0001"}
    assert live["last_record"] == {"id": made.records()[-1].id, "kind": made.records()[-1].kind}
    server = serving(LiveAdapter(made.project.repo), service)            # the first client comes after the end
    try:
        status, answer = get(server, f"/v0/plans/{PLAN}/live")
    finally:
        server.shutdown()
        server.server_close()
    assert status == 200 and answer["resource"] == "plan-live" and answer["data"]["process"] == service.process(PLAN)
    assert answer["data"]["state"]["code"] == "waits_for_approval"           # a change waits: the plan is not finished (issue #148)
    assert list(Draft202012Validator(SCHEMA).iter_errors(answer["data"])) == []


@pytest.mark.req("FR-191")
def test_stopping_the_server_leaves_a_recorded_pause_from_which_plan_resume_and_plan_run_go_on(tmp_path, monkeypatch, capsys):
    made = project_with_plan(tmp_path, monkeypatch, capsys)
    looked, paused, look_again = threading.Event(), threading.Event(), seams.sleep

    def wait_between_looks(seconds):                       # the plan waits for its agent until the pause is written
        looked.set()
        paused.wait(30)
        look_again(seconds)

    def start_process(words, answer, terminal):
        process = CoreInThread(words, answer, terminal)
        if "pause" in words:
            assert terminal                                # the core asks for the person at the terminal of the server
            process.wait(30)
            paused.set()
        return process

    monkeypatch.setattr(seams, "sleep", wait_between_looks)
    service = PlanService(start_process=start_process)
    service.start(made.project.repo, PLAN)
    until(looked.is_set)
    running = service._plans[PLAN].process
    answers = service.stop(wait=30)
    assert [answer["outcome"] for answer in answers] == ["done"]
    assert not running.terminated and running.poll() is not None      # the plan saw the pause and ended by itself
    pause = made.records("plan-control")[-1]
    assert pause.data["action"] == "pause" and pause.data["reason"] == plans_service.PAUSE_REASON
    assert LiveAdapter(made.project.repo).plan(PLAN)[1]["state"]["code"] == "paused"
    live = service.process(PLAN)
    assert not live["running"] and pause.id in live["stopped_by"]
    (stop,) = made.records("stop")                                    # the end of the plan run, which saw the pause (ADR-0024)
    assert stop.data["code"] == "paused" and live["last_record"] == {"id": stop.id, "kind": "stop"}
    assert made.factory("plan", "resume", PLAN).code == 0
    went_on = made.factory("plan", "run", PLAN, "--json")
    assert went_on.code == 0 and went_on.json["data"]["stopped_by"] is None
    assert made.records("run") and all(run.data["outcome"] == "completed" for run in made.records("run"))


@pytest.mark.req("FR-191")
def test_a_plan_that_does_not_see_the_pause_in_time_is_ended_and_a_refused_pause_is_reported(tmp_path):
    class Process:
        def __init__(self, words, answer, terminal):
            self.words, self.terminated, self.answer = words, False, answer
            if "pause" in words:
                answer.write_text(json.dumps({"outcome": "environment", "data": {}, "next": None,
                                              "error": {"code": "no_terminal", "text": "plan pause is the word of a person at the terminal"}}))

        def poll(self):
            return 0 if "pause" in self.words or self.terminated else None

        def wait(self, timeout=None):
            return 0

        def terminate(self):
            self.terminated = True

    service = PlanService(start_process=Process, read_records=lambda project: [])
    service.start(tmp_path, PLAN)
    answers = service.stop(wait=0.2)
    assert answers[0]["error"]["code"] == "no_terminal" and service._plans[PLAN].process.terminated


@pytest.mark.req("FR-191")
def test_one_plan_runs_at_a_time_per_project(tmp_path):
    class Alive:
        def __init__(self, *arguments):
            pass

        def poll(self):
            return None

    service = PlanService(start_process=Alive, read_records=lambda project: [])
    service.start(tmp_path / "trusscalc", PLAN)
    with pytest.raises(PlanRefused):
        service.start(tmp_path / "trusscalc", "PLN-20261214T100000Z-2b3c4d")
    assert service.start(tmp_path / "beamcheck", "PLN-20261214T100000Z-2b3c4d")["process"]["running"]


@pytest.mark.req("SR-055", "FR-191")
def test_the_process_of_the_core_gets_no_path_of_the_human_key_fixed_words_and_no_shell(tmp_path, monkeypatch):
    started = []

    class Popen:
        def __init__(self, words, **options):
            started.append((words, options))
            if "pause" in words:
                options["stdout"].write(b'{"outcome": "done", "data": {}, "next": null, "error": null}')

        def poll(self):
            return None

        def wait(self, timeout=None):
            return 0

        def terminate(self):
            pass

    for name, value in (("FACTORY_HUMAN_KEY", "/keys/human"), ("FACTORY_ASSISTANT_API_KEY", "assistant-key"),
                        ("FACTORY_RECORDING_KEY", "/keys/recording"), ("FACTORY_REVIEWER_KEY", "reviewer-key")):
        monkeypatch.setenv(name, value)
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "state"))
    monkeypatch.setattr(plans_service.subprocess, "Popen", Popen)
    service = PlanService(read_records=lambda project: [])
    service.start(tmp_path, PLAN)
    service.stop(wait=0)
    (run, run_options), (pause, pause_options) = started
    assert run == [sys.executable, "-m", "factory.cli", "plan", "run", PLAN, "--poll", str(plans_service.POLL),
                   "--project", str(tmp_path), "--json", "--plain"]
    assert pause[3:6] == ["plan", "pause", PLAN] and pause[6:8] == ["--reason", plans_service.PAUSE_REASON]
    for options in (run_options, pause_options):
        assert "shell" not in options and options["env"]["FACTORY_RECORDING_KEY"] == "/keys/recording"
        assert options["env"]["FACTORY_REVIEWER_KEY"] == "reviewer-key"               # a credential of a role, as plan run uses it
        assert "FACTORY_HUMAN_KEY" not in options["env"] and "FACTORY_ASSISTANT_API_KEY" not in options["env"]
        assert "/keys/human" not in json.dumps(options["env"])
        assert options.get("creationflags") or options.get("start_new_session")       # Ctrl+C reaches the server only
    assert run_options["stdin"] is subprocess.DEVNULL and pause_options["stdin"] is None


@pytest.mark.req("FR-191")
def test_the_real_process_of_the_core_answers_into_the_state_folder_and_a_failed_plan_says_why(tmp_path, monkeypatch, capsys):
    made = project_with_plan(tmp_path, monkeypatch, capsys)
    monkeypatch.delenv("FACTORY_RECORDING_KEY", raising=False)
    service = PlanService()
    service.start(made.project.repo, "PLN-20261214T100000Z-2b3c4d")            # a plan the project does not have
    until(lambda: not service.process("PLN-20261214T100000Z-2b3c4d")["running"], 120)
    live = service.process("PLN-20261214T100000Z-2b3c4d")
    assert live["error"]["code"] and live["ended"]


@pytest.mark.req("FR-191")
def test_the_mock_answers_the_fixtures_and_a_server_without_the_service_says_so(tmp_path, monkeypatch, capsys):
    server = serving(MockAdapter())
    try:
        assert get(server, f"/v0/plans/{PLAN}/live")[1]["data"]["process"]["running"]
        assert get(server, f"/v0/plans/{PLAN}/live?case=paused")[1]["data"]["state"]["code"] == "paused"
    finally:
        server.shutdown()
        server.server_close()
    made = project_with_plan(tmp_path, monkeypatch, capsys)
    server = serving(LiveAdapter(made.project.repo))
    try:
        status, answer = get(server, f"/v0/plans/{PLAN}/live")
        assert (status, answer["error"]["code"]) == (503, "plans_not_served")
        status, answer = get(server, "/v0/plans/PLN-1/live")
        assert status == 404
    finally:
        server.shutdown()
        server.server_close()
    server = serving(LiveAdapter(made.project.repo), PlanService())
    try:
        status, answer = get(server, "/v0/plans/PLN-20261214T100000Z-2b3c4d/live")            # neither a plan of the project nor of the service
        assert (status, answer["error"]["code"]) == (404, "plan_unknown")
    finally:
        server.shutdown()
        server.server_close()


@pytest.mark.req("FR-191")
def test_the_end_of_serve_pauses_the_plans_and_says_what_the_core_answered(monkeypatch):
    from factory.center import server as server_module

    class Plans:
        def __init__(self):
            self.stopped = False

        def sessions(self):
            return []

        def all_running(self):
            return [PLAN]

        def stop(self):
            assert said[-1] == f"the plan {PLAN} pauses, so that it can be resumed"        # named before anything ended (issue #175)
            self.stopped = True
            return [{"outcome": "done", "error": None},
                    {"outcome": "environment", "error": {"code": "no_terminal", "text": "plan pause is the word of a person at the terminal"}}]

    def interrupted(self, *arguments, **options):                   # Ctrl+C, or SIGTERM turned into it
        raise KeyboardInterrupt

    monkeypatch.setattr(server_module.ThreadingHTTPServer, "serve_forever", interrupted)
    plans, said, before = Plans(), [], signal.getsignal(signal.SIGTERM)
    server_module.serve(MockAdapter(), server_module.bind(0), said.append, plans=plans)
    assert plans.stopped
    assert said[-2:] == ["plan: paused; factory plan resume and plan run go on from here",
                         "plan: plan pause is the word of a person at the terminal"]
    assert signal.getsignal(signal.SIGTERM) is before                # the handler of the process is put back
