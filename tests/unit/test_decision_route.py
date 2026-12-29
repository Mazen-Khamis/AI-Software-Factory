"""The click in the command center: `POST /v0/changes/{run}/{approve,reject}` while a session is open (RC-005, second step).

FR-174 and IR-028 came with RC-005, approved on 6 Dec 2026. The
server holds no key and decides nothing: it hands the identifier of the run,
and the reason of a rejection, to the core in a process of its own. Here that
process is stood in for by the same command in this process, where the fake of
GitHub is; one test runs the real process.
"""

from __future__ import annotations

import http.client
import io
import json
import re
import subprocess
import threading
from contextlib import contextmanager
from pathlib import Path

import pytest

from factory.center import adapters, assistant, resources
from factory.center.adapters import LiveAdapter, MockAdapter
from factory.center.routes import DECISIONS_PER_MINUTE, REASON_BODY, TOKEN_HEADER
from factory.center.server import DIST, HOST, make_server
from factory.cli import app
from factory.cli.output import SECRETS, Output
from helpers.cli_project import REPO, CliProject
from helpers.task_project import OTHER_TASK, TASK
from test_session import change_approvals, opened

TOKEN_IN_PAGE = re.compile(r'name="factory-token" content="([^"]+)"')


@pytest.fixture
def made(tmp_path, monkeypatch, capsys):
    return CliProject(tmp_path, monkeypatch, capsys)


def in_process(project, run, decision, reason=None):
    """Stands in for the process of the core: the same command, with the same words, in this process, where the fake of GitHub is.

    `--repo` names the repository, because the origin of a test project is a folder and no address on GitHub.
    """
    in_process.calls.append((run, decision, reason))
    words = [*adapters.DECISION_WORDS[decision], run, "--session", "--repo", REPO] + ([f"--reason={reason}"] if reason is not None else [])
    out = Output(json_mode=True, stdout=io.StringIO(), stderr=io.StringIO())
    return app.answer([*words, "--json", "--project", str(project)], out)[1]


in_process.calls = []


class Page:
    """The page of a running server: its token, and the requests it sends."""

    def __init__(self, server):
        self.server, self.port = server, server.server_address[1]
        status, text = self.request("GET", "/")
        assert status == 200
        self.token = TOKEN_IN_PAGE.search(text).group(1)

    def request(self, method, path, body=None, **headers):
        sent = {"Host": f"{HOST}:{self.port}", **{name.replace("_", "-"): value for name, value in headers.items()}}
        connection = http.client.HTTPConnection(HOST, self.port, timeout=120)
        connection.request(method, path, body=body, headers={name: value for name, value in sent.items() if value is not None})
        response = connection.getresponse()
        text = response.read().decode("utf-8")
        connection.close()
        if response.status != 501:                         # 501 is the standard library's answer, with no header of the server
            # no page of another site may frame the page that carries the token and the buttons
            assert response.getheader("X-Frame-Options") == "DENY" and "frame-ancestors 'none'" in response.getheader("Content-Security-Policy", "")
        return response.status, text

    def decide(self, run, decision, reason=None, body=None, **headers):
        """A confirmed click, as the page sends it: a rejection carries its reason as JSON, an approval no body."""
        own = {"Origin": f"http://{HOST}:{self.port}", TOKEN_HEADER: self.token}
        if reason is not None:
            body = json.dumps({"reason": reason}).encode("utf-8")
        status, text = self.request("POST", f"/v0/changes/{run}/{decision}", body=body, **{**own, **headers})
        return status, json.loads(text)

    def session(self):
        return json.loads(self.request("GET", "/v0/session")[1])["data"]


@contextmanager
def page_of(adapter):
    server = make_server(adapter, port=0)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield Page(server)
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=10)


def live(made):
    in_process.calls.clear()
    return page_of(LiveAdapter(made.project.repo, decide=in_process))


def nothing_of_a_key_in(text, made):
    assert SECRETS.search(text) is None
    assert str(made.project.human) not in text and "PRIVATE KEY" not in text and "session/key" not in text.replace("session_key", "")


# ------------------------------------------------------------- in a session

