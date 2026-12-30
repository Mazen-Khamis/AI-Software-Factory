"""Tests of what the server carries on without a click while a session is open (issue #139: W6, W11, W16, W18).

The watcher looks when a test says so, with a clock of the test. The core it starts is the command line in a thread, on
the temporary project with throwaway keys, the test adapter and the fake of GitHub. Nothing here calls GitHub or a model,
and nothing sleeps.
"""

import io
import subprocess
import sys
import threading
from types import SimpleNamespace

import pytest

from factory.adapters.claude_code import PlatformError
from factory.application import alone, carry_on as rule, plan_run as looks, seams
from factory.application.context import Context
from factory.application import config
from factory.center import carry_on, jobs, plans_service
from factory.center.plans_service import PlanService
from factory.cli import app
from factory.cli.output import Output
from factory.draft import DraftError
from helpers.cli_project import CliProject, REPO
from helpers.fake_draft import FakeDraftPlatform
from helpers.task_project import TASK
from test_intent import INTENT, NEW
from test_plan_run import PLAN, project_with_plan
from test_plans_service import CoreInThread, until
from test_server_session import without_the_owner
from test_session_plans import with_policy


def in_this_process(project, *words):
    """The core, asked with the words of the command line, without its own process."""
    out = Output(json_mode=True, stdout=io.StringIO(), stderr=io.StringIO())
    return app.answer([*words, "--project", str(project), "--json", "--plain", "--repo", REPO], out)[1]


class Server:
    """What `factory serve --session` holds for one project, with the watcher in the hand of the test."""

    def __init__(self, made):
        self.made, self.asked, self.time, self.said = made, [], 1000.0, []
        self.answers = {}                       # what the core answers instead, by its first word
        self.plans, self.jobs = PlanService(start_process=self._process), jobs.Jobs()
        self.watcher = self.new_watcher()

    def new_watcher(self):
        return carry_on.Watcher(self.made.project.repo, self.plans, self.jobs, self.said.append, self._ask,
                                clock=lambda: self.time, now=lambda: self.made.clock.now())

    def _process(self, words, answer, terminal):
        self.asked.append(" ".join(words[3:6]))
        return CoreInThread(words, answer, terminal)

    def _ask(self, project, *words):
        if words != ("pull",):
            self.asked.append(" ".join(words))
        return self.answers[words[0]] if words[0] in self.answers else in_this_process(project, *words)

    def settle(self):
        """Looks until nothing runs and two looks in a row start nothing."""
        quiet = 0
        while quiet < 2:
            before = len(self.asked)
            self.watcher.look()
            until(lambda: not self.jobs.running() and not self.plans.running(self.made.project.repo))
            quiet = quiet + 1 if len(self.asked) == before and not self.watcher._working else 0
            self.time += carry_on.PULL


@pytest.fixture
def made(tmp_path, monkeypatch, capsys):
    return project_with_plan(tmp_path, monkeypatch, capsys)


@pytest.fixture
def single(tmp_path, monkeypatch, capsys):
    """A project without a plan, whose first task is approved."""
    made = CliProject(tmp_path, monkeypatch, capsys)
    assert made.factory("approve", "task", TASK).code == 0
    return made


def single_run(made):
    """A run started without waiting, as the route `startRun` does. Returns it."""
    assert made.factory("run", TASK, "--no-wait").code == 0
    return latest_run(made)


def in_a_session(made, **policy):
    with_policy(made, **{"approves": ["change", "plan-control"], **policy})
    words = ["--plan", PLAN] if "plan-change" in policy.get("approves", ()) else []
    assert made.factory("session", "open", *words).code == 0
    without_the_owner(made)
    return Server(made)


def phases(made):
    return [task["phase"] for task in made.factory("plan", "status", PLAN, "--json").json["data"]["tasks"]]


def latest_run(made):
    return made.records("workorder")[-1].data["run"]


# ---------------------------------------------------------------- W16: a plan

