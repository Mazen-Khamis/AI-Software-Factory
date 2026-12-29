"""Tests of graded approvals in the gate, and of what is never automated (SR-052; RC-015, ADR-0019, proposed).

The module `factory.merge_rule` and its shipped copy, the gate script, decide
the same way on the records of a project in which the core approved a routine
change of a plan task with the session key (grade 1). Forged records are
added as sibling commits with the keys that exist: what someone who holds the
session key, the recording key or the human key could write. AT-8 of ADR-0019,
then one test per item of "What is never automated" (ADR-0019, decision 6):
each proves that the core refuses and that the gate does not count it, under
a policy that allows a session everything a policy can allow.
"""

import shutil
import subprocess
import time

import pytest
import yaml

from factory import grades, merge_rule
from factory import session as session_module
from factory.cli import commands
from factory.application import seams, views
from factory.merge import ChangeRefused
from factory.records import RecordError
from factory.records_branch import WriteRefused
from helpers.records_project import fixture
from helpers.task_project import OTHER_TASK, TASK
from test_grades import graded_approvals, with_policy
from test_merge_rule import ForCopy, gate
from test_plan_run import PLAN, project_with_plan

OTHER_PLAN = "PLN-20261213T110000Z-9f8e7d"
STATE_FILES = (".factory/policy.yaml", ".factory/frame.yaml", ".factory/allowed_signers")


def new_id(kind, number):
    return f"{kind}-20261213T15{number:02d}00Z-{number:06x}"


def graded_project(tmp_path, monkeypatch, capsys, **how):
    """A plan task approved with grade 1 by the core inside a session for the plan; GitHub refused the merge, so the change is open."""
    made = project_with_plan(tmp_path, monkeypatch, capsys, **how)
    with_policy(made)
    assert made.factory("session", "open", "--plan", PLAN).code == 0
    made.github.merge_error = "the test lets GitHub refuse the merge"
    data = made.factory("plan", "run", PLAN, "--json").json["data"]
    assert len(data["approved"]) == 1 and data["merged"] == [], data
    (made.approval,) = graded_approvals(made)
    made.head = made.approval.data["covers"][0]["commit"]
    made.before = made.project.git("rev-parse", f"{made.approval.commit}^").strip()
    made.pull = next(p["number"] for p in made.github.pulls if p["head"]["sha"] == made.head)
    made.session_key = session_module.key_file(made.project.repo)
    made.now = int(time.time())
    return made


def decide(made, records_ref, *, now=None, head=None):
    """The decision of the module and of the gate script on these records; both must say the same."""
    signers = made.tmp / "signers-for-the-rule"
    signers.write_bytes(subprocess.run(["git", "-C", str(made.project.repo), "show", f"{made.project.main}:.factory/allowed_signers"],
                                       capture_output=True, check=True).stdout)
    decisions = []
    for module, github in ((merge_rule, made.github), (gate, ForCopy(made.github))):
        decisions.append(module.check_merge(made.project.repo, made.project.repo, head or made.head, signers, github,
                                            pull_request=made.pull, records_ref=records_ref, trusted_ref=made.project.main,
                                            now=now or made.now))
    assert [(d.passed, d.reasons) for d in decisions[:1]] == [(d.passed, d.reasons) for d in decisions[1:]], decisions
    return decisions[0]


def refused(made, records_ref, word, *, alone=True, **how):
    """The gate refuses with the word. `alone`: only the approval is refused, the branch stays valid; otherwise the forged
    record makes the records invalid, as a commit with a wrong signer does (ADR-0006, point 3)."""
    decision = decide(made, records_ref, **how)
    assert decision.passed is False and any(word in reason for reason in decision.reasons), (word, decision.reasons)
    assert any("records commit" in reason for reason in decision.reasons) is not alone, decision.reasons
    return decision


def session_problems(made, records_ref, record_id):
    """Why a record signed in the session does not count, as the module and the gate script say (ADR-0022, d)."""
    signers, approvers = made.tmp / "signers-for-the-rule", ("owner@role-human",)
    answers = []
    for module in (merge_rule, gate):
        records = module.read_records(made.project.repo, records_ref, signers, approvers, made.now)
        record = next(r for r in records if r.id == record_id)
        answers.append(module._session_problems(record, records, made.project.repo, made.project.main, signers, approvers,
                                                made.now, "owner/trusscalc"))
    assert answers[0] == answers[1], answers
    return answers[0]


