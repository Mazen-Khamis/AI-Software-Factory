"""Tests of the recorded reason of every stop of a plan or a run (issue #151; ADR-0024).

A project here is the temporary one of the command line tests. `accepted` is one to which the gate that knows the record
`stop` was shipped; `made` has the gate of v0.4.0 still. Nothing here calls GitHub or a model.
"""

import os
import subprocess
import sys
import time

import pytest
import yaml

from factory import local_cache, shell
from factory.application import alone, config, default_branch, plan as planning, plan_run as looks, plan_work, stops
from factory.application.context import Context
from factory.center import export
from factory.center.adapters import run_command
from factory.cli.output import said
from factory.records_branch import RecordsInvalid, WriteRefused
from factory.runs import Refused as StartRefused
from helpers import stop_gate
from helpers.cli_project import CliProject, REPO
from helpers.records_project import fixture
from helpers.task_project import OTHER_TASK, TASK
from test_carry_on import in_a_session, Server
from test_default_branch import merged_on_github, NOTES
from test_merge_rule import ForCopy
from test_merge_rule_grades import decide, forged_record, graded_project, new_id, OTHER_PLAN
from test_plan_halts import HOLDS, once
from test_plan_run import PLAN, project_with_plan

TOKEN = "ghp_" + "a1B2c3D4" * 4


@pytest.fixture
def made(tmp_path, monkeypatch, capsys):
    stop_gate.before(monkeypatch)
    return project_with_plan(tmp_path, monkeypatch, capsys)


@pytest.fixture
def accepted(tmp_path, monkeypatch, capsys):
    return project_with_plan(tmp_path, monkeypatch, capsys)


def context_of(made):
    return Context(config.load(type("Options", (), {"project": str(made.project.repo), "repo": REPO})()))


def last(made, subject=PLAN):
    """What `plan status` says of a plan, and `workflow` of a task."""
    if subject == PLAN:
        return made.factory("plan", "status", PLAN, "--json").json["data"]["last_stop"]
    if subject == OTHER_PLAN:                              # it is not on main, where `plan status` reads it
        context = context_of(made)
        return stops.last(context, subject, context.read())
    data = made.factory("workflow", "--json").json["data"]
    return next(task["last_stop"] for requirement in data["requirements"] for task in requirement["tasks"] if task["id"] == subject)


def on_the_page(made):
    """What the resource `plans` of the command center says of the plan."""
    (plan,) = run_command(made.project.repo, "plan", "list")["data"]["plans"]
    return plan["last_stop"]


def plan_run(made):
    return made.factory("plan", "run", PLAN, "--json").json


def shown_code(answer):
    """The code the command answered with: of the end of the plan, or of the error that kept it from one."""
    return (answer["data"].get("end") or answer["error"])["code"]


# ---------------------------------------------------------------- the ways a plan can end

def finished(made):
    for _ in (TASK, OTHER_TASK):
        assert made.factory("approve", "change", plan_run(made)["data"]["started"][-1]).code == 0


def paused(made):
    assert made.factory("plan", "pause", PLAN, "--reason", "I look at it first").code == 0


def blocked(made):
    made.github.protection = None                         # the start is refused with the blocker `rule_missing`


def over_budget(made):
    used = {"minutes": 9999, "cost_usd": None, "runs": 1, "open_runs": 0, "role_runs": 0}
    made.monkeypatch.setattr("factory.plan.used_budget", lambda *arguments: used)


def start_refused(made):
    refusal = StartRefused(reasons=("another run executes on this project",))
    made.monkeypatch.setattr("factory.runs.RunController.start_task", lambda *arguments: refusal)


def role_key_missing(made):
    def refuse(context, plan, adapter):
        raise plan_work.Environment("role_credential_missing", "the Reviewer cannot run: FACTORY_REVIEWER_KEY is not set",
                                    plan_work.action("set the variable, then run the same command again"))
    made.monkeypatch.setattr(plan_work, "_role_credentials_present", refuse)


def recording_key_missing(made):
    made.monkeypatch.delenv("FACTORY_RECORDING_KEY")