@pytest.mark.req("FR-182", "FR-191")
def test_a_plan_of_two_tasks_goes_from_the_click_to_its_end_with_only_the_two_approvals_of_the_owner(made):
    """Issue #139, W16 and W18: before, the approval changed nothing until a human started the plan again."""
    server = in_a_session(made)
    server.plans.start(made.project.repo, PLAN)                       # as the route `startPlan` does
    server.settle()
    assert phases(made)[0] == "ready_for_review" and server.asked == [f"plan run {PLAN}"]
    assert made.factory("approve", "change", latest_run(made), "--session").code == 0
    server.settle()
    assert phases(made) == ["merged", "ready_for_review"] and made.project.head("main") == made.remote_main()
    assert made.factory("approve", "change", latest_run(made), "--session").code == 0
    server.settle()
    assert phases(made) == ["merged", "merged"] and server.plans.answer(PLAN)["data"]["end"]["code"] == looks.FINISHED
    assert set(server.asked) == {f"plan run {PLAN}"} and len(server.asked) <= 4 and made.records("blocker") == []


@pytest.mark.req("FR-182")
def test_the_owner_may_merge_on_github_and_the_plan_goes_on_from_there(made):
    """Issue #139, W16 and W18: the local main follows the merge, and the second task starts."""
    server = in_a_session(made)
    server.plans.start(made.project.repo, PLAN)
    server.settle()
    pull = made.github.pulls[-1]
    made.github.merge_pull_request(pull["number"], pull["head"]["sha"])
    server.settle()
    assert phases(made) == ["merged", "ready_for_review"] and made.project.head("main") == made.remote_main()


@pytest.mark.req("FR-183", "FR-191")
def test_with_grade_1_the_plan_needs_no_hand_at_all(made):
    """Issue #139, W16."""
    server = in_a_session(made, approves=["change", "plan-change"])
    server.plans.start(made.project.repo, PLAN)
    server.settle()
    assert phases(made) == ["merged", "merged"] and server.asked == [f"plan run {PLAN}"]


@pytest.mark.req("FR-182", "FR-191")
def test_a_restarted_server_goes_on_with_a_plan_that_ran_and_leaves_one_that_never_did(made):
    """Issue #139, W16: from the records alone."""
    server = in_a_session(made)
    server.settle()
    assert server.asked == [] and phases(made) == [None, None]        # never started: it stays so
    assert made.factory("plan", "run", PLAN).code == 0
    assert made.factory("approve", "change", latest_run(made), "--session").code == 0
    again = Server(made)
    again.settle()
    assert phases(made) == ["merged", "ready_for_review"]


@pytest.mark.req("FR-182", "SR-006")
def test_a_paused_plan_stays_paused_until_the_owner_resumes_it(made):
    """Issue #139, W16: ADR-0019, point 3."""
    server = in_a_session(made)
    server.plans.start(made.project.repo, PLAN)
    server.settle()
    assert made.factory("plan", "pause", PLAN, "--reason", "I look at it first", "--session").code == 0
    assert made.factory("approve", "change", latest_run(made), "--session").code == 0
    before = list(server.asked)
    server.settle()
    assert server.asked == before and phases(made)[0] != "merged"
    Server(made).settle()
    assert phases(made)[0] != "merged"
    assert made.factory("plan", "resume", PLAN, "--session").code == 0
    server.settle()
    assert phases(made) == ["merged", "ready_for_review"]


@pytest.mark.req("FR-182", "SR-006")
def test_a_plan_with_an_undecided_blocker_waits_for_the_decision(tmp_path, monkeypatch, capsys):
    """Issue #139, W16."""
    made = project_with_plan(tmp_path, monkeypatch, capsys, verification="failed", attempts=1)
    server = in_a_session(made)
    server.plans.start(made.project.repo, PLAN)
    server.settle()
    (blocker,) = made.records("blocker")
    assert server.asked == [f"plan run {PLAN}"] and server.plans.answer(PLAN)["data"]["end"]["code"] == looks.BLOCKED
    assert made.records("decision") == [], blocker


@pytest.mark.req("FR-182")
def test_the_same_refusal_for_the_same_records_is_not_tried_again_until_something_changes(made):
    """Issue #139: a changed file keeps main back; the plan is not started every few seconds for it."""
    server = in_a_session(made)
    server.plans.start(made.project.repo, PLAN)
    server.settle()
    server.answers["pull"] = {"outcome": "refused", "data": {}, "next": None, "error": {"code": "main_dirty", "text": "notes.md is changed"}}
    server.settle()
    started = len(server.asked)
    server.time += 10_000
    server.settle()
    assert len(server.asked) == started <= 2 and server.said.count("notes.md is changed") == 1
    del server.answers["pull"]                                       # the owner put the file away: main follows, and it is tried
    server.time += 10_000
    server.settle()
    assert "main follows GitHub again" in server.said


