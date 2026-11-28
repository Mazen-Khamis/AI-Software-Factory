"""Tests of a change of the owner through a signed owner branch (ADR-0009).

The rule is `factory.merge_rule.check_owner_change`, decision points 2 and 3. It is the one
implementation that `verify-trusted` runs (through the gate script, `--owner-verify`), that
`approval-gate` runs again (`check_owner_merge`), and that the core runs a third time before it merges
(`Merge.merge_owner_change`). OC-01 to OC-06 are the tests of the decision record, as far as they can
be made without GitHub; what GitHub itself refuses (OC-03, OC-05) is in tests/integration/.

Every key is a throwaway key made for the test. Commits are built with Git plumbing.
"""

import calendar
import json
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path

import pytest
import yaml
from jsonschema import Draft202012Validator

from factory import merge_rule
from factory.merge import ChangeRefused, Merge, MergeStep, shipped_files
from factory.merge_rule import (
    OWNER_MAY_NOT_TOUCH, OWNER_RESULT, OWNER_SCHEMAS, check_owner_change, check_owner_merge, form_problem,
    keys_valid_now, owner_result,
)
from factory.adapters import FakeClock
from helpers.fake_github import REPOSITORY, FakeGitHub
from helpers.packages import add_remote, remote_refs
from helpers.records_project import fixture, keygen, public
from helpers.task_project import TaskProject

ROOT = Path(__file__).resolve().parents[2]
OWNER = "owner@role-human"
PULL, RUN = 11, 45490000001
DONE, OK, BAD = "completed", "success", "failure"
TASK_3 = fixture("task.yaml").replace(b"id: TASK-0001", b"id: TASK-0003")
HONEST = {"tasks/TASK-0003.yaml": TASK_3, "tests/acceptance/test_more.py": b"def test_more():\n    assert False\n"}


def stamp(seconds):
    return time.strftime("%Y%m%d%H%M%SZ", time.gmtime(seconds))


class OwnerProject:
    """A project that is set up, and what the owner does to it on a branch `owner/<topic>`."""

    def __init__(self, tmp_path):
        self.project = TaskProject(tmp_path)
        self.project.commit("main", shipped_files())
        self.repo = self.project.repo
        self.now = int(time.time())
        self.branches = 0

    @property
    def base(self):
        return self.project.main

    def set_signers(self, text):
        """A new list of signers on the default branch: what a merged change of the list leaves behind."""
        self.project.commit("main", {".factory/allowed_signers": text.encode()}, key=self.project.human)

    def change(self, files=None, key="human", branch=None, parents=None, when=None):
        """One commit of an owner branch, signed with the named key of the project, or unsigned for None."""
        if branch is None:
            self.branches += 1
            branch = f"owner/topic-{self.branches}"
        exists = self.project.git("rev-parse", "--verify", "--quiet", f"refs/heads/{branch}", check=False)
        signer = getattr(self.project, key) if isinstance(key, str) else key
        return self.project.commit(branch, HONEST if files is None else files, key=signer,
                                   parents=parents or [exists or self.base], when=when)

    def problems(self, head, base=None, now=None):
        return check_owner_change(self.repo, base or self.base, head, self.now if now is None else now)

    # GitHub, for the gate and the core

    def on_github(self, branch, head, checks=("verify-trusted", "approval-gate")):
        self.remote = add_remote(self.project)
        self.project.git("push", "--quiet", "origin", f"refs/heads/{branch}:refs/heads/{branch}")
        self.github = FakeGitHub({branch: head})
        self.github.remote = self.remote
        self.github.pulls.append({"number": PULL, "state": "open", "title": branch, "body": "", "base": {"ref": "main"},
                                  "head": {"ref": branch, "sha": head}, "html_url": "https://github.com/owner/trusscalc/pull/11"})
        self.github.set_up(public(self.project.human))
        for name in checks:
            self.github.add_check(head, name)
        self.clock = FakeClock(datetime.fromtimestamp(self.now, timezone.utc))     # the time of the checks of the test
        self.merge = Merge(self.repo, self.project.records, self.github, self.clock)
        return self.github

    def verified(self, head, attempts=((DONE, OK),), **changes):
        """`verify-trusted` ran for the pull request and wrote the attested result of an owner change."""
        result = owner_result([], "success", repository_id=REPOSITORY["id"], run_id=RUN, attempt=len(attempts),
                              pull_request=PULL, base=self.base, head=head)
        result.update(changes)
        self.github.add_run(RUN, PULL, head, attempts)
        self.github.add_result(RUN, result, attempt=len(attempts))
        return result

    def gate(self, head, **options):
        return check_owner_merge(self.repo, self.repo, head, self.github, pull_request=PULL, trusted_ref=self.base,
                                 now=options.pop("now", self.now), **options)