def main_behind(made):
    merged_on_github(made)                                # `plan run` follows it, and goes on to its end


def main_ahead(made):
    made.project.commit("main", {"notes.md": b"only here\n"})


def main_diverged(made):
    merged_on_github(made)
    main_ahead(made)


def main_dirty(made):
    made.project.git("checkout", "--quiet", "-f", "main")
    merged_on_github(made)
    (made.project.repo / NOTES).parent.mkdir(parents=True, exist_ok=True)
    (made.project.repo / NOTES).write_bytes(b"mine\n")


def main_held(made):
    """Windows: another program holds a file the move would replace."""
    made.project.commit("main", {NOTES: b"first\n"})
    made.project.git("push", "--quiet", "origin", "main")
    made.project.git("checkout", "--quiet", "-f", "main")
    merged_on_github(made, {NOTES: b"second\n"})
    rename = os.rename

    def held(source, target):
        if str(source).endswith("notes.py"):
            raise PermissionError(13, "The process cannot access the file because it is being used by another process")
        rename(source, target)
    made.monkeypatch.setattr(default_branch.os, "rename", held)


def origin_unreachable(made):
    made.project.git("remote", "set-url", "origin", str(made.tmp / "nowhere.git"))


def github_unreachable(made):
    def silent(*arguments, **options):
        raise ConnectionError(f"no route to the host; asked with {TOKEN}")
    made.monkeypatch.setattr(plan_work._Work, "_follow_runs", silent)


def unexpected(made):
    def breaks(*arguments, **options):
        raise TypeError(f"cannot read {made.project.repo / 'plans'} with {TOKEN}")
    made.monkeypatch.setattr(plan_work._Work, "_look_once", breaks)


def interrupted(made):
    def ctrl_c(*arguments, **options):
        raise KeyboardInterrupt
    made.monkeypatch.setattr(plan_work._Work, "_look_once", ctrl_c)


ENDS = [(finished, looks.FINISHED), (lambda made: None, looks.APPROVAL), (paused, looks.PAUSED), (blocked, looks.BLOCKED),
        (over_budget, looks.BUDGET), (start_refused, looks.START_REFUSED), (role_key_missing, "role_credential_missing"),
        (main_behind, looks.APPROVAL), (main_ahead, default_branch.AHEAD), (main_diverged, default_branch.DIVERGED),
        (main_dirty, default_branch.DIRTY), (main_held, default_branch.HELD), (origin_unreachable, default_branch.UNREACHABLE), (github_unreachable, "github_unreachable"),
        (unexpected, "unexpected_error"), (interrupted, stops.INTERRUPTED)]


@pytest.mark.req("FR-182", "SR-024")
@pytest.mark.parametrize("prepare, code", ENDS, ids=[f"{prepare.__name__}-{code}" for prepare, code in ENDS])
def test_every_way_a_plan_run_ends_leaves_a_signed_record_with_the_reason_and_the_next_step(accepted, prepare, code):
    """Issue #151: before, only the terminal or the job of the server knew the reason."""
    prepare(accepted)
    answer = plan_run(accepted)
    assert shown_code(answer) == code, answer
    record = accepted.records("stop")[-1]
    assert record.data["plan"] == PLAN and record.data["code"] == code and record.signer == "factory@role-factory"
    assert record.data["text"] and (record.data.get("next") or code == looks.FINISHED), record.data
    told = last(accepted)
    assert told["code"] == code and told["record"] == record.id and told["text"], told
    assert on_the_page(accepted) == told
    assert said(f"stopped last: {told['at']}, {code}: ") in accepted.factory("plan", "status", PLAN).out


@pytest.mark.req("FR-182")
@pytest.mark.parametrize("prepare, code", ENDS, ids=[f"{prepare.__name__}-{code}" for prepare, code in ENDS])
def test_a_project_with_the_gate_of_before_keeps_the_reason_as_a_note_and_gets_no_record(made, prepare, code):
    """Issue #151: that gate refuses every merge of a branch that holds a kind it does not know."""
    prepare(made)
    assert shown_code(plan_run(made)) == code
    assert made.records("stop") == [] and last(made)["code"] == code and last(made)["record"] is None


