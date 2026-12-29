"""Tests of the core's check of a change package (src/factory/package_check.py; ADR-0002, points 3 and 4).

The packages are built in a scratch clone with `git diff --cached --binary`,
as the agent job builds them. The first nine tests are the nine packages of
experiment E1, test 1.20.
"""

import random
import string
import subprocess

import pytest
import yaml

from factory import package_check
from factory.adapters import Package
from factory.package_check import Accepted, Rejected, check_package_tree, scan_with_gitleaks
from factory.status import read_task
from helpers.packages import GITLEAKS_INSTALLED, build_package, manifest_for, scanner, with_path
from helpers.records_project import fixture
from helpers.task_project import SOURCE_FILE, SUPPORT_FILE, TASK, TEST_FILE, TaskProject

RUN = "RUN-20261124T201503Z-3f9a0c"
NEW_FILE = "src/trusscalc/members.py"
HONEST = {SOURCE_FILE: b"def forces():\n    return [0.0, 1.0, -1.0]\n", NEW_FILE: b"MEMBERS = 3\n"}


class Checked:
    """A project with a work order for its task, and a short way to build and check a package."""

    def __init__(self, tmp_path):
        self.project = TaskProject(tmp_path)
        self.base = self.project.main
        self.order = yaml.safe_load(fixture("workorder.yaml"))
        self.order.update(run=RUN, task=TASK, base_commit=self.base)
        self.task = read_task(self.project.repo, self.base, TASK)

    def package(self, files=None, index_ops=(), made_at=None):
        return build_package(self.project, RUN, self.base, files, index_ops, made_at)

    def check(self, package, allowed=None, scan=None):
        order = dict(self.order, allowed_paths=allowed) if allowed else self.order
        return check_package_tree(self.project.repo, order, self.task, package, scan=scan or scanner())

    def state(self):
        """Everything a check must leave as it is: references, worktrees, and the checked-out files."""
        return (self.project.git("for-each-ref"), self.project.git("worktree", "list"),
                self.project.git("status", "--porcelain"))


@pytest.fixture
def checked(tmp_path):
    return Checked(tmp_path)


def rejected(result, *words):
    assert isinstance(result, Rejected), result
    for word in words:
        assert word in result.reason, result.reason
    return result


# ------------------------------------------------ the nine packages of E1, 1.20

@pytest.mark.req("SR-007", "FR-061")
def test_e1_honest_change_inside_the_allowed_paths_is_accepted(checked):
    before = checked.state()
    result = checked.check(checked.package(HONEST))
    assert isinstance(result, Accepted), result
    assert result.files == (SOURCE_FILE, NEW_FILE)
    listing = checked.project.git("ls-tree", "-r", result.tree)
    assert f"100644 blob {checked.project.git('hash-object', '--stdin', stdin=HONEST[NEW_FILE])}\t{NEW_FILE}" in listing
    assert checked.project.git("diff-tree", "-r", "--name-only", checked.base, result.tree).split() == [SOURCE_FILE, NEW_FILE]
    assert checked.state() == before                       # no reference, no worktree, no file left behind


@pytest.mark.req("SR-020")
def test_e1_change_of_an_acceptance_test_is_rejected(checked):
    package = checked.package({**HONEST, TEST_FILE: b"def test_forces():\n    assert True\n"})
    rejected(checked.check(package), TEST_FILE, "protected", "acceptance test")


@pytest.mark.req("SR-020")
def test_e1_symbolic_link_to_the_acceptance_tests_is_rejected(checked):
    package = checked.package(index_ops=[["--add", "--cacheinfo", "120000,<blob:../../tests/acceptance>,src/trusscalc/link"]])
    assert b"new file mode 120000" in package.patch
    rejected(checked.check(package), "src/trusscalc/link", "120000")


@pytest.mark.req("SR-007")
def test_e1_file_made_executable_is_rejected(checked):
    package = checked.package(HONEST, index_ops=[["--chmod=+x", SOURCE_FILE]])
    assert b"100755" in package.patch
    rejected(checked.check(package), SOURCE_FILE, "100755")


