"""Tests of `factory intent` (RC-013, ADR-0016): FR-179, SR-051.

The project is a temporary one with a bare remote, the fake of GitHub of the command line tests and a fake
of the drafting platform whose agent is scripted (tests/helpers/fake_draft.py). Nothing here calls a
model or GitHub. The job itself is tested in test_draft_job.py.
"""

import re
import subprocess
from pathlib import Path

import pytest
import yaml

from factory import draft
from factory.cli import commands
from helpers.cli_project import CliProject
from helpers.fake_draft import FakeDraftPlatform, scripted_agent
from helpers.packages import remote_refs
from helpers.task_project import TASK, TEST_FILE

DRAFT_WORKFLOW = Path(__file__).resolve().parents[2] / "src" / "factory" / "project_files" / ".github" / "workflows" / "factory-draft.yml"
NEW = "TASK-0003"
BRANCH = f"draft/{NEW}"
FOLDER = f".factory/intents/{NEW}"
INTENT = "Report the axial force of every member as a list, so that a report can be printed."


@pytest.fixture
def made(tmp_path, monkeypatch, capsys):
    project = CliProject(tmp_path, monkeypatch, capsys)
    project.drafting = FakeDraftPlatform(project.clock, project.remote)
    monkeypatch.setattr(commands, "draft_platform", lambda session: project.drafting)
    return project


def git(folder, *args):
    return subprocess.run(["git", "-C", str(folder), *args], capture_output=True, text=True, check=True).stdout.strip()


def on_branch(made, path, branch=BRANCH):
    """The content of a file at the head of the branch on the remote, or None."""
    shown = subprocess.run(["git", "-C", str(made.remote), "show", f"refs/heads/{branch}:{path}"], capture_output=True)
    return shown.stdout if shown.returncode == 0 else None


def signer_of(made, commit):
    """The principal that signed the commit, by the list of signers of the project."""
    signers = made.tmp / "signers"
    signers.write_bytes(made.project.signers)
    verified = subprocess.run(["git", "-C", str(made.project.repo), "-c", "gpg.format=ssh", "-c", f"gpg.ssh.allowedSignersFile={signers}",
                               "verify-commit", commit], capture_output=True, text=True)
    found = re.search(r'Good "git" signature for (\S+) with', verified.stderr + verified.stdout)
    return found.group(1) if found else None


def to_draft(made, answers="Every member; a return value."):
    """An intent, its questions, the answers and the draft, through `factory`. Returns the last answer."""
    assert made.factory("intent", NEW, INTENT).code == 0
    file = made.tmp / "answers.md"
    file.write_text(answers + "\n", encoding="utf-8")
    answered = made.factory("intent", NEW, "--answers", str(file))
    assert answered.code == 0, answered
    return answered


# ------------------------------------------------------------------ FR-179

@pytest.mark.req("FR-179", "SR-051")
def test_intent_writes_the_intent_and_the_questions_on_the_draft_branch_in_signed_commits_of_the_recording_key(made):
    base = made.remote_main()
    answer = made.factory("intent", NEW, INTENT)
    assert answer.code == 0, answer
    assert f"intent for {NEW} written on {BRANCH}" in answer.out and "it adds REQ-0002" in answer.out
    assert "1. Which members are reported?" in answer.out and "Assumption if not answered" in answer.out
    assert answer.next == f"write your answers to a file, then run: factory intent {NEW} --answers FILE"
    intent = on_branch(made, f"{FOLDER}/intent.md").decode("utf-8")
    assert intent.startswith(f"# Intent for {NEW}\n\ncreated: ") and f"\nbase: {base}\nrequirement: REQ-0002\nmodel: claude-sonnet-5-5\n" in intent
    assert intent.endswith(f"## Intent\n\n{INTENT}\n")                                 # the text as typed
    assert on_branch(made, f"{FOLDER}/questions.md").startswith(b"1. Which members")
    head = remote_refs(made.remote)[f"refs/heads/{BRANCH}"]
    commits = git(made.project.repo, "rev-list", f"{base}..{head}").split()
    assert len(commits) == 2 and all(signer_of(made, c) == "factory@role-factory" for c in commits)
    assert git(made.project.repo, "diff", "--name-only", base, head).split() == [f"{FOLDER}/intent.md", f"{FOLDER}/questions.md"]
    # the job was dispatched once, for the questions, on the draft commit the core wrote
    assert made.drafting.dispatches == [{"task": NEW, "draft_commit": commits[-1], "phase": "questions", "requirement": "REQ-0002",
                                         "model": "claude-sonnet-5-5", "turns": "40", "agent_minutes": "20", "job_minutes": "30"}]
    assert list(made.drafting.dispatches[0]) == list(yaml.safe_load(DRAFT_WORKFLOW.read_text(encoding="utf-8"))[True]["workflow_dispatch"]["inputs"])
    assert draft.WORKFLOW == DRAFT_WORKFLOW.name and draft.RUN_TITLE.format("x") == "draft x"
    assert made.remote_main() == base and [r.kind for r in made.records()] == []     # nothing on main, no record
    data = made.factory("intent", NEW, "--json").json["data"]                          # the state, without a job
    assert data["waits_for"] == "answers" and data["phase_run"] is None and data["intent_files"] == ["intent.md", "questions.md"]
    assert len(made.drafting.dispatches) == 1


