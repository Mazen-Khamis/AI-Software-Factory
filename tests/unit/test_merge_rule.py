"""Tests of the rule for a merge (src/factory/merge_rule.py) and of its copy, the gate script.

Every case is decided three times on the same inputs: by the module with the
attestation asked online, by the module with the stored bundle and trusted
root (as the core does before a merge), and by the copy that the job
`approval-gate` runs. All three must say the same.

The cases start from one project whose change is verified and approved. A
case that needs other records builds them with Git plumbing as commits that
move no branch, and names such a commit as the head of the records branch.
"""

import ast
import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

from factory import merge_rule
from factory.merge import SHIPPED
from factory.records_branch import RecordsBranch, RecordsInvalid
from helpers.change_project import BAD, DONE, OK, PULL, RUN_NO, VerifiedChange
from helpers.fake_github import FakeGitHub
from helpers.task_project import TASK

ROOT = Path(__file__).resolve().parents[2]
COPY = SHIPPED / ".factory" / "gate" / "approval_gate.py"


def load_copy():
    spec = importlib.util.spec_from_file_location("approval_gate_copy", COPY)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


gate = load_copy()


class ForCopy:
    """The fake of GitHub as the copy sees it: an error of GitHub is the error class of the copy."""

    def __init__(self, github):
        self._github = github

    def __getattr__(self, name):
        call = getattr(self._github, name)

        def wrapped(*args, **kwargs):
            try:
                return call(*args, **kwargs)
            except merge_rule.GitHubError as exc:
                raise gate.GitHubError(str(exc)) from None
        return wrapped


DECIDERS = ("module, online", "module, stored bundle", "copy, online")


def decide(change, how, *, head=None, records=None, trusted="refs/heads/main", pull=PULL):
    module, gh = (gate, ForCopy(change.github)) if how.startswith("copy") else (merge_rule, change.github)
    return module.check_merge(change.project.repo, change.project.repo, head or change.head, change.signers_file(), gh,
                              pull_request=pull, records_ref=records or change.approved_records, trusted_ref=trusted,
                              stored_attestation=how.endswith("stored bundle"))


def refused(change, word, **where):
    """All three refuse, and each names the reason. Returns the reasons of the module asked online."""
    decisions = {how: decide(change, how, **where) for how in DECIDERS}
    for how, decision in decisions.items():
        assert decision.passed is False and decision.reasons, (how, decision)
        assert any(word in reason for reason in decision.reasons), (how, decision.reasons)
    assert len({d.reasons for d in decisions.values()}) == 1, decisions       # the same reasons, word for word
    return decisions[DECIDERS[0]].reasons


@pytest.fixture(scope="module")
def approved_change(tmp_path_factory):
    change = VerifiedChange(tmp_path_factory.mktemp("approved"))
    change.approval = change.approve()
    change.approved_records = change.project.head()
    return change


@pytest.fixture
def change(approved_change):
    approved_change.new_github()
    head = approved_change.project.head()
    yield approved_change
    assert approved_change.project.head() == head, "a test of the rule moved the records branch"


def new_id(kind, number):
    return f"{kind}-20250202T000000Z-{number:06x}"


# ------------------------------------------------------------------ passes

@pytest.mark.req("FR-022", "FR-033")
def test_approved_change_with_passed_evidence_passes_and_names_approval_and_evidence(change):
    for how in DECIDERS:
        decision = decide(change, how)
        assert (decision.passed, decision.reasons) == (True, ()), (how, decision)
        assert (decision.approval, decision.evidence) == (change.approval, change.evidence)
    assert "attestation_verify" in change.github.calls and "attestation_verify offline" in change.github.calls


