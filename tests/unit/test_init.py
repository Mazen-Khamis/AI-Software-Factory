"""Tests of `factory init`, the local part (RC-010: FR-175, FR-176, IR-029, SR-048).

Temporary repositories, throwaway keys and the fake of GitHub only. Nothing
reaches a network, no key signs anything, and every run of `init` is checked
for what it did not do: no file beyond the plan, no branch, no commit, no
writing call of GitHub.
"""

import json
import re
import subprocess
from pathlib import Path

import pytest
import yaml

import factory.verification
from factory import project_init
from factory.cli import app, commands, guard
from factory.project_init import (
    BLOCKED, CONFIRM, DIFFERS, FILE, GITHUB, INCOMPLETE, KEY, MISSING, NONE, PRESENT, READY, REMOTE, SAME, UNAVAILABLE,
    Baseline, Clone, Inputs, Plan, Step, owner_key, steps_of, unavailable, wanted_files,
)
from factory.project_setup import shipped_files
from factory.records_branch import FRAME_PATH, SIGNERS_PATH
from factory.session import POLICY_PATH, SIGNATURE_PATH
from helpers.cli_project import REPO, Answer, CliProject
from helpers.fake_github import FakeGitHub
from helpers.records_project import keygen, public, signed_policy

WRITING = {"create_pull_request", "add_label", "remove_label", "comment", "close_pull_request", "merge_pull_request"}
POLICY = b"schema: factory/policy/1\nproject: trusscalc\nsession:\n  approves: [change]\n  tasks: all\n  max_hours: 4\n  max_approvals: 10\n"
SHIPPED = sorted(shipped_files())
OWN = [FRAME_PATH, SIGNERS_PATH, POLICY_PATH]


def set_up_clone(**changes):
    """A clone as `observe_clone` sees a project that is set up completely."""
    files = {path: (PRESENT, PRESENT) for path in OWN} | {path: (SAME, SAME) for path in SHIPPED}
    fields = dict(folder="C:/clone", is_repository=True, head_branch="main", remote_url="https://github.com/owner/trusscalc.git",
                  repository="owner/trusscalc", local_main="a" * 40, remote_main="a" * 40, main_ahead=0, local_records=True,
                  remote_records=True, files=files, signers=b"owner@role-human ssh-ed25519 AAAAC3Nza\n", signed_policy=True)
    return Clone(**{**fields, **changes})


def set_up_baseline(**changes):
    return Baseline(**{**dict(protection=[], records_rules=[], permissions=[], secret_scanning=[], event_policy=[], signing_key=[]),
                       **changes})


def by_id(steps):
    return {step.id: step for step in steps}


# ------------------------------------------------------------- the planner, pure

@pytest.mark.req("FR-175", "IR-029")
def test_a_clone_and_a_github_that_are_set_up_give_a_plan_in_which_every_step_is_ok_and_nothing_is_planned():
    steps = steps_of(set_up_clone(), set_up_baseline(), {}, {})
    assert [step.id for step in steps] == ["repository", "remote", "default-branch", *(f"file {p}" for p in OWN + SHIPPED),
                                           "commit", "records-branch", "github protection main", "github ruleset factory-records",
                                           "github workflow permissions", "github secret scanning", "github event policy",
                                           "github signing key"]
    assert all(step.state == "ok" and not step.work and not step.blocked for step in steps), [s for s in steps if s.state != "ok"]
    assert Plan("owner/trusscalc", tuple(steps), {}).result == READY


