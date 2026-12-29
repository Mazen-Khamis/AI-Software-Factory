"""Tests of the approval, the rejection and the merge of a change (src/factory/merge.py), with a fake of GitHub.

Each test starts from a project whose change is verified: the task branch and
the default branch are on the remote, the pull request is open, `verify-trusted`
passed and the core wrote the evidence. The remote is a bare repository; the
fake of GitHub merges in it. The tests against the real platform are in
tests/integration/.
"""

import importlib.util
import subprocess
import sys

import pytest

from factory.merge import RECHECK_LABEL, ChangeRefused, Merge, MergeStep, shipped_files
from factory.programs import program
from factory.records_branch import WriteRefused
from factory.runs import Refused
from factory.verification import GhCli
from helpers.change_project import BAD, DONE, OK, PULL, RUN_NO, VerifiedChange
from helpers.packages import remote_refs
from helpers.task_project import TASK


@pytest.fixture
def change(tmp_path):
    return VerifiedChange(tmp_path)


def tree(project, commit):
    return project.git("rev-parse", f"{commit}^{{tree}}")


def remote_tree(change, branch="main"):
    return subprocess.run(["git", "-C", str(change.remote), "rev-parse", f"refs/heads/{branch}^{{tree}}"],
                          capture_output=True, text=True, check=True).stdout.strip()


def not_merged(change, step, word):
    assert isinstance(step, MergeStep) and step.merged is False, step
    assert any(word in reason for reason in step.reasons), step.reasons
    assert "merge_pull_request" not in change.github.calls
    assert remote_refs(change.remote)["refs/heads/main"] == change.base


# --------------------------------------------------------------- approval

@pytest.mark.req("FR-022", "FR-023")
def test_approval_names_the_head_and_the_evidence_is_signed_by_the_human_and_starts_the_gate_again(change):
    change.github.labels[PULL] = [RECHECK_LABEL]                       # left from an earlier approval
    step = change.merge.approve_change(change.run_id, change.project.human, note="Read the diff.")
    assert step.action == "approval written; approval-gate started again" and step.pull_request == PULL
    (approval,) = [r for r in change.project.read() if r.kind == "approval" and r.id in step.written]
    assert approval.path == f"approvals/changes/{change.head}/{approval.id}.yaml"
    assert approval.signer == approval.data["by"] == "owner@role-human"
    assert approval.data["covers"] == [{"kind": "change", "ref": TASK, "commit": change.head, "evidence": change.evidence}]
    assert approval.data["note"] == "Read the diff."
    # the record is on the remote before the gate is started again, and only adding a label is an event
    assert remote_refs(change.remote)["refs/heads/factory-records"] == change.project.head()
    assert change.github.events == [("unlabeled", PULL, RECHECK_LABEL), ("labeled", PULL, RECHECK_LABEL)]
    assert change.github.calls.index("remove_label") < change.github.calls.index("add_label")


@pytest.mark.req("FR-022")
def test_second_approval_of_the_same_head_writes_no_second_record_and_starts_the_gate_again(change):
    first = change.merge.approve_change(change.run_id, change.project.human)
    head = change.project.head()
    again = change.merge.approve_change(change.run_id, change.project.human)
    assert again.written == () and first.written[0] in again.action and change.project.head() == head
    assert change.github.events[-2:] == [("unlabeled", PULL, RECHECK_LABEL), ("labeled", PULL, RECHECK_LABEL)]


@pytest.mark.req("SR-006", "FR-023")
def test_approval_cannot_be_written_with_the_recording_key_or_by_a_human_who_is_not_an_approver(change):
    before = change.project.head()
    with pytest.raises(ChangeRefused, match="signed with a human key"):
        change.merge.approve_change(change.run_id, change.project.factory)
    for key in (change.project.guest, change.project.stranger):
        with pytest.raises(WriteRefused):
            change.merge.approve_change(change.run_id, key)
    assert change.project.head() == before and change.github.events == []