@pytest.mark.req("FR-174", "IR-028", "FR-173")
def test_a_confirmed_click_on_approve_in_a_session_writes_the_approval_with_the_session_key_and_shows_no_key(made):
    (run,) = opened(made)
    made.monkeypatch.delenv("FACTORY_HUMAN_KEY")                               # the server has no key, and asks for none
    with live(made) as page:
        before = page.session()
        assert before["open"] is True and before["approvals_left"] == 10 and before["policy"]["tasks"] == "all"
        status, answer = page.decide(run, "approve")
        assert status == 200 and answer["resource"] == "decision" and answer["outcome"] == "done", answer
        assert answer["data"]["run"] == run and answer["data"]["task"] == TASK and answer["data"]["written"] is True
        assert answer["data"]["evidence"].startswith("EV-") and answer["data"]["commit"] and "project" not in answer["data"]
        assert answer["next"]["command"].startswith(f"factory merge {run} --project ")
        nothing_of_a_key_in(json.dumps(answer), made)
        assert page.session()["approvals_left"] == 9                           # the answer of the resource moved with the records
    (approval,) = change_approvals(made)
    assert approval.signer.endswith("@role-session") and approval.data["session"] == before["session"]
    assert approval.id == answer["data"]["record"] and in_process.calls == [(run, "approve", None)]
    nothing_of_a_key_in(made.capsys.readouterr().out, made)


@pytest.mark.req("FR-174", "FR-034", "FR-173")
def test_a_confirmed_click_on_reject_in_a_session_writes_the_rejection_with_the_session_key_and_closes_the_pull_request(made):
    run, other = opened(made, TASK, OTHER_TASK, max_approvals=2)
    made.monkeypatch.delenv("FACTORY_HUMAN_KEY")
    with live(made) as page:
        status, answer = page.decide(run, "reject", reason="  Not this way: the forces are summed, not per member.  ")
        assert status == 200 and answer["resource"] == "decision" and answer["outcome"] == "done", answer
        assert answer["data"]["run"] == run and answer["data"]["record"].startswith("REJ-") and answer["data"]["written"] is True
        nothing_of_a_key_in(json.dumps(answer), made)
        assert page.session()["approvals_left"] == 1                           # a rejection counts toward the same limit
        status, answer = page.decide(other, "approve")
        assert status == 200 and page.session()["open"] is False               # the count ends the session (ADR-0022, e)
    (rejection,) = made.records("rejection")
    assert len(made.records("session-end")) == 1
    (grant,) = made.records("grant")
    assert rejection.signer == rejection.data["by"] == f"{grant.id}@role-session" and rejection.data["session"] == grant.id
    assert rejection.data["reason"] == "Not this way: the forces are summed, not per member."      # as typed, trimmed, nothing else
    assert [p["state"] for p in made.github.pulls] == ["closed", "open"]
    assert in_process.calls[0] == (run, "reject", "  Not this way: the forces are summed, not per member.  ")
    nothing_of_a_key_in(made.capsys.readouterr().out, made)


@pytest.mark.req("FR-174", "IR-028", "FR-034")
def test_a_rejection_is_refused_without_a_session_without_a_reason_with_a_bad_body_and_above_the_bound_of_the_reason(made):
    run = made.to_evidence()
    made.monkeypatch.delenv("FACTORY_HUMAN_KEY")
    with live(made) as page:
        status, answer = page.decide(run, "reject", reason="No.")
        assert status == 409 and answer["error"]["code"] == "no_session"
        assert answer["next"]["command"].startswith(f'factory reject {run} --reason "<why>" --project ')     # the terminal, with the passphrase
        for name, body in {"no body": None, "not JSON": b"why", "a list": b'["why"]', "another field": b'{"reason": "x", "note": "y"}',
                           "not a text": b'{"reason": 1}', "too large": json.dumps({"reason": "x" * REASON_BODY}).encode()}.items():
            status, answer = page.decide(run, "reject", body=body)
            assert status == 400 and answer["error"]["code"] in ("decision_without_reason", "decision_not_understood"), (name, answer)
        page.server.decisions.clear()                                           # a body of the right size counts against the rate
        for reason, code in (("", "reason_missing"), ("  ", "reason_missing"), ("x" * 501, "reason_too_long")):
            status, answer = page.decide(run, "reject", reason=reason)
            assert status == 400 and answer["outcome"] == "usage" and answer["error"]["code"] == code, answer
    assert len(in_process.calls) == 4 and made.records("rejection") == []     # the bad bodies reached no core


@pytest.mark.req("FR-173", "FR-174")
def test_the_core_refuses_a_rejection_beyond_the_count_and_after_valid_until(made):
    run, other = opened(made, TASK, OTHER_TASK, max_approvals=1)
    with live(made) as page:
        assert page.decide(run, "approve")[0] == 200
        status, answer = page.decide(other, "reject", reason="No.")             # the count ended the session (ADR-0022, e)
        assert status == 409 and answer["error"]["code"] == "no_session", answer
        assert made.factory("session", "open").code == 0
        made.clock.advance(4 * 60 + 1)
        status, answer = page.decide(other, "reject", reason="No.")
        assert status == 409 and "which has passed" in answer["error"]["text"], answer
    assert made.records("rejection") == [] and [p["state"] for p in made.github.pulls] == ["open", "open"]