@pytest.mark.req("FR-182")
@pytest.mark.parametrize("hold, code", [HOLDS[0], HOLDS[2]], ids=["pause", "budget"])
def test_a_hold_that_comes_during_a_look_is_recorded_like_every_other(accepted, hold, code):
    """Issue #151, with the halts of issue #139."""
    once(accepted, default_branch, "bring", hold, after=True)
    assert shown_code(plan_run(accepted)) == code == last(accepted)["code"] == accepted.records("stop")[-1].data["code"]


@pytest.mark.req("FR-182")
def test_without_the_recording_key_the_reason_is_noted_and_nothing_is_signed(accepted):
    """Issue #151: a refusal before the key."""
    recording_key_missing(accepted)
    answer = plan_run(accepted)
    assert answer["outcome"] == "environment" and last(accepted)["code"] == answer["error"]["code"]
    assert accepted.records("stop") == [] and last(accepted)["next_step"]


@pytest.mark.req("FR-182")
def test_a_plan_that_is_not_on_main_says_so(accepted):
    """Issue #151: the local main may be behind the merge of the plan."""
    refused = accepted.factory("plan", "run", OTHER_PLAN, "--json").json
    assert last(accepted, OTHER_PLAN)["code"] == refused["error"]["code"] == accepted.records("stop")[-1].data["code"]


@pytest.mark.req("FR-182")
def test_a_plan_another_process_follows_notes_it_and_the_end_of_that_process_replaces_it(accepted):
    """Issue #151: nothing of the plan stopped, so no record says so."""
    context = context_of(accepted)
    with stops.recorded(context, PLAN, f"plan run {PLAN}") as following:
        with following.alone():
            assert shown_code(plan_run(accepted)) == "at_work" == last(accepted)["code"]
            assert accepted.records("stop") == []
            following.ended(looks.End(looks.WAITS, "waits"))
    assert last(accepted)["code"] == looks.WAITS


# ---------------------------------------------------------------- a killed process

HOLDER = """import sys, time
from factory.application import config, stops
from factory.application.context import Context
context = Context(config.load(type("Options", (), {"project": sys.argv[1], "repo": "owner/trusscalc"})()))
with stops.recorded(context, sys.argv[2], sys.argv[3]) as following:
    with following.alone():
        print("begun", flush=True)
        time.sleep(120)
"""


def killed(made, subject, again):
    holder = subprocess.Popen([sys.executable, "-c", HOLDER, str(made.project.repo), subject, again], stdout=subprocess.PIPE, text=True)
    assert holder.stdout.readline().strip() == "begun"
    while_it_ran = last(made, subject)
    holder.kill()
    holder.wait()
    return while_it_ran


@pytest.mark.req("FR-182")
def test_a_killed_process_is_told_by_whoever_reads_and_recorded_by_the_next_that_starts(accepted):
    """Issue #151: the first start of a plan from the browser left no run and no answer."""
    assert killed(accepted, PLAN, f"plan run {PLAN}") is None                 # while it runs nothing stopped
    told = last(accepted)
    assert told["code"] == stops.DIED and "ended without an answer" in told["text"] and f"plan run {PLAN}" in told["next_step"]
    assert accepted.records("stop") == [], "reading writes nothing"
    plan_run(accepted)
    assert [r.data["code"] for r in accepted.records("stop")] == [stops.DIED, looks.APPROVAL] and last(accepted)["code"] == looks.APPROVAL


@pytest.mark.req("FR-182")
def test_the_death_of_one_plan_is_not_hidden_by_the_work_on_another(accepted):
    """Issue #151: one process works on a project at a time, so the next one writes down what the one before began."""
    killed(accepted, OTHER_PLAN, f"plan run {OTHER_PLAN}")
    plan_run(accepted)
    assert last(accepted, OTHER_PLAN)["code"] == stops.DIED and last(accepted)["code"] == looks.APPROVAL


# ---------------------------------------------------------------- the text