@pytest.mark.req("FR-022", "FR-033")
def test_approval_is_refused_without_passed_evidence_for_the_head_of_the_open_pull_request(tmp_path):
    change = VerifiedChange(tmp_path, verified=False)                  # the verification is not recorded
    before = change.project.head()
    with pytest.raises(ChangeRefused, match="no passed evidence"):
        change.merge.approve_change(change.run_id, change.project.human)
    change.github.pulls[0]["head"]["sha"] = "5" * 40                   # somebody pushed to the task branch
    with pytest.raises(ChangeRefused, match="not the commit"):
        change.merge.approve_change(change.run_id, change.project.human)
    change.github.pulls[0]["state"] = "closed"
    with pytest.raises(ChangeRefused, match="no open pull request"):
        change.merge.approve_change(change.run_id, change.project.human)
    with pytest.raises(ChangeRefused, match="no work order"):
        change.merge.approve_change("RUN-20250101T000000Z-ffffff", change.project.human)
    assert change.project.head() == before and change.github.events == []


# ----------------------------------------------------- no merge, FR-022/033

@pytest.mark.req("FR-022")
def test_no_merge_without_an_approval_of_the_change(change):
    change.gate_passes()                                               # even if the check were green
    step = change.merge.merge(change.run_id, change.project.factory)
    not_merged(change, step, "no approval of a change exists")
    assert step.written == () and change.project.head() == change.verified_records


@pytest.mark.req("FR-022", "FR-033")
def test_no_merge_while_approval_gate_has_not_passed_on_the_head(change):
    change.approve()
    not_merged(change, change.merge.merge(change.run_id, change.project.factory), "approval-gate has not run")
    change.gate_passes(status="in_progress")
    not_merged(change, change.merge.merge(change.run_id, change.project.factory), "approval-gate is still running")
    change.gate_passes("failure", started="2026-11-25T10:30:00Z")
    not_merged(change, change.merge.merge(change.run_id, change.project.factory), "approval-gate ended with 'failure'")
    change.github.checks[change.head] = [c for c in change.github.checks[change.head] if c["name"] != "approval-gate"]
    change.gate_passes(app="some-other-app")                           # a check of that name from another app
    not_merged(change, change.merge.merge(change.run_id, change.project.factory), "approval-gate has not run")


@pytest.mark.req("FR-033")
def test_no_merge_when_the_latest_run_of_a_required_check_failed_after_an_earlier_one_passed(change):
    change.approve()
    change.gate_passes()
    change.gate_passes("failure", started="2026-11-25T10:40:00Z")      # started again by a label, and refused
    not_merged(change, change.merge.merge(change.run_id, change.project.factory), "approval-gate ended with 'failure'")
    change.github.add_check(change.head, "verify-trusted", "failure", started="2026-11-25T10:50:00Z")
    not_merged(change, change.merge.merge(change.run_id, change.project.factory), "verify-trusted ended with 'failure'")


@pytest.mark.req("FR-033", "FR-081")
def test_no_merge_after_a_failed_and_a_later_passed_attempt_although_both_checks_are_green(change):
    """GC-13, the part of the core: GitHub shows the latest attempt, the core counts every attempt."""
    change.approve()
    change.github.runs[0]["attempts"] = [(DONE, BAD), (DONE, OK)]
    change.github.runs[0]["run_attempt"] = 2
    change.gate_passes()
    not_merged(change, change.merge.merge(change.run_id, change.project.factory), "an attempt of the verification failed")


@pytest.mark.req("FR-033")
def test_no_merge_when_the_stored_attestation_does_not_verify(change):
    change.approve()
    change.gate_passes()
    change.github.verify_error = "the bundle does not match the trusted root"
    not_merged(change, change.merge.merge(change.run_id, change.project.factory), "did not verify")
    assert "attestation_verify offline" in change.github.calls and "attestation_verify" not in change.github.calls


