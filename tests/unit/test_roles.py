"""Tests of the framework of project agent teams (RC-016, ADR-0020, proposed): the catalog of roles, the rules that pick a
team, the role run as a record with its inputs, and the scope the core enforces when it hands out inputs and takes outputs.

FR-185 (the team by fixed rules, written into the plan and shown; AT-1 to AT-4 of ADR-0020), FR-186 (the role run record;
AT-5, AT-10, AT-11) and SR-053 (what a role never sees and never does; items 1, 2, 5 to 10 and 12 of "what is never
automated"). The project is the temporary one of the command line tests with the test adapters; nothing calls a model.
"""

import pytest
import yaml

from factory.application import seams
from factory import plan as plan_module
from factory import roles
from factory.adapters import get_role_adapter
from factory.records_branch import RecordsInvalid, WriteRefused
from factory.role_runs import Access, Finding, RoleRefused, RoleRunner, access_for, forbidden_credentials, names_the_owner
from helpers.records_project import fixture
from factory import session as session_module
from factory.cli import commands
from helpers.task_project import TASK, TEST_FILE
from test_grades import with_policy
from test_plan import plan_text
from test_plan_run import PLAN, project_with_plan

TOKEN_LIKE = "ghp_" + "x" * 24                                    # has the form of a secret; no real token
ACCESS = Access("test-reviewer", "test", "FACTORY_REVIEWER_KEY")
TEST_WITH_TOKEN = f"TOKEN = '{TOKEN_LIKE}'" + chr(10) * 3 + "def test_forces():" + chr(10) + "    assert True" + chr(10)


def a_plan(goal="Forces as a list.", **tasks):
    """A plan with the tasks given as `TASK_0001=(purpose, instruction, allowed_paths)`."""
    entries, read = [], {}
    for name, (purpose, instruction, paths) in tasks.items():
        task_id = name.replace("_", "-")
        entries.append({"id": task_id, "purpose": purpose})
        read[task_id] = {"allowed_paths": paths, "instruction": instruction}
    return {"id": PLAN, "goal": goal, "tasks": entries}, read


def chosen(team):
    return [(e["role"], e.get("specialisation")) for e in team]


def no_reviewer(access, clock):
    raise RoleRefused("the test reviews by hand")


def reviewed(tmp_path, monkeypatch, capsys, adapter=None, **how):
    """A plan whose first task has a passed change, and the runner that reviews it with the test role adapter."""
    made = project_with_plan(tmp_path, monkeypatch, capsys, **how)
    monkeypatch.setattr(seams, "_role_adapter", no_reviewer)               # `plan run` reviews nothing here: the test does
    assert made.factory("plan", "run", PLAN).code == 0
    adapter = adapter or get_role_adapter("test", clock=made.clock)
    runner = RoleRunner(made.project.repo, made.project.records, made.project.factory, made.clock, adapter,
                        forbidden_credentials(made.project.human, made.project.factory, session_module.key_file(made.project.repo)))
    return made, runner, adapter


OWNERS_NAMES = ("FACTORY_HUMAN_KEY", "FACTORY_RECORDING_KEY", "GH_TOKEN", "GITHUB_TOKEN", "ANTHROPIC_API_KEY", "FACTORY_ASSISTANT_API_KEY",
                "human key file", "recording key file", "session key file", "session key file, spelled with ..", "hosts file of gh")


def owners_name(name, human, recording, repo, gh_folder):
    """A credential that names one of the owner's keys or the gh login (SR-053): a variable by its name, a file by its path."""
    key = session_module.key_file(repo)
    files = {"human key file": human, "recording key file": recording, "session key file": key,
             "session key file, spelled with ..": key.parent / ".." / "session" / key.name, "hosts file of gh": gh_folder / "hosts.yml"}
    return str(files.get(name, name))


# ------------------------------------------------------------------ FR-185: the catalog and the rules

