"""Tests of a session: a key of its own approves changes under a signed policy (RC-005, FR-171 to FR-173, SR-047; ADR-0013).

Every key is a throwaway key made in the temporary folder of the test. The
policy is signed with the test human key in the namespace of policies, as the
owner would sign it. The gate on the default branch is the shipped gate, which
knows sessions since 6 Dec 2026: `factory session open` refuses with a gate of
before that day.
Nothing here merges: whether a session approval counts for a merge is the
rule of the gate (tests/unit/test_merge_rule_sessions.py).
"""

import shutil
import subprocess
from datetime import timedelta
from pathlib import Path

import pytest
import yaml

from factory.application import config, seams
from factory.application.carry_on import carry_on
from factory.application.context import Context
from factory import session as session_module
from factory.cli import commands
from factory.cli.output import said
from factory.merge import shipped_files
from factory.records_branch import RecordsBranch, RecordsInvalid, WriteRefused
from helpers.cli_project import CliProject
from helpers.packages import remote_refs
from helpers.records_project import APPROVED_COMMIT, PATHS, Project, fixture, keygen, public, signed_policy
from helpers.task_project import OTHER_TASK, TASK

POLICY = b"""schema: factory/policy/1
project: trusscalc
session:
  approves: [change]
  tasks: all
  max_hours: 4
  max_approvals: 10
"""
GRANT = "SES-20261205T090000Z-5e5510"                 # the grant of the fixtures
SESSION = f"{GRANT}@role-session"
TIME = "%Y-%m-%dT%H:%M:%SZ"


@pytest.fixture
def made(tmp_path, monkeypatch, capsys):
    return CliProject(tmp_path, monkeypatch, capsys)


def gate_of_yesterday() -> bytes:
    """The shipped gate without the role of a session, as every project had it before 6 Dec 2026."""
    return shipped_files()[".factory/gate/approval_gate.py"].replace(session_module.GATE_KNOWS_SESSIONS.encode("ascii"), b"")


def on_main(made, policy=POLICY, key=None, signature=None):
    """The policy and its signature on the default branch, here and on origin; the shipped gate there knows sessions."""
    made.project.commit("main", {".factory/policy.yaml": policy,
                                 ".factory/policy.yaml.sig": signature or signed_policy(key or made.project.human, policy, made.tmp / "sig")})
    made.project.git("push", "--quiet", "origin", "main")


def key_files(made) -> tuple[Path, Path]:
    key = session_module.key_file(made.project.repo)
    return key, key.with_name("key.pub")


def change_approvals(made):
    return [r for r in made.records("approval") if r.data["covers"][0]["kind"] == "change"]


def valid_until(made) -> str:
    return (made.clock.now() + timedelta(hours=4)).strftime(TIME)


def opened(made, *tasks, **policy_changes) -> list[str]:
    """One run with passed evidence per task and an open session; returns the runs."""
    runs = [made.to_evidence(task) for task in tasks or (TASK,)]
    policy = yaml.safe_load(POLICY)
    policy["session"].update(policy_changes)
    on_main(made, yaml.safe_dump(policy, sort_keys=False).encode())
    assert made.factory("session", "open").code == 0
    return runs


# -------------------------------------------------------------- the session

