"""Tests of the setup of a project and of its checks (src/factory/project_setup.py), with a fake of GitHub.

GC-09, GC-10, GC-16 and GC-17 of github-and-ci.md, section 12, as unit tests.
Every key is a throwaway key. The tests against the real platform are in
tests/integration/.
"""

import copy
from datetime import datetime, timezone
import subprocess

import pytest
import yaml

from factory import project_setup
from factory.adapters import FakeClock, get_adapter
from factory.project_setup import (
    EVENT_POLICY, SetupReport, check_project, create_records_branch, default_branch_problems, event_policy_problems,
    owner_problems, project_files,
    shipped_files, write_project_files, write_rule_missing,
)
from factory.records import load_record
from factory.records_branch import RecordsBranch, WriteRefused
from factory.runs import Refused, RunController, StartedRun
from factory.status import check_project as check_level
from factory.verification import GitHubError
from helpers.fake_github import FakeGitHub, policies_of_section_7_3, recorded_policy
from helpers.packages import add_remote, scanner
from helpers.records_project import Project, keygen, public
from helpers.task_project import TASK, TaskProject
from test_owner_change import stamp


class SetUp:
    """A project with the shipped files on its default branch, and a GitHub on which everything is set."""

    def __init__(self, tmp_path):
        self.project = TaskProject(tmp_path)
        self.project.commit("main", shipped_files())
        self.github = FakeGitHub()
        self.github.set_up(public(self.project.human))

    def check(self):
        return check_project(self.project.repo, self.github)


@pytest.fixture(scope="module")
def shared(tmp_path_factory):
    return SetUp(tmp_path_factory.mktemp("setup"))


@pytest.fixture
def setup(shared):
    shared.github = FakeGitHub()
    shared.github.set_up(public(shared.project.human))
    head = shared.project.main
    yield shared
    assert shared.project.main == head and shared.project.of_kind("blocker") == []      # a check writes nothing


# ------------------------------------------------------------ section 8.3

@pytest.mark.req("SR-023", "SR-040")
def test_project_that_is_set_up_completely_passes_with_the_event_policy_of_section_7_3(setup):
    report = setup.check()
    assert report.problems == () and report.passed and report.notes == ()
    assert "event_policies" in setup.github.calls                                # GC-15: the policy is read and judged
    assert not any(call.startswith(("add_", "remove_", "merge_", "close_", "comment", "create_")) for call in setup.github.calls)


# ------------------------------------------------- the event policy (7.3, GC-15)

VERIFY, GATE, AGENT, DRAFT, PUBLIC = (f".github/workflows/{name}.yml" for name in
                                      ("verify-trusted", "approval-gate", "factory-agent", "factory-draft", "public-view"))
OWNER_ID = 1100000002


class Policies:
    def __init__(self, policies):
        self.policies = policies

    def event_policies(self):
        if self.policies is None:
            raise GitHubError("HTTP 404: Not Found")
        return self.policies


def policy_problems(policies, owner_id=OWNER_ID):
    return event_policy_problems(Policies(policies), owner_id)


def events_of(policy):
    return next(rule for rule in policy["rules"] if rule["type"] == "restrict_action_events")["parameters"]


@pytest.mark.req("SR-023", "SR-007")
def test_gc15_recorded_answer_of_github_is_read_and_one_policy_per_row_passes():
    """The fixture is the answer of GitHub for the integration repository; the fake builds its policies from it."""
    recorded = recorded_policy()
    assert recorded["enforcement"] == "active" and set(recorded) >= {"id", "conditions", "rules", "target"}
    assert recorded["conditions"]["workflow_path"]["include"] == [VERIFY, GATE, AGENT]
    assert policy_problems(policies_of_section_7_3()) == []
    assert set(EVENT_POLICY) == {VERIFY, GATE, AGENT, DRAFT, PUBLIC}
    assert EVENT_POLICY[VERIFY] == EVENT_POLICY[GATE] == ("pull_request_target",)
    assert EVENT_POLICY[AGENT] == EVENT_POLICY[DRAFT] == ("workflow_dispatch",)
    assert EVENT_POLICY[PUBLIC] == ("push", "schedule", "workflow_dispatch")    # the public view (FR-194)
    two = policies_of_section_7_3()                                             # one policy may hold both rows of one event
    two[0]["conditions"]["workflow_path"]["include"] = [VERIFY, GATE]
    two[2]["conditions"]["workflow_path"]["include"] = [AGENT, DRAFT]
    assert policy_problems([two[0], two[2], two[4]]) == []


