"""Tests of the rule for a merge with sessions (RC-005, SR-047, FR-173, FR-034; ADR-0013, point 4): the module and the gate script.

The change of the gate for sessions was prepared as a patch
(docs/05-evaluation/reports/2026-12-05-rc005/gate.patch) and applied by the
owner on 6 Dec 2026. Here the rule module of the repository and its copy, the
shipped gate script, are asked about records a session wrote with throwaway
keys; both must answer alike. That the copy is the module under its header,
and that the module uses the standard library and PyYAML only, is checked in
test_merge_rule.py.
"""

import time
from datetime import datetime, timezone
from types import SimpleNamespace

import pytest
import yaml

from factory import merge_rule
from factory.center.plans_service import PlanService
from factory.session import GATE_KNOWS_SESSIONS
from helpers import change_project
from helpers.change_project import PULL, VerifiedChange
from helpers.cli_project import CliProject
from helpers.records_project import fixture, keygen, public, signed_policy
from helpers.task_project import OTHER_TASK, TASK
from test_merge_rule import COPY, ForCopy, gate, new_id
from test_merge_rule_grades import decide as decide_in_project
from test_session import change_approvals, on_main

POLICY = b"""schema: factory/policy/1
project: trusscalc
session:
  approves: [change]
  tasks: [TASK-0001]
  max_hours: 4
  max_approvals: 10
"""
TIME = "%Y-%m-%dT%H:%M:%SZ"


@pytest.fixture(scope="module")
def rule():
    """The rule module of the repository and its copy, the shipped gate script."""
    return SimpleNamespace(module=merge_rule, copy=gate)


@pytest.fixture(scope="module")
def change(tmp_path_factory):
    """A verified change of a project whose default branch holds the signed policy, approved by the human."""
    tmp = tmp_path_factory.mktemp("change")
    shipped = change_project.shipped_files

    def with_policy():
        human = tmp / "keys" / "human"                                   # the key TaskProject makes, before it exists here
        return {**shipped(), ".factory/policy.yaml": POLICY, ".factory/policy.yaml.sig": signed_policy(human, POLICY, tmp / "sig")}

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(change_project, "shipped_files", with_policy)
        made = VerifiedChange(tmp)
    made.approval = made.approve()
    made.approved_records = made.project.head()
    made.session = keygen(made.project.keys, "session")
    made.now = int(time.time())
    return made


def stamp(seconds):
    return datetime.fromtimestamp(seconds, timezone.utc).strftime(TIME)


def grant(change, parent, grant_id, key=None, hours=4, max_approvals=10, policy=None, by="owner@role-human"):
    data = yaml.safe_load(fixture("grant.yaml"))
    data.update(id=grant_id, by=by, session_key=public(key or change.session), created=stamp(change.now),
                valid_until=stamp(change.now + hours * 3600), max_approvals=max_approvals,
                policy=policy or change.module_policy_hash)
    return change.project.commit("factory-records", {f"sessions/{grant_id}.yaml": yaml.safe_dump(data, sort_keys=False).encode()},
                                 key=change.project.human, parents=[parent], move=False)


def session_approval(change, parent, approval_id, grant_id, *, commit=None, evidence=None, ref=TASK, policy=None,
                     key=None, covers=None, when=None):
    data = {"schema": "factory/approval/1", "id": approval_id, "created": stamp(change.now), "by": f"{grant_id}@role-session",
            "session": grant_id, "policy": policy or change.module_policy_hash,
            "covers": covers or [{"kind": "change", "ref": ref, "commit": commit or change.head, "evidence": evidence or change.evidence}]}
    folder = "states" if covers and covers[0].get("kind") != "change" else f"changes/{commit or change.head}"
    return change.project.commit("factory-records", {f"approvals/{folder}/{approval_id}.yaml": yaml.safe_dump(data, sort_keys=False).encode()},
                                 key=key or change.session, parents=[parent], move=False, when=when)


