"""Tests of the jobs of the long operations of IR-035 (C.1d): `202 Accepted` as soon as the core is started, the resource
`job` until the answer is there, one job at a time per run or task, the process without a key, the jobs ending with the
server, and a browser that leaves being no line in the log. The process of the core is stood in for at `stopping.CLICKS.run`,
as in test_action_routes.py; one test starts the real `factory serve --mock`. Nothing calls GitHub or a model.
"""

from __future__ import annotations

import http.client
import json
import os
import socket
import struct
import subprocess
import sys
import threading
import time

import pytest
from jsonschema import Draft202012Validator

from factory.center import adapters, jobs
from factory.center.adapters import MockAdapter
from factory.center.server import HOST, make_server
from test_action_routes import DONE, EXAMPLES, Core, OneProject, finished, page_of, post
from test_command_center_contract import CONTRACT, SCHEMAS

JOB_SCHEMA, ENVELOPE = Draft202012Validator(SCHEMAS["job"]), Draft202012Validator(SCHEMAS["envelope"])
UNKNOWN = "JOB-20261224T080000Z-000000"


def conforms(envelope: dict) -> None:
    assert list(ENVELOPE.iter_errors(envelope)) == [] and envelope["resource"] == "job", envelope
    if envelope["outcome"] == "done":
        assert list(JOB_SCHEMA.iter_errors(envelope["data"])) == [], envelope["data"]


class SlowCore(Core):
    """The process of the core, held at its start until the test lets it answer."""

    def __init__(self, monkeypatch, answer=DONE):
        super().__init__(monkeypatch, answer)
        self.started, self.gate = threading.Event(), threading.Event()

    def __call__(self, words, **options):
        self.started.set()
        assert self.gate.wait(10), "the test did not let the core answer"
        return super().__call__(words, **options)


def job_of(page, accepted):
    status, text = page.request("GET", accepted["resource"])
    assert status == 200
    return json.loads(text)


# ------------------------------------------------------------------ the lifecycle

@pytest.mark.req("IR-035", "FR-191")
def test_a_long_operation_answers_202_once_the_core_is_started_and_its_job_ends_with_the_answer_of_the_core(tmp_path, monkeypatch):
    core = SlowCore(monkeypatch)
    path, body, _ = EXAMPLES["startRun"]
    with page_of(OneProject(tmp_path)) as page:
        status, accepted = post(page, path, body)
        assert status == 202 and set(accepted) == {"job", "resource"} and jobs.JOB.fullmatch(accepted["job"])
        assert accepted["resource"] == f"/v0/jobs/{accepted['job']}"
        assert core.started.wait(10)
        running = job_of(page, accepted)
        conforms(running)
        assert running["data"] == {"job": accepted["job"], "operation": "startRun", "state": "running", "started": running["data"]["started"],
                                   "ended": None, "answer": None}
        assert running["next"]["action"].startswith(f"ask /v0/jobs/{accepted['job']}") and running["derived"]["source"] == "live"
        core.gate.set()
        done = finished(page, accepted)
    conforms(done)
    assert done["data"]["state"] == "done" and done["data"]["ended"] >= done["data"]["started"] and done["next"] is None
    answer = done["data"]["answer"]
    assert answer["resource"] == "action" and answer["outcome"] == "done" and answer["data"] == DONE["data"]
    assert len(core.calls) == 1 and core.calls[0][0][3:5] == ["run", "TASK-0003"]


@pytest.mark.req("IR-035")
def test_a_job_fails_only_when_the_core_could_not_run_a_refusal_of_the_core_is_a_done_job(tmp_path, monkeypatch):
    refused = {**DONE, "outcome": "refused", "data": {}, "next": {"command": "factory inbox"},
               "error": {"code": "not_approved", "text": "the task waits for an approval of its states"}}
    core = Core(monkeypatch, refused)
    path, body, _ = EXAMPLES["verifyRun"]
    with page_of(OneProject(tmp_path)) as page:
        done = finished(page, post(page, path, body)[1])
        assert done["data"]["state"] == "done" and done["data"]["answer"]["error"] == refused["error"]      # refused, yet done
        monkeypatch.setattr(adapters.stopping.CLICKS, "run", lambda words, **options: subprocess.CompletedProcess(words, 2, stdout=""))
        no_answer = finished(page, post(page, path, body)[1])
        assert no_answer["data"]["state"] == "failed" and no_answer["data"]["answer"]["error"]["code"] == "core_not_answered"

        def not_started(words, **options):
            raise FileNotFoundError(2, "No such file or directory", words[0])

        monkeypatch.setattr(adapters.stopping.CLICKS, "run", not_started)
        not_run = finished(page, post(page, path, body)[1])
    for envelope in (done, no_answer, not_run):
        conforms(envelope)
    assert not_run["data"]["state"] == "failed" and not_run["data"]["answer"]["error"]["code"] == "job_not_run"
    assert "No such file" in not_run["data"]["answer"]["error"]["text"] and not_run["data"]["answer"]["outcome"] == "environment"
    assert len(core.calls) == 1


