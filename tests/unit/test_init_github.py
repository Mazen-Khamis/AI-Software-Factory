"""Tests of `factory init`, the GitHub part (RC-010: FR-175, IR-029, SR-048): publishing, the order, the records
branch, the baseline, the verification by reading back, and the resume of an interrupted run.

Temporary repositories, throwaway keys without a passphrase and the fake of
GitHub only. Nothing reaches a network; the owner's login, keys and
configuration are never used.
"""

import json
import subprocess
from pathlib import Path

import factory.verification
import pytest

from factory import project_init, project_setup, shell
from factory.cli import commands
from factory import gh_call, project_github
from factory.project_init import BLOCKED, INCOMPLETE, READY, Baseline, steps_of
from factory.verification import GhCli
from factory.project_publish import OWNER_BRANCH
from factory.records_branch import RECORDS_BRANCH, SIGNERS_PATH
from factory.session import POLICY_PATH
from helpers.cli_project import CliProject
from helpers.fake_github import FakeGitHub
from helpers.init_clone import Fresh, git, steps_shown
from test_init import OWN, SHIPPED, by_id, set_up_baseline, set_up_clone

WRITES = FakeGitHub.WRITES


@pytest.fixture
def fresh(tmp_path, monkeypatch, capsys):
    return Fresh(tmp_path, monkeypatch, capsys)


def verified(repo, commit="HEAD"):
    """Whether Git verifies the commit against the list of signers of the tree, as the factory does."""
    return subprocess.run(["git", "-C", str(repo), "-c", "gpg.format=ssh", "-c", f"gpg.ssh.allowedSignersFile={repo / SIGNERS_PATH}",
                           "-c", "gpg.minTrustLevel=fully", "verify-commit", commit], capture_output=True).returncode == 0


def files_of(repo, commit="HEAD"):
    return sorted(git(repo, "diff-tree", "--no-commit-id", "--name-only", "-r", commit).split())


# ------------------------------------------------------------- the baseline (item 4)

SEND = "Send this change to GitHub? [y/N]"


def to_ready(fresh):
    """A fresh repository up to the rule of main: files, commit, push, records branch, the items of 7.3 and 7.2."""
    fresh.github.fresh_repository()
    fresh.answers += [True] * 13            # write, push, records, ruleset, permissions, forks, actions (2), scanning, 3 policies, signing
    return fresh.factory("init", "--agent", "test")


@pytest.mark.req("FR-175", "IR-029", "SR-048")
def test_a_fresh_repository_reaches_ready_with_one_confirmation_per_change_and_every_item_read_back(fresh):
    answer = to_ready(fresh)
    assert answer.code == 0, answer
    assert fresh.answers == [] and fresh.questions.count(SEND) == 9
    assert fresh.questions[-1] == f"Set gpg.format ssh and user.signingkey {fresh.human}.pub in the configuration of this clone? [y/N]"
    assert git(fresh.repo, "config", "--local", "--get", "gpg.format") == "ssh"
    assert git(fresh.repo, "config", "--local", "--get", "user.signingkey") == f"{fresh.human}.pub"      # the path of the .pub file only
    sent = [name for name, body in fresh.github.sent]
    assert sent == ["create_ruleset", "set_workflow_permissions", "set_fork_pr_approval", "set_actions_permissions", "set_selected_actions",
                    "set_security", "create_event_policy", "create_event_policy", "create_event_policy"]
    assert fresh.github.fork_policy == {"approval_policy": "all_external_contributors"}
    assert fresh.github.actions == {"enabled": True, "allowed_actions": "selected"}
    assert fresh.github.selected == {"github_owned_allowed": True, "verified_allowed": False, "patterns_allowed": []}
    shown = steps_shown(answer)
    assert shown["github protection main"] == "waiting" and "Result: SETUP INCOMPLETE" in answer.out
    assert all(shown[f"github {item}"] == "ok" for item in ("ruleset factory-records", "workflow permissions", "fork approval",
                                                            "allowed actions", "secret scanning", "event policy", "signing key"))
    bodies = dict(fresh.github.sent[:6])
    assert bodies["set_workflow_permissions"] == {"default_workflow_permissions": "read", "can_approve_pull_request_reviews": False}
    assert bodies["set_security"] == {"security_and_analysis": {"secret_scanning": {"status": "enabled"},
                                                                "secret_scanning_push_protection": {"status": "enabled"}}}
    assert bodies["create_ruleset"]["conditions"] == {"ref_name": {"include": [f"refs/heads/{RECORDS_BRANCH}"], "exclude": []}}
    assert {r["type"] for r in bodies["create_ruleset"]["rules"]} == {"deletion", "non_fast_forward", "required_linear_history"}
    policies = [body for name, body in fresh.github.sent if name == "create_event_policy"]
    assert [p["conditions"]["workflow_path"]["include"] for p in policies] == \
        [[".github/workflows/verify-trusted.yml", ".github/workflows/approval-gate.yml"],
         [".github/workflows/factory-agent.yml", ".github/workflows/factory-draft.yml"],
         [".github/workflows/public-view.yml"]]                                     # push, schedule and workflow_dispatch (FR-194)
    assert all(p["rules"][1]["parameters"]["allowed_actors"] == [{"id": 1100000002, "type": "User"}] for p in policies)
    assert "ssh-ed25519" not in answer.out.replace(str(fresh.human), "")          # no key material; the path of the key only

    fresh.github.run_counts = {"verify-trusted.yml": 1, "approval-gate.yml": 1}    # the owner let both workflows run once
    fresh.answers.append(True)
    done = fresh.factory("init", "--agent", "test")
    assert done.code == 0 and "Result: READY" in done.out and fresh.questions[-1] == SEND
    assert fresh.github.sent[-1][0] == "set_branch_protection"
    rule = fresh.github.protection
    assert rule["required_status_checks"] == {"strict": True, "contexts": ["approval-gate", "verify-trusted"],
                                              "checks": [{"context": "approval-gate", "app_id": 15368}, {"context": "verify-trusted", "app_id": 15368}]}
    assert rule["enforce_admins"] == {"enabled": True} and rule["required_pull_request_reviews"]["required_approving_review_count"] == 0
    assert rule["allow_force_pushes"] == {"enabled": False} and rule["allow_deletions"] == {"enabled": False}
    assert steps_shown(done)["check"] == "ok" and "passed" in done.out
    again = fresh.factory("init", "--agent", "test")                              # READY is stable: nothing is sent twice
    assert again.code == 0 and "Result: READY" in again.out and fresh.github.sent[-1][0] == "set_branch_protection"