def session_rejection(change, parent, rejection_id, grant_id, *, commit=None, ref=TASK, policy=None, key=None, when=None, session=None):
    """A rejection as a session writes it (RC-005, O-8 as corrected on 6 Dec 2026): by the session, naming its grant and the policy."""
    commit = commit or change.head
    data = {"schema": "factory/rejection/1", "id": rejection_id, "created": stamp(change.now), "by": f"{grant_id}@role-session",
            "covers": [{"kind": "change", "ref": ref, "commit": commit}], "reason": "Not this way.",
            "session": session or grant_id, "policy": policy or change.module_policy_hash}
    return change.project.commit("factory-records", {f"rejections/changes/{commit}/{rejection_id}.yaml": yaml.safe_dump(data, sort_keys=False).encode()},
                                 key=key or change.session, parents=[parent], move=False, when=when)


def session_end(change, parent, end_id, grant_id, key=None):
    data = {"schema": "factory/session-end/1", "id": end_id, "created": stamp(change.now), "by": f"{grant_id}@role-session",
            "session": grant_id, "approvals": 0}
    return change.project.commit("factory-records", {f"sessions/ends/{end_id}.yaml": yaml.safe_dump(data, sort_keys=False).encode()},
                                 key=key or change.session, parents=[parent], move=False)


def decide(rule, change, records, *, now=None, head=None, trusted="refs/heads/main"):
    """The decisions of the module and of the gate script; both must say the same."""
    decisions = []
    for module, github in ((rule.module, change.github), (rule.copy, ForCopy(change.github))):
        decisions.append(module.check_merge(change.project.repo, change.project.repo, head or change.head, change.signers_file(),
                                            github, pull_request=PULL, records_ref=records, trusted_ref=trusted, now=now or change.now))
    as_tuples = [(d.passed, d.reasons, d.approval, d.evidence) for d in decisions]     # two modules, two Decision classes
    assert as_tuples[0] == as_tuples[1], decisions
    return decisions[0]


def refused(rule, change, records, word, **how):
    decision = decide(rule, change, records, **how)
    assert decision.passed is False and any(word in reason for reason in decision.reasons), (word, decision.reasons)
    return decision


@pytest.fixture(autouse=True)
def policy_hash(rule, change):
    change.module_policy_hash = "sha256:" + __import__("hashlib").sha256(POLICY).hexdigest()
    change.new_github()


# ------------------------------------------------------------- the gate itself

@pytest.mark.req("SR-047", "FR-172")
def test_the_shipped_gate_names_the_role_of_a_session(rule):
    assert GATE_KNOWS_SESSIONS in COPY.read_text(encoding="utf-8")          # what `factory session open` looks for
    assert rule.copy.ROLES_OF_KIND["approval"] == rule.copy.ROLES_OF_KIND["rejection"] == (rule.copy.ROLE_HUMAN, rule.copy.ROLE_SESSION)


@pytest.mark.req("SR-047")
def test_the_list_of_signers_never_names_a_session(rule):
    with pytest.raises(ValueError, match="never listed"):
        rule.module.parse_signers(b"SES-20261205T090000Z-5e5510@role-session ssh-ed25519 AAAA\n")


# ------------------------------------------------------- what passes, what counts

@pytest.mark.req("FR-033", "SR-047")
def test_an_approval_with_the_human_key_passes_as_before(rule, change):
    decision = decide(rule, change, change.approved_records)
    assert (decision.passed, decision.approval, decision.evidence) == (True, change.approval, change.evidence)


@pytest.mark.req("FR-173", "SR-047")
def test_a_session_approval_counts_with_a_grant_inside_the_policy_before_valid_until_within_the_count_and_with_passed_evidence(rule, change):
    granted = grant(change, change.verified_records, new_id("SES", 1))
    approved = session_approval(change, granted, new_id("APR", 101), new_id("SES", 1))
    decision = decide(rule, change, approved)
    assert (decision.passed, decision.approval, decision.evidence) == (True, new_id("APR", 101), change.evidence)
    again = session_approval(change, approved, new_id("APR", 102), new_id("SES", 1))     # a second one, still within the count
    assert decide(rule, change, again).passed


@pytest.mark.req("FR-173", "SR-047")
@pytest.mark.parametrize("case", ["no grant", "other policy", "task not allowed", "grant too long", "grant too many",
                                  "after valid_until", "committed after valid_until", "ended", "beyond the count"])