@pytest.mark.req("FR-033")
def test_the_stored_bundle_and_trusted_root_are_the_ones_of_the_evidence(change):
    assert decide(change, "module, stored bundle").passed
    folder = f"evidence/{change.evidence}"
    assert change.github.last_verify["bundle"] == change.stored(f"{folder}/bundle.jsonl")
    assert change.github.last_verify["trusted_root"] == change.stored(f"{folder}/trusted_root.jsonl")
    assert change.github.last_verify["content"] == change.stored(f"{folder}/result.json")
    assert change.github.last_verify["cert_identity"] == (
        "https://github.com/owner/trusscalc/.github/workflows/verify-trusted.yml@refs/heads/main")


# ------------------------------------------------- no approval, FR-022

@pytest.mark.req("FR-022")
def test_without_an_approval_of_the_change_nothing_passes(change):
    reasons = refused(change, "no approval of a change exists", records=change.verified_records)
    assert change.head in reasons[0]
    assert "attestation_verify" not in change.github.calls            # nothing is asked for a change nobody approved


@pytest.mark.req("FR-022", "FR-033")
def test_approval_for_another_commit_does_not_count_for_this_head(change):
    """E1, test 1.23 again: a new commit after the approval makes the gate fail."""
    newer = change.project.commit("main", {"src/trusscalc/forces.py": b"def forces():\n    return [1]\n"},
                                  parents=[change.head], move=False)
    refused(change, "no approval of a change exists", head=newer)
    refused(change, "not a commit identifier", head="main")


@pytest.mark.req("FR-022", "FR-023", "SR-006")
def test_approval_signed_with_the_recording_key_does_not_count(change):
    """E1, test 1.21 again: an approval signed with the recording key of the factory is refused."""
    for by in ("owner@role-human", "factory"):
        forged = change.forged_approval(new_id("APR", 1), change.verified_records, key=change.project.factory, by=by)
        refused(change, "must be signed with a key of role human", records=forged)


@pytest.mark.req("FR-023", "SR-005")
def test_approval_of_a_human_who_is_not_an_approver_or_of_an_unknown_key_does_not_count(change):
    guest = change.forged_approval(new_id("APR", 2), change.verified_records, key=change.project.guest, by="guest@role-human")
    refused(change, "is not an approver", records=guest)
    stranger = change.forged_approval(new_id("APR", 3), change.verified_records, key=change.project.stranger)
    refused(change, "no good signature of a permitted signer", records=stranger)
    unsigned = change.project.commit("factory-records", {"blockers/BLK-20250202T000000Z-00000a.yaml": b"x: 1\n"},
                                     parents=[change.approved_records], move=False)
    refused(change, "no good signature of a permitted signer", records=unsigned)


# --------------------------------------------------- the evidence, FR-033

@pytest.mark.req("FR-033")
@pytest.mark.parametrize("changes,word", [
    ({"result": "failed"}, "has the result 'failed', not 'passed'"),
    ({"result": "not executable"}, "has the result 'not executable', not 'passed'"),
    ({"test_state": "sha256:" + "0" * 64}, "approved before the start"),
    ({"implementation_commit": "1" * 40}, "not for the head"),
    ({"task": "TASK-0002"}, "the approval for TASK-0001"),
    ({"work_order": "WO-20250202T000000Z-0000ff"}, "is not on the records branch"),
], ids=["failed", "not executable", "another test state", "another commit", "another task", "no work order"])
def test_approved_evidence_that_failed_or_is_for_other_tests_or_another_commit_does_not_pass(change, changes, word):
    """A human approved it, and the records are correctly signed; the rule refuses all the same."""
    evidence = change.forged_evidence(new_id("EV", 1), **changes)
    approval = change.forged_approval(new_id("APR", 4), evidence, evidence=new_id("EV", 1))
    refused(change, word, records=approval)


@pytest.mark.req("FR-033")
def test_approval_that_names_evidence_which_does_not_exist_does_not_pass(change):
    approval = change.forged_approval(new_id("APR", 5), change.verified_records, evidence=new_id("EV", 9))
    refused(change, "is not on the records branch", records=approval)


