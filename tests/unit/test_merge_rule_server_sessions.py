"""Tests of the gate for the kinds a session signs since ADR-0022 (RC-018; SR-047, SR-056, FR-173; ADR-0009, point 2, as added to).

A session opened when the server starts may sign, besides the approval and
the rejection of a change, the approval of a task's states, the approval of a
plan, the decision on a blocker and the owner commit of a draft; a plan
control the core writes in it counts toward its count (RC-019). The rule
module and its copy, the shipped gate script, are asked about records written
with throwaway keys; both must answer alike. Each condition is broken once:
the record then does not count, and the records branch stays valid. The
records are built with Git plumbing, as the gate reads them; the core's own
reader of the records branch is not used.
"""

import hashlib
import json
import subprocess
import time

import pytest
import yaml

from factory import merge_rule
from factory.merge_rule import owner_result
from helpers import change_project
from helpers.change_project import DONE, OK, PULL, VerifiedChange
from helpers.fake_github import REPOSITORY
from helpers.records_project import fixture, keygen, signed_policy
from helpers.task_project import TASK
from test_merge_rule import ForCopy, gate
from test_merge_rule_sessions import grant, session_end, stamp

PROJECT = "owner/trusscalc"
APPROVERS = ("owner@role-human",)
PLAN = "PLN-20261213T100000Z-1a2b3c"
WIDE = {"approves": ["change", "states", "plan", "decision", "plan-control"], "projects": [PROJECT], "tasks": "all",
        "plans": "all", "budget_per_plan_usd": 5, "max_hours": 12, "max_approvals": 20}
DRAFT = {"requirements/REQ-0009.yaml": fixture("requirement.yaml").replace(b"REQ-0001", b"REQ-0009"),
         "tasks/TASK-0009.yaml": fixture("task.yaml").replace(b"TASK-0001", b"TASK-0009").replace(b"REQ-0001", b"REQ-0009"),
         "tests/acceptance/test_nine.py": b"def test_nine():\n    assert False\n",
         ".factory/intents/TASK-0009/intent.md": b"# Intent for TASK-0009\n"}
OWNER_PULL, OWNER_RUN = 12, 45490000012


def policy_of(**changes):
    """A policy of ADR-0022: the wide session part, with fields changed; a field given as None is left out."""
    session = {name: value for name, value in {**WIDE, **changes}.items() if value is not None}
    return yaml.safe_dump({"schema": "factory/policy/1", "project": "trusscalc", "session": session}, sort_keys=False).encode()


def hash_of(content):
    return "sha256:" + hashlib.sha256(content).hexdigest()


def new_id(kind, number):
    return f"{kind}-20261220T000000Z-{number:06x}"


POLICY = policy_of()


@pytest.fixture(scope="module")
def made(tmp_path_factory):
    """A verified change of a project whose default branch holds the signed policy of ADR-0022, before any decision."""
    tmp = tmp_path_factory.mktemp("server")
    shipped = change_project.shipped_files

    def with_policy():
        human = tmp / "keys" / "human"                                   # the key TaskProject makes, before it exists here
        return {**shipped(), ".factory/policy.yaml": POLICY, ".factory/policy.yaml.sig": signed_policy(human, POLICY, tmp / "sig")}

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(change_project, "shipped_files", with_policy)
        change = VerifiedChange(tmp)
    change.session = keygen(change.project.keys, "session")
    change.unknown = keygen(change.project.keys, "unknown-session")      # a session key no grant names
    change.now = int(time.time())
    change.module_policy_hash = hash_of(POLICY)
    change.started = change.order["starts_from"]["approval"]            # the human's approval of states the run started from
    return change


@pytest.fixture(autouse=True)
def fresh_github(made):
    made.new_github()


def main_with(made, files=None, **changes):
    """A commit of the default branch with the policy changed and signed, and files added; it moves no branch."""
    content = policy_of(**changes)
    files = {**(files or {}), ".factory/policy.yaml": content,
             ".factory/policy.yaml.sig": signed_policy(made.project.human, content, made.project.tmp / "sig")}
    return made.project.commit("main", files, key=made.project.human, move=False), hash_of(content)


