"""Tests of the Reviewer in `plan run` (RC-016, ADR-0020, proposed): FR-187, with SR-052 and FR-183 for the tenth criterion.

AT-5 to AT-7 and AT-9 of ADR-0020 at the command line, and items 3, 4 and 11 of "what is never automated" on the side of the
core; the gate's side of item 11 and AT-8 is tests/unit/test_merge_rule_grades.py. The project is the temporary one of the
command line tests: the Implementer is the test adapter, the Reviewer the test role adapter, prepared by each test.
"""

import json

import pytest
import yaml

from factory import merge_rule, roles, shell
from factory import plan as plan_module
from factory.adapters.http_role import ENDPOINTS, HttpRoleAdapter
from factory.role_runs import Access, RoleRefused
from helpers.task_project import OTHER_TASK, TASK
from test_grades import graded_approvals, with_policy
from test_plan_run import PLAN, orders_of, project_with_plan

TOKEN_LIKE = "ghp_" + "y" * 24                                    # has the form of a secret; no real token


def in_a_session(made):
    with_policy(made, plans=[PLAN])
    assert made.factory("session", "open", "--plan", PLAN).code == 0


def kinds_in_order(made):
    return [(r.kind, r.id) for r in made.records()]


# ------------------------------------------------------------------ AT-5: the review before the approval

@pytest.mark.req("FR-187", "FR-183")
def test_the_reviewer_runs_after_the_passed_verification_and_its_ok_review_lies_before_the_grade_1_approval(tmp_path, monkeypatch, capsys):
    made = project_with_plan(tmp_path, monkeypatch, capsys)
    in_a_session(made)
    ran = made.factory("plan", "run", PLAN, "--json")
    assert ran.code == 0, ran
    data = ran.json["data"]
    assert len(data["approved"]) == 2 and len(data["merged"]) == 2
    order = kinds_in_order(made)
    for approval in graded_approvals(made):
        head = approval.data["covers"][0]["commit"]
        (review,) = [r for r in made.records("review") if r.data["head"] == head]
        (role_run,) = [r for r in made.records("role-run") if r.id == review.data["role_run"]]
        assert order.index(("role-run", role_run.id)) < order.index(("review", review.id)) < order.index(("approval", approval.id))
        assert role_run.data["role"] == "reviewer" and [i["kind"] for i in role_run.data["inputs"]] == ["task", "tests", "diff", "evidence"]
        assert role_run.data["provider"] == "test" and role_run.data["credential"] == "none"
        assert approval.data["criteria"]["no_blocking_finding"] == f"the review {review.id} of the Reviewer is ok with 0 finding(s)"
    assert len(made.role_adapter.requests) == 2
    for request in made.role_adapter.requests:                         # nothing of the Implementer's run (item 7)
        assert {i.kind for i in request.inputs} == set(roles.BY_KEY["reviewer"].reads)
        assert "factory/workorder/1" not in " ".join(i.text for i in request.inputs)
    assert any("the Reviewer reviewed the head" in step and "verdict ok" in step for step in data["steps"])
    events = made.factory("overview", "--json").json["data"]["activity"]["events"]          # every record is an event (FR-149)
    role_events = [(e["kind"], e["task"], e["stage"], e["text"]) for e in events if e["kind"] in ("role-run", "review")]
    assert role_events[:2] == [("role-run", TASK, "change_approval", "role run reviewer completed"),
                               ("review", TASK, "change_approval", "review of the reviewer: ok")]


# ------------------------------------------------------------------ AT-6: changes requested start a correction attempt