@pytest.mark.req("FR-033")
def test_core_does_not_merge_around_github_and_reports_its_refusal(change):
    change.approve()
    change.gate_passes()
    change.github.merge_error = "Pull request is not mergeable: the base branch policy prohibits the merge."
    step = change.merge.merge(change.run_id, change.project.factory)
    assert step.merged is False and step.action == "nothing merged: GitHub refused the merge"
    assert "base branch policy" in step.reasons[0]
    assert remote_refs(change.remote)["refs/heads/main"] == change.base


@pytest.mark.req("FR-033")
def test_merge_command_matches_the_head_and_never_overrides_the_rules(monkeypatch):
    seen = []

    class Done:
        returncode, stdout, stderr = 0, b"", b""

    monkeypatch.setattr("factory.verification.subprocess.run", lambda command, **kwargs: seen.append(command) or Done())
    GhCli("owner/trusscalc").merge_pull_request(7, "a" * 40)
    assert seen == [[program("gh"), "pr", "merge", "7", "--repo", "owner/trusscalc", "--merge", "--match-head-commit", "a" * 40]]
    with pytest.raises(ValueError):
        GhCli("owner/trusscalc").merge_pull_request(7, "main")
    assert not any(option in " ".join(seen[0]) for option in ("--admin", "--auto", "--squash", "--rebase", "--delete-branch"))


# ------------------------------------------------- the setup, condition 1

@pytest.mark.req("FR-033")
@pytest.mark.parametrize("rule,word", [
    (None, "has no protection rule"),
    ({"required_status_checks": {"strict": True, "contexts": ["verify-trusted"], "checks": []}}, "does not require the check approval-gate"),
    ({"required_status_checks": {"strict": False, "contexts": ["verify-trusted", "approval-gate"]}}, "up to date"),
    ({"enforce_admins": {"enabled": False}}, "does not hold for administrators"),
    ({"allow_force_pushes": {"enabled": True}}, "allows a force push"),
    ({"allow_deletions": {"enabled": True}}, "allows the deletion"),
], ids=["no rule", "one check only", "not up to date", "not for administrators", "force push", "deletion"])
def test_no_merge_when_the_protection_rule_of_the_default_branch_is_missing_or_incomplete(change, rule, word):
    change.approve()
    change.gate_passes()
    if rule is None:
        change.github.protection = None
    else:
        change.github.protect(**rule)
    step = change.merge.merge(change.run_id, change.project.factory)
    not_merged(change, step, word)
    (blocker,) = change.project.of_kind("blocker")                     # github-and-ci.md, section 8.3: refused with a blocker
    assert step.action == "blocker written: rule_missing" and step.written == (blocker.id,)
    assert blocker.data["reason"]["code"] == "rule_missing" and word in blocker.data["reason"]["text"]
    assert blocker.data["affects"] == {"task": TASK, "run": change.run_id}
    again = change.merge.merge(change.run_id, change.project.factory)   # asked again: the same blocker, no second one
    assert again.written == (blocker.id,) and len(change.project.of_kind("blocker")) == 1


@pytest.mark.req("FR-033")
def test_no_merge_when_a_shipped_file_on_the_default_branch_is_not_the_version_of_the_factory(tmp_path):
    change = VerifiedChange(tmp_path)
    assert change.merge.setup_problems("main", change.base) == []
    gate_path = ".factory/gate/approval_gate.py"
    edited = change.project.commit("main", {gate_path: shipped_files()[gate_path] + b"# edited\n",
                                            ".github/workflows/approval-gate.yml": None}, move=False)
    problems = change.merge.setup_problems("main", edited)
    assert f"{gate_path} on main is not the version the factory ships" in problems
    assert ".github/workflows/approval-gate.yml is not on main" in problems
    assert {".factory/gate/approval_gate.py", ".github/workflows/approval-gate.yml",
            ".github/workflows/verify-trusted.yml", ".factory/verify/make_result.py"} <= set(shipped_files())


# ------------------------------------------------------------ merge, FR-032