@pytest.mark.req("IR-029", "SR-048")
def test_a_stricter_setting_stays_and_init_names_what_it_leaves_to_the_owner(fresh):
    stricter = dict(required_status_checks={"strict": True, "contexts": ["verify-trusted", "approval-gate", "lint"],
                                            "checks": [{"context": "verify-trusted", "app_id": 15368},
                                                       {"context": "approval-gate", "app_id": 15368}, {"context": "lint", "app_id": 999}]},
                    required_pull_request_reviews={"required_approving_review_count": 1, "dismiss_stale_reviews": True},
                    restrictions={"users": [{"login": "owner"}], "teams": [], "apps": []}, required_linear_history={"enabled": True})
    fresh.answers += [True, True, True, False]                                     # write, push, records; the rule not yet
    assert fresh.factory("init", "--agent", "test").code == 0
    fresh.github.protect(enforce_admins={"enabled": False}, **stricter)             # the owner set a rule of their own meanwhile
    fresh.answers += [True]
    answer = fresh.factory("init", "--agent", "test")
    assert answer.code == 3 and "init_setting_kept" not in answer.out
    assert "github protection main: the protection rule of main requires 1 reviews; one account can give none. init lowers no setting" in answer.err
    assert answer.next == "factory init"
    name, body = fresh.github.sent[-1]
    assert name == "set_branch_protection" and body["enforce_admins"] is True
    assert body["required_status_checks"]["checks"] == [{"context": "approval-gate", "app_id": 15368}, {"context": "lint", "app_id": 999},
                                                        {"context": "verify-trusted", "app_id": 15368}]
    assert body["required_pull_request_reviews"]["required_approving_review_count"] == 1 and body["required_pull_request_reviews"]["dismiss_stale_reviews"] is True
    assert body["restrictions"] == {"users": ["owner"], "teams": [], "apps": []} and body["required_linear_history"] is True
    rule = fresh.github.protection
    assert rule["enforce_admins"] == {"enabled": True} and rule["required_pull_request_reviews"]["required_approving_review_count"] == 1

    again = fresh.factory("init", "--agent", "test")                              # nothing more to add: named again, sent nothing
    assert again.code == 3 and len(fresh.github.sent) == 1 and "init lowers no setting" in again.err and fresh.answers == []
    assert project_github.changes_for("github protection main", fresh.github) == []


@pytest.mark.req("SR-048")
def test_github_that_cannot_enforce_an_item_blocks_it_and_the_next_run_continues_there(fresh):
    fresh.github.fresh_repository()
    fresh.github.refuse["set_security"] = "gh api repos/owner/trusscalc failed with exit status 1: HTTP 422: Secret scanning is not available"
    fresh.answers += [True] * 9
    answer = fresh.factory("init", "--agent", "test")
    assert answer.code == 1 and "REFUSED (init_blocked)" in answer.out and "Result: BLOCKED" in answer.out
    assert steps_shown(answer)["github secret scanning"] == "BLOCKED" and "Secret scanning is not available" in answer.out
    assert "init never sets a weaker one" in answer.out
    assert [name for name, _ in fresh.github.sent] == ["create_ruleset", "set_workflow_permissions", "set_fork_pr_approval",
                                                       "set_actions_permissions", "set_selected_actions"]   # refused: not sent
    assert fresh.github.repository()["security_and_analysis"]["secret_scanning"]["status"] == "disabled"

    del fresh.github.refuse["set_security"]
    fresh.answers += [True] * 5                                                      # scanning, three policies, the signing configuration
    again = fresh.factory("init", "--agent", "test")
    assert again.code == 0 and fresh.answers == []
    assert [name for name, _ in fresh.github.sent][5:] == ["set_security", "create_event_policy", "create_event_policy", "create_event_policy"]