@pytest.mark.req("FR-172")
def test_open_approve_and_close_with_the_human_key_once_and_the_session_key_for_the_approval_and_the_end(made):
    run = made.to_evidence()
    on_main(made)
    signed_with, write = [], RecordsBranch.write_record

    def spy(self, record, path, key):
        signed_with.append((path.split("/")[0], "human" if Path(key) == made.project.human else "session"))
        return write(self, record, path, key)

    made.monkeypatch.setattr(RecordsBranch, "write_record", spy)

    answer = made.factory("session", "open")
    assert answer.code == 0, answer
    (grant,) = made.records("grant")
    key, pub = key_files(made)
    assert key.is_file() and pub.is_file()
    assert grant.data["session_key"] == public(key) and grant.data["policy"] == session_module.policy_hash(POLICY)
    assert grant.data["valid_until"] == valid_until(made) and grant.data["max_approvals"] == 10
    assert grant.data["by"] == "owner@role-human" and grant.signer == "owner@role-human"
    assert signed_with == [("sessions", "human")]
    assert f"signs: grant of the session {grant.id}, as owner@role-human" in answer.text
    assert said(f"session {grant.id} open until {grant.data['valid_until']}, 10 approvals") in answer.out

    status = made.factory("session", "status", "--json")           # `.json` checks the answer against its schema
    assert status.json["data"] == {"open": True, "session": grant.id, "valid_until": grant.data["valid_until"],
                                   "approvals_left": 10, "ended": [], "plans": [],
                                   "policy": {"hash": grant.data["policy"], "tasks": "all", "max_hours": 4, "max_approvals": 10,
                                              "approves": ["change"], "plans": None, "projects": None, "budget_per_plan_usd": None}}

    approved = made.factory("approve", "change", run)
    assert approved.code == 0 and approved.next == f"factory merge {run}", approved
    assert f"as {grant.id}@role-session (session {grant.id}, without the passphrase)" in approved.text
    (approval,) = change_approvals(made)
    assert approval.data["by"] == f"{grant.id}@role-session" and approval.signer == approval.data["by"]
    assert approval.data["session"] == grant.id and approval.data["policy"] == grant.data["policy"]
    assert signed_with[-1] == ("approvals", "session")
    assert made.factory("session", "status", "--json").json["data"]["approvals_left"] == 9

    again = made.factory("approve", "change", run)
    assert again.code == 0 and "exists already" in again.out and len(change_approvals(made)) == 1

    closed = made.factory("session", "close")
    assert closed.code == 0, closed
    (end,) = made.records("session-end")
    assert end.data["by"] == f"{grant.id}@role-session" and end.data["session"] == grant.id and end.data["approvals"] == 1
    assert end.signer == f"{grant.id}@role-session" and signed_with[-1] == ("sessions", "session")
    assert not key.exists() and not pub.exists()
    assert "no session is open" in made.factory("session", "status").out
    once_more = made.factory("session", "close")
    assert once_more.code == 0 and "nothing was written" in once_more.out and len(made.records("session-end")) == 1
    assert remote_refs(made.remote)["refs/heads/factory-records"] == made.project.head()   # every record is pushed


class WallClock:
    """The clock of the machine as the opening sees it: `ahead` seconds before the time of the newest record, until it sleeps."""

    def __init__(self, made, ahead):
        self.made, self.ahead, self.slept = made, ahead, []

    def time(self):
        return int(self.made.project.git("log", "-1", "--format=%ct", "factory-records")) - self.ahead + sum(self.slept)

    def sleep(self, seconds):
        self.slept.append(seconds)


@pytest.mark.req("FR-172", "SR-056")
@pytest.mark.parametrize("ahead, waits", [(0.7, True), (0, False), (30, False)])
def test_open_returns_when_the_time_of_its_grant_has_begun_and_never_waits_long(made, monkeypatch, ahead, waits):
    """Pull requests #157 and #197: a grant dated a second ahead made the gate refuse a draft approved at once."""
    from factory.application import session as sessions
    on_main(made)
    clock = WallClock(made, ahead)
    monkeypatch.setattr(sessions, "time", clock, raising=False)
    answer = made.factory("session", "open")
    assert answer.code == 0 and ("the session begins at" in answer.out) is (ahead == 30), answer
    assert (0.7 <= sum(clock.slept) <= 1) if waits else clock.slept == []


@pytest.mark.req("FR-172")
def test_a_second_open_writes_no_second_grant_and_every_answer_validates(made):
    (run,) = opened(made)
    (grant,) = made.records("grant")
    second = made.factory("session", "open", "--json")
    assert second.code == 0 and second.json["outcome"] == "nothing_to_do" and second.json["data"]["session"] == grant.id
    assert len(made.records("grant")) == 1
    for arguments in (["approve", "change", run], ["session", "status"], ["session", "close"]):
        answer = made.factory(*arguments, "--json")
        assert answer.code == 0 and answer.json["outcome"] == "done", answer


@pytest.mark.req("SR-047")
def test_nothing_of_the_private_key_reaches_an_output_a_record_or_the_remote(made):
    run = made.to_evidence()
    on_main(made)
    answers = [made.factory("session", "open"), made.factory("session", "status", "--json")]
    key, _ = key_files(made)
    private = [line for line in key.read_text(encoding="utf-8").splitlines() if not line.startswith("-----")]
    assert private and all(len(line) > 20 for line in private)
    answers += [made.factory("approve", "change", run), made.factory("session", "status"), made.factory("session", "close")]
    everything = "".join(answer.text for answer in answers)
    branch = made.project.git("log", "-p", "--format=%B", "factory-records")
    for line in private:
        assert line not in everything and line not in branch
    assert "PRIVATE KEY" not in everything and "PRIVATE KEY" not in branch
    assert str(key.parent) not in branch                     # the folder of the key is nothing a record needs