@pytest.mark.req("FR-032", "FR-033", "IR-041")
def test_merge_of_an_approved_and_verified_change_leaves_the_tree_of_the_implementation_commit(change):
    change.approve()
    change.gate_passes()
    step = change.merge.merge(change.run_id, change.project.factory)
    assert step.merged is True and step.reasons == () and step.written == (), step
    assert change.github.events[-1] == ("merged", PULL, change.head)   # with the head the core checked
    merged = remote_refs(change.remote)["refs/heads/main"]
    assert merged != change.base and merged in step.action
    assert remote_tree(change) == tree(change.project, change.head)
    assert remote_refs(change.remote)[f"refs/heads/{change.branch}"] == change.head      # the task branch is kept
    assert "attestation_verify offline" in change.github.calls and "attestation_verify" not in change.github.calls


@pytest.mark.req("FR-032")
def test_merge_that_leaves_another_tree_is_reported_as_a_failure(change):
    change.approve()
    change.gate_passes()
    change.github.merge_tree = tree(change.project, change.base)       # GitHub merged something else
    step = change.merge.merge(change.run_id, change.project.factory)
    assert step.merged is True and "FR-032 failed" in step.action
    assert tree(change.project, change.head) in step.reasons[0] and "cannot be undone automatically" in step.reasons[0]


@pytest.mark.req("FR-032")
def test_moved_default_branch_gives_a_blocker_and_no_merge(change):
    """GC-05 as a unit test."""
    change.approve()
    change.gate_passes()
    moved = change.project.commit("main", {"README.md": b"project, changed by the owner\n"})
    change.project.git("push", "--quiet", "origin", "refs/heads/main:refs/heads/main")
    before = change.project.head()
    step = change.merge.merge(change.run_id, change.project.factory)
    assert step.action == "blocker written: base_moved" and step.merged is False
    assert "merge_pull_request" not in change.github.calls
    assert remote_refs(change.remote)["refs/heads/main"] == moved
    (blocker,) = [r for r in change.project.read() if r.kind == "blocker"]
    assert step.written == (blocker.id,) and blocker.signer == "factory@role-factory"
    assert blocker.data["reason"]["code"] == blocker.data["event"]["kind"] == "base_moved"
    assert blocker.data["affects"] == {"task": TASK, "run": change.run_id}
    assert moved in blocker.data["reason"]["text"] and change.base in blocker.data["reason"]["text"]
    assert change.project.git("rev-list", "--count", f"{before}..{change.project.head()}") == "1"
    assert remote_refs(change.remote)["refs/heads/factory-records"] == change.project.head()

    again = change.merge.merge(change.run_id, change.project.factory)   # asked again: no second blocker
    assert again.written == () and blocker.id in again.action and len(change.project.of_kind("blocker")) == 1
    refused = change.controller.start_task(TASK, change.project.main)   # a new start needs the owner's decision
    assert isinstance(refused, Refused) and any("blocker" in reason for reason in refused.reasons)


# -------------------------------------------------------- rejection, FR-034

@pytest.mark.req("FR-034")
def test_rejection_is_recorded_with_its_reason_and_closes_the_pull_request(change):
    step = change.merge.reject_change(change.run_id, change.project.human, "  The forces are computed, but not per member.  ")
    assert step.action == "rejection written; pull request closed" and step.pull_request == PULL
    (rejection,) = change.project.of_kind("rejection")
    assert step.written == (rejection.id,)
    assert rejection.path == f"rejections/changes/{change.head}/{rejection.id}.yaml"
    assert rejection.signer == rejection.data["by"] == "owner@role-human"
    assert rejection.data["covers"] == [{"kind": "change", "ref": TASK, "commit": change.head}]
    assert rejection.data["reason"] == "The forces are computed, but not per member."
    assert remote_refs(change.remote)["refs/heads/factory-records"] == change.project.head()
    kinds = [event[0] for event in change.github.events]
    assert kinds == ["comment", "closed"]
    assert rejection.id in change.github.events[0][2]
    assert change.github.pulls[0]["state"] == "closed"
    assert remote_refs(change.remote)[f"refs/heads/{change.branch}"] == change.head      # the task branch is not deleted