@pytest.mark.req("SR-023", "SR-007")
def test_gc15_recorded_policy_of_the_integration_repository_allows_every_workflow_both_events_and_is_refused():
    """As recorded on 27 Nov 2026: one policy, three workflows, one list of two events. That is more than the table allows."""
    problems = policy_problems([recorded_policy()])
    assert problems == [
        f"the event policy 17727 allows {VERIFY} the events pull_request_target, workflow_dispatch; section 7.3 allows only pull_request_target",
        f"the event policy 17727 allows {GATE} the events pull_request_target, workflow_dispatch; section 7.3 allows only pull_request_target",
        f"the event policy 17727 allows {AGENT} the events pull_request_target, workflow_dispatch; section 7.3 allows only workflow_dispatch",
        f"no event policy of Actions names {DRAFT}",                           # the drafting job came later (RC-013)
        f"no event policy of Actions names {PUBLIC}",                          # and the public view later still (RC-018)
    ]


def spoil(policies, what):
    """One way in which the policies are not the ones of section 7.3. Returns the policies to judge."""
    verify, gate, agent, draft, public = policies
    if what == "unreadable":
        return None
    if what == "none":
        return []
    if what == "one workflow not named":
        return [verify, agent, draft, public]
    if what == "not active":
        gate["enforcement"] = "disabled"
    elif what == "evaluate only":
        gate["enforcement"] = "evaluate"
    elif what == "one more event":
        events_of(verify)["allowed_events"].append("push")
    elif what == "another event":
        events_of(agent)["allowed_events"] = ["schedule"]
    elif what == "events not restricted":
        verify["rules"] = [rule for rule in verify["rules"] if rule["type"] != "restrict_action_events"]
    elif what == "actor not restricted":
        gate["rules"] = [rule for rule in gate["rules"] if rule["type"] != "restrict_actions_actors"]
    elif what == "another actor":
        next(r for r in gate["rules"] if r["type"] == "restrict_actions_actors")["parameters"]["allowed_actors"].append({"id": 7, "type": "User"})
    elif what == "a second policy that allows more":
        wide = copy.deepcopy(verify)
        wide["id"] = 99
        events_of(wide)["allowed_events"] = ["pull_request_target", "pull_request"]
        return [verify, gate, agent, wide]
    elif what == "pattern":
        verify["conditions"]["workflow_path"]["include"] = [".github/workflows/*.yml"]
    elif what == "exclusion":
        gate["conditions"]["workflow_path"]["exclude"] = [GATE]
    elif what == "another form":
        del agent["conditions"]
    elif what == "not a list of policies":
        return {"total_count": 3}
    return policies


POLICY_CASES = [
    ("unreadable", "the event policy of Actions could not be read: HTTP 404"),
    ("none", f"no event policy of Actions names {VERIFY}"),
    ("one workflow not named", f"no event policy of Actions names {GATE}"),
    ("not active", f"the event policy of Actions for {GATE} is not active (enforcement: disabled)"),
    ("evaluate only", f"the event policy of Actions for {GATE} is not active (enforcement: evaluate)"),
    ("one more event", f"the event policy 1 allows {VERIFY} the events pull_request_target, push"),
    ("another event", f"the event policy 3 allows {AGENT} the events schedule; section 7.3 allows only workflow_dispatch"),
    ("events not restricted", f"the event policy 1 does not restrict the events of {VERIFY}"),
    ("actor not restricted", f"the event policy 2 does not restrict the actor for {GATE} to the account that owns the repository"),
    ("another actor", f"the event policy 2 does not restrict the actor for {GATE} to the account that owns the repository"),
    ("a second policy that allows more", f"the event policy 99 allows {VERIFY} the events pull_request, pull_request_target"),
    ("pattern", "the event policy 1 selects workflows by a pattern or an exclusion"),
    ("exclusion", "the event policy 2 selects workflows by a pattern or an exclusion"),
    ("another form", "its answer has another form than expected"),
    ("not a list of policies", "its answer has another form than expected"),
]