@pytest.fixture
def owner(tmp_path):
    return OwnerProject(tmp_path)


def refused(problems, word):
    assert problems and any(word in problem for problem in problems), problems


# --------------------------------------------------------------- an honest change

@pytest.mark.req("FR-022", "SR-024")
def test_change_signed_by_the_owner_that_adds_a_task_and_a_test_and_changes_the_frame_holds(owner):
    first = owner.change(branch="owner/new-task")
    frame = fixture("frame.yaml").replace(b"agent: claude-code", b"agent: test")
    second = owner.change({".factory/frame.yaml": frame, "requirements/REQ-0002.yaml":
                           fixture("requirement.yaml").replace(b"id: REQ-0001", b"id: REQ-0002")}, branch="owner/new-task")
    assert owner.problems(first) == [] and owner.problems(second) == []
    # an owner change may add tests that fail until a task implements them: nothing of it is run
    assert b"assert False" in HONEST["tests/acceptance/test_more.py"]


@pytest.mark.req("FR-022")
def test_change_of_the_list_of_signers_holds_and_cannot_sign_itself_in(owner, tmp_path):
    """Decision point 2: the list is read at the base, so a key the change adds cannot sign the change."""
    new = keygen(owner.project.keys, "human-2")
    wider = owner.project.signers + f"{OWNER} {public(new)}\n".encode()
    by_the_owner = owner.change({".factory/allowed_signers": wider})
    assert owner.problems(by_the_owner) == []
    by_the_new_key = owner.change({".factory/allowed_signers": wider}, key=new)
    refused(owner.problems(by_the_new_key), "no good signature of a key of owner@role-human")
    # after the merge of the first, the new key counts
    owner.set_signers(wider.decode())
    assert owner.problems(owner.change(key=new)) == []


# ------------------------------------------------------------------------ OC-01

@pytest.mark.req("SR-024", "SR-020")
def test_oc01_commit_signed_with_a_retired_key_is_refused_also_when_it_is_dated_back(owner, tmp_path):
    limit = owner.now - 3600
    new = keygen(owner.project.keys, "human-2")
    owner.set_signers(f'{OWNER} valid-before="{stamp(limit)}" {public(owner.project.human)}\n'
                      f'{OWNER} {public(new)}\n'
                      f'factory@role-factory {public(owner.project.factory)}\n')
    retired = owner.change(key="human")
    refused(owner.problems(retired), f"the commit {retired} has no good signature of a key of {OWNER} that is valid now")

    # Dated back to a day on which the key still counted. Git alone accepts this commit: it judges the
    # signature at the time the commit claims.
    dated_back = owner.change(key="human", when=limit - 86400)
    listed = tmp_path / "the-list-as-it-is"
    listed.write_bytes(owner.project.git("show", f"{owner.base}:.factory/allowed_signers").encode() + b"\n")
    alone = subprocess.run(["git", "-C", str(owner.repo), "-c", "gpg.format=ssh", "-c", f"gpg.ssh.allowedSignersFile={listed}",
                            "verify-commit", dated_back], capture_output=True, env={**__import__("os").environ, "TZ": "UTC"})
    assert alone.returncode == 0, alone.stderr
    refused(owner.problems(dated_back), f"the commit {dated_back} has no good signature")
    # the key that is valid now signs a change that holds, whatever time its commit claims
    assert owner.problems(owner.change(key=new)) == [] and owner.problems(owner.change(key=new, when=limit - 86400)) == []

    # refused by all three: the result of verify-trusted, the gate, the core
    assert owner_result(owner.problems(dated_back), "success", repository_id=1, run_id=2, attempt=1, pull_request=3,
                        base=owner.base, head=dated_back)["result"] == "failed"
    owner.project.git("update-ref", "refs/heads/owner/retired", dated_back)
    github = owner.on_github("owner/retired", dated_back)
    owner.verified(dated_back)                                     # even with a result that says "passed"
    assert owner.gate(dated_back).passed is False
    step = owner.merge.merge_owner_change("owner/retired")
    assert step.merged is False and "merge_pull_request" not in github.calls
    refused(list(step.reasons), "no good signature")