@pytest.mark.req("FR-176", "SR-048")
def test_missing_files_are_to_do_a_file_with_other_content_blocks_and_a_github_item_that_differs_is_the_next_run(tmp_path):
    files = dict(set_up_clone().files)
    files[".github/workflows/approval-gate.yml"] = (MISSING, MISSING)                   # a fresh clone
    files[".factory/gate/approval_gate.py"] = (DIFFERS, MISSING)                        # the owner's own file
    files[".github/workflows/verify-trusted.yml"] = (SAME, DIFFERS)                     # an older factory on main
    files[POLICY_PATH] = (MISSING, MISSING)
    clone = set_up_clone(files=files, signed_policy=False)
    human, recorder = keygen(tmp_path, "h"), keygen(tmp_path, "r")
    wanted, reasons = wanted_files(clone, Inputs(agent="test", human_public_key=public(human), recording_public_key=public(recorder)))
    steps = by_id(steps_of(clone, set_up_baseline(protection=["main has no protection rule"]), wanted, reasons))

    gate = steps["file .github/workflows/approval-gate.yml"]
    assert gate.state == "to do" and gate.work == "write .github/workflows/approval-gate.yml" and gate.authority == CONFIRM
    assert steps[f"file {POLICY_PATH}"].state == "to do"
    own = steps["file .factory/gate/approval_gate.py"]
    assert own.state == BLOCKED and own.blocked and "replaces no file" in own.diagnosis and own.work == ""
    older = steps["file .github/workflows/verify-trusted.yml"]
    assert older.state == BLOCKED and "ADR-0008" in older.diagnosis and older.observed == "on main with other content"
    protection = steps["github protection main"]
    assert protection.state == "next run" and protection.kind == REMOTE and protection.authority == GITHUB
    assert protection.observed == "main has no protection rule" and protection.work.startswith("set the protection rule of main")
    assert "never lowers" in protection.diagnosis
    assert Plan("owner/trusscalc", tuple(steps.values()), {}).result == BLOCKED


@pytest.mark.req("FR-176", "SR-048")
def test_github_that_does_not_answer_is_unavailable_and_blocks_never_ok():
    steps = by_id(steps_of(set_up_clone(), unavailable("gh api GET repos/owner/trusscalc failed with exit status 1: no token"), {}, {}))
    github_steps = [step for step in steps.values() if step.id.startswith("github ")]
    assert len(github_steps) == 6
    assert all(step.observed == UNAVAILABLE and step.blocked and step.state == BLOCKED for step in github_steps)
    assert all("no token" in step.diagnosis for step in github_steps)
    assert Plan("owner/trusscalc", tuple(steps.values()), {}).result == BLOCKED
    one = set_up_baseline(event_policy="unavailable: HTTP 404")
    steps = by_id(steps_of(set_up_clone(), one, {}, {}))
    assert steps["github event policy"].blocked and steps["github protection main"].state == "ok"


@pytest.mark.req("FR-175", "SR-048")
def test_frame_and_signers_need_the_adapter_and_both_public_keys_and_the_files_hold_no_private_key(tmp_path):
    clone = set_up_clone(files={path: (MISSING, MISSING) for path in OWN + SHIPPED}, signers=None, signed_policy=False)
    files, reasons = wanted_files(clone, Inputs())
    assert set(reasons) == {FRAME_PATH, SIGNERS_PATH} and "--agent" in reasons[FRAME_PATH] and ".pub" in reasons[SIGNERS_PATH]
    assert set(files) == set(SHIPPED) | {POLICY_PATH}                                 # what can be made without them
    steps = by_id(steps_of(clone, set_up_baseline(), files, reasons))
    assert steps[f"file {FRAME_PATH}"].blocked and steps[f"file {FRAME_PATH}"].diagnosis == reasons[FRAME_PATH]
    assert steps[f"file {SIGNERS_PATH}"].blocked and steps[f"file {POLICY_PATH}"].state == "to do"

    human, recorder = keygen(tmp_path, "h"), keygen(tmp_path, "r")
    files, reasons = wanted_files(clone, Inputs(agent="test", human_public_key=public(human), recording_public_key=public(recorder)))
    assert reasons == {} and set(files) == set(SHIPPED) | set(OWN)
    frame = yaml.safe_load(files[FRAME_PATH])
    assert frame["project"] == "trusscalc" and frame["agent"] == "test" and frame["confidentiality"] == "open"
    assert files[SIGNERS_PATH] == f"owner@role-human {public(human)}\nfactory@role-factory {public(recorder)}\n".encode()
    assert yaml.safe_load(files[POLICY_PATH]) == {"schema": "factory/policy/1", "project": "trusscalc",
                                                  "session": {"approves": ["change"], "tasks": "all", "max_hours": 4, "max_approvals": 10}}
    assert b"PRIVATE KEY" not in b"".join(files.values())
    assert owner_key(files[SIGNERS_PATH], Inputs(), 1_800_000_000) == public(human)
    assert owner_key(None, Inputs(human_public_key=public(human) + " comment"), 0) == public(human)
    assert owner_key(None, Inputs(), 0) is None