@pytest.mark.req("FR-033", "FR-031")
def test_test_state_must_be_the_one_a_human_approved_not_the_one_a_work_order_claims(change):
    """With the recording key alone, a work order and evidence for other tests can be written; no human approved them."""
    other_state = "sha256:" + "a" * 64
    order = yaml.safe_load(change.stored(f"workorders/{change.order['id']}.yaml"))
    order.update(id=new_id("WO", 1), run=new_id("RUN", 1))
    order["starts_from"]["states"]["tests"] = other_state
    forged_order = change.project.commit("factory-records", {f"workorders/{order['id']}.yaml": yaml.safe_dump(order).encode()},
                                         key=change.project.factory, parents=[change.verified_records], move=False)
    evidence = change.forged_evidence(new_id("EV", 2), parent=forged_order, test_state=other_state,
                                      work_order=order["id"], agent_run=order["run"])
    approval = change.forged_approval(new_id("APR", 6), evidence, evidence=new_id("EV", 2))
    refused(change, "approved before the start", records=approval)


@pytest.mark.req("FR-033")
def test_record_without_the_expected_fields_is_a_refusal_not_a_crash(change):
    """The gate has no schemas; a record of the recording key in another form must still only refuse."""
    folder = f"evidence/{new_id('EV', 3)}"
    files = {f"{folder}/evidence.yaml": yaml.safe_dump({"schema": "factory/evidence/1", "id": new_id("EV", 3),
                                                        "by": "factory", "result": "passed"}).encode(),
             f"{folder}/result.json": b"{}\n", f"{folder}/bundle.jsonl": b"\n", f"{folder}/trusted_root.jsonl": b"\n"}
    evidence = change.project.commit("factory-records", files, key=change.project.factory,
                                     parents=[change.verified_records], move=False)
    approval = change.forged_approval(new_id("APR", 7), evidence, evidence=new_id("EV", 3))
    refused(change, "does not have the expected form", records=approval)


# ----------------------------------------- the attestation, GC-11 as a unit

@pytest.mark.req("FR-033", "FR-081")
def test_correctly_signed_evidence_whose_result_file_is_not_the_attested_one_does_not_pass(change):
    """GC-11: the evidence record is signed with the recording key and says passed; GitHub attested another file."""
    altered = (json.dumps(change.result(tests={"total": 99, "failed": 0, "errors": 0, "skipped": 0}), indent=2) + "\n").encode()
    evidence = change.forged_evidence(new_id("EV", 4), result_file=altered)
    approval = change.forged_approval(new_id("APR", 8), evidence, evidence=new_id("EV", 4))
    refused(change, "the attestation of the result file did not verify", records=approval)


@pytest.mark.req("FR-033", "FR-081")
@pytest.mark.parametrize("certificate,word", [
    ({"subjectAlternativeName": "https://github.com/owner/trusscalc/.github/workflows/approval-gate.yml@refs/heads/main"},
     "did not verify"),
    ({"sourceRepositoryIdentifier": "42"}, "sourceRepositoryIdentifier"),
    ({"runInvocationURI": f"https://github.com/owner/trusscalc/actions/runs/{RUN_NO + 1}/attempts/1"}, "runInvocationURI"),
    ({"runnerEnvironment": "self-hosted"}, "runnerEnvironment"),
], ids=["another workflow", "another repository", "another run", "self-hosted runner"])
def test_attestation_of_another_workflow_repository_or_run_does_not_pass(change, certificate, word):
    change.github.certificates[RUN_NO] = FakeGitHub.certificate(RUN_NO, 1, **certificate)
    refused(change, word)


