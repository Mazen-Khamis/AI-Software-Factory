"""Integration tests against the real platform (github-and-ci.md, section 12: GC-02, GC-03, GC-04, GC-14).

They are deselected by default (marker `integration`) and run only when asked for:

    FACTORY_INTEGRATION_REPO=<path of a local clone of factory-stage-a-integration>
    FACTORY_RECORDING_KEY=<path of the recording key>          (only to construct the core; nothing is signed)
    python -m pytest -m integration tests/integration

They need `gh` (2.102.0 or later) logged in as the owner, and at least one
agent run that ended `completed` in that repository; how to produce one is in
docs/04-engineering-process/integration-setup.md. The tests only look: they
open the pull request of the task branch if it is not open yet, and write no
record. Nothing here is run by CI.
"""

import os
import subprocess
import time
from pathlib import Path

import pytest

from factory.records_branch import RecordsBranch
from factory.verification import Completed, GhCli, GitHubError, NoRun, ResultRefused, Verification, run_name

pytestmark = pytest.mark.integration

REPO = os.environ.get("FACTORY_INTEGRATION_REPO")
WAIT_MINUTES = 20


class Live:
    def __init__(self, tmp):
        self.repo = Path(REPO)
        url = subprocess.run(["git", "-C", str(self.repo), "remote", "get-url", "origin"],
                             capture_output=True, text=True, check=True).stdout.strip()
        self.name = url.removesuffix(".git").split("github.com")[-1].lstrip(":/")
        self.github = GhCli(self.name)
        records = RecordsBranch(self.repo, head_file=tmp / "records-head")
        self.verification = Verification(self.repo, records, self.github, os.environ.get("FACTORY_RECORDING_KEY", "unused"))
        completed = [r for r in records.read_records() if r.kind == "run" and r.data["outcome"] == "completed"]
        if not completed:
            pytest.skip("the integration repository has no agent run that ended completed; see integration-setup.md")
        wanted = os.environ.get("FACTORY_INTEGRATION_RUN")
        self.run = next((r for r in completed if r.id == wanted), completed[-1]).data
        self.order = next(r for r in records.read_records() if r.kind == "workorder" and r.data["run"] == self.run["id"]).data
        self.branch = f"factory/{self.order['task']}/{self.run['id']}"
        self.pull = self.verification.open_pull_request(self.branch)

    def completed(self):
        """Wait until every attempt of the verification run of the pull request has completed."""
        deadline = time.monotonic() + WAIT_MINUTES * 60
        while True:
            found = self.verification.find_verification(self.pull.number, self.pull.head)
            if isinstance(found, Completed):
                return found
            if time.monotonic() > deadline:
                pytest.fail(f"verify-trusted did not complete within {WAIT_MINUTES} minutes: {found}")
            time.sleep(20)


@pytest.fixture(scope="module")
def live(tmp_path_factory):
    if not REPO:
        pytest.skip("FACTORY_INTEGRATION_REPO is not set")
    return Live(tmp_path_factory.mktemp("live"))


@pytest.mark.req("IR-042", "FR-080")
def test_gc02_pull_request_is_verified_and_its_result_retrieved_and_verified(live):
    assert live.pull.head == live.run["implementation_commit"]
    found = live.completed()
    verified = live.verification.verify_result(live.order, live.run, live.pull, found)
    assert verified.data["result"] in ("passed", "failed", "not executable")
    assert verified.data["implementation_commit"] == live.pull.head
    assert verified.data["definition_commit"] == live.order["base_commit"]
    assert verified.data["test_state"] == live.order["starts_from"]["states"]["tests"]


@pytest.mark.req("IR-042", "FR-081")
def test_gc14_run_is_found_by_its_name_and_the_attested_result_names_pull_request_and_head(live):
    found = live.completed()
    runs = [r for r in live.github.workflow_runs("verify-trusted.yml") if r["id"] == found.run_id]
    assert runs and runs[0]["display_title"] == run_name(live.pull.number, live.pull.head)
    assert runs[0]["event"] == "pull_request_target"
    assert runs[0]["head_sha"] != live.pull.head              # for this event it is the default branch
    verified = live.verification.verify_result(live.order, live.run, live.pull, found)
    assert (verified.data["pull_request"], verified.data["implementation_commit"]) == (live.pull.number, live.pull.head)
    # a run for another pull request or another head is not matched
    assert live.verification.find_verification(live.pull.number, "0" * 40) == NoRun()
    assert live.verification.find_verification(live.pull.number + 100000, live.pull.head) == NoRun()


@pytest.mark.req("FR-081")
def test_gc03_attestation_is_refused_for_another_workflow_repository_or_run(live, tmp_path):
    found = live.completed()
    content = live.github.result_file(found.run_id)
    assert content is not None
    file = tmp_path / "result.json"
    file.write_bytes(content)
    repository = live.github.repository()
    identity = f"https://github.com/{live.name}/.github/workflows/verify-trusted.yml@refs/heads/{repository['default_branch']}"
    assert live.github.attestation_verify(file, live.name, identity)             # the honest question is answered
    with pytest.raises(GitHubError):                                             # another workflow of the same repository
        live.github.attestation_verify(file, live.name, identity.replace("verify-trusted.yml", "approval-gate.yml"))
    with pytest.raises(GitHubError):                                             # a pattern is not a match
        live.github.attestation_verify(file, live.name, identity.replace("verify-trusted.yml", "verify-trusted"))
    with pytest.raises(GitHubError):                                             # another repository
        live.github.attestation_verify(file, "cli/cli", identity)
    with pytest.raises(ResultRefused):                                           # another run than the one found
        live.verification.verify_result(live.order, live.run, live.pull,
                                        Completed(True, found.run_id + 1, found.attempt, found.url, found.attempts))
    with pytest.raises(ResultRefused):                                           # another attempt
        live.verification.verify_result(live.order, live.run, live.pull,
                                        Completed(True, found.run_id, found.attempt + 1, found.url, found.attempts))


@pytest.mark.req("FR-081")
def test_gc04_failed_attempt_followed_by_a_passed_rerun_gives_no_passed_evidence(live):
    """Needs a pull request whose verify-trusted run failed once and was then re-run until it passed.

    How to produce one is in integration-setup.md. The test is skipped until
    the run chosen with FACTORY_INTEGRATION_RUN has such a history.
    """
    found = live.completed()
    conclusions = [conclusion for _, _, conclusion in found.attempts]
    if len(conclusions) < 2 or "success" not in conclusions[1:] or conclusions[0] == "success":
        pytest.skip(f"the verification of {live.branch} has the attempts {conclusions}; "
                    "it needs a failed attempt followed by a passed re-run")
    assert found.passed is False
    step = live.verification.advance(live.run["id"]) if os.environ.get("FACTORY_INTEGRATION_WRITE") == "1" else None
    if step is not None:
        assert step.action == "blocker written: verification_failed"