@pytest.mark.req("FR-034", "SR-006")
def test_rejection_needs_a_reason_and_the_human_key(change):
    before = change.project.head()
    for reason in ("", "   ", None):
        with pytest.raises(ChangeRefused, match="needs a reason"):
            change.merge.reject_change(change.run_id, change.project.human, reason)
    with pytest.raises(ChangeRefused, match="signed with a human key"):
        change.merge.reject_change(change.run_id, change.project.factory, "Not wanted.")
    with pytest.raises(WriteRefused):
        change.merge.reject_change(change.run_id, change.project.guest, "Not wanted.")
    assert change.project.head() == before and change.github.events == [] and change.github.pulls[0]["state"] == "open"


@pytest.mark.req("FR-034", "FR-033")
def test_rejected_change_is_not_merged_and_cannot_be_approved_afterwards(change):
    change.approve()
    change.gate_passes()
    change.merge.reject_change(change.run_id, change.project.human, "Not the way the owner wants it solved.")
    with pytest.raises(ChangeRefused, match="no open pull request"):
        change.merge.merge(change.run_id, change.project.factory)
    change.github.pulls[0]["state"] = "open"                           # reopened in the browser
    step = change.merge.merge(change.run_id, change.project.factory)
    not_merged(change, step, "was rejected by owner@role-human")
    with pytest.raises(ChangeRefused, match="a rejection is not taken back"):
        change.merge.approve_change(change.run_id, change.project.human)


# ------------------------------------------- core and gate script agree

def gate_copy():
    from factory.merge import SHIPPED
    spec = importlib.util.spec_from_file_location("approval_gate_for_merge", SHIPPED / ".factory" / "gate" / "approval_gate.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


@pytest.mark.req("FR-033", "FR-081")
def test_core_and_gate_script_decide_the_same_on_the_same_inputs(change):
    """What the job would say for the records and the default branch as they are, next to what the core does."""
    gate = gate_copy()

    def gate_says():
        return gate.check_merge(change.project.repo, change.project.repo, change.head, change.signers_file(), change.github,
                                pull_request=PULL, records_ref="refs/heads/factory-records", trusted_ref="refs/heads/main")

    def core_says():
        step = change.merge.merge(change.run_id, change.project.factory)
        # the gate check is green in every case below, so that only the rule decides
        return step

    change.gate_passes()
    gate_first, core_first = gate_says(), core_says()                  # not approved
    assert gate_first.passed is False and core_first.merged is False
    assert set(gate_first.reasons) <= set(core_first.reasons)

    change.approve()
    change.github.runs[0]["attempts"] = [(DONE, BAD), (DONE, OK)]      # GC-13
    change.github.runs[0]["run_attempt"] = 2
    gate_second, core_second = gate_says(), core_says()
    assert gate_second.passed is False and core_second.merged is False
    assert gate_second.reasons == core_second.reasons
    assert f"run {RUN_NO} attempt 1: failure" in gate_second.reasons[0]

    change.github.runs[0]["attempts"] = [(DONE, OK)]                   # an honest history
    change.github.runs[0]["run_attempt"] = 1
    assert gate_says().passed is True
    assert core_says().merged is True


# ------------------------------------------- the local default branch, GC-17

@pytest.mark.req("FR-032")
def test_gc17_no_merge_while_the_local_default_branch_is_not_the_one_of_github(change):
    """The core reads the list of signers and the shipped files locally; they must be those of the remote."""
    change.approve()
    change.gate_passes()
    records = change.project.head()
    change.project.commit("main", {"README.md": b"changed locally, not pushed\n"})
    step = change.merge.merge(change.run_id, change.project.factory)
    not_merged(change, step, "bring them together first")
    assert step.action == "nothing merged: the local default branch is not the one of GitHub"
    assert step.written == () and change.project.head() == records           # no blocker: nothing is wrong with the project
    change.project.git("update-ref", "refs/heads/main", change.base)
    assert change.merge.merge(change.run_id, change.project.factory).merged is True