def test_a_session_approval_that_fails_a_condition_of_the_grant_or_the_policy_is_refused_alone(rule, change, case):
    base, ses = change.verified_records, new_id("SES", 2)
    if case == "no grant":
        approved = session_approval(change, base, new_id("APR", 110), ses)
        refused(rule, change, approved, "no good signature of a permitted signer")
        return
    if case == "other policy":
        granted = grant(change, base, ses, policy="sha256:" + "0" * 64)
        approved = session_approval(change, granted, new_id("APR", 111), ses, policy="sha256:" + "0" * 64)
        word = "the policy of the default branch is"
    elif case == "task not allowed":
        granted = grant(change, base, ses)
        approved = session_approval(change, granted, new_id("APR", 112), ses, ref="TASK-0002")
        word = "does not allow a session to decide on TASK-0002"
    elif case == "grant too long":
        granted = grant(change, base, ses, hours=5)
        approved = session_approval(change, granted, new_id("APR", 113), ses)
        word = "exceeds the policy or the bounds"
    elif case == "grant too many":
        granted = grant(change, base, ses, max_approvals=11)
        approved = session_approval(change, granted, new_id("APR", 114), ses)
        word = "exceeds the policy or the bounds"
    elif case == "after valid_until":
        granted = grant(change, base, ses)
        approved = session_approval(change, granted, new_id("APR", 115), ses)
        refused(rule, change, approved, "which has passed", now=change.now + 4 * 3600 + 1)
        assert decide(rule, change, approved).passed                       # the same records, in time
        return
    elif case == "committed after valid_until":
        granted = grant(change, base, ses, hours=1)
        approved = session_approval(change, granted, new_id("APR", 116), ses, when=change.now + 3601)
        refused(rule, change, approved, "after the session", now=change.now + 3700)
        return
    elif case == "ended":
        granted = grant(change, base, ses)
        ended = session_end(change, granted, new_id("END", 1), ses)
        approved = session_approval(change, ended, new_id("APR", 117), ses)
        word = f"ended with {new_id('END', 1)}"
    else:
        granted = grant(change, base, ses, max_approvals=1)
        first = session_approval(change, granted, new_id("APR", 118), ses, commit="1" * 40)      # of another commit
        approved = session_approval(change, first, new_id("APR", 119), ses)
        word = "number 2 of the session"
    decision = refused(rule, change, approved, word)
    assert all(reason.startswith(f"{new_id('APR', 1)[:4]}") or "records commit" not in reason for reason in decision.reasons)
    assert not any("records commit" in reason for reason in decision.reasons)     # the branch stays valid


@pytest.mark.req("FR-171", "SR-047")
def test_a_policy_without_a_valid_signature_of_a_human_approver_is_no_policy(rule, change, tmp_path):
    project = change.project
    cases = {
        "unsigned": {".factory/policy.yaml.sig": None},
        "signed by a guest": {".factory/policy.yaml.sig": signed_policy(project.guest, POLICY, tmp_path / "guest")},
        "other bytes": {".factory/policy.yaml": POLICY + b"# changed\n"},
        # above the bound of twelve hours (FR-171 as reworded by RC-020; eight hours before it)
        "too long": {".factory/policy.yaml": POLICY.replace(b"max_hours: 4", b"max_hours: 13"),
                     ".factory/policy.yaml.sig": signed_policy(project.human, POLICY.replace(b"max_hours: 4", b"max_hours: 13"), tmp_path / "long")},
    }
    signers = change.signers_file()
    for name, files in cases.items():
        commit = project.commit("main", files, move=False)
        for module in (rule.module, rule.copy):
            problem, policy = module._policy(project.repo, commit, signers, ("owner@role-human",))
            assert problem and policy is None, (name, problem)
    problem, policy = rule.module._policy(project.repo, project.main, signers, ("owner@role-human",))
    assert problem is None and policy == {"hash": change.module_policy_hash, "session": yaml.safe_load(POLICY)["session"]}


# ------------------------------------------------- the five never cases of RC-005, section 5

@pytest.mark.req("SR-047", "FR-033")
def test_never_1_a_session_approval_without_passed_evidence_for_the_head_does_not_pass(rule, change):
    failed = change.forged_evidence(new_id("EV", 21), result="failed")
    granted = grant(change, failed, new_id("SES", 3))
    approved = session_approval(change, granted, new_id("APR", 121), new_id("SES", 3), evidence=new_id("EV", 21))
    refused(rule, change, approved, "has the result 'failed', not 'passed'")
    missing = session_approval(change, granted, new_id("APR", 122), new_id("SES", 3), evidence=new_id("EV", 99))
    refused(rule, change, missing, "is not on the records branch")


