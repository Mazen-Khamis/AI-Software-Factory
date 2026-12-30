"""Tests of what the page shows of the work that goes on (issue #149: W4, W5, W7, W8; the real-time part of #141).

The next step of every run and task, what is known of a run from its start on, `factory look`, the job of this server on a
row, and a change on GitHub that reaches an open page. The projects are temporary with throwaway keys, GitHub and the agent
are simulated, and time is the clock of the test: nothing calls GitHub and nothing waits for an interval.
"""

import http.client
import json
import threading
from types import SimpleNamespace

import pytest
from jsonschema import Draft202012Validator

from factory import local_cache
from factory.application import activity, alone, config, platform_look, stops
from factory.application.context import Context
from factory.center import carry_on, github_watch, jobs
from factory.center.adapters import LiveAdapter
from factory.center.server import HOST, make_server
from helpers import stop_gate
from helpers.cli_project import CliProject
from helpers.task_project import OTHER_TASK, TASK
from test_command_center_contract import SCHEMAS
from test_carry_on import in_a_session, in_this_process, single_run
from test_plan_run import PLAN, project_with_plan
from test_plans_service import until


@pytest.fixture
def made(tmp_path, monkeypatch, capsys):
    return CliProject(tmp_path, monkeypatch, capsys)


@pytest.fixture
def planned(tmp_path, monkeypatch, capsys):
    return project_with_plan(tmp_path, monkeypatch, capsys)


@pytest.fixture
def agent(tmp_path, monkeypatch, capsys):
    """A project whose agent works on the simulated platform; its first task is approved."""
    made = CliProject(tmp_path, monkeypatch, capsys, platform=True)
    assert made.factory("approve", "task", TASK).code == 0
    return made


def overview(made):
    return made.factory("overview", "--json").json["data"]


def tasks_of(data):
    return {task["id"]: task for requirement in data["requirements"] for task in requirement["tasks"]}


def step_of(made, task=TASK):
    """The next step of the task and of its latest run: their codes and who acts."""
    data = overview(made)
    found = tasks_of(data)[task]
    run = next((run for run in data["runs"] if run["run"] == found["latest_run"]), None)
    return (found["next"]["code"], found["next"]["who"]), run and (run["next"]["code"], run["next"]["who"])


# ---------------------------------------------------------------- W7: the next step

@pytest.mark.req("FR-164", "FR-149")
def test_every_state_of_a_single_task_and_of_its_run_says_what_comes_next_and_who_acts(made):
    """Issue #149, W7: before, only what waited for the owner had a next step, and only in the inbox."""
    assert step_of(made) == (("approve_states", "owner"), None)
    assert made.factory("approve", "task", TASK).code == 0
    assert step_of(made) == (("start_run", "owner"), None)
    run = single_run(made)
    assert step_of(made) == (("agent_works", "agent"),) * 2
    assert made.factory("resume", run).code == 0
    assert step_of(made) == (("approve_change", "owner"),) * 2
    assert overview(made)["runs"][0]["next"]["command"].startswith(f"factory approve change {run}")
    assert made.factory("approve", "change", run).code == 0
    assert step_of(made) == (("merge", "owner"),) * 2
    assert made.factory("merge", run).code == 0
    made.pull_main()
    assert step_of(made) == (("nothing_left", None),) * 2


@pytest.mark.req("FR-164", "FR-182")
def test_the_tasks_of_a_plan_say_that_the_plan_starts_them_and_what_they_wait_for(planned):
    """Issue #149, W7."""
    assert step_of(planned) == (("run_plan", "owner"), None)
    waits = tasks_of(overview(planned))[OTHER_TASK]
    assert waits["plan"] == PLAN and waits["next"] == {
        "code": "waits_for_task", "text": f"starts after the merge of {TASK}", "command": None, "who": "factory"}


@pytest.mark.req("FR-164", "FR-182")
def test_a_blocker_and_a_paused_plan_are_the_next_step_of_their_task(tmp_path, monkeypatch, capsys):
    """Issue #149, W7."""
    made = project_with_plan(tmp_path, monkeypatch, capsys, verification="failed", attempts=1)
    assert made.factory("plan", "pause", PLAN, "--reason", "I look first").code == 0
    assert step_of(made)[0] == ("plan_holds", "owner")
    assert made.factory("plan", "resume", PLAN).code == 0
    made.factory("plan", "run", PLAN)
    assert step_of(made) == (("blocker", "owner"),) * 2