def plan_main(made, **changes):
    """The default branch with the plan file and the policy changed; and the state of the plan file there."""
    main, policy = main_with(made, {f"plans/{PLAN}.yaml": fixture("plan.yaml")}, **changes)
    return main, policy, merge_rule._state_at(made.project.repo, main, [f"plans/{PLAN}.yaml"])


def signed(made, parent, kind, number, grant_id, *, policy=None, key=None, when=None, **changes):
    """A record of the kind as the core writes it in the session: by the session, naming its grant and the policy."""
    data = {"created": stamp(made.now), "by": f"{grant_id}@role-session", "session": grant_id,
            "policy": policy or made.module_policy_hash}
    if kind == "states":
        data = {**yaml.safe_load(made.stored(f"approvals/states/{made.started}.yaml", made.verified_records)), **data}
        data["id"], path = new_id("APR", number), "approvals/states/{}.yaml"
    elif kind == "plan":
        data = {"schema": "factory/approval/1", **data, "plan": PLAN,
                "covers": [{"kind": "plan", "ref": PLAN, "state": changes.pop("state")}]}
        data["id"], path = new_id("APR", number), "approvals/states/{}.yaml"
    elif kind == "decision":
        data = {**yaml.safe_load(fixture("decision.yaml")), **data}
        data["id"], path = new_id("DEC", number), "decisions/{}.yaml"
    else:                                                                 # a plan control, written with the recording key
        data = {**yaml.safe_load(fixture("plan-control.yaml")), **data, "by": "factory"}
        data["id"], path, key = new_id("PLC", number), "plan-controls/{}.yaml", key or made.project.factory
    data.update(changes)
    commit = made.project.commit("factory-records", {path.format(data["id"]): yaml.safe_dump(data, sort_keys=False).encode()},
                                 key=key or made.session, parents=[parent], move=False, when=when)
    return commit, data["id"]


def judge(made, records, record_id, *, main=None, project=PROJECT, now=None):
    """Why the record does not count, as the module and the gate script say; both must say the same."""
    main, now = main or made.project.main, now or made.now
    signers = made.signers_file(main)
    answers = []
    for module in (merge_rule, gate):
        entries = module.read_records(made.project.repo, records, signers, APPROVERS, now)
        entry = next(e for e in entries if e.id == record_id)
        answers.append(module._session_problems(entry, entries, made.project.repo, main, signers, APPROVERS, now, project))
    assert answers[0] == answers[1], answers
    return answers[0]


def decide(made, records, *, now=None):
    """The decisions of the module and of the gate script on the change; both must say the same."""
    decisions = [module.check_merge(made.project.repo, made.project.repo, made.head, made.signers_file(), github,
                                    pull_request=PULL, records_ref=records, trusted_ref="refs/heads/main", now=now or made.now)
                 for module, github in ((merge_rule, made.github), (gate, ForCopy(made.github)))]
    assert [(d.passed, d.reasons, d.approval) for d in decisions[:1]] == [(d.passed, d.reasons, d.approval) for d in decisions[1:]]
    return decisions[0]


def grant_for(made, parent, number, **how):
    grant_id = new_id("SES", number)
    return grant(made, parent, grant_id, **how), grant_id


# ------------------------------------------------------------------- the policy of ADR-0022

@pytest.mark.req("SR-056", "FR-171")
@pytest.mark.parametrize("changes, form", [
    ({}, True),
    ({"projects": "all", "tasks": None}, True),                             # tasks may be left out
    ({"projects": ["trusscalc"]}, False),                                   # owner/name
    ({"projects": []}, False),
    ({"budget_per_plan_usd": "five"}, False),
    ({"approves": ["change", "states", "merge"]}, False),                   # a kind it does not know
    ({"plans": None}, False),                                               # `plan` and `plan-control` need the plans
    ({"projects": None}, False),                                            # without `projects`: the form before, with its kinds
    ({"projects": None, "approves": ["change"], "budget_per_plan_usd": None, "max_hours": 4, "max_approvals": 10}, True),
    ({"projects": None, "approves": ["change"], "budget_per_plan_usd": 5, "max_hours": 4, "max_approvals": 10}, False),
])
def test_a_policy_with_projects_may_list_the_new_kinds_and_one_without_means_what_it_meant(changes, form):
    session = yaml.safe_load(policy_of(**changes))["session"]
    assert merge_rule._is_well_formed(session) is form and gate._is_well_formed(session) is form