@pytest.mark.req("FR-033", "FR-081")
def test_result_file_must_name_this_pull_request_repository_and_the_head_of_the_default_branch(change):
    refused(change, "the result file names pull_request", pull=PULL + 1)
    for field, value, word in [("repository_id", 42, "repository_id"), ("definition_commit", "2" * 40, "definition_commit"),
                               ("result", "failed", "the result file names result"), ("test_state", "sha256:" + "b" * 64, "test_state")]:
        change.new_github()
        altered = (json.dumps(change.result(**{field: value}), indent=2) + "\n").encode()
        change.github.results[RUN_NO] = altered                             # GitHub attested exactly this file
        evidence = change.forged_evidence(new_id("EV", 5), result_file=altered)
        approval = change.forged_approval(new_id("APR", 9), evidence, evidence=new_id("EV", 5))
        refused(change, word, records=approval)


@pytest.mark.req("FR-033")
def test_too_old_a_command_line_verifies_no_attestation(change):
    change.github.version = (2, 101, 9)
    refused(change, "is older than 2.102.0")
    assert not any(call.startswith("attestation_verify") for call in change.github.calls)


@pytest.mark.req("FR-033")
def test_github_that_cannot_be_asked_is_a_refusal(change):
    change.github.verify_error = "HTTP 503"
    refused(change, "did not verify")
    change.new_github()
    change.github.workflow_runs = lambda workflow: (_ for _ in ()).throw(merge_rule.GitHubError("HTTP 503"))
    refused(change, "GitHub could not be asked")


# ------------------------------------------- the rule on attempts, GC-13

@pytest.mark.req("FR-081", "FR-033")
@pytest.mark.parametrize("attempts", [((DONE, BAD), (DONE, OK)), ((DONE, OK), (DONE, "cancelled"), (DONE, OK)),
                                      ((DONE, OK), (DONE, BAD))],
                         ids=["failed, passed", "passed, cancelled, passed", "passed, failed"])
def test_failed_attempt_and_a_later_passed_one_do_not_pass_for_core_and_gate_alike(change, attempts):
    """GC-13 as a unit test: the evidence and the approval are there, the latest attempt may even have passed."""
    change.new_github(attempts)
    reasons = refused(change, "an attempt of the verification failed")
    assert f"run {RUN_NO} attempt" in " ".join(reasons)


@pytest.mark.req("FR-081", "FR-033")
def test_rerun_after_the_evidence_was_written_makes_the_stored_result_outdated(change):
    change.github.runs[0]["attempts"] = [(DONE, OK), (DONE, OK)]
    change.github.runs[0]["run_attempt"] = 2
    refused(change, "but the latest attempt of the verification is run")


@pytest.mark.req("FR-081", "FR-033")
def test_no_run_a_run_in_progress_and_a_second_failed_run_do_not_pass(change):
    change.github.runs.clear()
    refused(change, "no run of verify-trusted is named")
    change.new_github(((DONE, OK), ("in_progress", None)))
    refused(change, "still in progress")
    change.new_github()
    change.github.add_run(RUN_NO - 1, PULL, change.head, [(DONE, BAD)], created="2026-11-25T09:00:00Z")
    refused(change, f"run {RUN_NO - 1} attempt 1: failure")
    change.new_github()
    change.github.add_run(RUN_NO + 5, PULL + 1, change.head, [(DONE, BAD)])        # of another pull request: not looked at
    change.github.add_run(RUN_NO + 6, PULL, "3" * 40, [(DONE, BAD)])               # of another head: not looked at
    assert all(decide(change, how).passed for how in DECIDERS)


# ------------------------------------------------------------ rejection

@pytest.mark.req("FR-034", "FR-033")
def test_rejected_commit_does_not_pass_although_it_is_approved(change):
    rejection = {"schema": "factory/rejection/1", "id": new_id("REJ", 1), "created": "2026-11-25T11:00:00Z",
                 "by": "owner@role-human", "covers": [{"kind": "change", "ref": TASK, "commit": change.head}],
                 "reason": "Not the way the owner wants it solved."}
    path = f"rejections/changes/{change.head}/{rejection['id']}.yaml"
    rejected = change.project.commit("factory-records", {path: yaml.safe_dump(rejection).encode()}, key=change.project.human,
                                     parents=[change.approved_records], move=False)
    reasons = refused(change, "was rejected by owner@role-human", records=rejected)
    assert rejection["id"] in reasons[0] and "Not the way the owner wants it solved." in reasons[0]
    forged = change.project.commit("factory-records", {path: yaml.safe_dump(rejection).encode()}, key=change.project.factory,
                                   parents=[change.approved_records], move=False)
    refused(change, "must be signed with a key of role human", records=forged)