@pytest.mark.req("FR-164")
def test_a_run_another_run_took_the_place_of_waits_for_nothing(tmp_path, monkeypatch, capsys):
    """Issue #149, W7: the row of an old run must not ask for a step its task has moved past."""
    made = CliProject(tmp_path, monkeypatch, capsys, verification="failed")
    first = made.to_evidence()
    assert made.factory("decide", made.records("blocker")[-1].id, "retry", "--note", "again").code == 0
    second = single_run(made)
    rows = {run["run"]: run["next"]["code"] for run in overview(made)["runs"]}
    assert rows == {first: "superseded", second: "agent_works"}


# ---------------------------------------------------------------- W4: what is known from the start on

@pytest.mark.req("FR-149", "FR-150")
def test_a_run_that_has_just_begun_says_what_is_known_of_it_and_why_the_rest_is_not(made):
    """Issue #149, W4: before, a running run was a row of "not available"."""
    assert made.factory("approve", "task", TASK).code == 0
    run = single_run(made)
    order = made.records("workorder")[-1].data
    of_overview = overview(made)["runs"][0]
    (of_workflow,) = tasks_of(made.factory("workflow", "--json").json["data"])[TASK]["runs"]
    for row in (of_overview, of_workflow):
        assert (row["plan"], row["attempt"], row["ordered"]) == (None, 1, order["created"])
        assert row["limits"] == order["limits"] and row["branch"] == f"factory/{TASK}/{run}"
        assert row["agent_job"]["state"] == "unknown" and "no record" in row["agent_job"]["text"]
        assert set(row["not_yet"]) == {"head", "evidence", "approval"}


@pytest.mark.req("FR-150")
def test_the_overview_and_the_workflow_ask_git_no_more_often_for_more_runs(planned, monkeypatch):
    """Issue #149 with #141: the next steps and the facts of the runs come from what was read already."""
    import subprocess
    from factory.application import next_steps, activity
    assert not hasattr(next_steps, "subprocess") and not hasattr(activity, "subprocess")
    data = overview(planned)
    asked = []
    monkeypatch.setattr(subprocess, "Popen", lambda *a, **k: asked.append(a))
    steps = next_steps.Steps(data["waiting"], {}, {}, lambda text: text)
    steps.of_task({"id": TASK, "runs": [], "status": "approved"}, set())
    assert asked == []


# ---------------------------------------------------------------- W5: factory look

def look(made):
    answer = made.factory("look", "--json")
    assert answer.code == 0, answer
    return answer.json


@pytest.mark.req("FR-150", "IR-025")
@pytest.mark.parametrize("scenario, minutes, state", [("queued", 0, "queued"), ("success", 0, "running"), ("success", 2, "finished"),
                                                      ("no_report", 2, "failed")])
def test_the_job_of_the_agent_is_queued_running_finished_or_failed_as_github_says(agent, scenario, minutes, state):
    """Issue #149, W5."""
    agent.platform.default_scenario = scenario
    run = single_run(agent)
    agent.clock.advance(minutes)
    agent.platform.calls.clear()
    agent.github.calls.clear()
    before = agent.ids()
    (row,) = look(agent)["data"]["runs"]
    assert (row["run"], row["agent_job"]["state"]) == (run, state)
    assert row["agent_job"]["since"] and row["agent_job"]["url"].startswith("https://github.com/")
    assert agent.platform.calls == ["latest"] and agent.github.calls == [] and agent.ids() == before     # one request, no record


@pytest.mark.req("FR-150", "SR-024")
@pytest.mark.parametrize("other", [
    {"head_branch": "someone/else"}, {"event": "push"}, {"head_repository": {"full_name": "fork/trusscalc"}}, {"head_repository": None},
    {"repository": {"full_name": "fork/trusscalc"}}, {"created_at": "2026-01-01T00:00:00Z"}])