# ---------------------------------------------------------------- W6: a single run

@pytest.mark.req("FR-060", "FR-191")
def test_a_run_started_without_waiting_is_collected_and_its_verification_recorded_without_a_click(single):
    """Issue #139, W6: before, a run from the browser stayed at its agent until somebody resumed it."""
    server = in_a_session(single)
    single_run(single)
    server.settle()
    assert server.asked == [f"resume {latest_run(single)}"]
    assert [e.data["result"] for e in single.records("evidence")] == ["passed"]
    (job,) = server.jobs._jobs.values()
    assert (job.operation, job.subject, job.state) == ("resumeRun", latest_run(single), "done")
    assert single.records("approval")[-1].data["covers"][0]["kind"] != "change"        # the change waits for the owner


@pytest.mark.req("FR-060", "IR-035")
def test_a_click_and_the_watcher_never_work_on_the_same_run_twice(single):
    """Issue #139: they share the jobs of the server."""
    server = in_a_session(single)
    single_run(single)
    ended = threading.Event()
    click = server.jobs.start("resumeRun", latest_run(single), lambda: ended.wait(30) and {"outcome": "done", "data": {}, "next": None, "error": None})
    server.watcher.look()
    assert server.asked == [] and server.jobs.running() == [click]
    ended.set()
    server.time += 31
    server.settle()
    assert server.asked == [f"resume {latest_run(single)}"]             # tried again after the first pause: the run is still open


@pytest.mark.req("FR-060", "FR-182")
def test_two_processes_never_follow_the_runs_of_a_project_at_the_same_time(made):
    """Issue #139: a terminal and the server, or two servers; the second is refused and nothing is written twice."""
    context = Context(config.load(type("Options", (), {"project": str(made.project.repo)})()))
    with alone.alone(context):
        for words in (["plan", "run", PLAN], ["run", TASK]):
            refused = made.factory(*words, "--json")
            assert refused.code == 1 and refused.json["error"]["code"] == "at_work", refused
    assert made.records("workorder") == []
    assert made.factory("plan", "run", PLAN).code == 0                # the lock ends with its holder


@pytest.mark.req("FR-060")
def test_the_lock_ends_with_the_process_that_held_it(made):
    """Issue #139: also a process that was killed; on Windows the byte lock of the C runtime does the same."""
    path = made.tmp / "state-of-the-lock"
    holder = subprocess.Popen([sys.executable, "-c", "import sys, time; from factory.application import alone\n"
                               "file = open(sys.argv[1], 'a+b'); alone._take(file); print('held', flush=True); time.sleep(60)", str(path)],
                              stdout=subprocess.PIPE, text=True)
    assert holder.stdout.readline().strip() == "held"
    with path.open("a+b") as file:
        with pytest.raises(OSError):
            alone._take(file)
        holder.kill()
        holder.wait()
        alone._take(file)


# ---------------------------------------------------------------- W11: a draft

@pytest.fixture
def drafting(made):
    made.drafting = FakeDraftPlatform(made.clock, made.remote)
    made.monkeypatch.setattr(seams, "draft_platform", lambda context: made.drafting)
    return made


@pytest.mark.req("FR-179")
def test_a_finished_drafting_job_nobody_followed_is_collected_and_none_is_started(drafting):
    """Issue #139, W11: the server was stopped while the job ran; its result waited on the platform."""
    server = in_a_session(drafting)
    apply = "factory.draft.apply_patch"
    with drafting.monkeypatch.context() as patch:
        patch.setattr(apply, lambda *arguments: (_ for _ in ()).throw(KeyboardInterrupt()))     # stopped before it was written
        drafting.factory("intent", NEW, INTENT)
    assert len(drafting.drafting.dispatches) == 1
    server.settle()
    assert server.asked == [f"intent {NEW} --collect"] and len(drafting.drafting.dispatches) == 1
    shown = drafting.project.git("show", f"draft/{NEW}:.factory/intents/{NEW}/questions.md")
    assert "Which members" in shown
    (job,) = server.jobs._jobs.values()
    assert job.operation == "continueDraft" and job.subject == f"{drafting.project.repo}/{NEW}"