@pytest.mark.req("SR-024")
@pytest.mark.parametrize("prepare", [github_unreachable, unexpected, origin_unreachable])
def test_no_reason_holds_a_secret_and_no_record_a_place_on_this_machine(accepted, prepare):
    """Issue #151."""
    prepare(accepted)
    accepted.factory("plan", "run", PLAN, "--project", accepted.project.repo)
    record, note = accepted.records("stop")[-1].data, last(accepted)
    for text in (record["text"], record["next"], note["text"], note["next_step"]):
        assert TOKEN not in text
    for text in (record["text"], record["next"]):
        assert str(accepted.tmp) not in text and "--project" not in text, record


@pytest.mark.req("SR-024")
@pytest.mark.parametrize("name", ["hidden & hidden", "hidden%TEMP%hidden", "hidden $x it's hidden"])
def test_the_record_of_a_stop_names_no_folder_a_shell_writes_in_another_form(accepted, monkeypatch, name):
    """Issue #154: the record is signed and pushed; a folder with a sign of cmd or PowerShell stands in its command in another form."""
    monkeypatch.setattr(shell, "WINDOWS", True)
    folder = accepted.tmp / name
    monkeypatch.chdir(accepted.tmp)
    main_ahead(accepted)
    accepted.project.repo.rename(folder)
    accepted.factory("plan", "run", PLAN, "--project", folder)
    folder.rename(accepted.project.repo)
    record = accepted.records("stop")[-1].data
    assert "hidden" not in record["text"] + record["next"] \
        and record["next"] == "git log --oneline origin/main..main", record


# ---------------------------------------------------------------- no flood, no loop

@pytest.mark.req("FR-182")
def test_the_same_reason_in_the_same_state_is_recorded_once_and_again_after_a_change(accepted):
    """Issue #151: the watcher of the server tries again."""
    main_ahead(accepted)
    for _ in range(3):
        plan_run(accepted)
    assert len(accepted.records("stop")) == 1
    accepted.project.commit("main", {"notes.md": b"only here, again\n"})
    plan_run(accepted)
    assert len(accepted.records("stop")) == 2


@pytest.mark.req("FR-182")
def test_the_record_of_a_stop_does_not_change_the_state_of_the_plan(accepted):
    """Issue #151: the watcher starts a plan again when this word changes."""
    first = plan_run(accepted)["data"]["state"]
    count = len(accepted.records("stop"))
    context = context_of(accepted)
    plan = plan_work.plan_module.read_plan(context.project, context.head, PLAN)
    assert count == 1 and looks.look(context.project, context.read(), context.head, plan).state(context.head) == first


@pytest.mark.req("FR-182", "FR-191")
@pytest.mark.parametrize("prepare", [lambda made: None, main_ahead, unexpected])
def test_the_watcher_of_the_server_does_not_run_for_ever_on_the_records_of_its_own_stops(accepted, prepare):
    """Issue #151."""
    server = in_a_session(accepted)
    prepare(accepted)
    server.plans.start(accepted.project.repo, PLAN)
    server.settle()
    asked, recorded = len(server.asked), len(accepted.records("stop"))
    for _ in range(5):
        server.time += 10_000
        server.settle()
    assert asked <= 2 and recorded == 1
    assert len(server.asked) == asked and len(accepted.records("stop")) == recorded
    assert isinstance(server, Server)


@pytest.mark.req("FR-182", "DR-027")
def test_a_record_that_could_not_be_pushed_stays_and_goes_out_with_the_next(accepted):
    """Issue #151: no network."""
    address = accepted.project.git("remote", "get-url", "origin")
    origin_unreachable(accepted)
    plan_run(accepted)
    accepted.project.git("remote", "set-url", "origin", address)
    (stop,) = accepted.records("stop")
    there = lambda: subprocess.run(["git", "-C", str(accepted.remote), "log", "--format=%s", "factory-records"],        # noqa: E731
                                   capture_output=True, text=True, check=True).stdout
    assert stop.id not in there()
    plan_run(accepted)
    assert stop.id in there()


