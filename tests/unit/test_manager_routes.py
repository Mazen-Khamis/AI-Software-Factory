"""The conversations with the managers in `factory serve` (RC-025; ADR-0029, point 5): the environment of the process that
answers a question, what the page reads, and that nothing runs a prepared action by its identifier. What every POST route
checks is in test_action_routes.py. No test starts a model: the one real process has no key and refuses.
"""

import json
import os
import re

import pytest

from factory.application import managers
from factory.center import adapters, conversations, jobs, routes
from factory.center.adapters import LiveAdapter, MockAdapter, RegistryAdapter
from helpers.scripted_model import ScriptedModel
from test_action_routes import Core, INTENT, OneProject, PLAN, Plans, PREPARED, finished, page_of, post
from test_managers import answered, start_plan, start_plan_of_ops, two  # noqa: F401 - the two projects
from test_plan_run import project_with_plan
from test_role_confidentiality import RESTRICTED, set_level

SECRETS = ("FACTORY_HUMAN_KEY", "FACTORY_RECORDING_KEY", "FACTORY_SESSION_KEY", "FACTORY_GM_KEY", "FACTORY_REVIEWER_KEY", "FACTORY_GH",
           "GH_TOKEN", "GH_CONFIG_DIR", "GH_HOST", "GITHUB_TOKEN", "GITHUB_PAT", "ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "OPENAI_API_KEY",
           "SSH_AUTH_SOCK", "SSH_ASKPASS", "GIT_ASKPASS", "GIT_CONFIG_GLOBAL", "APPDATA", "LOCALAPPDATA", "HTTPS_PROXY", "X_FACTORY_TOKEN")


def read(page, path):
    status, text = page.request("GET", path)
    return status, json.loads(text)


@pytest.mark.req("SR-060", "SR-054", "FR-198")
@pytest.mark.parametrize("path", ["/v0/manager/questions", "/v0/projects/trusscalc/manager/questions"])
def test_the_process_of_a_question_holds_one_secret_and_nothing_that_is_not_on_the_list(path, tmp_path, monkeypatch):
    for name in SECRETS:
        monkeypatch.setenv(name, "MARKER-OF-A-SECRET")
    monkeypatch.setenv("FACTORY_ASSISTANT_API_KEY", "test-key-of-no-provider")
    core = Core(monkeypatch)
    with page_of(OneProject(tmp_path), Plans()) as page:
        finished(page, post(page, path, {"question": INTENT})[1])
        token = page.token
    ((line, options, _),) = core.calls
    held = options["env"]
    assert {name.upper() for name in held} <= {*conversations.PASSED, *conversations.SET, "PYTHONUSERBASE"}
    assert "MARKER-OF-A-SECRET" not in held.values() and token not in held.values() and token not in line
    assert held["FACTORY_ASSISTANT_API_KEY"] == "test-key-of-no-provider" and held["FACTORY_NO_HUMAN_KEY"] == "1"


@pytest.mark.req("FR-197", "SR-060")
def test_the_real_process_starts_in_that_environment_and_refuses_without_a_key(two, monkeypatch):  # noqa: F811
    first, _ = two
    monkeypatch.delenv("FACTORY_ASSISTANT_API_KEY", raising=False)
    monkeypatch.setenv("HOME", os.environ["USERPROFILE"])
    for operation, folder in (("askGeneralManager", None), ("askOperationsManager", first.project.repo)):
        action = next(one for one in routes.ACTIONS if one.operation == operation)
        answer = routes.run_action(folder, action, {"question": "What waits?"})
        assert answer["outcome"] == "refused" and answer["error"]["code"] == "manager_not_configured", answer


@pytest.mark.req("FR-199", "SR-059")
def test_no_route_runs_a_prepared_action_by_its_identifier(tmp_path, monkeypatch):
    core, plans = Core(monkeypatch), Plans()
    with page_of(OneProject(tmp_path), plans) as page:
        for path in (f"/v0/manager/prepared/{PREPARED}", f"/v0/manager/prepared/{PREPARED}/confirm", f"/v0/projects/trusscalc/manager/prepared/{PREPARED}/start",
                     f"/v0/projects/trusscalc/plans/{PREPARED}/start"):
            assert page.request("POST", path, **{"Origin": f"http://127.0.0.1:{page.port}", routes.TOKEN_HEADER: page.token})[0] == 405, path
        for body in ({"prepared": PREPARED}, {"id": PREPARED}):
            status, answer = post(page, f"/v0/projects/trusscalc/plans/{PLAN}/start", body)
            assert status == 400 and answer["error"]["code"] == "action_with_body"
            status, answer = post(page, "/v0/projects/trusscalc/intents/TASK-0009", body)
            assert status == 400 and answer["error"]["code"] == "action_not_understood"
    assert core.calls == [] and plans.started == []
    assert not [action.operation for action in routes.ACTIONS if "prepared" in action.path and not action.operation.startswith("dismiss")]


