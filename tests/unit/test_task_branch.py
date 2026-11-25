"""Tests of the task branch (src/factory/task_branch.py) and of how a completed run is finished (runs.py).

A bare repository is the remote. Packages are built in a scratch clone and
handed to the test adapter, which returns them from `collect`.
"""

import random
import string
import subprocess
import sys
import textwrap
from pathlib import Path

import pytest
import yaml

from factory.adapters import AgentAdapter, FakeClock, get_adapter
from factory.package_check import Accepted, check_package_tree
from factory.runs import RunController, StartedRun
from factory.status import read_task
from factory.task_branch import BaseMoved, BranchExists, TaskBranchError, branch_name, write_task_branch
from helpers.packages import GITLEAKS_INSTALLED, add_remote, build_package, remote_refs, scanner
from helpers.records_project import fixture
from helpers.task_project import SOURCE_FILE, TASK, TEST_FILE, TaskProject
from test_package_check import install_hooks

NEW_FILE = "src/trusscalc/members.py"
HONEST = {SOURCE_FILE: b"def forces():\n    return [0.0, 1.0, -1.0]\n", NEW_FILE: b"MEMBERS = 3\n"}
RUN = "RUN-20261124T201503Z-3f9a0c"


class PackageAdapter(AgentAdapter):
    """The test adapter, with a package built for each run at its start: the files the "agent" changed."""

    def __init__(self, project, clock, files):
        self.inner = get_adapter("test", clock=clock)
        self.project, self.files = project, files
        self.describe, self.status = self.inner.describe, self.inner.status
        self.terminate, self.collect = self.inner.terminate, self.inner.collect

    def start(self, work_order):
        package = build_package(self.project, work_order["run"], work_order["base_commit"], self.files)
        self.inner.set_scenario(work_order["run"], "success", package)
        return self.inner.start(work_order)

    describe = status = terminate = collect = None      # replaced per instance in __init__


class Factory:
    def __init__(self, tmp_path, files=None):
        self.project = TaskProject(tmp_path)
        self.remote = add_remote(self.project)
        self.clock = FakeClock()
        self.adapter = PackageAdapter(self.project, self.clock, files or HONEST)
        self.controller = RunController(self.project.repo, self.project.records, self.adapter,
                                        self.project.factory, self.clock, scan=scanner())

    def run_to_its_end(self):
        """Approve, start, let the run end. Returns the started run; `advance` is left to the test."""
        self.project.approve()
        started = self.controller.start_task(TASK, self.project.main)
        assert isinstance(started, StartedRun), started
        self.clock.advance(1)
        return started

    def kinds(self):
        return [r.kind for r in self.project.read() if r.kind != "approval"]

    def task_branches(self):
        return {ref: commit for ref, commit in remote_refs(self.remote).items() if ref.startswith("refs/heads/factory/")}


@pytest.fixture
def factory(tmp_path):
    return Factory(tmp_path)


def accepted_package(project):
    """A work order and an accepted package for it, for the tests of write_task_branch alone."""
    order = yaml.safe_load(fixture("workorder.yaml"))
    order.update(run=RUN, task=TASK, base_commit=project.main)
    package = build_package(project, RUN, project.main, HONEST)
    accepted = check_package_tree(project.repo, order, read_task(project.repo, project.main, TASK), package, scan=scanner())
    assert isinstance(accepted, Accepted), accepted
    return order, accepted


def signer_of(project, commit):
    signers = project.tmp / "trusted-signers"
    signers.write_bytes(project.signers)
    result = subprocess.run(["git", "-C", str(project.repo), "-c", "gpg.format=ssh",
                             "-c", f"gpg.ssh.allowedSignersFile={signers}", "verify-commit", commit],
                            capture_output=True, text=True)
    return result.returncode, result.stderr


# ------------------------------------------------------------------- FR-061

