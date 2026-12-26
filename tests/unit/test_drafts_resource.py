"""Tests of the resources `drafts` and `draft` (C.1e; RC-013, ADR-0016): the drafts of a project as the command center reads
them from their branches, in each of the four states, with the questions, the answers and the files of a draft, and
nothing written while they are read.

The project is a temporary one with the fake of the drafting platform of tests/unit/test_intent.py; nothing calls a
model or GitHub, every key is a throwaway key of the project.
"""

import json
import os
import subprocess

import pytest
from jsonschema import Draft202012Validator

from factory import draft as draft_module
from factory.application import drafts
from factory.center.adapters import LiveAdapter
from test_command_center_contract import SCHEMAS
from test_command_center_server import served  # noqa: F401 - the mock server
from test_intent import INTENT, made  # noqa: F401 - the project with the fake drafting platform
from test_read_only_boundary import forbid_writing, state_of

READY, QUESTIONS, REJECTED, APPROVED = "TASK-0003", "TASK-0004", "TASK-0005", "TASK-0006"
ASKED = ("# Questions\n\n1. Which members are reported?\n   Assumption if not answered: every member.\n"
         "2. Is the report a file or a return value?\n   Assumption if not answered: a return value.\n")


def errors(resource, data):
    return [error.message for error in Draft202012Validator(SCHEMAS[resource]).iter_errors(data)]


def answered(made, task, answers):  # noqa: F811
    assert made.factory("intent", task, INTENT).code == 0
    file = made.tmp / f"answers-{task}.md"
    file.write_text(answers, encoding="utf-8")
    return made.factory("intent", task, "--answers", str(file))


def with_four_drafts(made):  # noqa: F811
    """A draft in each state: ready with numbered answers, questions not answered, rejected (its next draft failed), and
    approved, whose branch is still there as when its deletion after the merge failed."""
    assert answered(made, READY, "1. Every member.\n2. A return value.\n").code == 0
    assert made.factory("intent", QUESTIONS, INTENT).code == 0
    assert answered(made, REJECTED, "Every member; a return value.\n").code == 0
    made.drafting.fail_with = "the agent stopped"
    assert made.factory("intent", REJECTED, "--reject", "--reason", "Too wide.").code != 0
    assert answered(made, APPROVED, "Every member; a return value.\n").code == 0
    head = draft_module.read_draft(made.project.repo, APPROVED).head
    assert made.factory("approve", "task", APPROVED, "--from", f"draft/{APPROVED}").code == 0
    subprocess.run(["git", "-C", str(made.project.repo), "update-ref", f"refs/heads/draft/{APPROVED}", head], check=True)


@pytest.mark.req("FR-190", "FR-179", "IR-025")
def test_the_drafts_of_a_project_are_read_from_their_branches_in_each_state_and_nothing_is_written(made, monkeypatch):  # noqa: F811
    with_four_drafts(made)
    before = state_of(made.project)
    reached = forbid_writing(monkeypatch)
    adapter = LiveAdapter(made.project.repo)
    listed = adapter.get("drafts", project="trusscalc")
    assert listed["outcome"] == "done" and errors("drafts", listed["data"]) == [], listed
    assert {row["task"]: row["state"] for row in listed["data"]["drafts"]} == {
        READY: "ready", QUESTIONS: "questions", REJECTED: "rejected", APPROVED: "approved"}
    shown = {task: adapter.get("draft", project="trusscalc", task=task) for task in (READY, QUESTIONS, REJECTED, APPROVED)}
    assert all(answer["outcome"] == "done" and errors("draft", answer["data"]) == [] for answer in shown.values()), shown
    ready, asked, rejected = (shown[task]["data"] for task in (READY, QUESTIONS, REJECTED))
    assert ready["intent"] == INTENT and ready["answers"] == "1. Every member.\n2. A return value.\n"
    assert [(q["number"], q["answer"]) for q in ready["questions"]] == [(1, "Every member."), (2, "A return value.")]
    assert ready["questions"][0] == {"number": 1, "text": "Which members are reported?", "assumption": "every member.", "answer": "Every member."}
    assert [file["path"] for file in ready["content"]["tests"]] == ["tests/acceptance/test_report.py"] and ready["content"]["plan"] is None
    assert "draft 1" in ready["content"]["tests"][0]["text"] and ready["content"]["tasks"][0]["path"] == f"tasks/{READY}.yaml"
    assert ready["content"]["requirements"][0]["text"].startswith("schema: factory/requirement/1\n")
    assert len(asked["questions"]) == 2 and asked["answers"] is None and asked["content"] is None          # open questions
    assert all(question["answer"] is None for question in asked["questions"])
    assert rejected["rejections"] == 1 and rejected["content"] is None and rejected["answers"] == "Every member; a return value.\n"
    assert all(question["answer"] is None for question in rejected["questions"])                          # the answers are not numbered
    assert shown[APPROVED]["data"]["content"]["tasks"][0]["path"] == f"tasks/{APPROVED}.yaml"
    for task in ("TASK-0001", "TASK-0099"):                    # a task of the project without a draft, and one it does not have
        missing = adapter.get("draft", project="trusscalc", task=task)
        assert missing["outcome"] == "usage" and missing["error"]["code"] == "not_found", missing
    assert adapter.get("draft", project="beamcheck", task=READY)["error"]["code"] == "project_unknown"
    assert reached == [] and state_of(made.project) == before