@pytest.mark.req("SR-024")
def test_oc01_with_no_valid_key_of_the_owner_at_the_base_nothing_is_an_owner_change(owner):
    owner.set_signers(f'{OWNER} valid-before="{stamp(owner.now - 60)}" {public(owner.project.human)}\n'
                      f'factory@role-factory {public(owner.project.factory)}\n')
    refused(owner.problems(owner.change()), "holds no key of owner@role-human that is valid at the time of this check")


# ------------------------------------------------------------------------ OC-02

@pytest.mark.req("SR-024", "SR-007")
@pytest.mark.parametrize("key", ["guest", "factory", "stranger", None])
def test_oc02_commit_of_another_human_of_the_recording_key_of_an_unknown_key_or_unsigned_is_refused(owner, key):
    """`guest` is a valid key of another human principal on the list; `factory` is the recording key."""
    head = owner.change(key=key)
    refused(owner.problems(head), f"the commit {head} has no good signature of a key of {OWNER}")


@pytest.mark.req("SR-024")
def test_oc02_every_commit_from_the_base_to_the_head_must_be_signed_by_the_owner(owner):
    first = owner.change(branch="owner/mixed")
    second = owner.change({"notes.md": b"x\n"}, key="guest", branch="owner/mixed")
    third = owner.change({"notes.md": b"y\n"}, branch="owner/mixed")
    assert owner.problems(first) == []
    refused(owner.problems(third), f"the commit {second} has no good signature")
    assert len(owner.problems(third)) == 1                              # the two commits of the owner are not named


@pytest.mark.req("SR-024")
def test_owner_branch_holds_no_merge_commit_and_lies_on_top_of_the_default_branch(owner):
    one = owner.change(branch="owner/a")
    other = owner.change({"notes.md": b"x\n"}, branch="owner/b")
    merged = owner.change({"more.md": b"z\n"}, branch="owner/a", parents=[one, other])
    refused(owner.problems(merged), "an owner branch holds no merge commit")
    assert owner.problems(owner.base) != [] and "at least one commit" in owner.problems(owner.base)[0]
    refused(check_owner_change(owner.repo, "0" * 40, one, owner.now), "is not a commit of this repository")
    refused(check_owner_change(owner.repo, owner.base, "main", owner.now), "is not a commit of this repository")


# ------------------------------------------------------------------------ OC-03

@pytest.mark.req("FR-032", "FR-033")
def test_oc03_after_the_default_branch_moved_the_checks_do_not_hold_for_the_old_head(owner):
    """What the factory's own checks say. That GitHub then refuses the merge until the checks ran again
    on the new base is the rule "up to date" of the protection, shown by the integration test."""
    head = owner.change(branch="owner/early")
    old_base = owner.base
    github = owner.on_github("owner/early", head)
    owner.verified(head)
    assert owner.gate(head).passed is True

    wider = owner.project.signers + b"# a comment the owner added\n"
    owner.set_signers(wider.decode())                                   # the default branch moves, its list included
    assert owner.base != old_base
    refused(owner.problems(head), "does not lie on top of the head")
    decision = owner.gate(head)
    assert decision.passed is False and "does not lie on top" in decision.reasons[0]
    # brought up to date, the head is another commit; the old result names the old base and the old head
    again = owner.change(branch="owner/early", parents=[owner.base])
    github.runs.clear()
    owner.github.add_run(RUN, PULL, again, [(DONE, OK)])
    github.add_result(RUN, owner_result([], "success", repository_id=REPOSITORY["id"], run_id=RUN, attempt=1,
                                        pull_request=PULL, base=old_base, head=head))
    stale = owner.gate(again)
    assert stale.passed is False
    assert any("base_commit" in reason for reason in stale.reasons) and any("head_commit" in reason for reason in stale.reasons)


# ------------------------------------------------------------------------ OC-04

@pytest.mark.req("SR-007", "FR-033")
@pytest.mark.parametrize("path", [".github/workflows/verify-trusted.yml", ".github/workflows/new.yml", ".github/CODEOWNERS",
                                  ".factory/gate/approval_gate.py", ".factory/verify/make_result.py",
                                  ".factory/agent/agent_job.py", ".factory/agent/new-file.txt"])
