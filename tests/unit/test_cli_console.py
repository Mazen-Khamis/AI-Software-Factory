"""`factory` signs with a human key that has a passphrase, typed into a real Windows console.

Finding F1 of the owner's first use against GitHub (29 Nov 2026): on Windows,
`factory reject` answered "incorrect passphrase supplied to decrypt private
key" although the passphrase was right, while the script that calls the same
function signed at once. The tests of tests/unit/test_cli.py cannot see such a
failure: their keys have no passphrase, and their streams are captured.

Here the command runs in a console of its own (tests/helpers/windows_console.py),
the passphrase is typed as key presses when `ssh-keygen` asks for it, and the
record must be on the records branch afterwards. The key is a throwaway key
made for the test; the project and its remote are temporary folders.

What these tests do not show: Windows Terminal, and a keyboard. The console is
the hidden classic console host, and the keys come from the test.
"""

import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from helpers.task_project import OTHER_TASK, TASK

ROOT = Path(__file__).resolve().parents[2]
PASSPHRASE = "Trial passphrase 42"
LAUNCHER = Path(sys.executable).with_name("factory.exe")       # the console script pip made, if this environment has it

pytestmark = pytest.mark.skipif(os.name != "nt", reason="the passphrase prompt on a Windows console exists on Windows only")


@pytest.fixture
def released(tmp_path):
    """A clean checkout of main that holds the package and the scripts of this working copy.

    A subcommand with a key runs only from such a checkout (the guard). The
    tests run on a work branch, so the code under test is committed here on a
    branch main of its own, and the command takes the package from it.
    """
    folder = tmp_path / "released"
    ignore = shutil.ignore_patterns("__pycache__", "*.bat")
    shutil.copytree(ROOT / "tools" / "owner", folder / "tools" / "owner", ignore=ignore)
    shutil.copytree(ROOT / "src" / "factory", folder / "src" / "factory", ignore=ignore)
    shutil.copytree(ROOT / "schemas", folder / "schemas")
    (folder / ".gitignore").write_bytes(b"__pycache__/\n")
    for command in (["init", "-q", "-b", "main"], ["add", "-A"],
                    ["-c", "user.name=test", "-c", "user.email=test@example.invalid", "-c", "commit.gpgsign=false",
                     "commit", "-q", "-m", "the released state"]):
        subprocess.run(["git", "-C", str(folder), *command], check=True, capture_output=True)
    return folder


@pytest.fixture
def trial(tmp_path, released):
    """The project with the encrypted human key, and `factory` run against it in a console."""
    from helpers.passphrase_project import make
    from helpers.windows_console import run_in_console

    (tmp_path / "trial").mkdir()
    project = make(tmp_path / "trial", PASSPHRASE)
    # no configuration file and no variable of this machine names another project or another key
    environment = {name: value for name, value in os.environ.items() if not name.upper().startswith("FACTORY_")}
    environment.update(PYTHONPATH=str(released / "src"), XDG_STATE_HOME=str(tmp_path / "state"),
                       USERPROFILE=str(tmp_path / "home"))
    environment.pop("NO_COLOR", None)

    def factory(how, *arguments, answers=(PASSPHRASE,)):
        start = {"module": [sys.executable, "-m", "factory.cli"], "launcher": [str(LAUNCHER)],
                 "script": [sys.executable, str(released / "tools" / "owner" / "approve.py")]}[how]
        return run_in_console([*start, *arguments], cwd=project.repo, env=environment, answers=answers)

    factory.project, factory.key = project, project.human
    return factory


def approvals(project):
    return [r for r in project.records.read_records() if r.kind == "approval"]


@pytest.mark.req("FR-030", "SR-006")
@pytest.mark.parametrize("how,more", [("module", []), ("module", ["--plain"]), ("launcher", []), ("launcher", ["--plain"])],
                         ids=["python -m factory.cli", "python -m factory.cli --plain", "factory.exe", "factory.exe --plain"])
def test_f1_factory_signs_with_a_passphrase_typed_into_a_real_console(trial, how, more):
    if how == "launcher" and not LAUNCHER.is_file():
        pytest.skip(f"this environment has no console script {LAUNCHER.name}")
    shown = trial(how, "approve", "task", TASK, "--project", trial.project.repo, "--human-key", trial.key, *more)
    assert shown.code == 0, shown.screen
    assert shown.prompts == 1 and not shown.has("incorrect passphrase"), shown.screen
    # what is signed stands on the screen above the prompt, and the answer of the command below it
    signs, prompt, written = (shown.at(words) for words in ("signs: approval of the states", "Enter passphrase", "written in commit"))
    assert signs < prompt < written, shown.screen
    assert shown.has(f"Next: factory run {TASK}")
    (approval,) = approvals(trial.project)
    assert approval.signer == "owner@role-human" and shown.has(approval.id)


@pytest.mark.req("FR-030", "SR-006")
def test_f1_the_script_and_the_command_sign_alike_in_the_same_kind_of_console(trial):
    """The owner's observation was a difference between the two; here both are run the same way."""
    script = trial("script", trial.key, "--repo-dir", trial.project.repo)
    assert script.code == 0 and script.prompts == 1 and script.has("approved in commit"), script.screen
    command = trial("module", "approve", "task", OTHER_TASK, "--project", trial.project.repo, "--human-key", trial.key)
    assert command.code == 0 and command.prompts == 1 and command.has("written in commit"), command.screen
    assert len(approvals(trial.project)) == 2


@pytest.mark.req("FR-030", "SR-006")
def test_f1_wrong_passphrase_writes_nothing_and_next_names_the_repair_not_the_inbox(trial):
    shown = trial("module", "approve", "task", TASK, "--project", trial.project.repo, "--human-key", trial.key,
                  answers=("not the passphrase",))
    assert shown.code == 1 and shown.prompts == 1, shown.screen
    assert shown.has("REFUSED (signature_failed)") and shown.has("incorrect passphrase supplied to decrypt private key")
    assert approvals(trial.project) == []                                        # nothing was written
    after = shown.text[shown.at("Next: "):]

    def says(words):
        return "".join(words.split()) in after

    assert says("Next: run the same command again and type the passphrase of the key")
    assert says(f'ssh-keygen -y -f "{trial.key}"') and says("nothing was written")
    assert not says("factory approve task") and not says("Nothing waits")        # not the inbox
