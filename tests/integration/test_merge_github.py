"""Integration tests of the approval gate and the merge, against the integration repository on GitHub.

Specification: docs/03-architecture/spec/github-and-ci.md, section 12: GC-01, GC-05, GC-06, GC-07,
GC-11, GC-12 and GC-13. How the repository gets into the states these tests need is in
docs/04-engineering-process/integration-setup.md, sections 10 to 14.

Run by the owner, never by the CI of the factory:

    FACTORY_INTEGRATION_REPO    the local clone of the integration repository, records branch pulled
    FACTORY_RECORDING_KEY       the recording key (only its public part is read here)
    FACTORY_RUN_A               the run whose change the core merged: GC-01, GC-06
    FACTORY_RUN_B               the run that was approved and then left behind by the merge of A: GC-05, GC-12
    FACTORY_RUN_C               the run whose verification was run again, failed and passed: GC-13
    FACTORY_RUN_D               the run with the forged evidence, approved and then rejected: GC-11, FR-034
    FACTORY_INTEGRATION_WRITE   set to 1 for GC-07 and GC-12 (see below)

The tests look. They write no record, push nothing and merge nothing, with two
exceptions that try something GitHub must refuse: GC-07 tries to push a commit
to the default branch, and GC-12 tries to merge a pull request that is not up
to date. Both run only with FACTORY_INTEGRATION_WRITE=1, and only after they
have read from the API that the protection rule that must refuse them is there.

The owner names the run of each test. No test chooses "the first change that
matches": in the first full run of this suite (27 Nov 2026) that picked a
change GitHub had merged where one merged by the core was meant, and a rejected
change where an approved one was meant. A test whose variable is not set is
skipped and names the variable; a variable that names an unknown run fails.
"""

import os
import subprocess
import time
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
        self.pull = max(pulls, key=lambda pull: pull["number"]) if pulls else None
        # the records branch as it was before the owner rejected this change, or its head if he did not
        first = min((r for r in self.rejections), key=lambda r: live.position[r.id], default=None)
        self.before_rejection = f"{first.commit}^" if first else "refs/heads/factory-records"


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
        self.position = {record.id: index for index, record in enumerate(self.records)}
        self.key = os.environ.get("FACTORY_RECORDING_KEY", "unused")
        self.verification = Verification(self.repo, self.branch, self.github, self.key)
        self.merge = Merge(self.repo, self.branch, self.github, remote=None)
        self.default = self.github.repository()["default_branch"]
        completed = [r for r in self.records if r.kind == "run" and r.data["outcome"] == "completed"]
        self.changes = [Change(self, run) for run in completed]

    def change(self, letter):
        """The change of the run the owner named with FACTORY_RUN_<letter>, or skip and name the variable."""
        variable = f"FACTORY_RUN_{letter}"
        run_id = os.environ.get(variable)
        if not run_id:
            pytest.skip(f"{variable} is not set; it names the run of this test (integration-setup.md, section 14)")
        found = [c for c in self.changes if c.run_id == run_id]
        if not found:
            pytest.fail(f"{variable} names {run_id}, which is not a completed run on the local records branch")
        if found[0].pull is None:
            pytest.fail(f"the run {run_id} of {variable} has no pull request on GitHub")
        return found[0]

    def tree(self, sha):
        return self.commit(sha)["tree"]["sha"]

    def commit(self, sha):
        return self.github._api(f"/git/commits/{sha}")

    def gate_runs(self, head):
        """The check runs of `approval-gate` on a commit, oldest first."""
        runs = [r for r in self.github.check_runs(head) if r["name"] == "approval-gate" and r["app"]["slug"] == "github-actions"]
        return sorted(runs, key=lambda r: (r.get("started_at") or "", r["id"]))

    def rule(self, change, *, stored, records=None):
        """The rule for a merge as `approval-gate` applies it, for the default branch as it was at the base of the change.

        `records` names the state of the records branch to judge; by default
        the state before the rejection of the change, if it was rejected. The
        rule reports a rejection alone, without the other reasons, so the
        reason a test looks for is visible only before the rejection record.
        """
        signers = subprocess.run(["git", "-C", str(self.repo), "show", f"{change.base}:.factory/allowed_signers"],
                                 capture_output=True, check=True).stdout
        file = self.branch.head_file.parent / "signers"
        file.write_bytes(signers)
        return merge_rule.check_merge(self.repo, self.repo, change.head, file, self.github, pull_request=change.pull["number"],
                                      records_ref=records or change.before_rejection, trusted_ref=change.base,
                                      stored_attestation=stored)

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
    change = live.change("A")
    assert merged(change), f"the pull request of {change.run_id} is not merged; merge it with merge.py first"
    compared = live.github._api(f"/compare/{change.base}...{change.head}")
    assert (compared["ahead_by"], compared["behind_by"]) == (1, 0)             # one commit on the base
    assert [p["sha"] for p in live.commit(change.head)["parents"]] == [change.base]
    assert change.pull["head"]["ref"] == change.branch and change.pull["base"]["ref"] == live.default
    merge_commit = live.commit(change.pull["merge_commit_sha"])
    # A merge by the core is a merge commit of the head onto the base of the work order: the core merges only
    # while the default branch is at that base. A pull request that GitHub merged onto a later commit fails here.
    assert [p["sha"] for p in merge_commit["parents"]] == [change.base, change.head]
    # what the merge needed is on the records branch: passed evidence for the head, and an approval by a human
    assert any(e.data["result"] == "passed" and e.data["implementation_commit"] == change.head for e in change.evidence)
    assert change.approvals and all(a.signer.endswith("@role-human") for a in change.approvals)
    assert not change.rejections
    assert live.gate_runs(change.head)[-1]["conclusion"] == "success"
    assert live.github._api(f"/branches/{change.branch.replace('/', '%2F')}")["commit"]["sha"] == change.head   # the branch is kept


