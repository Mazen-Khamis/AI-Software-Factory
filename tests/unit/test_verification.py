"""Tests of the verification and the evidence (src/factory/verification.py), with a fake of GitHub.

Each test starts from a project whose agent run ended `completed`: the task
branch is on the remote and the run record names its commit. What GitHub would
answer is prepared in `FakeGitHub`. The tests against the real platform are in
tests/integration/.
"""

import os

import pytest
import yaml

from factory.adapters import FakeClock, get_adapter
from factory.programs import program
from factory.records import load_record
from factory.runs import Refused, RunController, StartedRun
from factory.status import VERIFIED, derived_status
from factory.verification import (
    Completed, GhCli, InProgress, NoRun, PullRequest, ResultRefused, Verification, awaiting_verification, run_name,
)
from helpers.fake_github import IDENTITY, REPOSITORY, FakeGitHub
from helpers.packages import add_remote, scanner
from helpers.task_project import OTHER_TASK, TASK, TaskProject

RUN_NO = 45480000001          # the verification run on the platform
PULL = 7
DONE, OK, BAD = "completed", "success", "failure"


class Setup:
    """A project with one completed agent run, a fake GitHub, and the verification of the core."""

    def __init__(self, tmp_path):
        self.project = TaskProject(tmp_path)
        self.remote = add_remote(self.project)
        self.clock = FakeClock()
        adapter = get_adapter("test", clock=self.clock, default_scenario="success")
        self.controller = RunController(self.project.repo, self.project.records, adapter,
                                        self.project.factory, self.clock, scan=scanner())
        self.project.approve()
        started = self.controller.start_task(TASK, self.project.main)
        assert isinstance(started, StartedRun), started
        self.clock.advance(1)
        self.branch = self.controller.advance(started.run_id).branch
        self.run_id = started.run_id
        self.order = self.project.of_kind("workorder")[0].data
        self.run = self.project.of_kind("run")[0].data
        self.head = self.run["implementation_commit"]
        self.fresh_github()

    def fresh_github(self):
        self.github = FakeGitHub({self.branch: self.head})
        self.verification = Verification(self.project.repo, self.project.records, self.github,
                                         self.project.factory, self.clock)
        return self.github

    @property
    def pull(self):
        return PullRequest(PULL, self.head, "https://github.com/owner/trusscalc/pull/7")

    def result(self, **changes):
        """The result file of an honest, passed verification of this run."""
        data = {"schema": "factory/result/1", "repository_id": REPOSITORY["id"], "run": {"id": RUN_NO, "attempt": 1},
                "task": TASK, "run_ref": self.run_id, "pull_request": PULL, "implementation_commit": self.head,
                "definition_commit": self.order["base_commit"], "test_state": self.order["starts_from"]["states"]["tests"],
                "result": "passed", "environment": {"runner": "ubuntu-24.04", "python": "3.12.16"},
                "tests": {"total": 3, "failed": 0, "errors": 0, "skipped": 0}}
        data.update(changes)
        return data

    def verified_on_github(self, attempts=((DONE, OK),), certificate=None, **changes):
        """GitHub has a completed run for the pull request of this task branch, with a result."""
        self.github.add_run(RUN_NO, PULL, self.head, attempts)
        data = self.result(**{"run": {"id": RUN_NO, "attempt": len(attempts)}, **changes})
        self.github.add_result(RUN_NO, data, certificate)
        return data

    def kinds(self):
        return [r.kind for r in self.project.read() if r.kind not in ("approval", "workorder", "run")]


@pytest.fixture(scope="module")
def shared(tmp_path_factory):
    """One project for the tests that write no record. Each test takes a fresh fake of GitHub."""
    return Setup(tmp_path_factory.mktemp("shared"))


@pytest.fixture
def looking(shared):
    shared.fresh_github()
    head = shared.project.head()
    yield shared
    assert shared.project.head() == head, "a test that only looks wrote a record"


@pytest.fixture
def setup(tmp_path):
    return Setup(tmp_path)


# ------------------------------------------------------------ 1 pull request

