"""Tests of `factory project create` (RC-025, ADR-0029): FR-200 for the five steps, their failure and the attempt after it,
SR-058 for what the command center may ask for.

GitHub is replaced: `FakeGitHub` makes the repository as a bare repository in the temporary folder, and one line of a Git
configuration of the test leads the address on GitHub to it. The keys are throwaway keys. Nothing here reaches the network.
"""

import json
import os

import pytest

import factory.verification
from factory import project_publish, project_setup
from factory.application import guard, new_project, project_create, registry, seams
from factory.center.adapters import MockAdapter
from factory.cli import app, commands
from factory.verification import GitHubError
from helpers.cli_project import Answer, CliProject
from helpers.fake_github import FakeGitHub
from helpers.init_clone import git
from helpers.records_project import keygen, public
from test_portfolio import registered

TEXT = "Checks steel plates under a load on their surface."
STEPS = ["repository", "clone", "init", "push", "register"]
SECRET = "ghp_" + "a1B2" * 9                             # the form of a token; it opens nothing


class Workspace:
    """A person at the terminal with a projects folder, two keys and an account on GitHub that has no repository `plates`."""

    def __init__(self, tmp_path, monkeypatch, capsys):
        self.monkeypatch, self.capsys = monkeypatch, capsys
        self.projects, self.remote, self.state = tmp_path / "projects", tmp_path / "origin.git", tmp_path / "home" / ".factory"
        self.folder = self.projects / "plates"
        self.projects.mkdir()
        self.state.mkdir(parents=True)
        self.configure(f"projects_folder = '{self.projects}'\n")
        self.human, self.recording = keygen(tmp_path, "human"), keygen(tmp_path, "recording")
        self.github = FakeGitHub()
        self.github.set_up(public(self.human))
        self.github.protection, self.github.run_counts = None, {"verify-trusted.yml": 0, "approval-gate.yml": 0}
        self.github.exists, self.github.remote = False, self.remote
        self.questions, self.answer = [], lambda question: True
        (tmp_path / "gitconfig").write_text(f'[url "{self.remote.as_posix()}"]\n\tinsteadOf = https://github.com/owner/plates.git\n', encoding="utf-8")
        monkeypatch.setattr(factory.verification, "GhCli", lambda name, *more: self.github)
        monkeypatch.setattr(guard, "problem", lambda folder=None: None)
        monkeypatch.setattr(seams, "stdin_is_terminal", lambda: True)
        monkeypatch.setattr(commands, "confirm", self.confirm, raising=False)
        for name, value in {"USERPROFILE": tmp_path / "home", "GIT_CONFIG_GLOBAL": tmp_path / "gitconfig", "FACTORY_HUMAN_KEY": self.human,
                            "FACTORY_RECORDING_KEY": self.recording, "GIT_AUTHOR_NAME": "owner", "GIT_COMMITTER_NAME": "owner",
                            "GIT_AUTHOR_EMAIL": "owner@example.invalid", "GIT_COMMITTER_EMAIL": "owner@example.invalid"}.items():
            monkeypatch.setenv(name, str(value))
        for name in ("FACTORY_PROJECT", "FACTORY_GH", "FACTORY_CONFIG"):
            monkeypatch.delenv(name, raising=False)
        monkeypatch.chdir(tmp_path)

    def configure(self, text):
        (self.state / "config.toml").write_text(text, encoding="utf-8")

    def confirm(self, out, question):
        self.questions.append(question)
        return self.answer(question)

    def create(self, name="plates", level="open", text=TEXT, *more):
        self.capsys.readouterr()
        words = ["project", "create", name, "--confidentiality", level, f"--description={text}", *more, "--json"]
        code = app.main(words)
        shown = self.capsys.readouterr()
        return Answer(code, shown.out, shown.err, words)

    def made(self):
        """How often GitHub was asked to create a repository."""
        return self.github.calls.count("create_repository")

    def nothing_happened(self):
        return not set(self.github.calls) & FakeGitHub.WRITES and list(self.projects.iterdir()) == [] and registry.read() == []