OLD_FORM = {"projects": None, "approves": ["change"], "budget_per_plan_usd": None}


@pytest.mark.req("FR-171", "SR-047")   # the bounds of RC-020
@pytest.mark.parametrize("changes, form", [
    ({"max_hours": 12}, True), ({"max_hours": 13}, False), ({"max_approvals": 50}, True), ({"max_approvals": 51}, False),
    ({**OLD_FORM, "max_hours": 12}, True), ({**OLD_FORM, "max_hours": 13}, False),
    ({**OLD_FORM, "max_approvals": 50}, True), ({**OLD_FORM, "max_approvals": 51}, False),
    ({"max_hours": 0}, False), ({"max_approvals": True}, False), ({"max_hours": None, "max_approvals": None}, True),
])
def test_a_policy_allows_at_most_twelve_hours_and_fifty_approvals_and_one_above_is_no_policy(changes, form):
    session = yaml.safe_load(policy_of(**changes))["session"]
    assert merge_rule._is_well_formed(session) is form and gate._is_well_formed(session) is form


@pytest.mark.req("FR-171", "SR-047")   # the bounds of RC-020
def test_a_policy_above_the_bounds_counts_no_record_of_a_session(made):
    main, policy, _ = plan_main(made, max_approvals=51)
    granted, ses = grant_for(made, made.verified_records, 50, policy=policy)
    records, record_id = signed(made, granted, "decision", 50, ses, policy=policy)
    assert judge(made, records, record_id, main=main) == [".factory/policy.yaml does not have the form factory/policy/1 asks for"]


@pytest.mark.req("FR-171", "SR-047")   # the bounds of RC-020
@pytest.mark.parametrize("hours, approvals, word", [(12, 50, None), (13, 50, "bounds of 12 hours and 50 approvals"),
                                                    (12, 51, "bounds of 12 hours and 50 approvals")])
def test_a_grant_counts_up_to_twelve_hours_and_fifty_approvals_of_the_policy(made, hours, approvals, word):
    main, policy, _ = plan_main(made, max_hours=12, max_approvals=50)
    granted, ses = grant_for(made, made.verified_records, 51, policy=policy, hours=hours, max_approvals=approvals)
    records, record_id = signed(made, granted, "decision", 51, ses, policy=policy)
    problems = judge(made, records, record_id, main=main)
    assert (problems == []) if word is None else any(word in problem for problem in problems), problems


@pytest.mark.req("FR-171", "SR-047")   # the bounds of RC-020
@pytest.mark.parametrize("hours, approvals, word", [(4, 10, None), (5, 10, "bounds of 4 hours and 10 approvals"),
                                                    (4, 11, "bounds of 4 hours and 10 approvals")])
def test_a_policy_without_max_hours_means_four_hours_and_without_max_approvals_ten(made, hours, approvals, word):
    main, policy, _ = plan_main(made, max_hours=None, max_approvals=None)
    granted, ses = grant_for(made, made.verified_records, 52, policy=policy, hours=hours, max_approvals=approvals)
    records, record_id = signed(made, granted, "decision", 52, ses, policy=policy)
    problems = judge(made, records, record_id, main=main)
    assert (problems == []) if word is None else any(word in problem for problem in problems), problems


# ------------------------------------------------------------------- each kind inside all conditions counts

@pytest.mark.req("SR-047", "SR-056", "FR-173")
@pytest.mark.parametrize("kind", ["states", "plan", "decision"])
def test_each_kind_a_session_signs_counts_inside_all_conditions(made, kind):
    main, policy, state = plan_main(made)
    granted, ses = grant_for(made, made.verified_records, 1, policy=policy, hours=12, max_approvals=20)
    records, record_id = signed(made, granted, kind, 1, ses, policy=policy, **({"state": state} if kind == "plan" else {}))
    assert judge(made, records, record_id, main=main) == []