# ---------------------------------------------------- the default branch

@pytest.mark.req("FR-032", "FR-033")
def test_moved_default_branch_does_not_pass(change):
    moved = change.project.commit("main", {"README.md": b"project, changed\n"}, move=False)
    refused(change, "the default branch has moved since the verification", trusted=moved)


@pytest.mark.req("SR-024", "FR-023")
def test_signers_and_approvers_come_from_the_default_branch_only(change):
    """A key that is added to the list on another commit has no role; an approver who is taken off the frame has none."""
    without = change.project.commit("main", {".factory/frame.yaml": b"schema: factory/frame/1\napprovers: [other@role-human]\n"},
                                    move=False)
    refused(change, "is not an approver", trusted=without)
    refused(change, "the default branch cannot be read", trusted="refs/heads/no-such-branch")
    broken = change.project.tmp / "broken-signers"
    broken.write_text("*@role-human ssh-ed25519 AAAA\n", encoding="utf-8")
    decision = merge_rule.check_merge(change.project.repo, change.project.repo, change.head, broken, change.github,
                                      pull_request=PULL, records_ref=change.approved_records, trusted_ref="refs/heads/main")
    assert not decision.passed and "without a pattern" in decision.reasons[0]


# ------------------------------------ the records branch only grows (step 3)

@pytest.mark.req("DR-002", "SR-024")
@pytest.mark.parametrize("case", ["changed record", "deleted record", "merge commit", "two records", "not a record"])
def test_records_branch_that_does_not_only_grow_is_refused_by_the_rule_as_by_the_core(change, case):
    project, head = change.project, change.approved_records
    order_path = f"workorders/{change.order['id']}.yaml"
    blocker = yaml.safe_dump({"schema": "factory/blocker/1", "id": new_id("BLK", 1), "created": "2026-11-25T11:00:00Z",
                              "by": "factory", "reason": {"code": "rule_missing", "text": "x"},
                              "affects": {"task": TASK, "run": "none"}, "event": {"kind": "rule_missing", "ref": "x"}}).encode()
    blocker_path = f"blockers/{new_id('BLK', 1)}.yaml"
    key = project.factory
    if case == "changed record":
        forged = project.commit("factory-records", {order_path: change.stored(order_path) + b"# changed\n"}, key=key, parents=[head], move=False)
    elif case == "deleted record":
        forged = project.commit("factory-records", {order_path: None}, key=key, parents=[head], move=False)
    elif case == "merge commit":
        forged = project.commit("factory-records", {blocker_path: blocker}, key=key, parents=[head, change.verified_records], move=False)
    elif case == "two records":
        forged = project.commit("factory-records", {blocker_path: blocker, blocker_path.replace("00001", "00002"): blocker},
                                key=key, parents=[head], move=False)
    else:
        forged = project.commit("factory-records", {"notes.txt": b"x\n"}, key=key, parents=[head], move=False)
    refused(change, f"records commit {forged}", records=forged)

    project.git("update-ref", "refs/heads/forged-records", forged)
    try:
        with pytest.raises(RecordsInvalid) as core:
            RecordsBranch(project.repo, branch="forged-records", head_file=project.tmp / "forged-head").read_records()
        assert core.value.commit == forged
    finally:
        project.git("update-ref", "-d", "refs/heads/forged-records")