@pytest.mark.req("FR-190", "FR-179")
def test_a_project_without_drafts_lists_none(made):  # noqa: F811
    listed = LiveAdapter(made.project.repo).get("drafts")
    assert listed["outcome"] == "done" and listed["data"]["drafts"] == [] and listed["data"]["unreadable"] == []


@pytest.mark.req("FR-179")
def test_the_questions_carry_their_assumption_and_the_answer_of_the_same_number():
    assert drafts.questions_of(ASKED, "1. Every member.\n\n2. A file,\n   printed on A4.\n") == [
        {"number": 1, "text": "Which members are reported?", "assumption": "every member.", "answer": "Every member."},
        {"number": 2, "text": "Is the report a file or a return value?", "assumption": "a return value.", "answer": "A file,\nprinted on A4."}]
    assert [q["answer"] for q in drafts.questions_of(ASKED, "Every member, as a file.")] == [None, None]   # the whole text is `answers`
    assert drafts.questions_of(ASKED, None)[1]["answer"] is None
    assert drafts.questions_of("Which members?", "All.") == [{"number": 1, "text": "Which members?", "assumption": None, "answer": "All."}]
    assert drafts.questions_of("", None) == []
    assert drafts.intent_text("# Intent for TASK-0003\n\ncreated: 2026-12-24T08:00:00Z\n\n## Intent\n\nReport the forces.\n") == "Report the forces."


@pytest.mark.req("FR-179")
@pytest.mark.parametrize("on_default, has_draft, rejections, files, expected", [
    (True, False, 0, (), ("approved", None)), (False, True, 1, (), ("ready", "owner")), (False, False, 1, (), ("rejected", "drafter")),
    (False, False, 3, (), ("rejected", "owner")), (False, False, 0, (), ("drafting", "drafter")),
    (False, False, 0, ("questions.md",), ("questions", "owner")), (False, False, 0, ("questions.md", "answers.md"), ("drafting", "drafter"))])
def test_the_state_of_a_draft_says_whom_it_waits_for(on_default, has_draft, rejections, files, expected):
    """W1 of issue #148: `questions` only while there are questions the owner has not answered."""
    held = tuple(f".factory/intents/TASK-0003/{name}" for name in files)
    found = draft_module.Draft("TASK-0003", "a" * 40, "b" * 40, "REQ-0002", "model", held, rejections, has_draft)
    assert drafts.state_of(found, on_default) == expected


