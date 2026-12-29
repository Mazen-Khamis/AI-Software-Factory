"""Tests of `factory intent` and `factory approve task --from` (RC-013, ADR-0016): FR-179, FR-180, SR-051.

The project is a temporary one with a bare remote, the fake of GitHub of the command line tests and a fake
of the drafting platform whose agent is scripted (tests/helpers/fake_draft.py). Nothing here calls a
model or GitHub. The job itself is tested in test_draft_job.py.
"""

import re
import subprocess
from pathlib import Path

import pytest
import yaml

from factory.application import seams
from factory import draft, shell
from factory.adapters import drafting_model
from factory.records_branch import RecordsBranch, WriteRefused
from factory.cli import commands
from helpers.cli_project import CliProject
from helpers.fake_draft import FakeDraftPlatform, scripted_agent
from helpers.packages import remote_refs
from helpers.task_project import TASK, TEST_FILE

DRAFT_WORKFLOW = Path(__file__).resolve().parents[2] / "src" / "factory" / "project_files" / ".github" / "workflows" / "factory-draft.yml"
NEW = "TASK-0003"
MODEL = drafting_model("test")                   # the frame of the test project names the adapter `test`
BRANCH = f"draft/{NEW}"
FOLDER = f".factory/intents/{NEW}"
INTENT = "Report the axial force of every member as a list, so that a report can be printed."


@pytest.fixture
def made(tmp_path, monkeypatch, capsys):
    project = CliProject(tmp_path, monkeypatch, capsys)
    project.drafting = FakeDraftPlatform(project.clock, project.remote)
    monkeypatch.setattr(seams, "draft_platform", lambda session: project.drafting)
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
    assert answer.next == f"write your answers to a file, then run:\n  {shell.name()}: factory intent {NEW} --answers FILE"
    intent = on_branch(made, f"{FOLDER}/intent.md").decode("utf-8")
    assert intent.startswith(f"# Intent for {NEW}\n\ncreated: ") and f"\nbase: {base}\nrequirement: REQ-0002\nmodel: {MODEL}\n" in intent
    assert intent.endswith(f"## Intent\n\n{INTENT}\n")                                 # the text as typed
    assert on_branch(made, f"{FOLDER}/questions.md").startswith(b"1. Which members")
    head = remote_refs(made.remote)[f"refs/heads/{BRANCH}"]
    commits = git(made.project.repo, "rev-list", f"{base}..{head}").split()
    assert len(commits) == 2 and all(signer_of(made, c) == "factory@role-factory" for c in commits)
    assert git(made.project.repo, "diff", "--name-only", base, head).split() == [f"{FOLDER}/intent.md", f"{FOLDER}/questions.md"]
    # the job was dispatched once, for the questions, on the draft commit the core wrote
    plan = draft.read_draft(made.project.repo, NEW).plan                               # reserved for a plan, if the agent drafts one
    assert re.fullmatch(r"PLN-\d{8}T\d{6}Z-[0-9a-f]{6}", plan)
    assert made.drafting.dispatches == [{"task": NEW, "draft_commit": commits[-1], "phase": "questions", "requirement": "REQ-0002",
                                         "model": MODEL, "plan": plan, "turns": "40", "agent_minutes": "20", "job_minutes": "30"}]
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
def test_a_redraft_is_compared_with_the_rejected_draft_file_by_file_and_the_notes_of_the_agent_are_shown(made):
    """Finding of 12 Dec 2026: a rejection that asked for one change got a rewritten draft. Every change is now visible."""
    def renaming(folder, inputs):
        scripted_agent(folder, inputs)
        if inputs["phase"] != "draft":
            return
        intents = folder / ".factory" / "intents" / inputs["task"]
        notes = intents / "rejected.md"
        attempt = notes.read_text(encoding="utf-8").count("## Rejected ") + 1 if notes.is_file() else 1
        data = f"members{attempt}.json"
        (folder / "tests" / "acceptance" / data).write_text('{"members": 3}\n', encoding="utf-8")
        task = folder / "tasks" / f"{inputs['task']}.yaml"
        task.write_text(task.read_text(encoding="utf-8").replace("test_support: []", f"test_support: [tests/acceptance/{data}]"), encoding="utf-8")
        if attempt > 1:
            (intents / "notes.md").write_text(f"## Draft {attempt}\n- tests/acceptance/{data}: renamed the data file, not asked for\n", encoding="utf-8")

    made.drafting.agent = renaming
    first = to_draft(made)
    assert "compared with" not in first.out
    rejected = made.factory("intent", NEW, "--reject", "--reason", "Report the force in kN. Change nothing else.")
    assert rejected.code == 0, rejected
    assert "compared with the rejected draft 1, this draft:" in rejected.out
    for line in ("changes tests/acceptance/test_report.py (+1 -1)", "removes tests/acceptance/members1.json",
                 "adds tests/acceptance/members2.json (+1)", f"changes tasks/{NEW}.yaml (+1 -1)"):
        assert f"\n  {line}\n" in rejected.out, line
    assert f"the notes of the drafting agent ({FOLDER}/notes.md):\n## Draft 2\n- tests/acceptance/members2.json: renamed" in rejected.out
    assert on_branch(made, f"{FOLDER}/notes.md").startswith(b"## Draft 2")
    data = made.factory("intent", NEW, "--json").json["data"]
    assert len(data["redraft_changes"]) == 5 and "removes tests/acceptance/members1.json" in data["redraft_changes"]
    assert data["waits_for"] == "approval" and "notes.md" in data["intent_files"] and "notes.md" not in str(data["draft_files"])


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