@pytest.mark.req("FR-175")
@pytest.mark.parametrize("changes,state,says", [
    (dict(head_branch="wp/other"), BLOCKED, "git switch main"),
    (dict(head_branch=None), BLOCKED, "detached"),
    (dict(remote_main=UNAVAILABLE), BLOCKED, "did not answer"),
    (dict(local_main=None, remote_main=None, main_ahead=None), "ok", "first commit"),
    (dict(local_main=None, main_ahead=None), BLOCKED, "git fetch origin main:main"),
    (dict(main_ahead=2), "owner", "git push origin main"),
    (dict(remote_main=None, main_ahead=None), "owner", "git push origin main"),
    (dict(remote_main="b" * 40, main_ahead=None), BLOCKED, "together"),
])
def test_the_default_branch_step_names_what_keeps_main_from_being_the_one_of_origin(changes, state, says):
    step = by_id(steps_of(set_up_clone(**changes), set_up_baseline(), {}, {}))["default-branch"]
    assert step.state == state and says in step.observed + " " + step.diagnosis, step


@pytest.mark.req("FR-175")
def test_the_commit_and_the_records_branch_are_steps_of_the_owner_with_their_commands():
    files = dict(set_up_clone().files)
    files[FRAME_PATH] = files[SIGNERS_PATH] = (PRESENT, MISSING)
    steps = by_id(steps_of(set_up_clone(files=files, local_records=False, remote_records=False), set_up_baseline(), {}, {}))
    commit = steps["commit"]
    assert commit.state == "owner" and commit.kind == KEY and commit.authority == CONFIRM
    assert commit.observed == "2 files of the factory are not on main" and "commit -S" in commit.diagnosis
    assert steps[f"file {FRAME_PATH}"].state == "ok" and steps[f"file {FRAME_PATH}"].observed == "in the working tree, not on main yet"
    records = steps["records-branch"]
    assert records.state == "owner" and "recording key" in records.work and "next run" in records.diagnosis
    assert by_id(steps_of(set_up_clone(local_records=True, remote_records=False), set_up_baseline(), {}, {}))["records-branch"].diagnosis \
        == "git push origin factory-records"
    fetch = by_id(steps_of(set_up_clone(local_records=False), set_up_baseline(), {}, {}))["records-branch"]
    assert fetch.authority == NONE and fetch.diagnosis == "git fetch origin factory-records:factory-records"
    key = by_id(steps_of(set_up_clone(), set_up_baseline(signing_key=["the key of owner@role-human is not an SSH signing key"]), {}, {}))["github signing key"]
    assert key.state == "owner" and key.authority == GITHUB and "gh ssh-key add --type signing" in key.diagnosis


@pytest.mark.req("FR-175")
def test_a_folder_that_is_no_repository_has_one_blocked_step_and_the_plan_is_blocked(tmp_path):
    made = project_init.plan(tmp_path, None, Inputs())
    assert [step.id for step in made.steps] == ["repository"] and made.steps[0].blocked and made.result == BLOCKED
    assert "deferred" in made.steps[0].diagnosis and made.files == {}


# ------------------------------------------------------------ the clone, observed

def git(folder, *args):
    done = subprocess.run(["git", "-C", str(folder), "-c", "user.name=test", "-c", "user.email=test@example.invalid",
                           "-c", "commit.gpgsign=false", "-c", "core.autocrlf=false", *args], capture_output=True, text=True)
    assert done.returncode == 0, done.stderr
    return done.stdout.strip()