@pytest.mark.req("FR-182")
@pytest.mark.parametrize("prepare, code, outcome", [(unexpected, "unexpected_error", 3), (lambda made: None, looks.APPROVAL, 0)])
def test_a_stop_that_cannot_be_recorded_changes_no_end_and_is_said(accepted, monkeypatch, prepare, code, outcome):
    """Issue #151: the note stays, and the command answers with its own end."""
    prepare(accepted)
    monkeypatch.setattr(stops, "_write", lambda *arguments: (_ for _ in ()).throw(WriteRefused(f"the branch changed {TOKEN}")))
    answer = accepted.factory("plan", "run", PLAN, "--json")
    assert shown_code(answer.json) == code == last(accepted)["code"] and answer.code == outcome, answer
    assert "the reason of the stop is kept on this machine only for now: the branch changed" in answer.err and TOKEN not in answer.err
    assert accepted.records("stop") == [] and last(accepted)["record"] is None


@pytest.mark.req("FR-182")
def test_a_state_folder_that_windows_holds_hides_no_reason(accepted, monkeypatch):
    """Issue #151: the note is lost, the record is not."""
    monkeypatch.setattr(local_cache.os, "replace", lambda *names: (_ for _ in ()).throw(PermissionError(13, "in use")))
    main_ahead(accepted)
    context = context_of(accepted)
    stops.Following(context, lambda: PLAN, "").ended(looks.End("waits", "text"))
    assert stops.last(context, PLAN, context.read()) is None


# ---------------------------------------------------------------- a single run

@pytest.fixture
def single(tmp_path, monkeypatch, capsys):
    return CliProject(tmp_path, monkeypatch, capsys)


@pytest.mark.req("FR-060")
def test_a_refused_start_of_a_single_run_is_recorded_until_the_task_goes_on(single):
    """Issue #151."""
    refused = single.factory("run", TASK, "--json").json
    (stop,) = single.records("stop")
    assert refused["error"]["code"] == "not_approved" == stop.data["code"] == last(single, TASK)["code"] and stop.data["task"] == TASK
    assert last(single, TASK)["next_step"].startswith(f"factory approve task {TASK}")
    single.clock.advance(2)
    single.to_evidence()
    assert last(single, TASK) is None and len(single.records("stop")) == 1      # the evidence says how the run ended


@pytest.mark.req("FR-060", "FR-066")
def test_a_start_that_wrote_a_blocker_has_its_reason_there(single):
    """Issue #151: one reason, one record."""
    assert single.factory("approve", "task", TASK).code == 0
    single.github.protection = None
    assert single.factory("run", TASK).code == 1
    assert len(single.records("blocker")) == 1 and single.records("stop") == [] and last(single, TASK) is None


@pytest.mark.req("FR-060")
@pytest.mark.parametrize("words", [("resume",), ("verify",)])
def test_a_resume_that_fails_is_recorded_for_the_task_of_its_run(single, monkeypatch, words):
    """Issue #151."""
    assert single.factory("approve", "task", TASK).code == 0 and single.factory("run", TASK, "--no-wait").code == 0
    monkeypatch.setattr("factory.application.task._follow", lambda *a, **o: (_ for _ in ()).throw(ConnectionError("no answer")))
    single.clock.advance(2)
    assert single.factory(*words, single.run_id()).code == 4
    assert last(single, TASK)["code"] == "github_error" == single.records("stop")[-1].data["code"]


@pytest.mark.req("FR-060")
def test_a_killed_resume_is_told_for_its_task(single):
    """Issue #151: the run is still open, so the next step is to resume it."""
    assert single.factory("approve", "task", TASK).code == 0 and single.factory("run", TASK, "--no-wait").code == 0
    killed(single, TASK, f"resume {single.run_id()}")
    assert last(single, TASK)["code"] == stops.DIED and f"resume {single.run_id()}" in last(single, TASK)["next_step"]


# ---------------------------------------------------------------- what every reader shows

