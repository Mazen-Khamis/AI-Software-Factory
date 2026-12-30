"""The operations of IR-035 in `factory serve`: each in the pattern of IR-028 (RC-018, RC-019; ADR-0018, ADR-0022).

The process of the core is stood in for at `stopping.CLICKS.run`: the test sees the words and the environment it would get and
gives the answer of the command line. The words of the session (`approve task --session`, `decide --session`, `plan
pause --session`, ...) come with the core of another package; the routes build them as the shared contract names them.
One test starts the real process of the core with a word main's command line knows. Nothing calls GitHub or a model.
"""

from __future__ import annotations

import json
import subprocess
import sys
import threading
import time
from contextlib import contextmanager
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator

from factory.center import adapters, assistant, jobs, plans_service, resources, routes
from factory.center.adapters import LiveAdapter, MockAdapter
from factory.center.plans_service import PlanRefused
from factory.center.routes import ACTION_BODY, ACTIONS, ACTIONS_PER_MINUTE, TOKEN_HEADER
from factory.center.server import HOST, make_server
from helpers.cli_project import CliProject
from test_command_center_contract import CONTRACT, OPENAPI
from test_decision_route import Page
from test_read_only_boundary import state_of
from test_session import key_files, opened

TASK, RUN, PLAN, BLOCKER = "TASK-0003", "RUN-20261202T140733Z-a81c27", "PLN-20261213T100000Z-1a2b3c", "BLK-20261220T091500Z-4d2e1f"
INTENT = 'The forces are summed per node; "--json" and $(rm) are only words here.\nSecond line.'
HEAD = "7a9e1d2c4b6a79881726354a5b6c7d8e9f0a1b2c"
FILE, PREPARED = "<the temporary file>", "PRA-20261230T092100Z-0000c1"
# Per operation: its path, its body, and the words of the core after `python -m factory.cli` (the shared contract of C.1c).
EXAMPLES = {
    "submitIntent": (f"/v0/projects/trusscalc/intents/{TASK}", {"text": INTENT}, ["intent", TASK, "--file", FILE]),
    "answerQuestions": (f"/v0/projects/trusscalc/intents/{TASK}/answers", {"text": INTENT}, ["intent", TASK, "--answers", FILE]),
    "continueDraft": (f"/v0/projects/trusscalc/intents/{TASK}/continue", None, ["intent", TASK]),
    "rejectDraft": (f"/v0/projects/trusscalc/intents/{TASK}/reject", {"reason": "-Not this way."},
                    ["intent", TASK, "--reject", "--reason=-Not this way."]),
    "startRun": (f"/v0/projects/trusscalc/tasks/{TASK}/runs", None, ["run", TASK, "--no-wait"]),
    "mergeChange": (f"/v0/changes/{RUN}/merge", None, ["merge", RUN]),
    "resumeRun": (f"/v0/runs/{RUN}/resume", None, ["resume", RUN]),
    "verifyRun": (f"/v0/runs/{RUN}/verify", None, ["verify", RUN]),
    "approveStates": (f"/v0/projects/trusscalc/tasks/{TASK}/heads/{HEAD}/approve", None, ["approve", "task", TASK, "--shown", HEAD, "--session"]),
    "approveDraft": (f"/v0/projects/trusscalc/drafts/{TASK}/heads/{HEAD}/approve", None,
                     ["approve", "task", TASK, "--from", f"draft/{TASK}", "--draft-head", HEAD, "--session"]),
    "approvePlanDraft": (f"/v0/projects/trusscalc/drafts/{TASK}/heads/{HEAD}/plans/{PLAN}/approve", None,
                         ["approve", "plan", PLAN, "--from", f"draft/{TASK}", "--draft-head", HEAD, "--session"]),
    "approvePlan": (f"/v0/projects/trusscalc/plans/{PLAN}/heads/{HEAD}/approve", None, ["approve", "plan", PLAN, "--shown", HEAD, "--session"]),
    "decideBlocker": (f"/v0/projects/trusscalc/blockers/{BLOCKER}/retry", {"note": "the agent may try once more"},
                      ["decide", BLOCKER, "retry", "--note=the agent may try once more", "--session"]),
    "startPlan": (f"/v0/projects/trusscalc/plans/{PLAN}/start", None, None),             # the service of plans, no core of its own
    "pausePlan": (f"/v0/projects/trusscalc/plans/{PLAN}/pause", {"reason": "lunch"},
                  ["plan", "pause", PLAN, "--reason=lunch", "--session"]),
    "resumePlan": (f"/v0/projects/trusscalc/plans/{PLAN}/resume", None, ["plan", "resume", PLAN, "--session"]),
    "closeSession": ("/v0/projects/trusscalc/session/close", None, ["session", "close", "--session"]),
    "project-create": ("/v0/new-projects/plates/open", {"description": "-Checks plates."},
                       ["project", "create", "plates", "--confidentiality", "open", "--description=-Checks plates.", "--session"]),
    "askGeneralManager": ("/v0/manager/questions", {"question": INTENT}, ["gm", "ask", "--file", FILE]),
    "askOperationsManager": ("/v0/projects/trusscalc/manager/questions", {"question": INTENT}, ["ops", "ask", "--file", FILE]),
    "newGeneralConversation": ("/v0/manager/conversations", None, ["gm", "new"]),
    "newOperationsConversation": ("/v0/projects/trusscalc/manager/conversations", None, ["ops", "new"]),
    "dismissGeneralAction": (f"/v0/manager/prepared/{PREPARED}/dismiss", None, ["gm", "dismiss", PREPARED]),
    "dismissOperationsAction": (f"/v0/projects/trusscalc/manager/prepared/{PREPARED}/dismiss", None, ["ops", "dismiss", PREPARED]),
}
OPERATIONS = [action.operation for action in ACTIONS]
LONG = list(jobs.LONG)                                                 # answered with a job (C.1d); the others at once
OWNER = [action.operation for action in ACTIONS if action.owner]          # the pause of a plan is none of them (ADR-0025, open point 2)
OF_THE_WORKSPACE = [operation for operation in OPERATIONS if EXAMPLES[operation][0].startswith(("/v0/manager/", "/v0/new-projects/"))]     # they name no project
OF_A_MANAGER = [action.operation for action in ACTIONS if action.manager]
BY_CORE = [operation for operation in OPERATIONS if EXAMPLES[operation][2] is not None]
WITH_BODY = [action.operation for action in ACTIONS if action.fields]
WITHOUT_BODY = [action.operation for action in ACTIONS if not action.fields]
DONE = {"schema": "factory/cli/1", "command": "x", "outcome": "done", "data": {"project": {"folder": "x", "source": "--project"}},
        "next": None, "error": None}