class Fresh:
    """A clone of a repository on GitHub that is no project yet: one commit on main, a remote, two keys, the fake of GitHub."""

    def __init__(self, tmp_path, monkeypatch, capsys):
        self.tmp, self.capsys, self.monkeypatch = tmp_path, capsys, monkeypatch
        self.repo = tmp_path / "clone"
        self.repo.mkdir()
        git(tmp_path, "init", "-q", "-b", "main", str(self.repo))
        (self.repo / "README.md").write_bytes(b"a project\n")
        git(self.repo, "add", "README.md")
        git(self.repo, "commit", "-q", "-m", "first")
        self.remote = tmp_path / "origin.git"
        git(tmp_path, "init", "-q", "--bare", "-b", "main", str(self.remote))
        git(self.repo, "remote", "add", "origin", "https://github.com/owner/trusscalc.git")
        git(self.repo, "remote", "set-url", "--push", "origin", str(self.remote))
        git(self.repo, "config", "url." + str(self.remote).replace("\\", "/") + ".insteadOf", "https://github.com/owner/trusscalc.git")
        git(self.repo, "push", "-q", "origin", "main")
        self.human, self.recording = keygen(tmp_path, "human"), keygen(tmp_path, "recording")
        self.github = FakeGitHub()
        self.github.set_up(public(self.human))
        self.answers, self.questions = [], []
        monkeypatch.setattr(factory.verification, "GhCli", lambda name, *more: self.github)
        monkeypatch.setattr(guard, "problem", lambda folder=None: None)
        monkeypatch.setattr(commands, "stdin_is_terminal", lambda: True)
        monkeypatch.setattr(commands, "confirm", self.confirm, raising=False)
        monkeypatch.setenv("USERPROFILE", str(tmp_path / "home"))
        monkeypatch.setenv("FACTORY_HUMAN_KEY", str(self.human))
        monkeypatch.setenv("FACTORY_RECORDING_KEY", str(self.recording))
        for name in ("FACTORY_PROJECT", "FACTORY_GH", "NO_COLOR"):
            monkeypatch.delenv(name, raising=False)
        monkeypatch.chdir(self.repo)

    def confirm(self, out, question):
        self.questions.append(question)
        return self.answers.pop(0)

    def factory(self, *arguments):
        """Call `factory` in the clone. `--repo` names the repository, as the CLI tests do: the remote is a local path here."""
        self.capsys.readouterr()
        code = app.main([str(a) for a in arguments] + ["--repo", REPO])
        shown = self.capsys.readouterr()
        return Answer(code, shown.out, shown.err, list(arguments))

    def refs(self):
        return git(self.repo, "for-each-ref", "--format=%(refname) %(objectname)") + "\n" + \
            git(self.remote, "for-each-ref", "--format=%(refname) %(objectname)")

    def tree(self):
        return sorted(str(p.relative_to(self.repo)).replace("\\", "/") for p in self.repo.rglob("*") if p.is_file() and ".git" not in p.parts)

    def staged(self):
        return git(self.repo, "diff", "--cached", "--name-only").split()


@pytest.fixture
def fresh(tmp_path, monkeypatch, capsys):
    return Fresh(tmp_path, monkeypatch, capsys)


def steps_shown(answer):
    """id -> state, from the JSON or the text of an answer."""
    if answer.arguments and "--json" in answer.arguments:
        return {step["id"]: step["state"] for step in answer.json["data"]["plan"]}
    return {m.group(1): m.group(2) for m in re.finditer(r"^(\S[^\n]*?)\s{2,}(ok|to do|next run|owner|BLOCKED)\s{2,}", answer.out, re.M)}


@pytest.mark.req("FR-175")
def test_observe_clone_sees_a_fresh_clone_with_its_remote_and_nothing_of_the_factory(fresh):
    clone = project_init.observe_clone(fresh.repo)
    assert clone.is_repository and clone.head_branch == "main" and clone.repository == "owner/trusscalc"
    assert clone.local_main == clone.remote_main == git(fresh.repo, "rev-parse", "main") and clone.main_ahead == 0
    assert not clone.local_records and clone.remote_records is False and clone.signers is None and not clone.signed_policy
    assert set(clone.files) == set(OWN) | set(SHIPPED) and set(clone.files.values()) == {(MISSING, MISSING)}
    assert project_init.observe_clone(fresh.repo / "no-such-folder").is_repository is False


# ----------------------------------------------------------------- dry run

@pytest.mark.req("FR-176", "SR-048")
def test_dry_run_on_a_fresh_clone_plans_the_files_and_changes_nothing(fresh):
    before = fresh.refs(), fresh.tree()
    answer = fresh.factory("init", "--dry-run", "--agent", "test")
    assert answer.code == 0, answer
    shown = steps_shown(answer)
    assert all(shown[f"file {path}"] == "to do" for path in OWN + SHIPPED), shown
    assert shown["repository"] == shown["remote"] == shown["default-branch"] == "ok"
    assert shown["commit"] == "ok" and shown["records-branch"] == "owner"           # no file yet to commit; the branch is the owner's
    assert all(shown[f"github {item}"] == "ok" for item in ("protection main", "ruleset factory-records", "workflow permissions",
                                                            "secret scanning", "event policy", "signing key"))
    assert shown["check"] == "ok" and "not run" in answer.out
    assert "Plan: SETUP INCOMPLETE (a dry run: nothing was changed)" in answer.out
    assert answer.next == "factory init"
    assert (fresh.refs(), fresh.tree()) == before and fresh.staged() == []
    assert not WRITING & set(fresh.github.calls), fresh.github.calls
    assert public(fresh.human).split()[1] not in answer.text and "PRIVATE" not in answer.text

    made = fresh.factory("init", "--dry-run", "--agent", "test", "--json").json
    assert made["command"] == "init" and made["outcome"] == "done"
    data = made["data"]
    assert data["dry_run"] is True and data["result"] == INCOMPLETE and data["repository"] == "owner/trusscalc" and data["written"] == []
    assert {s["id"] for s in data["plan"] if s["state"] == "to do"} == {f"file {p}" for p in OWN + SHIPPED}
    assert (fresh.refs(), fresh.tree()) == before