@pytest.mark.req("FR-187")
def test_changes_requested_start_a_correction_attempt_whose_work_order_names_the_review_and_carries_the_findings(tmp_path, monkeypatch, capsys):
    made = project_with_plan(tmp_path, monkeypatch, capsys)
    made.role_adapter.next.append(("changes_requested", ()))              # the first review requests changes, every later one is ok
    ran = made.factory("plan", "run", PLAN, "--json")
    assert ran.code == 0, ran
    data = ran.json["data"]
    first, second = orders_of(made, TASK)
    (requesting, ok) = [r for r in made.records("review") if r.data["task"] == TASK]
    assert requesting.data["verdict"] == "changes_requested" and requesting.data["run"] == first["run"]
    assert second["attempt"] == 2 and second["after"] == first["run"] and second["review"] == requesting.id
    assert second["continues"]["branch"] == f"factory/{TASK}/{first['run']}"
    (finding,) = requesting.data["findings"]
    assert finding["severity"] == "blocking" and finding["path"] == f"src/trusscalc/changed_by_{first['run']}.txt"
    assert f"Correction attempt 2. The review {requesting.id} of the Reviewer requests changes to the change of the run {first['run']}: " \
           f"{finding['path']}: {finding['text']}" in second["instruction"]
    assert second["instruction"].startswith(first["instruction"])
    # the new head is reviewed again, and with ok it waits for the human: no session is open (item 3)
    assert ok.data["verdict"] == "ok" and ok.data["run"] == second["run"] and ok.data["head"] != requesting.data["head"]
    assert made.records("approval")[1:] == [] or all("grade" not in a.data for a in made.records("approval"))
    assert data["tasks"][0]["phase"] == "ready_for_review" and data["tasks"][0]["waits_for"] == f"your approval of the change of the run {second['run']}"
    assert any("changes requested by the Reviewer; a correction attempt follows" in step for step in data["steps"])
    assert any(f"{second['run']} of {TASK} started: correction attempt 2 after {first['run']} (review {requesting.id})" in step for step in data["steps"])
    # the attempt was started by the core: its work order and the records of the role are the factory's (item 4)
    written = [r for r in made.records() if r.kind in ("workorder", "role-run", "review")]
    assert all(r.data["by"] == "factory" and r.signer == "factory@role-factory" for r in written)
    assert made.records("blocker") == [] and made.records("decision") == []


# ------------------------------------------------------------------ AT-7: no attempt left: grade 2 with the findings

@pytest.mark.req("FR-187", "FR-183")
def test_changes_requested_without_an_attempt_left_make_the_change_grade_2_and_the_humans_approval_merges_it(tmp_path, monkeypatch, capsys):
    made = project_with_plan(tmp_path, monkeypatch, capsys, attempts=1)
    made.role_adapter.verdict = "changes_requested"
    in_a_session(made)
    ran = made.factory("plan", "run", PLAN, "--json")
    assert ran.code == 0, ran
    data = ran.json["data"]
    orders = orders_of(made, TASK)
    assert len(orders) == 2 and orders[1]["attempt"] == 2                   # the one attempt of the plan
    reviews = [r for r in made.records("review") if r.data["task"] == TASK]
    assert [r.data["verdict"] for r in reviews] == ["changes_requested", "changes_requested"]
    assert graded_approvals(made) == [] and data["approved"] == [] and data["merged"] == []     # the core signs none (item 11)
    task = data["tasks"][0]
    assert task["phase"] == "ready_for_review"
    assert f"grade 2, a human approves it: no_blocking_finding: the review {reviews[1].id} of the Reviewer requests changes: " in task["waits_for"]
    run = orders[1]["run"]
    by_hand = made.factory("run", TASK)                                      # no third run by hand either
    assert by_hand.code == 0 and "exists already" in by_hand.out and len(orders_of(made, TASK)) == 2
    plan = yaml.safe_load(made.project.git("show", f"main:plans/{PLAN}.yaml"))
    no_start = plan_module.follow_up(made.project.repo, made.records(), TASK, orders[1]["starts_from"]["approval"], plan, made.project.main)
    assert isinstance(no_start, plan_module.NoStart)
    assert no_start.reason == f"the review {reviews[1].id} requests changes, and the task {TASK} has used its 1 correction attempts of the plan {PLAN}; a human decides on the change"
    assert made.factory("session", "close").code == 0
    assert made.factory("approve", "change", run).code == 0 and made.factory("merge", run).code == 0      # the human decides
    assert len(made.records("review")) == 2                                 # no review follows a human's approval


# ------------------------------------------------------------------ AT-9 and the refusals: the change waits

