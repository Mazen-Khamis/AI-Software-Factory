"""A draft whose next step is the owner's waits like everything else that waits: in the inbox, in the light, in the overview, in
the portfolio and for the managers (FR-146, FR-147, FR-178); and what was refused of it goes when it moved on (FR-164).

The project is the one of tests/unit/test_intent.py with the fake drafting platform; nothing calls a model or GitHub.
"""

import json
import re
import subprocess
from types import SimpleNamespace

import pytest

from factory.application import config, manager_reach, overview as overview_view, registry
from factory.application.context import Context
from factory.center import adapters, export, live_rows
from factory.center.jobs import Jobs, subject_of
from test_command_center_server import conforms
from test_drafts_resource import QUESTIONS, READY, REJECTED, answered, with_four_drafts
from test_intent import INTENT, made  # noqa: F401 - the project with the fake drafting platform


def context_of(made):  # noqa: F811
    return Context(config.load(SimpleNamespace(project=str(made.project.repo))), reading=True)


def drafts_of(items):
    return {item["task"]: item["kind"] for item in items if item["kind"].endswith("_draft")}


@pytest.mark.req("FR-146", "FR-147", "FR-178", "SR-060")
def test_a_draft_that_waits_for_the_owner_waits_in_every_answer_alike_and_one_with_the_drafter_does_not(made):  # noqa: F811
    with_four_drafts(made)                                     # one ready, one with questions, one with the drafter, one approved
    wanted = {READY: "approve_draft", QUESTIONS: "answer_draft"}
    listed = made.factory("inbox", "--json").json["data"]["items"]
    assert drafts_of(listed) == wanted
    overview = made.factory("overview", "--json").json["data"]
    assert drafts_of(overview["waiting"]) == wanted and overview["summary"]["decisions_waiting"] == len(overview["waiting"])
    assert len(overview["exceptions"]) == len(overview["waiting"])
    adapter = adapters.LiveAdapter(made.project.repo)
    registry.write([made.project.repo])
    portfolio = adapters.RegistryAdapter().get("portfolio")
    assert all(map(conforms, (adapter.get("inbox"), adapter.get("overview"), portfolio)))
    assert drafts_of(adapter.get("inbox")["data"]["items"]) == wanted == drafts_of(portfolio["data"]["inbox"])
    assert manager_reach.of_workspace(context_of(made)).summaries[0]["waiting"]["answer_draft"] == 1
    assert "nothing waits" not in made.factory("overview").out


@pytest.mark.req("FR-146", "FR-147")
def test_the_light_of_a_project_with_nothing_but_a_draft_that_waits_is_not_ok_and_its_command_is_the_next_one(made):  # noqa: F811
    assert made.factory("intent", READY, INTENT).code == 0
    items = [item for item in overview_view.inbox(made.project.repo, context_of(made).read()) if item["kind"] == "answer_draft"]
    light = overview_view.light(items, [])
    assert (light["status"], light["rule"]) == ("attention", "decision_waiting") and READY in light["text"]
    assert items[0]["command"] == f"factory intent {READY}" and "drafting agent asks" in made.factory("intent", READY).out


@pytest.mark.req("FR-148", "FR-147")
def test_the_kept_overview_follows_a_draft_branch(made):  # noqa: F811
    assert drafts_of(made.factory("overview", "--json").json["data"]["waiting"]) == {}
    assert answered(made, READY, "1. Every member.\n2. A return value.\n").code == 0
    assert drafts_of(made.factory("overview", "--json").json["data"]["waiting"]) == {READY: "approve_draft"}


@pytest.mark.req("FR-146", "FR-161")
def test_a_draft_branch_that_cannot_be_read_waits_as_unreadable_and_never_as_nothing(made):  # noqa: F811
    made.project.git("branch", "draft/TASK-0009", "main")
    (item,) = [item for item in made.factory("inbox", "--json").json["data"]["items"] if item["task"] == "TASK-0009"]
    assert item["kind"] == "renew_draft" and item["command"] is None and "cannot be read" in item["reason"]
    assert overview_view.light([item], [])["status"] == "unknown"


@pytest.mark.req("FR-166")
def test_the_public_export_names_no_draft_the_owner_has_not_approved(made):  # noqa: F811
    with_four_drafts(made)
    text = json.dumps(export.answers(made.project.repo, context_of(made).read(), []))
    assert not re.search("(answer|approve|renew)_draft", text) and QUESTIONS not in text and READY not in text and REJECTED not in text


@pytest.mark.req("FR-179", "IR-021")
def test_the_commands_after_a_moved_default_branch_lead_out_in_the_order_they_are_named(made, tmp_path):  # noqa: F811
    assert made.factory("intent", READY, INTENT).code == 0
    made.project.commit("main", {"docs/note.md": b"a note\n"})
    made.project.git("push", "--quiet", "origin", "main")
    file = tmp_path / "answers.md"
    file.write_text("1. Every member.\n2. A return value.\n", encoding="utf-8")
    refused = made.factory("intent", READY, "--answers", str(file), "--json").json
    assert refused["error"]["code"] == "base_moved"
    commands = re.findall("\ue000([^\ue000-\ue002]*)", refused["next"]["action"])     # the marks of a command in JSON
    assert [line.split()[-3:] for line in commands[:2]] == [["origin", "--delete", f"draft/{READY}"], ["branch", "-D", f"draft/{READY}"]]
    for line in commands[:2]:
        subprocess.run([*line.split()[:1], "-C", str(made.project.repo), *line.split()[1:]], check=True, capture_output=True)
    assert commands[2].startswith(f"factory intent {READY} ") and made.factory("intent", READY, INTENT).code == 0


# -------------------------------------------------------------------- an old refusal

def rows_with(made, operation, task, ended):  # noqa: F811
    running = Jobs()
    job = running.start(operation, subject_of(made.project.repo, task=task),
                        lambda: {"outcome": "refused", "data": {}, "next": None, "error": {"code": "outside_policy", "text": "no"}})
    job.thread.join()
    job.ended = ended
    return live_rows._Rows(made.project.repo, {}, {job.subject: job for job in running.refused()}, None, None)


@pytest.mark.req("FR-164", "IR-035")
def test_a_refusal_of_a_draft_stays_until_the_draft_moves_or_is_approved(made):  # noqa: F811
    assert made.factory("intent", READY, INTENT).code == 0
    later, earlier = "2099-01-01T00:00:00Z", "2000-01-01T00:00:00Z"
    assert rows_with(made, "answerQuestions", READY, later).refusal(task=READY, is_draft=True)["error"]["code"] == "outside_policy"
    assert rows_with(made, "answerQuestions", READY, earlier).refusal(task=READY, is_draft=True) is None        # the branch has a later commit
    assert rows_with(made, "approvePlanDraft", READY, later).refusal(task=READY) is None                        # it is no draft any more


@pytest.mark.req("FR-164", "IR-035")
def test_a_refused_start_stays_until_a_later_run_of_the_task_exists(made):  # noqa: F811
    rows, before, after = rows_with(made, "startRun", READY, "2026-12-30T12:00:00Z"), "RUN-20261230T115900Z-aaaaaa", "RUN-20261230T120100Z-bbbbbb"
    assert rows.refusal(task=READY) and rows.refusal(before, READY, latest=before) and rows.refusal(after, READY, latest=after) is None