def test_a_workflow_run_with_the_name_of_the_job_that_the_core_cannot_have_started_is_not_its_job(agent, monkeypatch, other):
    """Issue #149, W5: whoever writes a workflow chooses the name of its runs."""
    single_run(agent)
    (listed,) = agent.platform.latest()
    monkeypatch.setattr(agent.platform, "latest", lambda: [{**listed, **other}])
    (row,) = look(agent)["data"]["runs"]
    assert row["agent_job"]["state"] == "unknown" and "lists no job" in row["agent_job"]["text"] and row["agent_job"]["url"] is None


@pytest.mark.req("FR-150", "SR-024")
@pytest.mark.parametrize("url, shown", [("https://github.com/Owner/TrussCalc/actions/runs/1", True), ("https://github.com/owner/trusscalc-2/actions/runs/1", False),
                                        ("https://github.com.evil.example/owner/trusscalc/", False), ("javascript:alert(1)", False), (None, False)])
def test_only_an_address_of_the_project_on_github_is_a_link(agent, monkeypatch, url, shown):
    """Issue #149, W5: also the address the run record holds."""
    single_run(agent)
    (listed,) = agent.platform.latest()
    monkeypatch.setattr(agent.platform, "latest", lambda: [{**listed, "html_url": url}])
    assert look(agent)["data"]["runs"][0]["agent_job"]["url"] == (url if shown else None)
    assert activity.link_to("owner/trusscalc", url) == (url if shown else None) and activity.link_to(None, url) is None


@pytest.mark.req("FR-150", "SR-024")
@pytest.mark.parametrize("fork", [{"full_name": "stranger/trusscalc"}, None])
def test_a_pull_request_of_a_fork_with_the_branch_of_the_run_is_never_shown_for_it(made, fork):
    """Issue #149: a fork can use any branch name, and its pull request has a higher number; a deleted fork has no repository."""
    made.to_evidence()
    ours = made.github.pulls[-1]
    theirs = {**ours, "number": 99, "html_url": "https://github.com/owner/trusscalc/pull/99", "state": "closed",
              "head": {**ours["head"], "sha": "f" * 40, "repo": fork}}
    made.github.pulls.append(theirs)
    made.github.add_check("f" * 40, "verify-trusted", "failure")
    (row,) = look(made)["data"]["runs"]
    assert (row["pull_request"]["number"], row["checks"][0]["state"], row["text"]) == (ours["number"], "success", None)
    made.github.pulls.remove(ours)
    (row,) = look(made)["data"]["runs"]
    assert row["pull_request"] is None and row["checks"] is None and "no pull request of this repository" in row["text"]


@pytest.mark.req("FR-150", "SR-024")
def test_the_name_of_the_repository_is_compared_without_regard_to_case(made):
    """Issue #149: GitHub answers with the name as its owner writes it."""
    made.to_evidence()
    made.github.pulls[-1]["head"]["repo"] = {"full_name": "Owner/TrussCalc"}
    assert look(made)["data"]["runs"][0]["pull_request"]["number"] == made.github.pulls[-1]["number"]


@pytest.mark.req("FR-150", "SR-024")
def test_checks_of_another_commit_than_the_one_of_the_records_are_not_shown_as_those_of_the_run(made):
    """Issue #149: somebody pushed to the branch after the agent."""
    made.to_evidence()
    made.github.pulls[-1]["head"]["sha"] = "f" * 40
    made.github.add_check("f" * 40, "verify-trusted")
    made.github.calls.clear()
    (row,) = look(made)["data"]["runs"]
    assert row["checks"] is None and row["pull_request"]["head"] == "f" * 40 and "fffffff" in row["text"]
    assert "check_runs" not in made.github.calls


@pytest.mark.req("FR-150")
def test_before_the_records_name_a_commit_no_pull_request_is_looked_for(agent):
    """Issue #149."""
    single_run(agent)
    agent.github.calls.clear()
    (row,) = look(agent)["data"]["runs"]
    assert row["pull_request"] is None and "no commit of the run is known yet" in row["text"] and agent.github.calls == []


