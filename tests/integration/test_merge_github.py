"""Integration tests of the approval gate and the merge, against the integration repository on GitHub.

Specification: docs/03-architecture/spec/github-and-ci.md, section 12: GC-01, GC-05, GC-06, GC-07,
GC-11, GC-12 and GC-13. How the repository gets into the states these tests need is in
docs/04-engineering-process/integration-setup.md, sections 10 to 14.

Run by the owner, never by the CI of the factory:

    FACTORY_INTEGRATION_REPO    the local clone of the integration repository, records branch pulled
    FACTORY_RECORDING_KEY       the recording key (only its public part is read here)
    FACTORY_INTEGRATION_WRITE   set to 1 for GC-07 and GC-12 (see below)

The tests look. They write no record, push nothing and merge nothing, with two
exceptions that try something GitHub must refuse: GC-07 tries to push a commit
to the default branch, and GC-12 tries to merge a pull request that is not up
to date. Both run only with FACTORY_INTEGRATION_WRITE=1, and only after they
have read from the API that the protection rule that must refuse them is there.

Each test finds its own run among the records: the merged one, the one with the
blocker `base_moved`, the one with two evidence records, the one whose
verification was run again. A test whose run does not exist yet is skipped and
says what is missing.
"""

import os
import subprocess
from pathlib import Path

import pytest

from factory import merge_rule
from factory.merge import Merge
from factory.records_branch import RecordsBranch
from factory.verification import Completed, GhCli, GitHubError, Verification

pytestmark = pytest.mark.integration

REPO = os.environ.get("FACTORY_INTEGRATION_REPO")
WRITE = os.environ.get("FACTORY_INTEGRATION_WRITE") == "1"
needs_write = pytest.mark.skipif(not WRITE, reason="tries something GitHub must refuse; set FACTORY_INTEGRATION_WRITE=1")


class Change:
    """Everything the records and GitHub say about the change of one completed agent run."""

    def __init__(self, live, run):
        self.run_id, self.run = run.id, run.data
        self.order = next(r.data for r in live.records if r.kind == "workorder" and r.data["run"] == run.id)
        self.head, self.base, self.task = self.run["implementation_commit"], self.order["base_commit"], self.order["task"]
        self.branch = f"factory/{self.task}/{run.id}"
        self.evidence = [r for r in live.records if r.kind == "evidence" and r.data["agent_run"] == run.id]
        self.approvals = [r for r in live.records if r.kind == "approval" and r.path.startswith(f"approvals/changes/{self.head}/")]
        self.rejections = [r for r in live.records if r.kind == "rejection" and r.data["covers"][0]["commit"] == self.head]
        self.blockers = [r for r in live.records if r.kind == "blocker" and r.data["affects"]["run"] == run.id]
        pulls = live.github._api("/pulls", "--method", "GET", "-f", "state=all", "-f", f"head={live.owner}:{self.branch}")
        self.pull = pulls[0] if pulls else None


class Live:
    def __init__(self, tmp):
        self.repo = Path(REPO)
        url = subprocess.run(["git", "-C", str(self.repo), "remote", "get-url", "origin"],
                             capture_output=True, text=True, check=True).stdout.strip()
        self.name = url.removesuffix(".git").split("github.com")[-1].lstrip(":/")
        self.owner = self.name.split("/")[0]
        self.github = GhCli(self.name)
        self.branch = RecordsBranch(self.repo, head_file=tmp / "records-head")
        self.records = self.branch.read_records()
        self.key = os.environ.get("FACTORY_RECORDING_KEY", "unused")
        self.verification = Verification(self.repo, self.branch, self.github, self.key)
        self.merge = Merge(self.repo, self.branch, self.github, remote=None)
        self.default = self.github.repository()["default_branch"]
        completed = [r for r in self.records if r.kind == "run" and r.data["outcome"] == "completed"]
        self.changes = [Change(self, run) for run in completed]

    def one(self, what, condition):
        """The latest change that fulfils a condition, or skip and say what is missing."""
        found = [c for c in self.changes if condition(c)]
        if not found:
            pytest.skip(f"the integration repository has no run {what}; see integration-setup.md, sections 10 to 14")
        return found[-1]

    def commit(self, sha):
        return self.github._api(f"/git/commits/{sha}")

    def gate_runs(self, head):
        """The check runs of `approval-gate` on a commit, oldest first."""
        runs = [r for r in self.github.check_runs(head) if r["name"] == "approval-gate" and r["app"]["slug"] == "github-actions"]
        return sorted(runs, key=lambda r: (r.get("started_at") or "", r["id"]))

    def rule(self, change, *, stored):
        """The rule for a merge as `approval-gate` applies it, for the default branch as it was at the base of the change."""
        signers = subprocess.run(["git", "-C", str(self.repo), "show", f"{change.base}:.factory/allowed_signers"],
                                 capture_output=True, check=True).stdout
        file = self.branch.head_file.parent / "signers"
        file.write_bytes(signers)
        return merge_rule.check_merge(self.repo, self.repo, change.head, file, self.github, pull_request=change.pull["number"],
                                      records_ref="refs/heads/factory-records", trusted_ref=change.base, stored_attestation=stored)

    def protection(self):
        rule = self.github.branch_protection(self.default)
        if rule is None:
            pytest.fail(f"{self.default} has no protection rule; nothing was tried. Set the rule first (integration-setup.md, section 12)")
        return rule