@pytest.mark.req("FR-061", "SR-007")
def test_completed_run_gives_a_task_branch_with_one_signed_commit_on_top_of_the_base(factory):
    main_before = factory.project.main
    remote_before = remote_refs(factory.remote)
    started = factory.run_to_its_end()
    step = factory.controller.advance(started.run_id)

    branch = f"factory/{TASK}/{started.run_id}"
    assert step.branch == branch
    assert factory.task_branches().keys() == {f"refs/heads/{branch}"}
    commit = factory.task_branches()[f"refs/heads/{branch}"]
    in_remote = lambda *args: subprocess.run(["git", "-C", str(factory.remote), *args], capture_output=True, text=True).stdout.strip()
    assert in_remote("rev-list", "--count", f"{main_before}..{commit}") == "1"      # exactly one commit
    assert in_remote("rev-parse", f"{commit}^") == main_before                      # on top of the base
    assert in_remote("diff-tree", "-r", "--name-only", "--no-commit-id", commit).split() == [SOURCE_FILE, NEW_FILE]
    message = in_remote("log", "-1", "--format=%B", commit)
    assert TASK in message and started.run_id in message and started.work_order_id in message

    code, output = signer_of(factory.project, commit)                               # signed with the recording key
    assert code == 0 and 'Good "git" signature for factory@role-factory' in output

    # the default branch is unchanged, here and on the remote
    assert factory.project.main == main_before
    assert remote_refs(factory.remote)["refs/heads/main"] == remote_before["refs/heads/main"] == main_before

    (run,) = factory.project.of_kind("run")
    assert (run.data["outcome"], run.data["implementation_commit"]) == ("completed", commit)
    assert run.data["package"]["files"] == [SOURCE_FILE, NEW_FILE]
    assert factory.kinds() == ["workorder", "run"]


@pytest.mark.req("FR-062")
def test_test_file_added_by_the_agent_is_accepted_and_creates_no_blocker(tmp_path):
    extra = "src/trusscalc/test_forces_extra.py"
    factory = Factory(tmp_path, files={**HONEST, extra: b"def test_extra():\n    assert True\n"})
    started = factory.run_to_its_end()
    step = factory.controller.advance(started.run_id)
    assert step.branch and factory.kinds() == ["workorder", "run"]                  # completed, and no blocker
    (run,) = factory.project.of_kind("run")
    assert run.data["outcome"] == "completed" and extra in run.data["package"]["files"]
    assert factory.controller.open_blockers() == []
    assert not any(r.kind == "evidence" for r in factory.project.read())            # it counts as no evidence


# ---------------------------------------------------------- rejected packages

@pytest.mark.req("SR-020", "SR-007")
@pytest.mark.parametrize("files,word", [
    ({**HONEST, TEST_FILE: b"def test_forces():\n    assert True\n"}, "protected"),
    ({**HONEST, ".github/workflows/verify-trusted.yml": b"name: changed\n"}, "protected"),
    ({**HONEST, "docs/notes.md": b"notes\n"}, "outside the allowed paths"),
], ids=["acceptance test", "workflow", "outside"])
def test_rejected_package_ends_the_run_failed_with_a_blocker_and_writes_no_branch(tmp_path, files, word):
    factory = Factory(tmp_path, files=files)
    local_before = factory.project.git("for-each-ref", "refs/heads/main", "refs/heads/factory", "refs/remotes")
    remote_before = remote_refs(factory.remote)
    started = factory.run_to_its_end()
    step = factory.controller.advance(started.run_id)

    assert step.branch is None
    assert factory.kinds() == ["workorder", "run", "blocker"]
    (run,) = factory.project.of_kind("run")
    assert (run.data["outcome"], run.data["reason"]["code"]) == ("failed", "package_rejected")
    assert word in run.data["reason"]["text"]
    assert (run.data["package"], run.data["implementation_commit"]) == ("none", "none")
    (blocker,) = factory.project.of_kind("blocker")
    assert blocker.data["reason"]["code"] == "package_rejected" and word in blocker.data["reason"]["text"]
    assert blocker.data["event"] == {"kind": "run_ended", "ref": started.run_id}
    # SR-007: the package reached no Git command that writes a reference, here or on the remote
    assert remote_refs(factory.remote) == remote_before
    assert factory.project.git("for-each-ref", "refs/heads/main", "refs/heads/factory", "refs/remotes") == local_before
    assert len(factory.project.git("worktree", "list").splitlines()) == 1


