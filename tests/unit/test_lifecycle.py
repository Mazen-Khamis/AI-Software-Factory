"""The chain of every task in nine links, from its intent to its merge (A-4 of the proposal for vision 1.4; the resource
`lifecycle`): what each link says when its record is there, not there yet, never coming, outdated or not valid, and who
signed. The links are pure functions over facts; the live tests read temporary projects with throwaway keys. No test calls
GitHub or a model.
"""

import dataclasses
import json
import subprocess

import pytest
import yaml

from factory.application import lifecycle_links, views
from factory.application.lifecycle_links import LINKS, TaskFacts, links_of
from factory.center.adapters import LiveAdapter
from factory.center.server import make_server
from factory.records_branch import Record
from factory.status import States
from helpers.cli_project import CliProject
from helpers.records_project import fixture as record_file
from helpers.task_project import OTHER_TASK, TASK
from test_command_center_server import conforms, errors, fixture, schema
from test_drafts_resource import APPROVED, QUESTIONS, REJECTED, with_four_drafts
from test_intent import made as drafting_project  # noqa: F401 - the project with the fake drafting platform
from test_plan_center import graded_plan
from test_plan_run import PLAN

HUMAN, FACTORY, SESSION = "owner@role-human", "factory@role-factory", "SES-20261205T090000Z-5e5510@role-session"
STATE = {name: f"sha256:{digit * 64}" for name, digit in zip(("frame", "requirement", "task", "tests", "plan", "old"), "abcde0")}
HEAD, BASE, MERGED = "9" * 40, "3" * 40, "5" * 40
PLAN_FILE = yaml.safe_load(record_file("plan.yaml"))


def record(name, signer=FACTORY, **changes) -> Record:
    """A record of the examples of the formats with some fields changed."""
    data = {**yaml.safe_load(record_file(f"{name}.yaml")), **changes}
    return Record(data["schema"].split("/")[1], data["id"], f"{data['id']}.yaml", "0" * 40, signer, data)


def approval_of_states(**changed) -> Record:
    state = {**STATE, **changed}
    covers = [{"kind": kind, "ref": ref, "state": state[kind]} for kind, ref in
              (("frame", "trusscalc"), ("requirement", "REQ-0001"), ("task", TASK), ("tests", TASK))]
    return record("approval-states", HUMAN, covers=covers)


def approval_of_the_plan(**changed) -> Record:
    states = approval_of_states(**changed).data["covers"]
    plan = {"kind": "plan", "ref": PLAN_FILE["id"], "state": {**STATE, **changed}["plan"]}
    return record("approval-plan", HUMAN, covers=[states[0], plan, *states[1:]])


def run_view(number=1, *, record_of_run=True, evidence=("passed",), approvals=(), rejections=(), head=HEAD, states=STATE,
             attested=True) -> views.RunView:
    run, order = f"RUN-20261213T10000{number}Z-00000{number}", f"WO-20261213T10000{number}Z-00000{number}"
    ordered = record("workorder", id=order, run=run, attempt=number, starts_from={"approval": approval_of_states().id, "states": {
        kind: states[kind] for kind in ("frame", "requirement", "task", "tests")}})
    view = views.RunView(run, TASK, ordered)
    if record_of_run:
        view.record = record("run", id=run, work_order=order, implementation_commit=head)
    view.evidence = [record("evidence", id=f"EV-20261213T10100{at}Z-00000{number}", agent_run=run, work_order=order, result=result,
                            implementation_commit=head, test_state=STATE["tests"], attestation={"verified": attested})
                     for at, result in enumerate(evidence)]
    view.approvals, view.rejections = list(approvals), list(rejections)
    return view


def approval_of_change(name="approval-change", signer=HUMAN, evidence="EV-20261213T101000Z-000001") -> Record:
    return record(name, signer, covers=[{"kind": "change", "ref": TASK, "commit": HEAD, "evidence": evidence}])


def review(run=1, head=HEAD, **changes) -> Record:
    return record("review", run=f"RUN-20261213T10000{run}Z-00000{run}", head=head, **changes)