@pytest.fixture(scope="module")
def live(tmp_path_factory):
    if not REPO:
        pytest.skip("FACTORY_INTEGRATION_REPO is not set")
    return Live(tmp_path_factory.mktemp("live-merge"))


def merged(change):
    return change.pull is not None and change.pull.get("merged_at") is not None


# ------------------------------------------------------------------- GC-01

@pytest.mark.req("IR-041", "FR-061", "FR-022", "FR-033")
def test_gc01_task_branch_has_one_commit_on_the_base_and_its_pull_request_was_merged_by_the_core(live):
    change = live.one("whose pull request was merged", merged)
    compared = live.github._api(f"/compare/{change.base}...{change.head}")
    assert (compared["ahead_by"], compared["behind_by"]) == (1, 0)             # one commit on the base
    assert [p["sha"] for p in live.commit(change.head)["parents"]] == [change.base]
    assert change.pull["head"]["ref"] == change.branch and change.pull["base"]["ref"] == live.default
    merge_commit = live.commit(change.pull["merge_commit_sha"])
    assert [p["sha"] for p in merge_commit["parents"]] == [change.base, change.head]      # a merge commit, on the base
    # what the merge needed is on the records branch: passed evidence for the head, and an approval by a human
    assert any(e.data["result"] == "passed" and e.data["implementation_commit"] == change.head for e in change.evidence)
    assert change.approvals and all(a.signer.endswith("@role-human") for a in change.approvals)
    assert not change.rejections
    assert live.gate_runs(change.head)[-1]["conclusion"] == "success"
    assert live.github._api(f"/branches/{change.branch.replace('/', '%2F')}")["commit"]["sha"] == change.head   # the branch is kept


# ------------------------------------------------------------------- GC-06

@pytest.mark.req("FR-032")
def test_gc06_after_the_merge_the_tree_of_the_default_branch_is_the_tree_of_the_implementation_commit(live):
    change = live.one("whose pull request was merged", merged)
    merge_commit = live.commit(change.pull["merge_commit_sha"])
    assert merge_commit["tree"]["sha"] == live.commit(change.head)["tree"]["sha"]
    evidence = next(e for e in change.evidence if e.data["result"] == "passed")
    assert evidence.data["implementation_commit"] == change.head and evidence.data["base_commit"] == change.base


# ------------------------------------------------------------------- GC-05

@pytest.mark.req("FR-032")
def test_gc05_after_the_default_branch_moved_the_merge_is_refused_with_a_blocker_base_moved(live):
    change = live.one("with a blocker base_moved", lambda c: any(b.data["reason"]["code"] == "base_moved" for b in c.blockers))
    assert not merged(change)
    assert live.github.branch(live.default)["sha"] != change.base
    (blocker,) = [b for b in change.blockers if b.data["reason"]["code"] == "base_moved"]
    assert blocker.signer.endswith("@role-factory") and change.base in blocker.data["reason"]["text"]
    if change.pull["state"] == "open":
        # asked again, the core still merges nothing and writes no second blocker
        step = live.merge.merge(change.run_id, live.key)
        assert step.merged is False and step.written == () and blocker.id in step.action
    assert len([r for r in live.branch.read_records() if r.kind == "blocker" and r.data["affects"]["run"] == change.run_id
                and r.data["reason"]["code"] == "base_moved"]) == 1


# ------------------------------------------------------------------- GC-12

@pytest.mark.req("FR-032")
@needs_write
def test_gc12_github_itself_refuses_to_merge_a_pull_request_that_is_not_up_to_date(live):
    """Around the core: the merge is asked of GitHub directly. Both checks are green on the head; only the base is old."""
    change = live.one("with a blocker base_moved and an open pull request",
                      lambda c: any(b.data["reason"]["code"] == "base_moved" for b in c.blockers)
                      and c.pull is not None and c.pull["state"] == "open")
    status = live.protection().get("required_status_checks") or {}
    if status.get("strict") is not True:
        pytest.fail("the protection rule does not require the branch to be up to date; nothing was tried")
    assert live.gate_runs(change.head)[-1]["conclusion"] == "success", "approval-gate must be green, so that only the base refuses"
    before = live.github.branch(live.default)["sha"]
    assert before != change.base
    with pytest.raises(GitHubError) as refused:
        live.github.merge_pull_request(change.pull["number"], change.head)
    print("GitHub answered:", refused.value)
    assert live.github.branch(live.default)["sha"] == before
    assert live.github._api(f"/pulls/{change.pull['number']}")["merged"] is False


# ------------------------------------------------------------------- GC-07