@pytest.mark.req("FR-174", "IR-028")
def test_without_a_session_the_click_is_refused_and_the_human_key_is_not_asked_for(made):
    run = made.to_evidence()
    made.monkeypatch.delenv("FACTORY_HUMAN_KEY")
    with live(made) as page:
        assert page.session() == {"project": page.session()["project"], "open": False, "session": None, "valid_until": None,
                                  "approvals_left": None, "ended": [], "plans": [], "policy": None, **resources.NO_POLICY_BESIDE}
        status, answer = page.decide(run, "approve")
    assert status == 409 and answer["error"]["code"] == "no_session" and answer["next"]["command"].startswith("factory session open --project ")
    assert change_approvals(made) == []


@pytest.mark.req("FR-174", "FR-173")
def test_the_core_refuses_a_task_outside_the_policy_a_session_past_its_time_and_a_session_past_its_count(made):
    run, other = opened(made, TASK, OTHER_TASK, tasks=[OTHER_TASK], max_approvals=1)
    with live(made) as page:
        status, answer = page.decide(run, "approve")                           # TASK is not in the policy
        assert status == 409 and answer["error"]["code"] == "change_refused" and "does not allow" in answer["error"]["text"]
        status, answer = page.decide(other, "approve")                         # the one approval the policy allows
        assert status == 200 and answer["data"]["written"] is True, answer
        status, answer = page.decide(run, "approve")                           # the count ended the session (ADR-0022, e)
        assert status == 409 and answer["error"]["code"] == "no_session", answer
        assert made.factory("session", "open").code == 0
        made.clock.advance(4 * 60 + 1)
        status, answer = page.decide(run, "approve")                           # a new session past its time
        assert status == 409 and "which has passed" in answer["error"]["text"], answer
        session = page.session()
        assert (session["open"], session["approvals_left"], len(session["ended"])) == (False, 1, 1)
    assert len(change_approvals(made)) == 1


@pytest.mark.req("FR-174", "FR-033")
def test_the_core_refuses_a_change_without_passed_evidence(tmp_path, monkeypatch, capsys):
    made = CliProject(tmp_path, monkeypatch, capsys, verification="failed")
    (run,) = opened(made)
    with live(made) as page:
        status, answer = page.decide(run, "approve")
    assert status == 409 and answer["error"]["code"] == "change_refused", answer
    assert change_approvals(made) == []


# ---------------------------------------------------------------- the route

@pytest.mark.req("IR-028")
def test_a_decision_from_anywhere_but_the_page_of_this_start_reaches_no_core(made):
    (run,) = opened(made)
    refused = {"foreign origin": {"Origin": "https://example.org"}, "no origin": {"Origin": None},
               "another port": {"Origin": f"http://{HOST}:1"}, "foreign host": {"Host": "example.org"}, "null origin": {"Origin": "null"},
               "no token": {TOKEN_HEADER: None}, "wrong token": {TOKEN_HEADER: "x" * 43}, "token of another start": {}}
    with live(made) as page:
        other = make_server(MockAdapter(), port=0)
        refused["token of another start"] = {TOKEN_HEADER: other.token}
        other.server_close()
        for name, headers in refused.items():
            status, answer = page.decide(run, "approve", **headers)
            assert status == 403 and answer["error"]["code"] == "decision_not_from_this_page", name
            status, answer = page.decide(run, "reject", reason="No.", **headers)
            assert status == 403 and answer["error"]["code"] == "decision_not_from_this_page", name
        status, answer = page.decide(run, "approve", **{"Content-Type": "application/json"}, body=None)
        assert status == 200
    assert in_process.calls == [(run, "approve", None)] and len(change_approvals(made)) == 1 and made.records("rejection") == []


@pytest.mark.req("IR-028")
def test_a_decision_with_a_body_is_refused_and_the_rate_is_limited(made):
    run = made.to_evidence()
    with live(made) as page:
        status, text = page.request("POST", f"/v0/changes/{run}/approve", body=b'{"note": "x"}',
                                    Origin=f"http://{HOST}:{page.port}", **{TOKEN_HEADER: page.token})
        assert status == 400 and json.loads(text)["error"]["code"] == "decision_with_body"
        statuses = [page.decide(run, "approve")[0] for _ in range(DECISIONS_PER_MINUTE + 1)]
        assert statuses == [409] * DECISIONS_PER_MINUTE + [429]
        assert page.decide(run, "approve")[1]["error"]["code"] == "decision_rate_reached"
        assert page.request("GET", f"/v0/changes/{run}/approve")[0] == 404
        assert page.request("PUT", f"/v0/changes/{run}/approve", Origin=f"http://{HOST}:{page.port}")[0] == 501
    assert len(in_process.calls) == DECISIONS_PER_MINUTE