class Core:
    """Stands in for the process of the core at `stopping.CLICKS.run`: the words, the options and the text files it was started with."""

    def __init__(self, monkeypatch, answer=DONE):
        self.calls, self.answer = [], answer
        monkeypatch.setattr(adapters.stopping.CLICKS, "run", self)

    def __call__(self, words, **options):
        files = {word: Path(word).read_text(encoding="utf-8") for word in words if word.endswith("text.md")}
        self.calls.append((words, options, files))
        return subprocess.CompletedProcess(words, 0, stdout=json.dumps(self.answer))


class OneProject:
    """Stands in for the live adapter of the one project `trusscalc`: its folder, whether its session is open, nothing else."""

    source = "live"

    def __init__(self, folder: Path, session_open: bool = True) -> None:
        self.project, self.session_open = folder, session_open

    def state(self) -> str:
        return "one project"

    def locate(self, resource, project=None, run=None):
        if project in (None, "trusscalc"):
            return self
        return resources.failure(resource, "usage", "project_unknown", "no", {"action": "open the overview"}, "live")

    def get(self, resource, **names):
        assert resource == "session"
        return {"outcome": "done", "data": {"open": self.session_open}, "next": None, "error": None}


class Plans:
    """Stands in for the service of plans: what it was asked to start, and whether another plan runs."""

    def __init__(self, busy: bool = False) -> None:
        self.started, self.busy = [], busy

    def start(self, project, plan):
        if self.busy:
            raise PlanRefused("the plan PLN-20261201T000000Z-000000 of this project runs; one plan runs at a time per project")
        self.started.append((project, plan))
        return {"plan": plan, "folder": str(project), "state": None, "last_activity": None,
                "process": {"running": True, "started": "2026-12-20T09:30:00Z", "ended": None, "stopped_by": None, "last_record": None, "error": None}}