@pytest.mark.req("FR-150", "IR-025")
def test_a_finished_run_shows_its_pull_request_and_checks_and_a_merge_on_github(made):
    """Issue #141, the real-time part: read only, whatever the number of runs one list of pull requests."""
    run = made.to_evidence()
    pull = made.github.pulls[-1]
    made.github.calls.clear()
    (row,) = look(made)["data"]["runs"]
    assert (row["run"], row["pull_request"]["number"], row["pull_request"]["state"]) == (run, pull["number"], "open")
    assert row["pull_request"]["head"] == pull["head"]["sha"]
    assert [(check["name"], check["state"]) for check in row["checks"]] == [("verify-trusted", "success"), ("approval-gate", "not started")]
    assert made.github.calls == ["latest_pull_requests", "check_runs"] and not made.github.WRITES & set(made.github.calls)
    made.github.merge_pull_request(pull["number"], pull["head"]["sha"])
    assert look(made)["data"]["runs"][0]["pull_request"]["state"] == "merged"


@pytest.mark.req("FR-150", "IR-025")
def test_without_an_open_run_github_is_not_asked(made):
    """Issue #149."""
    made.github.calls.clear()
    assert look(made)["outcome"] == "nothing_to_do" and made.github.calls == []


@pytest.mark.req("FR-150")
@pytest.mark.parametrize("said, code", [("HTTP 403: API rate limit exceeded for user", "github_rate_limited"), ("HTTP 502", "github_unreachable")])
def test_a_github_that_does_not_answer_is_said_by_its_code(made, said, code):
    """Issue #149."""
    made.to_evidence()
    made.github.refuse["latest_pull_requests"] = said
    answer = made.factory("look", "--json")
    assert answer.code == 4 and answer.json["error"]["code"] == code


# ---------------------------------------------------------------- the pace of the server

class Watch:
    """A look at GitHub in the hand of the test: its clock, how many pages listen, and what the core answers."""

    def __init__(self, made, answers=None):
        self.made, self.time, self.pages, self.asked, self.answers = made, 1000.0, 1, [], answers
        self.watch = github_watch.GitHubWatch(made.project.repo, self._ask, lambda: self.pages, clock=lambda: self.time,
                                              now=lambda: made.clock.now())

    def _ask(self, project, *words):
        self.asked.append((self.time, *words))
        return self.answers.pop(0) if self.answers else in_this_process(project, *words)

    def follow(self, seconds):
        for _ in range(int(seconds)):
            self.watch.look()
            self.time += 1
            self.made.clock.advance(1 / 60)              # the clock counts minutes


def refusal(code):
    return {"outcome": "platform", "data": {}, "next": None, "error": {"code": code, "text": "gh said no"}}


@pytest.fixture
def evidence(made):
    """A session is open and a change waits for the owner."""
    made.to_evidence()
    in_a_session(made)
    return made


@pytest.mark.req("IR-025", "IR-026")
def test_github_is_asked_once_per_interval_only_while_a_page_listens_and_however_many_do(evidence):
    """Issue #149: the rate limit of GitHub and the cost of a process."""
    watched = Watch(evidence)
    watched.pages = 0
    watched.follow(100)
    assert watched.asked == []
    watched.pages = 2
    watched.follow(100)
    times = [asked[0] for asked in watched.asked]
    assert len(times) == 4 and all(later - earlier == github_watch.EVERY for earlier, later in zip(times, times[1:]))
    assert {asked[1:] for asked in watched.asked} == {("look",)}


@pytest.mark.req("IR-025", "SR-006")
def test_without_a_session_or_after_its_end_github_is_not_asked_and_the_row_says_why(made):
    """Issue #149: IR-025 lets a server without a session make no call of GitHub."""
    run = made.to_evidence()
    watched = Watch(made)
    watched.follow(60)
    assert watched.asked == [] and watched.watch.of_run(run)["text"] == github_watch.NO_SESSION
    in_a_session(made)
    watched.follow(1)
    assert len(watched.asked) == 1
    made.clock.advance(24 * 60)
    watched.time += 3600
    watched.follow(60)
    assert len(watched.asked) == 1