@pytest.mark.req("IR-035")
def test_an_unknown_job_is_404_and_the_mock_answers_a_job_at_once_with_the_fixture_of_the_operation(tmp_path, monkeypatch):
    Core(monkeypatch)
    with page_of(OneProject(tmp_path)) as page:
        status, text = page.request("GET", f"/v0/jobs/{UNKNOWN}")
        unknown = json.loads(text)
        conforms(unknown)
        assert status == 404 and unknown["outcome"] == "usage" and unknown["error"]["code"] == "job_unknown" and UNKNOWN in unknown["error"]["text"]
        assert page.request("GET", "/v0/jobs/JOB-1")[0] == 404 and page.request("POST", f"/v0/jobs/{UNKNOWN}")[0] == 405
    fixtures = {case: json.loads((CONTRACT / "fixtures" / f"job.{case}.json").read_text(encoding="utf-8"))
                for case in ("normal", "running", "failed", "refused", "error")}
    assert fixtures["running"]["data"]["answer"] is None and fixtures["failed"]["data"]["state"] == "failed"
    assert fixtures["refused"]["data"]["state"] == "done" and fixtures["refused"]["data"]["answer"]["outcome"] == "refused"
    with page_of(MockAdapter()) as page:
        for case, fixture in fixtures.items():
            status, text = page.request("GET", f"/v0/jobs/{UNKNOWN}?case={case}")
            assert (status, json.loads(text)) == (404 if case == "error" else 200, fixture), case
        status, accepted = post(page, EXAMPLES["startRun"][0])
        assert status == 202
        done = finished(page, accepted)
        assert done["derived"]["source"] == "mock" and done["data"]["state"] == "done"
        assert done["data"]["answer"] == json.loads((CONTRACT / "fixtures" / "action.normal.startRun.json").read_text(encoding="utf-8"))
        assert json.loads(page.request("GET", f"/v0/jobs/{UNKNOWN}")[1])["error"]["code"] == "job_unknown"


# ------------------------------------------------------- one job per run or task

@pytest.mark.req("IR-035")
def test_one_job_at_a_time_per_run_or_task_and_the_second_request_names_the_job_that_runs(tmp_path, monkeypatch):
    core = SlowCore(monkeypatch)
    start, verify, merge = EXAMPLES["startRun"][0], EXAMPLES["verifyRun"][0], EXAMPLES["mergeChange"][0]
    with page_of(OneProject(tmp_path)) as page:
        status, first = post(page, start)
        assert status == 202
        status, again = post(page, start)                                 # the same task: refused, naming the job
        assert status == 409 and again["resource"] == "action" and again["error"]["code"] == "job_running"
        assert first["job"] in again["error"]["text"] and again["next"] == {"action": f"ask /v0/jobs/{first['job']}"}
        status, other = post(page, verify)                                # another subject, the run: its own job
        assert status == 202 and other["job"] != first["job"]
        status, same_run = post(page, merge)                              # the same run: refused, naming the run's job
        assert status == 409 and other["job"] in same_run["error"]["text"]
        status, _ = post(page, f"/v0/projects/trusscalc/tasks/TASK-0004/runs")   # another task: its own job
        assert status == 202
        page.server.actions.clear()                                       # the rate is as today; here the one-job rule is under test
        core.gate.set()
        finished(page, first)
        finished(page, other)
        status, third = post(page, start)                                 # the job has ended: the task is free again
        assert status == 202 and third["job"] != first["job"]
        finished(page, third)
    assert len(core.calls) == 4


@pytest.mark.req("IR-035", "SR-055", "FR-192")
def test_the_process_of_a_job_gets_no_key_and_no_human_key(tmp_path, monkeypatch):
    for name in adapters.KEY_VARIABLES:
        monkeypatch.setenv(name, str(tmp_path / "throwaway" / name))
    core = Core(monkeypatch)
    path, body, _ = EXAMPLES["submitIntent"]
    with page_of(OneProject(tmp_path)) as page:
        done = finished(page, post(page, path, body)[1])
    ((line, options, files),) = core.calls
    assert not set(adapters.KEY_VARIABLES) & set(options["env"]) and options["env"]["FACTORY_NO_HUMAN_KEY"] == "1"
    assert options["stdin"] is subprocess.DEVNULL and line[3:5] == ["intent", "TASK-0003"]
    assert str(tmp_path / "throwaway") not in json.dumps(done) and len(files) == 1


# ------------------------------------------------------------ the end of the server

@pytest.mark.req("IR-035", "FR-191")
def test_the_server_stops_without_waiting_for_a_running_job_which_is_then_lost_to_the_page(tmp_path, monkeypatch):
    core = SlowCore(monkeypatch)
    server = make_server(OneProject(tmp_path), port=0)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    from test_decision_route import Page
    page = Page(server)
    status, accepted = post(page, EXAMPLES["startRun"][0])
    assert status == 202 and core.started.wait(10)
    before = time.monotonic()
    server.shutdown()                                                    # the server alone; what Ctrl+C does with the job is in test_stopping.py
    server.server_close()
    thread.join(timeout=10)
    assert time.monotonic() - before < 5 and not thread.is_alive()
    (job,) = server.jobs.running()
    assert job.job == accepted["job"] and job.thread.is_alive()
    with pytest.raises(OSError):
        http.client.HTTPConnection(HOST, page.port, timeout=2).request("GET", accepted["resource"])
    core.gate.set()                                                      # the core ends; its answer reaches no page any more
    job.thread.join(timeout=10)
    assert job.state == "done" and server.jobs.running() == [] and len(core.calls) == 1


