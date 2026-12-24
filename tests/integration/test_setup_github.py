"""Integration tests of the check of a project, against the integration repository on GitHub.

Specification: docs/03-architecture/spec/github-and-ci.md, section 12: GC-09, GC-10 and GC-15.

Run by the owner, never by the CI of the factory:

    FACTORY_INTEGRATION_REPO    the local clone of the integration repository, `main` pulled

The tests only read: GET requests to GitHub, and Git in the local clone. They
write no record and change no setting. GC-09 and GC-10 were written from
GitHub's documentation of its API; GC-15 was written from the answer recorded
in tests/fixtures/github/actions-policies.json. Where an answer of GitHub has
another form than the core expects, the check reports that it could not read
it, and the test that fails names the check.
"""

import os
import subprocess
from pathlib import Path

import pytest

from factory.project_setup import EVENT_POLICY, check_project, event_policy_problems, owner_problems, protection_problems
from factory.verification import GhCli

pytestmark = pytest.mark.integration

REPO = os.environ.get("FACTORY_INTEGRATION_REPO")


class Live:
    def __init__(self):
        self.repo = Path(REPO)
        url = subprocess.run(["git", "-C", str(self.repo), "remote", "get-url", "origin"],
                             capture_output=True, text=True, check=True).stdout.strip()
        self.name = url.removesuffix(".git").split("github.com")[-1].lstrip(":/")
        self.github = GhCli(self.name)
        self.repository = self.github.repository()
        self.default = self.repository["default_branch"]
        self.head = self.github.branch(self.default)["sha"]
        local = subprocess.run(["git", "-C", str(self.repo), "rev-parse", f"refs/heads/{self.default}"],
                               capture_output=True, text=True).stdout.strip()
        if local != self.head:
            pytest.skip(f"the local branch {self.default} is at {local}, GitHub has it at {self.head}; pull first")


@pytest.fixture(scope="module")
def live():
    if not REPO:
        pytest.skip("FACTORY_INTEGRATION_REPO is not set")
    return Live()


class OtherKeys:
    """The real GitHub, except that the account publishes other signing keys: what GC-09 needs and cannot set up."""

    def __init__(self, github, keys):
        self._github, self._keys = github, keys

    def __getattr__(self, name):
        return getattr(self._github, name)

    def signing_keys(self, account):
        return self._keys


@pytest.mark.req("SR-023")
def test_gc09_owner_is_the_account_whose_signing_key_signed_the_frame_and_another_key_is_refused(live):
    keys = live.github.signing_keys(live.repository["owner"]["login"])
    print("SSH signing keys the account publishes:", len(keys))
    assert keys and all("key" in entry for entry in keys), "the account publishes no SSH signing key in the form the core reads"
    assert owner_problems(live.repo, live.github, live.head) == []
    # the same frame and the same commit, but the account does not publish the key of the frame
    throwaway = [{"key": "ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIG1ub3QgYSByZWFsIGtleSBvZiBhbnlib2R5IGF0IGFsbA"}]
    (problem,) = owner_problems(live.repo, OtherKeys(live.github, throwaway), live.head)
    assert "is not an SSH signing key of the GitHub account" in problem
    assert "is not an SSH signing key" in owner_problems(live.repo, OtherKeys(live.github, []), live.head)[0]


@pytest.mark.req("SR-023", "SR-007")
def test_gc10_the_check_reads_every_rule_of_the_project_and_names_what_is_missing(live):
    """The integration repository cannot lose a rule for a test; this shows that every answer of GitHub is read.

    That a missing rule refuses work with a blocker `rule_missing` is shown by
    the unit tests with the same code. Here the report is printed, and the
    protection rule of the default branch, which was set by hand, must pass.
    """
    report = check_project(live.repo, live.github, live.head)
    for problem in report.problems:
        print("problem:", problem)
    for note in report.notes:
        print("note:", note)
    assert protection_problems(live.github, live.default) == []
    assert not any("could not be read" in problem for problem in report.problems), "an answer of GitHub has another form than expected"
    # what this repository is known not to have yet is reported, and nothing else
    known = ("factory-agent.yml", "factory-draft.yml", "public-view.yml")      # the three later workflows and their policies
    unexpected = [p for p in report.problems if not any(word in p for word in known)]
    assert unexpected == [], "the project is not set up as section 7 asks, or the check reads GitHub wrongly"


@pytest.mark.req("SR-023", "SR-007")
def test_gc15_the_core_reads_the_event_policy_in_the_form_it_expects(live):
    """The answer of GitHub has the fields the check reads. Says nothing about whether the policy is the right one."""
    policies = live.github.event_policies()
    print("policies of Actions:", len(policies))
    assert policies, "the repository has no policy of Actions"
    for policy in policies:
        print(f"policy {policy['id']} {policy['name']!r}: enforcement {policy['enforcement']}, "
              f"workflows {policy['conditions']['workflow_path']['include']}, "
              f"rules {[(rule['type'], rule['parameters']) for rule in policy['rules']]}")
        assert isinstance(policy["enforcement"], str) and isinstance(policy["conditions"]["workflow_path"]["include"], list)
        assert {rule["type"] for rule in policy["rules"]} <= {"restrict_action_events", "restrict_actions_actors"}, \
            "a kind of rule the check does not know"
    problems = event_policy_problems(live.github, live.repository["owner"]["id"])
    assert not any("could not be read" in problem for problem in problems), problems


@pytest.mark.req("SR-023", "SR-007")
def test_gc15_the_event_policy_of_the_project_is_the_one_of_section_7_3(live):
    """Every workflow of the table has an active policy with exactly its events, for the owner's account only."""
    problems = event_policy_problems(live.github, live.repository["owner"]["id"])
    for problem in problems:
        print("problem:", problem)
    assert set(EVENT_POLICY) == {".github/workflows/verify-trusted.yml", ".github/workflows/approval-gate.yml",
                                 ".github/workflows/factory-agent.yml", ".github/workflows/factory-draft.yml",
                                 ".github/workflows/public-view.yml"}
    assert problems == [], "the event policy of the project is not the one of section 7.3"
    report = check_project(live.repo, live.github, live.head)
    assert not any("event policy" in problem for problem in report.problems) and report.notes == ()