@pytest.mark.req("FR-172")
def test_open_is_refused_without_a_valid_signed_policy_or_a_gate_that_knows_sessions_and_makes_no_key(made, tmp_path):
    made.to_evidence()
    refused = made.factory("session", "open")                                        # no policy at all
    assert refused.code == 1 and "REFUSED (policy_invalid)" in refused.out and "does not exist" in refused.out, refused

    on_main(made, policy=POLICY.replace(b"max_hours: 4", b"max_hours: 13"))        # a policy outside the bounds (ADR-0022: twelve)
    refused = made.factory("session", "open")
    assert refused.code == 1 and "REFUSED (policy_invalid)" in refused.out and "max_hours" in refused.out

    on_main(made, key=made.project.guest)                                           # signed by a human who is no approver
    refused = made.factory("session", "open")
    assert refused.code == 1 and "verifies for no human approver" in refused.out

    on_main(made, signature=signed_policy(made.project.human, POLICY + b"# changed\n", tmp_path / "other"))
    refused = made.factory("session", "open")                                        # a signature of other bytes
    assert refused.code == 1 and "verifies for no human approver" in refused.out

    on_main(made)
    made.project.commit("main", {".factory/gate/approval_gate.py": gate_of_yesterday()})     # a project with the gate of before
    refused = made.factory("session", "open")
    assert refused.code == 1 and "REFUSED (gate_without_sessions)" in refused.out and "ADR-0008" in refused.out

    assert made.records("grant") == [] and not key_files(made)[0].exists()


# ------------------------------------------------------------ the refusals

@pytest.mark.req("FR-173")
def test_approval_after_valid_until_is_refused_and_close_writes_no_end_record(made):
    (run,) = opened(made)
    made.clock.advance(4 * 60 + 1)
    refused = made.factory("approve", "change", run)
    assert refused.code == 1 and "REFUSED (change_refused)" in refused.out and "which has passed" in refused.out
    assert change_approvals(made) == []
    status = made.factory("session", "status", "--json").json["data"]
    assert status["open"] is False and any("has passed" in reason for reason in status["ended"])
    closed = made.factory("session", "close")
    assert closed.code == 0 and "had ended" in closed.out and made.records("session-end") == []
    assert not key_files(made)[0].exists()


@pytest.mark.req("FR-173", "SR-056")
def test_the_count_of_a_session_takes_approvals_rejections_decisions_and_plan_controls_alike(made):
    opened(made, max_approvals=2)
    (grant,) = made.records("grant")
    session = session_module.find_open(made.project.repo, made.project.read())
    now = int(made.clock.now().timestamp())
    for first, second in (("approval", "rejection"), ("decision", "plan-control")):
        assert session.problems([_counted(grant.id, first)], now) == []
        beyond = session.problems([_counted(grant.id, first), _counted(grant.id, second)], now)
        assert any("has given its 2 decisions" in problem for problem in beyond), beyond


def _counted(grant_id, kind):
    """A record of this kind that names the session, for the check of the core alone."""
    from factory.records_branch import Record
    return Record(kind, f"X-{kind}", f"{kind}/x.yaml", "0" * 40, f"{grant_id}@role-session", {"session": grant_id}, ())


@pytest.mark.req("FR-172", "FR-173", "SR-056")
def test_a_session_that_gave_all_its_signatures_ends_with_its_end_record_and_its_key_deleted(made):
    first, second = opened(made, TASK, OTHER_TASK, max_approvals=1)
    (grant,) = made.records("grant")
    approved = made.factory("approve", "change", first)
    assert approved.code == 0 and f"the session {grant.id} has given its 1 signatures and has ended with END-" in approved.out
    (end,) = made.records("session-end")                                    # ADR-0022, (e): the count ends the session
    assert end.data["session"] == grant.id and end.data["approvals"] == 1 and end.signer == f"{grant.id}@role-session"
    assert not key_files(made)[0].exists() and "no session is open" in made.factory("session", "status").out
    assert made.factory("approve", "change", second, "--session", "--json").json["error"]["code"] == "no_session"    # it is over
    closed = made.factory("session", "close", "--json")
    assert closed.json["outcome"] == "nothing_to_do" and len(made.records("session-end")) == 1


@pytest.mark.req("FR-173")
def test_states_are_approved_with_the_human_key_also_while_a_session_is_open(made):
    opened(made)
    signed_with, write = [], RecordsBranch.write_record

    def spy(self, record, path, key):
        signed_with.append(Path(key) == made.project.human)
        return write(self, record, path, key)

    made.monkeypatch.setattr(RecordsBranch, "write_record", spy)
    assert made.factory("approve", "task", OTHER_TASK).code == 0
    states = [r for r in made.records("approval") if r.data["covers"][0]["kind"] != "change"]
    assert states[-1].data["by"] == "owner@role-human" and "session" not in states[-1].data and signed_with == [True]


@pytest.mark.req("FR-173")
def test_approval_without_passed_evidence_is_refused(tmp_path, monkeypatch, capsys):
    made = CliProject(tmp_path, monkeypatch, capsys, verification="failed")
    run = made.to_evidence()
    on_main(made)
    assert made.factory("session", "open").code == 0
    refused = made.factory("approve", "change", run)
    assert refused.code == 1 and "no passed evidence" in refused.out and change_approvals(made) == []