@contextmanager
def page_of(adapter, plans=None):
    server = make_server(adapter, port=0, plans=plans)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield Page(server)
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=10)


def post(page, path, body=None, **headers):
    """A confirmed click, as the page sends it: the identifiers in the path, the typed fields as JSON, the token."""
    own = {"Origin": f"http://{HOST}:{page.port}", TOKEN_HEADER: page.token}
    data = json.dumps(body).encode("utf-8") if isinstance(body, dict) else body
    status, text = page.request("POST", path, body=data, **{**own, **headers})
    return status, json.loads(text)


def expected_line(folder, words):
    return [*words, *(["--project", str(folder)] if folder else []), "--json", "--plain"]


def finished(page, accepted, within=10.0):
    """The envelope of the job the `202` named, once it has ended: the page asks for it as the frontend does."""
    assert set(accepted) == {"job", "resource"} and accepted["resource"] == f"/v0/jobs/{accepted['job']}", accepted
    deadline = time.monotonic() + within
    while True:
        status, text = page.request("GET", accepted["resource"])
        envelope = json.loads(text)
        assert status == 200 and envelope["resource"] == "job" and envelope["data"]["job"] == accepted["job"], envelope
        if envelope["data"]["state"] != "running":
            return envelope
        assert time.monotonic() < deadline, "the job did not end"
        time.sleep(0.02)


def outcome_of(page, operation, status, answer):
    """The status and the envelope of `action` an operation ends with: the answer itself, or that of its job (C.1d)."""
    if operation not in LONG:
        return status, answer
    assert status == 202, answer
    job = finished(page, answer)["data"]
    return resources.HTTP_STATUS[job["answer"]["outcome"]], job["answer"]


# ------------------------------------------------------------------- the routes

@pytest.mark.req("IR-035")
def test_every_route_of_the_contract_is_served_and_every_route_served_is_in_the_contract():
    posts = {entry["operationId"]: path for path, methods in OPENAPI["paths"].items() for method, entry in methods.items()
             if method == "post" and entry["operationId"] in OPERATIONS}
    assert sorted(posts) == sorted(OPERATIONS) == sorted(EXAMPLES)
    for operation, (path, body, words) in EXAMPLES.items():
        action, ids = routes.find(path)
        assert action.operation == operation and set(ids) == {part[1:-1] for part in posts[operation].split("/") if part[:1] == "{"}
        entry = OPENAPI["paths"][posts[operation]]["post"]
        assert entry["x-owner-authority"] is action.owner
        assert ("requestBody" in entry) is bool(action.fields)
    assert routes.find(f"/v0/projects/trusscalc/intents/{TASK}/approve") is None and routes.find("/v0/projects/x/tasks/TASK-1/runs") is None


@pytest.mark.req("IR-035", "IR-028")
@pytest.mark.parametrize("operation", OPERATIONS)
def test_a_request_not_from_the_page_of_this_start_is_refused_and_reaches_no_core(operation, tmp_path, monkeypatch):
    core, plans = Core(monkeypatch), Plans()
    path, body, _ = EXAMPLES[operation]
    refused = {"foreign origin": {"Origin": "https://example.org"}, "no origin": {"Origin": None}, "null origin": {"Origin": "null"},
               "another port": {"Origin": f"http://{HOST}:1"}, "foreign host": {"Host": "example.org"},
               "no token": {TOKEN_HEADER: None}, "wrong token": {TOKEN_HEADER: "x" * 43}}
    with page_of(OneProject(tmp_path), plans) as page:
        for name, headers in refused.items():
            status, answer = post(page, path, body, **headers)
            assert status == 403 and answer["error"]["code"] == "action_not_from_this_page" and answer["resource"] == "action", name
        assert page.request("GET", path)[0] == 404 and page.request("PUT", path)[0] == 501
    assert core.calls == [] and plans.started == []