@pytest.mark.req("SR-023", "SR-007")
@pytest.mark.parametrize("what,word", POLICY_CASES)
def test_gc15_event_policy_that_is_not_the_one_of_section_7_3_is_a_failure_that_names_it(setup, what, word):
    problems = policy_problems(spoil(policies_of_section_7_3(), what))
    assert any(word in problem for problem in problems), problems
    setup.github.policies = spoil(policies_of_section_7_3(), what)               # and the check of 8.3 reports the same
    report = setup.check()
    assert not report.passed and list(report.problems) == problems and report.notes == ()


@pytest.mark.req("SR-023", "SR-007")
def test_gc15_actor_must_be_the_account_that_owns_the_repository():
    assert policy_problems(policies_of_section_7_3(), owner_id=OWNER_ID) == []
    for other in (OWNER_ID + 1, None, str(OWNER_ID)):
        problems = policy_problems(policies_of_section_7_3(), owner_id=other)
        assert len(problems) == 5 and all("does not restrict the actor" in problem for problem in problems)


@pytest.mark.req("SR-023", "FR-066")
def test_gc15_start_is_refused_with_a_blocker_rule_missing_while_the_event_policy_does_not_match(tmp_path):
    factory = Factory(tmp_path)
    factory.setup.github.policies = [recorded_policy()]
    refused = factory.controller().start_task(TASK, factory.project.main)
    assert isinstance(refused, Refused) and len(refused.reasons) == 5
    assert all("the event policy 17727 allows" in r for r in refused.reasons[:3])
    assert refused.reasons[3:] == (f"no event policy of Actions names {DRAFT}", f"no event policy of Actions names {PUBLIC}")
    (blocker,) = factory.project.of_kind("blocker")
    assert refused.blocker_id == blocker.id and blocker.data["reason"]["code"] == "rule_missing"
    assert factory.project.of_kind("workorder") == []                            # nothing was started
    factory.setup.github.policies = None                                         # cannot be read: a failure too
    again = factory.controller().start_task(TASK, factory.project.main)
    assert isinstance(again, Refused) and "could not be read" in again.reasons[0]


def change(github, what):
    """One thing of sections 7 and 8.2 that is missing on GitHub."""
    if what == "no protection rule":
        github.protection = None
    elif what == "one required check":
        github.protect(required_status_checks={"strict": True, "contexts": ["verify-trusted"],
                                               "checks": [{"context": "verify-trusted", "app_id": 15368}]})
    elif what == "not up to date":
        github.protect(required_status_checks={"strict": False, "contexts": ["verify-trusted", "approval-gate"],
                                               "checks": [{"context": "verify-trusted", "app_id": 15368},
                                                          {"context": "approval-gate", "app_id": 15368}]})
    elif what == "check from any source":
        github.protect(required_status_checks={"strict": True, "contexts": ["verify-trusted", "approval-gate"],
                                               "checks": [{"context": "verify-trusted", "app_id": 15368},
                                                          {"context": "approval-gate", "app_id": None}]})
    elif what == "one required review":
        github.protect(required_pull_request_reviews={"required_approving_review_count": 1})
    elif what == "not for administrators":
        github.protect(enforce_admins={"enabled": False})
    elif what == "no ruleset":
        github.rules = {}
    elif what == "ruleset allows force push":
        github.rules = {"factory-records": [{"type": "deletion", "ruleset_id": 1}, {"type": "required_linear_history", "ruleset_id": 1}]}
    elif what == "ruleset with bypass":
        github.ruleset_list[0]["bypass_actors"] = [{"actor_id": 5, "actor_type": "RepositoryRole", "bypass_mode": "always"}]
    elif what == "forks need approval only for newcomers":
        github.fork_policy = {"approval_policy": "first_time_contributors"}
    elif what == "all actions allowed":
        github.actions = {"enabled": True, "allowed_actions": "all"}
    elif what == "verified creators allowed":
        github.selected["verified_allowed"] = True
    elif what == "rulesets unreadable":
        github.rules = None
    elif what == "workflows may write":
        github.permissions["default_workflow_permissions"] = "write"
    elif what == "actions may approve":
        github.permissions["can_approve_pull_request_reviews"] = True
    elif what == "no secret scanning":
        github.repository_changes = {"security_and_analysis": {"secret_scanning": {"status": "disabled"},
                                                               "secret_scanning_push_protection": {"status": "enabled"}}}
    elif what == "no push protection":
        github.repository_changes = {"security_and_analysis": {"secret_scanning": {"status": "enabled"}}}