@pytest.mark.req("SR-047", "SR-006")
def test_never_2_an_owner_change_signed_with_a_session_key_is_not_an_owner_change(rule, change):
    head = change.project.commit("owner/with-session-key", {"tasks/TASK-0003.yaml": fixture("task.yaml").replace(b"TASK-0001", b"TASK-0003")},
                                 key=change.session, parents=[change.project.main], move=False)
    for module in (rule.module, rule.copy):
        problems = module.check_owner_change(change.project.repo, change.project.main, head, change.now)
        assert problems and "no good signature of a key of owner@role-human" in problems[0], problems


@pytest.mark.req("SR-047", "FR-030")
def test_never_3_an_approval_of_states_signed_with_a_session_key_does_not_count_under_a_policy_that_does_not_list_it(rule, change):
    granted = grant(change, change.verified_records, new_id("SES", 4))
    states = yaml.safe_load(fixture("approval-states.yaml"))["covers"]
    approved = session_approval(change, granted, new_id("APR", 131), new_id("SES", 4), covers=states)
    decision = refused(rule, change, approved, "no approval of a change exists")
    assert not any("records commit" in reason for reason in decision.reasons)        # the branch stays valid (ADR-0022, d)
    signers, approvers = change.signers_file(), ("owner@role-human",)
    for module in (rule.module, rule.copy):
        records = module.read_records(change.project.repo, approved, signers, approvers, change.now)
        problems = module._session_problems(records[-1], records, change.project.repo, change.project.main, signers, approvers,
                                            change.now, "owner/trusscalc")
        assert "the policy does not allow a session to approve the states of a task" in problems, problems


@pytest.mark.req("SR-047", "FR-066")
@pytest.mark.parametrize("kind", ["decision", "grant"])
def test_never_4_a_grant_or_a_decision_naming_no_session_signed_with_a_session_key_makes_the_records_invalid(rule, change, kind):
    ses = new_id("SES", 5)
    granted = grant(change, change.verified_records, ses)
    if kind == "decision":
        data = yaml.safe_load(fixture("decision.yaml"))
        data.update(id=new_id("DEC", 11), by=f"{ses}@role-session")
        path = f"decisions/{new_id('DEC', 11)}.yaml"
    else:
        data = yaml.safe_load(fixture("grant.yaml"))
        data.update(id=new_id("SES", 6), by=f"{ses}@role-session", session_key=public(change.session))
        path = f"sessions/{new_id('SES', 6)}.yaml"
    forged = change.project.commit("factory-records", {path: yaml.safe_dump(data, sort_keys=False).encode()},
                                   key=change.session, parents=[granted], move=False)
    # A decision may be signed in a session since ADR-0022, but only one that names the session (record-formats.md, 6).
    refused(rule, change, forged, "role human, but the commit is signed by" if kind == "grant" else f"names the session None, but the commit "
            f"is signed with the key of {ses}")


# ----------------------------------------- a rejection in a session (RC-005, O-8 as corrected on 6 Dec 2026)

@pytest.mark.req("SR-047", "FR-034", "FR-174")
def test_a_session_rejection_counts_like_one_of_the_human_key_and_stands_after_the_session(rule, change):
    ses = new_id("SES", 8)
    granted = grant(change, change.approved_records, ses)                     # the human approved; the session rejects
    rejected = session_rejection(change, granted, new_id("REJ", 21), ses)
    decision = refused(rule, change, rejected, f"was rejected by {ses}@role-session with {new_id('REJ', 21)}: Not this way.")
    assert len(decision.reasons) == 1
    refused(rule, change, rejected, "was rejected by", now=change.now + 5 * 3600)       # the session is over; the rejection stands
    ended = session_end(change, rejected, new_id("END", 3), ses)                           # ended after it; the rejection stands
    refused(rule, change, ended, "was rejected by")


@pytest.mark.req("SR-047", "FR-034", "FR-174")
@pytest.mark.parametrize("case", ["other policy", "task not allowed", "committed after valid_until", "ended before", "beyond the count",
                                  "another session"])