def facts(**changes) -> TaskFacts:
    """A task of a plan, approved with the plan and never started; `changes` as the test needs them."""
    role_run = record("role-run")
    draft = {"task": "TASK-0003", "created": "2026-12-13T09:00:00Z", "state": "approved", "waits_for": None,
             "merged": {"commit": BASE, "pull_request": 41, "plan": PLAN_FILE["id"]}}
    made = TaskFacts(id=TASK, on_default=True, states=States("trusscalc", "REQ-0001", TASK, *(STATE[kind] for kind in (
        "frame", "requirement", "task", "tests"))), broken=None, tests=3, draft=draft, draft_unreadable=None, plan=PLAN_FILE,
        plan_code="in_progress", plan_file=STATE["plan"], approvals=[approval_of_the_plan()], runs=[], merges={}, reviews=[],
        role_runs={role_run.id: role_run}, blockers=[], abandoned=None)
    return dataclasses.replace(made, **changes)


ALONE = {"plan": None, "plan_code": None, "plan_file": None, "draft": None, "approvals": [approval_of_states()]}
ONLY_A_DRAFT = {**ALONE, "on_default": False, "states": None, "tests": 0, "approvals": [],
                "draft": {"task": TASK, "created": "2026-12-24T08:15:40Z", "state": "questions", "waits_for": "owner", "merged": None}}


def links(**changes) -> dict:
    return {link["id"]: link for link in links_of(facts(**changes))}


def states_of(found) -> dict:
    return {name: link["state"] for name, link in found.items()}


# ---------------------------------------------------------------- the state of a link

@pytest.mark.req("FR-120", "FR-161")
def test_a_task_that_was_never_started_has_what_the_default_branch_holds_and_the_rest_is_not_there_yet():
    found = links()
    assert tuple(found) == LINKS
    assert states_of(found) == {**dict.fromkeys(("intent", "requirement", "plan", "tests"), "recorded"),
                                **dict.fromkeys(("code", "results", "review", "approval", "merge"), "not_yet")}
    assert found["plan"]["current"][0]["result"] == "in_progress" and found["plan"]["current"][0]["approval"]["signer"]["kind"] == "human_key"
    assert found["code"]["reason"] == "no run was started" and found["code"]["current"] == []


@pytest.mark.req("FR-120", "FR-161")
def test_what_never_comes_is_not_called_not_yet_and_what_the_product_cannot_record_is_called_planned():
    found = links(**ALONE)
    assert {name for name, state in states_of(found).items() if state == "absent"} == {"intent", "plan", "review"}
    assert {part["id"] for link in found.values() for part in link["planned"]} == {"owner_assessment", "merged_by", "gate_result"}
    merged = links(runs=[run_view(evidence=())], merges={run_view().run: (MERGED, "2026-12-13T11:00:00Z")})
    assert states_of(merged)["results"] == states_of(merged)["review"] == states_of(merged)["approval"] == "absent"
    assert merged["approval"]["reason"].startswith("the change was merged without it")


@pytest.mark.req("FR-120")
def test_a_draft_that_is_not_approved_is_a_chain_with_its_intent_alone():
    found = links(**ONLY_A_DRAFT)
    assert found["intent"]["current"][0]["result"] == "questions" and found["intent"]["current"][0]["pull_request"] is None
    assert set(states_of(found).values()) == {"recorded", "not_yet"} and found["requirement"]["reason"] == "follows the approval of the draft"
    unreadable = links(**{**ONLY_A_DRAFT, "draft": None, "draft_unreadable": "intent.md has no valid header"})
    assert (unreadable["intent"]["state"], unreadable["intent"]["reason"]) == ("invalid", "intent.md has no valid header")