@pytest.mark.req("SR-007")
def test_package_that_collect_refused_ends_the_run_failed_package_rejected(tmp_path):
    factory = Factory(tmp_path)
    factory.adapter.start = lambda order: (factory.adapter.inner.set_scenario(order["run"], "wrong_manifest"),
                                           factory.adapter.inner.start(order))[1]
    started = factory.run_to_its_end()
    factory.controller.advance(started.run_id)
    (run,) = factory.project.of_kind("run")
    assert (run.data["outcome"], run.data["reason"]["code"]) == ("failed", "package_rejected")
    assert "manifest names the run" in run.data["reason"]["text"]
    assert factory.task_branches() == {}


@pytest.mark.req("SR-001")
@pytest.mark.skipif(not GITLEAKS_INSTALLED, reason="Gitleaks is not installed; it is part of the devcontainer")
def test_package_with_a_secret_pattern_is_rejected_before_any_commit(tmp_path):
    """GC-08. The token pattern is made at test time, so that no such string is in the repository."""
    secret = "ghp_" + "".join(random.SystemRandom().choices(string.ascii_letters + string.digits, k=36))
    factory = Factory(tmp_path, files={NEW_FILE: f"GITHUB_TOKEN = \"{secret}\"\n".encode()})
    factory.controller.scan = RunController(factory.project.repo, factory.project.records, factory.adapter,
                                            factory.project.factory).scan           # the real scanner, the default
    objects_before = factory.project.git("count-objects", "-v")
    started = factory.run_to_its_end()
    refs_before = (factory.project.git("for-each-ref", "refs/heads/factory"), factory.task_branches())
    factory.controller.advance(started.run_id)

    (run,) = factory.project.of_kind("run")
    assert (run.data["outcome"], run.data["reason"]["code"]) == ("failed", "package_rejected")
    (blocker,) = factory.project.of_kind("blocker")
    assert blocker.data["reason"]["code"] == "package_rejected" and "secret" in blocker.data["reason"]["text"]
    assert (factory.project.git("for-each-ref", "refs/heads/factory"), factory.task_branches()) == refs_before == ("", {})
    for record in factory.project.read():                                           # the secret is in no record
        assert secret not in factory.project.git("show", f"{record.commit}:{record.path}")
    assert objects_before                                                           # (the repository was readable)
    assert subprocess.run(["git", "-C", str(factory.project.repo), "grep", "-q", secret, "--", "."]
                          + [r for r in factory.project.git("for-each-ref", "--format=%(refname)").split()],
                          capture_output=True).returncode != 0                      # and in no commit of any reference


# ----------------------------------------------------------------- base moved

@pytest.mark.req("FR-061", "FR-066")
@pytest.mark.parametrize("where", ["local", "remote"])
def test_moved_default_branch_gives_base_moved_and_no_task_branch(factory, where):
    started = factory.run_to_its_end()
    if where == "local":
        factory.project.commit("main", {"README.md": b"changed by the owner\n"})
    else:
        other = factory.project.commit("main", {"README.md": b"changed elsewhere\n"}, move=False)
        factory.project.git("push", "--quiet", "origin", f"{other}:refs/heads/main")
    step = factory.controller.advance(started.run_id)

    assert step.branch is None and factory.task_branches() == {}
    assert factory.project.git("for-each-ref", "refs/heads/factory") == ""
    (run,) = factory.project.of_kind("run")
    assert (run.data["outcome"], run.data["reason"]["code"]) == ("failed", "package_rejected")
    assert "default branch" in run.data["reason"]["text"]
    (blocker,) = factory.project.of_kind("blocker")
    assert blocker.data["reason"]["code"] == "base_moved"
    assert blocker.data["event"] == {"kind": "base_moved", "ref": started.run_id}
    assert blocker.data["affects"] == {"task": TASK, "run": started.run_id}


# ------------------------------------------- a task branch that exists already

def pushed_before(factory, started):
    """The state after an earlier `advance` that pushed the task branch and then failed to write the run record."""
    (order,) = factory.project.of_kind("workorder")
    package = factory.adapter.collect(started.run_id).package
    accepted = check_package_tree(factory.project.repo, order.data, read_task(factory.project.repo, factory.project.main, TASK),
                                  package, scan=scanner())
    return write_task_branch(factory.project.repo, "origin", order.data, accepted, factory.project.factory)