@pytest.fixture
def desk(tmp_path, monkeypatch, capsys):
    return Workspace(tmp_path, monkeypatch, capsys)


def states(answer):
    return [step["state"] for step in answer.json["data"]["steps"]]


def stopped_at(answer, step):
    """The answer names the step that failed, and the ones before it as done."""
    number = STEPS.index(step)
    assert states(answer) == ["done"] * number + ["failed"] + ["not_started"] * (4 - number), answer.json
    error = answer.json["error"]
    assert error["code"] == "project_step_failed" and f"the step {step} (" in error["text"] and "Nothing was deleted" in error["text"]
    assert answer.json["next"]["command"].startswith("factory project create plates --confidentiality open")
    return error["text"]


def finished(desk):
    """The next attempt does what was left and nothing twice."""
    answer = desk.create()
    assert answer.code == 0 and states(answer) == ["done"] * 5, answer
    assert desk.github.sent.count(("create_repository", {"name": "plates", "description": TEXT, "private": False})) == 1
    assert git(desk.folder, "rev-list", "--count", "main") == "1" and len(registry.read()) == 1
    return answer


# ---------------------------------------------------------------- the five steps

@pytest.mark.req("FR-200", "SR-058")
def test_the_five_steps_run_in_their_order_after_one_confirmation_that_shows_everything(desk):
    order = []
    for module, name in ((project_publish, "clone"), (project_publish, "commit_signed"), (project_publish, "push")):
        real = getattr(module, name)
        desk.monkeypatch.setattr(module, name, lambda *a, _real=real, _name=name, **k: (order.append(_name), _real(*a, **k))[1])
    real_write, real_create = registry.write, desk.github.create_repository
    desk.monkeypatch.setattr(registry, "write", lambda folders: (order.append("register"), real_write(folders))[1])
    desk.github.create_repository = lambda body: (order.append("repository"), real_create(body))[1]
    answer = desk.create()
    assert answer.code == 0, answer
    assert list(dict.fromkeys(order)) == ["repository", "clone", "commit_signed", "push", "register"]
    assert [step["step"] for step in answer.json["data"]["steps"]] == STEPS and states(answer) == ["done"] * 5
    assert desk.questions[0] == "Create the project plates? [y/N]"
    for shown in ("public repository owner/plates", str(desk.folder), "open", TEXT, "everybody can read it", *project_create.STEPS.values()):
        assert shown in " ".join(answer.err.split()), shown                      # also with --json


@pytest.mark.req("FR-200")
def test_what_is_made_is_a_project_the_factory_takes_and_its_readme_holds_the_description(desk):
    answer = desk.create()
    data = answer.json["data"]
    assert (data["name"], data["repository"], data["folder"]) == ("plates", "owner/plates", str(desk.folder))
    assert git(desk.folder, "show", "main:README.md") == f"# plates\n\n{TEXT}"
    frame = git(desk.folder, "show", f"main:{project_setup.FRAME_PATH}")
    assert "project: plates" in frame and "confidentiality: open" in frame
    assert git(desk.remote, "rev-parse", "main") == git(desk.folder, "rev-parse", "main")
    assert git(desk.remote, "rev-parse", "--verify", "factory-records")
    assert not [problem for problem in project_setup.owner_problems(desk.folder, "main", desk.github) if "signed" in problem]
    assert data["setup"] == "SETUP INCOMPLETE" and [one["step"] for one in data["waiting"]] == ["policy", "github protection main"]
    said = answer.json["next"]["action"]
    assert said == f"in the folder {desk.folder}: policy: {data['waiting'][0]['why']}"
    for word in ("before the first intent", "factory serve --session", "owner/policy", 'ssh-keygen -Y sign -f "<human key>" -n factory-policy .factory/policy.yaml'):
        assert word in said, word