@pytest.mark.req("FR-166", "FR-182")
def test_the_public_view_carries_a_recorded_stop_without_its_next_step_and_never_a_note(accepted):
    """Issue #151: a note belongs to this machine."""
    def shown():
        context = context_of(accepted)
        made = export.answers(context.project, context.read(), planning.plans_data(context, context.read()))
        return next(answer for name, answer in made.items() if name.endswith("/plans"))["data"]["plans"][0]["last_stop"]
    main_ahead(accepted)
    plan_run(accepted)
    assert shown()["code"] == default_branch.AHEAD and shown()["next_step"] is None
    accepted.clock.advance(2)
    recording_key_missing(accepted)
    plan_run(accepted)
    assert last(accepted)["record"] is None and shown()["code"] == default_branch.AHEAD


@pytest.mark.req("FR-146", "FR-182")
def test_a_refused_first_start_is_shown_beside_the_state_never_started_also_with_the_gate_of_before(made):
    """Issue #151, the defect of VR-022: the first start left no run and no answer."""
    role_key_missing(made)
    plan_run(made)
    data = made.factory("plan", "status", PLAN, "--json").json["data"]
    assert data["state"]["code"] == "not_started" and data["last_stop"]["code"] == "role_credential_missing"
    assert data["last_stop"]["next_step"] and "role_credential_missing: " in made.factory("plan", "status", PLAN).out


@pytest.mark.req("FR-146", "FR-149")
def test_a_recorded_stop_is_an_event_and_the_reason_a_plan_waits_to_be_run(accepted):
    """Issue #151."""
    main_ahead(accepted)
    plan_run(accepted)
    (item,) = accepted.factory("inbox", "--json").json["data"]["items"]
    assert item["kind"] == "run_plan" and "it stopped last: the local main has 1 commit" in item["reason"]
    event = accepted.factory("overview", "--json").json["data"]["activity"]["events"][-1]
    assert (event["kind"], event["text"]) == ("stop", f"stopped: {default_branch.AHEAD}")


# ---------------------------------------------------------------- the rule for a merge

def with_stop(made, parent, key=None, number=33):
    data = {**yaml.safe_load(fixture("stop.yaml")), "id": new_id("STP", number)}
    return forged_record(made, f"stops/{data['id']}.yaml", data, key or made.project.factory, parent)


def judged(made, rule, records_ref):
    """What this gate decides on these records."""
    decision = rule.check_merge(made.project.repo, made.project.repo, made.head, made.tmp / "signers-for-the-rule", ForCopy(made.github),
                                pull_request=made.pull, records_ref=records_ref, trusted_ref=made.project.main, now=int(time.time()))
    return decision.passed, decision.reasons


@pytest.mark.req("SR-052", "SR-024")
def test_the_gate_of_before_refuses_every_merge_of_a_branch_with_a_kind_it_does_not_know_and_ignores_an_unknown_field(tmp_path, monkeypatch, capsys):
    """Issue #151, the first question: this is why the record is written only where the gate knows it."""
    made = graded_project(tmp_path, monkeypatch, capsys)
    assert decide(made, made.approval.commit).passed
    old = stop_gate.module(stop_gate.OLD)
    passed, reasons = judged(made, old, with_stop(made, made.approval.commit))
    assert not passed and "which is not the path of a record" in reasons[0]
    control = {**yaml.safe_load(fixture("plan-control.yaml")), "id": new_id("PLC", 34), "action": "resume", "why_it_ended": "waits"}
    passed, _ = judged(made, old, forged_record(made, f"plan-controls/{control['id']}.yaml", control, made.project.factory, made.approval.commit))
    assert passed


@pytest.mark.req("SR-052", "FR-033")
def test_the_gate_that_knows_the_kind_decides_the_same_with_and_without_a_stop(tmp_path, monkeypatch, capsys):
    """Issue #151: a stop is no approval and no decision."""
    made = graded_project(tmp_path, monkeypatch, capsys)
    decide(made, made.approval.commit)
    new, old = stop_gate.module(stop_gate.NEW), stop_gate.module(stop_gate.OLD)
    for approved in (True, False):
        base = made.approval.commit if approved else made.before
        assert judged(made, new, with_stop(made, base)) == judged(made, new, base) == judged(made, old, base), approved
        assert judged(made, new, base)[0] is approved
    forged = judged(made, new, with_stop(made, made.approval.commit, key=made.session_key))
    assert not forged[0] and "must be signed with a key of role factory" in forged[1][0]