@pytest.mark.req("IR-035")
@pytest.mark.parametrize("operation", OPERATIONS)
def test_a_body_the_route_does_not_take_is_refused_and_reaches_no_core(operation, tmp_path, monkeypatch):
    core, plans = Core(monkeypatch), Plans()
    path, body, _ = EXAMPLES[operation]
    if body is None:
        wrong = {"a body": ({"note": "x"}, "action_with_body"), "an empty object": (b"{}", "action_with_body")}
    else:
        (field,) = body
        wrong = {"no body": (None, "action_without_body"), "too large": (b"x" * (ACTION_BODY + 1), "action_without_body"),
                 "not JSON": (b"why", "action_not_understood"), "a list": (b'["why"]', "action_not_understood"),
                 "another field": ({**body, "project": "x"}, "action_not_understood"),
                 "a field of another route": ({"folder": "C:/x"}, "action_not_understood"),
                 "not a text": ({field: 1}, "action_not_understood"),
                 "too long": ({field: "x" * (routes.LONGEST[field] + 1)}, "action_text_too_long")}
    with page_of(OneProject(tmp_path), plans) as page:
        for name, (sent, code) in wrong.items():
            page.server.actions.clear(), page.server.questions.clear()   # a body of the right size counts against the rate
            status, answer = post(page, path, sent)
            assert status == 400 and answer["error"]["code"] == code, (name, answer)
    assert core.calls == [] and plans.started == []


@pytest.mark.req("IR-035", "IR-028")
@pytest.mark.parametrize("operation", ["approveDraft", "approvePlanDraft"])
@pytest.mark.parametrize("named", ["", "/heads", "/heads/", f"/heads/{HEAD[:7]}", f"/heads/{HEAD.upper()}", f"/heads/{HEAD}0", "/heads/main",
                                   f"/heads/{HEAD}%0a", f"/heads/--{HEAD[2:]}"])
def test_issue_150_an_approval_of_a_draft_without_the_full_head_the_page_showed_is_refused_and_reaches_no_core(
        operation, named, tmp_path, monkeypatch):
    core = Core(monkeypatch)
    path = EXAMPLES[operation][0].replace(f"/heads/{HEAD}", named)
    with page_of(OneProject(tmp_path), Plans()) as page:
        status, _ = page.request("POST", path, **{"Origin": f"http://{HOST}:{page.port}", TOKEN_HEADER: page.token})
    assert status == 405 and core.calls == []


@pytest.mark.req("IR-035")
@pytest.mark.parametrize("operation", OPERATIONS)
def test_beyond_the_rate_a_request_is_refused_and_reaches_no_core(operation, tmp_path, monkeypatch):
    core, plans = Core(monkeypatch), Plans()
    path, body, _ = EXAMPLES[operation]
    with page_of(OneProject(tmp_path), plans) as page:
        statuses = []
        for _ in range(ACTIONS_PER_MINUTE + 1):
            status, answer = post(page, path, body)
            statuses.append(status)
            if status == 202:
                finished(page, answer)                          # one job at a time per run or task: wait for it, then ask again
        status, answer = post(page, path, body)
    assert 429 not in statuses[:-1] and statuses[-1] == 429 and answer["error"]["code"] == "action_rate_reached"
    assert len(core.calls) + len(plans.started) == ACTIONS_PER_MINUTE * (2 if operation == "resumePlan" else 1)


# ------------------------------------------------------------ the process of the core

