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
import re
import subprocess
import time
from pathlib import Path

import pytest

from factory.records_branch import RecordsBranch
from factory.verification import Completed, GhCli, GitHubError, NoRun, ResultRefused, Verification, run_name

RUN_NAME = re.compile(r"^verify-trusted pr-(\d+) ([0-9a-f]{40})$")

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

    def run_of_another_pull_request(self):
        """A completed run of verify-trusted that belongs to another pull request of the repository.

        Returns (run, pull request number, head), or skips: the repository needs
        a second pull request whose verification has completed.
        """
        for run in self.github.workflow_runs("verify-trusted.yml"):
            match = RUN_NAME.match(run.get("display_title", ""))
            if match and int(match.group(1)) != self.pull.number and run.get("status") == "completed":
                return run, int(match.group(1)), match.group(2)
        pytest.skip("the integration repository has no completed run of verify-trusted for another pull request")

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
    # The run is matched by its name, whatever the API reports as `head_sha`: the first real run
    # (25 Nov 2026) showed the head of the pull request there, not the default branch.
    verified = live.verification.verify_result(live.order, live.run, live.pull, found)
    assert (verified.data["pull_request"], verified.data["implementation_commit"]) == (live.pull.number, live.pull.head)
    # a run for another head, or for a pull request that does not exist, is not matched
    assert live.verification.find_verification(live.pull.number, "0" * 40) == NoRun()
    assert live.verification.find_verification(live.pull.number + 100000, live.pull.head) == NoRun()
    # and the run of another pull request of this repository is not matched for this one
    other, other_number, other_head = live.run_of_another_pull_request()
    assert other["id"] != found.run_id
    assert other["id"] not in {run_id for run_id, _, _ in found.attempts}
    assert live.verification.find_verification(live.pull.number, other_head) == NoRun()
    assert live.verification.find_verification(other_number, live.pull.head) == NoRun()
    matched_for_the_other = live.verification.find_verification(other_number, other_head)
    assert isinstance(matched_for_the_other, Completed) and found.run_id not in {r for r, _, _ in matched_for_the_other.attempts}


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
    with pytest.raises(ResultRefused):                                           # another attempt
        live.verification.verify_result(live.order, live.run, live.pull,
                                        Completed(True, found.run_id, found.attempt + 1, found.url, found.attempts))
    # Another run: the real, attested result of verify-trusted for another pull request of this
    # repository. Its attestation verifies, and it is refused all the same, because it names
    # another pull request, another head and another definition than this run.
    other, other_number, other_head = live.run_of_another_pull_request()
    other_result = Completed(other.get("conclusion") == "success", other["id"], int(other.get("run_attempt", 1)),
                             other.get("html_url", ""), ((other["id"], int(other.get("run_attempt", 1)), other.get("conclusion") or "none"),))
    with pytest.raises(ResultRefused) as refused:
        live.verification.verify_result(live.order, live.run, live.pull, other_result)
    assert "pull_request" in str(refused.value), refused.value


@pytest.mark.req("FR-081")
def test_gc04_failed_attempt_followed_by_a_passed_rerun_gives_no_passed_evidence(live):
    """Needs a pull request whose verify-trusted run failed once and was then re-run until it passed.

    How to produce one is in integration-setup.md. The test is skipped until
    the run chosen with FACTORY_INTEGRATION_RUN has such a history.
    """
    found = live.completed()
    conclusions = [conclusion for _, _, conclusion in found.attempts]
    if not (len(conclusions) >= 2 and conclusions[-1] == "success" and any(c != "success" for c in conclusions[:-1])):
        pytest.skip(f"the verification of {live.branch} has the attempts {conclusions}; "
                    "it needs a failed attempt followed by a passed re-run")
    assert found.passed is False
    step = live.verification.advance(live.run["id"]) if os.environ.get("FACTORY_INTEGRATION_WRITE") == "1" else None
    if step is not None:
        assert step.action == "blocker written: verification_failed"