@pytest.mark.req("SR-052")
def test_the_gate_lets_the_change_pass_with_the_stops_the_core_wrote_itself(tmp_path, monkeypatch, capsys):
    """Issue #151: the shipped gate and the rule of the core, on a branch with the stop of the plan of the change."""
    made = graded_project(tmp_path, monkeypatch, capsys)
    assert made.records("stop") and decide(made, made.project.head("factory-records")).passed


@pytest.mark.req("SR-052")
def test_after_the_stops_of_a_project_with_the_gate_of_before_that_gate_still_lets_the_change_pass(tmp_path, monkeypatch, capsys):
    """Issue #151: the gate of v0.4.0 on the records branch the core of this version wrote."""
    stop_gate.before(monkeypatch)
    made = graded_project(tmp_path, monkeypatch, capsys)
    decide(made, made.approval.commit)
    head = made.project.head("factory-records")
    assert last_code_of(made) and judged(made, stop_gate.module(stop_gate.OLD), head)[0]


def last_code_of(made):
    notes = list((made.tmp / "state").rglob(f"stop-{PLAN}.json"))
    return len(notes) == 1 and "code" in notes[0].read_text(encoding="utf-8")


@pytest.mark.req("SR-024")
def test_no_record_is_written_while_the_gate_on_origin_is_the_one_of_before(accepted):
    """Issue #151: a shipping that is only committed here changes nothing on GitHub yet."""
    context, new = context_of(accepted), accepted.project.git("rev-parse", "main").strip()
    accepted.project.commit("main", {stop_gate.GATE: stop_gate.OLD.encode()})
    old = accepted.project.git("rev-parse", "main").strip()
    for here, there, takes in ((new, new, True), (new, old, False), (old, new, False)):
        accepted.project.git("update-ref", "refs/heads/main", here)
        accepted.project.git("update-ref", "refs/remotes/origin/main", there)
        assert stops.gate_takes_stops(context) is takes, (here, there)


@pytest.mark.req("SR-024", "SR-052")
def test_before_the_gate_is_shipped_a_refused_start_leaves_nothing_that_gate_does_not_know(accepted):
    """Issue #151: this core and a project with the gate of v0.4.0, between the merge and `factory ship`."""
    accepted.project.commit("main", {stop_gate.GATE: stop_gate.OLD.encode()})
    accepted.project.git("push", "--quiet", "origin", "main")
    assert shown_code(plan_run(accepted)) == looks.BLOCKED == last(accepted)["code"] and last(accepted)["record"] is None
    (blocker,) = accepted.records("blocker")
    assert f"{stop_gate.GATE} on main is not the version the factory ships" in blocker.data["reason"]["text"]
    signers = accepted.tmp / "signers-of-the-old-gate"
    signers.write_text(accepted.project.git("show", "main:.factory/allowed_signers"), encoding="utf-8", newline="\n")
    known = stop_gate.module(stop_gate.OLD).read_records(accepted.project.repo, accepted.project.head("factory-records"), signers,
                                                         ("owner@role-human",), int(time.time()))
    assert blocker.id in [record.id for record in known] and accepted.records("stop") == []


@pytest.mark.req("SR-024")
def test_a_stop_is_written_with_the_recording_key_only(accepted):
    """Issue #151."""
    source = accepted.project.source("stop.yaml")
    with pytest.raises(WriteRefused, match="recording key"):
        accepted.project.records.write_record(source, "stops/STP-20261226T090000Z-6a7b8c.yaml", accepted.project.human)
    accepted.project.add("stop.yaml", accepted.project.human)
    with pytest.raises(RecordsInvalid, match="role factory"):
        accepted.project.read()


@pytest.mark.support
def test_a_lock_that_a_reader_holds_for_a_moment_is_taken_all_the_same(made, monkeypatch):
    context, tries, take = context_of(made), [], alone._take

    def busy_once(file):
        tries.append(file)
        if len(tries) == 1:
            raise OSError("held for a moment")
        take(file)

    monkeypatch.setattr(alone, "_take", busy_once)
    with alone.alone(context):
        assert len(tries) == 2