@pytest.mark.req("IR-035", "SR-055", "FR-192")
@pytest.mark.parametrize("operation", BY_CORE)
def test_the_core_gets_the_identifiers_and_the_typed_fields_only_without_a_key_and_with_no_human_key(operation, tmp_path, monkeypatch):
    for name in adapters.KEY_VARIABLES:
        monkeypatch.setenv(name, str(tmp_path / "throwaway" / name))
    core = Core(monkeypatch)
    path, body, words = EXAMPLES[operation]
    with page_of(OneProject(tmp_path), Plans()) as page:
        status, answer = outcome_of(page, operation, *post(page, path, body))
    assert status in (200, 503) and answer["resource"] == "action", answer       # resumePlan: this server runs no plans
    ((line, options, files),) = core.calls
    if FILE in words:
        (file,) = files
        assert files[file] == INTENT and not Path(file).exists() and INTENT not in " ".join(line)   # the text in a file, then gone
        words = [file if word == FILE else word for word in words]
    assert line[1:3] == ["-m", "factory.cli"] and line[3:] == expected_line(None if operation in OF_THE_WORKSPACE else tmp_path, words)
    held = set(adapters.KEY_VARIABLES) - ({"FACTORY_ASSISTANT_API_KEY"} if operation in OF_A_MANAGER else set())   # its one secret (SR-060)
    assert not held & set(options["env"]) and options["env"]["FACTORY_NO_HUMAN_KEY"] == "1"
    assert options["stdin"] is subprocess.DEVNULL and options["timeout"] == routes.ACTION_TIMEOUT
    assert str(tmp_path / "throwaway") not in json.dumps(answer)


@pytest.mark.req("IR-035", "IR-028")
def test_the_answer_of_the_core_is_returned_unchanged_in_the_envelope_and_a_core_without_an_answer_is_an_environment_error(
        tmp_path, monkeypatch):
    refused = {"schema": "factory/cli/1", "command": "run", "outcome": "refused", "data": {}, "next": {"command": "factory inbox"},
               "error": {"code": "not_approved", "text": f"the task {TASK} waits for an approval of its states"}}
    core = Core(monkeypatch, DONE)
    with page_of(OneProject(tmp_path)) as page:
        status, answer = outcome_of(page, "startRun", *post(page, *EXAMPLES["startRun"][:2]))
        assert status == 200 and answer["data"] == DONE["data"] and answer["next"] is None and answer["derived"]["source"] == "live"
        core.answer = refused
        status, answer = outcome_of(page, "startRun", *post(page, *EXAMPLES["startRun"][:2]))
        assert status == 409 and answer["data"] == {} and (answer["next"], answer["error"]) == (refused["next"], refused["error"])
        monkeypatch.setattr(adapters.stopping.CLICKS, "run", lambda words, **options: subprocess.CompletedProcess(words, 2, stdout=""))
        status, answer = outcome_of(page, "startRun", *post(page, *EXAMPLES["startRun"][:2]))
    assert status == 503 and answer["error"]["code"] == "core_not_answered" and "exit code 2" in answer["error"]["text"]


@pytest.mark.req("IR-035")
def test_the_text_file_is_given_up_quietly_when_windows_still_holds_it(tmp_path, monkeypatch):
    core = Core(monkeypatch)

    def held(folder):
        raise PermissionError(32, "The process cannot access the file because it is being used by another process", str(folder))

    monkeypatch.setattr(routes.shutil, "rmtree", held)
    with page_of(OneProject(tmp_path)) as page:
        status, answer = outcome_of(page, "submitIntent", *post(page, *EXAMPLES["submitIntent"][:2]))
    assert status == 200 and answer["outcome"] == "done" and len(core.calls) == 1


@pytest.mark.req("IR-035", "FR-192")
def test_the_real_process_of_the_core_answers_in_the_form_of_the_command_line(tmp_path, monkeypatch, capsys):
    made = CliProject(tmp_path, monkeypatch, capsys)
    action, _ = routes.find(EXAMPLES["verifyRun"][0])
    answer = routes.run_action(made.project.repo, action, {"run": RUN})
    assert answer["schema"] == "factory/cli/1" and answer["outcome"] not in resources.ANSWERED, answer


# --------------------------------------------------------- the owner's authority