@pytest.mark.req("SR-047", "FR-173")
def test_an_approval_of_states_or_a_plan_or_a_decision_stands_after_the_session_like_a_rejection(made):
    main, policy, state = plan_main(made)
    granted, ses = grant_for(made, made.verified_records, 2, policy=policy, hours=1)
    states, states_id = signed(made, granted, "states", 2, ses, policy=policy)
    planned, plan_id = signed(made, states, "plan", 3, ses, policy=policy, state=state)
    decided, decision_id = signed(made, planned, "decision", 4, ses, policy=policy)
    ended = session_end(made, decided, new_id("END", 1), ses)
    for record_id in (states_id, plan_id, decision_id):
        assert judge(made, ended, record_id, main=main, now=made.now + 2 * 3600) == []


@pytest.mark.req("SR-047", "SR-056")
@pytest.mark.parametrize("kind", ["states", "plan", "decision"])
def test_each_kind_counts_before_the_first_end_record_and_not_after_it(made, kind):
    """RC-023: the end of a session is judged alike for every kind of record it signs."""
    main, policy, state = plan_main(made)
    fields = {"state": state} if kind == "plan" else {}
    granted, ses = grant_for(made, made.verified_records, 4, policy=policy)
    before, first = signed(made, granted, kind, 40, ses, policy=policy, **fields)
    ended = session_end(made, before, new_id("END", 40), ses)
    after, second = signed(made, ended, kind, 41, ses, policy=policy, **fields)
    last = session_end(made, after, new_id("END", 41), ses)
    assert judge(made, last, first, main=main) == []
    assert judge(made, last, second, main=main) == [f"the session {ses} ended with {new_id('END', 40)}"]


@pytest.mark.req("SR-047", "FR-173")
def test_a_plan_control_written_in_a_session_counts_toward_its_count(made):
    granted, ses = grant_for(made, made.verified_records, 3, max_approvals=1)
    paused, _ = signed(made, granted, "plan-control", 5, ses)
    decided, decision_id = signed(made, paused, "decision", 6, ses)
    assert any("number 2 of the session" in problem for problem in judge(made, decided, decision_id))


# ------------------------------------------------------------------- each condition broken once

CASES = {  # case: (kind, the changes of the policy, the problem named)
    "states not listed": ("states", {"approves": ["change", "plan", "decision"]}, "does not allow a session to approve the states of a task"),
    "plan not listed": ("plan", {"approves": ["change", "states"], "plans": None}, "does not allow a session to approve a plan"),
    "decision not listed": ("decision", {"approves": ["change"], "plans": None}, "does not allow a session to decide on a blocker"),
    "project not listed": ("states", {"projects": ["owner/other"]}, "in the project owner/trusscalc"),
    "task not listed": ("states", {"tasks": ["TASK-0002"]}, f"to decide on {TASK}"),
    "the plan not listed": ("plan", {"plans": ["PLN-20261213T110000Z-9f8e7d"]}, f"to approve the plan {PLAN}"),
    "plan beyond the budget per plan": ("plan", {"budget_per_plan_usd": 0.4}, "more than the 0.4 USD per plan"),
    "no budget per plan": ("plan", {"budget_per_plan_usd": None}, "sets no budget per plan"),
    "plan changed since": ("plan", {}, f"does not cover the plan {PLAN} as it is"),
    "other policy": ("decision", {}, "the policy of the default branch is"),
    "grant too long": ("states", {}, "exceeds the policy or the bounds of 12 hours and 20 approvals"),
    "grant too many": ("decision", {}, "exceeds the policy or the bounds"),
    "committed after valid_until": ("plan", {}, "after the session"),
    "ended before": ("decision", {}, "ended with"),
    "beyond the count": ("states", {}, "number 2 of the session"),
}