@pytest.mark.req("FR-120", "FR-161")
@pytest.mark.parametrize("link, state, reason, changes", [
    ("requirement", "invalid", "cannot be read", {"states": None, "broken": "requirements/REQ-0001.yaml: cannot be read"}),
    ("tests", "invalid", "cannot be read", {"states": None, "broken": "requirements/REQ-0001.yaml: cannot be read"}),
    ("requirement", "stale", "approved another state of it", {"approvals": [approval_of_the_plan(requirement=STATE["old"])]}),
    ("tests", "stale", "approved another state of it", {"approvals": [approval_of_the_plan(tests=STATE["old"])]}),
    ("plan", "stale", "approved another state of it", {"approvals": [approval_of_the_plan(plan=STATE["old"])]}),
    ("plan", "stale", "no plan of the default branch", {"plan": None}),
    ("code", "not_yet", "is open", {"runs": [run_view(record_of_run=False)]}),
    ("code", "stale", "states that are no longer current", {"runs": [run_view(states={**STATE, "requirement": STATE["old"]})]}),
    ("approval", "stale", "states that are no longer current",
     {"runs": [run_view(states={**STATE, "task": STATE["old"]}, approvals=[approval_of_change()])]}),
    ("results", "not_yet", "not recorded yet", {"runs": [run_view(evidence=())]}),
    ("results", "invalid", "attestation", {"runs": [run_view(attested=False)]}),
    ("review", "not_yet", "no review of the Reviewer for the change 9999999", {"runs": [run_view()]}),
    ("approval", "not_yet", "the change waits for its approval", {"runs": [run_view()]}),
    ("approval", "stale", "not the latest passed evidence", {"runs": [run_view(evidence=("passed", "passed"), approvals=[approval_of_change()])]}),
    ("merge", "not_yet", "approved and not merged", {"runs": [run_view(approvals=[approval_of_change()])]}),
    ("results", "not_yet", "stopped by the blocker BLK-",
     {"runs": [run_view(evidence=())], "blockers": [record("blocker", reason={"code": "verification_failed", "text": "x"})]}),
    ("code", "not_yet", "abandoned by the decision DEC-1", {"abandoned": "DEC-1"}),
])
def test_a_link_says_that_its_record_is_missing_outdated_or_not_valid_and_why(link, state, reason, changes):
    found = links(**changes)[link]
    assert found["state"] == state and reason in found["reason"], found


# ---------------------------------------------------------------- what counts, and who signed

@pytest.mark.req("FR-120", "FR-161")
def test_the_latest_run_counts_and_everything_of_the_earlier_ones_stays_as_history():
    first = run_view(1, head=BASE, evidence=("failed",))
    second = run_view(2, approvals=[approval_of_change(evidence="EV-20261213T101000Z-000002")])
    old, new = review(1, BASE, id="REV-20261213T101500Z-000001", verdict="changes_requested"), review(2)
    found = links(runs=[first, second], reviews=[old, new], merges={second.run: (MERGED, "2026-12-13T11:00:00Z")})
    assert set(states_of(found).values()) == {"recorded"}
    for name, now, before in (("code", second.run, [first.run]), ("results", second.evidence[0].id, [first.evidence[0].id]),
                              ("review", new.id, [old.id]), ("approval", second.approvals[0].id, []), ("merge", MERGED, [])):
        assert [entry["id"] for entry in found[name]["current"]] == [now] and [entry["id"] for entry in found[name]["history"]] == before
    assert found["results"]["history"][0]["result"] == "failed" and found["code"]["current"][0]["attempt"] == 2
    assert found["code"]["current"][0]["estimated_cost_usd"] == 0.0372 and found["review"]["current"][0]["estimated_cost_usd"] == 0.01
    assert found["review"]["current"][0]["findings"] == 1 and found["review"]["current"][0]["blocking"] == 0
    assert found["merge"]["current"][0]["at"] == "2026-12-13T11:00:00Z"


@pytest.mark.req("FR-161", "FR-183")
@pytest.mark.parametrize("approval, kind, session, plan", [
    (approval_of_change(), "human_key", None, None),
    (approval_of_change("approval-session", SESSION), "session", SESSION.split("@")[0], None),
    (approval_of_change("approval-grade", SESSION), "plan_grade_1", SESSION.split("@")[0], PLAN_FILE["id"])])