@pytest.mark.req("IR-025")
def test_with_nothing_open_github_is_asked_again_only_after_a_branch_moved(made):
    """Issue #149: nothing is asked when nothing is open."""
    in_a_session(made)
    watched = Watch(made)
    watched.follow(200)
    assert len(watched.asked) == 1                       # the core said once that nothing is open; it asked GitHub nothing
    assert made.github.calls.count("latest_pull_requests") == 0
    made.project.commit("main", {"notes.md": b"moved\n"})
    watched.follow(30)
    assert len(watched.asked) == 2


@pytest.mark.req("IR-025", "FR-164")
@pytest.mark.parametrize("said, expected", [(["github_unreachable"] * 3, [25, 60, 120, 240]), (["github_rate_limited"], [25, 480])])
def test_an_outage_and_a_rate_limit_grow_the_pauses_and_leave_the_last_answer_with_its_age(evidence, said, expected):
    """Issue #149: a stale value says its age."""
    run = evidence.run_id()
    first = in_this_process(evidence.project.repo, "look")
    watched = Watch(evidence, [first, *map(refusal, said)])
    watched.follow(26)
    before = watched.watch.state()
    shown = watched.watch.of_run(run)
    assert shown["pull_request"]["state"] == "open" and shown["stale"] is True and shown["age_seconds"] > 0
    assert "GitHub" in shown["text"]
    watched.follow(sum(expected))
    times = [asked[0] for asked in watched.asked]
    pauses = [later - earlier for earlier, later in zip(times, times[1:])]
    assert pauses[:len(expected)] == expected
    assert watched.watch.of_run(run)["stale"] is False and watched.watch.state() != before      # it answered again


# ---------------------------------------------------------------- the server: rows and events

class Page:
    """The server of the command center for one project, asked over its socket."""

    def __init__(self, made, plans=None):
        self.made = made
        self.server = make_server(LiveAdapter(made.project.repo), port=0, events_interval=0.05, plans=plans)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.port = self.server.server_address[1]

    def get(self, path):
        connection = http.client.HTTPConnection(HOST, self.port, timeout=30)
        connection.request("GET", path)
        answer = json.loads(connection.getresponse().read())
        connection.close()
        return answer["data"]

    def rows(self):
        """The row of the run and of the task TASK in the resource `project`."""
        data = self.get("/v0/projects/trusscalc")
        return data["runs"][-1], tasks_of(data)[TASK]

    def rows_of_tasks(self):
        return tasks_of(self.get("/v0/projects/trusscalc"))

    def listen(self):
        connection = http.client.HTTPConnection(HOST, self.port, timeout=30)
        connection.request("GET", "/v0/events")
        return connection, connection.getresponse()

    def close(self):
        self.server.stopping.set()
        self.server.shutdown()
        self.server.server_close()


@pytest.fixture
def page_of():
    opened = []

    def make(made, plans=None):
        opened.append(Page(made, plans))
        return opened[-1]

    yield make
    for page in opened:
        page.close()


class Held:
    """The work of a job that ends when the test says so."""

    def __init__(self):
        self.gate = threading.Event()

    def __call__(self):
        assert self.gate.wait(30)
        return {"outcome": "done", "data": {}, "next": None, "error": None}


@pytest.mark.req("IR-035", "FR-164")
def test_a_job_shows_on_its_run_and_its_task_with_the_operations_the_server_would_refuse(evidence, page_of):
    """Issue #149, W8: before, a running job was seen only by the page that clicked it."""
    page, held, run = page_of(evidence), Held(), evidence.run_id()
    assert [row["job"] for row in page.rows()] == [None, None]
    job = page.server.jobs.start("verifyRun", run, held)
    for row in page.rows():
        assert (row["job"]["job"], row["job"]["operation"], row["job"]["started"]) == (job.job, "verifyRun", job.started)
        assert set(row["job"]["blocks"]) == {"mergeChange", "resumeRun", "verifyRun"}
    (item,) = [item for item in page.get("/v0/inbox")["items"] if item["run"] == run]
    (requirement,) = [one for one in page.get("/v0/projects/trusscalc/workflow")["requirements"] if one["tasks"]][:1]
    assert item["job"]["job"] == requirement["tasks"][0]["job"]["job"] == requirement["tasks"][0]["runs"][0]["job"]["job"] == job.job
    held.gate.set()
    until(lambda: not page.server.jobs.running())
    assert [row["job"] for row in page.rows()] == [None, None]