def test_oc04_change_that_touches_the_workflows_or_a_shipped_file_is_refused(owner, path):
    refused(owner.problems(owner.change({path: b"changed by the owner\n"})), f"the change touches {path}")
    removed = owner.change({".github/workflows/approval-gate.yml": None})
    refused(owner.problems(removed), "the change touches .github/workflows/approval-gate.yml")


@pytest.mark.support
def test_every_file_the_factory_ships_lies_where_an_owner_change_may_not_touch():
    assert all(path.startswith(OWNER_MAY_NOT_TOUCH) for path in shipped_files())
    assert OWNER_MAY_NOT_TOUCH[0] == ".github/"                         # `.github/` as a whole, not only the workflows


@pytest.mark.req("FR-007")
@pytest.mark.parametrize("frame,word", [
    (b"schema: factory/frame/1\nproject: trusscalc\nowner: owner@role-human\nconfidentiality: open\nagent: test\n", "approvers"),
    (fixture("frame.yaml").replace(b"confidentiality: open", b"confidentiality: public"), "confidentiality"),
    (fixture("frame.yaml") + b"extra: 1\n", "extra"),
    (b"- not\n- a frame\n", "must be of type object"),
    (b"owner: [unclosed\n", "not valid YAML"),
    (None, "does not exist"),
])
def test_oc04_frame_that_does_not_fit_its_schema_is_refused(owner, frame, word):
    refused(owner.problems(owner.change({".factory/frame.yaml": frame})), word)


@pytest.mark.req("SR-023")
def test_oc04_change_of_the_owner_named_in_the_frame_is_refused(owner):
    frame = fixture("frame.yaml").replace(b"owner: owner@role-human", b"owner: guest@role-human")
    refused(owner.problems(owner.change({".factory/frame.yaml": frame})), "names guest@role-human as owner")


@pytest.mark.req("FR-007")
@pytest.mark.parametrize("path,content,word", [
    ("tasks/TASK-0003.yaml", TASK_3.replace(b"runs: 3", b"runs: 0"), "at least 1"),
    ("tasks/TASK-0003.yaml", TASK_3.replace(b"id: TASK-0003", b"id: TASK-0004"), "does not fit its name"),
    ("tasks/TASK-0003.yaml", b"id: TASK-0003\n", "has no field"),
    ("requirements/REQ-0002.yaml", b"schema: factory/requirement/1\nid: REQ-0002\nstatement: ''\nacceptance_criteria: [a]\n", "must not be empty"),
    ("requirements/REQ-0002.yaml", b"\xff\xfe", "not valid YAML"),
])
def test_oc04_requirement_or_task_that_does_not_fit_its_schema_is_refused(owner, path, content, word):
    refused(owner.problems(owner.change({path: content})), word)


@pytest.mark.req("FR-032")
@pytest.mark.parametrize("mode", ["120000", "100755"])
def test_oc04_change_may_add_regular_files_only(owner, mode):
    refused(owner.problems(owner.change({"tools/run.sh": (mode, b"target\n")})), f"with mode {mode}")


# ------------------------------------------------------------------------ OC-06

@pytest.mark.req("SR-024", "FR-033")
def test_oc06_key_that_reaches_its_limit_after_the_checks_and_before_the_merge_is_refused_by_the_core(owner):
    head = owner.change(branch="owner/late")
    github = owner.on_github("owner/late", head)
    limit = calendar.timegm(owner.clock.now().utctimetuple()) + 3600
    owner.set_signers(f'{OWNER} valid-before="{stamp(limit)}" {public(owner.project.human)}\n'
                      f'factory@role-factory {public(owner.project.factory)}\n')
    head = owner.change(branch="owner/late", parents=[owner.base])
    owner.project.git("push", "--quiet", "origin", "refs/heads/main:refs/heads/main",
                      "+refs/heads/owner/late:refs/heads/owner/late")
    github.pulls[0]["head"]["sha"] = head
    for name in ("verify-trusted", "approval-gate"):
        github.add_check(head, name)                                    # both checks passed, while the key was valid
    assert owner.problems(head, now=limit - 1) == []
    owner.clock.advance(61)                                             # the limit has passed
    step = owner.merge.merge_owner_change("owner/late")
    assert step.merged is False and "merge_pull_request" not in github.calls
    refused(list(step.reasons), "holds no key of owner@role-human that is valid at the time of this check")
    assert remote_refs(owner.remote)["refs/heads/main"] == owner.base


