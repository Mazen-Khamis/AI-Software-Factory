"""Tests of `factory ship` (issue #153): the owner's exception of ADR-0008, point 5, as one command.

Throwaway repositories and keys, and a simulated GitHub whose `main` refuses a push while its protection holds for
administrators: a hook of the bare repository asks for the setting the fake holds. Nothing reaches a network.
"""

import copy
import os
import re
import signal
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from types import SimpleNamespace

import pytest

from factory import bounded_run, draft, project_publish, verification, windows_job
from factory import shell
from factory.application import alone, config, guard, seams, ship
from factory.application.config import NO_HUMAN_KEY
from factory.application.context import Context
from factory.application.errors import Refused
from factory.center import routes, server
from factory.cli import commands
from factory.project_publish import PublishError
from factory.project_setup import shipped_files
from factory.verification import GhCli, GitHubError
from helpers.cli_project import CliProject
from helpers.fake_github import FakeGitHub
from helpers.packages import add_remote
from helpers.records_project import Project, public

GATE, WORKFLOW, NEW = ".factory/gate/approval_gate.py", ".github/workflows/verify-trusted.yml", ".github/workflows/later.yml"
FOLDER = "src/factory/project_files/"
RESTORE = "gh api --method POST repos/owner/trusscalc/branches/main/protection/enforce_admins"
PAGE = "https://github.com/owner/trusscalc/settings/branches"
LIFT, RESET = ("set_enforce_admins", False), ("set_enforce_admins", True)
HOOK = """#!/bin/sh
while read old new ref; do
  [ "$ref" != refs/heads/main ] || [ -e "$GIT_DIR/lifted" ] || { echo "GH006: Protected branch update failed" >&2; exit 1; }
done
"""


class GuardedGitHub(FakeGitHub):
    """GitHub whose main takes a push only while the setting is lifted."""

    def __init__(self, remote):
        super().__init__()
        self.remote = remote
        hook = remote / "hooks" / "pre-receive"
        hook.write_bytes(HOOK.encode())
        hook.chmod(0o755)

    def set_enforce_admins(self, branch, enabled):
        super().set_enforce_admins(branch, enabled)
        (self.remote / "lifted").unlink(missing_ok=True) if enabled else (self.remote / "lifted").write_bytes(b"")


class Shipping:
    """A project with the shipped files of today, a factory whose merged main holds newer ones, and `factory ship`."""

    def __init__(self, tmp_path, monkeypatch, capsys):
        self.cli = CliProject(tmp_path, monkeypatch, capsys)
        self.project, self.monkeypatch = self.cli.project, monkeypatch
        self.project.git("reset", "--quiet", "--hard", "main")
        self.github = self.cli.github = GuardedGitHub(self.cli.remote)
        self.github.set_up(public(self.project.human))
        self.before = self.project.main
        self.new = {**shipped_files(), GATE: shipped_files()[GATE] + b"# newer\n", WORKFLOW: shipped_files()[WORKFLOW] + b"# newer\n",
                    NEW: b"name: later\n"}
        (tmp_path / "other").mkdir()
        self.factory = Project(tmp_path / "other", name="factory")
        self.factory.commit("main", {FOLDER + path: content for path, content in self.new.items()})
        self.factory.git("reset", "--quiet", "--hard", "main")
        add_remote(self.factory)
        self.answers, self.questions, self.pushes = [], [], []
        monkeypatch.setattr(guard, "FACTORY", self.factory.repo)
        # the folders of the tests stand for GitHub; every other address is judged as it is
        self.is_origin = project_publish._is_origin
        monkeypatch.setattr(project_publish, "_is_origin", lambda url, name: url == str(self.cli.remote) or self.is_origin(url, name))
        monkeypatch.setattr(project_publish, "PROTOCOLS", "file:http:https:ssh")
        monkeypatch.setattr(commands, "confirm", self.confirm)
        self.on_push(lambda push: push())

    def confirm(self, out, question):
        self.questions.append(question)
        return self.answers.pop(0)

    def on_push(self, act):
        """`act` gets the real push of the window as a function and decides what becomes of it."""
        def push_commit(repo, commit, branch, name, *, rehearse=False, stop=lambda: False, until=float("inf")):
            self.pushes.append(("rehearsed" if rehearse else "pushed", self.github.protection["enforce_admins"]["enabled"]))
            if rehearse:
                return project_publish.push_commit(repo, commit, branch, name, rehearse=True)
            return act(lambda: project_publish.push_commit(repo, commit, branch, name, stop=stop, until=until))
        self.monkeypatch.setattr(ship, "push_commit", push_commit)

    def context(self):
        return Context(config.load(SimpleNamespace(project=str(self.project.repo))))

    def ship(self, *arguments, answers=(True,)):
        self.answers[:] = answers
        return self.cli.factory("ship", *arguments)

    @property
    def protected(self):
        return self.github.protection["enforce_admins"]["enabled"]

    def untouched(self):
        """Nothing changed: no setting was sent, and both repositories are where they were."""
        return self.github.sent == [] and self.cli.remote_main() == self.project.main == self.before

    def shipped(self):
        """main holds one commit on the head before with the files of the factory, and the protection holds."""
        head = self.cli.remote_main()
        assert self.project.git("rev-parse", f"{head}^") == self.before and self.protected
        for path in self.new:
            assert self.project.git("rev-parse", f"{head}:{path}") == self.factory.git("rev-parse", f"main:{FOLDER}{path}"), path
        return True


@pytest.fixture
def made(tmp_path, monkeypatch, capsys):
    return Shipping(tmp_path, monkeypatch, capsys)


# --------------------------------------------------------------- the whole way

@pytest.mark.req("FR-033", "SR-023", "SR-024", "SR-057")
def test_ship_brings_the_files_by_one_signed_commit_and_lifts_the_protection_for_the_push_only(made):
    """Issue #153: the whole way passes."""
    answer = made.ship("--json")
    assert answer.code == 0 and answer.json["outcome"] == "done", answer
    head, data = made.cli.remote_main(), answer.json["data"]
    assert made.shipped() and data["commit"] == head and data["pushed"] and data["protected"]
    assert made.project.git("diff", "--name-only", made.before, head).split() == sorted([GATE, WORKFLOW, NEW])
    assert data["files"] == [{"path": GATE, "change": "changed"}, {"path": NEW, "change": "new"}, {"path": WORKFLOW, "change": "changed"}]
    assert [check["ok"] for check in data["checks"]] == [True] * 5
    message = made.project.git("log", "-1", "--format=%B", head)
    assert f"Factory commit: {made.factory.head('main')}" in message and f"Head before: {made.before}" in message
    # one setting is changed and nothing else; the push is all that lies between, and it was rehearsed before
    assert made.github.sent == [LIFT, RESET] and made.pushes == [("rehearsed", True), ("pushed", False)]
    first = made.github.calls.index("set_enforce_admins")
    assert made.github.calls[first + 1:first + 3] == ["set_enforce_admins", "branch_protection"]     # set again, then read back
    assert made.project.main == head and made.project.git("status", "--porcelain") == ""
    assert made.questions == [f'Lift "Do not allow bypassing the above settings" of main on owner/trusscalc, push {head[:7]}, and set '
                              "it again at once? [y/N]"]
    assert signal.getsignal(signal.SIGINT) is signal.default_int_handler