@pytest.mark.req("SR-023", "SR-007")
@pytest.mark.parametrize("what,word", [
    ("no protection rule", "main has no protection rule"),
    ("one required check", "does not require the check approval-gate"),
    ("not up to date", "does not require the branch to be up to date"),
    ("not for administrators", "does not hold for administrators"),
    ("check from any source", "does not bind the check approval-gate to the app GitHub Actions"),
    ("one required review", "requires 1 reviews; one account can give none"),
    ("no ruleset", 'no active ruleset of factory-records has the rule "block force pushes"'),
    ("ruleset allows force push", 'has the rule "block force pushes"'),
    ("ruleset with bypass", "the ruleset records of factory-records lets 1 actors bypass it"),
    ("forks need approval only for newcomers", "workflows from forks need approval for 'first_time_contributors', not for all"),
    ("all actions allowed", "allowed actions are 'all', not a selection"),
    ("verified creators allowed", "every action of a verified creator is allowed"),
    ("rulesets unreadable", "the rulesets of factory-records could not be read"),
    ("workflows may write", "the default permissions of workflows are not read-only"),
    ("actions may approve", "GitHub Actions is allowed to create and approve pull requests"),
    ("no secret scanning", "secret scanning is not switched on"),
    ("no push protection", "push protection is not switched on"),
])
def test_gc10_project_without_one_of_the_rules_is_refused_and_the_rule_is_named(setup, what, word):
    change(setup.github, what)
    report = setup.check()
    assert not report.passed and any(word in problem for problem in report.problems), report.problems
    if what not in ("no protection rule", "no ruleset"):
        assert len(report.problems) == 1, report.problems                     # only what is missing is reported


@pytest.mark.req("SR-023")
def test_shipped_file_that_differs_or_is_missing_on_the_default_branch_is_refused(setup):
    gate = ".factory/gate/approval_gate.py"
    edited = setup.project.commit("main", {gate: shipped_files()[gate] + b"# edited\n",
                                           ".github/workflows/verify-trusted.yml": None}, move=False)
    report = check_project(setup.project.repo, setup.github, edited)
    assert set(report.problems) == {f"{gate} on main is not the version the factory ships",
                                    ".github/workflows/verify-trusted.yml is not on main"}


# ---------------------------------------------------- section 8.2, SR-023

@pytest.mark.req("SR-023")
def test_gc09_frame_whose_human_key_is_not_a_signing_key_of_the_owners_account_is_refused(setup):
    assert owner_problems(setup.project.repo, setup.github, setup.project.main) == []
    setup.github.keys = {"owner": [public(setup.project.guest), public(setup.project.stranger)]}   # other keys of the account
    (problem,) = owner_problems(setup.project.repo, setup.github, setup.project.main)
    assert "is not an SSH signing key of the GitHub account owner" in problem
    assert problem in setup.check().problems
    setup.github.keys = {"somebody-else": [public(setup.project.human)]}                 # the key of another account
    assert "is not an SSH signing key" in owner_problems(setup.project.repo, setup.github, setup.project.main)[0]
    setup.github.keys = {}
    assert "is not an SSH signing key" in owner_problems(setup.project.repo, setup.github, setup.project.main)[0]


@pytest.mark.req("SR-023", "SR-024")
def test_frame_must_have_been_added_in_a_commit_signed_with_the_owners_key(tmp_path):
    """An agent can write a frame that names an owner; it cannot sign the commit with the owner's key."""
    for signer, accepted in (("human", True), ("guest", False), ("factory", False), (None, False)):     # guest: another human
        (tmp_path / str(signer)).mkdir()
        project = Project(tmp_path / str(signer), name="p")
        project.git("update-ref", "-d", "refs/heads/main")
        key = getattr(project, signer) if signer else None
        from helpers.records_project import FRAME
        head = project.commit("main", {".factory/frame.yaml": FRAME, ".factory/allowed_signers": project.signers}, key=key, parents=[])
        github = FakeGitHub()
        github.set_up(public(project.human))
        problems = owner_problems(project.repo, github, head)
        assert (problems == []) is accepted, (signer, problems)
        if not accepted:
            assert "that added the frame is not signed with the key of owner@role-human" in problems[0]