@pytest.mark.req("FR-187", "SR-053")
@pytest.mark.parametrize("table, word", [
    ('model = "not reported"\nprovider = "test"\ncredential = "FACTORY_REVIEWER_KEY"\n', "the model the Implementer reported"),
    ('model = "gpt-5"\nprovider = "openai"\n', "the Reviewer has no credential"),
    (f'model = "gpt-5"\nprovider = "openai"\ncredential = "{TOKEN_LIKE}"\n', "has the form of a secret"),
    ('model = "gpt-5"\nprovider = "openai"\ncredential = "FACTORY_ASSISTANT_API_KEY"\n', "owner's own key"),
])
def test_a_reviewer_the_core_refuses_leaves_no_record_and_the_change_waits_with_the_reason(tmp_path, monkeypatch, capsys, table, word):
    made = project_with_plan(tmp_path, monkeypatch, capsys)
    home = tmp_path / "home" / ".factory"
    home.mkdir(parents=True)
    (home / "config.toml").write_text(f"[roles.reviewer]\n{table}", encoding="utf-8")
    in_a_session(made)
    ran = made.factory("plan", "run", PLAN, "--json")
    assert ran.code == 0, ran
    data = ran.json["data"]
    assert made.records("role-run") == [] and made.records("review") == [] and graded_approvals(made) == []
    assert data["tasks"][0]["phase"] == "ready_for_review" and "no review by the Reviewer: " in data["tasks"][0]["waits_for"]
    assert word in data["tasks"][0]["waits_for"], data["tasks"][0]["waits_for"]
    assert made.role_adapter.requests == []


# ------------------------------------------------------------------ the gate and the catalog agree on the reviewing roles

@pytest.mark.req("SR-052")
def test_the_reviewing_roles_the_gate_requires_are_the_built_reviewing_roles_of_the_catalog():
    assert list(merge_rule.REVIEWING_ROLES) == [r.key for r in roles.CATALOG if r.stage == roles.REVIEWING and r.built] == ["reviewer", "security-engineer"]
    assert "no_blocking_finding" in merge_rule.GRADE_CRITERIA


# ------------------------------------------------------------------ the HTTP role adapter

def sent(monkeypatch, reply, variable="FACTORY_REVIEWER_KEY"):
    """A fake of the HTTP call that remembers the one request and answers with the reply."""
    calls = []
    monkeypatch.setenv(variable, TOKEN_LIKE)

    def send(url, body, headers):
        calls.append((url, json.loads(body), headers))
        return reply
    return send, calls


REQUEST_OF = {"role": "reviewer", "model": "m", "instruction": "Review.", "inputs": ()}


@pytest.mark.req("FR-186", "SR-053")
def test_the_http_adapter_sends_the_instruction_and_the_inputs_to_the_provider_with_the_key_the_credential_names(monkeypatch):
    from factory.role_runs import Input, Request
    request = Request("reviewer", "claude-x", "Review the change.", (Input("diff", "a..b", "+++ b/src/x.py\n+1"),))
    anthropic = {"model": "claude-x-1", "content": [{"type": "text", "text": '{"verdict": "ok", "findings": [{"severity": "note", "path": "src/x.py", "text": "Fine."}]}'}],
                 "usage": {"input_tokens": 10, "output_tokens": 5}}
    send, calls = sent(monkeypatch, anthropic)
    answer = HttpRoleAdapter(Access("claude-x", "anthropic", "FACTORY_REVIEWER_KEY"), send=send).answer(request)
    (url, body, headers) = calls[0]
    assert url == ENDPOINTS["anthropic"] and headers["x-api-key"] == TOKEN_LIKE and "anthropic-version" in headers
    assert body["model"] == "claude-x" and body["system"].startswith("Review the change.") and "one JSON object" in body["system"]
    assert body["messages"] == [{"role": "user", "content": "## diff (a..b)\n+++ b/src/x.py\n+1"}]
    assert answer.verdict == "ok" and answer.model_reported == "claude-x-1" and answer.usage["tokens"] == {"input": 10, "output": 5}
    assert [(f.severity, f.path, f.text) for f in answer.findings] == [("note", "src/x.py", "Fine.")]
    assert TOKEN_LIKE not in repr(answer) and TOKEN_LIKE not in repr(request)
    openai = {"model": "gpt-x", "choices": [{"message": {"content": '{"verdict": "changes_requested", "findings": [{"severity": "blocking", "path": "src/x.py", "text": "Wrong."}]}'}}],
              "usage": {"prompt_tokens": 7, "completion_tokens": 3}}
    send, calls = sent(monkeypatch, openai, "REVIEWER_KEY_FILE")
    answer = HttpRoleAdapter(Access("gpt-x", "openai", "REVIEWER_KEY_FILE"), send=send).answer(request)
    (url, body, headers) = calls[0]
    assert url == ENDPOINTS["openai"] and headers["Authorization"] == f"Bearer {TOKEN_LIKE}" and body["messages"][0]["role"] == "system"
    assert answer.verdict == "changes_requested" and answer.findings[0].severity == "blocking" and answer.usage["tokens"] == {"input": 7, "output": 3}