# ------------------------------------------------------------------- GC-06

@pytest.mark.req("FR-032")
def test_gc06_after_the_merge_the_tree_of_the_default_branch_is_the_tree_of_the_implementation_commit(live):
    change = live.change("A")
    assert merged(change), f"the pull request of {change.run_id} is not merged; merge it with merge.py first"
    merge_commit = live.commit(change.pull["merge_commit_sha"])
    assert merge_commit["tree"]["sha"] == live.tree(change.head)
    assert merge_commit["tree"]["sha"] != live.tree(change.base), "the change changed nothing; the test would show nothing"
    evidence = next(e for e in change.evidence if e.data["result"] == "passed")
    assert evidence.data["implementation_commit"] == change.head and evidence.data["base_commit"] == change.base


# ------------------------------------------------------------------- GC-05

@pytest.mark.req("FR-032")
def test_gc05_after_the_default_branch_moved_the_merge_is_refused_with_a_blocker_base_moved(live):
    change = live.change("B")
    moved = [b for b in change.blockers if b.data["reason"]["code"] == "base_moved"]
    assert moved, f"{change.run_id} has no blocker base_moved; run merge.py for it after the merge of A"
    assert not merged(change), f"the pull request of {change.run_id} was merged although the default branch had moved"
    assert live.github.branch(live.default)["sha"] != change.base
    (blocker,) = moved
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
    change = live.change("B")
    assert change.pull["state"] == "open", f"the pull request of {change.run_id} is not open"
    status = live.protection().get("required_status_checks") or {}
    if status.get("strict") is not True:
        pytest.fail("the protection rule does not require the branch to be up to date; nothing was tried")
    assert live.gate_runs(change.head)[-1]["conclusion"] == "success", "approval-gate must be green, so that only the base refuses"
    before = live.github.branch(live.default)
    assert before["sha"] != change.base

    # What GitHub itself says about the pull request before anything is tried. On 27 Nov 2026 GitHub merged a
    # pull request in this situation; its head had the same tree as the default branch. Both facts are printed,
    # so that an accepted merge can be told apart from one that the identical content explains.
    compared = live.github._api(f"/compare/{before['sha']}...{change.head}")
    print("behind the default branch by", compared["behind_by"], "commits; ahead by", compared["ahead_by"])
    print("tree of the head equals tree of the default branch:", live.tree(change.head) == before["tree"])
    state = "unknown"
    for _ in range(12):                                # GitHub computes this in the background, on request
        state = live.github._api(f"/pulls/{change.pull['number']}")["mergeable_state"]
        if state != "unknown":
            break
        time.sleep(5)
    print("mergeable_state before the attempt:", state)
    assert compared["behind_by"] > 0
    if live.tree(change.head) == before["tree"]:
        pytest.fail("the head of the pull request has the same tree as the default branch: this is the case of 27 Nov 2026, "
                    "in which GitHub merged. Nothing was tried. Use runs of the test adapter that make distinct changes.")

    with pytest.raises(GitHubError) as refused:
        live.github.merge_pull_request(change.pull["number"], change.head)
    print("GitHub answered:", refused.value)
    assert live.github.branch(live.default)["sha"] == before["sha"]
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
    change = live.change("D")
    assert len(change.evidence) >= 2, f"{change.run_id} has no second evidence record; run forge_evidence.py for it"
    forged = change.evidence[-1]
    assert any(a.data["covers"][0]["evidence"] == forged.id for a in change.approvals), \
        f"no approval of {change.run_id} names the forged evidence {forged.id}; approve the change after forging"
    assert forged.signer.endswith("@role-factory") and forged.data["result"] == "passed"      # the record itself is in order
    assert not merged(change)
    for stored in (False, True):
        decision = live.rule(change, stored=stored)
        assert decision.passed is False
        assert any("the attestation of the result file did not verify" in reason for reason in decision.reasons), decision.reasons
    if change.rejections:
        # after the rejection the rule says only that, whatever else is wrong (a decision for the owner, see the report)
        after = live.rule(change, stored=False, records="refs/heads/factory-records")
        assert after.passed is False and all("was rejected by" in reason for reason in after.reasons), after.reasons
    gate = live.gate_runs(change.head)
    assert gate and gate[-1]["status"] == "completed" and gate[-1]["conclusion"] == "failure"
    newest_approval = max(a.data["created"] for a in change.approvals)
    assert (gate[-1].get("started_at") or "") >= newest_approval, "approval-gate has not run since the approval"