@pytest.mark.req("FR-179")
def test_a_drafting_job_that_wrote_nothing_is_not_paid_for_again_by_the_server(drafting):
    """Issue #139, W11: a new job is the click of the owner."""
    server = in_a_session(drafting)
    drafting.drafting.fail_with = "the agent changed nothing"
    assert drafting.factory("intent", NEW, INTENT).code == 1
    server.settle()
    assert server.asked == [f"intent {NEW} --collect"] and len(drafting.drafting.dispatches) == 1
    assert any("the agent changed nothing" in line for line in server.said)


BOUND = carry_on.DRAFT_PAUSES[-1] + carry_on.TICK       # seconds a result may wait after a look that failed


def left_alone(made):
    """An intent whose drafting job ended on GitHub while nobody followed it."""
    with made.monkeypatch.context() as patch:
        patch.setattr("factory.draft.apply_patch", lambda *arguments: (_ for _ in ()).throw(KeyboardInterrupt()))
        made.factory("intent", NEW, INTENT)
    assert len(made.drafting.dispatches) == 1 and not questions_there(made)


def questions_there(made):
    return "questions.md" in made.project.git("ls-tree", "-r", "--name-only", f"draft/{NEW}")


def look_for(server, count):
    """So many looks, half a minute apart."""
    for _ in range(count):
        server.watcher.look()
        until(lambda: not server.jobs.running())
        server.time += 30


def seconds_until_collected(server, most=900):
    """How long the result waits when nobody clicks and the server looks at its pace."""
    begun = server.time
    while not questions_there(server.made):
        assert server.time - begun < most, "the result is never taken"
        server.watcher.look()
        until(lambda: not server.jobs.running())
        server.time += carry_on.TICK
    return server.time - begun


@pytest.mark.req("FR-179", "FR-191")
def test_issue_172_the_result_is_taken_at_once_when_the_click_that_followed_the_job_ends_without_it(drafting):
    """Issue #172 (V2): the pauses grew while the job of the click ran, and went on for minutes after it had ended."""
    server = in_a_session(drafting)
    left_alone(drafting)
    ended = threading.Event()
    lost = {"outcome": "environment", "data": {}, "next": None, "error": {"code": "core_not_answered", "text": "no answer within 1800 seconds"}}
    server.jobs.start("submitIntent", f"{drafting.project.repo}/{NEW}", lambda: ended.wait(60) and lost)
    for _ in range(60):
        server.watcher.look()
        server.time += 30
    assert server.asked == []
    ended.set()
    until(lambda: not server.jobs.running())
    assert seconds_until_collected(server) <= 2 * carry_on.TICK and server.asked == [f"intent {NEW} --collect"]


@pytest.mark.req("FR-179", "FR-191")
@pytest.mark.parametrize("failure", ["not listed yet", "push refused", "GitHub does not answer", "main cannot be followed"])
def test_issue_172_a_look_that_failed_delays_the_result_by_two_minutes_at_most(drafting, failure):
    """Issue #172 (V2): no branch moves here; before, the first two were never tried again, and nothing was while main was unreachable."""
    server = in_a_session(drafting)
    left_alone(drafting)
    with drafting.monkeypatch.context() as patch:
        if failure == "not listed yet":
            patch.setattr(drafting.drafting, "runs", lambda run_id: [])
        elif failure == "push refused":
            patch.setattr("factory.draft._push", lambda *arguments: (_ for _ in ()).throw(DraftError("the push was refused")))
        elif failure == "GitHub does not answer":
            patch.setattr(drafting.drafting, "runs", lambda run_id: (_ for _ in ()).throw(PlatformError("no answer")))
        else:
            server.answers["pull"] = {"outcome": "platform", "data": {}, "next": None, "error": {"code": "origin_unreachable", "text": "no answer"}}
            patch.setattr(drafting.drafting, "runs", lambda run_id: (_ for _ in ()).throw(PlatformError("no answer")))
        look_for(server, 30)
        assert not questions_there(drafting)
    assert seconds_until_collected(server) <= BOUND and len(drafting.drafting.dispatches) == 1