@pytest.mark.req("SR-047", "SR-056", "FR-173")
@pytest.mark.parametrize("case", list(CASES))
def test_a_record_of_a_session_outside_one_condition_does_not_count_and_the_branch_stays_valid(made, case):
    kind, changes, word = CASES[case]
    main, policy, state = plan_main(made, **changes)
    how = {"policy": policy, "hours": 12, "max_approvals": 20}
    when, parent = None, made.verified_records
    if case == "other policy":
        how["policy"] = "sha256:" + "0" * 64
    elif case == "grant too long":
        how["hours"] = 13
    elif case == "grant too many":
        how["max_approvals"] = 21
    elif case == "committed after valid_until":
        how["hours"], when = 1, made.now + 3601
    elif case == "beyond the count":
        how["max_approvals"] = 1
    granted, ses = grant_for(made, parent, 10, **how)
    parent = granted
    if case == "ended before":
        parent = session_end(made, granted, new_id("END", 10), ses)
    elif case == "beyond the count":
        parent, _ = signed(made, granted, "decision", 10, ses, policy=policy)
    fields = {"state": "sha256:" + "f" * 64 if case == "plan changed since" else state} if kind == "plan" else {}
    records, record_id = signed(made, parent, kind, 11, ses, policy=how["policy"], when=when, **fields)
    now = made.now + 3700 if when else None
    problems = judge(made, records, record_id, main=main, now=now)
    assert any(word in problem for problem in problems), problems
    assert decide(made, records, now=now).reasons == (f"no approval of a change exists for the commit {made.head}",)  # branch valid


# ------------------------------------------------------------------- in the rule for a merge

def started_from_session(made, number, **how):
    """Records on which the run started from an approval of states the session gave, and the human approved the change.

    A work order and an evidence record are written again, as the factory would have written them for a start from
    that approval; the result file is the one of the verified change.
    """
    granted, ses = grant_for(made, made.verified_records, number, **how)
    states, states_id = signed(made, granted, "states", number, ses)
    order = yaml.safe_load(made.stored(f"workorders/{made.order['id']}.yaml", made.verified_records))
    order["id"] = new_id("WO", number)
    order["starts_from"]["approval"] = states_id
    ordered = made.project.commit("factory-records", {f"workorders/{order['id']}.yaml": yaml.safe_dump(order, sort_keys=False).encode()},
                                  key=made.project.factory, parents=[states], move=False)
    evidence = made.forged_evidence(new_id("EV", number), parent=ordered, work_order=order["id"])
    approved = made.forged_approval(new_id("APR", 100 + number), evidence, evidence=new_id("EV", number))
    return approved, states_id, ses, states


@pytest.mark.req("SR-047", "FR-173", "FR-033")
def test_a_change_started_from_an_approval_of_states_a_session_gave_passes_the_gate(made):
    approved, _, _, _ = started_from_session(made, 20)
    decision = decide(made, approved)
    assert (decision.passed, decision.approval, decision.evidence) == (True, new_id("APR", 120), new_id("EV", 20)), decision.reasons


@pytest.mark.req("SR-047", "FR-173", "FR-033")
def test_a_change_started_from_an_approval_of_states_that_does_not_count_is_refused_and_the_branch_stays_valid(made):
    approved, states_id, _, _ = started_from_session(made, 21, policy="sha256:" + "0" * 64)
    decision = decide(made, approved)
    assert decision.passed is False and not any("records commit" in reason for reason in decision.reasons)
    assert any(f"the approval {states_id} the work order started from does not count: the policy of the default branch is" in reason
               for reason in decision.reasons), decision.reasons


@pytest.mark.req("SR-047", "FR-066")
def test_a_session_decision_leaves_the_branch_valid_and_one_naming_another_session_makes_it_invalid(made):
    granted, ses = grant_for(made, made.verified_records, 22)
    decided, _ = signed(made, granted, "decision", 22, ses)
    approved = made.forged_approval(new_id("APR", 122), decided)
    assert decide(made, approved).passed
    forged, _ = signed(made, granted, "decision", 23, ses, session=new_id("SES", 99))
    reasons = decide(made, made.forged_approval(new_id("APR", 123), forged)).reasons
    assert any("records commit" in reason and f"names the session {new_id('SES', 99)}" in reason for reason in reasons), reasons


@pytest.mark.req("SR-047", "SR-006")
@pytest.mark.parametrize("kind, path", [("workorder", "workorders/{}.yaml"), ("review", "reviews/{}.yaml"),
                                        ("plan-control", "plan-controls/{}.yaml")])