@pytest.mark.req("FR-175", "IR-029")
def test_a_change_github_did_not_keep_is_reported_and_not_sent_again(fresh, monkeypatch):
    fresh.github.fresh_repository()
    monkeypatch.setattr(fresh.github, "set_workflow_permissions", lambda body: fresh.github.sent.append(("set_workflow_permissions", body)))
    fresh.answers += [True] * 5
    answer = fresh.factory("init", "--agent", "test")
    assert answer.code == 3 and "github workflow permissions was set, but reading it back still shows:" in answer.err
    assert "not read-only" in answer.err and fresh.github.sent[-1][0] == "set_workflow_permissions" and fresh.answers == []


@pytest.mark.req("FR-176", "SR-048")
def test_a_dry_run_on_a_fresh_repository_plans_every_item_and_sends_nothing(fresh):
    fresh.github.fresh_repository()
    answer = fresh.factory("init", "--dry-run", "--agent", "test")
    shown = steps_shown(answer)
    assert answer.code == 0 and all(shown[f"github {item}"] == "to do" for item in ("ruleset factory-records", "workflow permissions",
                                                                                     "fork approval", "allowed actions", "secret scanning",
                                                                                     "event policy"))
    assert shown["github protection main"] == "waiting" and fresh.github.sent == [] and not WRITES & set(fresh.github.calls)


@pytest.mark.req("IR-029", "SR-048")
def test_the_items_of_7_3_that_are_narrower_already_stay_and_the_selection_keeps_its_patterns(fresh):
    github = fresh.github
    github.actions = {"enabled": True, "allowed_actions": "local_only"}
    assert project_github.changes_for("github allowed actions", github) == []           # narrower than the baseline: the owner's
    github.actions = {"enabled": True, "allowed_actions": "selected"}
    github.selected = {"github_owned_allowed": True, "verified_allowed": True, "patterns_allowed": ["octo/lint@*"]}
    (change,) = project_github.changes_for("github allowed actions", github)
    assert change.body == {"github_owned_allowed": True, "verified_allowed": False, "patterns_allowed": ["octo/lint@*"]}
    github.fork_policy = {"approval_policy": "all_external_contributors"}
    assert project_github.changes_for("github fork approval", github) == []
    github.fork_policy = {"approval_policy": "something_newer"}
    assert project_github.changes_for("github fork approval", github) == []            # a value this factory does not know is kept
    github.ruleset_list[0]["bypass_actors"] = [{"actor_id": 5, "actor_type": "RepositoryRole", "bypass_mode": "always"}]
    assert project_github.changes_for("github ruleset factory-records", github) == []   # a bypass is the owner's to remove
    answer = fresh.factory("init", "--dry-run", "--agent", "test")
    assert steps_shown(answer)["github ruleset factory-records"] == "to do" and "lets 1 actors bypass it" in answer.out


@pytest.mark.req("IR-029", "SR-048")
def test_the_body_of_the_rule_adds_the_baseline_and_keeps_what_is_stricter():
    assert project_github.protection_body(None, baseline=False) == {"required_status_checks": None, "enforce_admins": False,
                                                                     "required_pull_request_reviews": None, "restrictions": None,
                                                                     "allow_force_pushes": False, "allow_deletions": False}
    made = project_github.protection_body(None, baseline=True)
    assert made["required_status_checks"] == {"strict": True, "checks": [{"context": "approval-gate", "app_id": 15368},
                                                                          {"context": "verify-trusted", "app_id": 15368}]}
    assert made["enforce_admins"] is True and made["required_pull_request_reviews"]["required_approving_review_count"] == 0
    rule = {"required_status_checks": {"strict": False, "contexts": ["verify-trusted"], "checks": [{"context": "verify-trusted", "app_id": None}]},
            "enforce_admins": {"enabled": True}, "allow_force_pushes": {"enabled": True}, "allow_deletions": {"enabled": False},
            "lock_branch": {"enabled": True}}
    kept = project_github.protection_body(rule, baseline=True)
    assert kept["required_status_checks"]["checks"] == [{"context": "approval-gate", "app_id": 15368}, {"context": "verify-trusted", "app_id": 15368}]
    assert kept["allow_force_pushes"] is False and kept["lock_branch"] is True and kept["required_pull_request_reviews"]["required_approving_review_count"] == 0


# ------------------------------------------------------------- an empty repository, as GitHub answers for one