@pytest.mark.req("FR-192", "IR-035", "FR-174")
@pytest.mark.parametrize("operation", OWNER)
def test_without_a_session_an_operation_of_the_owner_is_refused_with_the_command_and_no_core_is_started(operation, tmp_path, monkeypatch):
    core, plans = Core(monkeypatch), Plans()
    path, body, words = EXAMPLES[operation]
    with page_of(OneProject(tmp_path, session_open=False), plans) as page:
        status, answer = post(page, path, body)
    assert status == 409 and answer["outcome"] == "refused" and answer["error"]["code"] == "no_session", answer
    command = answer["next"]["command"]
    assert command.startswith(f"factory {words[0]} ") and "--session" not in command and command.endswith(f'--project "{tmp_path}"')
    assert core.calls == [] and plans.started == []


@pytest.mark.req("IR-035")
@pytest.mark.parametrize("operation", [operation for operation in OPERATIONS if operation not in OWNER])
def test_an_operation_of_the_recording_key_needs_no_session(operation, tmp_path, monkeypatch):
    core, plans = Core(monkeypatch), Plans()
    path, body, _ = EXAMPLES[operation]
    with page_of(OneProject(tmp_path, session_open=False), plans) as page:
        status, answer = outcome_of(page, operation, *post(page, path, body))
    assert status == 200 and answer["outcome"] == "done", answer
    assert len(core.calls) + len(plans.started) == 1


@pytest.mark.req("IR-035", "FR-172", "FR-192", "SR-055")
def test_closing_through_the_route_ends_the_session_in_a_real_process_without_a_terminal(tmp_path, monkeypatch, capsys):
    """Issue #183: only the check that the checkout of the factory is a clean main is left out of the process of the core."""
    made = CliProject(tmp_path, monkeypatch, capsys)
    opened(made)
    for name in ("FACTORY_HUMAN_KEY", "FACTORY_RECORDING_KEY"):
        monkeypatch.delenv(name)
    unguarded = "import sys; from factory.application import guard; guard.problem = lambda folder=None: None; " \
                "from factory.cli import app; sys.exit(app.main(sys.argv[1:]))"
    words = plans_service.core_words
    monkeypatch.setattr(plans_service, "core_words", lambda project, *given: [sys.executable, "-c", unguarded, *words(project, *given)[3:]])
    adapter = LiveAdapter(made.project.repo)
    name = adapter.get("overview")["data"]["projects"][0]["project"]["id"]
    with page_of(adapter, Plans()) as page:
        status, answer = post(page, f"/v0/projects/{name}/session/close")
    assert status == 200 and answer["outcome"] == "done", answer
    (end,) = made.records("session-end")
    assert answer["data"]["record"] == end.id and end.data["session"] == made.records("grant")[0].id
    assert not key_files(made)[0].exists()


@pytest.mark.req("FR-192", "IR-035", "IR-025")
def test_for_a_real_project_without_a_session_nothing_is_written_and_another_project_is_not_found(tmp_path, monkeypatch, capsys):
    made = CliProject(tmp_path, monkeypatch, capsys)
    run = made.to_evidence()
    before = state_of(made.project)
    for name in ("FACTORY_HUMAN_KEY", "FACTORY_RECORDING_KEY"):
        monkeypatch.delenv(name)
    core, plans = Core(monkeypatch), Plans()
    adapter = LiveAdapter(made.project.repo)
    name = adapter.get("overview")["data"]["projects"][0]["project"]["id"]
    with page_of(adapter, plans) as page:
        for operation in OWNER:
            path, body, _ = EXAMPLES[operation]
            status, answer = post(page, path.replace("/trusscalc/", f"/{name}/"), body)
            assert status == 409 and answer["error"]["code"] == "no_session", (operation, answer)
            page.server.actions.clear()
        status, answer = post(page, f"/v0/projects/another/tasks/{TASK}/runs")
        assert status == 400 and answer["error"]["code"] == "project_unknown"
        status, answer = outcome_of(page, "mergeChange", *post(page, f"/v0/changes/{run}/merge"))   # one project: the core knows the run
        assert status == 200 and core.calls[0][0][3:5] == ["merge", run]
    assert len(core.calls) == 1 and plans.started == [] and state_of(made.project) == before


# --------------------------------------------------------------- plans