@pytest.mark.req("FR-173")
def test_a_key_file_without_a_grant_approves_nothing_and_close_deletes_it(made):
    run = made.to_evidence()
    on_main(made)
    session_module.make_key(made.project.repo)                      # a key nobody granted
    refused = made.factory("approve", "change", run)
    assert refused.code == 1 and "REFUSED (session_without_grant)" in refused.out and change_approvals(made) == []
    assert refused.next == "factory session close"
    assert made.factory("session", "status").code == 1
    closed = made.factory("session", "close")
    assert closed.code == 0 and "it is deleted" in closed.out and not key_files(made)[0].exists()


@pytest.mark.req("FR-173")
def test_approval_after_the_close_is_refused_although_the_key_was_copied(made):
    (run,) = opened(made)
    key, pub = key_files(made)
    kept = made.tmp / "kept"
    kept.mkdir()
    shutil.copy(key, kept / "key")
    shutil.copy(pub, kept / "key.pub")
    assert made.factory("session", "close").code == 0
    shutil.copy(kept / "key", key)
    shutil.copy(kept / "key.pub", pub)
    refused = made.factory("approve", "change", run)
    (end,) = made.records("session-end")
    assert refused.code == 1 and f"ended with {end.id}" in refused.out and change_approvals(made) == []
    closed = made.factory("session", "close")
    assert closed.code == 0 and len(made.records("session-end")) == 1 and not key.exists()


@pytest.mark.req("FR-171")
def test_approval_is_refused_when_the_policy_changed_or_does_not_allow_the_task(made):
    (run,) = opened(made, tasks=[OTHER_TASK])
    refused = made.factory("approve", "change", run)
    assert refused.code == 1 and f"does not allow a session to decide on {TASK}" in refused.out
    on_main(made)                                                    # another policy on the default branch, signed as well
    refused = made.factory("approve", "change", run)
    assert refused.code == 1 and "is not the one the session was opened under" in refused.out
    assert change_approvals(made) == []


# --------------------------------------------------------- the key on disk

@pytest.mark.req("FR-172")
def test_delete_key_tries_again_when_windows_holds_the_file_for_a_moment(tmp_path, monkeypatch):
    project = Project(tmp_path)
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "state"))
    key = session_module.make_key(project.repo)
    assert key.is_file()
    refusals, unlink, waited = [1], Path.unlink, []

    def held(self, missing_ok=False):
        if refusals and self == key:
            refusals.pop()
            raise PermissionError(32, "The process cannot access the file because it is being used by another process")
        return unlink(self, missing_ok=missing_ok)

    monkeypatch.setattr(Path, "unlink", held)
    assert session_module.delete_key(project.repo, sleep=waited.append) is True
    assert not key.exists() and not key.with_name("key.pub").exists() and len(waited) == 1
    assert session_module.delete_key(project.repo, sleep=waited.append) is False


# --------------------------------------------- the records branch (ADR-0013, point 3)

def grant_of(session_key, grant_id=GRANT, max_approvals=10):
    data = yaml.safe_load(fixture("grant.yaml"))
    data.update(id=grant_id, session_key=public(session_key), max_approvals=max_approvals)
    return yaml.safe_dump(data, sort_keys=False).encode()


def approval_of_session(grant_id=GRANT, by=None):
    data = yaml.safe_load(fixture("approval-session.yaml"))
    data.update(by=by or f"{grant_id}@role-session", session=grant_id)
    return yaml.safe_dump(data, sort_keys=False).encode()


def rejection_of_session(grant_id=GRANT, by=None):
    """The rejection of the fixtures, as a session writes it: by the session, naming its grant and the policy (RC-005, O-8)."""
    data = yaml.safe_load(fixture("rejection.yaml"))
    data.update(by=by or f"{grant_id}@role-session", session=grant_id, policy=session_module.policy_hash(POLICY))
    return yaml.safe_dump(data, sort_keys=False).encode()


@pytest.fixture
def granted(tmp_path):
    """A records branch with a grant, and the session key it names."""
    project = Project(tmp_path)
    project.session = keygen(project.keys, "session")
    project.commit("factory-records", {f"sessions/{GRANT}.yaml": grant_of(project.session)}, key=project.human)
    return project


def invalid(project) -> str:
    with pytest.raises(RecordsInvalid) as info:
        project.records.read_records()
    return info.value.reason