@pytest.mark.req("SR-023")
def test_owner_of_the_frame_must_have_exactly_one_valid_human_key_on_the_list(setup):
    two = setup.project.signers + f"owner@role-human {public(setup.project.stranger)}\n".encode()
    doubled = setup.project.commit("main", {".factory/allowed_signers": two}, move=False)      # two keys, both valid now
    assert "exactly one key of the owner" in owner_problems(setup.project.repo, setup.github, doubled)[0]
    other = setup.project.commit("main", {".factory/frame.yaml": b"schema: factory/frame/1\nowner: nobody@role-human\n"}, move=False)
    assert "exactly one key of the owner" in owner_problems(setup.project.repo, setup.github, other)[0]


@pytest.mark.req("SR-023", "SR-024")
def test_a_retired_key_of_the_owner_stays_on_the_list_and_only_the_key_valid_now_counts(setup):
    """ADR-0008, point 1: a key is never removed, only retired; the frame it signed before its limit still verifies."""
    project, old = setup.project, setup.project.human
    new = keygen(project.keys, "human-2")
    frame_time = int(project.git("log", "--diff-filter=A", "--format=%ct", "main", "--", ".factory/frame.yaml").split()[-1])
    limit, now = frame_time + 1, frame_time + 3600                   # retired after it signed the frame; checked an hour later
    others = project.signers.decode().split("\n", 1)[1]              # the recording key and the guest, as before
    retired = f'owner@role-human valid-before="{stamp(limit)}" {public(old)}\n'
    rekeyed = project.commit("main", {".factory/allowed_signers": (retired + f"owner@role-human {public(new)}\n" + others).encode()},
                             move=False)
    setup.github.keys = {"owner": [public(new)]}                     # the account publishes the new key only
    assert owner_problems(project.repo, setup.github, rekeyed, now) == []
    assert "exactly one key of the owner" in owner_problems(project.repo, setup.github, rekeyed, limit - 1)[0]   # both valid then

    only_retired = project.commit("main", {".factory/allowed_signers": (retired + others).encode()}, move=False)
    (problem,) = owner_problems(project.repo, setup.github, only_retired, now)
    assert "exactly one key of the owner" in problem and "valid at the time of this check" in problem

    setup.github.keys = {"owner": [public(old)]}                     # the new key is not published on GitHub
    (problem,) = owner_problems(project.repo, setup.github, rekeyed, now)
    assert "that is valid now is not an SSH signing key of the GitHub account owner" in problem
    assert problem in check_project(project.repo, setup.github, rekeyed, FakeClock(datetime.fromtimestamp(now, timezone.utc))).problems


# ------------------------------------------------------------------ SR-040

@pytest.mark.req("SR-040")
def test_restricted_project_needs_a_private_repository_on_a_plan_with_protection_rules(setup):
    from helpers.task_project import TEST_FRAME
    restricted = setup.project.commit("main", {".factory/frame.yaml": TEST_FRAME.replace(b"confidentiality: open",
                                                                                         b"confidentiality: restricted")}, move=False)
    report = check_project(setup.project.repo, setup.github, restricted)
    assert any("its repository on GitHub is not private" in p for p in report.problems)
    assert any("the plan of the owner (free) has no protection rules" in p for p in report.problems)
    setup.github.repository_changes = {"private": True}
    setup.github.plan = "pro"
    assert check_project(setup.project.repo, setup.github, restricted).passed
    local = setup.project.commit("main", {".factory/frame.yaml": TEST_FRAME.replace(b"confidentiality: open",
                                                                                    b"confidentiality: local only")}, move=False)
    assert any("'local only'" in p for p in check_project(setup.project.repo, setup.github, local).problems)
    with pytest.raises(Exception, match="local only"):
        check_level(setup.project.repo, local)                               # the same refusal as before a start


# ------------------------------------------------------ rule_missing, start

class Factory:
    def __init__(self, tmp_path):
        self.setup = SetUp(tmp_path)
        self.project = self.setup.project
        self.remote = add_remote(self.project)
        self.clock = FakeClock()
        self.project.approve()

    def controller(self, with_check=True):
        check = (lambda: check_project(self.project.repo, self.setup.github)) if with_check else None
        return RunController(self.project.repo, self.project.records, get_adapter("test", clock=self.clock, default_scenario="success"),
                             self.project.factory, self.clock, scan=scanner(), project_check=check)