def forged_approval(made, number, key=None, parent=None, **changes):
    """The honest grade 1 approval with fields changed, as a sibling commit signed with the session key unless another is given."""
    data = {**made.approval.data, "id": new_id("APR", number), **changes}
    commit = data["covers"][0]["commit"]
    return made.project.commit("factory-records", {f"approvals/changes/{commit}/{data['id']}.yaml": yaml.safe_dump(data, sort_keys=False).encode()},
                               key=key or made.session_key, parents=[parent or made.before], move=False)


def forged_record(made, path, data, key, parent=None):
    return made.project.commit("factory-records", {path: yaml.safe_dump(data, sort_keys=False).encode()}, key=key,
                               parents=[parent or made.before], move=False)


def forged_review(made, number, verdict, key, parent=None):
    """A review of the Reviewer for the head of the graded change, as a sibling commit signed with the key given (ADR-0020)."""
    (honest,) = [r for r in made.records("review") if r.data["head"] == made.head]
    findings = [{"severity": "blocking", "path": f"src/trusscalc/changed_by_{honest.data['run']}.txt", "text": "Forged."}] \
        if verdict == "changes_requested" else []
    data = {**honest.data, "id": new_id("REV", number), "findings": findings, "verdict": verdict}
    return forged_record(made, f"reviews/{data['id']}.yaml", data, key, parent)


def changed_files(made, *paths):
    pull = next(p for p in made.github.pulls if p["number"] == made.pull)
    pull["files"] = [f"src/trusscalc/changed_by_{made.approval.data['covers'][0]['ref']}.txt", *paths]


# ---------------------------------------------------------------- AT-8: the gate and a grade 1 approval

@pytest.mark.req("SR-052")
def test_the_honest_grade_1_approval_passes_the_gate_and_the_copy_decides_the_same(tmp_path, monkeypatch, capsys):
    made = graded_project(tmp_path, monkeypatch, capsys)
    decision = decide(made, made.approval.commit)
    assert decision.passed and decision.approval == made.approval.id, decision.reasons
    assert "pull_request_files" in made.github.calls


@pytest.mark.req("SR-052", "SR-047")
def test_a_grade_1_approval_counts_before_the_end_record_of_its_session_until_its_time_and_not_after_it(tmp_path, monkeypatch, capsys):
    """RC-023: grade 1 counts under the conditions of SR-047, so its end is the one of every approval of a session."""
    made = graded_project(tmp_path, monkeypatch, capsys)
    session = made.approval.data["session"]

    def ended(number, parent):
        data = {"schema": "factory/session-end/1", "id": new_id("END", number), "created": made.approval.data["created"],
                "by": f"{session}@role-session", "session": session, "approvals": 1}
        return forged_record(made, f"sessions/ends/{data['id']}.yaml", data, made.session_key, parent)

    closed = ended(21, made.approval.commit)
    assert decide(made, closed).approval == made.approval.id
    refused(made, closed, "which has passed", now=made.now + 12 * 3600 + 1)
    refused(made, forged_approval(made, 22, parent=ended(23, made.before)), f"ended with {new_id('END', 23)}")


@pytest.mark.req("SR-052")
@pytest.mark.parametrize("case", ["plan approval does not cover the task", "diff leaves the allowed paths", "grant does not name the plan",
                                  "policy without plan-change", "a human approval with a grade", "a criterion missing",
                                  "no review of the team before the approval", "the review requests changes"])
def test_a_grade_1_approval_that_fails_a_condition_of_sr_052_is_refused_alone(tmp_path, monkeypatch, capsys, case):
    made = graded_project(tmp_path, monkeypatch, capsys)
    records = made.approval.commit
    if case == "plan approval does not cover the task":
        made.project.commit("main", {f"tasks/{TASK}.yaml": fixture("task.yaml").replace(b"runs: 3", b"runs: 4")})
        word = f"does not cover the task of {TASK} in its current state"
    elif case == "diff leaves the allowed paths":
        changed_files(made, "docs/notes.md")
        word = "within_allowed_paths: 1 changed path(s) outside the allowed paths src/trusscalc/: docs/notes.md"
    elif case == "grant does not name the plan":
        records = forged_approval(made, 1, plan=OTHER_PLAN)
        word = f"does not name the plan {OTHER_PLAN}"
    elif case == "policy without plan-change":
        with_policy(made, approves=("change",), plans=None)
        word = "does not allow a session to approve a change under a plan"
    elif case == "a human approval with a grade":
        records = forged_approval(made, 2, key=made.project.human, by="owner@role-human")
        word = "a grade is given by the core with a session key only"
    elif case == "a criterion missing":
        criteria = {name: text for name, text in made.approval.data["criteria"].items() if name != "no_dependency"}
        records = forged_approval(made, 3, criteria=criteria)
        word = "names every criterion of grade 1"
    elif case == "no review of the team before the approval":                                   # AT-8 of ADR-0020
        (review,) = [r for r in made.records("review") if r.data["head"] == made.head]
        records = forged_approval(made, 4, parent=made.project.git("rev-parse", f"{review.commit}^").strip())
        word = f"no_blocking_finding: no review of the role reviewer for the head {made.head} lies before the approval"
    else:
        requesting = forged_review(made, 5, "changes_requested", made.project.factory)
        records = forged_approval(made, 6, parent=requesting)
        word = "no_blocking_finding: the review REV-20261213T150500Z-000005 of the role reviewer requests changes"
    refused(made, records, word)