@pytest.mark.req("DR-002", "SR-024")
def test_rule_and_core_read_the_same_records_from_a_valid_branch(change):
    approvers = ("owner@role-human",)
    for module in (merge_rule, gate):
        entries = module.read_records(change.project.repo, change.approved_records, change.signers_file(), approvers)
        assert [(e.kind, e.id, e.path, e.commit, e.signer, e.data) for e in entries] == [
            (r.kind, r.id, r.path, r.commit, r.signer, r.data) for r in change.project.read()]
    assert {e.kind for e in entries} == {"approval", "workorder", "run", "evidence"}


# ------------------------------------------- one rule, one implementation

@pytest.mark.req("FR-033")
def test_gate_script_is_the_text_of_the_module_and_the_tool_notices_a_difference(tmp_path):
    check = subprocess.run([sys.executable, str(ROOT / "tools" / "make_gate_script.py"), "--check"], capture_output=True, text=True)
    assert check.returncode == 0, check.stdout + check.stderr
    source = (ROOT / "src" / "factory" / "merge_rule.py").read_text(encoding="utf-8")
    copy = COPY.read_text(encoding="utf-8")
    assert copy.endswith(source) and copy.startswith("# Shipped by the AI Software Factory.")
    assert all(line.startswith("#") for line in copy[:-len(source)].splitlines())      # nothing but a header was added
    assert b"\r" not in COPY.read_bytes()

    sys.path.insert(0, str(ROOT / "tools"))
    try:
        import make_gate_script
    finally:
        sys.path.remove(str(ROOT / "tools"))
    assert make_gate_script.generated() == copy
    assert make_gate_script.generated().replace("GH_MINIMUM = (2, 102, 0)", "GH_MINIMUM = (2, 0, 0)") != copy