@pytest.mark.req("FR-185")
def test_the_catalog_holds_every_role_of_the_owners_decision_with_purpose_scope_and_rule_and_the_verifier_is_ci(tmp_path, monkeypatch, capsys):
    made = project_with_plan(tmp_path, monkeypatch, capsys)
    home = tmp_path / "home" / ".factory"
    home.mkdir(parents=True)
    (home / "config.toml").write_text('[roles.reviewer]\nmodel = "gpt-5"\nprovider = "openai"\ncredential = "FACTORY_REVIEWER_KEY"\n', encoding="utf-8")
    answer = made.factory("roles", "--json")
    assert answer.code == 0, answer
    found = {r["key"]: r for r in answer.json["data"]["roles"]}
    assert list(found) == ["analyst", "architect", "planner", "ux-ui-designer", "test-designer", "implementer", "reviewer", "security-engineer",
                           "devops-release", "performance-engineer", "accessibility-reviewer", "technical-writer", "verifier", "general-manager", "operations-manager", "assistant"]
    assert all(r["purpose"] and r["rule"] and r["writes"] for r in found.values())
    assert found["verifier"]["stage"] == "ci" and found["verifier"]["reads"] == [] and found["verifier"]["built"] is True
    assert found["test-designer"]["reads"] == ["requirement", "task"]                        # never code (SR-051, item 8)
    assert "diff" not in found["test-designer"]["reads"] and "checkout" not in found["test-designer"]["reads"]
    assert found["reviewer"]["reads"] == ["task", "tests", "diff", "evidence"] and "the Implementer's trace" in found["reviewer"]["never_sees"]
    assert found["reviewer"]["configured"] == {"model": "gpt-5", "provider": "openai", "credential": "set"}    # the name is never shown
    assert found["security-engineer"]["configured"] == {"model": None, "provider": None, "credential": "not set"}
    assert {r["built"] for k, r in found.items() if k in ("architect", "devops-release", "technical-writer")} == {False}
    assert found["general-manager"]["built"] is True and found["general-manager"]["stage"] == "portfolio"          # B.4, ADR-0021
    assert found["operations-manager"]["built"] is True and found["operations-manager"]["stage"] == "portfolio"     # above the team (ADR-0029)
    assert {"any key", "any credential", "a page token"} <= set(found["operations-manager"]["never_sees"]) & set(found["general-manager"]["never_sees"])
    assert found["security-engineer"]["built"] is True and found["security-engineer"]["reads"][-1] == "dependency_files"
    shown = made.factory("roles")
    assert "Reviewer" in shown.out and "gpt-5" in shown.out and "FACTORY_REVIEWER_KEY" not in shown.out


@pytest.mark.req("FR-185")
def test_the_rules_pick_the_roles_from_the_paths_and_the_words_of_the_tasks_and_name_the_reason():
    plan, tasks = a_plan(TASK_0001=("Forces as a list.", "Compute the forces.", ["src/trusscalc/"]),
                         TASK_0002=("A table.", "Print the table.", ["src/report/"]))
    team = roles.select(plan, tasks)
    assert chosen(team) == [("analyst", None), ("planner", None), ("test-designer", None), ("implementer", "backend"), ("reviewer", None)]
    assert team[3]["reason"] == "the allowed paths of TASK-0001 (no interface and no data files), TASK-0002 (no interface and no data files)"
    plan, tasks = a_plan(TASK_0001=("Login.", "Check the password of the user on the login page.", ["src/auth/"]),
                         TASK_0002=("Screen.", "Show the forces.", ["static/", "docs/"]),
                         TASK_0003=("Schema.", "Add the migration of the members table.", ["data/"]))
    team = roles.select(plan, tasks)
    assert chosen(team)[3:] == [("implementer", "backend"), ("implementer", "frontend"), ("implementer", "data"), ("reviewer", None),
                                ("security-engineer", None), ("architect", None), ("ux-ui-designer", None), ("accessibility-reviewer", None),
                                ("technical-writer", None)]
    reasons = {(e["role"], e.get("specialisation")): e["reason"] for e in team}
    assert reasons[("security-engineer", None)] == "TASK-0001 speaks of 'password'" and reasons[("architect", None)] == "the plan has 3 tasks"
    assert reasons[("ux-ui-designer", None)] == "TASK-0001 speaks of 'page'" and reasons[("technical-writer", None)] == "TASK-0002 may change docs/"
    assert reasons[("accessibility-reviewer", None)] == "TASK-0001 speaks of 'page'"
    assert reasons[("implementer", "data")] == "the allowed paths of TASK-0003 (data files or a schema)"
    plan, tasks = a_plan("The report renders within 200 ms.", TASK_0001=("Fast.", "Make it fast.", ["src/"]),
                         TASK_0002=("Release.", "Bump the version and the workflow.", [".github/workflows/", "pyproject.toml"]))
    reasons = {e["role"]: e["reason"] for e in roles.select(plan, tasks)}
    assert reasons["performance-engineer"] == "the goal states a performance goal '200 ms'"
    assert reasons["devops-release"] == "TASK-0002 may change .github/workflows/" and reasons["security-engineer"] == "TASK-0002 may change pyproject.toml"