@pytest.mark.req("FR-175", "FR-176")
def test_the_whole_plan_and_the_local_steps_on_an_empty_repository_with_the_fake(fresh):
    """README.md only, a remote, nothing of the factory, nothing set on GitHub: the plan, then the files and the commit."""
    fresh.github.fresh_repository()
    plan = fresh.factory("init", "--dry-run", "--agent", "test", "--json")
    assert plan.code == 0, plan
    states = {s["id"]: s for s in plan.json["data"]["plan"]}
    assert not [s for s in states.values() if s["blocked"]], [s["id"] for s in states.values() if s["blocked"]]
    assert all(states[f"file {path}"]["state"] == "to do" for path in OWN + SHIPPED)
    assert states["commit"]["state"] == "waiting" and states["records-branch"]["state"] == "waiting"  # nothing written yet
    assert states["github protection main"]["state"] == "waiting"
    assert all(states[f"github {item}"]["state"] == "to do" for item in ("ruleset factory-records", "workflow permissions", "fork approval",
                                                                         "allowed actions", "secret scanning", "event policy"))
    assert states["github signing key"]["state"] == "ok" and plan.json["data"]["result"] == INCOMPLETE
    assert fresh.tree() == ["README.md"] and not WRITES & set(fresh.github.calls)

    fresh.answers += [True, False]                                                     # the files; the push is declined
    done = fresh.factory("init", "--agent", "test")
    assert done.code == 0, done
    assert files_of(fresh.repo) == sorted(OWN + SHIPPED) and verified(fresh.repo) and fresh.staged() == []
    assert steps_shown(done)["default-branch"] == "to do" and "stopped at the step default-branch" in done.out
    assert not WRITES & set(fresh.github.calls)


class GitHubOfAnEmptyRepository:
    """Stands in for `gh`: answers every read of `init` as GitHub answers for a public repository the owner just created.

    No rule of main and no ruleset: both are a 404 (`Branch not protected`, `Not Found`), not an empty answer.
    A workflow that is not in the repository has no runs: a 404 as well. Every other command goes to the real program.
    """

    def __init__(self, run, human_public_key):
        self.run, self.key, self.calls = run, " ".join(human_public_key.split()[:2]), []

    def __call__(self, command, **options):
        words = [str(word) for word in command]
        if Path(words[0]).stem != "gh":
            return self.run(command, **options)
        args = words[1:]
        self.calls.append(args)
        path = next((a for a in args if a.startswith(("repos/", "users/")) or a == "user"), "").split("?")[0]
        answer = self.answer(path)
        if isinstance(answer, str):                                                    # the message of a 404
            return subprocess.CompletedProcess(command, 1, b"", f"gh: {answer} (HTTP 404)\n".encode())
        return subprocess.CompletedProcess(command, 0, json.dumps(answer).encode(), b"")

    def answer(self, path):
        if path == "repos/owner/trusscalc":
            return {"id": 1, "full_name": "owner/trusscalc", "default_branch": "main", "private": False,
                    "owner": {"login": "owner", "id": 1100000002},
                    "security_and_analysis": {"secret_scanning": {"status": "disabled"}, "secret_scanning_push_protection": {"status": "disabled"}}}
        if path.endswith("/branches/main/protection"):
            return "Branch not protected"
        if "/rules/branches/" in path or ("/actions/workflows/" in path and path.endswith("/runs")):
            return "Not Found"
        if path.endswith("/rulesets"):
            return []
        if path.endswith("/actions/permissions/workflow"):
            return {"default_workflow_permissions": "write", "can_approve_pull_request_reviews": True}
        if path.endswith("/actions/permissions"):
            return {"enabled": True, "allowed_actions": "all"}
        if path.endswith("/fork-pr-contributor-approval"):
            return {"approval_policy": "first_time_contributors"}
        if path.endswith("/actions/policies"):
            return {"total_count": 0, "policies": []}
        if path.endswith("/ssh_signing_keys"):
            return [{"id": 1, "key": self.key, "title": "the human key"}]
        if path == "user":
            return {"login": "owner", "plan": {"name": "free"}}
        raise AssertionError(f"init read something this test does not expect of an empty repository: {path}")


@pytest.mark.req("FR-175", "FR-176", "IR-029")
def test_the_whole_plan_and_the_local_steps_on_an_empty_repository_as_github_answers_for_one(fresh, monkeypatch):
    """The real `GhCli` over a stand-in for `gh`: the 404 of a missing rule, of missing rulesets and of a workflow without runs."""
    github = GitHubOfAnEmptyRepository(subprocess.run, fresh.human.with_suffix(".pub").read_text(encoding="utf-8"))
    monkeypatch.setattr(factory.verification, "GhCli", GhCli)
    monkeypatch.setattr(factory.verification.subprocess, "run", github)
    monkeypatch.setattr(factory.verification.bounded_run, "run", lambda command, seconds: github(command))

    plan = fresh.factory("init", "--dry-run", "--agent", "test", "--json")
    assert plan.code == 0, plan
    states = {s["id"]: s for s in plan.json["data"]["plan"]}
    assert not [s for s in states.values() if s["blocked"]], [(s["id"], s["diagnosis"]) for s in states.values() if s["blocked"]]
    assert states["github protection main"]["state"] == "waiting" and states["github ruleset factory-records"]["state"] == "to do"
    assert states["commit"]["state"] == states["check"]["state"] == "waiting" and "unavailable" not in plan.out
    assert states["signing-config"]["state"] == "to do" and plan.json["data"]["result"] == INCOMPLETE
    assert all(gh_call.api_method(args) == "GET" for args in github.calls if args[0] == "api"), github.calls

    fresh.answers += [True, False]
    done = fresh.factory("init", "--agent", "test")
    assert done.code == 0, done
    assert files_of(fresh.repo) == sorted(OWN + SHIPPED) and verified(fresh.repo) and fresh.staged() == []
    assert all(gh_call.api_method(args) == "GET" for args in github.calls if args[0] == "api"), github.calls