def test_a_session_rejection_outside_its_grant_or_its_policy_does_not_count_and_the_branch_stays_valid(rule, change, case):
    base, ses = change.approved_records, new_id("SES", 9)
    if case == "other policy":
        granted = grant(change, base, ses, policy="sha256:" + "0" * 64)
        rejected = session_rejection(change, granted, new_id("REJ", 31), ses, policy="sha256:" + "0" * 64)
    elif case == "task not allowed":
        granted = grant(change, base, ses)
        rejected = session_rejection(change, granted, new_id("REJ", 32), ses, ref="TASK-0002")
    elif case == "committed after valid_until":
        granted = grant(change, base, ses, hours=1)
        rejected = session_rejection(change, granted, new_id("REJ", 33), ses, when=change.now + 3601)
    elif case == "ended before":
        granted = grant(change, base, ses)
        ended = session_end(change, granted, new_id("END", 4), ses)
        rejected = session_rejection(change, ended, new_id("REJ", 34), ses)
    elif case == "beyond the count":
        granted = grant(change, base, ses, max_approvals=1)
        first = session_approval(change, granted, new_id("APR", 151), ses, commit="1" * 40)        # of another commit
        rejected = session_rejection(change, first, new_id("REJ", 35), ses)
    else:
        other = new_id("SES", 10)
        granted = grant(change, base, ses)
        rejected = session_rejection(change, granted, new_id("REJ", 36), ses, session=other)     # names another session: invalid
        refused(rule, change, rejected, f"names the session {other}, but the commit is signed with the key of {ses}")
        return
    decision = decide(rule, change, rejected, now=change.now + 3700 if case == "committed after valid_until" else None)
    assert (decision.passed, decision.approval) == (True, change.approval), decision        # the approval of the human counts


@pytest.mark.req("SR-047", "FR-173", "FR-174")
def test_a_session_rejection_counts_toward_the_count_of_the_session(rule, change):
    ses = new_id("SES", 11)
    granted = grant(change, change.verified_records, ses, max_approvals=1)
    rejected = session_rejection(change, granted, new_id("REJ", 41), ses, commit="1" * 40)            # of another commit
    approved = session_approval(change, rejected, new_id("APR", 161), ses)
    refused(rule, change, approved, "number 2 of the session")


@pytest.mark.req("SR-047", "FR-172")
def test_an_end_record_after_the_last_decision_of_a_session_is_valid_and_does_not_count_toward_the_limit(rule, change):
    ses = new_id("SES", 12)
    granted = grant(change, change.approved_records, ses, max_approvals=1)                              # the human approved
    approved = session_approval(change, granted, new_id("APR", 171), ses, commit="1" * 40)             # the one decision
    ended = session_end(change, approved, new_id("END", 5), ses)                                        # written all the same
    decision = decide(rule, change, ended)
    assert (decision.passed, decision.approval) == (True, change.approval), decision                    # the branch is valid


@pytest.mark.req("SR-047", "FR-031")
def test_never_5_one_approval_decides_one_change_only(rule, change):
    ses = new_id("SES", 7)
    granted = grant(change, change.verified_records, ses)
    two = [{"kind": "change", "ref": TASK, "commit": change.head, "evidence": change.evidence},
           {"kind": "change", "ref": TASK, "commit": "1" * 40, "evidence": change.evidence}]
    approved = session_approval(change, granted, new_id("APR", 141), ses, covers=two)
    refused(rule, change, approved, "must cover exactly one change")


# ------------------------------------------------- the end of a session and what it gave before (RC-023, issue #182)

HOURS = 3600


def approved_then_ended(change, number, ends=1, **how):
    """A grant, an approval in its session, and after it the end records; the identifier of the session, and the last commit."""
    ses = new_id("SES", number)
    last = session_approval(change, grant(change, change.verified_records, ses), new_id("APR", number), ses, **how)
    for end in range(ends):
        last = session_end(change, last, new_id("END", number + end), ses)
    return ses, last


@pytest.mark.req("SR-047", "SR-056")
@pytest.mark.parametrize("ends", [1, 2])
def test_an_approval_before_the_end_record_counts_until_the_time_of_the_grant_and_not_a_second_longer(rule, change, ends):
    _, ended = approved_then_ended(change, 200, ends)
    decision = decide(rule, change, ended, now=change.now + 4 * HOURS - 1)
    assert (decision.passed, decision.approval) == (True, new_id("APR", 200)), decision
    for late in (change.now + 4 * HOURS, change.now + 5 * HOURS):
        assert len(refused(rule, change, ended, "which has passed", now=late).reasons) == 1