@pytest.mark.req("SR-047", "FR-034")
def test_a_session_key_is_a_signer_after_its_grant_for_the_approval_and_the_rejection_of_a_change_and_the_end_of_its_session(granted):
    path = f"approvals/changes/{APPROVED_COMMIT}/APR-20261205T100000Z-5e55a1.yaml"
    granted.commit("factory-records", {path: approval_of_session()}, key=granted.session)
    granted.commit("factory-records", {PATHS["rejection.yaml"]: rejection_of_session()}, key=granted.session)
    granted.commit("factory-records", {"sessions/ends/END-20261205T113000Z-e4d000.yaml": fixture("session-end.yaml")},
                   key=granted.session)
    grant, approval, rejection, end = granted.records.read_records()
    assert (grant.kind, grant.signer) == ("grant", "owner@role-human")
    assert (approval.kind, approval.signer, approval.data["session"]) == ("approval", SESSION, GRANT)
    assert (rejection.kind, rejection.signer, rejection.data["session"]) == ("rejection", SESSION, GRANT)
    assert (end.kind, end.signer) == ("session-end", SESSION)


@pytest.mark.req("SR-047")
def test_a_session_key_signs_nothing_before_its_grant(tmp_path):
    project = Project(tmp_path)
    session = keygen(project.keys, "session")
    path = f"approvals/changes/{APPROVED_COMMIT}/APR-20261205T100000Z-5e55a1.yaml"
    project.commit("factory-records", {path: approval_of_session()}, key=session)
    assert "signature" in invalid(project) or "signer" in invalid(project)


@pytest.mark.req("SR-047")
@pytest.mark.parametrize("case", ["grant by the factory", "states of another session", "another session",
                                  "rejection of another session", "end by the human", "plan control"])
def test_a_commit_a_session_key_may_not_sign_makes_the_records_invalid(granted, case):
    change = f"approvals/changes/{APPROVED_COMMIT}/APR-20261205T100000Z-5e55a1.yaml"
    if case == "grant by the factory":
        granted.commit("factory-records", {"sessions/SES-20261124T201700Z-5e5511.yaml": grant_of(granted.session, "SES-20261124T201700Z-5e5511")},
                       key=granted.factory)
        assert "role human, but the commit is signed by factory@role-factory" in invalid(granted)
    elif case == "states of another session":                            # ADR-0022: a session approves states in its own name only
        other = "SES-20261205T091000Z-5e5511"
        states = fixture("approval-states.yaml").replace(b"by: owner@role-human", f"by: {SESSION}\nsession: {other}\npolicy: \"sha256:{'0' * 64}\"".encode())
        granted.commit("factory-records", {PATHS["approval-states.yaml"]: states}, key=granted.session)
        assert f"names the session {other}, but the commit is signed with the key of {GRANT}" in invalid(granted)
    elif case == "another session":
        other = "SES-20261205T091000Z-5e5511"
        granted.commit("factory-records", {f"sessions/{other}.yaml": grant_of(keygen(granted.keys, "other"), other)}, key=granted.human)
        granted.commit("factory-records", {change: approval_of_session(other, by=SESSION)}, key=granted.session)
        assert f"names the session {other}, but the commit is signed with the key of {GRANT}" in invalid(granted)
    elif case == "rejection of another session":
        other = "SES-20261205T091000Z-5e5511"
        granted.commit("factory-records", {f"sessions/{other}.yaml": grant_of(keygen(granted.keys, "other"), other)}, key=granted.human)
        granted.commit("factory-records", {PATHS["rejection.yaml"]: rejection_of_session(other, by=SESSION)}, key=granted.session)
        assert f"names the session {other}, but the commit is signed with the key of {GRANT}" in invalid(granted)
    elif case == "end by the human":
        granted.commit("factory-records", {"sessions/ends/END-20261205T113000Z-e4d000.yaml": fixture("session-end.yaml")},
                       key=granted.human)
        assert "role session, but the commit is signed by owner@role-human" in invalid(granted)
    else:                                                                 # a pause keeps the recording key, also in a session
        granted.commit("factory-records", {PATHS["plan-control.yaml"]: fixture("plan-control.yaml")}, key=granted.session)
        assert f"role factory, but the commit is signed by {SESSION}" in invalid(granted)


@pytest.mark.req("SR-047")
def test_write_record_refuses_the_session_key_for_a_grant_and_the_human_key_for_a_record_of_a_session(granted):
    head = granted.head()
    with pytest.raises(WriteRefused, match=f"role human, not with the key of {SESSION}"):
        other = "SES-20261124T201700Z-5e5511"
        granted.records.write_record(granted.source("grant.yaml", grant_of(granted.session, other)), f"sessions/{other}.yaml", granted.session)
    approval = granted.source("approval-session.yaml", approval_of_session())
    with pytest.raises(WriteRefused, match="belongs to owner@role-human"):
        granted.records.write_record(approval, f"approvals/changes/{APPROVED_COMMIT}/APR-20261205T100000Z-5e55a1.yaml", granted.human)
    assert granted.head() == head