@pytest.mark.req("FR-185")
def test_approve_plan_shows_the_team_with_its_reasons_and_refuses_a_team_that_differs_from_the_rules(tmp_path, monkeypatch, capsys):
    made = project_with_plan(tmp_path, monkeypatch, capsys)              # approved with the team the rules give
    plan = yaml.safe_load(made.project.git("show", f"main:plans/{PLAN}.yaml"))
    assert chosen(plan["team"]) == [("analyst", None), ("planner", None), ("test-designer", None), ("implementer", "backend"), ("reviewer", None)]
    again = made.factory("approve", "plan", PLAN)
    assert again.code == 0 and "exists already" in again.out
    # a team edited by hand: the Reviewer dropped, a Security Engineer no rule gives (AT-4; never automated, item 5)
    edited = [e for e in plan["team"] if e["role"] != "reviewer"] + [{"role": "security-engineer", "reason": "the owner wants one"}]
    made.project.commit("main", {f"plans/{PLAN}.yaml": plan_text(team=edited)})
    refused = made.factory("approve", "plan", PLAN, "--json")
    assert refused.code == 1 and refused.json["error"]["code"] == "team_differs"
    assert "Reviewer is missing; the rule: always: every change of a plan task is reviewed before any merge" in refused.json["error"]["text"]
    assert "Security Engineer is not selected by any rule" in refused.json["error"]["text"] and len(made.records("approval")) == 1
    made.project.commit("main", {f"plans/{PLAN}.yaml": plan_text(team=[])})
    assert made.factory("approve", "plan", PLAN, "--json").json["error"]["code"] in ("artifact_invalid", "team_differs")
    # the summary before the signature names every role with its reason
    made.project.commit("main", {f"plans/{PLAN}.yaml": plan_text(minutes=90)})
    made.in_a_terminal()
    approved = made.factory("approve", "plan", PLAN)
    assert approved.code == 0, approved
    assert approved.out.index("role Implementer (backend): the allowed paths of TASK-0001") < approved.out.index("role Reviewer: always: every change") \
        < approved.out.index("approves: plan")


@pytest.mark.req("FR-185")
def test_the_configuration_holds_the_model_access_of_a_role_and_never_a_team(tmp_path, monkeypatch, capsys):
    made = project_with_plan(tmp_path, monkeypatch, capsys)
    home = tmp_path / "home" / ".factory"
    home.mkdir(parents=True)
    (home / "config.toml").write_text('[roles.reviewer]\nteam = "reviewer, security-engineer"\n', encoding="utf-8")
    refused = made.factory("roles", "--json")
    assert refused.code == 3 and "[roles.<role>] with model, provider, credential" in refused.err
    (home / "config.toml").write_text('team = ["reviewer"]\n', encoding="utf-8")
    assert made.factory("roles", "--json").code == 3
    (home / "config.toml").write_text('[roles.reviewer]\nmodel = "gpt-5"\ncredential = "FACTORY_REVIEWER_KEY"\n', encoding="utf-8")
    assert made.factory("roles", "--json").code == 0
    # the access of a role: the provider defaults to another than the Implementer's; model and credential must be named
    assert access_for("reviewer", {"model": "gpt-5", "credential": "FACTORY_REVIEWER_KEY"}, "anthropic") == Access("gpt-5", "openai", "FACTORY_REVIEWER_KEY")
    assert access_for("reviewer", {"model": "claude-opus-5-5", "credential": "a/path", "provider": "anthropic"}, "openai").provider == "anthropic"
    with pytest.raises(RoleRefused, match=r"no model: set model in the table \[roles.reviewer\]"):
        access_for("reviewer", {"credential": "FACTORY_REVIEWER_KEY"}, "anthropic")
    with pytest.raises(RoleRefused, match="no credential"):
        access_for("security-engineer", {"model": "gpt-5"}, "anthropic")