@pytest.mark.req("FR-061")
def test_advance_takes_up_its_own_task_branch_after_an_interrupted_call(factory):
    started = factory.run_to_its_end()
    commit = pushed_before(factory, started)
    step = factory.controller.advance(started.run_id)
    assert step.branch == f"factory/{TASK}/{started.run_id}"
    (run,) = factory.project.of_kind("run")
    assert (run.data["outcome"], run.data["implementation_commit"]) == ("completed", commit)
    assert factory.task_branches() == {f"refs/heads/{step.branch}": commit}


@pytest.mark.req("FR-061", "FR-066")
@pytest.mark.parametrize("where,word", [
    ("remote only", "only on the remote"),
    ("local only", "with another content"),
    ("local ours, remote missing", "locally, but not on the remote"),
    ("local ours, remote differs", "on the remote with another head"),
])
def test_foreign_task_branch_gives_a_blocker_once_and_is_never_overwritten(factory, where, word):
    started = factory.run_to_its_end()
    branch = f"refs/heads/factory/{TASK}/{started.run_id}"
    main = factory.project.main
    if where == "remote only":
        factory.project.git("push", "--quiet", "origin", f"{main}:{branch}")
    elif where == "local only":
        factory.project.git("update-ref", branch, main)
    else:
        pushed_before(factory, started)
        subprocess.run(["git", "-C", str(factory.remote), "update-ref"] +
                       (["-d", branch] if where.endswith("missing") else [branch, main]), check=True)
    before = (factory.task_branches(), factory.project.git("for-each-ref", "refs/heads/factory"))

    step = factory.controller.advance(started.run_id)
    assert step.branch is None
    (run,) = factory.project.of_kind("run")
    assert (run.data["outcome"], run.data["reason"]["code"]) == ("failed", "package_rejected")
    assert word in run.data["reason"]["text"] and "not overwritten" in run.data["reason"]["text"]
    (blocker,) = factory.project.of_kind("blocker")
    assert blocker.data["reason"]["code"] == "package_rejected"
    assert (factory.task_branches(), factory.project.git("for-each-ref", "refs/heads/factory")) == before

    for _ in range(2):                                          # asked again: no exception, and nothing more
        assert factory.controller.advance(started.run_id).action.startswith("nothing")
    assert factory.kinds() == ["workorder", "run", "blocker"]


# ------------------------------------------------------ write_task_branch alone

@pytest.mark.req("FR-061")
def test_write_task_branch_refuses_an_existing_branch_and_does_not_overwrite_it(tmp_path):
    project = TaskProject(tmp_path)
    remote = add_remote(project)
    order, accepted = accepted_package(project)
    commit = write_task_branch(project.repo, "origin", order, accepted, project.factory)
    branch = f"refs/heads/{branch_name(order)}"
    assert remote_refs(remote)[branch] == commit == project.git("rev-parse", branch)

    with pytest.raises(BranchExists):
        write_task_branch(project.repo, "origin", order, accepted, project.factory)
    project.git("update-ref", "-d", branch)                     # also when only the remote has it
    with pytest.raises(BranchExists, match="on origin"):
        write_task_branch(project.repo, "origin", order, accepted, project.factory)
    assert remote_refs(remote)[branch] == commit
    assert project.git("for-each-ref", "refs/heads/factory") == ""


@pytest.mark.req("FR-061")
def test_write_task_branch_raises_base_moved_and_leaves_nothing_behind(tmp_path):
    project = TaskProject(tmp_path)
    remote = add_remote(project)
    order, accepted = accepted_package(project)
    before = remote_refs(remote)
    project.commit("main", {"README.md": b"changed by the owner\n"})
    with pytest.raises(BaseMoved) as info:
        write_task_branch(project.repo, "origin", order, accepted, project.factory)
    assert info.value.expected == order["base_commit"] and info.value.found == project.main
    assert remote_refs(remote) == before
    assert project.git("for-each-ref", "refs/heads/factory") == ""