@pytest.mark.req("SR-052", "SR-053")
def test_a_review_forged_with_the_session_key_makes_the_records_invalid_and_the_gate_refuses_everything(tmp_path, monkeypatch, capsys):
    made = graded_project(tmp_path, monkeypatch, capsys)
    forged = forged_review(made, 7, "ok", made.session_key)
    refused(made, forged_approval(made, 8, parent=forged), "a record of kind review must be signed with a key of role factory", alone=False)


# ------------------------------------- what is never automated (ADR-0019, decision 6), whatever the policy says

@pytest.mark.req("SR-052", "FR-183", "SR-047")
def test_never_1_the_approval_of_states_is_the_human_s_and_a_session_s_counts_only_if_the_policy_lists_it(tmp_path, monkeypatch, capsys):
    made = graded_project(tmp_path, monkeypatch, capsys)
    monkeypatch.setattr(seams, "stdin_is_terminal", lambda: False)
    before = len(made.records("approval"))
    answer = made.factory("approve", "task", OTHER_TASK, "--json")
    assert answer.code != 0 and answer.json["error"]["code"] == "no_terminal" and len(made.records("approval")) == before
    states = yaml.safe_load(fixture("approval-states.yaml"))
    states.update(id=new_id("APR", 11), by=f"{made.approval.data['session']}@role-session", session=made.approval.data["session"],
                  policy=made.approval.data["policy"])
    forged = forged_record(made, f"approvals/states/{states['id']}.yaml", states, made.session_key)
    assert decide(made, forged_approval(made, 19, parent=forged)).passed                    # the branch stays valid (ADR-0022, d)
    assert "the policy does not allow a session to approve the states of a task" in session_problems(made, forged, states["id"])


@pytest.mark.req("SR-052", "FR-183", "SR-047")
def test_never_2_a_decision_of_a_blocker_is_the_human_s_and_a_session_key_signs_none_that_names_no_session(tmp_path, monkeypatch, capsys):
    made = graded_project(tmp_path, monkeypatch, capsys)
    monkeypatch.setattr(seams, "stdin_is_terminal", lambda: False)
    answer = made.factory("decide", "BLK-20261213T120000Z-0a0b0c", "retry", "--note", "go on")
    assert answer.code != 0 and made.records("decision") == []
    decision = yaml.safe_load(fixture("decision.yaml"))
    decision.update(id=new_id("DEC", 12), by=f"{made.approval.data['session']}@role-session")
    with pytest.raises((WriteRefused, RecordError)):
        made.project.records.write_record(made.project.source("decision.yaml", yaml.safe_dump(decision, sort_keys=False).encode()),
                                          f"decisions/{decision['id']}.yaml", made.session_key)
    forged = forged_record(made, f"decisions/{decision['id']}.yaml", decision, made.session_key)
    refused(made, forged, "names the session None, but the commit is signed with the key of", alone=False)


@pytest.mark.req("SR-052", "FR-182")
def test_never_3_the_resumption_of_a_paused_plan_is_the_human_s_and_a_session_key_cannot_sign_it(tmp_path, monkeypatch, capsys):
    made = graded_project(tmp_path, monkeypatch, capsys)
    assert made.factory("plan", "pause", PLAN, "--reason", "Stop.").code == 0
    monkeypatch.setattr(seams, "stdin_is_terminal", lambda: False)
    assert made.factory("plan", "resume", PLAN).code != 0 and len(made.records("plan-control")) == 1
    paused = made.factory("plan", "run", PLAN, "--json").json["data"]
    assert paused["started"] == [] and paused["approved"] == [] and paused["merged"] == [] and "is paused by" in paused["stopped_by"]
    control = {"schema": "factory/plan-control/1", "id": new_id("PLC", 13), "created": "2026-12-13T15:13:00Z",
               "by": f"{made.approval.data['session']}@role-session", "plan": PLAN, "action": "resume", "reason": "forged"}
    forged = forged_record(made, f"plan-controls/{control['id']}.yaml", control, made.session_key)
    refused(made, forged, "role factory, but the commit is signed by", alone=False)