# ------------------------------------------------------------------ FR-186: the role run and its scope

@pytest.mark.req("FR-186")
def test_a_role_run_is_recorded_with_exactly_the_inputs_of_its_scope_and_its_review_and_counts_toward_the_budget(tmp_path, monkeypatch, capsys):
    made, runner, adapter = reviewed(tmp_path, monkeypatch, capsys)
    run = made.run_id()
    before = plan_module.used_budget(made.records(), PLAN)
    done = runner.perform("reviewer", run, ACCESS)
    assert done.outcome == "completed" and done.verdict == "ok" and done.review
    (role_run,) = made.records("role-run")
    (review,) = made.records("review")
    assert role_run.id == done.role_run and role_run.signer == "factory@role-factory" and review.signer == "factory@role-factory"
    data = role_run.data
    assert (data["role"], data["plan"], data["task"], data["run"], data["outcome"]) == ("reviewer", PLAN, TASK, run, "completed")
    assert (data["adapter"], data["provider"], data["credential"], data["model_requested"], data["model_reported"]) == \
        ("test", "test", "FACTORY_REVIEWER_KEY", "test-reviewer", "test-reviewer")
    assert [i["kind"] for i in data["inputs"]] == ["task", "tests", "diff", "evidence"] and data["outputs"] == [review.id]
    assert all(i["state"].startswith("sha256:") for i in data["inputs"])
    # what the adapter was handed: the same inputs, as text, and nothing of the Implementer's trace, run record or work order (item 7)
    (request,) = adapter.requests
    assert [(i.kind, i.ref) for i in request.inputs] == [(i["kind"], i["ref"]) for i in data["inputs"]]
    texts = "\n".join(i.text for i in request.inputs)
    assert f"id: {TASK}" in texts and "diff --git" in texts and "result: passed" in texts and "def test_" in texts
    assert "factory/workorder/1" not in texts and "factory/run/1" not in texts and "provenance" not in texts and "instruction:" not in texts.split("diff --git")[1]
    assert request.role == "reviewer" and "approve nothing" in request.instruction
    assert review.data["role_run"] == role_run.id and review.data["head"] == data["head"] and review.data["verdict"] == "ok" and review.data["findings"] == []
    # every role run counts toward the budget (AT-10, item 12)
    after = plan_module.used_budget(made.records(), PLAN)
    assert after["minutes"] == before["minutes"] + 0.5 and after["cost_usd"] == round((before["cost_usd"] or 0) + 0.01, 2) and after["runs"] == before["runs"]
    status = made.factory("plan", "status", PLAN, "--json").json["data"]
    assert status["used"]["minutes"] == after["minutes"]


@pytest.mark.req("FR-186")
def test_findings_name_only_paths_of_the_diff_and_a_malformed_answer_leaves_a_failed_role_run_and_no_review(tmp_path, monkeypatch, capsys):
    made, runner, adapter = reviewed(tmp_path, monkeypatch, capsys)
    before = len(made.records())
    changed = f"src/trusscalc/changed_by_{made.run_id()}.txt"                  # the one file the test adapter's change touches
    finding = Finding("blocking", changed, "The sign is wrong.")
    adapter.verdict, adapter.findings = "changes_requested", (finding,)
    done = runner.perform("reviewer", made.run_id(), ACCESS)
    assert done.outcome == "completed" and done.verdict == "changes_requested", done
    (review,) = made.records("review")
    assert review.data["findings"] == [{"severity": "blocking", "path": changed, "text": "The sign is wrong."}]
    # a path the diff does not touch, a verdict that does not follow from the findings, a verdict outside the forms (item 2)
    for verdict, findings, word in (("ok", (Finding("note", "README.md", "x"),), "README.md, which the diff does not touch"),
                                    ("ok", (finding,), "exactly when a finding is blocking"),
                                    ("approved", (), "is not one of ok, changes_requested")):
        adapter.verdict, adapter.findings = verdict, findings
        failed = runner.perform("reviewer", made.run_id(), ACCESS)
        assert failed.outcome == "failed" and failed.review is None and word in failed.reason, verdict
    assert len(made.records("review")) == 1 and [r.data["outcome"] for r in made.records("role-run")] == ["completed", "failed", "failed", "failed"]
    assert all(r.data["reason"] for r in made.records("role-run")[1:])
    assert {r.kind for r in made.records()[before:]} == {"role-run", "review"}                 # a role writes nothing else