@pytest.mark.req("FR-179")
def test_continuing_a_draft_takes_the_result_that_waits_and_pays_for_no_second_job(made, monkeypatch):
    """Issue #139, W11: before, `factory intent TASK` always started a new job, also if the last one had ended well."""
    with monkeypatch.context() as patch:
        patch.setattr(draft, "apply_patch", lambda *arguments: (_ for _ in ()).throw(KeyboardInterrupt()))   # the terminal was closed
        made.factory("intent", NEW, INTENT)
    assert on_branch(made, f"{FOLDER}/questions.md") is None
    assert made.factory("intent", NEW).code == 0
    assert on_branch(made, f"{FOLDER}/questions.md") is not None and len(made.drafting.dispatches) == 1


@pytest.mark.req("FR-179")
def test_collect_starts_no_job_and_says_so(made, monkeypatch):
    """Issue #139, W11."""
    made.drafting.refuse_dispatch = True
    made.factory("intent", NEW, INTENT)
    refused = made.factory("intent", NEW, "--collect", "--json")
    assert refused.code == 1 and refused.json["error"]["code"] == "no_draft_job" and made.drafting.dispatches == []
    assert made.factory("intent", NEW, INTENT, "--collect").code == 2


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


@pytest.mark.req("FR-179")
def test_a_draft_whose_yaml_does_not_parse_is_not_committed_and_the_reason_names_the_file(made):
    """The core checks the files of the draft before it commits them, whatever the job did (finding of 12 Dec 2026)."""
    def unparsable(folder, inputs):
        scripted_agent(folder, inputs)
        if inputs["phase"] == "draft":
            (folder / "requirements" / f"{inputs['requirement']}.yaml").write_text(
                f"schema: factory/requirement/1\nid: {inputs['requirement']}\nstatement: The report.\n"
                "acceptance_criteria:\n  - Assumption: the report lists: every member\n", encoding="utf-8")

    made.drafting.agent = unparsable
    assert made.factory("intent", NEW, INTENT).code == 0
    file = made.tmp / "answers.md"
    file.write_text("Every member.\n", encoding="utf-8")
    refused = made.factory("intent", NEW, "--answers", str(file))
    assert refused.code == 1 and "is not committed: requirements/REQ-0002.yaml is not valid YAML: mapping values" in refused.out, refused
    assert refused.next == f"factory intent {NEW}"
    assert on_branch(made, "requirements/REQ-0002.yaml") is None and on_branch(made, f"tasks/{NEW}.yaml") is None
    assert on_branch(made, f"{FOLDER}/answers.md") == b"Every member.\n"                  # the answers stay
    made.drafting.agent = scripted_agent
    again = made.factory("intent", NEW)
    assert again.code == 0 and again.next == f"factory approve task {NEW} --from {BRANCH}", again