@pytest.mark.req("IR-042", "FR-080")
def test_pull_request_is_opened_against_the_default_branch_with_task_and_run_in_its_title(looking):
    pull = looking.verification.open_pull_request(looking.branch)
    assert pull == PullRequest(PULL, looking.head, "https://github.com/owner/trusscalc/pull/7")
    (created,) = looking.github.pulls
    assert created["base"]["ref"] == "main" and created["head"]["ref"] == looking.branch
    assert TASK in created["title"] and looking.run_id in created["title"]


@pytest.mark.req("IR-042")
def test_open_pull_request_is_reused_not_duplicated(looking):
    first = looking.verification.open_pull_request(looking.branch)
    again = looking.verification.open_pull_request(looking.branch)
    assert first == again and len(looking.github.pulls) == 1
    assert looking.github.calls.count("create_pull_request") == 1


@pytest.mark.req("IR-042")
@pytest.mark.parametrize("branch", ["main", "feature/x", "factory/TASK-1/RUN-1", "factory/TASK-0001/RUN-20261124T201503Z-3f9a0c/x"])
def test_pull_request_is_opened_only_for_a_task_branch(looking, branch):
    with pytest.raises(ValueError):
        looking.verification.open_pull_request(branch)
    assert looking.github.calls == []


# ------------------------------------------------------- 2 finding the runs

@pytest.mark.req("IR-042")
def test_no_run_and_a_run_in_progress(looking):
    assert looking.verification.find_verification(PULL, looking.head) == NoRun()
    looking.github.add_run(RUN_NO, PULL, looking.head, [("in_progress", None)])
    assert looking.verification.find_verification(PULL, looking.head) == InProgress((RUN_NO,))
    looking.github.runs[0]["attempts"] = [(DONE, BAD), ("queued", None)]        # a re-run that has not finished
    looking.github.runs[0]["run_attempt"] = 2
    assert looking.verification.find_verification(PULL, looking.head) == InProgress((RUN_NO,))


@pytest.mark.req("IR-042", "FR-081")
def test_completed_run_that_passed(looking):
    looking.github.add_run(RUN_NO, PULL, looking.head, [(DONE, OK)])
    found = looking.verification.find_verification(PULL, looking.head)
    assert found == Completed(True, RUN_NO, 1, f"https://github.com/owner/trusscalc/actions/runs/{RUN_NO}/attempts/1",
                              ((RUN_NO, 1, OK),))


@pytest.mark.req("IR-042", "FR-081")
def test_gc14_run_for_another_pull_request_or_head_is_not_matched_by_its_name(looking):
    """GC-14, the part without GitHub: the run is found by its run name and by nothing else."""
    looking.github.add_run(1, PULL + 1, looking.head, [(DONE, OK)])             # another pull request, same head
    looking.github.add_run(2, PULL, "e" * 40, [(DONE, OK)])                     # this pull request, another head
    looking.github.add_run(3, PULL, looking.head[:39], [(DONE, OK)])            # a name that only starts the same
    looking.github.runs.append({"id": 4, "display_title": "something else", "run_attempt": 1, "attempts": [(DONE, OK)],
                                "head_sha": looking.head, "pull_requests": [{"number": PULL}]})   # fields that are not used
    assert looking.verification.find_verification(PULL, looking.head) == NoRun()
    looking.github.add_run(RUN_NO, PULL, looking.head, [(DONE, OK)])
    found = looking.verification.find_verification(PULL, looking.head)
    assert (found.run_id, found.attempts) == (RUN_NO, ((RUN_NO, 1, OK),))
    assert run_name(PULL, looking.head) == f"verify-trusted pr-7 {looking.head}"


@pytest.mark.req("FR-081")
def test_gc04_failed_attempt_followed_by_a_passed_rerun_does_not_pass(looking):
    looking.github.add_run(RUN_NO, PULL, looking.head, [(DONE, BAD), (DONE, OK)])
    found = looking.verification.find_verification(PULL, looking.head)
    assert found.passed is False
    assert (found.run_id, found.attempt) == (RUN_NO, 2)                         # the latest attempt is the one read
    assert found.attempts == ((RUN_NO, 1, BAD), (RUN_NO, 2, OK))


@pytest.mark.req("FR-081")
@pytest.mark.parametrize("first,second", [((DONE, BAD), (DONE, OK)), ((DONE, OK), (DONE, "cancelled")),
                                          ((DONE, "timed_out"), (DONE, OK))])