@pytest.mark.req("FR-179")
def test_answers_start_the_draft_which_waits_for_one_approval_and_the_task_cannot_run(made):
    answered = to_draft(made)
    assert f"the draft of {NEW} on {BRANCH}" in answered.out and answered.next == f"factory approve task {NEW} --from {BRANCH}"
    assert [d["phase"] for d in made.drafting.dispatches] == ["questions", "draft"]
    assert on_branch(made, f"{FOLDER}/answers.md") == b"Every member; a return value.\n"
    task = yaml.safe_load(on_branch(made, f"tasks/{NEW}.yaml"))
    assert task["id"] == NEW and task["requirement"] == "REQ-0002" and task["acceptance_tests"] == ["tests/acceptance/test_report.py"]
    assert yaml.safe_load(on_branch(made, "requirements/REQ-0002.yaml"))["id"] == "REQ-0002"
    assert b"draft 1" in on_branch(made, "tests/acceptance/test_report.py")
    data = made.factory("intent", NEW, "--json").json["data"]
    assert data["waits_for"] == "approval" and sorted(data["draft_files"]) == ["requirements/REQ-0002.yaml", f"tasks/{NEW}.yaml",
                                                                               "tests/acceptance/test_report.py"]
    assert on_branch(made, f"tasks/{NEW}.yaml", "main") is None and made.records() == []
    refused = made.factory("run", NEW)
    assert refused.code != 0 and made.records("workorder") == [], refused                 # nothing is in force


@pytest.mark.req("FR-179")
def test_a_rejected_draft_is_drafted_again_with_the_reason_and_the_fourth_draft_is_refused(made):
    to_draft(made)
    for number in (1, 2, 3):
        rejected = made.factory("intent", NEW, "--reject", "--reason", f"Reason {number}: too wide.")
        if number < 3:
            assert rejected.code == 0 and f"draft {number} of {NEW} rejected" in rejected.out, rejected
            assert rejected.next == f"factory approve task {NEW} --from {BRANCH}"
            assert f"draft {number + 1}".encode() in on_branch(made, "tests/acceptance/test_report.py")
    assert rejected.code == 1, rejected
    assert f"3 drafts of {NEW} were rejected" in rejected.out and BRANCH in rejected.out
    assert on_branch(made, f"tasks/{NEW}.yaml") is None                                   # the third draft was taken off
    notes = on_branch(made, f"{FOLDER}/rejected.md").decode("utf-8")
    assert notes.count("## Rejected ") == 3 and "Reason 3: too wide." in notes
    assert [d["phase"] for d in made.drafting.dispatches] == ["questions", "draft", "draft", "draft"]
    again = made.factory("intent", NEW, "--json")
    assert again.code == 1 and again.json["error"]["code"] == "drafts_exhausted" and len(made.drafting.dispatches) == 4
    assert made.factory("intent", NEW, INTENT).code == 1                                   # the branch exists: no new intent


@pytest.mark.req("FR-179")
def test_intent_is_refused_for_a_task_that_exists_and_answers_are_refused_before_the_questions(made):
    exists = made.factory("intent", TASK, INTENT)
    assert exists.code == 1 and "exists on the default branch" in exists.out
    file = made.tmp / "answers.md"
    file.write_text("x\n", encoding="utf-8")
    early = made.factory("intent", NEW, "--answers", str(file))
    assert early.code == 1 and "no draft" in early.out and made.drafting.dispatches == []
    nothing = made.factory("intent", NEW)
    assert nothing.code == 2 and "type the intent" in nothing.text
    assert remote_refs(made.remote).get(f"refs/heads/{BRANCH}") is None


@pytest.mark.req("FR-179")
def test_a_job_that_ends_without_a_package_is_reported_and_the_same_command_tries_again(made):
    made.drafting.fail_with = "the agent changed nothing inside the allowed paths"
    failed = made.factory("intent", NEW, INTENT)
    assert failed.code == 1 and "ended with 'failure' and no package: the agent changed nothing" in failed.out, failed
    assert failed.next == f"factory intent {NEW}"
    assert on_branch(made, f"{FOLDER}/questions.md") is None
    again = made.factory("intent", NEW)
    assert again.code == 0 and on_branch(made, f"{FOLDER}/questions.md") is not None
    assert [d["draft_commit"] for d in made.drafting.dispatches][0] == made.drafting.dispatches[1]["draft_commit"]


@pytest.mark.req("SR-051")
def test_the_core_refuses_a_patch_of_the_job_that_leaves_the_paths_of_the_phase(made):
    """The job cuts the patch to the paths of the phase; the core checks them again and commits nothing otherwise."""
    from helpers import fake_draft
    job = fake_draft.job_script()
    made.monkeypatch.setattr(job, "allowed_paths", lambda inputs: [".factory/intents", "requirements", "tasks", "tests"])
    made.monkeypatch.setattr(fake_draft, "job_script", lambda: job)                   # a job whose cut is too wide

    def rogue(folder, inputs):
        scripted_agent(folder, inputs)
        (folder / ".factory" / "intents" / inputs["task"] / "intent.md").write_text("# changed by the agent" + chr(10), encoding="utf-8")

    made.drafting.agent = rogue
    refused = made.factory("intent", NEW, INTENT)
    assert refused.code == 1 and "outside the allowed paths of the phase questions" in refused.out, refused
    assert refused.next == f"factory intent {NEW}"
    assert on_branch(made, f"{FOLDER}/questions.md") is None and on_branch(made, f"{FOLDER}/intent.md").startswith(b"# Intent for")