@pytest.mark.req("FR-164", "FR-190")
def test_issue_148_a_draft_before_its_questions_and_after_its_answers_is_with_the_drafter(made):  # noqa: F811
    """W1: a job that ended with nothing leaves the drafter due, before any question exists and after the answers."""
    made.drafting.fail_with = "the agent stopped"
    assert made.factory("intent", QUESTIONS, INTENT).code != 0
    adapter = LiveAdapter(made.project.repo)
    shown = adapter.get("draft", task=QUESTIONS)["data"]
    assert (shown["state"], shown["waits_for"], shown["phase_due"], shown["questions"]) == ("drafting", "drafter", "questions", [])
    made.drafting.fail_with = None
    assert made.factory("intent", QUESTIONS).code == 0
    shown = adapter.get("draft", task=QUESTIONS)["data"]
    assert (shown["state"], shown["waits_for"], shown["phase_due"], len(shown["questions"])) == ("questions", "owner", None, 2)
    file = made.tmp / "answers.md"
    file.write_text("Every member; a return value.\n", encoding="utf-8")
    made.drafting.fail_with = "the agent stopped"
    assert made.factory("intent", QUESTIONS, "--answers", str(file)).code != 0
    shown = adapter.get("draft", task=QUESTIONS)["data"]
    assert (shown["state"], shown["waits_for"], shown["phase_due"]) == ("drafting", "drafter", "draft")
    assert adapter.get("drafts")["data"]["drafts"][0]["state"] == "drafting"


@pytest.mark.req("FR-164", "FR-190")
@pytest.mark.parametrize("subject, number", [("Merge pull request #7 from example/draft-TASK-0006", 7), ("Merge the draft by hand", None)])
def test_issue_148_an_approved_draft_is_read_from_the_default_branch_after_its_branch_is_deleted(made, subject, number):  # noqa: F811
    """W2: with the number of its pull request where the merge commit says it, and without one where it does not."""
    assert answered(made, APPROVED, "Every member; a return value.\n").code == 0
    before = LiveAdapter(made.project.repo).get("draft", task=APPROVED)["data"]
    assert made.factory("approve", "task", APPROVED, "--from", f"draft/{APPROVED}").code == 0
    git = ["git", "-C", str(made.project.repo)]
    subprocess.run([*git, "commit", "--quiet", "--amend", "--allow-empty", "-m", subject], check=True,
                   env={**os.environ, "GIT_AUTHOR_NAME": "a", "GIT_AUTHOR_EMAIL": "a@b", "GIT_COMMITTER_NAME": "a", "GIT_COMMITTER_EMAIL": "a@b"})
    merge = subprocess.run([*git, "rev-parse", "main"], check=True, capture_output=True, text=True).stdout.strip()
    assert draft_module.read_draft(made.project.repo, APPROVED) is None
    adapter = LiveAdapter(made.project.repo)
    (listed,) = adapter.get("drafts")["data"]["drafts"]
    assert (listed["task"], listed["state"], listed["waits_for"]) == (APPROVED, "approved", None)
    assert listed["merged"] == {"commit": merge, "pull_request": number, "plan": None} and listed["created"] == before["created"]
    shown = adapter.get("draft", task=APPROVED)
    assert shown["outcome"] == "done" and errors("draft", shown["data"]) == [], shown
    assert shown["data"] == {**before, "state": "approved", "waits_for": None, "merged": listed["merged"]}   # the same head and content


@pytest.mark.req("FR-190")
def test_the_mock_answers_each_draft_by_its_task_and_an_unknown_task_with_404(served):  # noqa: F811
    status, _, body = served("GET", "/v0/projects/trusscalc/drafts")
    listed = json.loads(body)["data"]["drafts"]
    assert status == 200 and {row["state"] for row in listed} == {"drafting", "questions", "ready", "rejected", "approved"}
    for row in listed:
        status, _, body = served("GET", f"/v0/projects/trusscalc/drafts/{row['task']}")
        shown = json.loads(body)["data"]
        assert status == 200 and errors("draft", shown) == [] and (shown["task"], shown["state"]) == (row["task"], row["state"]), row
    status, _, body = served("GET", "/v0/projects/trusscalc/drafts/TASK-0009")
    assert status == 404 and json.loads(body)["error"]["code"] == "not_found"