# ------------------------------------------------------------------ FR-180

@pytest.mark.req("FR-180", "FR-030")
def test_approve_from_merges_the_draft_as_an_owner_change_and_signs_the_states_in_one_approval(made):
    to_draft(made)
    base = made.remote_main()
    approved = made.factory("approve", "task", NEW, "--from", BRANCH)
    assert approved.code == 0, approved
    merged = made.remote_main()
    assert merged != base and git(made.project.repo, "rev-parse", "main") == merged                # main brought to the merge
    assert approved.out.index("signs: the draft") < approved.out.index("changes: requirements/REQ-0002.yaml") < approved.out.index("approves, after the merge: tests")
    assert f"merged: main is at {merged[:7]} with the draft of {NEW}" in approved.out and approved.next == f"factory run {NEW}"
    assert on_branch(made, f"tasks/{NEW}.yaml", "main") is not None and on_branch(made, f"{FOLDER}/intent.md", "main").startswith(b"# Intent")
    assert git(made.project.repo, "diff", "--stat", base, merged) and git(made.project.repo, "rev-parse", f"{merged}^{{tree}}") \
        == git(made.project.repo, "rev-parse", f"owner/draft-{NEW}^{{tree}}")
    assert signer_of(made, f"owner/draft-{NEW}") == "owner@role-human"                               # the owner's commit
    records = made.records()
    assert [r.kind for r in records] == ["approval"]                                                 # exactly one new record
    covers = {c["kind"]: c for c in records[0].data["covers"]}
    assert covers["task"]["ref"] == NEW and covers["requirement"]["ref"] == "REQ-0002"
    assert remote_refs(made.remote).get(f"refs/heads/{BRANCH}") is None                              # the draft branch is deleted
    pulls = [p for p in made.github.pulls if p["head"]["ref"] == f"owner/draft-{NEW}"]
    assert len(pulls) == 1 and pulls[0]["state"] == "closed" and ("merged", pulls[0]["number"], pulls[0]["head"]["sha"]) in made.github.events
    started = made.factory("run", NEW)                                                               # the task is in force: a start is possible
    assert started.code in (0, 1) and made.records("workorder")[0].data["task"] == NEW, started


@pytest.mark.req("FR-180")
def test_approve_from_refuses_a_draft_whose_base_moved_with_nothing_merged_or_signed(made):
    to_draft(made)
    made.project.commit("main", {"README.md": b"moved\n"}, key=made.project.human)
    made.project.git("push", "--quiet", "origin", "refs/heads/main:refs/heads/main")
    before = remote_refs(made.remote)
    refused = made.factory("approve", "task", NEW, "--from", BRANCH)
    assert refused.code == 1 and "the default branch is at" in refused.out and "nothing merged, nothing signed" in refused.out, refused
    assert remote_refs(made.remote) == before and made.records() == [] and made.github.pulls == []
    assert made.factory("intent", NEW).next == f"factory approve task {NEW} --from {BRANCH}"   # the draft itself is unchanged


