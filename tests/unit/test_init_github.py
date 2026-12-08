"""Tests of `factory init`, the GitHub part (RC-010: FR-175, IR-029, SR-048): publishing, the order, the records
branch, the baseline, the verification by reading back, and the resume of an interrupted run.

Temporary repositories, throwaway keys without a passphrase and the fake of
GitHub only. Nothing reaches a network; the owner's login, keys and
configuration are never used.
"""

import subprocess

import pytest

from factory import project_init, project_setup
from factory.cli import commands
from factory.project_init import BLOCKED, INCOMPLETE, READY, Baseline, steps_of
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


# ------------------------------------------------------------- the order (item 2)

@pytest.mark.req("FR-175", "IR-029")
def test_the_rule_of_main_waits_until_the_gate_workflows_are_on_main_and_have_run_once(fresh):
    missing = ["the protection rule of main is missing"]
    clone, baseline = set_up_clone(), set_up_baseline(protection=missing)
    assert by_id(steps_of(clone, baseline, {}, {}))["github protection main"].state == "next run"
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
    assert steps_shown(fresh.factory("init", "--dry-run", "--agent", "test"))["github protection main"] == "next run"


# ------------------------------------------------------------- the records branch (item 3)

def signer_of(repo, ref):
    """The principal Git names for the signature of the commit, against the list of signers of the tree."""
    done = subprocess.run(["git", "-C", str(repo), "-c", "gpg.format=ssh", "-c", f"gpg.ssh.allowedSignersFile={repo / SIGNERS_PATH}",
                           "log", "-1", "--format=%GS", ref], capture_output=True, text=True)
    return done.stdout.strip()


@pytest.mark.req("FR-175", "SR-048")
def test_init_creates_the_records_branch_with_the_recording_key_after_a_confirmation_and_pushes_it(fresh):
    fresh.answers += [True, True, True]
    answer = fresh.factory("init", "--agent", "test")
    assert answer.code == 0, answer
    assert fresh.questions[-1] == f"Create the branch {RECORDS_BRANCH}, its first commit signed with the recording key {fresh.recording}, and push it? [y/N]"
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
    fresh.answers += [True]
    answer = fresh.factory("init", "--agent", "test")
    assert fresh.questions[-1] == f"Push {RECORDS_BRANCH} to origin? [y/N]" and steps_shown(answer)["records-branch"] == "ok"
    head = git(fresh.repo, "rev-parse", f"refs/heads/{RECORDS_BRANCH}")
    assert git(fresh.remote, "rev-parse", f"refs/heads/{RECORDS_BRANCH}") == head

    git(fresh.repo, "branch", "-D", RECORDS_BRANCH)                                 # a second clone of the owner: only origin has it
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
    assert fresh.questions[:2] == [f"Write 11 files into {fresh.repo.resolve()} and stage them? [y/N]", "Push main to origin? [y/N]"]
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
    assert answer.next == f"publish: factory merge owner {pulls[0]['number']}; then git switch main and git pull"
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