# ------------------------------------------------------------- the signing configuration of the clone (VR-016, finding 4)

@pytest.mark.req("FR-175", "SR-048")
def test_a_signing_configuration_that_exists_stays_and_a_declined_one_is_not_set(fresh):
    git(fresh.repo, "config", "--local", "gpg.format", "openpgp")
    plan = fresh.factory("init", "--dry-run", "--agent", "test")
    assert steps_shown(plan)["signing-config"] == "ok" and "gpg.format openpgp, user.signingkey not set" in plan.out
    git(fresh.repo, "config", "--local", "--unset", "gpg.format")

    fresh.github.fresh_repository()
    fresh.github.run_counts = {"verify-trusted.yml": 1, "approval-gate.yml": 1}
    fresh.answers += [True] * 13 + [False]                                        # everything up to the signing configuration
    answer = fresh.factory("init", "--agent", "test")
    assert answer.code == 0 and "stopped at the step signing-config" in answer.out and fresh.answers == []
    assert git(fresh.repo, "config", "--local", "--get-regexp", "gpg|signingkey", check=False) == ""
    assert steps_shown(answer)["signing-config"] == "to do" and steps_shown(answer)["check"] == "waiting"

    fresh.answers += [True]
    done = fresh.factory("init", "--agent", "test")
    assert done.code == 0 and "Result: READY" in done.out and fresh.answers == []
    assert git(fresh.repo, "config", "--local", "--get", "user.signingkey") == f"{fresh.human}.pub"
    assert "PRIVATE" not in done.text                                                                       # the private file is only named


# ------------------------------------------------------------- resume (item 6)

CONFIRMATIONS = 14      # write, push, records, the rule, ruleset, permissions, forks, actions (2), scanning, policies (3), signing


@pytest.mark.req("FR-175", "SR-048")
@pytest.mark.parametrize("stop_after", range(CONFIRMATIONS))
def test_a_run_stopped_at_any_step_is_continued_by_the_next_run_without_repeating_or_skipping_a_step(fresh, stop_after):
    fresh.github.fresh_repository()
    fresh.github.run_counts = {"verify-trusted.yml": 1, "approval-gate.yml": 1}      # the gate workflows ran once: the rule may be set
    fresh.answers += [True] * stop_after + [False]
    stopped = fresh.factory("init", "--agent", "test")
    assert stopped.code == 0 and fresh.answers == [] and "Result: READY" not in stopped.out
    assert "stopped at the step" in stopped.out or "nothing was written" in stopped.out
    sent_before = list(fresh.github.sent)

    fresh.answers += [True] * (CONFIRMATIONS - stop_after)
    done = fresh.factory("init", "--agent", "test")
    assert done.code == 0 and fresh.answers == [] and "Result: READY" in done.out, done.out
    names = [name for name, _ in fresh.github.sent]
    assert names[:len(sent_before)] == [name for name, _ in sent_before]
    assert len(names) == len(set(names)) + 2 == 10                                    # three event policies; nothing else twice
    assert git(fresh.remote, "rev-parse", "main") == git(fresh.repo, "rev-parse", "main")
    assert git(fresh.remote, "rev-parse", f"refs/heads/{RECORDS_BRANCH}") == git(fresh.repo, "rev-parse", f"refs/heads/{RECORDS_BRANCH}")


# ------------------------------------------------------------- the order (item 2)

