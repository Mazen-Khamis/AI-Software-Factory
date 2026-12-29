"""Tests of the checks before `factory serve --session` asks for a passphrase (issue #140, finding W14 of VR-022): the keys of
the reviewing roles, main equal to the one of origin, the shipped files; every problem of every project at once, and nothing
opened, signed or left behind by a refusal (FR-173, IR-025, SR-053, SR-056).

Every key is a throwaway key of the temporary project; origin is a bare repository beside it.
"""

import subprocess

import pytest

from factory import project_setup
from factory.application import registry, session as sessions
from factory.center import server
from helpers.cli_project import CliProject, other_project
from test_server_session import with_policy
from test_session import key_files

CREDENTIAL = "FACTORY_TEST_REVIEWER_KEY"
GATE = ".factory/gate/approval_gate.py"


@pytest.fixture
def made(tmp_path, monkeypatch, capsys):
    """A project whose signed policy allows sessions, no session open, and a server that only says it was started."""
    made = CliProject(tmp_path, monkeypatch, capsys)
    with_policy(made)
    assert made.factory("session", "close").code == 0
    monkeypatch.delenv(CREDENTIAL, raising=False)
    made.started = []
    monkeypatch.setattr(server, "start", lambda bound, announce, *, mock, project: made.started.append(project) or "http://127.0.0.1:1/")
    return made


def configure_reviewer(made, credential=CREDENTIAL, provider="openai"):
    home = made.tmp / "home" / ".factory"
    home.mkdir(parents=True, exist_ok=True)
    (home / "config.toml").write_text(f'[roles.reviewer]\nmodel = "gpt-5"\nprovider = "{provider}"\ncredential = "{credential}"\n', encoding="utf-8")


def fall_behind(project):
    project.commit("main", {"README.md": b"merged on GitHub\n"})
    project.git("push", "--quiet", "origin", "main")
    project.git("reset", "--quiet", "--hard", "HEAD~1")


def change_the_gate(project):
    project.commit("main", {GATE: b"# another version\n"})
    project.git("push", "--quiet", "origin", "main")


def refused(made, *arguments):
    """`serve --session` is refused by the checks: no passphrase, no session, no key, no server. Returns the text."""
    grants = len(made.records("grant"))
    with pytest.MonkeyPatch.context() as patched:
        patched.setattr(sessions, "session_open", lambda context: pytest.fail("a passphrase would be asked before the checks passed"))
        answer = made.factory("serve", "--session", *arguments, "--json")
    assert answer.code == 3 and answer.json["error"]["code"] == "start_checks_failed", answer
    assert made.started == [] and len(made.records("grant")) == grants and not key_files(made)[0].exists()
    return answer.json["error"]["text"]


# ------------------------------------------------------------------ each alone

@pytest.mark.req("SR-053", "FR-173")
def test_a_reviewer_without_its_key_refuses_the_start_and_names_the_variable(made):
    """Issue #140: the plan of VR-022 failed half an hour later with role_credential_missing."""
    configure_reviewer(made)
    text = refused(made)
    assert "1 check failed" in text and f"credential of the Reviewer ({CREDENTIAL}, value not shown)" in text
    assert "[roles.reviewer]" in text and "window opened after that" in text
    made.monkeypatch.setenv(CREDENTIAL, "a-dummy-value")
    served = made.factory("serve", "--session")
    assert served.code == 0 and made.started == [made.project.repo] and "a-dummy-value" not in served.text


@pytest.mark.req("SR-053")
def test_a_role_that_names_the_owners_key_or_lacks_its_model_refuses_the_start(made):
    """Issue #140: what `plan run` would refuse at its first review is said at the start."""
    configure_reviewer(made, credential="FACTORY_HUMAN_KEY")
    assert "names the owner's own key or login" in refused(made)
    (made.tmp / "home" / ".factory" / "config.toml").write_text('[roles.reviewer]\nprovider = "openai"\n', encoding="utf-8")
    assert "the Reviewer has no model" in refused(made)


@pytest.mark.req("FR-173")
def test_a_main_behind_origin_refuses_the_start_and_the_command_it_names_lifts_it(made):
    """Issue #140: the plan of VR-022 ended without a word because main was behind after a merge on GitHub."""
    fall_behind(made.project)
    text = refused(made)
    assert "lift it: \ue000git pull --ff-only origin main\ue002" in text
    assert made.project.head("main") != made.remote_main()                # the start itself pulls nothing
    made.project.git("pull", "--quiet", "--ff-only", "origin", "main")
    assert made.factory("serve", "--session").code == 0 and made.started


@pytest.mark.req("FR-173")
def test_a_main_behind_origin_that_is_not_checked_out_gets_a_command_that_moves_it(made):
    """Issue #140: `git pull` would merge main into the branch that is checked out."""
    fall_behind(made.project)
    made.project.git("switch", "--quiet", "-c", "other")
    text = refused(made, "--project", made.project.repo)
    assert f'lift it: \ue000git -C "{made.project.repo}" fetch origin main:main\ue002' in text
    made.project.git("fetch", "--quiet", "origin", "main:main")
    assert made.project.head("main") == made.remote_main()


@pytest.mark.req("FR-173")
@pytest.mark.parametrize("diverged", [False, True])
def test_a_main_with_commits_of_its_own_is_never_told_to_be_thrown_away(made, diverged):
    """Issue #140: ahead of origin, or apart from it."""
    if diverged:
        fall_behind(made.project)
    made.project.commit("main", {"notes.md": b"not pushed\n"})
    text = refused(made)
    assert "main has 1 commit(s) that origin does not have" in text and ("and lacks 1" in text) == diverged
    assert "git log --oneline origin/main..main" in text and "reset" not in text and "pull --ff-only" not in text