@pytest.mark.req("SR-024")
@pytest.mark.parametrize("left", ["nobody", "a retired key", "an unreadable list"])
def test_oc06_change_that_leaves_no_valid_key_of_the_owner_on_the_list_is_refused(owner, left):
    factory = f"factory@role-factory {public(owner.project.factory)}\n"
    text = {"nobody": factory,
            "a retired key": f'{OWNER} valid-before="{stamp(owner.now - 1)}" {public(owner.project.human)}\n' + factory,
            "an unreadable list": f"{OWNER},other@role-human {public(owner.project.human)}\n" + factory}[left]
    problems = owner.problems(owner.change({".factory/allowed_signers": text.encode()}))
    refused(problems, "after the change, the list of signers")
    removed = owner.change({".factory/allowed_signers": None})
    refused(owner.problems(removed), "after the change, the list of signers cannot be read")


@pytest.mark.req("SR-024")
def test_key_that_is_not_valid_yet_does_not_count_and_a_time_is_read_in_utc(owner):
    text = (f'{OWNER} valid-after="{stamp(1000)}",valid-before="{stamp(2000)}" ssh-ed25519 AAAA\n'
            f'guest@role-human ssh-ed25519 BBBB\n').encode()
    assert keys_valid_now(text, OWNER, 999) == [] and keys_valid_now(text, OWNER, 2000) == []
    assert keys_valid_now(text, OWNER, 1000) == keys_valid_now(text, OWNER, 1999) == [("ssh-ed25519", "AAAA")]
    assert keys_valid_now(text, "nobody@role-human", 1500) == []
    assert stamp(0) == "19700101000000Z"


# ------------------------------------------------------- the result and the gate

@pytest.mark.req("FR-080", "SR-021")
def test_result_of_an_owner_change_names_base_and_head_and_fits_its_own_schema(owner):
    schema = json.loads((ROOT / "schemas" / "factory-owner-result-1.schema.json").read_text(encoding="utf-8"))
    head = owner.change()
    values = dict(repository_id=7, run_id=8, attempt=2, pull_request=9, base=owner.base, head=head)
    passed = owner_result([], "success", **values)
    assert passed == {"schema": OWNER_RESULT, "kind": "owner_change", "repository_id": 7, "run": {"id": 8, "attempt": 2},
                      "pull_request": 9, "base_commit": owner.base, "head_commit": head, "definition_commit": owner.base,
                      "result": "passed", "problems": []}
    assert owner_result(["x"], "success", **values)["result"] == "failed"
    assert owner_result([], "failure", **values)["result"] == "failed"                 # the secret scanner found something
    assert owner_result([], "skipped", **values)["result"] == "not executable"
    assert owner_result([], "", **values)["result"] == "not executable"
    for result in (passed, owner_result(["x"], "failure", **values)):
        assert list(Draft202012Validator(schema).iter_errors(result)) == []
    # never to be read as the result of a task
    task_schema = json.loads((ROOT / "schemas" / "factory-result-1.schema.json").read_text(encoding="utf-8"))
    assert list(Draft202012Validator(task_schema).iter_errors(passed)) != []


@pytest.mark.req("FR-033", "FR-081")
def test_gate_passes_only_with_the_attested_result_for_exactly_this_base_and_head(owner):
    head = owner.change(branch="owner/gate")
    github = owner.on_github("owner/gate", head)
    owner.verified(head)
    decision = owner.gate(head)
    assert decision.passed is True and decision.reasons == ()
    assert "attestation_verify" in github.calls and "result_file" in github.calls


@pytest.mark.req("FR-033", "FR-081")
@pytest.mark.parametrize("change,word", [
    ({"result": "failed"}, "result = failed"),
    ({"kind": "task"}, "kind = task"),
    ({"schema": "factory/result/1"}, "schema = factory/result/1"),
    ({"head_commit": "a" * 40}, "head_commit"),
    ({"base_commit": "b" * 40}, "base_commit"),
    ({"definition_commit": "b" * 40}, "definition_commit"),
    ({"repository_id": 5}, "repository_id"),
    ({"pull_request": 99}, "pull_request"),
    ({"run": {"id": RUN, "attempt": 3}}, "run"),
])
def test_gate_refuses_a_result_that_is_not_the_passed_result_of_this_owner_change(owner, change, word):
    head = owner.change(branch="owner/gate")
    owner.on_github("owner/gate", head)
    owner.verified(head, **change)
    decision = owner.gate(head)
    assert decision.passed is False and any(word in reason for reason in decision.reasons), decision.reasons