@pytest.mark.req("SR-052", "SR-047")
def test_never_4_an_owner_change_signed_with_a_session_key_is_not_an_owner_change(tmp_path, monkeypatch, capsys):
    made = graded_project(tmp_path, monkeypatch, capsys)
    head = made.project.commit("owner/with-session-key", {"tasks/TASK-0003.yaml": fixture("task.yaml").replace(b"TASK-0001", b"TASK-0003")},
                               key=made.session_key, parents=[made.project.main], move=False)
    for module in (merge_rule, gate):
        problems = module.check_owner_change(made.project.repo, made.project.main, head, made.now)
        assert problems and "no good signature of a key of owner@role-human" in problems[0], problems


@pytest.mark.req("SR-052", "FR-183")
@pytest.mark.parametrize("path", STATE_FILES, ids=["5 the policy", "6 the frame", "7 the list of signers"])
def test_never_5_to_7_a_change_of_the_policy_the_frame_or_the_list_of_signers_is_no_routine_change(tmp_path, monkeypatch, capsys, path):
    made = graded_project(tmp_path, monkeypatch, capsys)
    assert grades.path_criteria([path], [".factory/"], [])["nothing_under_factory"]
    changed_files(made, path)
    refused(made, made.approval.commit, f"nothing_under_factory: a file under .factory/ changes: {path}")


@pytest.mark.req("SR-052", "FR-183")
def test_never_8_a_new_dependency_is_no_routine_change(tmp_path, monkeypatch, capsys):
    made = graded_project(tmp_path, monkeypatch, capsys)
    assert grades.path_criteria(["pyproject.toml"], ["pyproject.toml"], [])["no_dependency"]
    changed_files(made, "pyproject.toml")
    refused(made, made.approval.commit, "no_dependency: a dependency file changes: pyproject.toml")


@pytest.mark.req("SR-052", "FR-183")
def test_never_9_a_change_of_an_acceptance_test_a_workflow_file_or_anything_under_factory_is_no_routine_change(tmp_path, monkeypatch, capsys):
    made = graded_project(tmp_path, monkeypatch, capsys)
    files = {"tests/acceptance/test_truss_forces.py": "no_acceptance_test", ".github/workflows/factory-agent.yml": "no_workflow_file",
             ".factory/gate/approval_gate.py": "nothing_under_factory"}
    found = grades.path_criteria(list(files), ["tests/", ".github/", ".factory/"], ["tests/acceptance/test_truss_forces.py"])
    assert all(found[criterion] for criterion in files.values())
    changed_files(made, *files)
    decision = refused(made, made.approval.commit, "no_acceptance_test:")
    assert all(any(reason.split(": ", 1)[1].startswith(criterion) for reason in decision.reasons) for criterion in files.values())


@pytest.mark.req("SR-052", "FR-183")
def test_never_10_raising_a_limit_the_attempts_or_the_budget_is_no_routine_change(tmp_path, monkeypatch, capsys):
    made = graded_project(tmp_path, monkeypatch, capsys)
    for path in (f"plans/{PLAN}.yaml", f"tasks/{TASK}.yaml"):
        assert grades.path_criteria([path], ["plans/", "tasks/"], [])["no_state_file"]
    changed_files(made, f"plans/{PLAN}.yaml")
    refused(made, made.approval.commit, f"no_state_file: a file of the approved states changes: plans/{PLAN}.yaml")


@pytest.mark.req("SR-052", "FR-033")
def test_never_11_the_gate_merges_nothing_without_passed_evidence_for_exactly_the_head(tmp_path, monkeypatch, capsys):
    made = graded_project(tmp_path, monkeypatch, capsys)
    forged = forged_approval(made, 14, covers=[{**made.approval.data["covers"][0], "evidence": new_id("EV", 99)}])
    refused(made, forged, "is not on the records branch")