@pytest.mark.req("IR-035", "IR-026", "FR-164")
def test_a_refused_job_shows_on_its_run_with_the_reason_of_the_core_until_the_next_job_for_the_run(evidence, page_of):
    """Issue #173 (VR-023, V3): before, the server forgot a refusal that nobody waited for, and the page showed nothing."""
    page, run = page_of(evidence), evidence.run_id()
    started = page.server.picture()
    answer = {"outcome": "refused", "data": {}, "next": {"command": "factory inbox"}, "error": {"code": "draft_refused", "text": "nothing merged"}}
    job = page.server.jobs.start("verifyRun", run, lambda: answer)
    until(lambda: not page.server.jobs.running())
    assert page.server.picture() != started                       # a job that is over between two looks is an event all the same
    (item,) = [item for item in page.get("/v0/inbox")["items"] if item["run"] == run]
    assert page.rows()[0]["refusal"] == item["refusal"] == {
        "job": job.job, "operation": "verifyRun", "ended": job.ended, **{key: answer[key] for key in ("outcome", "error", "next")}}
    assert page.rows()[0]["job"] is None and page.rows()[1]["refusal"] is None       # it was a job of the run, not of the task
    for resource, data in (("inbox", page.get("/v0/inbox")), ("project", page.get("/v0/projects/trusscalc")),
                           ("workflow", page.get("/v0/projects/trusscalc/workflow"))):
        assert list(Draft202012Validator(SCHEMAS[resource]).iter_errors(data)) == []
    page.server.jobs.start("verifyRun", run, lambda: {**answer, "outcome": "done", "error": None})
    until(lambda: not page.server.jobs.running())
    assert page.rows()[0]["refusal"] is None


@pytest.mark.req("IR-035", "FR-191")
def test_what_the_watcher_started_shows_exactly_like_a_click(made, page_of):
    """Issue #149, W8 with #139."""
    assert made.factory("approve", "task", TASK).code == 0
    server = in_a_session(made)
    run, held = single_run(made), Held()
    page = page_of(made)
    server.jobs = server.watcher.jobs = page.server.jobs
    server.watcher._ask = lambda project, *words: held() if words[0] == "resume" else in_this_process(project, *words)
    server.watcher.look()
    until(lambda: page.server.jobs.running())
    shown, task = page.rows()
    assert shown["job"]["operation"] == task["job"]["operation"] == "resumeRun" and shown["run"] == run
    held.gate.set()


@pytest.mark.req("FR-191", "FR-164")
def test_a_plan_that_works_on_its_task_shows_on_the_task_and_not_on_one_that_waits(planned, page_of):
    """Issue #149, W8."""
    class Plans:
        running = staticmethod(lambda project: PLAN)
        all_running = staticmethod(lambda: [PLAN])
    data = page_of(planned, Plans()).get("/v0/projects/trusscalc")
    tasks = tasks_of(data)
    assert (tasks[TASK]["job"]["operation"], tasks[TASK]["job"]["plan"]) == ("startPlan", PLAN)
    assert "startRun" in tasks[TASK]["job"]["blocks"] and tasks[OTHER_TASK]["job"] is None


@pytest.mark.req("IR-025", "FR-150")
def test_a_server_without_a_session_says_on_the_row_why_github_is_not_asked(made, page_of):
    """Issue #149, W5: and none of its routes calls GitHub."""
    made.to_evidence()
    page = page_of(made)
    made.github.calls.clear()
    row, _ = page.rows()
    assert row["github"]["text"] == github_watch.NO_SESSION and row["github"]["pull_request"] is None
    assert made.github.calls == []