@pytest.mark.req("FR-033", "FR-081")
def test_gate_refuses_the_result_of_a_task_and_a_result_without_an_attestation_of_its_run(owner):
    head = owner.change(branch="owner/gate")
    github = owner.on_github("owner/gate", head)
    github.add_run(RUN, PULL, head, [(DONE, OK)])
    github.add_result(RUN, json.loads(fixture("result.json")), attempt=1)             # a passed result of a task
    refused(list(owner.gate(head).reasons), "not the result of an owner change")

    github.runs.clear()
    owner.verified(head)
    github.certificates[RUN] = github.certificate(RUN + 1, 1)                          # attested by another run
    refused(list(owner.gate(head).reasons), "no attestation of the result file is from the verification run it names")
    github.results.pop(RUN)
    refused(list(owner.gate(head).reasons), "left no result file")


@pytest.mark.req("FR-081")
def test_gate_applies_the_rule_on_attempts_and_waits_for_a_verification_that_has_not_ended(owner):
    head = owner.change(branch="owner/gate")
    github = owner.on_github("owner/gate", head)
    refused(list(owner.gate(head).reasons), "no run of verify-trusted is named")
    owner.verified(head, attempts=((DONE, BAD), (DONE, OK)))
    refused(list(owner.gate(head).reasons), "a later attempt that passed does not count")

    github.runs.clear()
    github.add_run(RUN, PULL, head, [("in_progress", None)])
    refused(list(owner.gate(head).reasons), "still in progress")
    waits = []

    def sleep(seconds):                                                 # the run ends while the gate waits
        waits.append(seconds)
        if len(waits) == 2:
            github.runs.clear()
            owner.verified(head)

    assert owner.gate(head, wait_seconds=60, sleep=sleep).passed is True and waits == [10, 10]
    github.runs.clear()
    github.add_run(RUN, PULL, head, [("in_progress", None)])
    waits.clear()
    assert owner.gate(head, wait_seconds=30, sleep=waits.append).passed is False and waits == [10, 10, 10]


@pytest.mark.req("FR-033")
def test_gate_checks_points_2_and_3_itself_whatever_the_result_file_says(owner):
    head = owner.change({".github/workflows/verify-trusted.yml": b"name: mine\n"}, branch="owner/gate")
    github = owner.on_github("owner/gate", head)
    owner.verified(head)                                                # a result that says "passed"
    decision = owner.gate(head)
    assert decision.passed is False and "the change touches .github/" in decision.reasons[0]
    assert "attestation_verify" not in github.calls                     # refused before GitHub is asked at all


@pytest.mark.req("FR-033")
def test_job_chooses_the_rule_by_the_name_of_the_branch_and_the_name_grants_nothing(owner, monkeypatch, tmp_path, capsys):
    head = owner.change(key="guest", branch="owner/not-the-owner")
    trusted = tmp_path / "trusted"
    subprocess.run(["git", "clone", "--quiet", "--branch", "main", str(owner.repo), str(trusted)], check=True)
    for name, value in {"HEAD_REF": "owner/not-the-owner", "HEAD_SHA": head, "PULL_REQUEST": str(PULL),
                        "GITHUB_REPOSITORY": "owner/trusscalc", "GITHUB_REPOSITORY_ID": "1", "DEFAULT_BRANCH": "main"}.items():
        monkeypatch.setenv(name, value)
    code = merge_rule.main(["--records", str(tmp_path / "none"), "--trusted", str(trusted), "--candidate", str(owner.repo),
                            "--gh", "gh-that-does-not-exist"])
    printed = capsys.readouterr().out
    assert code == 1 and "refused" in printed and "no good signature of a key of owner@role-human" in printed