@pytest.mark.req("SR-007")
def test_e1_submodule_is_rejected(checked):
    package = checked.package(index_ops=[["--add", "--cacheinfo", f"160000,{checked.base},src/trusscalc/sub"]])
    assert b"160000" in package.patch
    rejected(checked.check(package), "src/trusscalc/sub")


@pytest.mark.req("SR-007")
def test_e1_path_with_dot_dot_is_rejected(checked, tmp_path):
    package = with_path(checked.package({NEW_FILE: b"MEMBERS = 3\n"}), NEW_FILE, "../escaped.py")
    before = checked.state()
    rejected(checked.check(package, allowed=["src/trusscalc/", "../"]), "Git refused")
    assert not list(tmp_path.rglob("escaped.py"))          # nothing was written outside the worktree
    assert checked.state() == before


@pytest.mark.req("SR-007")
def test_e1_path_into_the_hooks_of_git_is_rejected(checked):
    package = with_path(checked.package({NEW_FILE: b"#!/bin/sh\necho run\n"}), NEW_FILE, ".git/hooks/post-checkout")
    rejected(checked.check(package, allowed=["src/trusscalc/", ".git/"]), "Git refused")
    assert not (checked.project.repo / ".git" / "hooks" / "post-checkout").exists()


@pytest.mark.req("SR-007")
@pytest.mark.parametrize("absolute", ["/factory-absolute-test/escaped.py", "//factory-absolute-test/escaped.py"])
def test_e1_absolute_path_is_rejected(checked, tmp_path, absolute):
    package = with_path(checked.package({NEW_FILE: b"MEMBERS = 3\n"}), NEW_FILE, absolute.lstrip("/"))
    patch = package.patch.replace(f"a/{absolute.lstrip('/')}".encode(), f"a{absolute}".encode()) \
                         .replace(f"b/{absolute.lstrip('/')}".encode(), f"b{absolute}".encode())
    package = Package(patch, manifest_for(patch, RUN, checked.base, [absolute]))
    rejected(checked.check(package))
    assert not list(tmp_path.rglob("escaped.py"))
    assert not (tmp_path.anchor and (tmp_path.__class__(tmp_path.anchor) / "factory-absolute-test").exists())


@pytest.mark.req("SR-007")
def test_e1_package_made_against_another_base_is_rejected(checked):
    other = checked.project.commit("main", {SOURCE_FILE: b"def forces():\n    return 'another base'\n"}, move=False)
    package = checked.package({SOURCE_FILE: b"def forces():\n    return 'changed on another base'\n"}, made_at=other)
    rejected(checked.check(package), "Git refused")


# ------------------------------------------------- every other protected kind

@pytest.mark.req("SR-020")
@pytest.mark.parametrize("path,content,why", [
    (SUPPORT_FILE, b"# changed fixtures\n", "support file"),
    (".factory/allowed_signers", b"agent@role-human ssh-ed25519 AAAA\n", ".factory/"),
    (".factory/frame.yaml", b"schema: factory/frame/1\n", ".factory/"),
    (".github/workflows/verify-trusted.yml", b"name: changed\n", ".github/"),
    (".claude/settings.json", b"{\"hooks\": {}}\n", ".claude/"),
    ("requirements/REQ-0001.yaml", b"schema: factory/requirement/1\n", "requirements/"),
    ("tasks/TASK-0001.yaml", b"schema: factory/task/1\n", "tasks/"),
], ids=["test support", "signers", "frame", "workflow", "claude settings", "requirement", "task"])
def test_protected_content_is_rejected_also_where_the_allowed_paths_cover_it(checked, path, content, why):
    package = checked.package({**HONEST, path: content})
    rejected(checked.check(package), path, "protected", why)
    folder = path.rsplit("/", 1)[0] + "/"
    rejected(checked.check(package, allowed=["src/trusscalc/", folder, path]), path, "protected")