@pytest.mark.req("FR-176")
def test_dry_run_on_a_non_compliant_repository_lists_exactly_the_differences(fresh):
    fresh.github.protect(enforce_admins={"enabled": False})
    fresh.github.permissions["default_workflow_permissions"] = "write"
    (fresh.repo / ".github" / "workflows").mkdir(parents=True)
    (fresh.repo / ".github" / "workflows" / "verify-trusted.yml").write_bytes(b"name: something else\n")
    answer = fresh.factory("init", "--dry-run", "--agent", "test")
    shown = steps_shown(answer)
    assert answer.code == 1 and "REFUSED (init_blocked)" in answer.out and "Plan: BLOCKED" in answer.out
    assert shown["file .github/workflows/verify-trusted.yml"] == "BLOCKED" and "replaces no file" in answer.out
    assert shown["github protection main"] == "next run" and "administrators" in answer.out
    assert shown["github workflow permissions"] == "next run" and "not read-only" in answer.out
    assert shown["github secret scanning"] == shown["github event policy"] == "ok"
    assert fresh.tree() == [".github/workflows/verify-trusted.yml", "README.md"] and fresh.staged() == []
    assert not WRITING & set(fresh.github.calls)


@pytest.mark.req("FR-176", "SR-048")
def test_dry_run_without_github_access_shows_every_github_item_as_unavailable_and_blocks(fresh):
    fresh.github.offline_only = True
    answer = fresh.factory("init", "--dry-run", "--agent", "test", "--json")
    assert answer.code == 1
    made = answer.json
    assert made["outcome"] == "refused" and made["error"]["code"] == "init_blocked" and made["data"]["result"] == BLOCKED
    github_steps = [s for s in made["data"]["plan"] if s["id"].startswith("github ")]
    assert len(github_steps) == 6 and all(s["observed"] == UNAVAILABLE and s["blocked"] for s in github_steps)
    assert "ok" not in {s["state"] for s in github_steps}
    assert fresh.staged() == [] and fresh.tree() == ["README.md"]


@pytest.mark.req("SR-048")
def test_dry_run_runs_from_any_install_and_init_without_it_asks_the_guard_before_anything_else(fresh, monkeypatch):
    monkeypatch.setattr(guard, "problem", lambda folder=None: "it is on the branch 'wp/a1-init-local', not on main")
    assert fresh.factory("init", "--dry-run", "--agent", "test").code == 0

    def asked(*args, **kwargs):
        raise AssertionError("GitHub was asked before the guard had passed")
    monkeypatch.setattr(factory.verification, "GhCli", asked)
    answer = fresh.factory("init", "--agent", "test")
    assert answer.code == 3 and "checkout_not_released" not in answer.out and "not on main" in answer.err
    assert fresh.tree() == ["README.md"] and fresh.staged() == []


@pytest.mark.req("FR-175")
def test_init_takes_the_working_directory_and_never_the_project_of_the_configuration_file(fresh, tmp_path):
    home = tmp_path / "home" / ".factory"
    home.mkdir(parents=True)
    other = tmp_path / "other"
    other.mkdir()
    (home / "config.toml").write_text(f'project = "{str(other).replace(chr(92), "/")}"\n', encoding="utf-8")
    answer = fresh.factory("init", "--dry-run", "--agent", "test")
    assert answer.code == 0 and answer.project_line == f"project: {fresh.repo.resolve()} (the working directory)"
    assert fresh.factory("inbox").project_line.endswith("(the configuration file " + str(home / "config.toml") + ")")


# ------------------------------------------------------------- the real run