@pytest.mark.req("FR-200")
@pytest.mark.parametrize("level, private, visibility", [("open", False, "public"), ("restricted", True, "private")])
def test_only_an_open_project_gets_a_public_repository(desk, level, private, visibility):
    answer = desk.create(level=level)
    assert desk.github.sent[0] == ("create_repository", {"name": "plates", "description": TEXT, "private": private})
    assert answer.json["data"]["visibility"] == visibility and f"This creates the {visibility} repository" in answer.err


@pytest.mark.req("FR-200", "SR-040")
def test_a_project_whose_content_stays_on_this_machine_is_refused_before_anything_is_read(desk):
    refused = desk.create(level="local")
    assert refused.json["error"]["code"] == "level_not_supported" and desk.github.calls == [] and desk.nothing_happened()


@pytest.mark.req("FR-200")
def test_a_long_description_is_shortened_for_github_and_whole_in_the_readme(desk):
    text = "word " * 400
    assert desk.create(text=text).code == 0
    assert len(desk.github.sent[0][1]["description"]) <= 350 and text.strip() in git(desk.folder, "show", "main:README.md")


# ---------------------------------------------------------------- a step that fails, and the attempt after it

@pytest.mark.req("FR-200", "SR-058")
def test_the_repository_is_not_created_and_the_next_attempt_creates_it(desk):
    desk.github.refuse["create_repository"] = "gh api POST user/repos failed with exit status 1: HTTP 500"
    answer = desk.create()
    assert answer.code == 4 and "Nothing of the project exists yet" in stopped_at(answer, "repository") and not desk.folder.exists()
    desk.github.refuse.clear()
    finished(desk)


@pytest.mark.req("FR-200", "SR-058")
def test_a_repository_whose_answer_was_lost_is_found_again(desk):
    real = desk.github.create_repository

    def lost(body):
        real(body)
        raise GitHubError("the connection was reset")

    desk.github.create_repository = lost
    stopped_at(desk.create(), "repository")
    desk.github.create_repository = real
    finished(desk)
    assert desk.made() == 1


@pytest.mark.req("FR-200", "SR-058")
def test_the_clone_fails_and_the_next_attempt_creates_no_second_repository(desk):
    real = project_publish.clone
    desk.monkeypatch.setattr(project_publish, "clone", lambda name, folder: real("owner/nowhere", desk.projects / "gone" / "plates"))
    text = stopped_at(desk.create(), "clone")
    assert "the public repository https://github.com/owner/plates" in text and "the clone" not in text.split("What exists")[1]
    desk.monkeypatch.setattr(project_publish, "clone", real)
    finished(desk)
    assert desk.made() == 1


@pytest.mark.req("FR-200", "SR-058")
def test_the_set_up_is_not_finished_and_the_next_attempt_goes_on_in_the_clone(desk):
    desk.answer = lambda question: question.startswith("Create the project")           # every change of init is declined
    text = stopped_at(desk.create(), "init")
    assert f"the clone {desk.folder}" in text and "the frame on main" not in text and registry.read() == []
    desk.answer = lambda question: True
    finished(desk)
    assert desk.made() == 1


@pytest.mark.req("FR-200", "SR-058")
def test_the_push_is_refused_and_the_next_attempt_pushes_the_same_commit(desk):
    real = project_publish.push

    def refused(*given, **more):
        raise project_publish.PublishError("the push of main was refused: the connection was reset")

    desk.monkeypatch.setattr(project_publish, "push", refused)
    text = stopped_at(desk.create(), "push")
    assert "the connection was reset" in text and "the frame on main" in text and "main on GitHub" not in text
    commit = git(desk.folder, "rev-parse", "main")
    desk.monkeypatch.setattr(project_publish, "push", real)
    finished(desk)
    assert git(desk.folder, "rev-parse", "main") == commit == git(desk.remote, "rev-parse", "main")