@pytest.mark.req("SR-023", "FR-066")
def test_gc10_start_is_refused_with_a_blocker_rule_missing_and_starts_after_the_rule_is_set(tmp_path):
    factory = Factory(tmp_path)
    factory.setup.github.protection = None
    refused = factory.controller().start_task(TASK, factory.project.main)
    assert isinstance(refused, Refused) and refused.reasons == ("main has no protection rule",)
    (blocker,) = factory.project.of_kind("blocker")
    assert refused.blocker_id == blocker.id and factory.project.of_kind("workorder") == []      # nothing was started
    assert blocker.data["reason"] == {"code": "rule_missing",
                                      "text": "The project is not set up as the factory needs it: main has no protection rule."}
    assert blocker.data["affects"] == {"task": TASK, "run": "none"} and blocker.data["event"]["kind"] == "rule_missing"
    assert blocker.signer == "factory@role-factory"

    again = factory.controller().start_task(TASK, factory.project.main)        # no second blocker for the same thing
    assert again.blocker_id == blocker.id and len(factory.project.of_kind("blocker")) == 1

    factory.setup.github.set_up(public(factory.project.human))                # the owner sets the rule ...
    waiting = factory.controller().start_task(TASK, factory.project.main)
    assert isinstance(waiting, Refused) and any("needs a decision" in reason for reason in waiting.reasons)
    factory.project.decide(blocker.id, "retry")                               # ... and decides on the blocker
    assert isinstance(factory.controller().start_task(TASK, factory.project.main), StartedRun)


@pytest.mark.req("SR-023")
def test_controller_without_a_check_asks_no_rule_and_one_with_a_check_asks_before_anything_is_written(tmp_path):
    factory = Factory(tmp_path)
    factory.setup.github.protection = None
    before = factory.project.head()
    factory.setup.github.calls.clear()
    assert isinstance(factory.controller(with_check=False).start_task(TASK, factory.project.main), StartedRun)
    assert factory.setup.github.calls == [] and factory.project.head() != before


@pytest.mark.support
def test_blocker_rule_missing_names_every_failed_check_and_is_written_once_per_task_and_run(tmp_path):
    project = TaskProject(tmp_path)
    first = write_rule_missing(project.records, project.factory, TASK, "none", ("a is missing", "b is missing"), FakeClock())
    assert write_rule_missing(project.records, project.factory, TASK, "none", ("c is missing",), FakeClock()) == first
    other = write_rule_missing(project.records, project.factory, TASK, "RUN-20261124T201503Z-3f9a0c", ("a is missing",), FakeClock())
    assert other != first and len(project.of_kind("blocker")) == 2
    text = project.of_kind("blocker")[0].data["reason"]["text"]
    assert "a is missing; b is missing." in text
    project.decide(first, "retry")
    assert write_rule_missing(project.records, project.factory, TASK, "none", ("a is missing",), FakeClock()) not in (first, other)
    with pytest.raises(WriteRefused):
        write_rule_missing(project.records, project.human, "TASK-0002", "none", ("x",), FakeClock())   # not with a human key


# ------------------------------------------------- GC-17, the local default

@pytest.mark.req("FR-032")
def test_gc17_start_is_refused_while_the_local_default_branch_is_not_the_one_of_the_remote(tmp_path):
    factory = Factory(tmp_path)
    assert default_branch_problems(factory.project.repo, "origin", "main") == []
    assert default_branch_problems(factory.project.repo, "no-such-remote", "main") == []          # nothing to compare with
    pushed = factory.project.main
    ahead = factory.project.commit("main", {"README.md": b"changed locally, not pushed\n"})
    (problem,) = default_branch_problems(factory.project.repo, "origin", "main")
    assert ahead in problem and pushed in problem and "bring them together first" in problem
    before = factory.project.head()
    refused = factory.controller().start_task(TASK, factory.project.main)
    assert isinstance(refused, Refused) and refused.reasons == (problem,) and refused.blocker_id is None
    assert factory.project.head() == before                                   # no blocker: nothing is wrong with the project

    factory.project.git("update-ref", "refs/heads/main", pushed)              # behind: the remote moved
    subprocess.run(["git", "-C", str(factory.remote), "update-ref", "refs/heads/main", ahead], check=False)
    factory.project.git("push", "--quiet", "origin", f"{ahead}:refs/heads/main")
    assert "bring them together first" in default_branch_problems(factory.project.repo, "origin", "main")[0]
    factory.project.git("remote", "set-url", "origin", str(tmp_path / "gone.git"))
    assert "could not be read" in default_branch_problems(factory.project.repo, "origin", "main")[0]


# ----------------------------------------------------- files of a project