# --------------------------------------------- the way of the command center: --session (FR-174, proposed)

@pytest.mark.req("FR-173", "FR-174")
def test_approve_change_with_session_signs_with_the_session_key_without_a_terminal_and_never_asks_for_the_human_key(made):
    (run,) = opened(made)
    made.monkeypatch.setattr(seams, "stdin_is_terminal", lambda: False)     # the server has no terminal
    made.monkeypatch.delenv("FACTORY_HUMAN_KEY")                               # and no key
    approved = made.factory("approve", "change", run, "--session", "--json")
    assert approved.code == 0 and approved.json["outcome"] == "done", approved
    (approval,) = change_approvals(made)
    assert approval.data["session"] == made.records("grant")[0].id and approval.signer.endswith("@role-session")
    without_flag = made.factory("approve", "change", run)                      # the way of the terminal still asks for a person
    assert without_flag.code == 3 and "signs only with a terminal" in without_flag.text


@pytest.mark.req("FR-174")
def test_approve_change_with_session_is_refused_without_a_session_and_signs_nothing(made):
    run = made.to_evidence()
    made.monkeypatch.delenv("FACTORY_HUMAN_KEY")
    refused = made.factory("approve", "change", run, "--session", "--json")
    assert refused.code == 1 and refused.json["error"]["code"] == "no_session", refused
    assert refused.json["next"] == {"command": "factory session open"} and change_approvals(made) == []


@pytest.mark.req("FR-034", "FR-173", "FR-174")
def test_reject_with_session_signs_with_the_session_key_counts_toward_the_limit_and_closes_the_pull_request(made):
    run, other = opened(made, TASK, OTHER_TASK, max_approvals=3)
    (grant,) = made.records("grant")
    made.monkeypatch.setattr(seams, "stdin_is_terminal", lambda: False)     # the server has no terminal
    made.monkeypatch.delenv("FACTORY_HUMAN_KEY")                               # and no key
    rejected = made.factory("reject", run, "--session", "--reason=  -Not this way.  ", "--json")
    assert rejected.code == 0 and rejected.json["outcome"] == "done", rejected
    (rejection,) = made.records("rejection")
    assert rejection.signer == rejection.data["by"] == f"{grant.id}@role-session"
    assert rejection.data["session"] == grant.id and rejection.data["policy"] == grant.data["policy"]
    assert rejection.data["reason"] == "-Not this way." and rejection.id == rejected.json["data"]["record"]    # as typed, trimmed
    assert f"as {grant.id}@role-session (session {grant.id}, without the passphrase)" in rejected.err       # shown before it signs
    assert "reason: -Not this way." in rejected.err
    assert [p["state"] for p in made.github.pulls] == ["closed", "open"]
    assert made.factory("session", "status", "--json").json["data"]["approvals_left"] == 2      # a rejection counts like an approval
    assert made.factory("approve", "change", other, "--session", "--json").code == 0
    assert made.factory("session", "status", "--json").json["data"]["approvals_left"] == 1
    again = made.factory("reject", run, "--session", "--reason", "Again.", "--json")           # exists already: no second record
    assert again.code == 0 and again.json["outcome"] == "nothing_to_do" and len(made.records("rejection")) == 1
    made.monkeypatch.setattr(seams, "stdin_is_terminal", lambda: True)
    assert made.factory("session", "close").code == 0 and made.records("session-end")[0].data["approvals"] == 2


@pytest.mark.req("FR-034", "FR-174")
def test_reject_with_session_is_refused_without_a_session_with_the_command_for_the_terminal_and_with_a_bad_reason(made):
    run = made.to_evidence()
    made.monkeypatch.delenv("FACTORY_HUMAN_KEY")
    refused = made.factory("reject", run, "--session", "--reason", "No.", "--json")
    assert refused.code == 1 and refused.json["error"]["code"] == "no_session", refused
    assert refused.json["next"] == {"command": f'factory reject {run} --reason "<why>"'}       # the terminal, with the passphrase
    for reason, code in (("", "reason_missing"), ("   ", "reason_missing"), ("x" * 501, "reason_too_long")):
        bad = made.factory("reject", run, "--session", f"--reason={reason}", "--json")
        assert bad.code == 2 and bad.json["error"]["code"] == code, bad
    assert made.factory("reject", run, "--session", "--json").json["error"]["code"] == "reason_missing"
    assert made.records("rejection") == [] and [p["state"] for p in made.github.pulls] == ["open"]
    made.monkeypatch.setenv("FACTORY_HUMAN_KEY", str(made.project.human))
    too_long = made.factory("reject", run, "--reason", "x" * 501, "--json")                   # the human key has the same bound
    assert too_long.code == 2 and too_long.json["error"]["code"] == "reason_too_long"
    assert made.factory("reject", run, "--reason", "x" * 500).code == 0 and len(made.records("rejection")) == 1