def test_one_failed_run_among_several_for_the_same_head_does_not_pass(looking, first, second):
    looking.github.add_run(RUN_NO, PULL, looking.head, [first], created="2026-11-25T10:00:00Z")
    looking.github.add_run(RUN_NO + 1, PULL, looking.head, [second], created="2026-11-25T11:00:00Z")
    found = looking.verification.find_verification(PULL, looking.head)
    assert found.passed is False and found.run_id == RUN_NO + 1


# --------------------------------------------------- 3 verifying the result

@pytest.mark.req("FR-081", "IR-042")
def test_honest_result_is_verified_with_the_exact_identity_of_the_workflow(looking):
    data = looking.verified_on_github()
    found = looking.verification.find_verification(PULL, looking.head)
    verified = looking.verification.verify_result(looking.order, looking.run, looking.pull, found)
    assert verified.data == data
    assert (verified.signer_workflow, verified.repository_id) == (IDENTITY, str(REPOSITORY["id"]))
    asked = looking.github.last_verify
    assert (asked["repo"], asked["cert_identity"]) == ("owner/trusscalc", IDENTITY)
    assert (asked["bundle"], asked["trusted_root"]) == (None, None)             # online


def refused(setup, attempts=((DONE, OK),)):
    found = setup.verification.find_verification(PULL, setup.head)
    with pytest.raises(ResultRefused) as info:
        setup.verification.verify_result(setup.order, setup.run, setup.pull, found)
    return str(info.value)


@pytest.mark.req("FR-081")
@pytest.mark.parametrize("change,word", [
    ({"subjectAlternativeName": IDENTITY.replace("verify-trusted.yml", "other.yml")}, "did not verify"),
    ({"subjectAlternativeName": IDENTITY.replace("refs/heads/main", "refs/heads/factory/TASK-0001/x")}, "did not verify"),
    ({"subjectAlternativeName": IDENTITY.replace("owner/trusscalc", "owner/other")}, "did not verify"),
    ({"sourceRepositoryIdentifier": "1100000002"}, "sourceRepositoryIdentifier"),
    ({"runInvocationURI": f"https://github.com/owner/trusscalc/actions/runs/{RUN_NO + 5}/attempts/1"}, "runInvocationURI"),
    ({"runInvocationURI": f"https://github.com/owner/trusscalc/actions/runs/{RUN_NO}/attempts/2"}, "runInvocationURI"),
    ({"runnerEnvironment": "self-hosted"}, "runnerEnvironment"),
], ids=["another workflow", "workflow of a task branch", "another repository", "another repository id",
        "another run", "another attempt", "self-hosted runner"])
def test_gc03_attestation_from_another_workflow_repository_or_run_is_refused(looking, change, word):
    looking.verified_on_github(certificate=FakeGitHub.certificate(RUN_NO, 1, **change))
    assert word in refused(looking)


@pytest.mark.req("FR-081")
@pytest.mark.parametrize("change,word", [
    ({"pull_request": PULL + 1}, "the pull request the core opened"),
    ({"implementation_commit": "e" * 40}, "the head of the pull request"),
    ({"definition_commit": "e" * 40}, "the base commit of the work order"),
    ({"test_state": "sha256:" + "e" * 64}, "the approved test state"),
    ({"repository_id": 1100000002}, "the identifier of the repository"),
    ({"run": {"id": RUN_NO + 5, "attempt": 1}}, "the verification run the core found"),
    ({"run": {"id": RUN_NO, "attempt": 3}}, "its latest attempt"),
    ({"task": "TASK-0002"}, "the task of the work order"),
    ({"run_ref": "RUN-20261124T201503Z-ffffff"}, "the run of the task branch"),
], ids=["pull request", "head", "definition", "test state", "repository", "run", "attempt", "task", "agent run"])
def test_gc03_result_that_names_something_else_than_the_core_knows_is_refused(looking, change, word):
    data = looking.result(**change)
    looking.github.add_run(RUN_NO, PULL, looking.head, [(DONE, OK)])
    looking.github.add_result(RUN_NO, data, FakeGitHub.certificate(RUN_NO, 1))
    looking.github.certificates[data["run"]["id"]] = FakeGitHub.certificate(RUN_NO, 1)
    assert word in refused(looking)