@pytest.mark.req("SR-052", "FR-033")
def test_never_11_the_core_grades_a_change_without_passed_evidence_for_its_head_2_and_does_not_sign_it(tmp_path, monkeypatch, capsys):
    failed = project_with_plan(tmp_path, monkeypatch, capsys, verification="failed", attempts=0)
    with_policy(failed)
    assert failed.factory("session", "open", "--plan", PLAN).code == 0
    data = failed.factory("plan", "run", PLAN, "--json").json["data"]
    assert data["approved"] == [] and graded_approvals(failed) == []
    (run,) = [r.id for r in failed.records("run")]
    view = next(v for v in views.run_views(failed.records()) if v.run == run)
    plan = yaml.safe_load(failed.project.git("show", f"main:plans/{PLAN}.yaml"))
    graded = grades.grade_change(failed.project.repo, failed.records(), view, plan, failed.project.main)
    assert graded.grade == 2 and "no passed evidence exists for the head" in graded.failed["evidence_passed_for_head"]
    opened = session_module.find_open(failed.project.repo, failed.records())
    with pytest.raises(ChangeRefused, match="grade 2"):
        commands.approve_change(failed.project.repo, failed.github, None, run, session=opened, default_head=failed.project.main,
                                clock=failed.clock, graded=graded)


@pytest.mark.req("SR-052", "SR-047")
def test_never_12_no_approval_outside_an_open_session_or_after_its_time(tmp_path, monkeypatch, capsys):
    made = graded_project(tmp_path, monkeypatch, capsys)
    assert decide(made, made.approval.commit).passed
    refused(made, made.approval.commit, "which has passed", now=made.now + 4 * 3600 + 1)
    forged = forged_approval(made, 15, key=made.project.human, by="owner@role-human")
    refused(made, forged, "a grade is given by the core with a session key only")
    assert made.factory("session", "close").code == 0
    later = made.factory("plan", "run", PLAN, "--json").json["data"]            # the plan goes on, but signs nothing
    assert later["approved"] == [] and len(graded_approvals(made)) == 1


@pytest.mark.req("SR-052", "FR-182")
def test_never_13_continuing_a_plan_after_the_human_paused_or_ended_it(tmp_path, monkeypatch, capsys):
    made = graded_project(tmp_path, monkeypatch, capsys)
    made.github.merge_error = None
    assert made.factory("plan", "pause", PLAN, "--reason", "Read first.").code == 0
    paused = made.factory("plan", "run", PLAN, "--json").json["data"]
    assert paused["approved"] == [] and paused["merged"] == [] and paused["started"] == []
    run = next(r.id for r in made.records("run") if r.data["implementation_commit"] == made.head)
    assert made.factory("merge", run, "--json").json["error"]["code"] == "plan_paused"      # approved, and still not merged
    copied = tmp_path / "copied-key"                                        # someone kept a copy of the session key
    for suffix in ("", ".pub"):
        shutil.copy(str(made.session_key) + suffix, str(copied) + suffix)
    assert made.factory("session", "close").code == 0
    (end,) = made.records("session-end")
    made.before = end.commit
    forged = forged_approval(made, 17, key=copied)                          # signed with the copy after the end
    assert decide(made, forged).approval == made.approval.id                # the one given before the end still counts (RC-023)
    assert any(f"ended with {end.id}" in problem for problem in session_problems(made, forged, new_id("APR", 17)))


@pytest.mark.req("SR-052", "FR-181", "SR-047")
def test_never_14_a_plan_is_read_and_approved_by_the_human_and_a_session_s_counts_only_if_the_policy_lists_it(tmp_path, monkeypatch, capsys):
    made = graded_project(tmp_path, monkeypatch, capsys)
    monkeypatch.setattr(seams, "stdin_is_terminal", lambda: False)
    before = len(made.records("approval"))
    answer = made.factory("approve", "plan", PLAN, "--json")
    assert answer.code != 0 and answer.json["error"]["code"] == "no_terminal" and len(made.records("approval")) == before
    plan_approval = next(a for a in made.records("approval") if a.data.get("plan") == PLAN and "grade" not in a.data)
    forged = forged_record(made, f"approvals/states/{new_id('APR', 18)}.yaml",
                           {**plan_approval.data, "id": new_id("APR", 18), "by": f"{made.approval.data['session']}@role-session",
                            "session": made.approval.data["session"], "policy": made.approval.data["policy"]}, made.session_key)
    assert decide(made, forged_approval(made, 20, parent=forged)).passed                    # the branch stays valid (ADR-0022, d)
    assert "the policy does not allow a session to approve a plan" in session_problems(made, forged, new_id("APR", 18))