@pytest.mark.req("FR-173", "FR-174")
def test_reject_with_session_is_refused_beyond_the_count_and_after_valid_until(made):
    run, other = opened(made, TASK, OTHER_TASK, max_approvals=1)
    assert made.factory("approve", "change", run, "--session", "--json").code == 0
    beyond = made.factory("reject", other, "--session", "--reason", "No.", "--json")          # the count ended the session
    assert beyond.code == 1 and beyond.json["error"]["code"] == "no_session", beyond
    assert made.records("rejection") == []
    on_main(made, POLICY.replace(b"max_hours: 4", b"max_hours: 5"))                          # a new session, under a new policy
    assert made.factory("session", "open").code == 0
    made.clock.advance(5 * 60 + 1)
    late = made.factory("reject", other, "--session", "--reason", "No.", "--json")
    assert late.code == 1 and "which has passed" in late.json["error"]["text"], late
    assert made.records("rejection") == [] and [p["state"] for p in made.github.pulls] == ["open", "open"]


@pytest.mark.req("FR-172", "FR-174")
def test_session_status_names_the_clause_of_the_policy_the_grant_names_and_nothing_once_the_default_branch_holds_another(made):
    opened(made, tasks=[TASK])
    clause = {"hash": session_module.policy_hash(yaml.safe_dump({**yaml.safe_load(POLICY), "session": {**yaml.safe_load(POLICY)["session"], "tasks": [TASK]}}, sort_keys=False).encode()),
              "tasks": [TASK], "max_hours": 4, "max_approvals": 10, "approves": ["change"], "plans": None,
              "projects": None, "budget_per_plan_usd": None}                     # a policy of before ADR-0022 has neither
    assert made.factory("session", "status", "--json").json["data"]["policy"] == clause
    on_main(made)                                                    # another policy, signed as well: not the one of the grant
    assert made.factory("session", "status", "--json").json["data"]["policy"] is None
    assert made.factory("session", "close").code == 0
    assert made.factory("session", "status", "--json").json["data"]["policy"] is None


@pytest.mark.req("FR-172", "FR-149")
def test_overview_and_inbox_answer_while_a_session_is_open_and_show_the_grant_and_the_end_as_events(made):
    (run,) = opened(made)
    (grant,) = made.records("grant")
    overview = made.factory("overview", "--json")
    assert overview.code == 0, overview
    events = {event["record"]: event for event in overview.json["data"]["activity"]["events"]}
    assert events[grant.id] == {"record": grant.id, "kind": "grant", "at": grant.data["created"], "task": None, "run": None,
                                "stage": "change_approval", "text": "session opened"}
    assert run in [item["run"] for item in made.factory("inbox", "--json").json["data"]["items"]]
    assert made.factory("session", "close").code == 0
    (end,) = made.records("session-end")
    events = {event["record"]: event for event in made.factory("overview", "--json").json["data"]["activity"]["events"]}
    assert events[end.id]["text"] == "session ended" and events[end.id]["kind"] == "session-end"


# ------------------------------------------------- approved and not merged at the end (#182, RC-023), and the close without a terminal (#183)

@pytest.mark.req("FR-172", "SR-047", "IR-035")
def test_after_the_close_terminal_and_page_say_until_when_the_approved_changes_can_still_be_merged(made):
    """RC-023: the end stops the signing, not what was signed; the page shows the next step of the answer (issue #182)."""
    first, second = opened(made, TASK, OTHER_TASK)
    until = made.records("grant")[0].data["valid_until"]
    for run in (first, second):
        assert made.factory("approve", "change", run).code == 0
    assert made.factory("reject", second, "--session", "--reason", "No.").code == 0          # rejected: it cannot be merged
    closed = made.factory("session", "close", "--json")                                       # as the stop of the server asks
    said = f"{first} ({TASK}) is approved and not merged; it can still be merged until {until[:10]} {until[11:19]} UTC"
    assert closed.code == 0 and said in closed.err and "no longer counts" not in closed.err, closed
    told = closed.json["next"]["action"]
    assert f"can still be merged until {until}" in told and f"factory merge {first}" in told and second not in told
    (waits,) = [item for item in made.factory("inbox", "--json").json["data"]["items"] if item["kind"] == "merge"]
    assert waits["run"] == first and f"it counts until {until}" in waits["reason"]