@pytest.mark.req("SR-053")
def test_the_http_adapter_reads_the_key_from_a_file_too_and_refuses_without_one_or_for_an_unknown_provider(tmp_path, monkeypatch):
    from factory.role_runs import Request
    monkeypatch.delenv("FACTORY_REVIEWER_KEY", raising=False)
    request = Request("reviewer", "m", "Review.", ())
    with pytest.raises(RoleRefused, match="gives this process no key: the variable FACTORY_REVIEWER_KEY is not set"):
        HttpRoleAdapter(Access("m", "anthropic", "FACTORY_REVIEWER_KEY"), send=lambda *a: {}).answer(request)
    key_file = tmp_path / "reviewer.key"
    key_file.write_text(TOKEN_LIKE + "\n", encoding="utf-8")
    calls = []
    reply = {"content": [{"type": "text", "text": "not json"}], "usage": {}}
    answer = HttpRoleAdapter(Access("m", "anthropic", str(key_file)), send=lambda u, b, h: calls.append(h) or reply).answer(request)
    assert calls[0]["x-api-key"] == TOKEN_LIKE
    assert answer.verdict is None and answer.findings == () and answer.model_reported == "not reported"      # a failed role run, no review
    with pytest.raises(RoleRefused, match="no role adapter reaches the provider 'other'"):
        HttpRoleAdapter(Access("m", "other", "X"))


# ------------------------------------------------------------------ the answer of a real model: fences, prose, cost (acceptance of 15 Dec 2026)

FENCED = 'Here is my review.\n\n```json\n{"verdict": "OK", "findings": [{"severity": "note", "path": "./src/x.py:12", "text": "Fine."}]}\n```\n'


def anthropic_reply(text, model="claude-opus-5-5", tokens=(10, 5)):
    return {"model": model, "content": [{"type": "text", "text": text}], "usage": {"input_tokens": tokens[0], "output_tokens": tokens[1]}}


@pytest.mark.req("FR-186", "FR-187")
def test_the_http_adapter_reads_a_fenced_answer_after_prose_keeps_its_text_and_estimates_the_cost_at_the_list_price(monkeypatch):
    from factory.role_runs import Input, Request
    request = Request("reviewer", "claude-opus-5-5", "Review the change.", (Input("diff", "a..b", "+++ b/src/x.py\n+1"),))
    send, calls = sent(monkeypatch, anthropic_reply(FENCED))
    answer = HttpRoleAdapter(Access("claude-opus-5-5", "anthropic", "FACTORY_REVIEWER_KEY"), send=send).answer(request)
    assert answer.verdict == "OK" and answer.text == FENCED                                   # the spelling is the runner's to conform
    assert [(f.severity, f.path, f.text) for f in answer.findings] == [("note", "./src/x.py:12", "Fine.")]
    assert answer.usage["estimated_cost_usd"] == pytest.approx((10 * 4.0 + 5 * 20.0) / 1e6) and answer.usage["models"] == {"claude-opus-5-5": {"input": 10, "output": 5}}
    send, calls = sent(monkeypatch, anthropic_reply("```yaml\nverdict: changes requested\nfindings:\n  - {severity: blocking, path: src/x.py, text: Wrong.}\n```", "claude-sonnet-5-5", (1000, 100)))
    answer = HttpRoleAdapter(Access("claude-sonnet-5-5", "anthropic", "FACTORY_REVIEWER_KEY"), send=send).answer(request)
    assert answer.verdict == "changes requested" and answer.findings[0].path == "src/x.py" and answer.usage["estimated_cost_usd"] == pytest.approx(0.003)
    send, calls = sent(monkeypatch, anthropic_reply("I cannot review this.", "claude-new-model"))
    answer = HttpRoleAdapter(Access("claude-new-model", "anthropic", "FACTORY_REVIEWER_KEY"), send=send).answer(request)
    assert answer.verdict is None and answer.text == "I cannot review this." and answer.usage["estimated_cost_usd"] == "not reported"   # no price: no guess