@pytest.mark.req("FR-033", "SR-006")
def test_what_is_signed_is_shown_before_the_passphrase_is_asked(made, monkeypatch, capsys):
    """CL-07 for this command: ssh-keygen asks for the passphrase inside the signature."""
    shown, sign = [], draft._sign
    monkeypatch.setattr(draft, "_sign", lambda *args: (shown.append(capsys.readouterr().out), sign(*args))[1])
    assert made.ship().code == 0 and len(shown) == 1
    for text in (f"head before: {made.before}", f"commit of the factory: {made.factory.head('main')}", GATE, WORKFLOW, NEW,
                 f"signing the commit with the human key {made.project.human}"):
        assert text in shown[0], text


@pytest.mark.req("SR-023")
def test_ship_says_that_the_states_need_a_new_approval_and_a_repeat_makes_the_check_again(made):
    answer = made.ship()
    assert "every task and every plan needs a new approval of its states" in answer.out
    assert "all checks hold: keep this output with the verification record" in answer.out
    assert answer.next == "factory init"                                    # a new workflow needs its event policy (7.3)
    again = made.ship(answers=())
    assert again.code == 0 and "this is its check" in again.out and "all checks hold" in again.out
    assert made.github.sent == [LIFT, RESET]


@pytest.mark.req("SR-023", "SR-057")
def test_dry_run_shows_exactly_what_a_run_does_and_changes_nothing(made, monkeypatch):
    monkeypatch.setattr(seams, "stdin_is_terminal", lambda: False)          # it reads only, so it needs no person
    answer = made.ship("--dry-run", answers=())
    assert answer.code == 0 and made.untouched() and made.pushes == [] and answer.next == "factory ship"
    for text in (made.before, made.factory.head("main"), f"changed  {GATE}", f"new      {NEW}", "owner/trusscalc",
                 "exactly these 3 files", "nothing was changed"):
        assert text in answer.out, text
    assert not made.github.WRITES & set(made.github.calls)
    assert made.ship("--dry-run", "--json", answers=()).json["data"]["dry_run"] is True


def signers_setting(made):
    """The setting as the owner's clone has it (issue #180)."""
    made.project.git("config", "gpg.ssh.allowedSignersFile", ".factory/allowed_signers")


def project_behind(made):
    made.project.git("reset", "--quiet", "--hard", "main^")


def factory_behind(made):
    made.factory.git("reset", "--quiet", "--hard", "main^")


def left_lifted(made):
    made.github.protect(enforce_admins={"enabled": False})


def shipped_before(made):
    owners_git(made, "maintenance.auto", "false")                           # no upkeep of Git in the background of the run before
    assert made.ship().code == 0


def everything_on_disk(made):
    """Every file of both clones, of the remote and of the local state: work files, branches, index, settings, objects."""
    return {path: (path.stat().st_mtime_ns, path.read_bytes()) for path in made.cli.tmp.rglob("*") if path.is_file()}


@pytest.mark.req("SR-023", "SR-057")
@pytest.mark.parametrize("prepare, code", [
    (lambda made: None, 0), (signers_setting, 0), (project_behind, 1), (factory_behind, 1), (left_lifted, 1), (shipped_before, 0)],
    ids=["files differ", "signers setting", "project behind", "factory behind", "left lifted", "shipped before"])
def test_a_dry_run_changes_no_branch_file_index_or_setting_and_no_program_it_starts_prints(made, prepare, code):
    """Issue #181: at every end of a dry run. What Git prints would reach the file descriptors, past the report."""
    prepare(made)
    made.github.sent.clear()
    before, protection = everything_on_disk(made), copy.deepcopy(made.github.protection)
    printed, kept = made.cli.tmp.parent / f"{made.cli.tmp.name}.printed", [os.dup(1), os.dup(2)]
    with printed.open("wb") as file:
        for number in (1, 2):
            os.dup2(file.fileno(), number)
        try:
            answer = made.ship("--dry-run", answers=())
        finally:
            for number, old in zip((1, 2), kept):
                os.dup2(old, number)
                os.close(old)
    assert answer.code == code, answer
    assert everything_on_disk(made) == before and made.github.sent == [] and copy.deepcopy(made.github.protection) == protection
    assert printed.read_bytes() == b"" and "fast-forward" not in (answer.out + answer.err).lower()


@pytest.mark.req("SR-057")
@pytest.mark.parametrize("behind", [project_behind, factory_behind])
def test_a_refusal_that_names_a_pull_says_that_the_pull_is_not_done(made, behind):
    """Issue #181: Git's "Fast-forward" is the answer to the command the refusal names, not to the dry run."""
    behind(made)
    answer = made.ship("--dry-run", answers=())
    assert "Nothing was changed; the next command is yours to run, and it moves the branch" in answer.out + answer.err
    assert "pull --ff-only origin main" in answer.next


@pytest.mark.req("SR-023", "SR-057")
def test_nothing_differs_and_a_declined_confirmation_change_nothing(made):
    declined = made.ship(answers=(False,))
    assert declined.code == 0 and made.untouched() and "nothing was pushed and no setting was changed" in declined.out
    made.factory.commit("main", {FOLDER + NEW: None, **{FOLDER + path: content for path, content in shipped_files().items()}})
    made.factory.git("reset", "--quiet", "--hard", "main")
    made.factory.git("push", "--quiet", "origin", "main")
    answer = made.ship("--json", answers=())
    assert answer.code == 0 and answer.json["outcome"] == "nothing_to_do" and made.untouched()


@pytest.mark.req("SR-024")
def test_files_reach_the_project_byte_for_byte_also_where_git_writes_crlf_into_the_working_folders(made):
    """Windows: a clone with core.autocrlf holds CRLF in its folder; the commit holds what the factory committed."""
    for repository in (made.project, made.factory):
        repository.git("config", "core.autocrlf", "true")
    (made.factory.repo / FOLDER / GATE).write_bytes(made.new[GATE].replace(b"\n", b"\r\n"))
    made.factory.git("add", "--renormalize", ".")
    assert made.ship().code == 0 and made.shipped()
    blob = subprocess.run(["git", "-C", str(made.cli.remote), "show", f"main:{GATE}"], capture_output=True, check=True).stdout
    assert blob == made.new[GATE] and b"\r" not in blob
    assert made.project.git("status", "--porcelain") == ""


# --------------------------------------------- refused before anything changes

def no_terminal(made):
    made.monkeypatch.setattr(seams, "stdin_is_terminal", lambda: False)


def dirty_factory(made):
    made.monkeypatch.setattr(guard, "problem", lambda folder=None: "it has changes that are not committed: x.py")