@pytest.mark.req("IR-026", "FR-150")
def test_a_merge_on_github_reaches_a_listening_page_without_an_action(evidence, page_of, monkeypatch):
    """Issue #141, the real-time part: before, the page changed only after an action in the factory."""
    monkeypatch.setattr(github_watch, "TICK", 0.02)
    monkeypatch.setattr(github_watch, "EVERY", 0.05)
    monkeypatch.setattr(carry_on.Core, "ask", lambda self, project, *words: in_this_process(project, *words))
    page = page_of(evidence)
    watches = page.server.look_at_github([evidence.project.repo])
    connection, stream = page.listen()
    try:
        until(lambda: page.rows()[0]["github"]["pull_request"])
        assert page.rows()[0]["github"]["pull_request"]["state"] == "open"
        assert page.server.listeners == 1
        pull = evidence.github.pulls[-1]
        evidence.github.merge_pull_request(pull["number"], pull["head"]["sha"])
        # an event of the first look may still be on its way: the page reads again at every event
        until(lambda: b"stream.reset" in stream.readline() and page.rows()[0]["github"]["pull_request"]["state"] == "merged")
    finally:
        connection.close()
        watches.stop()
    assert not any(thread.is_alive() for thread in watches._threads)


@pytest.mark.req("IR-026")
def test_a_job_that_begins_or_ends_is_an_event_too(made, page_of):
    """Issue #149, W8: nothing on a branch moves when a job begins."""
    page = page_of(made)
    before, held = page.server.picture(), Held()
    page.server.jobs.start("startRun", jobs.subject_of(made.project.repo, task=TASK), held)
    during = page.server.picture()
    held.gate.set()
    until(lambda: not page.server.jobs.running())
    assert before != during and page.server.picture() == before


@pytest.mark.req("IR-026", "FR-182")
def test_a_refused_start_reaches_a_listening_page_without_an_action_and_shows_on_its_task(made, page_of):
    """Issue #149 with #151: with the gate of before, the reason of a stop is a note on this machine; it moves no branch."""
    made.project.commit("main", {stop_gate.GATE: stop_gate.OLD.encode()})
    made.project.git("push", "--quiet", "origin", "main")
    page = page_of(made)
    head = made.project.head("factory-records")
    assert page.rows_of_tasks()[TASK]["last_stop"] is None
    connection, stream = page.listen()
    try:
        while not stream.readline().startswith(b": nothing moved"):
            pass
        assert made.factory("run", TASK).code == 1
        until(lambda: b"stream.reset" in stream.readline())
    finally:
        connection.close()
    assert made.project.head("factory-records") == head
    stop = page.rows_of_tasks()[TASK]["last_stop"]
    (of_workflow,) = [task for task in tasks_of(page.get("/v0/projects/trusscalc/workflow")).values() if task["id"] == TASK]
    assert stop["code"] == "not_approved" and stop == of_workflow["last_stop"]


@pytest.mark.req("IR-026", "FR-182")
def test_a_process_that_was_killed_is_a_change_although_no_file_changes(planned, page_of):
    """Issue #149 with #151: only the lock it held is free again."""
    page = page_of(planned)
    local_cache.store(planned.project.repo, stops.BEGUN, {"subject": PLAN, "at": "2026-12-26T09:00:00Z", "again": f"plan run {PLAN}"})
    with alone.alone(Context(config.load(SimpleNamespace(project=str(planned.project.repo))))):
        during = page.server.picture()
        (plan,) = page.get("/v0/projects/trusscalc/plans")["plans"]
        assert plan["last_stop"] is None
    assert page.server.picture() != during
    (plan,) = page.get("/v0/projects/trusscalc/plans")["plans"]
    assert plan["last_stop"]["code"] == stops.DIED


@pytest.mark.req("FR-166", "SR-055")
def test_the_public_export_shows_no_job_no_next_step_and_no_command(evidence):
    """Issue #149: a snapshot tells nobody what to run and who works on it."""
    folder = evidence.tmp / "snapshot"
    assert evidence.factory("export", "--public", folder).code == 0
    held = []

    def look_into(value):
        if isinstance(value, dict):
            held.extend(value[key] for key in ("next", "job", "agent_job", "command", "github") if key in value)
            value = list(value.values())
        for part in value if isinstance(value, list) else []:
            look_into(part)

    for file in (folder / "data").rglob("*.json"):
        look_into(json.loads(file.read_text(encoding="utf-8")))
    assert held and set(held) == {None}


@pytest.mark.req("FR-195")
def test_the_codes_of_a_failed_look_are_those_the_command_answers():
    """Issue #149: the pace of the server reads the code of the core."""
    assert (platform_look.LIMITED, platform_look.UNREACHABLE) == ("github_rate_limited", "github_unreachable")