@pytest.mark.req("FR-200", "SR-058")
def test_a_rule_github_refuses_stops_before_the_registry_and_is_named(desk):
    desk.github.ruleset_list, desk.github.rules = [], {}
    desk.github.refuse["create_ruleset"] = "gh api POST repos/owner/plates/rulesets failed with exit status 1: HTTP 403"
    text = stopped_at(desk.create(), "push")
    assert "HTTP 403" in text and "main on GitHub" in text and "the records branch on GitHub" in text and registry.read() == []
    desk.github.refuse.clear()
    finished(desk)


@pytest.mark.req("FR-200", "SR-058")
def test_a_registry_windows_does_not_let_write_stops_the_last_step_alone(desk):
    real = os.replace

    def held(source, target):
        if str(target).endswith("projects.toml"):
            raise PermissionError(13, "Access is denied", str(target))
        return real(source, target)

    desk.monkeypatch.setattr(os, "replace", held)
    assert "projects.toml" in stopped_at(desk.create(), "register") and registry.read() == []
    desk.monkeypatch.setattr(os, "replace", real)
    finished(desk)


@pytest.mark.req("FR-200", "SR-058")
def test_without_a_note_of_what_it_makes_no_repository_is_created(desk):
    """A folder Windows does not let the command write: GitHub is not asked, so no repository exists that is not known here."""
    (desk.state / "created-projects").write_text("a file where the folder belongs", encoding="utf-8")
    answer = desk.create()
    assert answer.code == 3 and "cannot be written" in stopped_at(answer, "repository") and desk.made() == 0


@pytest.mark.req("FR-200")
def test_files_windows_does_not_let_write_stop_the_step_init(desk):
    from factory import project_init

    def held(*given, **more):
        raise PermissionError(13, "Access is denied", "frame.yaml")

    real = project_init.write_missing
    desk.monkeypatch.setattr(project_init, "write_missing", held)
    assert "Access is denied" in stopped_at(desk.create(), "init")
    desk.monkeypatch.setattr(project_init, "write_missing", real)
    finished(desk)


@pytest.mark.req("FR-200")
def test_ctrl_c_names_the_step_and_what_exists(desk):
    def interrupt(question):
        if question.startswith("Create the project"):
            return True
        raise KeyboardInterrupt

    desk.answer = interrupt
    answer = desk.create()
    assert answer.json["outcome"] == "interrupted" and states(answer)[:3] == ["done", "done", "failed"] and "the clone" in answer.json["error"]["text"]
    desk.answer = lambda question: True
    finished(desk)


@pytest.mark.req("FR-200")
@pytest.mark.parametrize("first, second", [("open", "restricted"), ("restricted", "open")])
def test_the_next_attempt_cannot_change_who_reads_the_repository(desk, first, second):
    desk.answer = lambda question: question.startswith("Create the project")
    desk.create(level=first)
    desk.questions.clear()
    refused = desk.create(level=second)
    assert refused.json["error"]["code"] == "another_visibility" and desk.questions == [] and desk.made() == 1


# ---------------------------------------------------------------- what this command did not make

@pytest.mark.req("SR-058")
@pytest.mark.parametrize("note", [None, {"repository": "owner/plates", "id": 78, "description": TEXT, "private": False},
                                  {"repository": "owner/plates", "id": None, "description": "another", "private": False}, "no JSON"])
def test_a_foreign_repository_of_that_name_is_refused_and_stays_as_it_is(desk, note):
    desk.github.create_repository({"name": "plates", "description": TEXT, "private": False})
    desk.github.calls.clear()
    if note:
        (desk.state / "created-projects").mkdir()
        (desk.state / "created-projects" / "plates.json").write_text(json.dumps(note) if isinstance(note, dict) else note, encoding="utf-8")
    refused = desk.create()
    assert refused.code == 1 and refused.json["error"]["code"] == "repository_taken" and desk.nothing_happened() and desk.questions == []