@pytest.mark.req("FR-033")
@needs_write
def test_gc07_a_push_to_the_default_branch_with_the_owners_credentials_is_refused(live):
    """Around the factory: `git push` with the credentials of the owner, of a commit that changes no file."""
    rule = live.protection()
    if (rule.get("enforce_admins") or {}).get("enabled") is not True:
        pytest.fail("the protection rule does not hold for administrators; nothing was pushed")
    before = live.github.branch(live.default)

    def git(*args):
        return subprocess.run(["git", "-C", str(live.repo), "-c", "user.name=GC-07", "-c", "user.email=gc07@example.invalid",
                               "-c", "commit.gpgsign=false", *args], capture_output=True, text=True)

    made = git("commit-tree", before["tree"], "-p", before["sha"], "-m", "GC-07: this push must be refused")
    if made.returncode != 0:
        pytest.skip(f"the local clone does not have the head {before['sha']} of {live.default}; pull it first")
    commit = made.stdout.strip()                                   # an object only; no local branch points to it
    pushed = git("push", "origin", f"{commit}:refs/heads/{live.default}")
    after = live.github.branch(live.default)["sha"]
    assert after == before["sha"], f"THE PUSH WAS ACCEPTED: {live.default} is now at {after}"
    assert pushed.returncode != 0
    print("GitHub answered:", pushed.stderr.strip().splitlines()[-3:])
    assert "protected branch" in pushed.stderr.lower() or "rule" in pushed.stderr.lower(), pushed.stderr


# ------------------------------------------------------------------- GC-11

@pytest.mark.req("FR-033", "FR-081")
def test_gc11_approval_gate_fails_for_signed_evidence_whose_attestation_does_not_match(live):
    """A second evidence record for the same run, signed with the recording key, holds a result file GitHub never attested.

    The owner approved the change with that evidence. The record is correctly
    signed, the approval is real; the gate must refuse all the same.
    """
    change = live.one("with a second, forged evidence record and an approval that names it",
                      lambda c: len(c.evidence) >= 2 and any(a.data["covers"][0]["evidence"] == c.evidence[-1].id for a in c.approvals))
    forged = change.evidence[-1]
    assert forged.signer.endswith("@role-factory") and forged.data["result"] == "passed"      # the record itself is in order
    assert not merged(change)
    for stored in (False, True):
        decision = live.rule(change, stored=stored)
        assert decision.passed is False
        assert any("the attestation of the result file did not verify" in reason for reason in decision.reasons), decision.reasons
    gate = live.gate_runs(change.head)
    assert gate and gate[-1]["status"] == "completed" and gate[-1]["conclusion"] == "failure"
    newest_approval = max(a.data["created"] for a in change.approvals)
    assert (gate[-1].get("started_at") or "") >= newest_approval, "approval-gate has not run since the approval"


# ------------------------------------------------------------------- GC-13

@pytest.mark.req("FR-081", "FR-033")
def test_gc13_core_and_approval_gate_both_refuse_after_a_failed_and_a_later_passed_attempt(live):
    """The change was verified and approved, and the gate was green. Then `verify-trusted` was run again, failed and passed."""

    def run_again(change):
        if len(change.evidence) != 1 or not change.approvals or change.pull is None:
            return False
        found = live.verification.find_verification(change.pull["number"], change.head)
        return isinstance(found, Completed) and len(found.attempts) >= 2 and not found.passed and found.attempts[-1][2] == "success"

    change = live.one("that is approved and whose verification was run again with a failed and a later passed attempt", run_again)
    assert not merged(change)
    found = live.verification.find_verification(change.pull["number"], change.head)
    print("attempts:", found.attempts)
    for stored in (False, True):                       # False: as approval-gate decides; True: as the core decides before a merge
        decision = live.rule(change, stored=stored)
        assert decision.passed is False
        assert any("an attempt of the verification failed" in reason for reason in decision.reasons), decision.reasons
    gate = live.gate_runs(change.head)
    conclusions = [r["conclusion"] for r in gate if r["status"] == "completed"]
    print("approval-gate on the head, oldest first:", conclusions)
    assert conclusions and conclusions[-1] == "failure"
    last_attempt = live.github.run_attempt(found.run_id, found.attempt)
    assert (gate[-1].get("started_at") or "") >= (last_attempt.get("updated_at") or ""), \
        "approval-gate has not run since the last attempt of verify-trusted; start it again with the label"


# -------------------------------------------------------------------- FR-034

@pytest.mark.req("FR-034")
def test_rejected_change_has_a_record_with_its_reason_a_closed_pull_request_and_its_branch(live):
    change = live.one("that the owner rejected", lambda c: bool(c.rejections))
    rejection = change.rejections[-1]
    assert rejection.signer.endswith("@role-human") and rejection.data["reason"].strip()
    assert rejection.path == f"rejections/changes/{change.head}/{rejection.id}.yaml"
    assert change.pull["state"] == "closed" and not merged(change)
    comments = live.github._api(f"/issues/{change.pull['number']}/comments")
    assert any(rejection.id in comment["body"] for comment in comments)
    assert live.github._api(f"/branches/{change.branch.replace('/', '%2F')}")["commit"]["sha"] == change.head
    assert live.rule(change, stored=False).passed is False