@pytest.mark.req("FR-180", "SR-020")
def test_approve_from_refuses_a_draft_that_changes_the_tests_of_another_task_or_a_task_that_does_not_fit_its_form(made):
    def touching(folder, inputs):
        scripted_agent(folder, inputs)
        if inputs["phase"] == "draft":
            (folder / TEST_FILE).write_bytes(b"def test_forces():\n    assert True\n")

    made.drafting.agent = touching
    to_draft(made)
    before = remote_refs(made.remote)
    refused = made.factory("approve", "task", NEW, "--from", BRANCH)
    assert refused.code == 1 and f"{TEST_FILE} belongs to the acceptance tests of another task" in refused.out, refused
    assert remote_refs(made.remote) == before and made.records() == [] and made.github.pulls == []

    def unfit(folder, inputs):
        scripted_agent(folder, inputs)
        if inputs["phase"] == "draft":
            path = folder / "tasks" / f"{inputs['task']}.yaml"
            path.write_text(path.read_text(encoding="utf-8").replace("limits: {time_minutes: 20, turns: 30, runs: 3}\n", ""), encoding="utf-8")

    made.drafting.agent = unfit
    rejected = made.factory("intent", NEW, "--reject", "--reason", "It touches the tests of TASK-0001.")
    assert rejected.code == 1 and f"tasks/{NEW}.yaml" in rejected.out and "limits" in rejected.out, rejected   # not committed
    assert on_branch(made, f"tasks/{NEW}.yaml") is None
    # A task that does not fit its form on a draft branch the core did not write is refused at the approval as well.
    unfit_task = (f"schema: factory/task/1\nid: {NEW}\nrequirement: REQ-0002\nacceptance_tests: [tests/acceptance/test_report.py]\n"
                  "test_support: []\nallowed_paths: [src/trusscalc/]\ninstruction: Implement the report.\nmodel: claude-x\n")
    made.project.commit(BRANCH, {f"tasks/{NEW}.yaml": unfit_task.encode("utf-8"), "requirements/REQ-0002.yaml":
                                 b"schema: factory/requirement/1\nid: REQ-0002\nstatement: The report.\nacceptance_criteria: [x]\n",
                                 "tests/acceptance/test_report.py": b"def test_report():\n    assert False\n"}, key=made.project.factory)
    made.project.git("push", "--quiet", "origin", f"refs/heads/{BRANCH}:refs/heads/{BRANCH}")
    refused = made.factory("approve", "task", NEW, "--from", BRANCH)
    assert refused.code == 1 and f"tasks/{NEW}.yaml" in refused.out and "limits" in refused.out, refused
    assert made.records() == [] and made.github.pulls == []
    assert made.factory("approve", "task", NEW, "--from", "draft/TASK-0004").code == 2
    assert made.factory("approve", "task", TASK).code == 0                                           # without --from as before


@pytest.mark.req("FR-180")
def test_when_the_second_signature_fails_the_message_says_the_draft_is_merged_and_names_the_plain_approval(made):
    """Finding of 12 Dec 2026: the passphrase is asked twice; the second failed, and nothing said the draft was merged."""
    to_draft(made)
    base = made.remote_main()
    write_record = RecordsBranch.write_record

    def failing_once(self, record, path, signing_key):
        made.monkeypatch.setattr(RecordsBranch, "write_record", write_record)
        raise WriteRefused("the commit could not be signed: Load key: incorrect passphrase supplied")

    made.monkeypatch.setattr(RecordsBranch, "write_record", failing_once)
    failed = made.factory("approve", "task", NEW, "--from", BRANCH)
    merged = made.remote_main()
    assert failed.code == 1 and merged != base, failed
    assert f"merged: main is at {merged[:7]} with the draft of {NEW}, but the approval of its states was not signed: " \
           "the commit could not be signed" in failed.out, failed
    assert failed.next == f"factory approve task {NEW}" and made.records() == []
    assert remote_refs(made.remote).get(f"refs/heads/{BRANCH}") is None                              # gone with the merge
    signed = made.factory("approve", "task", NEW)
    assert signed.code == 0 and [r.kind for r in made.records()] == ["approval"] and signed.next == f"factory run {NEW}", signed
    assert {c["kind"] for c in made.records()[0].data["covers"]} == {"frame", "requirement", "task", "tests"}