@pytest.mark.req("FR-061")
def test_write_task_branch_refuses_a_name_that_is_not_a_task_branch(tmp_path):
    project = TaskProject(tmp_path)
    add_remote(project)
    order, accepted = accepted_package(project)
    for change in ({"task": "TASK-1"}, {"run": "RUN-1"}, {"task": "../main"}, {"run": "RUN-20261124T201503Z-3f9a0c/../x"}):
        with pytest.raises(TaskBranchError, match="well-formed"):
            write_task_branch(project.repo, "origin", {**order, **change}, accepted, project.factory)


@pytest.mark.req("SR-007")
def test_failed_push_leaves_no_local_branch(tmp_path):
    project = TaskProject(tmp_path)
    remote = add_remote(project)
    order, accepted = accepted_package(project)
    hook = remote / "hooks" / "pre-receive"                     # the remote refuses the push, as push protection would
    hook.write_text("#!/bin/sh\necho refused by the remote >&2\nexit 1\n", newline="\n")
    hook.chmod(0o755)
    with pytest.raises(TaskBranchError, match="refused"):
        write_task_branch(project.repo, "origin", order, accepted, project.factory)
    assert project.git("for-each-ref", "refs/heads/factory") == ""
    assert not any(ref.startswith("refs/heads/factory/") for ref in remote_refs(remote))


@pytest.mark.req("SR-007")
def test_hooks_of_the_project_repository_do_not_run_during_commit_and_push(tmp_path):
    project = TaskProject(tmp_path)
    remote = add_remote(project)
    order, accepted = accepted_package(project)
    marker = install_hooks(project)
    commit = write_task_branch(project.repo, "origin", order, accepted, project.factory)
    assert remote_refs(remote)[f"refs/heads/{branch_name(order)}"] == commit
    assert not marker.exists()
    project.git("update-ref", "refs/test/probe", commit)        # and the hooks do work here
    assert marker.exists()


@pytest.mark.req("SR-007")
def test_commit_is_not_made_with_the_configuration_of_the_user(tmp_path, monkeypatch):
    """A global configuration that would sign with another key, or not at all, has no effect on the commit."""
    project = TaskProject(tmp_path)
    add_remote(project)
    order, accepted = accepted_package(project)
    config = tmp_path / "user-gitconfig"
    config.write_text(f"[user]\n\tsigningkey = {project.stranger.as_posix()}\n\tname = Somebody\n[commit]\n\tgpgsign = false\n",
                      newline="\n")
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", str(config))
    commit = write_task_branch(project.repo, "origin", order, accepted, project.factory)
    monkeypatch.delenv("GIT_CONFIG_GLOBAL")
    code, output = signer_of(project, commit)
    assert code == 0 and "factory@role-factory" in output
    assert project.git("log", "-1", "--format=%an <%ae>", commit) == "factory <factory@role-factory>"


# ------------------------------------------------------------------ python -O

@pytest.mark.support
def test_advance_refuses_an_unexpected_status_also_under_python_O():
    """An `assert` would be removed by `python -O`; the check must hold all the same."""
    script = textwrap.dedent('''
        import sys
        from factory.records_branch import Record
        from factory.runs import RunController, UnexpectedStatus

        RUN = "RUN-20261124T201503Z-3f9a0c"

        class Records:
            def read_records(self):
                data = {"run": RUN, "task": "TASK-0001", "id": "WO-20261124T201503Z-3f9a0c",
                        "limits": {"time_minutes": 20, "turns": 30}}
                return [Record("workorder", data["id"], "workorders/x.yaml", "0" * 40, "factory@role-factory", data)]

        class Adapter:
            def status(self, run_id):
                return "ended"                    # not a status of the contract
            def collect(self, run_id):
                print("COLLECT WAS CALLED")
                raise SystemExit(3)

        controller = RunController(".", Records(), Adapter(), "no-key")
        try:
            controller.advance(RUN)
        except UnexpectedStatus:
            print("refused, optimize =", sys.flags.optimize)
            raise SystemExit(0)
        raise SystemExit(4)
    ''')
    result = subprocess.run([sys.executable, "-O", "-c", script], capture_output=True, text=True,
                            cwd=Path(__file__).resolve().parents[2])
    assert result.returncode == 0, result.stdout + result.stderr
    assert result.stdout.strip() == "refused, optimize = 1"