@pytest.mark.req("FR-187")
def test_the_http_adapter_sends_the_first_answer_and_the_problem_back_for_the_one_corrective_retry(monkeypatch):
    from factory.role_runs import Input, Request
    request = Request("reviewer", "m", "Review.", (Input("diff", "a..b", "+1"),), previous="Sure, approved!", correction="the answer holds no verdict")
    for provider, variable, first in (("anthropic", "FACTORY_REVIEWER_KEY", 0), ("openai", "FACTORY_REVIEWER_KEY", 1)):
        send, calls = sent(monkeypatch, anthropic_reply("{}") if provider == "anthropic" else
                           {"model": "gpt-x", "choices": [{"message": {"content": "{}"}}], "usage": {}})
        HttpRoleAdapter(Access("m", provider, variable), send=send).answer(request)
        messages = calls[0][1]["messages"][first:]
        assert [m["role"] for m in messages] == ["user", "assistant", "user"] and messages[1]["content"] == "Sure, approved!"
        assert messages[2]["content"] == "The answer above was not accepted: the answer holds no verdict. Answer once more, in exactly the form asked for, and nothing else."


# ------------------------------------------------------------------ a failed review never stops the plan; the owner is told what to do

@pytest.mark.req("FR-187", "FR-182")
def test_a_role_output_that_fails_twice_leaves_the_task_waiting_with_the_kept_answer_and_the_plan_goes_on(tmp_path, monkeypatch, capsys):
    made = project_with_plan(tmp_path, monkeypatch, capsys, after=False, second_paths="src/report/")
    made.role_adapter.next = [("approved", ()), ("Approved!", ())]        # the first change: two answers outside the forms; the second change: ok
    ran = made.factory("plan", "run", PLAN, "--json")
    assert ran.code == 0, ran
    data = ran.json["data"]
    first, second = (next(t for t in data["tasks"] if t["id"] == task) for task in (TASK, OTHER_TASK))
    (failed,) = [r for r in made.records("role-run") if r.data["outcome"] == "failed"]
    kept = tmp_path / "home" / ".factory" / "role-outputs" / f"{failed.id}.txt"
    assert first["phase"] == "ready_for_review" and first["waits_for"] == (
        f"no review by the Reviewer: its role run {failed.id} failed: the verdict 'Approved!' is not one of ok, changes_requested; "
        f"the answer of the model is kept at {kept}")
    assert kept.is_file() and "Approved!" in kept.read_text(encoding="utf-8")
    assert second["phase"] == "ready_for_review" and second["waits_for"].startswith("your approval of the change")   # the other task went on
    assert len([r for r in made.records("review")]) == 1 and len(made.role_adapter.requests) == 3
    assert ran.json["next"] == {"command": f"factory plan run {PLAN}"}
    status = made.factory("plan", "status", PLAN, "--json")
    (row,) = status.json["data"]["failed_role_runs"]
    assert row == {"role_run": failed.id, "role": "reviewer", "run": first["run"], "reason": failed.data["reason"], "kept": str(kept)}
    shown = made.factory("plan", "status", PLAN)
    assert f"role run {failed.id} of the Reviewer on {first['run']} failed" in shown.out and str(kept) in shown.out
    again = made.factory("plan", "run", PLAN, "--json")                                            # the retry the next line names
    assert again.code == 0 and len(made.records("review")) == 2 and again.json["data"]["tasks"][0]["waits_for"].startswith("your approval")
    assert made.factory("plan", "status", PLAN, "--json").json["data"]["failed_role_runs"] == []  # the head is reviewed now
    assert any("estimated cost 0.0100 USD" in step for step in again.json["data"]["steps"])