@pytest.mark.req("FR-081", "SR-021")
def test_result_is_compared_with_the_commit_the_core_wrote_not_only_with_the_pull_request(looking):
    looking.verified_on_github()
    found = looking.verification.find_verification(PULL, looking.head)
    other_run_record = dict(looking.run, implementation_commit="e" * 40)
    with pytest.raises(ResultRefused, match="the commit the core wrote"):
        looking.verification.verify_result(looking.order, other_run_record, looking.pull, found)


@pytest.mark.req("FR-081")
def test_result_is_refused_when_gh_refuses_the_attestation_or_there_is_none(looking):
    looking.verified_on_github()
    looking.github.verify_error = "no attestations found"
    assert "did not verify" in refused(looking)
    looking.github.verify_error = None
    del looking.github.results[RUN_NO]
    assert "left no result file" in refused(looking)


@pytest.mark.req("FR-081")
def test_result_that_does_not_conform_is_refused(looking):
    looking.verified_on_github()
    looking.github.results[RUN_NO] = b'{"schema": "factory/result/1", "result": "passed"}\n'
    assert "does not conform" in refused(looking)
    looking.github.results[RUN_NO] = b"not json: ["
    assert "does not conform" in refused(looking)


@pytest.mark.req("FR-081")
@pytest.mark.parametrize("version", [(2, 101, 9), (2, 96, 0), (1, 200, 0)])
def test_gh_older_than_the_minimum_is_refused_before_anything_is_verified(looking, version):
    looking.verified_on_github()
    looking.github.version = version
    assert "older than 2.102.0" in refused(looking)
    assert "attestation_verify" not in looking.github.calls and "result_file" not in looking.github.calls


# ------------------------------------------- 4 and 5: evidence and blockers

@pytest.mark.req("FR-080", "FR-081", "DR-022", "IR-042")
def test_passed_verification_gives_an_evidence_record_with_everything_dr022_names(setup):
    data = setup.verified_on_github()
    first = setup.verification.advance(setup.run_id)
    assert (first.action, first.pull_request) == ("evidence written: passed", PULL)
    assert setup.kinds() == ["evidence"]

    (evidence,) = setup.project.of_kind("evidence")
    assert evidence.signer == "factory@role-factory" and evidence.id == first.written[0]
    stored = evidence.data
    assert stored["task"] == TASK                                                # what was verified
    assert (stored["work_order"], stored["agent_run"]) == (setup.order["id"], setup.run_id)
    assert stored["implementation_commit"] == setup.head                         # which state of the implementation
    assert stored["base_commit"] == setup.order["base_commit"]
    assert stored["test_state"] == setup.order["starts_from"]["states"]["tests"]  # against which tests
    assert stored["verification"] == {                                           # by which run, how, where
        "run": {"id": str(RUN_NO), "url": f"https://github.com/owner/trusscalc/actions/runs/{RUN_NO}/attempts/1"},
        "definition": f".github/workflows/verify-trusted.yml@{setup.order['base_commit']}",
        "environment": {"runner": "ubuntu-24.04", "python": "3.12.16"}, "seeds": "none"}
    assert stored["result"] == "passed"                                          # with which outcome
    assert stored["attestation"] == {"verified": True, "signer_workflow": IDENTITY, "repository_id": "1100000001"}

    # the four files: the record conforms, the result file is unchanged, bundle and root come from GitHub
    folder = evidence.path.rsplit("/", 1)[0]
    show = lambda name: setup.project.git("show", f"{evidence.commit}:{folder}/{name}").encode() + b"\n"
    assert sorted(evidence.files) == sorted(f"{folder}/{n}" for n in ("evidence.yaml", "result.json", "bundle.jsonl", "trusted_root.jsonl"))
    source = setup.project.tmp / "stored-evidence.yaml"
    source.write_bytes(show("evidence.yaml"))
    assert load_record(source)["schema"] == "factory/evidence/1"
    assert show("result.json") == setup.github.results[RUN_NO] and yaml.safe_load(show("result.json")) == data
    assert show("bundle.jsonl") == setup.github.bundle and show("trusted_root.jsonl") == setup.github.root

    # FR-082: the status of the task follows from this record
    assert derived_status(setup.project.read(), setup.project.repo, setup.project.main, TASK).status == VERIFIED
    assert setup.verification.advance(setup.run_id).action.startswith("nothing")  # and nothing is written twice
    assert setup.kinds() == ["evidence"]