def test_the_approval_says_which_key_signed_it_and_never_the_name_of_the_signer(approval, kind, session, plan):
    link = links(runs=[run_view(approvals=[approval])])["approval"]
    assert link["state"] == "recorded" and link["current"][0]["signer"] == {"kind": kind, "session": session, "plan": plan}
    assert "@role" not in json.dumps(link)


@pytest.mark.req("FR-161")
def test_a_rejection_is_what_counts_even_beside_an_approval():
    rejected = record("rejection", HUMAN, covers=[{"kind": "change", "ref": TASK, "commit": HEAD}])
    link = links(runs=[run_view(approvals=[approval_of_change()], rejections=[rejected])])["approval"]
    assert [entry["result"] for entry in link["current"]] == ["rejected"] and [entry["result"] for entry in link["history"]] == ["approved"]


@pytest.mark.support
def test_the_fixtures_of_the_contract_hold_every_state_every_signer_and_every_link_in_its_order():
    assert schema("lifecycle")["properties"]["links"]["items"]["enum"] == list(LINKS)
    found = [link for case in ("normal", "warning") for task in fixture(f"lifecycle.{case}")["data"]["tasks"] for link in task["links"]]
    assert {link["state"] for link in found} == set(lifecycle_links.STATES)
    assert [link["id"] for link in found[:9]] == list(LINKS)
    assert {entry["signer"]["kind"] for link in found if link["id"] == "approval" for entry in link["current"]} == {
        "human_key", "session", "plan_grade_1"}


# ---------------------------------------------------------------- live projects

def read(made, task=TASK):
    """The row of one task as the server answers it, and its links."""
    answer = LiveAdapter(made.project.repo).get("lifecycle")
    assert answer["outcome"] == "done" and conforms(answer), (answer["error"], errors(schema("lifecycle"), answer["data"]))
    row = next(row for row in answer["data"]["tasks"] if row["id"] == task)
    return row, {link["id"]: link for link in row["links"]}


@pytest.mark.req("FR-120", "FR-161", "IR-026")
def test_a_task_is_followed_from_its_run_to_its_merge_and_every_step_reaches_the_open_page(tmp_path, monkeypatch, capsys):
    """A-7: the event stream compares the picture of the server; every new record and the merge move it."""
    made = CliProject(tmp_path, monkeypatch, capsys)
    server = make_server(LiveAdapter(made.project.repo), 0)
    pictures = [server.picture()]
    made.to_evidence()
    run = made.project.of_kind("run")[0].id
    row, found = read(made)
    pictures.append(server.picture())
    assert row["status"] == "verified" and row["plan"] is None and found["tests"]["current"][0]["files"] == 1
    assert states_of(found) == {"intent": "absent", "requirement": "recorded", "plan": "absent", "code": "recorded", "tests": "recorded",
                                "results": "recorded", "review": "absent", "approval": "not_yet", "merge": "not_yet"}
    assert made.factory("approve", "change", run).code == 0
    pictures.append(server.picture())
    assert read(made)[1]["approval"]["current"][0]["signer"]["kind"] == "human_key"
    assert made.factory("merge", run).code == 0
    made.pull_main()
    pictures.append(server.picture())
    (merge,) = read(made)[1]["merge"]["current"]
    monkeypatch.setenv("TZ", "UTC")
    assert merge["at"] == made.project.git("show", "-s", "--date=format-local:%Y-%m-%dT%H:%M:%SZ", "--format=%cd", merge["id"])
    assert len(set(pictures)) == len(pictures)
    server.server_close()


@pytest.mark.req("FR-120", "FR-161", "FR-183")
def test_a_task_of_a_plan_shows_its_attempts_its_review_and_the_approval_the_plan_gave(tmp_path, monkeypatch, capsys):
    made = graded_plan(tmp_path, monkeypatch, capsys)
    row, found = read(made)
    assert row["plan"] == PLAN and found["plan"]["current"][0]["approval"]["signer"]["kind"] == "human_key"
    assert [entry["result"] for entry in found["results"]["history"] + found["results"]["current"]] == ["failed", "passed"]
    assert len(found["code"]["history"]) == 1 and found["review"]["current"][0]["model"] == "test-reviewer"
    signer = found["approval"]["current"][0]["signer"]
    assert signer["kind"] == "plan_grade_1" and signer["plan"] == PLAN and signer["session"].startswith("SES-")


