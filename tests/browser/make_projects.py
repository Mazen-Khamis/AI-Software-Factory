"""Two projects for the browser checks, made by the helpers of the unit tests: one with a merged change and a change
that waits, one with a failed verification. Run by run.sh; the name keeps it out of the default run."""
import os
import shutil

import pytest

from helpers.cli_project import CliProject
from helpers.task_project import OTHER_TASK

OUT = os.environ.get("BROWSER_CHECKS", "/tmp/browser-checks")


@pytest.mark.support
def test_make_project(tmp_path, monkeypatch, capsys):
    made = CliProject(tmp_path, monkeypatch, capsys)
    run = made.to_evidence()
    assert made.factory("approve", "change", run).code == 0 and made.factory("merge", run).code == 0
    made.pull_main()
    made.to_evidence(OTHER_TASK)
    shutil.copytree(made.project.repo, f"{OUT}/live", symlinks=True)


@pytest.mark.support
def test_make_blocked_project(tmp_path, monkeypatch, capsys):
    made = CliProject(tmp_path, monkeypatch, capsys, verification="failed")
    made.to_evidence()
    shutil.copytree(made.project.repo, f"{OUT}/blocked", symlinks=True)


@pytest.mark.support
def test_make_session_project(tmp_path, monkeypatch, capsys):
    """A project with a change that waits and an open session, for the click on Approve (FR-174, proposed). The key files
    go where the server of run.sh looks for them: the state folder of the copied project under $BROWSER_CHECKS/state."""
    from factory import session as session_module
    from unit.test_session import opened

    made = CliProject(tmp_path, monkeypatch, capsys)
    opened(made)
    source = session_module.key_file(made.project.repo)
    shutil.copytree(made.project.repo, f"{OUT}/session", symlinks=True)
    monkeypatch.setenv("XDG_STATE_HOME", f"{OUT}/state")
    target = session_module.key_file(f"{OUT}/session")
    target.parent.mkdir(parents=True, exist_ok=True)
    for name in ("key", "key.pub"):
        shutil.copy(source.with_name(name), target.with_name(name))