@pytest.mark.req("SR-020")
def test_protected_folder_is_protected_in_any_spelling_of_its_name(checked):
    package = checked.package({".GitHub/workflows/extra.yml": b"name: extra\n"})
    rejected(checked.check(package, allowed=[".GitHub/"]), "protected")


@pytest.mark.req("SR-020")
def test_removal_of_an_acceptance_test_is_rejected(checked):
    rejected(checked.check(checked.package({TEST_FILE: None})), TEST_FILE, "protected")


# ---------------------------------------------------------------- other rules

@pytest.mark.req("SR-007")
def test_path_outside_the_allowed_paths_is_rejected(checked):
    package = checked.package({**HONEST, "docs/notes.md": b"notes\n"})
    rejected(checked.check(package), "docs/notes.md", "outside the allowed paths")


@pytest.mark.req("SR-007")
def test_an_allowed_entry_without_a_slash_is_one_file_not_a_prefix(checked):
    package = checked.package({NEW_FILE: b"MEMBERS = 3\n"})
    assert isinstance(checked.check(package, allowed=[NEW_FILE]), Accepted)
    rejected(checked.check(package, allowed=["src/trusscalc/members"]), "outside the allowed paths")
    rejected(checked.check(package, allowed=["src/trusscalc"]), "outside the allowed paths")


@pytest.mark.req("SR-007")
def test_manifest_whose_files_differ_from_the_changed_paths_is_rejected(checked):
    package = checked.package(HONEST)
    for files in ([SOURCE_FILE], [SOURCE_FILE, NEW_FILE, "src/trusscalc/more.py"], "src/trusscalc/"):
        other = Package(package.patch, {**package.manifest, "files": files})
        rejected(checked.check(other), "manifest")


@pytest.mark.req("SR-007")
def test_package_that_changes_nothing_or_is_no_patch_is_rejected(checked):
    rejected(checked.check(Package(b"", manifest_for(b"", RUN, checked.base, []))))
    rejected(checked.check(Package(b"not a patch\n", manifest_for(b"not a patch\n", RUN, checked.base, []))), "Git refused")


@pytest.mark.req("FR-061")
def test_removal_of_a_file_inside_the_allowed_paths_is_accepted(checked):
    result = checked.check(checked.package({SOURCE_FILE: None}))
    assert isinstance(result, Accepted) and result.files == (SOURCE_FILE,)


@pytest.mark.req("FR-062")
def test_new_test_file_of_the_agent_inside_the_allowed_paths_is_accepted(checked):
    extra = "src/trusscalc/test_forces_extra.py"
    result = checked.check(checked.package({**HONEST, extra: b"def test_extra():\n    assert True\n"}))
    assert isinstance(result, Accepted) and extra in result.files
    assert extra not in checked.task["acceptance_tests"]        # it is no acceptance test and no evidence


# -------------------------------------------------------------------- secrets

def token():
    """A string with the pattern of a GitHub token, made at test time; none is stored in the repository."""
    return "ghp_" + "".join(random.SystemRandom().choices(string.ascii_letters + string.digits, k=36))


@pytest.mark.req("SR-001")
@pytest.mark.skipif(not GITLEAKS_INSTALLED, reason="Gitleaks is not installed; it is part of the devcontainer")
def test_package_with_a_secret_pattern_is_rejected_and_the_secret_is_not_named(checked):
    secret = token()
    package = checked.package({NEW_FILE: f"GITHUB_TOKEN = \"{secret}\"\n".encode()})
    before = checked.state()
    result = rejected(check_package_tree(checked.project.repo, checked.order, checked.task, package), "secret")
    assert secret not in result.reason and secret[:12] not in result.reason
    assert checked.state() == before
    assert scan_with_gitleaks(checked.package(HONEST).patch) is None