@pytest.mark.req("FR-175", "SR-048")
def test_init_writes_the_missing_files_after_one_confirmation_stages_exactly_them_and_is_safe_to_repeat(fresh):
    (fresh.repo / "notes.txt").write_bytes(b"unrelated, not staged\n")
    refs = fresh.refs()
    fresh.answers.append(True)
    answer = fresh.factory("init", "--agent", "test")
    assert answer.code == 0, answer
    assert fresh.answers == [] and fresh.questions == [f"Write 11 files into {fresh.repo.resolve()} and stage them? [y/N]"]
    written = sorted(OWN + SHIPPED)
    assert f"written and staged: {', '.join(written)}" in answer.out
    assert fresh.staged() == written and fresh.tree() == sorted(written + ["README.md", "notes.txt"])
    assert fresh.refs() == refs                                                       # no branch, no commit
    assert not WRITING & set(fresh.github.calls)
    shown = steps_shown(answer)
    assert all(shown[f"file {path}"] == "ok" for path in written) and shown["commit"] == "owner"
    assert "Result: SETUP INCOMPLETE" in answer.out and answer.next.startswith("commit: commit the staged files")
    frame = yaml.safe_load((fresh.repo / FRAME_PATH).read_bytes())
    assert frame == {"schema": "factory/frame/1", "project": "trusscalc", "owner": "owner@role-human",
                     "approvers": ["owner@role-human"], "confidentiality": "open", "agent": "test"}
    signers = (fresh.repo / SIGNERS_PATH).read_bytes()
    assert signers == f"owner@role-human {public(fresh.human)}\nfactory@role-factory {public(fresh.recording)}\n".encode()
    for path in SHIPPED:
        assert (fresh.repo / path).read_bytes() == shipped_files()[path]
    assert all(b"PRIVATE KEY" not in (fresh.repo / path).read_bytes() for path in written)

    (fresh.repo / FRAME_PATH).write_bytes(b"schema: factory/frame/1\nproject: trusscalc\nowner: owner@role-human\n"
                                          b"approvers: [owner@role-human]\nconfidentiality: open\nagent: test\nnote: mine\n")
    again = fresh.factory("init", "--agent", "test")                                  # nothing to write: no question
    assert again.code == 0 and "written and staged" not in again.out and fresh.answers == []
    assert fresh.staged() == written and (fresh.repo / FRAME_PATH).read_bytes().endswith(b"note: mine\n")   # never replaced
    assert fresh.refs() == refs


@pytest.mark.req("FR-175")
def test_a_run_that_stops_at_a_file_another_program_holds_keeps_what_it_wrote_and_the_next_run_continues(fresh, monkeypatch):
    real = Path.write_bytes
    holding = fresh.repo / ".factory" / "frame.yaml"

    def write_bytes(self, data):
        if self.resolve() == holding.resolve():
            raise PermissionError(13, "The process cannot access the file because it is being used by another process")
        return real(self, data)
    monkeypatch.setattr(Path, "write_bytes", write_bytes)
    fresh.answers.append(True)
    answer = fresh.factory("init", "--agent", "test")
    assert answer.code == 3 and "environment: .factory/frame.yaml could not be written: another program holds it" in answer.err
    assert "4 files were written before it and stay" in answer.err and answer.next == "factory init"
    before_it = [p for p in sorted(OWN + SHIPPED) if p < FRAME_PATH]                 # the agent files and allowed_signers
    assert len(before_it) == 4 and fresh.staged() == [] and fresh.tree() == sorted(before_it + ["README.md"])

    monkeypatch.setattr(Path, "write_bytes", real)
    fresh.answers.append(True)
    answer = fresh.factory("init", "--agent", "test")
    assert answer.code == 0 and fresh.questions[-1].startswith("Write 7 files")
    assert fresh.staged() == sorted(OWN + SHIPPED)                                    # the four of the run before are staged too


@pytest.mark.req("FR-175", "SR-048")
def test_init_writes_nothing_without_a_yes_and_nothing_without_a_terminal(fresh, monkeypatch):
    fresh.answers.append(False)
    answer = fresh.factory("init", "--agent", "test")
    assert answer.code == 0 and "nothing was written" in answer.out and answer.next == "factory init"
    assert fresh.tree() == ["README.md"] and fresh.staged() == []
    monkeypatch.setattr(commands, "stdin_is_terminal", lambda: False)
    answer = fresh.factory("init", "--agent", "test", "--json")
    assert answer.code == 3 and answer.json["error"]["code"] == "no_terminal"
    assert fresh.tree() == ["README.md"]