@pytest.mark.req("FR-174")
def test_the_assistant_has_no_tool_that_decides_and_the_mock_answers_fixtures():
    names = [tool["name"] for tool in assistant.TOOLS]
    assert not {"approve", "reject", "decide", "merge"} & {word for name in names for word in name.split("_")}
    text = Path(assistant.__file__).read_text(encoding="utf-8")
    assert "/v0/changes" not in text and ".decide(" not in text and "--session" not in text
    with page_of(MockAdapter()) as page:
        status, answer = page.decide("RUN-20261202T140733Z-a81c27", "approve")
        assert status == 200 and answer["data"]["written"] is True and answer["derived"]["source"] == "mock"
        status, answer = page.decide("RUN-20261202T140733Z-a81c27", "reject", reason="No.")
        assert status == 200 and answer["data"]["record"].startswith("REJ-") and answer["data"]["written"] is True


@pytest.mark.req("IR-028")
def test_the_token_is_new_at_each_start_and_the_page_carries_it_only_when_served(made):
    with page_of(MockAdapter()) as first, page_of(MockAdapter()) as second:
        assert first.token != second.token and len(first.token) >= 40
        assert 'name="factory-token" content=""' in (DIST / "index.html").read_text(encoding="utf-8")


# -------------------------------------------------- the process of the core

@pytest.mark.req("IR-028")
def test_the_process_of_the_core_gets_the_run_and_the_folder_without_the_paths_of_the_keys_and_without_a_terminal(made, monkeypatch):
    run = made.to_evidence()
    started = []

    def spy(words, **options):
        started.append((words, options))
        return subprocess.CompletedProcess(words, 1, stdout='{"outcome": "refused", "data": {}, "next": null, "error": {"code": "no_session"}}\n')

    monkeypatch.setattr(adapters.stopping.CLICKS, "run", spy)
    answer = adapters.run_decision(made.project.repo, run, "approve")
    assert answer["error"]["code"] == "no_session"
    ((words, options),) = started
    assert words[1:3] == ["-m", "factory.cli"] and words[3:] == ["approve", "change", run, "--session", "--json", "--plain",
                                                                 "--project", str(made.project.repo)]
    assert options["stdin"] is subprocess.DEVNULL and options["timeout"] == adapters.CORE_TIMEOUT
    assert not set(adapters.KEY_VARIABLES) & set(options["env"]) and "FACTORY_HUMAN_KEY" in adapters.KEY_VARIABLES
    assert adapters.run_decision(made.project.repo, run, "reject", "-Not this way.")["error"]["code"] == "no_session"
    assert started[1][0][3:5] == ["reject", run] and started[1][0][-1] == "--reason=-Not this way."     # one argument, as typed


@pytest.mark.req("IR-028")
def test_a_core_that_does_not_answer_is_an_environment_error_with_its_exit_code_and_no_text_of_it(made, monkeypatch):
    run = made.to_evidence()
    monkeypatch.setattr(adapters.stopping.CLICKS, "run",
                        lambda words, **options: subprocess.CompletedProcess(words, 3, stdout="Traceback: secret things\n"))
    answer = LiveAdapter(made.project.repo).decide(run, "approve")
    assert answer["outcome"] == "environment" and answer["error"]["code"] == "core_not_answered"
    assert "exit code 3" in answer["error"]["text"] and "secret" not in json.dumps(answer) and answer["data"] == {}

    def late(words, **options):
        raise subprocess.TimeoutExpired(words, options["timeout"])

    monkeypatch.setattr(adapters.stopping.CLICKS, "run", late)
    answer = LiveAdapter(made.project.repo).decide(run, "approve")
    assert answer["outcome"] == "environment" and "did not answer within 180 seconds" in answer["error"]["text"]


@pytest.mark.req("IR-028")
def test_the_real_process_of_the_core_answers_in_the_form_of_the_command_line_and_approves_nothing_without_a_session(made):
    run = made.to_evidence()
    made.monkeypatch.delenv("FACTORY_HUMAN_KEY")
    answer = adapters.run_decision(made.project.repo, run, "approve")
    assert answer["schema"] == "factory/cli/1" and answer["outcome"] not in ("done", "nothing_to_do"), answer
    assert answer["error"]["code"] in ("no_session", "checkout_not_released") and change_approvals(made) == []