def unmerged_factory(made):
    made.factory.commit("main", {"README.md": b"not merged\n"})


def factory_without_origin(made):
    made.factory.git("remote", "remove", "origin")


def changed_file(made):
    (made.project.repo / "README.md").write_bytes(b"edited\n")


def unknown_file(made):
    (made.project.repo / "note.txt").write_bytes(b"mine\n")


def local_main_ahead(made):
    made.project.commit("main", {"README.md": b"local only\n"})
    made.project.git("reset", "--quiet", "--hard", "main")
    made.before = made.cli.remote_main()


def rule_without_a_check(made):
    made.github.protect(required_status_checks={"strict": True, "contexts": ["verify-trusted"],
                                                "checks": [{"context": "verify-trusted", "app_id": 15368}]})


def no_rule(made):
    made.github.protection = None


def another_repository(made):
    made.monkeypatch.setattr(made.github, "branch", lambda name: {"sha": "e" * 40, "tree": "e" * 40})


def recording_key(made):
    made.monkeypatch.setenv("FACTORY_HUMAN_KEY", str(made.project.factory))


def unknown_key(made):
    made.monkeypatch.setenv("FACTORY_HUMAN_KEY", str(made.project.stranger))


def unusable_key(made):
    made.project.human.write_bytes(b"no private key\n")


def other_file_in_the_commit(made):
    tree_with = draft._tree_with
    made.monkeypatch.setattr(draft, "_tree_with", lambda repo, parent, files: tree_with(repo, parent, {**files, "src/extra.py": b"x\n"}))


def owners_git(made, key, value):
    """A setting in the configuration of the owner, not in the one of the clone."""
    own = made.cli.tmp / "owner.gitconfig"
    made.monkeypatch.setenv("GIT_CONFIG_GLOBAL", str(own))
    subprocess.run(["git", "config", "--file", str(own), key, value], check=True)


def push_goes_to(made, address):
    owners_git(made, f"url.{address}.pushInsteadOf", made.project.git("config", "--get", "remote.origin.url"))


def no_way_to_push(made):
    push_goes_to(made, (made.cli.tmp / "gone.git").as_posix())


def held_file(made):
    """Windows raises PermissionError for a file another program holds."""
    opened = Path.open

    def refuse(self, mode="r", *args, **kwargs):
        if mode == "r+b" and self.name == "approval_gate.py":
            raise PermissionError(13, "The process cannot access the file because it is being used by another process", str(self))
        return opened(self, mode, *args, **kwargs)
    made.monkeypatch.setattr(Path, "open", refuse)


@pytest.mark.req("SR-023", "FR-033", "SR-006", "SR-057")
@pytest.mark.parametrize("spoil, code, error", [
    (no_terminal, 3, "no_terminal"), (dirty_factory, 3, "checkout_not_released"), (unmerged_factory, 1, "factory_not_merged"),
    (factory_without_origin, 1, "factory_not_merged"), (changed_file, 1, "project_not_clean"), (unknown_file, 1, "project_not_clean"),
    (local_main_ahead, 1, "main_not_current"), (rule_without_a_check, 1, "protection_incomplete"), (no_rule, 1, "protection_incomplete"),
    (another_repository, 1, "repository_differs"), (recording_key, 1, "key_not_human"), (unknown_key, 1, "key_not_on_list"),
    (unusable_key, 1, "signature_failed"), (other_file_in_the_commit, 1, "commit_refused"), (no_way_to_push, 1, "push_not_possible"),
    (held_file, 3, "file_held")], ids=lambda value: getattr(value, "__name__", None))
def test_ship_is_refused_before_anything_changes(made, spoil, code, error):
    spoil(made)
    answer = made.ship("--json", answers=())                                # it never comes to a question
    assert answer.code == code and answer.json["error"]["code"] == error, answer
    assert made.github.sent == [] and made.cli.remote_main() == made.before and made.questions == []
    assert answer.json["next"]


@pytest.mark.req("SR-006", "SR-055", "SR-057")
@pytest.mark.parametrize("arguments", [(), ("--dry-run",)])
def test_the_server_and_what_it_starts_never_ship(made, monkeypatch, arguments):
    monkeypatch.setenv(NO_HUMAN_KEY, "1")
    answer = made.ship(*arguments, answers=())
    assert answer.code == 3 and "only the owner ships" in answer.err and made.untouched() and made.github.calls == []


@pytest.mark.req("SR-006", "IR-035")
def test_no_route_of_the_command_center_asks_for_ship():
    assert '"ship"' not in Path(routes.__file__).read_text(encoding="utf-8")


@pytest.mark.req("SR-023", "FR-060")
def test_ship_and_a_process_that_follows_a_run_keep_out_of_each_others_way(made):
    """Issue #139: the watcher of the server follows runs and pulls main while a session is open."""
    with alone.alone(made.context()):                                       # a run or a plan is followed
        refused = made.ship("--json", answers=())
        assert refused.code == 1 and refused.json["error"]["code"] == "at_work" and made.untouched(), refused
        assert made.ship("--dry-run", answers=()).code == 0                  # it reads only
    met = []

    def meanwhile(push):
        with pytest.raises(Refused, match="replaces its shipped files"), alone.alone(made.context()):
            pass
        met.append((made.cli.factory("pull", "--json").json["error"], made.cli.factory("ship", "--json").json["error"]["code"]))
        push()
    made.on_push(meanwhile)
    assert made.ship().code == 0 and made.shipped()
    ((pull, second),) = met
    assert pull["code"] == "main_held" and "factory ship" in pull["text"] and second == "at_work"
    assert made.cli.factory("pull").code == 0                               # both locks are given back


@pytest.mark.req("SR-023")
def test_a_protection_that_was_left_lifted_is_set_again_also_while_a_run_is_followed(made):
    made.github.set_enforce_admins("main", False)
    with alone.alone(made.context()):
        refused = made.ship("--json", answers=(True,))
    assert refused.json["error"]["code"] == "at_work" and made.protected and made.pushes == []