@pytest.mark.req("FR-175")
def test_after_the_owners_commit_the_files_are_on_main_and_only_the_owner_steps_remain(fresh):
    fresh.answers.append(True)
    assert fresh.factory("init", "--agent", "test").code == 0
    git(fresh.repo, "commit", "-q", "-m", "Set up the factory")
    answer = fresh.factory("init", "--agent", "test", "--json")
    data = answer.json["data"]
    states = {s["id"]: s for s in data["plan"]}
    assert all(states[f"file {path}"]["observed"] == "on main" for path in OWN + SHIPPED)
    assert states["commit"]["state"] == "ok" and states["default-branch"]["state"] == "owner"
    assert states["default-branch"]["observed"].endswith("1 commits that origin lacks") and states["default-branch"]["diagnosis"] == "git push origin main"
    assert states["records-branch"]["state"] == "owner" and states[f"file {POLICY_PATH}"]["diagnosis"].startswith("not signed yet")
    assert data["result"] == INCOMPLETE and data["written"] == []


# ------------------------------------------------------ a project like trusscalc

@pytest.fixture
def trusscalc(tmp_path, monkeypatch, capsys):
    """A project set up as trusscalc is: shipped files, frame and signers on main, a signed policy, both branches on origin."""
    made = CliProject(tmp_path, monkeypatch, capsys)
    made.project.commit("main", {POLICY_PATH: POLICY, SIGNATURE_PATH: signed_policy(made.project.human, POLICY, tmp_path / "sig")})
    made.project.git("push", "--quiet", "origin", "refs/heads/main:refs/heads/main")
    made.project.git("reset", "--quiet", "--hard", "main")
    return made


@pytest.mark.req("FR-175", "IR-029")
def test_a_repository_set_up_as_trusscalc_gives_no_planned_change_and_is_ready(trusscalc):
    refs = trusscalc.project.git("for-each-ref")
    tree = sorted(p.name for p in trusscalc.project.repo.rglob("*") if p.is_file() and ".git" not in p.parts)
    for arguments in (("init", "--dry-run"), ("init",), ("init", "--json")):
        answer = trusscalc.factory(*arguments)
        assert answer.code == 0, answer
        if "--json" in arguments:
            data = answer.json["data"]
            assert data["result"] == READY and data["written"] == [] and data["dry_run"] is False
            assert all(s["state"] == "ok" and not s["work"] for s in data["plan"]), [s for s in data["plan"] if s["state"] != "ok"]
            assert [s["id"] for s in data["plan"]][-1] == "check" and data["plan"][-1]["observed"] == "passed"
        else:
            assert set(steps_shown(answer).values()) == {"ok"} and f"{'Plan' if '--dry-run' in arguments else 'Result'}: READY" in answer.out
    assert trusscalc.project.git("for-each-ref") == refs and trusscalc.project.git("status", "--porcelain") == ""
    assert sorted(p.name for p in trusscalc.project.repo.rglob("*") if p.is_file() and ".git" not in p.parts) == tree
    assert not WRITING & set(trusscalc.github.calls), trusscalc.github.calls


@pytest.mark.req("IR-029")
def test_on_trusscalc_a_setting_that_is_lowered_is_named_by_init_and_by_doctor_alike(trusscalc, monkeypatch):
    monkeypatch.setattr(commands, "tool_version", lambda executable, *arguments: "gh version 2.102.0 (2026-01-01)")
    trusscalc.github.protect(allow_force_pushes={"enabled": True})
    trusscalc.github.rules["factory-records"] = [{"type": "deletion"}]
    answer = trusscalc.factory("init", "--dry-run", "--json")
    steps = {s["id"]: s for s in answer.json["data"]["plan"]}
    assert steps["github protection main"]["observed"] == "the protection rule of main allows a force push"
    assert steps["github ruleset factory-records"]["observed"] == ('no active ruleset of factory-records has the rule "block force pushes"; '
                                                                   'no active ruleset of factory-records has the rule "require linear history"')
    assert steps["check"]["observed"].startswith("not run")                            # steps are open: the check waits
    doctor = trusscalc.factory("doctor", "--json").json["data"]
    rules = next(c for c in doctor["checks"] if c["name"].startswith("rules of the project"))
    assert not rules["ok"] and "allows a force push" in rules["detail"] and "block force pushes" in rules["detail"]