@pytest.mark.req("FR-172")
def test_closing_names_no_change_that_is_merged(made):
    """Issue #182: a merged change waits for nothing."""
    (run,) = opened(made)
    assert made.factory("approve", "change", run).code == 0
    git, change = made.project.git, made.records("run")[-1].data["implementation_commit"]
    git("update-ref", "refs/heads/main", git("commit-tree", "main^{tree}", "-p", "main", "-p", change, "-m", "merge").strip())
    closed = made.factory("session", "close")
    assert closed.code == 0 and "is approved and not merged" not in closed.out and "approve change" not in closed.next, closed
    again = made.factory("approve", "change", run, "--json")
    assert again.json["outcome"] == "nothing_to_do" and len(change_approvals(made)) == 1       # merged: no second approval


@pytest.mark.req("FR-172", "SR-047")
def test_closing_promises_no_merge_while_the_gate_of_the_project_is_not_the_one_of_this_factory(made):
    """RC-023: the gate of before refuses an approval of an ended session until `factory ship` ran."""
    (run,) = opened(made)
    assert made.factory("approve", "change", run).code == 0
    made.project.commit("main", {".factory/gate/approval_gate.py": shipped_files()[".factory/gate/approval_gate.py"] + b"# older\n"})
    closed = made.factory("session", "close")
    assert closed.code == 0 and "can still be merged" not in closed.out and closed.next == "factory doctor", closed
    assert f"{run}: approved and not merged; the merge is refused while" in closed.out


@pytest.mark.req("FR-173", "SR-047")
@pytest.mark.parametrize("end", ["close", "count"])
def test_a_change_approved_in_a_session_that_ended_needs_no_second_approval(made, end):
    """Issue #182: after the last signature the next step is the merge, and `approve change` signs nothing again."""
    (run,) = opened(made, max_approvals=1 if end == "count" else 10)
    approved = made.factory("approve", "change", run)
    assert approved.next == f"factory merge {run}", approved
    assert (f"{run} ({TASK}) is approved and not merged; it can still be merged until" in approved.out) is (end == "count")
    if end == "close":
        assert made.factory("session", "close").code == 0
    again = made.factory("approve", "change", run)
    assert "exists already" in again.out and again.next == f"factory merge {run}" and len(change_approvals(made)) == 1, again


@pytest.mark.req("FR-173", "SR-047")
@pytest.mark.parametrize("lost_by", ["time", "policy"])
def test_an_approval_that_no_longer_counts_is_named_at_the_close_and_given_again_with_the_human_key(made, lost_by):
    """Issue #182: after the time of the grant, or under another policy, the gate refuses the first approval."""
    (run,) = opened(made)
    assert made.factory("approve", "change", run).code == 0
    if lost_by == "time":
        made.clock.advance(4 * 60 + 1)
    else:
        on_main(made, POLICY + b"# changed\n")
    closed = made.factory("session", "close")
    assert closed.next == f"factory approve change {run}" and "its approval no longer counts" in closed.out, closed
    again = made.factory("approve", "change", run)
    assert again.code == 0 and again.next == f"factory merge {run}", again
    assert [a.signer for a in change_approvals(made)] == [f"{made.records('grant')[0].id}@role-session", "owner@role-human"]
    assert "exists already" in made.factory("approve", "change", run).out and len(change_approvals(made)) == 2


@pytest.mark.req("SR-047", "FR-173", "SR-056")
def test_an_ended_session_signs_starts_and_carries_on_nothing_although_its_approval_still_counts(made):
    """RC-023 lets an approval stand; it gives a closed session no right."""
    first, second = opened(made, TASK, OTHER_TASK)
    assert made.factory("approve", "change", first).code == 0 and made.factory("session", "close").code == 0
    before = len(made.records())
    for words in (("approve", "change", second), ("reject", first, "--reason", "No.")):
        assert made.factory(*words, "--session", "--json").json["error"]["code"] == "no_session"
    context = Context(config.load(type("Options", (), {"project": str(made.project.repo)})()), reading=True)
    seen = carry_on(context).data
    assert (seen["open"], seen["steps"]) == (False, []) and len(made.records()) == before


@pytest.mark.req("FR-172", "IR-035")
def test_close_with_session_needs_no_terminal_and_without_it_a_person_is_still_needed(made):
    """Issue #183: the server has no terminal, and the end is signed with the session key, not with the human key."""
    opened(made)
    made.monkeypatch.setattr(seams, "stdin_is_terminal", lambda: False)
    made.monkeypatch.delenv("FACTORY_HUMAN_KEY")
    refused = made.factory("session", "close", "--json")
    assert refused.json["error"]["code"] == "no_terminal" and key_files(made)[0].exists() and made.records("session-end") == []
    closed = made.factory("session", "close", "--session", "--json")
    (end,) = made.records("session-end")
    assert closed.code == 0 and closed.json["data"]["record"] == end.id and end.signer.endswith("@role-session")
    assert not key_files(made)[0].exists()
    assert made.factory("session", "close", "--session", "--json").json["outcome"] == "nothing_to_do"