# --------------------------------------------------- a browser that leaves

@pytest.mark.req("IR-025")
def test_issue_177_a_client_that_closes_its_connection_leaves_no_trace_and_every_other_error_does(capsys):
    """Issue #177 (V7): Windows raises ConnectionAbortedError whenever the browser closes the event stream."""
    server = make_server(MockAdapter(), port=0, events_interval=0.05)
    try:
        for closed in (ConnectionAbortedError(10053, "An established connection was aborted"), BrokenPipeError(32, "Broken pipe"),
                       ConnectionResetError(104, "Connection reset by peer")):
            assert logged(server, closed, capsys) == ""
        for other in (RuntimeError("something else"), FileNotFoundError(2, "No such file or directory", "git"), TimeoutError()):
            assert type(other).__name__ in logged(server, other, capsys)
    finally:
        server.server_close()


def logged(server, error, capsys):
    """What the terminal shows of an error of a request."""
    try:
        raise error
    except Exception:
        server.handle_error(None, ("127.0.0.1", 54321))
    return capsys.readouterr().err


@pytest.fixture
def streaming():
    """A server and one client that reads its event stream."""
    server = make_server(MockAdapter(), port=0, events_interval=0.05)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    port = server.server_address[1]
    with socket.create_connection((HOST, port), timeout=5) as client:
        client.sendall(f"GET /v0/events HTTP/1.1\r\nHost: {HOST}:{port}\r\n\r\n".encode("ascii"))
        assert b"text/event-stream" in client.recv(4096)
        yield server, client
    server.shutdown()
    server.server_close()


def ended(server):
    deadline = time.monotonic() + 10
    while server.listeners:
        assert time.monotonic() < deadline, "the stream goes on"
        time.sleep(0.02)
    time.sleep(0.2)                                                     # the thread of the request logs after the stream


@pytest.mark.req("IR-025", "IR-026")
def test_issue_177_a_closed_event_stream_is_not_logged(streaming, capsys):
    """Issue #177 (V7): a real connection, closed with a reset while the server writes."""
    server, client = streaming
    client.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER, struct.pack("hh" if sys.platform == "win32" else "ii", 1, 0))
    client.close()
    ended(server)
    err = capsys.readouterr().err
    assert "Connection" not in err and "closed" not in err and "Traceback" not in err, err


@pytest.mark.req("IR-025", "IR-026")
def test_issue_177_another_error_of_the_event_stream_keeps_its_traceback(streaming, capsys, monkeypatch):
    """Issue #177 (V7): before, every OSError of the stream was taken for a client that left, also Git that cannot be started."""
    server, _ = streaming
    monkeypatch.setattr(server.adapter, "state", lambda: (_ for _ in ()).throw(FileNotFoundError(2, "No such file or directory", "git")))
    ended(server)
    err = capsys.readouterr().err
    assert "Traceback" in err and "FileNotFoundError" in err, err


# ----------------------------------------------------------- the real command

@pytest.mark.req("IR-025", "FR-164", "FR-167")
def test_factory_serve_mock_answers_the_page_and_the_portfolio_and_redirects_the_old_address(tmp_path):
    with socket.socket() as taken:
        taken.bind((HOST, 0))
        port = taken.getsockname()[1]
    home = tmp_path / "home"
    home.mkdir()
    env = {**{name: value for name, value in os.environ.items() if not name.startswith("FACTORY_")},
           "HOME": str(home), "USERPROFILE": str(home), "XDG_STATE_HOME": str(home / "state")}   # no configuration of a person
    served = subprocess.Popen([sys.executable, "-m", "factory.cli", "serve", "--mock", "--port", str(port)], cwd=tmp_path, env=env,
                              stdout=subprocess.PIPE, stderr=subprocess.STDOUT)

    def get(path):
        connection = http.client.HTTPConnection(HOST, port, timeout=10)
        connection.request("GET", path, headers={"Host": f"{HOST}:{port}"})
        response = connection.getresponse()
        body = response.read()
        connection.close()
        return response.status, response.getheader("Location"), body

    try:
        for _ in range(300):
            try:
                status, _, body = get("/")
                break
            except OSError:
                assert served.poll() is None, served.stdout.read().decode("utf-8", "replace")
                time.sleep(0.1)
        else:
            pytest.fail("factory serve --mock did not answer")
        assert status == 200 and b'<div id="root">' in body and b'name="factory-token" content=""' not in body
        status, _, body = get("/v0/portfolio")
        assert status == 200 and json.loads(body)["derived"]["source"] == "mock"
        assert get("/next/")[:2] == (302, "/") and get("/next")[:2] == (302, "/")
    finally:
        served.terminate()
        served.wait(timeout=10)