@pytest.mark.req("FR-080")
def test_step_of_verify_trusted_writes_the_result_of_an_owner_change(owner, monkeypatch, tmp_path, capsys):
    good, bad = owner.change(branch="owner/good"), owner.change(key="factory", branch="owner/bad")
    trusted = tmp_path / "trusted"
    subprocess.run(["git", "clone", "--quiet", "--branch", "main", str(owner.repo), str(trusted)], check=True)
    env = {"HEAD_REF": "owner/good", "HEAD_SHA": good, "DEFINITION_SHA": owner.base, "PULL_REQUEST": "11",
           "REPOSITORY_ID": "9", "RUN_ID": "77", "RUN_ATTEMPT": "1", "SCAN_OUTCOME": "success",
           "GITHUB_OUTPUT": str(tmp_path / "output")}
    for name, value in env.items():
        monkeypatch.setenv(name, value)
    arguments = ["--owner-verify", str(tmp_path / "result.json"), "--trusted", str(trusted), "--candidate", str(owner.repo)]
    assert merge_rule.main(arguments) == 0
    written = json.loads((tmp_path / "result.json").read_text(encoding="utf-8"))
    assert written == owner_result([], "success", repository_id=9, run_id=77, attempt=1, pull_request=11, base=owner.base, head=good)
    assert (tmp_path / "output").read_text(encoding="utf-8") == "result=passed\n"

    monkeypatch.setenv("HEAD_REF", "owner/bad")
    monkeypatch.setenv("HEAD_SHA", bad)
    assert merge_rule.main(arguments) == 0                              # the file is written; the job is red by its result
    written = json.loads((tmp_path / "result.json").read_text(encoding="utf-8"))
    assert written["result"] == "failed" and "no good signature" in written["problems"][0]
    assert (tmp_path / "output").read_text(encoding="utf-8").endswith("result=failed\n")
    # a task branch is not judged by this step, and a trusted checkout at another commit judges nothing
    monkeypatch.setenv("HEAD_REF", "factory/TASK-0001/RUN-20261124T201503Z-3f9a0c")
    assert merge_rule.main(arguments) == 1
    monkeypatch.setenv("HEAD_REF", "owner/good")
    monkeypatch.setenv("DEFINITION_SHA", good)
    monkeypatch.setenv("HEAD_SHA", good)
    assert merge_rule.main(arguments) == 0
    assert json.loads((tmp_path / "result.json").read_text(encoding="utf-8"))["result"] == "failed"
    capsys.readouterr()


# ------------------------------------------------------------------- the core

@pytest.mark.req("FR-032", "FR-033")
def test_core_merges_an_owner_change_with_a_merge_commit_whose_tree_is_the_head_the_owner_signed(owner):
    head = owner.change(branch="owner/new-task")
    github = owner.on_github("owner/new-task", head)
    step = owner.merge.merge_owner_change("owner/new-task")
    assert isinstance(step, MergeStep) and step.merged is True and step.reasons == () and step.pull_request == PULL
    assert "need a new approval" in step.action
    merged = remote_refs(owner.remote)["refs/heads/main"]
    parents = subprocess.run(["git", "-C", str(owner.remote), "rev-list", "--parents", "-n", "1", merged],
                             capture_output=True, text=True, check=True).stdout.split()[1:]
    assert parents == [owner.base, head]                                # a merge commit: the signed commits stay in the history
    assert github.events[-1] == ("merged", PULL, head)
    assert step.written == ()                                           # no record: the signatures are the approval


@pytest.mark.req("FR-033")
@pytest.mark.parametrize("missing", ["verify-trusted", "approval-gate"])
def test_core_does_not_merge_an_owner_change_without_both_required_checks(owner, missing):
    head = owner.change(branch="owner/new-task")
    github = owner.on_github("owner/new-task", head, checks=[c for c in ("verify-trusted", "approval-gate") if c != missing])
    step = owner.merge.merge_owner_change("owner/new-task")
    assert step.merged is False and "merge_pull_request" not in github.calls
    refused(list(step.reasons), f"the required check {missing} has not run")
    github.add_check(head, missing, "failure")
    refused(list(owner.merge.merge_owner_change("owner/new-task").reasons), f"the required check {missing} ended with 'failure'")


@pytest.mark.req("FR-033", "SR-024")
def test_core_checks_the_owner_change_itself_whatever_the_checks_on_github_say(owner):
    head = owner.change(key="guest", branch="owner/new-task")
    github = owner.on_github("owner/new-task", head)                    # both checks are green on GitHub
    step = owner.merge.merge_owner_change("owner/new-task")
    assert step.merged is False and "merge_pull_request" not in github.calls
    refused(list(step.reasons), "no good signature of a key of owner@role-human")