@pytest.mark.req("FR-175", "IR-029")
def test_the_rule_of_main_waits_until_the_gate_workflows_are_on_main_and_have_run_once(fresh):
    missing = ["the protection rule of main is missing"]
    clone, baseline = set_up_clone(), set_up_baseline(protection=missing)
    assert by_id(steps_of(clone, baseline, {}, {}))["github protection main"].state == "to do"
    not_run = set_up_baseline(protection=missing, runs=["approval-gate has not run yet in the repository"])
    step = by_id(steps_of(clone, not_run, {}, {}))["github protection main"]
    assert step.waiting and not step.open and step.state == "waiting"
    assert step.diagnosis.startswith("waits: approval-gate has not run yet") and "factory-recheck" in step.diagnosis
    files = {**clone.files, SHIPPED[0]: (project_init.MISSING, project_init.MISSING)}
    step = by_id(steps_of(set_up_clone(files=files), baseline, {}, {}))["github protection main"]
    assert step.waiting and "1 shipped files are not on main yet" in step.diagnosis
    unread = by_id(steps_of(clone, set_up_baseline(protection=missing, runs="unavailable: HTTP 500"), {}, {}))["github protection main"]
    assert unread.waiting and "could not be read" in unread.diagnosis
    assert by_id(steps_of(clone, set_up_baseline(runs=["verify-trusted has not run yet"]), {}, {}))["github protection main"].state == "ok"

    fresh.answers += [True, True, False]                                           # the files are published; nothing has run
    fresh.github.run_counts = {"verify-trusted.yml": 0, "approval-gate.yml": 0}
    answer = fresh.factory("init", "--agent", "test")
    assert answer.code == 0 and steps_shown(answer)["github protection main"] == "waiting"
    assert "Result: SETUP INCOMPLETE" in answer.out and not WRITES & set(fresh.github.calls)
    fresh.github.run_counts = {"verify-trusted.yml": 1, "approval-gate.yml": 1}
    assert steps_shown(fresh.factory("init", "--dry-run", "--agent", "test"))["github protection main"] == "to do"


# ------------------------------------------------------------- the records branch (item 3)

def signer_of(repo, ref):
    """The principal Git names for the signature of the commit, against the list of signers of the tree."""
    done = subprocess.run(["git", "-C", str(repo), "-c", "gpg.format=ssh", "-c", f"gpg.ssh.allowedSignersFile={repo / SIGNERS_PATH}",
                           "log", "-1", "--format=%GS", ref], capture_output=True, text=True)
    return done.stdout.strip()


@pytest.mark.req("FR-175", "SR-048")
def test_init_creates_the_records_branch_with_the_recording_key_after_a_confirmation_and_pushes_it(fresh):
    fresh.answers += [True, True, True, False]                                     # the rule of main comes after it: declined here
    answer = fresh.factory("init", "--agent", "test")
    assert answer.code == 0, answer
    assert fresh.questions[-2] == f"Create the branch {RECORDS_BRANCH}, its first commit signed with the recording key {fresh.recording}, and push it? [y/N]"
    head = git(fresh.repo, "rev-parse", f"refs/heads/{RECORDS_BRANCH}")
    assert git(fresh.remote, "rev-parse", f"refs/heads/{RECORDS_BRANCH}") == head
    assert git(fresh.repo, "ls-tree", "--name-only", head) == "README.md" and git(fresh.repo, "rev-list", "--count", head) == "1"
    assert signer_of(fresh.repo, head) == "factory@role-factory" and signer_of(fresh.repo, "main") == "owner@role-human"
    assert steps_shown(answer)["records-branch"] == "ok" and f"created {RECORDS_BRANCH}" in answer.out
    assert not WRITES & set(fresh.github.calls)


@pytest.mark.req("FR-175")
def test_a_records_branch_that_exists_only_here_or_only_on_origin_is_pushed_or_fetched(fresh):
    fresh.answers += [True, True, False]                                           # the files; the records branch declined
    answer = fresh.factory("init", "--agent", "test")
    assert "stopped at the step records-branch" in answer.out and git(fresh.remote, "for-each-ref", "refs/heads/factory-records") == ""
    project_setup.create_records_branch(fresh.repo, fresh.recording)              # made by hand, as the guide of stage A had it
    fresh.answers += [True, False]
    answer = fresh.factory("init", "--agent", "test")
    assert fresh.questions[-2] == f"Push {RECORDS_BRANCH} to origin? [y/N]" and steps_shown(answer)["records-branch"] == "ok"
    head = git(fresh.repo, "rev-parse", f"refs/heads/{RECORDS_BRANCH}")
    assert git(fresh.remote, "rev-parse", f"refs/heads/{RECORDS_BRANCH}") == head

    git(fresh.repo, "branch", "-D", RECORDS_BRANCH)                                 # a second clone of the owner: only origin has it
    fresh.answers += [False]
    answer = fresh.factory("init", "--agent", "test")
    assert fresh.answers == [] and git(fresh.repo, "rev-parse", f"refs/heads/{RECORDS_BRANCH}") == head
    assert f"fetched {RECORDS_BRANCH}" in answer.out and steps_shown(answer)["records-branch"] == "ok"


# ------------------------------------------------------------- publishing (item 1)