@pytest.mark.req("FR-197", "FR-198")
def test_the_page_reads_each_conversation_after_a_reload_and_an_answer_is_a_change(two, monkeypatch):  # noqa: F811
    first, second = two
    model = ScriptedModel(monkeypatch)
    adapter = RegistryAdapter()
    before = adapter.state()
    model.says([start_plan_of_ops()], "Prepared for A.")
    answered(first, "ops", "Start the plan.")
    after = adapter.state()
    model.says([start_plan()], "Prepared for the workspace.")
    answered(first, "gm", "Start the plan of trusscalc.")
    assert before != after != adapter.state()
    with page_of(adapter) as page:
        found = {path: read(page, path) for path in ("/v0/manager", "/v0/projects/trusscalc/manager", "/v0/projects/beamcheck/manager", "/v0/projects/no/manager")}
    assert [status for status, _ in found.values()] == [200, 200, 200, 400]
    general, own, other, _ = (envelope["data"] for _, envelope in found.values())
    assert (general["project"], own["project"], other["project"]) == (None, "trusscalc", "beamcheck")
    assert [turn["answer"] for turn in general["turns"] + own["turns"]] == ["Prepared for the workspace.", "Prepared for A."] and other["turns"] == []
    assert [data["prepared"][0]["state"] for data in (general, own)] == ["open", "open"] and other["prepared"] == []
    from test_command_center_contract import errors, SCHEMAS
    assert all(errors(SCHEMAS["conversation"], data) == [] for data in (general, own, other))


@pytest.mark.req("SR-060")
def test_a_server_of_one_project_shows_its_operations_manager_and_why_it_does_not_answer(tmp_path, monkeypatch, capsys):
    made = project_with_plan(tmp_path, monkeypatch, capsys)
    set_level(made, RESTRICTED)
    adapter = LiveAdapter(made.project.repo)
    data = adapter.get("conversation", project="trusscalc")["data"]
    assert data["manager"] == "operations-manager" and "'restricted'" in data["refused"]
    assert adapter.get("conversation")["data"]["manager"] == "general-manager"
    assert adapter.get("conversation", project="other")["error"]["code"] == "project_unknown"


@pytest.mark.req("FR-197", "FR-198")
def test_the_mock_answers_every_suggested_question_and_shows_every_state():
    with page_of(MockAdapter()) as page:
        for path, manager, operation in (("/v0/manager", managers.GENERAL, "askGeneralManager"),
                                         ("/v0/projects/trusscalc/manager", managers.OPERATIONS, "askOperationsManager")):
            shown = read(page, path)[1]["data"]
            assert shown["suggestions"] == [{"id": name, "text": text} for name, text in manager.suggestions]
            for name, text in manager.suggestions:
                page.server.questions.clear()
                job = finished(page, post(page, f"{path}/questions", {"question": text})[1])["data"]
                assert job["operation"] == operation and job["answer"]["data"]["turn"]["question"] == text, name
                job = finished(page, post(page, f"{path}/questions", {"question": "Something else."})[1])["data"]
                assert job["answer"]["data"]["turn"]["question"] != text
        states = {one["state"] for one in read(page, "/v0/manager?case=prepared")[1]["data"]["prepared"]}
        assert states == {"open", "expired", "out_of_date", "dismissed"}
        assert read(page, "/v0/projects/beamcheck/manager")[1]["data"]["refused"]


@pytest.mark.support
def test_one_question_at_a_time_per_conversation_and_a_question_uses_up_no_approval(tmp_path, monkeypatch):
    import threading
    release = threading.Event()
    monkeypatch.setattr(adapters.stopping.CLICKS, "run", lambda words, **options: release.wait(10) and None)
    with page_of(OneProject(tmp_path)) as page:
        first, _ = post(page, "/v0/manager/questions", {"question": "One?"})
        status, answer = post(page, "/v0/manager/questions", {"question": "Two?"})
        other, _ = post(page, "/v0/projects/trusscalc/manager/questions", {"question": "And here?"})
        assert (first, status, answer["error"]["code"], other) == (202, 409, "job_running", 202)
        assert len(page.server.questions) == 3 and len(page.server.actions) == 0
        release.set()
    assert set(jobs.LONG) >= {"askGeneralManager", "askOperationsManager"} and re.fullmatch(r"\w+-\w+", conversations.subject(None))