@pytest.mark.req("SR-047")
def test_an_approval_after_the_first_end_record_is_refused_whatever_time_it_names(rule, change):
    """The order of the branch decides: the approval claims an earlier time than the end, and a second end follows it."""
    ses, ended = approved_then_ended(change, 210, commit="1" * 40)                       # the one before the end is of another commit
    after = session_approval(change, ended, new_id("APR", 212), ses)
    assert yaml.safe_load(change.stored(f"approvals/changes/{change.head}/{new_id('APR', 212)}.yaml", after))["created"] == stamp(change.now)
    again = session_end(change, after, new_id("END", 213), ses)
    for records in (after, again):
        assert refused(rule, change, records, f"ended with {new_id('END', 210)}").reasons == (
            f"{new_id('APR', 212)}: the session {ses} ended with {new_id('END', 210)}",)


@pytest.mark.req("SR-047")
def test_an_approval_in_one_commit_with_the_end_record_is_refused(rule, change):
    ses, approved = approved_then_ended(change, 215, ends=0)
    ended = session_end(change, approved, new_id("END", 215), ses)
    paths = [f"approvals/changes/{change.head}/{new_id('APR', 215)}.yaml", f"sessions/ends/{new_id('END', 215)}.yaml"]
    parent = change.project.git("rev-parse", f"{approved}^").strip()
    both = change.project.commit("factory-records", {path: change.stored(path, ended) for path in paths}, key=change.session,
                                 parents=[parent], move=False)
    refused(rule, change, both, f"records commit {both}")


@pytest.mark.req("SR-047")
@pytest.mark.parametrize("case, word", [("other policy", "the policy of the default branch is"), ("task", "to decide on TASK-0002"),
                                        ("evidence", "is not on the records branch"), ("count", "number 2 of the session"),
                                        ("committed after valid_until", "after the session")])
def test_every_other_condition_still_holds_for_an_approval_before_the_end_record(rule, change, case, word):
    ses = new_id("SES", 220)
    how = {"other policy": {"policy": "sha256:" + "0" * 64}, "task": {"ref": "TASK-0002"}, "evidence": {"evidence": new_id("EV", 99)},
           "committed after valid_until": {"when": change.now + HOURS + 1}}.get(case, {})
    parent = grant(change, change.verified_records, ses, hours=1, max_approvals=1, policy=how.get("policy"))
    if case == "count":
        parent = session_approval(change, parent, new_id("APR", 220), ses, commit="1" * 40)
    approved = session_approval(change, parent, new_id("APR", 221), ses, **how)
    ended = session_end(change, approved, new_id("END", 221), ses)
    decision = refused(rule, change, ended, word, now=change.now + HOURS + 2 if "when" in how else None)
    assert not any("records commit" in reason for reason in decision.reasons)                   # the branch stays valid


@pytest.mark.req("SR-047", "FR-034")
def test_a_rejection_with_the_human_key_after_the_end_takes_the_approval_back_and_one_of_the_ended_session_does_not(rule, change):
    ses, ended = approved_then_ended(change, 230)
    of_the_session = session_rejection(change, ended, new_id("REJ", 230), ses)
    assert decide(rule, change, of_the_session).approval == new_id("APR", 230)
    data = {"schema": "factory/rejection/1", "id": new_id("REJ", 231), "created": stamp(change.now), "by": "owner@role-human",
            "covers": [{"kind": "change", "ref": TASK, "commit": change.head}], "reason": "Taken back."}
    taken_back = change.project.commit("factory-records", {f"rejections/changes/{change.head}/{data['id']}.yaml": yaml.safe_dump(data).encode()},
                                       key=change.project.human, parents=[ended], move=False)
    refused(rule, change, taken_back, f"was rejected by owner@role-human with {new_id('REJ', 231)}: Taken back.")


# ------------------------------------------------- the records the core writes: what still merges, and what is approved again