@pytest.mark.req("SR-053")
def test_a_role_record_is_written_by_the_core_with_the_recording_key_only(tmp_path, monkeypatch, capsys):
    made = project_with_plan(tmp_path, monkeypatch, capsys)
    for name, path in (("role-run.yaml", "role-runs/RR-20261124T204410Z-4d5e6f.yaml"), ("review.yaml", "reviews/REV-20261124T204452Z-5e6f7a.yaml")):
        with pytest.raises((WriteRefused, RecordsInvalid)) as refused:
            made.project.records.write_record(made.project.source(name), path, made.project.human)
        assert "role" in str(refused.value), name
    assert made.records("role-run") == [] and made.records("review") == []
    # a review the session key signs makes the records branch invalid (item 1; AT-8)
    with_policy(made)
    assert made.factory("session", "open", "--plan", PLAN).code == 0
    review = {**yaml.safe_load(fixture("review.yaml")), "id": "REV-20261213T151300Z-00000d", "created": "2026-12-13T15:13:00Z"}
    made.project.commit("factory-records", {f"reviews/{review['id']}.yaml": yaml.safe_dump(review, sort_keys=False).encode()},
                        key=session_module.key_file(made.project.repo))
    with pytest.raises(RecordsInvalid, match="role"):
        made.project.read()


@pytest.mark.req("SR-053")
def test_a_role_never_runs_with_the_owners_key_the_implementers_model_a_secret_in_its_inputs_or_over_the_budget(tmp_path, monkeypatch, capsys):
    made, runner, adapter = reviewed(tmp_path, monkeypatch, capsys)
    run = made.run_id()
    with pytest.raises(RoleRefused, match="owner's own key"):                                   # item 9
        runner.perform("reviewer", run, Access("test-reviewer", "test", str(made.project.human)))
    reported = next(r for r in made.records("run") if r.id == run).data["provenance"]["model_reported"]
    with pytest.raises(RoleRefused, match="the model the Implementer reported"):               # item 10 (AT-9)
        runner.perform("reviewer", run, Access(reported, "test", "FACTORY_REVIEWER_KEY"))
    with pytest.raises(RoleRefused, match="not built yet"):                                     # a selected role that is not built
        runner.perform("devops-release", run, ACCESS)
    assert adapter.requests == [] and made.records("role-run") == []                            # refused before any request
    # a plan over its budget starts no role run (item 12)
    adapter.minutes = 600
    assert runner.perform("reviewer", run, ACCESS).outcome == "completed"
    with pytest.raises(RoleRefused, match="no role run starts: the runs of the plan .* have used"):
        runner.perform("reviewer", run, ACCESS)


@pytest.mark.req("SR-053")
@pytest.mark.parametrize("name", OWNERS_NAMES)
def test_a_role_run_refuses_a_credential_that_names_the_owners_keys_or_the_gh_login_before_any_request(tmp_path, monkeypatch, name):
    monkeypatch.setenv("GH_CONFIG_DIR", str(tmp_path / "gh"))
    human, recording, repo = tmp_path / "keys" / "human", tmp_path / "keys" / "factory", tmp_path / "repo"
    adapter = get_role_adapter("test")
    runner = RoleRunner(repo, None, recording, adapter.clock, adapter, forbidden_credentials(human, recording, session_module.key_file(repo)))
    with pytest.raises(RoleRefused, match="owner's own key or login"):
        runner.perform("reviewer", "RUN-20261215T090000Z-abcdef", Access("test-reviewer", "test", owners_name(name, human, recording, repo, tmp_path / "gh")))
    assert adapter.requests == [] and not names_the_owner(ACCESS.credential, runner.forbidden)        # a name of its own passes this check