@pytest.mark.req("FR-180")
def test_approve_from_with_a_check_that_has_not_passed_leaves_the_pull_request_and_signs_nothing(made):
    to_draft(made)
    made.github.add_check = lambda *args, **kw: None                                                 # no check ever runs
    made.monkeypatch.setattr(seams, "sleep", lambda seconds: made.clock.advance(10) or setattr(made, "pauses", made.pauses + 1))
    refused = made.factory("approve", "task", NEW, "--from", BRANCH, "--poll", "1")
    assert refused.code == 1 and "nothing signed" in refused.out and "has not run" in refused.out, refused
    assert refused.next == f"factory merge owner owner/draft-{NEW}"
    assert made.records() == [] and len(made.github.pulls) == 1 and made.github.pulls[0]["state"] == "open"
    assert made.pauses > 0


# ---------------------------------------------------------------- plans (RC-015, ADR-0019, proposed)

SECOND, SECOND_TEST = "TASK-0004", "tests/acceptance/test_table.py"


def plan_file(plan_id, task, tasks):
    entries = "".join(f"  - {{id: {t}, purpose: Step {n}.{after}}}\n" for n, (t, after) in enumerate(tasks, 1))
    return (f"schema: factory/plan/1\nid: {plan_id}\nintent: {task}\ngoal: Forces as a list, then printed as a table.\n"
            f"tasks:\n{entries}attempts: {{max: 2}}\nbudget: {{minutes: 1, cost_usd: null, basis: filled in by the core}}\n")


def planning_agent(folder, inputs, tasks=None):
    """A drafting agent that answers the intent with a plan of two tasks: the second has its own requirement and test."""
    scripted_agent(folder, inputs)
    if inputs["phase"] != "draft":
        return
    (folder / "requirements" / "REQ-0003.yaml").write_text(
        "schema: factory/requirement/1\nid: REQ-0003\nstatement: The report is printed as a table.\nacceptance_criteria: [two columns]\n",
        encoding="utf-8", newline="\n")
    (folder / "tasks" / f"{SECOND}.yaml").write_text(
        f"schema: factory/task/1\nid: {SECOND}\nrequirement: REQ-0003\nacceptance_tests: [{SECOND_TEST}]\ntest_support: []\n"
        f"allowed_paths: [src/trusscalc/report/]\ninstruction: Print the report as a table.\nlimits: {{time_minutes: 10, turns: 30, runs: 3}}\n"
        f"model: {inputs['model']}\n", encoding="utf-8", newline="\n")
    (folder / SECOND_TEST).write_text('import pytest\n\n\n@pytest.mark.req("REQ-0003")\ndef test_table():\n    assert False\n',
                                      encoding="utf-8", newline="\n")
    (folder / "plans").mkdir(exist_ok=True)
    (folder / "plans" / f"{inputs['plan']}.yaml").write_text(
        plan_file(inputs["plan"], inputs["task"], tasks or [(inputs["task"], ""), (SECOND, f", after: [{inputs['task']}]")]),
        encoding="utf-8", newline="\n")