def approved_by_the_core(made, max_approvals=10):
    """A change approved in an open session of the core, and a second one with passed evidence; returns their runs."""
    policy = POLICY.replace(b"[TASK-0001]", b"all").replace(b"max_approvals: 10", b"max_approvals: %d" % max_approvals)
    on_main(made, policy)
    run, other = made.to_evidence(TASK), made.to_evidence(OTHER_TASK)
    made.head = next(r for r in made.records("run") if r.id == run).data["implementation_commit"]
    made.pull = next(p["number"] for p in made.github.pulls if p["head"]["sha"] == made.head)
    assert made.factory("session", "open").code == 0
    assert made.factory("approve", "change", run).code == 0
    return run, other


def stop_of_the_server(made):
    """The stop of the server asks the core for the close, as `PlanService` starts it."""
    def core(words, answer, terminal):
        assert words[3:5] == ["session", "close"]
        assert made.factory(*words[3:]).code == 0
        return SimpleNamespace(wait=lambda timeout: 0, poll=lambda: 0)
    PlanService(core, sessions=lambda: [made.project.repo]).stop()


@pytest.mark.req("SR-047", "SR-056", "FR-032", "FR-172")
@pytest.mark.parametrize("ended_by", ["close", "stop of the server", "last signature"])
def test_a_change_approved_in_a_session_merges_after_its_end(tmp_path, monkeypatch, capsys, ended_by):
    """Issue #182, RC-023: module, gate script and `factory merge` agree, and no second approval is needed or written."""
    made = CliProject(tmp_path, monkeypatch, capsys)
    run, other = approved_by_the_core(made, max_approvals=2)
    if ended_by == "stop of the server":
        stop_of_the_server(made)
    else:
        assert made.factory(*(("session", "close") if ended_by == "close" else ("approve", "change", other))).code == 0
    assert len(made.records("session-end")) == 1
    approval = next(a for a in change_approvals(made) if a.data["covers"][0]["commit"] == made.head)
    decision = decide_in_project(made, made.project.head(), now=int(time.time()))
    assert (decision.passed, decision.approval) == (True, approval.id), decision
    again = made.factory("approve", "change", run, "--json")
    assert again.json["outcome"] == "nothing_to_do" and again.json["next"]["command"] == f"factory merge {run}", again
    merged = made.factory("merge", run, "--json")
    assert merged.code == 0 and merged.json["data"]["merged"] is True, merged


@pytest.mark.req("SR-047", "FR-034")
def test_the_owner_takes_an_approval_of_an_ended_session_back_with_the_human_key(tmp_path, monkeypatch, capsys):
    made = CliProject(tmp_path, monkeypatch, capsys)
    run, _ = approved_by_the_core(made)
    assert made.factory("session", "close").code == 0
    assert made.factory("reject", run, "--reason", "Taken back.").code == 0
    assert made.records("rejection")[-1].signer == "owner@role-human"
    assert not decide_in_project(made, made.project.head(), now=int(time.time())).passed
    assert made.factory("merge", run).code == 1
    assert made.factory("approve", "change", run, "--json").json["outcome"] == "nothing_to_do" and len(change_approvals(made)) == 1


@pytest.mark.req("FR-033", "FR-173", "SR-047")
def test_after_the_time_of_the_grant_a_change_is_refused_and_approved_again_and_merges(tmp_path, monkeypatch, capsys):
    """Issue #182: what is lost with the time of the session is named at the refused merge, and a second approval lifts it."""
    made = CliProject(tmp_path, monkeypatch, capsys)
    run, _ = approved_by_the_core(made)
    assert made.factory("session", "close").code == 0
    made.clock.advance(4 * 60 + 1)
    late = merge_rule._time_of(made.records("grant")[0].data["valid_until"])                  # the first second that is too late
    monkeypatch.setattr(merge_rule, "time", SimpleNamespace(time=lambda: late, strptime=time.strptime))
    refused_merge = made.factory("merge", run, "--json")
    assert refused_merge.code == 1 and "which has passed" in refused_merge.json["error"]["text"], refused_merge
    assert refused_merge.json["next"]["command"] == f"factory approve change {run}"
    assert made.factory("approve", "change", run).code == 0
    second = [a for a in change_approvals(made) if a.data["covers"][0]["commit"] == made.head][-1]
    decision = decide_in_project(made, made.project.head(), now=late)
    assert second.signer == "owner@role-human" and (decision.passed, decision.approval) == (True, second.id), decision
    assert made.factory("merge", run, "--json").json["data"]["merged"] is True