@pytest.mark.req("SR-053")
def test_an_input_with_the_form_of_a_secret_never_reaches_a_role(tmp_path, monkeypatch, capsys):
    made = project_with_plan(tmp_path, monkeypatch, capsys)
    made.project.commit("main", {TEST_FILE: TEST_WITH_TOKEN.encode()})
    made.project.git("push", "--quiet", "origin", "main")
    assert made.factory("approve", "plan", PLAN).code == 0 and made.factory("plan", "run", PLAN).code == 0   # the tests changed: a new approval
    adapter = get_role_adapter("test", clock=made.clock)
    runner = RoleRunner(made.project.repo, made.project.records, made.project.factory, made.clock, adapter)
    with pytest.raises(RoleRefused, match="the input tests TASK-0001 has the form of a secret"):
        runner.perform("reviewer", made.run_id(), ACCESS)
    assert adapter.requests == [] and made.records("role-run") == []


# ------------------------------------------------------------------ FR-186, FR-187: an answer that is no review is sent back once

@pytest.mark.req("FR-187", "FR-186")
def test_an_answer_that_is_no_review_goes_back_to_the_same_model_once_and_both_calls_count_toward_the_budget(tmp_path, monkeypatch, capsys):
    made, runner, adapter = reviewed(tmp_path, monkeypatch, capsys)
    before = plan_module.used_budget(made.records(), PLAN)
    adapter.next = [("approved", ()), ("ok", ())]                        # the first answer is outside the forms, the corrected one is a review
    done = runner.perform("reviewer", made.run_id(), ACCESS)
    assert done.outcome == "completed" and done.verdict == "ok" and done.review and done.model == "test-reviewer"
    first, second = adapter.requests
    assert first.correction is None and second.inputs == first.inputs and second.instruction == first.instruction
    assert second.correction == "the verdict 'approved' is not one of ok, changes_requested" and second.previous == first_text(adapter, "approved")
    (role_run,) = made.records("role-run")
    usage = role_run.data["usage"]
    assert usage["tokens"] == {"input": 200, "output": 40} and usage["estimated_cost_usd"] == 0.02 and usage["turns"] == 2
    after = plan_module.used_budget(made.records(), PLAN)
    assert after["minutes"] == before["minutes"] + 1.0 and after["cost_usd"] == round((before["cost_usd"] or 0) + 0.02, 2)
    assert not (tmp_path / "home" / ".factory" / "role-outputs").exists()   # nothing is kept of a role run that completed


def first_text(adapter, verdict):
    import json
    return json.dumps({"verdict": verdict, "findings": []})


@pytest.mark.req("FR-186", "FR-187")
def test_a_second_answer_that_is_no_review_fails_the_role_run_and_both_answers_are_kept_in_the_state_of_the_human(tmp_path, monkeypatch, capsys):
    made, runner, adapter = reviewed(tmp_path, monkeypatch, capsys)
    adapter.next = [("approved", ()), ("Approved!", ())]
    done = runner.perform("reviewer", made.run_id(), ACCESS)
    assert done.outcome == "failed" and done.review is None and done.reason == "the verdict 'Approved!' is not one of ok, changes_requested"
    assert len(adapter.requests) == 2 and made.records("review") == []
    (role_run,) = made.records("role-run")
    assert role_run.data["outcome"] == "failed" and role_run.data["reason"] == done.reason and role_run.data["usage"]["turns"] == 2
    kept = tmp_path / "home" / ".factory" / "role-outputs" / f"{done.role_run}.txt"
    assert done.kept == f"the answer of the model is kept at {kept}" and kept.is_file()
    text = kept.read_text(encoding="utf-8")
    assert "# answer 1: the verdict 'approved' is not one of ok, changes_requested\n" + first_text(adapter, "approved") in text
    assert "# answer 2: the verdict 'Approved!' is not one of ok, changes_requested\n" + first_text(adapter, "Approved!") in text
    assert "approved" not in str(made.records()) or all(r.kind != "review" for r in made.records())      # the kept text is no record