@pytest.mark.req("FR-181")
def test_an_intent_that_needs_several_tasks_is_drafted_as_a_plan_whose_budget_the_core_derives_and_approved_with_one_signature(made):
    made.drafting.agent = planning_agent
    answered = to_draft(made)
    data = made.factory("intent", NEW, "--json").json["data"]
    plan_id = data["plan"]
    assert re.fullmatch(r"PLN-\d{8}T\d{6}Z-[0-9a-f]{6}", plan_id) and data["is_plan"] is True
    assert f"the plan {plan_id} drafted for {NEW}" in answered.out and answered.next == f"factory approve plan {plan_id} --from {BRANCH}"
    plan = yaml.safe_load(on_branch(made, f"plans/{plan_id}.yaml"))
    assert plan["tasks"][1] == {"id": SECOND, "purpose": "Step 2.", "after": [NEW]} and plan["attempts"] == {"max": 2}
    # the budget is the core's, not the agent's: two runs per task at the time limits, no earlier run to go by, and one run of the
    # Reviewer per expected run at two minutes (ADR-0020, point 6); the team is the core's as well (AT-2 of ADR-0020)
    assert plan["budget"] == {"minutes": 2 * 20 + 2 * 10 + 2 * 2 * 2, "cost_usd": None,
                              "basis": "no earlier run: the time limits of the tasks; 2 runs per task expected; 1 reviewing role at 2 minutes per run"}
    assert [(e["role"], e.get("specialisation")) for e in plan["team"]] == [("analyst", None), ("planner", None), ("test-designer", None),
                                                                            ("implementer", "backend"), ("reviewer", None)]
    assert sorted(data["draft_files"]) == [f"plans/{plan_id}.yaml", "requirements/REQ-0002.yaml", "requirements/REQ-0003.yaml",
                                           f"tasks/{NEW}.yaml", f"tasks/{SECOND}.yaml", "tests/acceptance/test_report.py", SECOND_TEST]
    refused = made.factory("approve", "task", NEW, "--from", BRANCH, "--json")                 # a plan is not approved as one task
    assert refused.code == 1 and refused.json["error"]["code"] == "draft_is_a_plan" and made.records() == [] and made.github.pulls == []
    assert refused.json["next"]["command"] == f"factory approve plan {plan_id} --from {BRANCH}"
    approved = made.factory("approve", "plan", plan_id, "--from", BRANCH)
    assert approved.code == 0, approved
    for path in (f"plans/{plan_id}.yaml", f"tasks/{NEW}.yaml", f"tasks/{SECOND}.yaml", "requirements/REQ-0003.yaml", SECOND_TEST):
        assert on_branch(made, path, "main") is not None, path
    assert on_branch(made, f"tasks/{NEW}.yaml") is None                                        # the draft branch is deleted
    (record,) = made.records()
    assert record.kind == "approval" and record.data["plan"] == plan_id and record.signer == "owner@role-human"
    assert [(c["kind"], c["ref"]) for c in record.data["covers"]] == [("frame", "trusscalc"), ("plan", plan_id), ("requirement", "REQ-0002"),
                                                                     ("task", NEW), ("tests", NEW), ("requirement", "REQ-0003"),
                                                                     ("task", SECOND), ("tests", SECOND)]
    assert approved.next == f"factory plan status {plan_id}"
    status = made.factory("plan", "status", plan_id, "--json").json["data"]
    assert [t["status"] for t in status["tasks"]] == ["approved", "approved"] and status["approval"] == record.id
    assert status["budget"]["minutes"] == 68 and status["used"] == {"minutes": 0, "cost_usd": None, "runs": 0, "open_runs": 0, "role_runs": 0}


@pytest.mark.req("FR-181")
def test_a_plan_that_names_a_task_the_draft_does_not_write_or_changes_a_task_that_exists_is_not_committed(made):
    made.drafting.agent = lambda folder, inputs: planning_agent(folder, inputs, [(inputs["task"], ""), ("TASK-0005", "")])
    assert made.factory("intent", NEW, INTENT).code == 0
    file = made.tmp / "answers.md"
    file.write_text("Every member.\n", encoding="utf-8")
    answered = made.factory("intent", NEW, "--answers", str(file))
    assert answered.code == 1 and "names TASK-0005, which this draft does not write" in answered.out, answered
    assert on_branch(made, f"tasks/{NEW}.yaml") is None

    def changing(folder, inputs):
        planning_agent(folder, inputs)
        if inputs["phase"] == "draft":
            (folder / "tasks" / f"{TASK}.yaml").write_text("schema: factory/task/1\nid: TASK-0001\n", encoding="utf-8")

    made.drafting.agent = changing
    answered = made.factory("intent", NEW, "--answers", str(file))
    assert answered.code == 1 and f"tasks/{TASK}.yaml exists on the default branch" in answered.out, answered
    assert on_branch(made, f"tasks/{NEW}.yaml") is None and made.records() == []