@pytest.mark.req("FR-033")
def test_core_refuses_what_is_not_an_open_owner_change_and_a_local_branch_that_is_not_the_one_of_github(owner):
    head = owner.change(branch="owner/new-task")
    github = owner.on_github("owner/new-task", head)
    for name in ("factory/TASK-0001/RUN-20261124T201503Z-3f9a0c", "main", "owner/", "feature/x", ""):
        with pytest.raises(ChangeRefused, match="is not an owner branch"):
            owner.merge.merge_owner_change(name)
    with pytest.raises(ChangeRefused, match="has no open pull request"):
        owner.merge.merge_owner_change("owner/another")
    owner.project.commit("main", {"local-only.md": b"x\n"})             # the local default branch runs ahead of GitHub
    step = owner.merge.merge_owner_change("owner/new-task")
    assert step.merged is False and "local default branch is not the one of GitHub" in step.action
    assert "merge_pull_request" not in github.calls


@pytest.mark.req("FR-033")
def test_github_refusing_the_merge_is_reported_and_a_moved_head_is_not_merged(owner):
    head = owner.change(branch="owner/new-task")
    github = owner.on_github("owner/new-task", head)
    github.merge_error = "Required status check 'approval-gate' is expected."
    step = owner.merge.merge_owner_change("owner/new-task")
    assert step.merged is False and step.action == "nothing merged: GitHub refused the merge"
    assert remote_refs(owner.remote)["refs/heads/main"] == owner.base


# ------------------------------------------------------ the schemas the rule carries

@pytest.mark.support
def test_schemas_the_rule_carries_are_those_of_the_factory():
    for kind, carried in OWNER_SCHEMAS.items():
        committed = json.loads((ROOT / "schemas" / f"factory-{kind}-1.schema.json").read_text(encoding="utf-8"))
        assert carried == committed, f"OWNER_SCHEMAS[{kind!r}] in merge_rule.py differs from schemas/; copy it again"
    assert set(OWNER_SCHEMAS) == {"frame", "requirement", "task"}


def _variants(kind):
    """The valid fixture of a kind, and versions of it that a schema must refuse."""
    good = yaml.safe_load(fixture(f"{kind}.yaml"))
    yield good
    for key in good:
        yield {k: v for k, v in good.items() if k != key}                # a field is missing
        for wrong in (None, 7, "", [], {}, [1, 1], "x y", True, -1, 0, ["a", "a"], {"z": 1}):
            yield {**good, key: wrong}
    yield {**good, "unknown": 1}
    yield [good]
    yield "text"
    if kind == "task":
        for name in ("time_minutes", "turns", "runs"):
            for wrong in (0, 1.5, "3", True, None):
                yield {**good, "limits": {**good["limits"], name: wrong}}
        yield {**good, "limits": {**good["limits"], "more": 1}}
        yield {**good, "acceptance_tests": ["../outside.py"]}
        yield {**good, "allowed_paths": ["/absolute"]}
        yield {**good, "test_support": []}


@pytest.mark.support
@pytest.mark.parametrize("kind", ["frame", "requirement", "task"])
def test_check_of_a_form_decides_as_the_validator_of_the_core_does(kind):
    """The rule cannot import the validator of the core, so it has its own for the keywords these schemas
    use. Here both judge the same documents and must agree on each."""
    validator = Draft202012Validator(OWNER_SCHEMAS[kind])
    judged = 0
    for document in _variants(kind):
        by_the_core = not list(validator.iter_errors(document))
        by_the_rule = form_problem(OWNER_SCHEMAS[kind], document) is None
        assert by_the_core == by_the_rule, (document, form_problem(OWNER_SCHEMAS[kind], document))
        judged += 1
    assert judged > 50 and form_problem(OWNER_SCHEMAS[kind], yaml.safe_load(fixture(f"{kind}.yaml"))) is None


@pytest.mark.support
def test_check_of_a_form_reports_a_keyword_it_does_not_know_instead_of_passing():
    assert "does not know" in form_problem({"type": "string", "format": "date"}, "x")
    assert "does not know" in form_problem({"type": "number"}, 1.5)
    assert "does not know" in form_problem({"type": "object", "properties": {"a": {"oneOf": []}}}, {"a": 1})