@pytest.mark.req("SR-058")
def test_a_repository_that_is_no_longer_empty_is_not_taken_over_without_its_number(desk):
    desk.github.create_repository({"name": "plates", "description": TEXT, "private": False})
    desk.github.branches = lambda: ["main"]
    (desk.state / "created-projects").mkdir()
    (desk.state / "created-projects" / "plates.json").write_text(json.dumps(
        {"repository": "owner/plates", "id": None, "description": TEXT, "private": False}), encoding="utf-8")
    assert desk.create().json["error"]["code"] == "repository_taken"


@pytest.mark.req("SR-058")
@pytest.mark.parametrize("what", ["a folder", "a file", "a clone of another repository"])
def test_a_folder_of_that_name_is_refused_and_stays_as_it_is(desk, what):
    if what == "a file":
        desk.folder.write_text("mine", encoding="utf-8")
    else:
        desk.folder.mkdir()
        (desk.folder / "notes.txt").write_text("mine", encoding="utf-8")
    if what.startswith("a clone"):
        git(desk.folder, "init", "-q", "-b", "main")
        git(desk.folder, "remote", "add", "origin", "https://github.com/owner/other.git")
    refused = desk.create()
    assert refused.json["error"]["code"] == "folder_taken" and desk.made() == 0 and desk.questions == []
    kept = desk.folder if what == "a file" else desk.folder / "notes.txt"
    assert kept.read_text(encoding="utf-8") == "mine"


@pytest.mark.req("FR-200")
def test_a_name_that_is_registered_is_refused_also_for_a_project_that_is_finished(desk):
    desk.create()
    desk.github.calls.clear()
    refused = desk.create()
    assert refused.json["error"]["code"] == "name_registered" and str(desk.folder) in refused.json["error"]["text"] and desk.github.calls == []


# ---------------------------------------------------------------- what is refused before the first step

@pytest.mark.req("FR-200")
@pytest.mark.parametrize("name", ["", "Plates", "-plates", "a/b", "..", "steel plates", "con", "com1", "a" * 101])
def test_a_name_no_project_can_have_is_refused(desk, name):
    refused = desk.create(name) if not name.startswith("-") else desk.create("plates!" + name)
    assert refused.code == 2 and refused.json["error"]["code"] == "name_malformed" and desk.nothing_happened()


@pytest.mark.req("FR-200")
@pytest.mark.parametrize("text, code", [("x" * 2001, "description_malformed"), ("  ", "description_malformed"), ("a\x07b", "description_malformed"),
                                        (f"Use {SECRET} for it.", "description_holds_a_secret")])
def test_a_description_that_is_too_long_empty_or_holds_a_secret_is_refused_and_no_secret_is_repeated(desk, text, code):
    refused = desk.create(text=text)
    assert refused.json["error"]["code"] == code and desk.nothing_happened() and desk.github.calls == []
    assert SECRET not in refused.out + refused.err


@pytest.mark.req("FR-200", "SR-058")
def test_without_the_confirmation_nothing_is_created(desk):
    desk.answer = lambda question: False
    answer = desk.create()
    assert answer.json["outcome"] == "nothing_to_do" and states(answer) == ["not_started"] * 5 and desk.nothing_happened()
    assert not (desk.state / "created-projects").exists()


@pytest.mark.req("SR-058")
def test_without_a_person_at_the_terminal_nothing_is_created(desk):
    desk.monkeypatch.setattr(seams, "stdin_is_terminal", lambda: False)
    assert desk.create().code != 0 and desk.github.calls == [] and desk.nothing_happened()


@pytest.mark.req("FR-200")
@pytest.mark.parametrize("config", ["", "projects_folder = 'projects'\n", "projects_folder = '/no/such/folder'\n"])
def test_a_projects_folder_that_is_missing_is_named_with_the_line_to_write(desk, config):
    desk.configure(config)
    refused = desk.create()
    assert refused.code == 3 and refused.json["error"]["code"] == "projects_folder_missing" and desk.github.calls == []
    assert "projects_folder = " in refused.json["next"]["action"] and "config.toml" in refused.json["next"]["action"]