@pytest.mark.req("FR-186", "FR-187")
def test_the_verdict_and_the_paths_of_an_answer_are_read_in_the_spelling_a_model_gives_them_and_the_meaning_stays_strict(tmp_path, monkeypatch, capsys):
    made, runner, adapter = reviewed(tmp_path, monkeypatch, capsys)
    run = made.run_id()
    changed = f"src/trusscalc/changed_by_{run}.txt"
    windows = str(made.project.repo / "src" / "trusscalc" / f"changed_by_{run}.txt")             # absolute, in the spelling of Windows
    adapter.verdict = "Changes requested"
    adapter.findings = (Finding("Blocking", changed.replace("/", "\\") + ":12", "The sign is wrong."),
                        Finding("note", windows + "#L3-L4", "Add a test."), Finding("Should", "./" + changed, "Name it."))
    done = runner.perform("reviewer", run, ACCESS)
    assert done.outcome == "completed" and done.verdict == "changes_requested", done
    (review,) = made.records("review")
    assert review.data["verdict"] == "changes_requested" and [(f["severity"], f["path"]) for f in review.data["findings"]] == \
        [("blocking", changed), ("note", changed), ("should", changed)]
    elsewhere = "C:" + chr(92) + "elsewhere" + chr(92) + "x.py:1"                                      # the spelling of Windows
    adapter.verdict, adapter.findings = "OK", (Finding("note", elsewhere, "Outside."),)              # still a path the diff does not touch
    failed = runner.perform("reviewer", run, ACCESS)
    assert failed.outcome == "failed" and "C:/elsewhere/x.py, which the diff does not touch" in failed.reason and len(made.records("review")) == 1
    assert len(adapter.requests) == 3                                                               # one call, then one call and its retry


@pytest.mark.req("SR-053")
def test_a_credential_that_gives_this_process_no_key_is_named_before_any_request_and_its_value_is_never_shown(tmp_path, monkeypatch):
    from factory.role_runs import credential_problem, read_credential
    monkeypatch.delenv("FACTORY_REVIEWER_KEY", raising=False)
    problem = credential_problem("FACTORY_REVIEWER_KEY")
    assert problem == ("the credential FACTORY_REVIEWER_KEY gives this process no key: the variable FACTORY_REVIEWER_KEY is not set and no "
                       "file FACTORY_REVIEWER_KEY can be read; a window opened before the variable was set does not see it")
    monkeypatch.setenv("FACTORY_REVIEWER_KEY", TOKEN_LIKE)
    assert credential_problem("FACTORY_REVIEWER_KEY") is None and read_credential("FACTORY_REVIEWER_KEY") == TOKEN_LIKE
    key_file = tmp_path / "reviewer.key"
    assert credential_problem(str(key_file)) and "can be read" in credential_problem(str(key_file))
    key_file.write_text(TOKEN_LIKE + "\n", encoding="utf-8")
    assert credential_problem(str(key_file)) is None and TOKEN_LIKE not in (credential_problem("FACTORY_OTHER_KEY") or "")


@pytest.mark.req("FR-186", "FR-187")
def test_a_review_that_does_not_conform_to_its_format_goes_back_to_the_model_once_before_anything_is_written(tmp_path, monkeypatch, capsys):
    """Live, 16 Dec 2026: a finding with the path `none` failed the form of the record after the retry, so it got none."""
    from factory import role_runs
    made, runner, adapter = reviewed(tmp_path, monkeypatch, capsys)
    real = role_runs.form_problem
    marked = Finding("note", "none", "MARK: a general remark.")

    def form_problem(data, schema_dir=None):                             # a form the live schema refused: stands in for the oneOf defect
        if any(f["text"].startswith("MARK") for f in data.get("findings", [])):
            return "findings/0/path: does not match any of the allowed forms"
        return real(data, schema_dir)

    monkeypatch.setattr(role_runs, "form_problem", form_problem)
    adapter.next = [("ok", (marked,)), ("ok", (Finding("note", "none", "A general remark."),))]
    done = runner.perform("reviewer", made.run_id(), ACCESS)
    assert done.outcome == "completed" and done.verdict == "ok", done
    first, second = adapter.requests
    assert second.correction == "the review does not conform to its format: findings/0/path: does not match any of the allowed forms"
    (review,) = made.records("review")
    assert review.data["findings"] == [{"severity": "note", "path": "none", "text": "A general remark."}]
    assert [r.data["outcome"] for r in made.records("role-run")] == ["completed"] and made.records("role-run")[0].data["usage"]["turns"] == 2