def test_a_record_of_any_other_kind_signed_with_a_session_key_makes_the_records_invalid(made, kind, path):
    granted, ses = grant_for(made, made.verified_records, 24)
    record_id = new_id({"workorder": "WO", "review": "REV", "plan-control": "PLC"}[kind], 24)
    data = {**yaml.safe_load(fixture(f"{kind}.yaml")), "id": record_id, "by": f"{ses}@role-session", "session": ses}
    forged = made.project.commit("factory-records", {path.format(record_id): yaml.safe_dump(data, sort_keys=False).encode()},
                                 key=made.session, parents=[granted], move=False)
    reasons = decide(made, forged).reasons
    assert any("role factory, but the commit is signed by" in reason for reason in reasons), reasons


# ------------------------------------------------------------------- the owner commit of a draft (ADR-0009, point 2, as added to)

def granted_draft(made, number, *, base=None, key=None, when=None, **how):
    """A grant on the records branch, and the owner commit of a draft on top of the default branch, signed in its session."""
    records, ses = grant_for(made, made.verified_records, number, **how)
    granted_at = int(made.project.git("log", "-1", "--format=%ct", records))
    head = made.project.commit(f"owner/draft-{number}", DRAFT, key=key or made.session, parents=[base or made.project.main],
                               move=False, when=granted_at + 1 if when is None else when)
    return records, head, ses


def owner_problems(made, head, records, *, base=None, now=None, project=PROJECT):
    answers = [module.check_owner_change(made.project.repo, base or made.project.main, head, now or made.now,
                                         records_dir=made.project.repo, records_ref=records, project=project)
               for module in (merge_rule, gate)]
    assert answers[0] == answers[1], answers
    return answers[0]


@pytest.mark.req("SR-047", "FR-173", "FR-022")
def test_the_owner_commit_of_a_draft_signed_in_a_session_whose_policy_lists_states_is_an_owner_change(made):
    records, head, _ = granted_draft(made, 30, hours=12)
    assert owner_problems(made, head, records) == []
    for module in (merge_rule, gate):                       # without the records branch, the owner's principal alone
        problems = module.check_owner_change(made.project.repo, made.project.main, head, made.now)
        assert "no good signature of a key of owner@role-human" in problems[0], problems


@pytest.mark.req("SR-047", "FR-173", "FR-022")
@pytest.mark.parametrize("case", ["key of no grant", "grant of another project", "ended", "past valid_until",
                                  "made before the grant", "made after valid_until", "policy without states", "not a draft"])
def test_the_owner_commit_of_a_draft_signed_in_a_session_fails_outside_its_conditions(made, case):
    base, now, project, word = None, None, PROJECT, None
    if case == "key of no grant":
        records, head, _ = granted_draft(made, 31, key=made.unknown)
        word = "no good signature of a key of owner@role-human"
    elif case == "grant of another project":
        records, head, _ = granted_draft(made, 32)
        project, word = "owner/other", "does not allow a session in the project owner/other"
    elif case == "ended":
        records, head, ses = granted_draft(made, 33)
        records = session_end(made, records, new_id("END", 33), ses)
        word = f"ended with {new_id('END', 33)}"
    elif case == "past valid_until":
        records, head, _ = granted_draft(made, 34, hours=1)
        now, word = made.now + 3600, "which has passed"
    elif case == "made before the grant":
        records, head, _ = granted_draft(made, 35, when=made.now - 3600)
        word = "outside the time of the grant"
    elif case == "made after valid_until":
        records, head, _ = granted_draft(made, 36, hours=1, when=made.now + 3601)
        word = "outside the time of the grant"
    elif case == "policy without states":
        base, policy = main_with(made, approves=["change", "decision"], plans=None)
        records, head, _ = granted_draft(made, 37, base=base, policy=policy)
        word = "does not allow a session to approve the states of a task"
    else:
        records, _, _ = granted_draft(made, 38)
        head = made.project.commit("owner/not-a-draft", {**DRAFT, "README.md": b"changed\n", "docs/notes.md": b"notes\n"},
                                   key=made.session, parents=[made.project.main], move=False,
                                   when=int(made.project.git("log", "-1", "--format=%ct", records)) + 1)
        problems = owner_problems(made, head, records)
        assert any("changes or removes README.md" in problem for problem in problems), problems
        word = "adds docs/notes.md; a change signed in a session may only add the files of a draft"
    problems = owner_problems(made, head, records, base=base, now=now, project=project)
    assert any(word in problem for problem in problems), problems