@pytest.mark.req("FR-033")
def test_rule_uses_the_standard_library_and_pyyaml_only_and_nothing_of_the_factory():
    """The copy runs in a job that has installed nothing but PyYAML."""
    imported = set()
    for node in ast.walk(ast.parse((ROOT / "src" / "factory" / "merge_rule.py").read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            imported |= {alias.name.split(".")[0] for alias in node.names}
        elif isinstance(node, ast.ImportFrom):
            assert node.level == 0, "a relative import reaches into the factory"
            imported.add((node.module or "").split(".")[0])
    assert "factory" not in imported and "jsonschema" not in imported
    assert imported - {"yaml", "__future__"} <= set(sys.stdlib_module_names)
    assert "yaml" in imported


@pytest.mark.support
def test_core_calls_the_rule_and_does_not_repeat_it():
    """verification.py takes the rule on attempts, the identity of the signer and the certificate check from the module."""
    from factory import verification
    assert verification.attempts_of is merge_rule.attempts_of
    assert verification.certificate_problem is merge_rule.certificate_problem
    assert verification.run_name is merge_rule.run_name and verification.GitHubError is merge_rule.GitHubError
    text = (ROOT / "src" / "factory" / "verification.py").read_text(encoding="utf-8")
    assert "runInvocationURI" not in text and "display_title" not in text


# --------------------------------------------------------- the job itself

@pytest.mark.req("FR-033", "FR-022")
def test_job_exits_with_zero_only_for_an_approved_head(change, monkeypatch, capsys):
    """`main` of the copy, with the environment of the job. The checkouts are the project repository at two branches."""
    project = change.project
    trusted = project.tmp / "trusted-checkout"
    records = project.tmp / "records-checkout"
    if not trusted.exists():
        subprocess.run(["git", "clone", "--quiet", "--branch", "main", str(project.repo), str(trusted)], check=True)
        subprocess.run(["git", "clone", "--quiet", "--branch", "factory-records", str(project.repo), str(records)], check=True)
    github = change.github

    class JobGh(gate.GhCommand):
        def gh_version(self):
            return github.version
        workflow_runs = staticmethod(ForCopy(github).workflow_runs)
        run_attempt = staticmethod(ForCopy(github).run_attempt)
        attestation_verify = staticmethod(ForCopy(github).attestation_verify)

    monkeypatch.setattr(gate, "GhCommand", JobGh)
    for name, value in {"HEAD_SHA": change.head, "PULL_REQUEST": str(PULL), "DEFAULT_BRANCH": "main",
                        "GITHUB_REPOSITORY": "owner/trusscalc", "GITHUB_REPOSITORY_ID": "1100000001"}.items():
        monkeypatch.setenv(name, value)
    arguments = ["--records", str(records), "--trusted", str(trusted)]
    assert gate.main(arguments) == 0
    assert f"passed for pull request {PULL}, head {change.head}" in capsys.readouterr().out

    monkeypatch.setenv("HEAD_SHA", "4" * 40)
    assert gate.main(arguments) == 1
    assert "no approval of a change exists" in capsys.readouterr().out
    monkeypatch.delenv("PULL_REQUEST")
    assert gate.main(arguments) == 1
    assert "does not say what to check" in capsys.readouterr().out


@pytest.mark.req("FR-033", "FR-022")
def test_gate_script_run_as_the_workflow_runs_it_with_relative_paths_reaches_the_approval(change):
    """The first run on GitHub (26 Nov 2026) refused every pull request at the first commit of the records branch.

    The workflow calls the script with `--records records --trusted trusted`,
    relative to the workspace. Git ran with `-C records`, so the relative path
    of the list of signers pointed nowhere and no signer had a principal. Here
    the script runs as a process of its own, from a folder that holds both
    checkouts. No `gh` exists at the path given, so the run ends where GitHub
    is asked, which is after the records were checked and the approval found.
    """
    project = change.project
    workspace = project.tmp / "workspace"
    if not workspace.exists():
        workspace.mkdir()
        subprocess.run(["git", "clone", "--quiet", "--branch", "main", str(project.repo), str(workspace / "trusted")], check=True)
        subprocess.run(["git", "clone", "--quiet", "--branch", "factory-records", str(project.repo), str(workspace / "records")], check=True)
    assert (workspace / "trusted" / ".factory" / "allowed_signers").is_file()

    def job(head):
        env = {**os.environ, "HEAD_SHA": head, "PULL_REQUEST": str(PULL), "DEFAULT_BRANCH": "main",
               "GITHUB_REPOSITORY": "owner/trusscalc", "GITHUB_REPOSITORY_ID": "1100000001"}
        return subprocess.run([sys.executable, str(COPY), "--records", "records", "--trusted", "trusted", "--gh", "bin/no-such-gh"],
                              cwd=workspace, env=env, capture_output=True, text=True)

    approved = job(change.head)
    assert "no good signature" not in approved.stdout, approved.stdout
    assert approved.returncode == 1 and "GitHub could not be asked" in approved.stdout, approved.stdout + approved.stderr
    assert "no approval of a change exists" not in approved.stdout
    other = job("4" * 40)                                              # the records are read, and no approval is found
    assert other.returncode == 1 and f"no approval of a change exists for the commit {'4' * 40}" in other.stdout, other.stdout


@pytest.mark.req("SR-024")
def test_rule_finds_the_signers_whatever_the_working_directory_and_the_form_of_the_paths(change, monkeypatch):
    """`check_merge` and `read_records` called with relative paths, as a caller of the module may do."""
    project = change.project
    signers = change.signers_file()
    monkeypatch.chdir(project.tmp)
    relative = (Path(project.repo.name), Path(signers.name))
    decision = merge_rule.check_merge(relative[0], relative[0], change.head, relative[1], change.github, pull_request=PULL,
                                      records_ref=change.approved_records, trusted_ref="refs/heads/main")
    assert (decision.passed, decision.reasons) == (True, ())
    entries = merge_rule.read_records(str(relative[0]), change.approved_records, str(relative[1]), ("owner@role-human",))
    assert [e.id for e in entries] == [r.id for r in project.read()]