@pytest.mark.req("FR-187")
def test_a_review_record_the_core_cannot_write_fails_that_role_run_only_and_the_plan_goes_on(tmp_path, monkeypatch, capsys):
    from factory.records import RecordError
    from factory.role_runs import RoleRunner
    made = project_with_plan(tmp_path, monkeypatch, capsys)

    def refused(self, role_key, run_id, access):
        raise RecordError(tmp_path / "Temp" / "factory-role-x" / "record.yaml", "findings/3/path: does not match any of the allowed forms")

    monkeypatch.setattr(RoleRunner, "perform", refused)
    ran = made.factory("plan", "run", PLAN)
    assert ran.code == 0, ran
    run = made.run_id()
    assert f"{run} waits for the human: no review by the Reviewer: " in ran.out and "findings/3/path" in ran.out
    assert f"{run}: factory plan run {PLAN} ({shell.name()}) again retries the review; factory approve change {run} ({shell.name()}) decides without it" in ran.out
    assert ran.next == f"factory plan run {PLAN}" and "correct the file" not in ran.out


@pytest.mark.req("FR-187")
def test_the_cost_of_a_role_run_is_said_with_every_review_and_a_model_without_a_price_is_said_so(tmp_path, monkeypatch, capsys):
    made = project_with_plan(tmp_path, monkeypatch, capsys)
    made.role_adapter.cost_usd = None
    ran = made.factory("plan", "run", PLAN, "--json")
    assert ran.code == 0 and any("verdict ok; cost not estimated: no list price for the model test-reviewer" in step for step in ran.json["data"]["steps"])


# ------------------------------------------------------------------ the credential of a role is checked before any run starts

@pytest.mark.req("SR-053", "FR-187")
def test_plan_run_and_doctor_refuse_a_role_credential_that_gives_this_process_no_key_before_any_run_starts(tmp_path, monkeypatch, capsys):
    made = project_with_plan(tmp_path, monkeypatch, capsys)
    home = tmp_path / "home" / ".factory"
    home.mkdir(parents=True)
    (home / "config.toml").write_text('[roles.reviewer]\nmodel = "gpt-5"\nprovider = "openai"\ncredential = "FACTORY_REVIEWER_KEY"\n', encoding="utf-8")
    monkeypatch.delenv("FACTORY_REVIEWER_KEY", raising=False)
    ran = made.factory("plan", "run", PLAN, "--json")
    assert ran.code == 3 and ran.json["error"]["code"] == "role_credential_missing", ran
    assert ran.json["error"]["text"] == ("the Reviewer cannot run: the credential FACTORY_REVIEWER_KEY gives this process no key: the variable "
                                         "FACTORY_REVIEWER_KEY is not set and no file FACTORY_REVIEWER_KEY can be read; a window opened before "
                                         "the variable was set does not see it")
    assert ran.json["next"]["action"].endswith(f"then run factory plan run {PLAN} ({shell.name()}) again") and made.records("workorder") == []   # nothing started
    doctor = made.factory("doctor", "--json").json
    (check,) = [c for c in doctor["data"]["checks"] if c["name"].startswith("credential of the Reviewer")]
    assert check["name"] == "credential of the Reviewer (FACTORY_REVIEWER_KEY, value not shown)" and not check["ok"] and "window opened before" in check["detail"]
    monkeypatch.setenv("FACTORY_REVIEWER_KEY", TOKEN_LIKE)
    doctor = made.factory("doctor", "--json").json
    (check,) = [c for c in doctor["data"]["checks"] if c["name"].startswith("credential of the Reviewer")]
    assert check["ok"] and check["detail"] == "gives this process a key" and TOKEN_LIKE not in str(doctor)
    ran = made.factory("plan", "run", PLAN, "--json")
    assert ran.code == 0 and len(made.records("role-run")) >= 1 and made.records("role-run")[0].data["credential"] == "FACTORY_REVIEWER_KEY"
    assert TOKEN_LIKE not in str(made.records()) and TOKEN_LIKE not in ran.out