@pytest.mark.req("SR-047", "FR-022")
def test_every_other_owner_change_keeps_the_owner_s_principal_also_with_the_records_branch(made):
    records, _, _ = granted_draft(made, 39)
    by_owner = made.project.commit("owner/by-owner", {"README.md": b"changed by the owner\n"}, key=made.project.human,
                                   parents=[made.project.main], move=False)
    assert owner_problems(made, by_owner, records) == []
    by_factory = made.project.commit("owner/by-factory", DRAFT, key=made.project.factory, parents=[made.project.main], move=False)
    assert "no good signature of a key of owner@role-human" in owner_problems(made, by_factory, records)[0]


def records_checkout(made, records, folder):
    """A clone of the project whose HEAD is the records branch at `records`, as the job checks it out."""
    made.project.git("branch", "-f", f"records-{folder.name}", records)
    subprocess.run(["git", "clone", "--quiet", "--branch", f"records-{folder.name}", str(made.project.repo), str(folder)], check=True)
    return folder


@pytest.mark.req("SR-047", "FR-080")
def test_verify_trusted_passes_the_draft_signed_in_a_session_only_with_a_checkout_of_the_records_branch(made, monkeypatch, tmp_path):
    records, head, _ = granted_draft(made, 40)
    trusted = tmp_path / "trusted"
    subprocess.run(["git", "clone", "--quiet", "--branch", "main", str(made.project.repo), str(trusted)], check=True)
    for name, value in {"HEAD_REF": "owner/draft-TASK-0009", "HEAD_SHA": head, "DEFINITION_SHA": made.project.main,
                        "PULL_REQUEST": "12", "REPOSITORY_ID": "9", "RUN_ID": "77", "RUN_ATTEMPT": "1", "SCAN_OUTCOME": "success",
                        "GITHUB_REPOSITORY": PROJECT}.items():
        monkeypatch.setenv(name, value)
    result = tmp_path / "result.json"
    arguments = ["--owner-verify", str(result), "--trusted", str(trusted), "--candidate", str(made.project.repo)]
    for module in (merge_rule, gate):
        assert module.main([*arguments, "--records", str(records_checkout(made, records, tmp_path / f"records-{module.__name__}"))]) == 0
        assert json.loads(result.read_text(encoding="utf-8"))["result"] == "passed"
        assert module.main([*arguments, "--records", str(tmp_path / "none")]) == 0          # the workflow of today checks none out
        written = json.loads(result.read_text(encoding="utf-8"))
        assert written["result"] == "failed" and "the records branch cannot be read" in written["problems"][-1], written


@pytest.mark.req("SR-047", "FR-033")
def test_the_gate_passes_the_draft_signed_in_a_session_with_the_attested_result_and_the_records_branch(made, tmp_path):
    records, head, _ = granted_draft(made, 41)
    made.github.add_run(OWNER_RUN, OWNER_PULL, head, ((DONE, OK),))
    made.github.add_result(OWNER_RUN, owner_result([], "success", repository_id=REPOSITORY["id"], run_id=OWNER_RUN, attempt=1,
                                                   pull_request=OWNER_PULL, base=made.project.main, head=head), attempt=1)
    checkout = records_checkout(made, records, tmp_path / "records")
    for module, github in ((merge_rule, made.github), (gate, ForCopy(made.github))):
        passed = module.check_owner_merge(made.project.repo, made.project.repo, head, github, pull_request=OWNER_PULL,
                                          trusted_ref=made.project.main, now=made.now, records_dir=checkout)
        assert passed.passed, passed.reasons
        without = module.check_owner_merge(made.project.repo, made.project.repo, head, github, pull_request=OWNER_PULL,
                                           trusted_ref=made.project.main, now=made.now)
        assert not without.passed and "no good signature of a key of owner@role-human" in without.reasons[0]