@pytest.mark.req("FR-120", "FR-190")
def test_an_open_draft_is_the_begin_of_a_chain_and_an_approved_one_the_intent_of_its_task(drafting_project):  # noqa: F811
    with_four_drafts(drafting_project)
    for task, result in ((QUESTIONS, "questions"), (REJECTED, "rejected"), (APPROVED, "approved")):
        row, found = read(drafting_project, task)
        assert found["intent"]["current"][0]["result"] == result
        assert (row["requirement"] is None) == (found["requirement"]["state"] == "not_yet") == (task != APPROVED)


@pytest.mark.req("FR-161", "FR-148")
def test_a_changed_requirement_makes_its_link_stale_and_those_of_the_run_that_started_before(tmp_path, monkeypatch, capsys):
    made = CliProject(tmp_path, monkeypatch, capsys)
    made.to_evidence()
    made.project.commit("main", {"requirements/REQ-0001.yaml": record_file("requirement.yaml") + b"# changed\n"})
    row, found = read(made)
    assert row["status"] == "stale" and found["tests"]["state"] == "recorded"
    assert found["requirement"]["state"] == found["code"]["state"] == found["results"]["state"] == "stale"


@pytest.mark.req("FR-161")
def test_a_task_that_cannot_be_read_says_so_in_its_chain_and_the_others_are_answered(tmp_path, monkeypatch, capsys):
    made = CliProject(tmp_path, monkeypatch, capsys)
    made.project.commit("main", {f"tasks/{OTHER_TASK}.yaml": b"schema: factory/task/1\n"})
    row, found = read(made, OTHER_TASK)
    assert row["status"] is None and found["requirement"]["state"] == "invalid" and OTHER_TASK in found["requirement"]["reason"]
    assert read(made)[1]["requirement"]["state"] == "recorded"


@pytest.mark.req("FR-148", "QR-025")
def test_the_processes_do_not_grow_with_the_runs_of_a_project(tmp_path, monkeypatch, capsys):
    """Issue #141: no link asks Git a question of its own."""
    made = CliProject(tmp_path, monkeypatch, capsys)
    made.to_evidence()
    asked, started = [], subprocess.run
    adapter = LiveAdapter(made.project.repo)
    adapter.get("lifecycle")
    monkeypatch.setattr(subprocess, "run", lambda words, *more, **options: asked.append(words) or started(words, *more, **options))
    counts = []
    for number in range(3):
        name = f"20250102T00000{number}Z-00000{number}"
        order = yaml.safe_load(record_file("workorder.yaml")) | {"id": f"WO-{name}", "run": f"RUN-{name}", "base_commit": made.project.main}
        made.project.commit("factory-records", {f"workorders/WO-{name}.yaml": yaml.safe_dump(order).encode()}, key=made.project.factory)
        asked.clear()
        code = adapter.get("lifecycle")["data"]["tasks"][0]["links"][3]
        counts.append(len(asked))
        assert len(code["history"]) == number + 1
    assert len(set(counts)) == 1, counts


@pytest.mark.req("FR-166", "FR-194")
def test_the_public_view_holds_the_chains_without_an_open_draft_a_name_a_command_or_a_path(drafting_project, tmp_path):  # noqa: F811
    with_four_drafts(drafting_project)
    folder = tmp_path / "public"
    assert drafting_project.factory("export", "--public", folder).code == 0
    text = (folder / "data" / "projects-trusscalc-lifecycle.json").read_text(encoding="utf-8")
    answer = json.loads(text)
    assert conforms(answer) and {row["id"] for row in answer["data"]["tasks"]} == {TASK, OTHER_TASK, APPROVED}
    assert "@role" not in text and "factory approve" not in text and str(tmp_path) not in text and "folder" not in text