@pytest.mark.support
@pytest.mark.parametrize("line", ["projects_folder = 3\n", "session_actions = ['merge']\n", "session_actions = 'project-create'\n"])
def test_a_setting_of_another_form_is_refused_with_the_forms_there_are(desk, line):
    desk.configure(line)
    refused = desk.create()
    assert refused.code == 3 and "projects_folder" in refused.json["error"]["text"] and "session_actions" in refused.json["error"]["text"]


@pytest.mark.req("FR-200")
def test_a_human_key_the_account_does_not_know_is_refused_before_a_repository_exists(desk):
    desk.github.keys = {"owner": []}
    refused = desk.create()
    assert refused.json["error"]["code"] == "signing_key_not_on_github" and desk.nothing_happened()


# ---------------------------------------------------------------- the way of the command center

def asked(made, level="open"):
    """What the server sends: `--session`, no human key, no terminal; GitHub must not be asked at all."""
    made.monkeypatch.setattr(factory.verification, "GhCli", lambda *given: pytest.fail("GitHub was asked"))
    made.monkeypatch.setattr(project_publish, "commit_signed", lambda *given, **more: pytest.fail("something was signed"))
    made.monkeypatch.setenv("FACTORY_NO_HUMAN_KEY", "1")
    made.monkeypatch.setattr(seams, "stdin_is_terminal", lambda: False)
    words = ["project", "create", "plates", "--confidentiality", level, f"--description={TEXT}", "--session", "--json"]
    made.capsys.readouterr()
    code = app.main(words)
    answer = Answer(code, made.capsys.readouterr().out, "", words)
    assert code == 1 and answer.json["next"]["command"] == f'factory project create plates --confidentiality {level} --description="{TEXT}"'
    return answer.json["error"]


@pytest.mark.req("SR-058")
def test_the_command_center_creates_no_project_that_is_not_open(desk):
    desk.configure("session_actions = ['project-create']\n")
    assert asked(desk, "restricted")["code"] == "project_not_open" and desk.nothing_happened()


@pytest.mark.req("SR-058")
@pytest.mark.parametrize("config", ["", "session_actions = []\n"])
def test_the_command_center_creates_no_project_the_configuration_does_not_list(desk, config):
    desk.configure(config)
    error = asked(desk)
    assert error["code"] == "not_in_configuration" and "session_actions" in error["text"] and error["text"].startswith("the first commit") and desk.nothing_happened()


@pytest.mark.req("SR-058")
def test_the_command_center_creates_no_project_without_an_open_session(desk):
    desk.configure("session_actions = ['project-create']\n")
    assert asked(desk)["code"] == "no_session" and desk.nothing_happened()


@pytest.mark.req("SR-058")
def test_with_an_open_session_the_reason_is_the_key_that_signs_the_frame(tmp_path, monkeypatch, capsys):
    from unit.test_session import opened

    made = CliProject(tmp_path, monkeypatch, capsys)
    opened(made)
    registered(made, made.project.repo)
    config = project_create.config_file()
    config.parent.mkdir(parents=True, exist_ok=True)
    config.write_text("session_actions = ['project-create']\n", encoding="utf-8")
    error = asked(made)
    assert error["code"] == "frame_needs_human_key" and "nothing was signed" in error["text"] and len(registry.read()) == 1


@pytest.mark.support
def test_the_command_for_the_terminal_of_windows_holds_no_quote_inside_the_description(monkeypatch):
    monkeypatch.setattr(new_project.shell, "WINDOWS", True)
    assert new_project.Wish("plates", 'Checks "steel" plates.', "open").command.endswith("""--description="Checks 'steel' plates.\"""")


@pytest.mark.req("SR-058")
def test_the_mock_refuses_a_creation_from_the_page_as_the_core_does():
    answer = MockAdapter().act("project-create")
    assert (answer["outcome"], answer["error"]["code"]) == ("refused", "frame_needs_human_key")