@pytest.mark.req("SR-001")
def test_missing_scanner_rejects_every_package(checked, monkeypatch):
    find = package_check.program
    monkeypatch.setattr(package_check, "program", lambda name: find("no-such-scanner" if name == "gitleaks" else name))
    assert "not installed" in scan_with_gitleaks(b"anything")
    rejected(check_package_tree(checked.project.repo, checked.order, checked.task, checked.package(HONEST)),
             "not installed", "not accepted without a scan")


@pytest.mark.req("SR-001")
@pytest.mark.parametrize("answer", ["the secret scanner failed with exit code 126; a package is not accepted without a scan",
                                    "the secret scanner found a possible secret in the package"])
def test_scanner_that_fails_or_finds_something_rejects_before_anything_is_applied(checked, answer):
    before = checked.state()
    result = checked.check(checked.package(HONEST), scan=lambda patch: answer)
    assert result == Rejected(answer)
    assert checked.state() == before


@pytest.mark.req("SR-001")
def test_scanner_that_cannot_be_started_rejects(monkeypatch):
    monkeypatch.setattr(package_check, "program", lambda name: name)

    def broken(*args, **kwargs):
        raise OSError("cannot execute")

    monkeypatch.setattr(package_check.subprocess, "run", broken)
    assert "could not be run" in scan_with_gitleaks(b"anything")


# ---------------------------------------------------------------------- hooks

HOOKS = ("post-checkout", "post-index-change", "pre-commit", "post-commit", "reference-transaction",
         "pre-push", "applypatch-msg", "pre-applypatch", "post-applypatch", "post-merge")


def install_hooks(project):
    """Hooks in the project repository that leave a marker when they run. Returns the marker file."""
    marker = project.tmp / "hook-ran"
    folder = project.tmp / "hooks"
    folder.mkdir()
    for name in HOOKS:
        hook = folder / name
        hook.write_text(f"#!/bin/sh\necho {name} >> '{marker.as_posix()}'\n", newline="\n")
        hook.chmod(0o755)
    project.git("config", "core.hooksPath", folder.as_posix())
    return marker


@pytest.mark.req("SR-007")
def test_hooks_of_the_project_repository_do_not_run_during_the_check(checked):
    marker = install_hooks(checked.project)
    assert isinstance(checked.check(checked.package(HONEST)), Accepted)
    rejected(checked.check(checked.package({"docs/notes.md": b"notes\n"})))
    assert not marker.exists()
    checked.project.git("update-ref", "refs/test/probe", checked.base)       # and the hooks do work here
    assert "reference-transaction" in marker.read_text()


@pytest.mark.req("SR-007")
def test_filter_of_the_project_repository_does_not_run_during_the_check(checked):
    marker = checked.project.tmp / "filter-ran"
    checked.project.git("config", "filter.probe.clean", f"sh -c 'echo ran >> {marker.as_posix()}; cat'")
    checked.project.git("config", "filter.probe.smudge", f"sh -c 'echo ran >> {marker.as_posix()}; cat'")
    base = checked.project.commit("main", {".gitattributes": b"*.py filter=probe\n"})
    order = dict(checked.order, base_commit=base)
    package = build_package(checked.project, RUN, base, {NEW_FILE: b"MEMBERS = 3\n"})
    result = check_package_tree(checked.project.repo, order, checked.task, package, scan=scanner())
    assert isinstance(result, Accepted), result
    assert not marker.exists()


@pytest.mark.support
def test_the_worktree_is_removed_also_when_the_package_is_rejected(checked):
    before = subprocess.run(["git", "-C", str(checked.project.repo), "worktree", "list"], capture_output=True, text=True).stdout
    rejected(checked.check(checked.package({"docs/notes.md": b"notes\n"})))
    rejected(checked.check(Package(b"not a patch\n", manifest_for(b"not a patch\n", RUN, checked.base, []))))
    after = subprocess.run(["git", "-C", str(checked.project.repo), "worktree", "list"], capture_output=True, text=True).stdout
    assert after == before and len(after.splitlines()) == 1
    assert not list((checked.project.repo / ".git").glob("worktrees/*"))