# ------------------------------------------------------------------- GC-13

@pytest.mark.req("FR-081", "FR-033")
def test_gc13_core_and_approval_gate_both_refuse_after_a_failed_and_a_later_passed_attempt(live):
    """The change was verified and approved, and the gate was green. Then `verify-trusted` was run again, failed and passed."""

    change = live.change("C")
    assert change.evidence and change.approvals, f"{change.run_id} needs its evidence and an approval of the change"
    assert not merged(change)
    found = live.verification.find_verification(change.pull["number"], change.head)
    assert isinstance(found, Completed), f"the verification of {change.run_id} is not completed: {found}"
    print("attempts:", found.attempts)
    conclusions = [conclusion for _, _, conclusion in found.attempts]
    assert len(conclusions) >= 2 and conclusions[-1] == "success" and any(c != "success" for c in conclusions[:-1]), \
        f"the verification of {change.run_id} has the attempts {conclusions}; it needs a failed attempt and a later passed one"
    assert found.passed is False
    for stored in (False, True):                       # False: as approval-gate decides; True: as the core decides before a merge
        decision = live.rule(change, stored=stored)
        assert decision.passed is False
        assert any("an attempt of the verification failed" in reason for reason in decision.reasons), decision.reasons
    gate = live.gate_runs(change.head)
    gate_conclusions = [r["conclusion"] for r in gate if r["status"] == "completed"]
    print("approval-gate on the head, oldest first:", gate_conclusions)
    assert gate_conclusions and gate_conclusions[-1] == "failure"
    last_attempt = live.github.run_attempt(found.run_id, found.attempt)
    assert (gate[-1].get("started_at") or "") >= (last_attempt.get("updated_at") or ""), \
        "approval-gate has not run since the last attempt of verify-trusted; start it again with the label"


# -------------------------------------------------------------------- FR-034

@pytest.mark.req("FR-034")
def test_rejected_change_has_a_record_with_its_reason_a_closed_pull_request_and_its_branch(live):
    change = live.change("D")
    assert change.rejections, f"{change.run_id} is not rejected; reject it with reject_change.py"
    rejection = change.rejections[-1]
    assert rejection.signer.endswith("@role-human") and rejection.data["reason"].strip()
    assert rejection.path == f"rejections/changes/{change.head}/{rejection.id}.yaml"
    assert change.pull["state"] == "closed" and not merged(change)
    comments = live.github._api(f"/issues/{change.pull['number']}/comments")
    assert any(rejection.id in comment["body"] for comment in comments)
    assert live.github._api(f"/branches/{change.branch.replace('/', '%2F')}")["commit"]["sha"] == change.head
    final = live.rule(change, stored=False, records="refs/heads/factory-records")
    assert final.passed is False and any(rejection.id in reason for reason in final.reasons)