@pytest.mark.req("SR-023", "SR-040")
def test_files_of_a_new_project_are_the_shipped_ones_with_a_frame_and_a_list_of_two_signers(tmp_path):
    keys = tmp_path / "keys"
    keys.mkdir()
    human, recorder = keygen(keys, "h"), keygen(keys, "r")
    human_public = (keys / "h.pub").read_text(encoding="utf-8")
    files = project_files("trusscalc", human_public + " a comment that is dropped", (keys / "r.pub").read_text(encoding="utf-8"),
                          agent="test")
    assert set(files) == set(shipped_files()) | {".factory/frame.yaml", ".factory/allowed_signers"}
    assert {".factory/gate/approval_gate.py", ".github/workflows/approval-gate.yml", ".github/workflows/verify-trusted.yml"} <= set(files)
    assert all(files[path] == content for path, content in shipped_files().items())
    assert files[".factory/allowed_signers"] == (f"owner@role-human {public(human)}\n"
                                                 f"factory@role-factory {public(recorder)}\n").encode()
    target = tmp_path / "project"
    assert write_project_files(target, files) == sorted(files)
    frame = load_record(target / ".factory" / "frame.yaml")
    assert frame == {"schema": "factory/frame/1", "project": "trusscalc", "owner": "owner@role-human",
                     "approvers": ["owner@role-human"], "confidentiality": "open", "agent": "test"}
    for path in files:
        raw = (target / path).read_bytes()
        assert b"\r" not in raw and not raw.startswith(b"\xef\xbb\xbf"), path
    assert write_project_files(target, files) == sorted(files)                # the same again changes nothing
    (target / ".factory" / "frame.yaml").write_bytes(b"schema: factory/frame/1\n")
    with pytest.raises(FileExistsError, match="frame.yaml"):
        write_project_files(target, files)

    with pytest.raises(ValueError, match="local only"):
        project_files("trusscalc", human_public, human_public, agent="test", confidentiality="local only")
    with pytest.raises(ValueError, match="two different keys"):
        project_files("trusscalc", human_public, human_public, agent="test")
    with pytest.raises(ValueError, match="not a public SSH key"):
        project_files("trusscalc", "not-a-key", human_public, agent="test")
    assert b"BEGIN OPENSSH PRIVATE KEY" not in b"".join(files.values())


@pytest.mark.req("SR-024", "DR-002")
def test_records_branch_is_created_as_an_orphan_branch_signed_with_the_recording_key(tmp_path):
    project = Project(tmp_path)
    project.git("update-ref", "-d", "refs/heads/factory-records")
    main, tree = project.head("main"), project.git("status", "--porcelain")
    with pytest.raises(WriteRefused, match="recording key"):
        create_records_branch(project.repo, project.human, head_file=tmp_path / "h")
    with pytest.raises(WriteRefused):
        create_records_branch(project.repo, project.stranger, head_file=tmp_path / "h")
    assert project.git("for-each-ref", "refs/heads/factory-records") == ""
    commit = create_records_branch(project.repo, project.factory, head_file=tmp_path / "h")
    assert project.head() == commit and project.head("main") == main and project.git("status", "--porcelain") == tree
    assert project.git("rev-list", "--count", commit) == "1"                  # no parent: no history shared with main
    assert project.git("ls-tree", "--name-only", commit) == "README.md"
    assert RecordsBranch(project.repo, head_file=tmp_path / "h2").read_records() == []
    project.records.write_record(project.source("workorder.yaml"), "workorders/WO-20261124T201503Z-3f9a0c.yaml", project.factory)
    assert len(project.records.read_records()) == 1
    with pytest.raises(WriteRefused, match="exists already"):
        create_records_branch(project.repo, project.factory, head_file=tmp_path / "h")


@pytest.mark.support
def test_report_passes_exactly_without_problems():
    assert SetupReport().passed and SetupReport(notes=("x",)).passed and not SetupReport(("x",)).passed
    assert project_setup.REQUIRED_CHECKS == ("verify-trusted", "approval-gate")
    with pytest.raises(TypeError):
        project_files("p", "ssh-ed25519 AAAA", "ssh-ed25519 BBBB")          # the core has no default adapter (IR-001)
    assert yaml.safe_load(project_files("p", "ssh-ed25519 AAAA", "ssh-ed25519 BBBB", agent="test")[".factory/frame.yaml"])["agent"] == "test"