@pytest.mark.req("FR-175", "SR-048")
def test_init_commits_exactly_the_files_of_the_factory_signed_with_the_human_key_and_pushes_main_after_a_confirmation(fresh):
    (fresh.repo / "notes.txt").write_bytes(b"unrelated: never committed\n")
    fresh.answers += [True, True, False]
    answer = fresh.factory("init", "--agent", "test")
    assert answer.code == 0, answer
    assert fresh.questions[:2] == [f"Write 14 files into {fresh.repo.resolve()} and stage them? [y/N]", "Push main to origin? [y/N]"]
    assert fresh.questions[2].startswith(f"Create the branch {RECORDS_BRANCH}")
    assert files_of(fresh.repo) == sorted(OWN + SHIPPED) and verified(fresh.repo)
    assert git(fresh.repo, "log", "-1", "--format=%s") == "Set up the factory"
    assert git(fresh.remote, "rev-parse", "refs/heads/main") == git(fresh.repo, "rev-parse", "main")
    assert (fresh.repo / "notes.txt").exists() and "notes.txt" not in git(fresh.repo, "ls-files")
    shown = steps_shown(answer)
    assert all(shown[f"file {path}"] == "ok" for path in OWN + SHIPPED) and shown["commit"] == shown["default-branch"] == "ok"
    assert "committed" in answer.out and f"verified against {SIGNERS_PATH}" in answer.out and "pushed main to origin" in answer.out
    assert "Result: SETUP INCOMPLETE" in answer.out and "stopped at the step records-branch" in answer.out
    assert fresh.answers == []
    assert not WRITES & set(fresh.github.calls), fresh.github.calls
    assert "PRIVATE" not in answer.text and str(fresh.human) in answer.out              # the path is named, the key never read


@pytest.mark.req("FR-175")
def test_a_declined_push_keeps_the_commit_and_the_next_run_asks_only_for_the_push(fresh):
    fresh.answers += [True, False]
    answer = fresh.factory("init", "--agent", "test")
    assert answer.code == 0 and "stopped at the step default-branch: not confirmed" in answer.out and answer.next == "factory init"
    commit = git(fresh.repo, "rev-parse", "main")
    assert git(fresh.remote, "rev-parse", "refs/heads/main") != commit and steps_shown(answer)["default-branch"] == "to do"

    fresh.answers += [True, False]
    again = fresh.factory("init", "--agent", "test")
    assert again.code == 0 and fresh.questions[-2] == "Push main to origin? [y/N]" and fresh.answers == []
    assert git(fresh.repo, "rev-parse", "main") == commit == git(fresh.remote, "rev-parse", "refs/heads/main")


@pytest.mark.req("FR-175", "SR-048")
def test_a_shipped_file_cannot_reach_a_protected_main_through_init(fresh):
    fresh.github.protect()
    answer = fresh.factory("init", "--dry-run", "--agent", "test")
    shown = steps_shown(answer)
    assert answer.code == 1 and "Plan: BLOCKED" in answer.out
    assert all(shown[f"file {path}"] == "BLOCKED" for path in SHIPPED) and all(shown[f"file {path}"] == "to do" for path in OWN)
    assert "exception of ADR-0008, point 5" in answer.out and "ADR-0009, point 3" in answer.out
    assert fresh.tree() == ["README.md"] and not WRITES & set(fresh.github.calls)


class Protected:
    """A project set up as trusscalc, except that the policy file is missing: main is protected, so it goes through ADR-0009."""

    def __init__(self, tmp_path, monkeypatch, capsys):
        self.made = CliProject(tmp_path, monkeypatch, capsys)
        self.project, self.github, self.remote = self.made.project, self.made.github, self.made.remote
        self.answers, self.questions = [], []
        monkeypatch.setattr(commands, "confirm", self.confirm, raising=False)
        for name, value in (("GIT_AUTHOR_NAME", "owner"), ("GIT_COMMITTER_NAME", "owner"),
                            ("GIT_AUTHOR_EMAIL", "owner@example.invalid"), ("GIT_COMMITTER_EMAIL", "owner@example.invalid")):
            monkeypatch.setenv(name, value)

    def confirm(self, out, question):
        self.questions.append(question)
        return self.answers.pop(0)

    def factory(self, *arguments):
        return self.made.factory(*arguments)

    def merge_on_github(self):
        """The owner merged the pull request: origin's main is at the owner branch, the pull request is closed."""
        commit = self.project.git("rev-parse", f"refs/heads/{OWNER_BRANCH}")
        subprocess.run(["git", "-C", str(self.remote), "update-ref", "refs/heads/main", commit], check=True)
        for pull in self.github.pulls:
            pull["state"] = "closed"
        self.project.git("pull", "--quiet", "--ff-only", "origin", "main")


@pytest.fixture
def protected(tmp_path, monkeypatch, capsys):
    return Protected(tmp_path, monkeypatch, capsys)