@pytest.mark.req("FR-191")
def test_issue_172_records_that_could_not_be_read_once_are_read_again(drafting):
    """Issue #172 (V2): when the first look after the start failed, the server never looked again until a branch moved."""
    server = in_a_session(drafting)
    left_alone(drafting)
    read, failed = server.watcher._read, []

    def once_unreadable(project, *words):
        if not failed:
            failed.append(words)
            return {"outcome": "environment", "data": {}, "next": None, "error": {"code": "file_held", "text": "another program holds a file"}}
        return read(project, *words)

    server.watcher._read = once_unreadable
    assert seconds_until_collected(server) <= carry_on.READ_AGAIN + 2 * carry_on.TICK


@pytest.mark.req("FR-179", "FR-191")
def test_issue_172_a_job_a_click_started_later_is_collected_too_and_none_is_started_by_the_server(drafting):
    """Issue #172 (V2): the first job wrote nothing, which was final; the click started a second one and did not live to its end."""
    server = in_a_session(drafting)
    drafting.drafting.fail_with = "the agent changed nothing"
    drafting.factory("intent", NEW, INTENT)
    server.settle()
    tried = len(server.asked)

    def click():
        with drafting.monkeypatch.context() as patch:
            patch.setattr("factory.draft.apply_patch", lambda *arguments: (_ for _ in ()).throw(DraftError("the push was refused")))
            return in_this_process(drafting.project.repo, "intent", NEW)

    server.jobs.start("continueDraft", f"{drafting.project.repo}/{NEW}", click)
    until(lambda: not server.jobs.running())
    assert len(drafting.drafting.dispatches) == 2 and not questions_there(drafting)
    assert seconds_until_collected(server) <= 2 * carry_on.TICK
    assert len(drafting.drafting.dispatches) == 2 and len(server.asked) == tried + 1


@pytest.mark.req("FR-179", "FR-182")
def test_issue_172_a_result_that_never_applies_is_not_asked_for_for_ever(drafting):
    """Issue #172 (V2): a refusal is tried as often as every other one, and no new job is started."""
    server = in_a_session(drafting)
    left_alone(drafting)
    drafting.monkeypatch.setattr("factory.draft.apply_patch", lambda *arguments: (_ for _ in ()).throw(DraftError("it does not apply")))
    look_for(server, 80)
    assert len(server.asked) == carry_on.TRIES + 1 and len(drafting.drafting.dispatches) == 1


# ---------------------------------------------------------------- the session, time, and the stop

@pytest.mark.req("SR-006", "IR-025")
def test_without_an_open_session_nothing_goes_on_and_github_is_not_asked(single):
    """Issue #139: the server stays reading only."""
    server = Server(single)
    single_run(single)
    pulls = []
    server.watcher._ask = lambda project, *words: pulls.append(words)
    for _ in range(3):
        server.watcher.look()
        server.time += 100
    assert server.asked == [] and pulls == []


@pytest.mark.req("SR-006", "SR-056")
@pytest.mark.parametrize("how", ["closed", "its time"])
def test_a_session_that_ends_meanwhile_ends_the_work_of_the_watcher(single, how):
    """Issue #139."""
    server = in_a_session(single)
    server.settle()
    if how == "closed":
        single.monkeypatch.setattr(seams, "stdin_is_terminal", lambda: True)
        assert single.factory("session", "close").code == 0
    else:
        single.clock.advance(13 * 60)
    single_run(single)
    server.settle()
    assert server.asked == []


@pytest.mark.req("FR-182")
def test_what_can_pass_by_itself_is_tried_again_after_growing_pauses_and_not_for_ever(single):
    """Issue #139: bounded retries."""
    server = in_a_session(single)
    single_run(single)
    server.answers["resume"] = {"outcome": "refused", "data": {}, "next": None, "error": {"code": "at_work", "text": "a terminal follows it"}}
    tried_at = []
    for _ in range(3000):
        before = len(server.asked)
        server.watcher.look()
        until(lambda: not server.jobs.running())
        if len(server.asked) > before:
            tried_at.append(server.time)
        server.time += carry_on.TICK
    pauses = [later - earlier for earlier, later in zip(tried_at, tried_at[1:])]
    assert len(tried_at) == carry_on.TRIES + 1 and pauses == sorted(pauses) and pauses[0] <= 40 and pauses[-1] >= 600
    assert server.said.count(f"{latest_run(single)}: a terminal follows it") == 1