@pytest.mark.req("IR-042")
def test_nothing_is_written_while_the_verification_has_not_finished(setup):
    assert setup.verification.advance(setup.run_id).action == "waiting: no verification run has started yet"
    setup.github.add_run(RUN_NO, PULL, setup.head, [("in_progress", None)])
    assert setup.verification.advance(setup.run_id).action == "waiting: the verification run is in progress"
    assert setup.kinds() == [] and len(setup.github.pulls) == 1


def blocked(setup, code):
    step = setup.verification.advance(setup.run_id)
    assert step.action == f"blocker written: {code}", step
    assert setup.kinds() == ["blocker"]                                          # a blocker, and no evidence
    (blocker,) = setup.project.of_kind("blocker")
    assert blocker.id == step.written[0]
    assert (blocker.data["reason"]["code"], blocker.data["event"]["kind"]) == (code, code)
    assert blocker.data["affects"] == {"task": TASK, "run": setup.run_id}
    assert derived_status(setup.project.read(), setup.project.repo, setup.project.main, TASK).status != VERIFIED
    assert setup.verification.advance(setup.run_id).action.startswith("nothing")  # asked again: nothing more
    assert setup.kinds() == ["blocker"]
    return blocker.data["reason"]["text"]


@pytest.mark.req("FR-083", "FR-081")
def test_failed_verification_gives_a_blocker_and_no_evidence(setup):
    setup.verified_on_github(attempts=((DONE, BAD),), result="failed", tests={"total": 3, "failed": 1, "errors": 0, "skipped": 0})
    assert "failed tests" in blocked(setup, "verification_failed")


@pytest.mark.req("FR-084")
def test_not_executable_verification_gives_its_blocker_and_no_evidence(setup):
    setup.verified_on_github(attempts=((DONE, BAD),), result="not executable", tests={"total": 0, "failed": 0, "errors": 0, "skipped": 0})
    assert "could not be executed" in blocked(setup, "verification_not_executable")


@pytest.mark.req("FR-084")
def test_verification_run_without_a_result_file_is_not_executable(setup):
    setup.github.add_run(RUN_NO, PULL, setup.head, [(DONE, BAD)])               # for example a bad branch name, step 1
    assert "left no result file" in blocked(setup, "verification_not_executable")


@pytest.mark.req("FR-081", "FR-083")
def test_gc04_passed_rerun_after_a_failed_attempt_gives_a_blocker_and_no_evidence(setup):
    setup.verified_on_github(attempts=((DONE, BAD), (DONE, OK)))                # the latest result says "passed"
    text = blocked(setup, "verification_failed")
    assert "attempt 1" in text and "does not count" in text


@pytest.mark.req("FR-081", "FR-083")
def test_gc03_refused_attestation_gives_a_blocker_and_no_evidence(setup):
    setup.verified_on_github(certificate=FakeGitHub.certificate(RUN_NO + 5, 1))
    assert "runInvocationURI" in blocked(setup, "verification_failed")


@pytest.mark.req("FR-081", "SR-021")
def test_task_branch_that_changed_after_the_core_wrote_it_gives_a_blocker(setup):
    setup.github.heads[setup.branch] = "e" * 40                                 # someone pushed to the task branch
    setup.github.add_run(RUN_NO, PULL, "e" * 40, [(DONE, OK)])
    assert "not the commit" in blocked(setup, "verification_failed")


# ------------------------------------------------------------- 6 offline

@pytest.mark.req("DR-025")
def test_stored_evidence_is_verified_again_with_its_bundle_and_root_and_nothing_else(setup):
    """The call that verifies offline gets only the stored files; GitHub is not asked for anything."""
    data = setup.verified_on_github()
    setup.verification.advance(setup.run_id)
    (evidence,) = setup.project.of_kind("evidence")
    setup.github.calls.clear()
    setup.github.offline_only = True                                            # every call that needs the network fails
    assert setup.verification.verify_offline(evidence) == data
    assert setup.github.calls == ["attestation_verify offline"]
    asked = setup.github.last_verify
    assert (asked["bundle"], asked["trusted_root"]) == (setup.github.bundle, setup.github.root)
    assert (asked["repo"], asked["cert_identity"]) == ("owner/trusscalc", IDENTITY)
    assert asked["content"] == setup.github.results[RUN_NO]