@pytest.mark.req("FR-175", "SR-048")
def test_on_a_protected_main_the_files_go_through_an_owner_branch_and_a_pull_request(protected):
    repo = protected.project.repo
    before = protected.project.git("rev-parse", "main")
    protected.answers += [True, True, True]
    answer = protected.factory("init")
    assert answer.code == 0, answer
    assert protected.questions == [f"Write 1 files into {repo.resolve()} and stage them? [y/N]", f"Push {OWNER_BRANCH} to origin? [y/N]",
                                   f"Open a pull request for {OWNER_BRANCH} on GitHub? [y/N]"]
    assert protected.project.git("symbolic-ref", "--short", "HEAD") == "main" and protected.project.git("rev-parse", "main") == before
    owner_commit = protected.project.git("rev-parse", OWNER_BRANCH)
    assert files_of(repo, owner_commit) == [POLICY_PATH] and verified(repo, owner_commit)
    assert subprocess.run(["git", "-C", str(protected.remote), "rev-parse", f"refs/heads/{OWNER_BRANCH}"],
                          capture_output=True, text=True).stdout.strip() == owner_commit
    pulls = [p for p in protected.github.pulls if p["head"]["ref"] == OWNER_BRANCH]
    assert len(pulls) == 1 and pulls[0]["base"]["ref"] == "main" and f"`{POLICY_PATH}`" in pulls[0]["body"]
    assert set(protected.github.calls) & WRITES == {"create_pull_request"}
    shown = steps_shown(answer)
    assert shown[f"file {POLICY_PATH}"] == "waiting" and shown["publish"] == "waiting" and shown["commit"] == "ok"
    assert f"in pull request #{pulls[0]['number']}" in answer.out and "Result: SETUP INCOMPLETE" in answer.out
    merge = f"factory merge owner {pulls[0]['number']}"
    assert answer.next.splitlines() == [f"publish: {merge}, then git switch main and git pull",
                                        *(f"  {shell.name()}: {command}" for command in (merge, "git switch main", "git pull"))]
    assert not (repo / POLICY_PATH).exists()                                      # main lacks it until the merge

    again = protected.factory("init")                                             # nothing to do while the pull request is open
    assert again.code == 0 and protected.answers == [] and steps_shown(again)["publish"] == "waiting"

    protected.merge_on_github()
    done = protected.factory("init")
    assert done.code == 0 and "Result: READY" in done.out and (repo / POLICY_PATH).exists()
    assert "publish" not in steps_shown(done) and steps_shown(done)[f"file {POLICY_PATH}"] == "ok"


@pytest.mark.req("FR-175")
def test_a_publish_that_stopped_before_the_pull_request_continues_there(protected):
    protected.answers += [True, True, False]
    answer = protected.factory("init")
    assert answer.code == 0 and "stopped at the step publish" in answer.out
    assert protected.project.git("symbolic-ref", "--short", "HEAD") == OWNER_BRANCH   # left where it stopped
    assert "create_pull_request" not in protected.github.calls

    protected.answers += [True]
    again = protected.factory("init")
    assert again.code == 0 and protected.questions[-1].startswith("Open a pull request")
    assert steps_shown(again)["publish"] == "waiting" and protected.project.git("symbolic-ref", "--short", "HEAD") == "main"
    assert protected.github.calls.count("create_pull_request") == 1


@pytest.mark.req("FR-175")
def test_the_plan_names_each_state_of_the_owner_branch():
    files = dict(set_up_clone().files)
    files[POLICY_PATH] = (project_init.PRESENT, project_init.MISSING)
    protected = set_up_baseline(protected=True)
    steps = by_id(steps_of(set_up_clone(files=files), protected, {}, {}))
    assert steps["commit"].open and OWNER_BRANCH in steps["commit"].work and steps["publish"].waiting
    assert project_init.Plan("owner/trusscalc", tuple(steps.values()), {}).result == INCOMPLETE

    on_branch = set_up_clone(files=files, head_branch=OWNER_BRANCH, head_commit="b" * 40, owner_ahead=1)
    steps = by_id(steps_of(on_branch, protected, {}, {}))
    assert steps["default-branch"].state == "ok" and steps["commit"].state == "ok"
    assert steps["publish"].open and steps["publish"].work == f"push {OWNER_BRANCH} and open a pull request"
    steps = by_id(steps_of(set_up_clone(files=files, head_branch=OWNER_BRANCH, head_commit="b" * 40, owner_ahead=1, remote_owner="b" * 40),
                           protected, {}, {}))
    assert steps["publish"].work == f"open a pull request for {OWNER_BRANCH}"

    opened = set_up_baseline(protected=True, publish={"number": 9})
    steps = by_id(steps_of(set_up_clone(files={**files, POLICY_PATH: (project_init.MISSING, project_init.MISSING)}), opened, {}, {}))
    assert steps[f"file {POLICY_PATH}"].waiting and "pull request #9" in steps[f"file {POLICY_PATH}"].observed
    assert steps["publish"].waiting and "factory merge owner 9" in steps["publish"].diagnosis

    unknown = set_up_baseline(protected="unavailable: no answer")
    assert by_id(steps_of(set_up_clone(files=files), unknown, {}, {}))["commit"].blocked
    behind = by_id(steps_of(set_up_clone(local_main="a" * 40, remote_main="c" * 40, main_ahead=None, main_behind=True), set_up_baseline(), {}, {}))
    assert behind["default-branch"].blocked and "git pull --ff-only origin main" in behind["default-branch"].diagnosis