@pytest.mark.req("IR-025")
def test_github_is_looked_at_every_thirty_seconds_at_most_and_less_often_while_it_does_not_answer(made):
    """Issue #139: the rate limit of GitHub, and the cost of a process on Windows."""
    server = in_a_session(made)
    pulled = []

    def ask(project, *words):
        pulled.append(server.time)
        return {"outcome": "platform", "data": {}, "next": None, "error": {"code": "origin_unreachable", "text": "no answer"}} if len(pulled) > 3 else \
            {"outcome": "nothing_to_do", "data": {}, "next": None, "error": None}

    server.watcher._ask = ask
    for _ in range(200):
        server.watcher.look()
        server.time += carry_on.TICK
    pauses = [later - earlier for earlier, later in zip(pulled, pulled[1:])]
    assert min(pauses) >= 30 and pauses[:3] == [30, 30, 30] and pauses[-1] > 100 and server.said.count("no answer") == 1


@pytest.mark.req("FR-191")
def test_the_stop_ends_the_watcher_first_and_nothing_starts_after_it(single, monkeypatch):
    """Issue #139: also while a step runs; its process is ended and the records keep what they have."""
    started, ended = [], threading.Event()

    class Process:
        returncode = 1

        def __init__(self, words, **options):
            assert "FACTORY_HUMAN_KEY" not in options["env"] and options["stdin"] == subprocess.DEVNULL and "shell" not in options
            started.append(words[3:5])

        def communicate(self, timeout=None):
            assert ended.wait(30)
            return "", ""

        def terminate(self):
            ended.set()

    in_a_session(single)
    single_run(single)
    monkeypatch.setattr(carry_on, "subprocess", SimpleNamespace(**{**vars(subprocess), "Popen": Process}))
    monkeypatch.setattr(carry_on, "TICK", 0.01)
    plans, running = PlanService(start_process=CoreInThread), jobs.Jobs()
    watchers = carry_on.Watchers([single.project.repo], plans, running, lambda text: None)
    until(lambda: started)
    watchers.stop()
    assert ended.is_set() and not any(thread.is_alive() for thread in watchers._threads)
    count = len(started)
    assert watchers._core.ask(single.project.repo, "pull")["error"]["code"] == "core_not_answered" and len(started) == count


@pytest.mark.req("FR-195")
def test_the_real_process_of_the_core_understands_the_words_of_the_watcher(made):
    """Issue #139: one start of the real command line; what it answers depends on the checkout of the factory."""
    core = carry_on.Core()
    assert core.ask(made.project.repo, "pull")["command"] == "pull"
    assert core.ask(made.project.repo, "intent", NEW, "--collect")["command"] == "intent"


@pytest.mark.req("FR-191")
def test_no_plan_starts_once_the_service_stops(made):
    """Issue #139: a watcher or a click that comes too late starts nothing beside the pause."""
    plans = PlanService(start_process=CoreInThread)
    plans.stop(wait=0)
    with pytest.raises(plans_service.PlanRefused):
        plans.start(made.project.repo, PLAN)


@pytest.mark.req("SR-006", "SR-055")
def test_the_watcher_knows_no_words_that_approve_decide_resume_a_plan_or_merge():
    """Issue #139: the only commands it can start."""
    words = {" ".join(word for word in action.without_click if "{" not in word) for action in carry_on.ACTIONS.values()}
    assert words == {"resume", "intent --collect"}
    source = (carry_on.Path(carry_on.__file__)).read_text(encoding="utf-8")
    assert not [word for word in ('"approve"', '"decide"', '"merge"', '"pause"', '"--session"') if word in source]


@pytest.mark.req("SR-006")
def test_the_rule_reads_only(made):
    """Issue #139: the operation behind it writes no record and moves no branch."""
    in_a_session(made)
    before = made.project.head("factory-records")
    context = Context(config.load(type("Options", (), {"project": str(made.project.repo)})()), reading=True)
    steps = rule.carry_on(context).data["steps"]
    assert [(step["kind"], step["ran"]) for step in steps] == [("plan", False)]
    assert made.project.head("factory-records") == before