@pytest.mark.req("FR-191", "IR-035")
def test_a_plan_is_started_through_the_service_of_plans_and_one_plan_runs_at_a_time(tmp_path, monkeypatch):
    core, plans = Core(monkeypatch), Plans()
    path = EXAMPLES["startPlan"][0]
    with page_of(OneProject(tmp_path), plans) as page:
        status, answer = post(page, path)
        assert status == 200 and answer["data"]["process"]["running"] and answer["next"]["command"] == f"factory plan status {PLAN}"
        plans.busy = True
        status, answer = post(page, path)
        assert status == 409 and answer["error"]["code"] == "plan_busy"
    with page_of(OneProject(tmp_path)) as page:
        status, answer = post(page, path)
        assert status == 503 and answer["error"]["code"] == "plans_not_served"
    assert plans.started == [(tmp_path, PLAN)] and core.calls == []


@pytest.mark.req("FR-191", "IR-035")
def test_a_resumed_plan_runs_on_in_the_background_and_a_refused_resume_starts_nothing(tmp_path, monkeypatch):
    core, plans = Core(monkeypatch), Plans()
    path = EXAMPLES["resumePlan"][0]
    with page_of(OneProject(tmp_path), plans) as page:
        status, answer = post(page, path)
        assert status == 200 and answer["data"] == DONE["data"]
        core.answer = {**DONE, "outcome": "refused", "data": {}, "error": {"code": "not_paused", "text": "the plan is not paused"}}
        status, answer = post(page, path)
        assert status == 409 and answer["error"]["code"] == "not_paused"
    assert plans.started == [(tmp_path, PLAN)] and len(core.calls) == 2


# ------------------------------------------------------------------- the mock

def validator_of(reference: str) -> Draft202012Validator:
    """A validator for a schema that openapi.json names, relative to the contract."""
    return Draft202012Validator(json.loads((CONTRACT / reference).resolve().read_text(encoding="utf-8")))


@pytest.mark.req("IR-035")
@pytest.mark.parametrize("operation", OPERATIONS)
def test_the_mock_answers_every_route_with_the_fixtures_of_the_contract(operation, monkeypatch):
    core = Core(monkeypatch)
    path, body, _ = EXAMPLES[operation]
    entry = next(methods["post"] for methods in OPENAPI["paths"].values() if methods.get("post", {}).get("operationId") == operation)
    answer_schema = (entry["responses"]["202"]["x-answer"] if operation in LONG                 # a job: the schema of its answer
                     else entry["responses"]["200"]["content"]["application/json"]["schema"])
    data_schema = answer_schema["allOf"][1]["properties"]["data"]["allOf"][1]
    assert ("200" in entry["responses"]) is (operation not in LONG) and ("202" in entry["responses"]) is (operation in LONG)
    with page_of(MockAdapter()) as page:
        for case, status in (("normal", 200), ("refused", 409), ("error", 503)):
            page.server.actions.clear(), page.server.questions.clear()
            answer_status, answer = outcome_of(page, operation, *post(page, f"{path}?case={case}", body))
            assert answer_status == status and answer["resource"] == "action" and answer["derived"]["source"] == "mock", (case, answer)
            assert answer == json.loads((CONTRACT / "fixtures" / f"action.{case}.{operation}.json").read_text(encoding="utf-8"))
            if case == "normal":
                assert list(validator_of(data_schema["$ref"]).iter_errors(answer["data"])) == [], operation
        status, answer = post(page, f"{path}?case=unknown", body)
        assert status == 400 and answer["error"]["code"] == "fixture_unknown"
    assert core.calls == []


@pytest.mark.req("FR-192", "FR-174")
def test_the_server_signs_nothing_and_the_assistant_starts_no_operation():
    routes_text = Path(routes.__file__).read_text(encoding="utf-8")
    assert "ssh-keygen" not in routes_text and "human_key" not in routes_text and "passphrase" not in routes_text
    assert "from factory.center import adapters, conversations, jobs, plans_service, resources" in routes_text   # no module of the core that signs
    assistant_text = Path(assistant.__file__).read_text(encoding="utf-8")
    assert "routes" not in assistant_text and "--session" not in assistant_text and "/intents/" not in assistant_text