@pytest.mark.req("FR-173")
def test_an_origin_that_does_not_answer_refuses_a_session_and_not_a_server_that_reads(made):
    """Issue #140: without origin nobody knows whether main is current, and the grant could not be pushed."""
    made.project.git("remote", "set-url", "origin", str(made.tmp / "gone.git"))
    text = refused(made)
    assert "the branch main of origin could not be read" in text and f"\ue000git fetch origin main\ue002 shows why" in text
    assert "factory serve without --session starts all the same" in text
    assert made.factory("serve").code == 0 and made.started == [made.project.repo]


@pytest.mark.req("FR-173")
def test_a_shipped_file_of_another_version_refuses_the_start(made):
    """Issue #140: the core refuses every run on such a project."""
    change_the_gate(made.project)
    text = refused(made)
    assert "1 check failed" in text and f"{GATE} on main is not the version the factory ships" in text and "section 8.6" in text


# -------------------------------------------------------------------- together

@pytest.mark.req("SR-056", "FR-173", "IR-030")
def test_every_problem_of_every_registered_project_is_listed_at_once(made):
    """Issue #140: all or none, so the owner hears everything before the first passphrase."""
    beamcheck = other_project(made.tmp)
    change_the_gate(beamcheck)
    fall_behind(beamcheck)
    fall_behind(made.project)
    configure_reviewer(made)
    nothing = made.tmp / "nothing"
    nothing.mkdir()
    registry.write([made.project.repo, beamcheck.repo, nothing])
    made.monkeypatch.chdir(made.tmp)
    text = refused(made)
    of_trusscalc, of_beamcheck = text.split(f"{beamcheck.repo.resolve()}:")
    of_beamcheck, of_nothing = of_beamcheck.split(f"{nothing.resolve()}:")
    assert "8 checks failed" not in text and "7 checks failed" in text, text
    assert of_trusscalc.count("  - ") == 2 and f'git -C "{made.project.repo}" pull --ff-only origin main' in of_trusscalc
    assert of_beamcheck.count("  - ") == 3 and "bring main and origin together first" in of_beamcheck
    assert of_nothing.count("  - ") == 2 and "is not a Git repository" in of_nothing


@pytest.mark.req("SR-056")
def test_the_checks_come_before_the_first_session_and_the_port_before_the_checks(made):
    """Issues #140 and #152: the order of the start."""
    order = []
    for module, name in ((server, "bind"), (project_setup, "default_branch_problems"), (project_setup, "shipped_problems"), (sessions, "session_open")):
        made.monkeypatch.setattr(module, name, lambda *words, _real=getattr(module, name), _name=name, **options: order.append(_name) or _real(*words, **options))
    assert made.factory("serve", "--session").code == 0
    assert order == ["bind", "default_branch_problems", "shipped_problems", "session_open"]


# ------------------------------------------------------------------- no refusal

@pytest.mark.req("FR-173")
def test_a_project_of_the_test_adapter_and_a_role_on_it_need_no_key(made):
    """Issue #140: no reviewing role with a key is needed there, and nothing is warned of."""
    assert "Warning" not in made.factory("serve", "--session").text
    configure_reviewer(made, provider="test")
    assert made.factory("serve", "--session").code == 0 and len(made.started) == 2


@pytest.mark.req("FR-173")
def test_a_project_of_a_real_agent_without_a_reviewer_starts_with_a_warning(tmp_path, monkeypatch, capsys):
    """Issue #140: a single task needs no Reviewer, every plan does."""
    from factory.application import start_checks
    from factory.application.config import load
    from factory.application.context import Context
    made = CliProject(tmp_path, monkeypatch, capsys, platform=True)
    noted = []
    context = Context(load(type("Options", (), {})()))
    monkeypatch.setattr(context.report, "note", lambda text, colour=None: noted.append(text))
    assert start_checks.problems_of(context) == [] and "no table [roles.reviewer]" in noted[0]
    configure_reviewer(made)
    noted.clear()
    assert len(start_checks.problems_of(Context(load(type("Options", (), {})()), context.report))) == 1 and noted == []


@pytest.mark.req("IR-025", "IR-030")
def test_serve_without_a_session_starts_with_every_problem_and_warns_of_the_missing_role_key(made, monkeypatch):
    """Issue #140: it reads only, and it asks origin nothing; a plan can be started from it, so a missing key is said."""
    change_the_gate(made.project)
    fall_behind(made.project)
    configure_reviewer(made)
    monkeypatch.setattr(project_setup, "default_branch_problems", lambda *words: pytest.fail("origin is not asked"))
    served = made.factory("serve")
    assert served.code == 0 and made.started == [made.project.repo] and f"Warning: credential of the Reviewer ({CREDENTIAL}" in served.text
    assert "Warning" not in made.factory("serve", "--mock").text
    monkeypatch.chdir(made.tmp)                                           # the registry, with no project here
    registry.write([made.tmp / "gone"])
    served = made.factory("serve")
    assert served.code == 0 and made.started[-1] is None and served.text.count("Warning: credential of the Reviewer") == 1


@pytest.mark.req("FR-173")
def test_the_look_at_origin_moves_no_branch_of_the_project(made):
    """Issue #140: at most origin/main is brought up to date."""
    fall_behind(made.project)
    def refs():
        shown = subprocess.run(["git", "-C", str(made.project.repo), "for-each-ref", "--format=%(refname) %(objectname)"], capture_output=True, text=True)
        return {line for line in shown.stdout.splitlines() if "refs/remotes/" not in line}
    before = refs()
    refused(made)
    assert refs() == before