@pytest.mark.req("SR-057")
def test_ship_is_refused_while_a_server_runs_that_was_started_elsewhere(made):
    """A process of its own, as in another window. The sign goes with the process, also when it is killed."""
    serve = subprocess.Popen([sys.executable, "-m", "factory.cli", "serve", "--port", "0", "--project", str(made.project.repo),
                              "--repo", "owner/trusscalc"], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    try:
        until = time.monotonic() + 30
        while not alone.ports_served():
            assert serve.poll() is None and time.monotonic() < until, serve.stdout.read().decode() if serve.poll() is not None else ""
            time.sleep(0.1)
        refused = made.ship("--json", answers=())
        assert refused.code == 1 and refused.json["error"]["code"] == "server_running" and made.untouched(), refused
        assert "pushed nothing and did not lift" in refused.json["error"]["text"] and "Ctrl+C" in str(refused.json["next"])
        assert made.ship("--dry-run", answers=()).code == 0                  # it reads only
    finally:
        serve.kill()
        serve.communicate(timeout=30)
    assert alone.ports_served() == [] and made.ship().code == 0 and made.shipped()


@pytest.mark.req("SR-057")
def test_a_server_that_starts_while_the_owner_is_asked_stops_ship_before_the_lift(made, monkeypatch):
    running = alone.serving(8787)
    monkeypatch.setattr(commands, "confirm", lambda out, question: running.__enter__() or True)
    answer = made.ship("--json")
    running.__exit__(None, None, None)
    assert answer.json["error"]["code"] == "server_running" and made.untouched() and made.pushes == [("rehearsed", True)], answer


@pytest.mark.req("SR-057")
def test_a_protection_that_was_left_lifted_is_set_again_also_while_a_server_runs(made):
    left_lifted(made)
    with alone.serving(8787):
        refused = made.ship("--json", answers=(True,))
    assert refused.json["error"]["code"] == "server_running" and made.protected and made.github.sent == [RESET] and made.pushes == []


@pytest.mark.req("SR-057", "IR-025")
def test_serve_holds_its_sign_from_the_port_to_its_end_and_the_mock_holds_none(made, monkeypatch):
    seen = []
    monkeypatch.setattr(server, "start", lambda bound, *args, **options: seen.append(
        alone.ports_served() == [bound.server_address[1]]) or "http://127.0.0.1/")
    assert made.cli.factory("serve").code == 0 and made.cli.factory("serve", "--mock").code == 0
    assert seen == [True, False] and alone.ports_served() == []


@pytest.mark.req("SR-057")
def test_the_lift_comes_after_the_checks_the_rehearsal_and_the_confirmation(made, monkeypatch):
    steps, judge, lift = [], ship._judge, made.github.set_enforce_admins
    monkeypatch.setattr(ship, "_judge", lambda *args: (steps.append("judged"), judge(*args))[1])
    monkeypatch.setattr(commands, "confirm", lambda out, question: (steps.extend([*made.pushes, "confirmed"]), True)[1])
    monkeypatch.setattr(made.github, "set_enforce_admins", lambda branch, enabled: (steps.append(enabled), lift(branch, enabled)))
    assert made.ship().code == 0
    assert steps == ["judged", ("rehearsed", True), "confirmed", False, True, "judged"]


def no_answer(*args, **options):
    raise GitHubError("gh api could not be run: TimeoutExpired")


@pytest.mark.req("SR-057")
@pytest.mark.parametrize("call", ["branch_protection", "branch", "token_scopes"])
def test_a_stop_because_github_does_not_answer_names_the_state_it_left(made, monkeypatch, call):
    monkeypatch.setattr(made.github, call, no_answer)
    answer = made.ship("--json", answers=())
    assert answer.code == 4 and made.untouched(), answer
    assert "this run pushed nothing and did not lift the protection of main" in answer.json["error"]["text"]


@pytest.mark.req("SR-057")
def test_a_stop_because_another_process_works_names_the_state_it_left(made):
    with alone.alone(made.context()):
        answer = made.ship("--json", answers=())
    assert answer.json["error"]["code"] == "at_work" and "did not lift the protection of main" in answer.json["error"]["text"]


@pytest.mark.req("SR-057")
@pytest.mark.parametrize("stop", [KeyboardInterrupt, EOFError])
def test_no_answer_to_setting_it_again_says_that_the_protection_is_still_lifted(made, monkeypatch, stop):
    left_lifted(made)

    def confirm(out, question):
        raise stop
    monkeypatch.setattr(commands, "confirm", confirm)
    answer = made.ship()
    assert answer.code == 1 and "is already lifted" in answer.out and answer.next == RESTORE and made.github.sent == []


@pytest.mark.req("SR-057")
def test_an_error_after_the_push_names_the_state_it_left(made, monkeypatch):
    def broken(*args):
        raise OSError("no space left")
    monkeypatch.setattr(ship, "_finish", broken)
    answer = made.ship("--json")
    assert made.shipped() and answer.code == 3
    assert "is on main and the protection is set again; only the check is missing" in answer.json["error"]["text"]


# ------------------------------------------- while the protection is lifted

@pytest.mark.req("SR-057")
def test_the_time_of_the_lift_counts_for_the_window_and_a_push_that_hangs_is_ended_within_it(made, monkeypatch):
    """A slow answer to the lift leaves less time for the push: 4 seconds of window, 2 of them used."""
    monkeypatch.setattr(ship, "SET_AGAIN", ship.WINDOW - 4)
    trace, send, moments = hang(made, "pre-receive"), made.github.set_enforce_admins, []

    def slow(branch, enabled):
        moments.append(time.monotonic())
        if not enabled:
            time.sleep(2)
        send(branch, enabled)
    monkeypatch.setattr(made.github, "set_enforce_admins", slow)
    answer = made.ship("--json")
    assert re.search("it was not done after [012] seconds", answer.json["error"]["text"]), answer
    assert 3.5 < moments[1] - moments[0] < 10 and made.github.sent == [LIFT, RESET] and nothing_runs(trace)


@pytest.mark.req("SR-057")
def test_a_push_does_not_start_when_no_time_is_left_for_it(made, monkeypatch):
    monkeypatch.setattr(ship, "SET_AGAIN", ship.WINDOW)
    answer = made.ship()
    assert answer.code == 1 and "no time was left for it" in answer.out and made.protected and made.cli.remote_main() == made.before


@pytest.mark.req("SR-057")
def test_the_window_is_at_most_120_seconds_with_every_program_at_its_limit():
    end_of_a_program = 5                                                     # `bounded_run._reap`
    assert ship.WINDOW == 120 and ship.SET_AGAIN > end_of_a_program + verification.PROTECTION_LIMIT
    assert project_publish.PUSH_LIMIT <= ship.WINDOW - ship.SET_AGAIN and ship.PAUSES[0] == 0


def refused_push(push):
    raise PublishError("the push of main was refused: remote: GH006")


def interrupted_push(push):
    signal.raise_signal(signal.SIGINT)                                       # Ctrl+C reaches the core and Git alike
    raise PublishError("the push of main was refused: ")


def raised_interruption(push):
    raise KeyboardInterrupt


@pytest.mark.req("FR-033", "SR-023", "SR-057")
@pytest.mark.parametrize("act, code, said", [
    (refused_push, 1, "GH006"), (interrupted_push, 130, "interrupted"), (raised_interruption, 1, "KeyboardInterrupt")])
def test_a_push_that_fails_leaves_main_protected_and_as_it_was_and_the_next_run_goes_on(made, act, code, said):
    made.on_push(act)
    answer = made.ship()
    assert answer.code == code and said in answer.out, answer
    assert "main is still at " + made.before in answer.out and "the protection is set again" in answer.out.replace("The p", "the p")
    assert made.protected and made.github.sent == [LIFT, RESET] and answer.next == "factory ship"
    assert made.project.main == made.cli.remote_main() == made.before and made.project.git("status", "--porcelain") == ""
    made.on_push(lambda push: push())
    assert made.ship().code == 0 and made.shipped()


@pytest.mark.req("FR-033", "SR-023", "SR-057")
def test_ctrl_c_during_a_push_that_arrives_and_a_window_closed_before_the_check_are_checked_by_the_next_run(made):
    """Pushed but not checked: the run says so; after the pull it names, the next one makes the check."""
    made.on_push(lambda push: (push(), signal.raise_signal(signal.SIGINT)))
    answer = made.ship()
    assert answer.code == 130 and "is on main, and the protection is set again" in answer.out and made.shipped()
    behind = made.ship(answers=())
    assert behind.code == 1 and behind.next == "git pull --ff-only origin main"
    made.cli.pull_main()
    checked = made.ship(answers=())
    assert checked.code == 0 and "all checks hold" in checked.out and made.github.sent == [LIFT, RESET]


@pytest.mark.req("FR-033", "SR-023", "SR-057")
def test_ctrl_c_during_the_lift_pushes_nothing_and_sets_the_protection_again(made, monkeypatch):
    lift = made.github.set_enforce_admins

    def interrupted(branch, enabled):
        lift(branch, enabled)
        if not enabled:
            signal.raise_signal(signal.SIGINT)
    monkeypatch.setattr(made.github, "set_enforce_admins", interrupted)
    assert made.ship().code == 130 and made.protected and made.pushes == [("rehearsed", True)]
    assert made.cli.remote_main() == made.before


@pytest.mark.req("FR-033", "SR-023", "SR-057")
@pytest.mark.parametrize("lifted", [True, False], ids=["it was lifted all the same", "it was refused"])
def test_an_unclear_answer_to_the_lift_is_followed_by_setting_it_again(made, monkeypatch, lifted):
    send = made.github.set_enforce_admins

    def unclear(branch, enabled):
        if enabled or lifted:
            send(branch, enabled)
        if not enabled:
            raise GitHubError("gh api DELETE …/enforce_admins could not be run: TimeoutExpired")
    monkeypatch.setattr(made.github, "set_enforce_admins", unclear)
    answer = made.ship()
    assert answer.code == 1 and "TimeoutExpired" in answer.out and "The protection is set again" in answer.out
    assert made.protected and made.github.sent[-1] == RESET and made.cli.remote_main() == made.before
    assert ("pushed", False) not in made.pushes


def restore_fails(made, times):
    """GitHub does not take the setting back for this many attempts."""
    send, left = made.github.set_enforce_admins, [times]

    def failing(branch, enabled):
        if enabled and left[0]:
            left[0] -= 1
            raise GitHubError("HTTP 502")
        send(branch, enabled)
    made.monkeypatch.setattr(made.github, "set_enforce_admins", failing)
    return left


@pytest.mark.req("FR-033", "SR-023", "SR-057")
def test_setting_the_protection_again_is_tried_several_times_and_counts_only_when_read_back(made):
    left = restore_fails(made, len(ship.PAUSES) - 1)
    assert made.ship().code == 0 and left == [0] and made.shipped()


@pytest.mark.req("FR-033", "SR-023", "SR-057")
@pytest.mark.parametrize("push_fails", [False, True])
def test_a_protection_that_stays_lifted_ends_with_the_command_and_the_page_and_the_next_run_repairs_it(made, push_fails):
    left = restore_fails(made, len(ship.PAUSES))
    if push_fails:
        made.on_push(refused_push)
    answer = made.ship()
    assert answer.code == 4 and not made.protected
    assert "THE PROTECTION OF main IS STILL LIFTED" in answer.err and answer.err.rstrip().splitlines()[-1] == PAGE
    assert answer.next == RESTORE and ("still at " + made.before if push_fails else "is on main") in answer.err

    shown = made.ship("--dry-run", answers=())                              # says it, and changes nothing
    assert shown.code == 1 and "already lifted" in shown.out and shown.next == RESTORE and not made.protected
    declined = made.ship(answers=(False,))
    assert declined.code == 1 and declined.next == RESTORE and PAGE in declined.out and not made.protected
    assert left == [0]

    if not push_fails:
        made.cli.pull_main()
    made.on_push(lambda push: push())
    repaired = made.ship(answers=(True, True) if push_fails else (True,))
    assert repaired.code == 0 and "Set it again now? [y/N]" in made.questions and "all checks hold" in repaired.out
    assert made.shipped()


# ------------------------------------------------------- the scope and Windows

@pytest.mark.req("FR-033")
def test_a_login_without_the_scope_workflow_is_named_before_the_passphrase(made):
    made.github.scopes = frozenset({"repo"})
    assert "gh auth refresh -h github.com -s workflow" in made.ship("--dry-run", answers=()).out

    def refuse(push):
        raise PublishError("refusing to allow an OAuth App to create or update workflow `x.yml` without `workflow` scope")
    made.on_push(refuse)
    answer = made.ship()
    assert answer.code == 1 and made.protected and answer.next == "gh auth refresh -h github.com -s workflow"
    assert answer.out.index("lacks the scope workflow") < answer.out.index("signing the commit")
    made.github.scopes = None                                               # a fine-grained token names no scopes
    assert "Warning" not in made.ship("--dry-run", answers=()).out


@pytest.mark.req("FR-033")
def test_scopes_are_read_from_the_header_and_nothing_else(monkeypatch):
    head = "HTTP/2.0 200 OK\r\nX-Oauth-Scopes: gist, repo, workflow\r\n\r\n"
    monkeypatch.setattr(GhCli, "_run", lambda self, *args, **more: head + '{"login": "owner"}')
    assert GhCli("owner/name").token_scopes() == {"gist", "repo", "workflow"}
    monkeypatch.setattr(GhCli, "_run", lambda self, *args, **more: 'HTTP/2.0 200 OK\r\n\r\n{"bio": "\\nX-Oauth-Scopes: repo"}')
    assert GhCli("owner/name").token_scopes() is None


@pytest.mark.req("SR-023")
def test_a_file_held_after_the_push_leaves_a_finished_exception_and_names_the_pull(made, monkeypatch):
    """Windows: Git cannot replace a file another program opened meanwhile."""
    def refuse(repo, commit, name):
        raise PublishError("the local branch could not be moved: error: unable to unlink old 'x': Permission denied")
    monkeypatch.setattr(ship, "forward", refuse)
    answer = made.ship("--json")
    assert answer.code == 3 and answer.json["error"]["code"] == "local_main_behind" and made.shipped()
    assert answer.json["next"] == {"command": "git pull --ff-only origin main"} and answer.json["data"]["pushed"]


# ----------------------------------- a push that hangs, asks or runs a program of the clone

def script(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(f"#!/bin/sh\n{text}\n".encode())
    path.chmod(0o755)
    return path


def hang(made, hook):
    """This hook of the bare repository never ends and leaves a trace all the time; a rehearsal does not reach it."""
    trace = made.cli.tmp / "trace"
    script(made.cli.remote / "hooks" / hook, f'while :; do echo x >> "{trace.as_posix()}"; sleep 0.1; done')
    return trace


def nothing_runs(trace):
    size = trace.stat().st_size                                             # the hook did run
    time.sleep(1)
    return size > 0 and trace.stat().st_size == size


@pytest.mark.req("SR-023", "FR-033", "SR-057")
def test_a_push_that_hangs_is_ended_with_its_children_and_the_protection_is_set_again(made, monkeypatch):
    """Issue #153: the restore must not wait for a transport that stands still."""
    monkeypatch.setattr(project_publish, "PUSH_LIMIT", 2)
    trace = hang(made, "pre-receive")
    answer = made.ship("--json")
    assert answer.code == 1 and answer.json["error"]["code"] == "not_shipped", answer
    assert "it was not done after 2 seconds" in answer.json["error"]["text"]
    assert "should it arrive yet, the next run finds it" in answer.json["error"]["text"]
    assert made.protected and made.github.sent == [LIFT, RESET] and made.cli.remote_main() == made.before
    assert nothing_runs(trace)


@pytest.mark.req("SR-023", "FR-033", "SR-057")
def test_a_commit_that_arrived_before_its_push_was_ended_is_found_on_main(made, monkeypatch):
    monkeypatch.setattr(project_publish, "PUSH_LIMIT", 2)
    trace = hang(made, "post-receive")                                      # main has moved when this hook runs
    assert made.ship().code == 0 and made.shipped() and nothing_runs(trace)


@pytest.mark.req("SR-023", "FR-033", "SR-057")
def test_an_interruption_ends_a_push_that_hangs_long_before_its_limit(made):
    trace = hang(made, "pre-receive")

    def interrupted(push):
        threading.Timer(1, signal.raise_signal, [signal.SIGINT]).start()
        push()
    made.on_push(interrupted)
    began = time.monotonic()
    answer = made.ship()
    assert answer.code == 130 and time.monotonic() - began < project_publish.PUSH_LIMIT, answer
    assert made.protected and made.cli.remote_main() == made.before and nothing_runs(trace)


@pytest.mark.req("SR-023")
def test_no_program_planted_in_the_clone_runs(made):
    """A hook could hold the push, or push itself, while the protection is lifted."""
    ran, folder = made.cli.tmp / "ran", made.project.repo / ".git"
    for hook in ("pre-push", "post-merge", "post-checkout", "post-index-change"):
        script(folder / "hooks" / hook, f'echo {hook} >> "{ran.as_posix()}"')
    answer = made.ship()
    assert answer.code == 0 and not ran.exists(), ran.read_text() if ran.exists() else answer


@pytest.mark.req("SR-023", "FR-033", "SR-057")
@pytest.mark.parametrize("variable", ["GIT_ASKPASS", "SSH_ASKPASS"])
def test_credentials_that_must_be_asked_for_are_found_before_the_lift(made, monkeypatch, variable):
    class Asks(BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(401)
            self.send_header("WWW-Authenticate", 'Basic realm="test"')
            self.end_headers()

        def log_message(self, *args):
            pass
    asked = made.cli.tmp / "asked"
    monkeypatch.setenv(variable, str(script(made.cli.tmp / "askpass", f'echo x >> "{asked.as_posix()}"')))
    with HTTPServer(("127.0.0.1", 0), Asks) as server:
        threading.Thread(target=server.serve_forever, daemon=True).start()
        push_goes_to(made, f"http://127.0.0.1:{server.server_port}/x.git")
        answer = made.ship("--json", answers=())
        server.shutdown()
    assert answer.code == 1 and answer.json["error"]["code"] == "push_not_possible" and made.untouched(), answer
    assert "without a question" in str(answer.json["next"]) and made.questions == [] and not asked.exists()


@pytest.mark.req("SR-023", "FR-033")
@pytest.mark.parametrize("by_environment", [False, True])
def test_ssh_may_not_ask_and_keeps_the_command_of_the_owner(made, monkeypatch, by_environment):
    seen = made.cli.tmp / "seen"
    ssh = script(made.cli.tmp / "ssh", f'echo "$@" >> "{seen.as_posix()}"; echo "Permission denied (publickey)." >&2; exit 255')
    if by_environment:
        monkeypatch.setenv("GIT_SSH_COMMAND", f"{ssh.as_posix()} -i mine")
    else:
        monkeypatch.delenv("GIT_SSH_COMMAND", raising=False)
        owners_git(made, "core.sshCommand", f"{ssh.as_posix()} -i mine")
    push_goes_to(made, "ssh://git@host.invalid/x.git")
    answer = made.ship("--json", answers=())
    assert answer.json["error"]["code"] == "push_not_possible" and "Permission denied" in answer.json["error"]["text"], answer
    assert made.untouched()
    for option in ("-i mine", "BatchMode=yes", "ConnectTimeout=", "ServerAliveInterval="):
        assert option in seen.read_text(), option


@pytest.mark.req("SR-023")
def test_a_call_to_gh_that_hangs_ends_with_its_children(made, monkeypatch):
    monkeypatch.setattr(verification, "PROTECTION_LIMIT", 1)
    trace = made.cli.tmp / "trace"
    gh = script(made.cli.tmp / "gh", f'(while :; do echo x >> "{trace.as_posix()}"; sleep 0.1; done) &\nwait')
    github = GhCli("owner/trusscalc", executable=str(gh))
    for call in (lambda: github.set_enforce_admins("main", True), lambda: github.branch_protection("main"), lambda: github.branch("main")):
        with pytest.raises(GitHubError):
            call()
        assert nothing_runs(trace)


# ------------------------------------------------------- the configuration of the clone

@pytest.mark.req("SR-023", "SR-006")
@pytest.mark.parametrize("key", [
    "core.sshCommand", "core.hooksPath", "core.fsmonitor", "core.attributesFile", "credential.helper", "protocol.ext.allow",
    "remote.origin.receivepack", "remote.origin.vcs", "remote.origin.pushurl", "url.https://example.invalid/.insteadOf",
    "http.https://example.invalid.curloptResolve", "http.sslCAInfo", "http.extraHeader", "gpg.ssh.program", "filter.a=b.smudge",
    "diff.x.textconv", "merge.x.driver", "alias.push", "include.path", "includeIf.onbranch:other.path", "unknown.key"])
def test_a_clone_that_holds_any_setting_that_is_not_known_as_harmless_is_refused(made, key):
    """The push has the credentials of the owner; nothing of the clone may take them."""
    made.project.git("config", key, "hidden-value")
    answer = made.ship("--json", answers=())
    assert answer.code == 1 and answer.json["error"]["code"] == "clone_configuration" and made.untouched(), answer
    assert key.lower() in answer.json["error"]["text"].lower() and "--global" in str(answer.json["next"])
    assert "hidden-value" not in answer.out + answer.err and made.pushes == []


@pytest.mark.req("SR-057", "SR-023")
def test_the_list_of_signers_of_the_project_may_be_named_in_the_clone(made):
    """Issue #180."""
    signers_setting(made)
    assert made.ship().code == 0 and made.shipped()


@pytest.mark.req("SR-057", "SR-006")
@pytest.mark.parametrize("scope, values", [
    ("--local", ["mine"]), ("--local", ["../.factory/allowed_signers"]), ("--local", ["./.factory/allowed_signers"]),
    ("--local", ["/elsewhere/.factory/allowed_signers"]), ("--local", [".factory/allowed_signers", "mine"]), ("--local", [""]),
    ("--worktree", [".factory/allowed_signers"])])
def test_another_list_of_signers_or_another_level_is_refused(made, scope, values):
    """Issue #180: this one value, in the configuration of the clone, and nothing else."""
    made.project.git("config", "extensions.worktreeConfig", "true")
    for value in values:
        made.project.git("config", scope, "--add", "gpg.ssh.allowedSignersFile", value)
    answer = made.ship("--json", answers=())
    assert answer.json["error"]["code"] == "clone_configuration" and made.untouched(), answer
    assert "gpg.ssh.allowedsignersfile" in answer.json["error"]["text"]


@pytest.mark.req("SR-057", "SR-024")
def test_a_list_of_signers_changed_in_the_work_folder_only_counts_for_nothing(made):
    """Issue #180: the setting names a file of the work folder. Git is told to hide its change, so the clone looks clean."""
    signers_setting(made)
    made.project.git("update-index", "--assume-unchanged", ".factory/allowed_signers")
    (made.project.repo / ".factory" / "allowed_signers").write_text(f"owner@role-human {public(made.project.stranger)}\n", encoding="utf-8")
    unknown_key(made)
    answer = made.ship("--json", answers=())
    assert answer.json["error"]["code"] == "key_not_on_list" and made.untouched(), answer
    forged = draft._sign(made.project.repo, f"{made.before}^{{tree}}", made.before, "forged", made.project.stranger, "owner@role-human")
    judged = ship.shipped_checks(made.project.repo, ship._AsIfPushed(made.github, forged), made.before, made.factory.repo,
                                 made.factory.head("main"))
    assert judged[1][1] is False and "no good signature of a key on the list" in judged[1][2]


@pytest.mark.req("SR-023", "SR-006")
def test_settings_from_an_included_file_and_of_the_worktree_count_and_a_password_in_a_key_is_not_shown(made):
    included = made.cli.tmp / "included"
    included.write_text('[url "https://name:hidden-value@example.invalid/"]\n\tinsteadOf = x\n', encoding="utf-8")
    made.project.git("config", "include.path", included.as_posix())
    made.project.git("config", "extensions.worktreeConfig", "true")
    made.project.git("config", "--worktree", "core.askPass", "x")
    with pytest.raises(PublishError, match="sets core.askpass, include.path, url.https://…@example.invalid/.insteadof, which"):
        project_publish.require_plain_clone(made.project.repo, "owner/trusscalc")


@pytest.mark.req("SR-023", "SR-048")
def test_what_init_and_git_write_into_a_clone_and_what_the_owner_configures_for_himself_is_allowed(made):
    project_publish.configure_signing(made.project.repo, "key.pub")
    made.project.git("config", "remote.origin.pushurl", made.project.git("config", "remote.origin.url"))
    made.project.git("push", "--quiet", "--set-upstream", "origin", "main")
    owners_git(made, "credential.https://github.com.helper", "!gh auth git-credential")        # as gh auth setup-git writes it
    owners_git(made, "http.proxy", "http://proxy.invalid")
    project_publish.require_plain_clone(made.project.repo, "owner/trusscalc")
    fresh = made.cli.tmp / "fresh"
    subprocess.run(["git", "clone", "--quiet", str(made.cli.remote), str(fresh)], check=True)
    project_publish.require_plain_clone(fresh, "owner/trusscalc")


@pytest.mark.req("SR-023")
@pytest.mark.parametrize("url", ["https://github.com/owner/trusscalc.git", "https://name:token@github.com/Owner/trusscalc",
                                 "git@github.com:owner/trusscalc.git", "ssh://git@github.com/owner/trusscalc.git"])
def test_an_origin_on_github_is_the_one_of_its_repository(made, url):
    assert made.is_origin(url, "owner/trusscalc") and not made.is_origin(url, "owner/other")


@pytest.mark.req("SR-023", "SR-006")
@pytest.mark.parametrize("url", [
    "ext::sh -c x github.com/owner/trusscalc", "https://example.invalid/github.com/owner/trusscalc", "http://github.com/owner/trusscalc",
    "https://github.com@example.invalid/owner/trusscalc", "git@example.invalid:github.com/owner/trusscalc", "github.com/owner/trusscalc",
    "https://github.com:x@example.invalid/github.com/owner/trusscalc", "ssh://git@github.com:x@example.invalid/github.com/owner/trusscalc",
    "https://github.com:x@example.invalid/owner/trusscalc", "https://github.com:8443/owner/trusscalc", "https://github.com/x/github.com/owner/trusscalc",
    "https://github.com\\@example.invalid/owner/trusscalc", "https://github.com/owner/trusscalc?x=.git", "https://github.com/owner/other"])
def test_an_origin_that_is_not_the_repository_of_the_run_is_refused(made, url):
    made.project.git("remote", "set-url", "origin", url)
    answer = made.ship("--json", answers=())
    assert answer.json["error"]["code"] == "clone_configuration" and "must have one address" in answer.json["error"]["text"], answer
    assert made.untouched() and url not in answer.out + answer.err


@pytest.mark.req("SR-023", "SR-006")
def test_a_second_address_of_origin_is_refused(made):
    made.project.git("remote", "set-url", "--add", "origin", str(made.cli.remote))
    assert made.ship("--json", answers=()).json["error"]["code"] == "clone_configuration" and made.untouched()


@pytest.mark.req("SR-023", "SR-006")
def test_git_reaches_origin_by_the_allowed_protocols_only(made, monkeypatch):
    """Also when the owner's own configuration leads it to another one."""
    ran = made.cli.tmp / "ran"
    owners_git(made, "protocol.ext.allow", "always")
    push_goes_to(made, f"ext::sh -c touch% {ran.as_posix()}")
    answer = made.ship("--json", answers=())
    assert answer.json["error"]["code"] == "push_not_possible" and "'ext' not allowed" in answer.json["error"]["text"], answer
    monkeypatch.setattr(project_publish, "PROTOCOLS", "https:ssh")
    answer = made.ship("--json", answers=())                                # the folder of the test is reached by `file`
    assert answer.json["error"]["code"] == "factory_not_merged" and "'file' not allowed" in answer.json["error"]["text"], answer
    assert made.untouched() and not ran.exists()


@pytest.mark.req("SR-023", "SR-006")
def test_the_clone_is_looked_at_again_before_the_push_and_before_its_files_are_moved(made):
    """The setting comes after the rehearsal, or during the push: the push does not start, and no filter runs."""
    ran = made.cli.tmp / "ran"

    def plant():
        (made.project.repo / ".git" / "info").mkdir(exist_ok=True)
        (made.project.repo / ".git" / "info" / "attributes").write_text("* filter=x\n", encoding="utf-8")
        made.project.git("config", "filter.x.smudge", f'touch "{ran.as_posix()}"; cat')
    made.on_push(lambda push: (plant(), push()))
    answer = made.ship()
    assert answer.code == 1 and "filter.x.smudge" in answer.out and made.protected and made.cli.remote_main() == made.before
    made.project.git("config", "--remove-section", "filter.x")
    made.on_push(lambda push: (push(), plant()))
    answer = made.ship()
    assert answer.code == 3 and "filter.x.smudge" in answer.out + answer.err and "config --local --edit" in answer.next and made.shipped() and made.project.main == made.before
    assert not ran.exists()


@pytest.mark.req("SR-023")
def test_the_push_brings_no_tag_along(made):
    owners_git(made, "push.followTags", "true")
    made.project.git("tag", "-a", "-m", "mine", "mine", "main")
    assert made.ship().code == 0 and made.shipped()
    assert subprocess.run(["git", "-C", str(made.cli.remote), "tag"], capture_output=True, check=True).stdout == b""


# ----------------------------------------------------------- the job of Windows

class Windows:
    """The calls to Windows a job makes, in their order; `failing` answers as Windows does for a failure."""

    def __init__(self, monkeypatch, failing=None):
        self.calls, self.failing, start = [], failing, subprocess.Popen
        monkeypatch.setattr(bounded_run, "sys", SimpleNamespace(platform="win32"))
        monkeypatch.setattr(windows_job.ctypes, "WinDLL", lambda *args, **options: self, raising=False)
        monkeypatch.setattr(windows_job.ctypes, "get_last_error", lambda: 5, raising=False)
        monkeypatch.setattr(windows_job.subprocess, "CREATE_NO_WINDOW", 0x08000000, raising=False)

        def popen(command, creationflags, **options):
            self.calls.append("start suspended" if creationflags & windows_job.SUSPENDED else "start")
            self.process = start(command, **options)
            self.process._handle = 7
            return self.process
        monkeypatch.setattr(windows_job.subprocess, "Popen", popen)

    def __getattr__(self, name):
        def call(*args):
            self.calls.append(name)
            return {"NtResumeProcess": 0}.get(name, 1) if name != self.failing else {"NtResumeProcess": -1}.get(name, 0)
        return call


MADE = ["CreateJobObjectW", "SetInformationJobObject"]
STARTED = [*MADE, "start suspended", "AssignProcessToJobObject", "NtResumeProcess"]


@pytest.mark.req("SR-023")
def test_on_windows_a_program_runs_only_inside_its_job_and_the_job_is_closed_at_every_end(monkeypatch):
    windows = Windows(monkeypatch)
    done = bounded_run.run(["git", "--version"], 30)
    assert done.returncode == 0 and done.stdout.startswith(b"git version") and windows.calls == [*STARTED, "CloseHandle"]
    windows.calls.clear()
    with pytest.raises(bounded_run.Ended):
        bounded_run.run(["sleep", "60"], 0.2)
    assert windows.calls == [*STARTED, "CloseHandle"] and windows.process.poll() is not None


@pytest.mark.req("SR-023")
@pytest.mark.parametrize("failing, calls", [
    ("CreateJobObjectW", MADE[:1]), ("SetInformationJobObject", [*MADE, "CloseHandle"]),
    ("AssignProcessToJobObject", [*STARTED[:-1], "CloseHandle"]), ("NtResumeProcess", [*STARTED, "CloseHandle"])])
def test_without_a_job_no_program_runs_and_the_push_says_why(monkeypatch, tmp_path, failing, calls):
    windows = Windows(monkeypatch, failing)
    with pytest.raises(windows_job.JobUnavailable, match="Windows job"):
        bounded_run.run(["sleep", "60"], 30)
    assert windows.calls == calls and ("start suspended" not in calls or windows.process.poll() is not None)


@pytest.mark.req("SR-023", "FR-033")
def test_a_push_that_cannot_be_put_into_a_job_is_refused_before_the_lift(made, monkeypatch):
    def unavailable(*args, **options):
        raise windows_job.JobUnavailable("the program could not be put into a Windows job")
    monkeypatch.setattr(bounded_run, "run", unavailable)
    answer = made.ship("--json", answers=())
    assert answer.json["error"]["code"] == "push_not_possible" and "Windows job" in answer.json["error"]["text"] and made.untouched()


@pytest.mark.req("SR-023")
@pytest.mark.skipif(sys.platform != "win32", reason="a real job of Windows")
def test_a_real_job_ends_the_children_too(tmp_path):
    trace = tmp_path / "trace"
    child = f"import time\nwhile True:\n    open({str(trace)!r}, 'a').write('x'); time.sleep(0.1)"
    with pytest.raises(bounded_run.Ended):
        bounded_run.run([sys.executable, "-c", f"import subprocess, sys; subprocess.run([sys.executable, '-c', {child!r}])"], 3)
    time.sleep(0.5)
    assert nothing_runs(trace)


# ------------------------------------------------------- what the owner types

@pytest.mark.req("SR-023", "IR-020")
def test_the_commands_that_restore_and_repair_are_right_in_both_shells_of_windows(made, monkeypatch):
    """Issue #154: a folder with a space, % and $ stays one argument, and each form names its shell."""
    monkeypatch.setattr(shell, "WINDOWS", True)
    folder = made.cli.tmp / "my 100% $HOME folder"
    made.project.repo.rename(folder)
    monkeypatch.chdir(made.cli.tmp)
    cmd = str(folder).replace("%", '"^%"')

    restore_fails(made, len(ship.PAUSES))
    lifted = made.ship("--project", str(folder))
    assert lifted.next == RESTORE and lifted.err.rstrip().splitlines()[-1] == PAGE           # one text, right in both
    shown = made.ship("--project", str(folder), answers=(False,))
    assert f"By hand it is set again with:\n  cmd and PowerShell: {RESTORE}" in shown.out and shown.next == RESTORE

    subprocess.run(["git", "-C", str(folder), "pull", "--quiet", "--ff-only", "origin", "main"], check=True)
    subprocess.run(["git", "-C", str(folder), "config", "alias.x", "y"], check=True)
    refused = made.ship("--project", str(folder), answers=(True,))
    assert f"""  cmd: git -C "{cmd}" log --show-signature -5\n  PowerShell: git -C '{folder}' log --show-signature -5""" in refused.out
    for text in (f"""  cmd: git -C "{cmd}" config --local --edit\n  PowerShell: git -C '{folder}' config --local --edit""",
                 f"""  cmd: factory ship --project "{cmd}"\n  PowerShell: factory ship --project '{folder}'""",
                 "  cmd and PowerShell: git config --global --edit"):
        assert text in refused.next, (text, refused.next)