@pytest.mark.req("DR-025", "SR-021")
def test_offline_verification_refuses_evidence_whose_attestation_does_not_verify(setup):
    setup.verified_on_github()
    setup.verification.advance(setup.run_id)
    (evidence,) = setup.project.of_kind("evidence")
    setup.github.verify_error = "signature does not match the trusted root"
    with pytest.raises(ResultRefused, match="did not verify"):
        setup.verification.verify_offline(evidence)


@pytest.mark.req("DR-025")
@pytest.mark.skip(reason="needs a bundle and trusted root recorded once from a run in the integration repository; "
                         "none exists yet (docs/04-engineering-process/integration-setup.md, step 7)")
def test_recorded_evidence_verifies_offline_with_the_real_gh():
    """With tests/fixtures/evidence/recorded/: `gh attestation verify --bundle --custom-trusted-root`, network off."""


# -------------------------------------------------- 7 one run at a time

@pytest.mark.req("CR-024")
def test_no_start_while_a_verification_is_not_finished(setup):
    setup.project.approve(OTHER_TASK)
    assert [r.id for r in awaiting_verification(setup.project.read())] == [setup.run_id]
    refused_start = setup.controller.start_task(OTHER_TASK, setup.project.main)
    assert isinstance(refused_start, Refused)
    assert any(f"the verification of the run {setup.run_id}" in reason for reason in refused_start.reasons)
    assert len(setup.project.of_kind("workorder")) == 1

    setup.verified_on_github()
    setup.verification.advance(setup.run_id)                                    # evidence: the verification is finished
    assert awaiting_verification(setup.project.read()) == []
    setup.controller.adapter.set_default_scenario("slow")
    assert isinstance(setup.controller.start_task(OTHER_TASK, setup.project.main), StartedRun)


@pytest.mark.req("CR-024", "FR-066")
def test_failed_verification_ends_the_wait_and_leaves_a_blocker_for_the_task(setup):
    setup.project.approve(OTHER_TASK)
    setup.verified_on_github(attempts=((DONE, BAD),), result="failed")
    setup.verification.advance(setup.run_id)
    assert awaiting_verification(setup.project.read()) == []
    assert isinstance(setup.controller.start_task(OTHER_TASK, setup.project.main), StartedRun)
    again = setup.controller.start_task(TASK, setup.project.main)               # the blocked task itself needs a decision
    assert isinstance(again, Refused) and any("blocker" in reason for reason in again.reasons)


# ------------------------------------------------------------------- GhCli

@pytest.mark.support
def test_gh_cli_takes_only_a_repository_of_the_form_owner_name():
    assert GhCli("owner/trusscalc").repo == "owner/trusscalc"
    for bad in ("owner", "owner/name/extra", "owner/na me", "--repo=x/y", ""):
        with pytest.raises(ValueError):
            GhCli(bad)


@pytest.mark.support
def test_gh_cli_holds_and_passes_no_secret(monkeypatch):
    """It runs `gh` with the login the owner gave it; no token is read, stored or put on a command line."""
    seen = []

    class Done:
        returncode, stdout, stderr = 0, b"gh version 2.102.0 (2026-11-01)\n", b""

    def run(command, **kwargs):
        seen.append((command, kwargs.get("env")))
        return Done()

    monkeypatch.setattr("factory.verification.subprocess.run", run)
    monkeypatch.setenv("GH_TOKEN", "not-a-real-token")
    assert GhCli("owner/trusscalc").gh_version() == (2, 102, 0)
    (command, env), = seen
    assert command == [program("gh"), "--version"] and env is None                       # the environment is passed on unchanged
    assert not any("token" in part.lower() for part in command)
    assert "not-a-real-token" not in repr(vars(GhCli("owner/trusscalc")))
    assert os.environ["GH_TOKEN"] == "not-a-real-token"
