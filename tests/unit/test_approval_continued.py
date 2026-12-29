"""An approval of a draft that was interrupted is continued by the next one (issue #174, V4 of VR-023; FR-180, FR-181).

The command is stopped at each point it can be stopped at, by an interruption right after the step, and typed again. The
project, GitHub and the drafting agent are those of test_intent.py; every key is a throwaway key.
"""

import subprocess
import time

import pytest

from factory import draft as draft_module, owner_draft, project_setup, task_branch
from factory.application import seams
from factory.records_branch import RecordsBranch
from helpers.packages import remote_refs
from helpers.fake_draft import scripted_agent
from helpers.task_project import SUPPORT_FILE
from test_intent import BRANCH, NEW, git, made, on_branch, planning_agent, signer_of, to_draft  # noqa: F401 (a fixture)
from test_plan_draft_approval import approve, draft_of_a_plan  # noqa: F401 (a fixture)
from test_server_session import signed_by_the_session, signed_in, with_policy, without_the_owner

OWNER_BRANCH = f"owner/draft-{NEW}"
OWNER_REF, DRAFT_REF = f"refs/heads/{OWNER_BRANCH}", f"refs/heads/{BRANCH}"


def stopped(made, target, name, before=False, also=None):
    """From now on the command is interrupted once: right after `target.name`, or before it; `also` undoes a part of the step."""
    step = getattr(target, name)

    def once(*args, **options):
        made.monkeypatch.setattr(target, name, step)
        if not before:
            step(*args, **options)
        if also:
            also(made)
        raise KeyboardInterrupt

    made.monkeypatch.setattr(target, name, once)


STEPS = {
    "the owner commit is signed": lambda made: stopped(made, owner_draft, "_push", before=True),
    "its branch is pushed, not yet in the clone": lambda made: stopped(
        made, owner_draft, "_push", also=lambda made: made.project.git("update-ref", "-d", OWNER_REF)),
    "its branch is pushed": lambda made: stopped(made, owner_draft, "_push"),
    "the pull request is open": lambda made: stopped(made, made.github, "create_pull_request"),
    "the checks have passed": lambda made: stopped(made, made.github, "merge_pull_request", before=True),
    "GitHub has merged": lambda made: stopped(made, made.github, "merge_pull_request"),
    "main is brought here": lambda made: stopped(made, draft_module, "bring_default"),
    "the draft branch is deleted on GitHub only": lambda made: stopped(
        made, draft_module, "delete", before=True, also=lambda made: made.project.git("push", "--quiet", "origin", "--delete", DRAFT_REF)),
    "the draft branch is deleted": lambda made: stopped(made, draft_module, "delete"),
    "the approval is written": lambda made: stopped(made, RecordsBranch, "push_records", before=True),
}


def in_force(made):
    """The draft is on main here and on GitHub, by one pull request, with one approval, which is pushed; the draft branch is gone."""
    refs = remote_refs(made.remote)
    assert on_branch(made, f"tasks/{NEW}.yaml", "main") is not None and git(made.project.repo, "rev-parse", "main") == refs["refs/heads/main"]
    assert [event[0] for event in made.github.events].count("merged") == 1
    assert DRAFT_REF not in refs and git(made.project.repo, "for-each-ref", DRAFT_REF) == ""
    assert git(made.project.repo, "rev-parse", "factory-records") == refs["refs/heads/factory-records"]
    (approval,) = made.records("approval")
    return approval


@pytest.mark.req("FR-180", "FR-030")
@pytest.mark.parametrize("step", STEPS)
def test_issue_174_an_approval_interrupted_after_any_step_is_completed_by_the_same_command(made, step):
    to_draft(made)
    read = git(made.project.repo, "rev-parse", DRAFT_REF)
    typed = ("approve", "task", NEW, "--from", BRANCH, "--draft-head", read, "--json")
    STEPS[step](made)
    assert made.factory(*typed).code == 130
    left = remote_refs(made.remote).get(OWNER_REF)
    again = made.factory(*typed)
    assert again.code == 0, again
    data = again.json["data"]
    assert data["written"] is (step != "the approval is written") and data["draft"]["head"] == read
    assert (data["draft"]["pull_request"], data["draft"]["merge"]) == (made.github.pulls[0]["number"], made.remote_main())
    assert data["approval"] == in_force(made).id and len(made.github.pulls) == 1
    assert left in (None, remote_refs(made.remote)[OWNER_REF]) and signer_of(made, OWNER_BRANCH) == "owner@role-human"
    third = made.factory(*typed)                                                       # and once more: nothing is signed twice
    assert third.code == 0 and third.json["outcome"] == "nothing_to_do" and in_force(made).id == data["approval"], third


@pytest.mark.req("FR-181", "FR-192", "IR-035")
@pytest.mark.parametrize("step", ["its branch is pushed", "GitHub has merged", "the draft branch is deleted"])
def test_issue_174_the_approval_of_a_plan_is_continued_from_the_page_in_the_same_session(draft_of_a_plan, step):  # noqa: F811
    made = draft_of_a_plan()
    begun(made)
    STEPS[step](made)
    assert approve(made)[1]["outcome"] != "done"
    _, answer = approve(made)
    assert answer["outcome"] == "done", answer
    approval = in_force(made)
    assert signed_in(approval, made.grant) and approval.data["plan"] == made.plan and signed_by_the_session(made, OWNER_BRANCH)


def begun(made):
    """The newest grant, once its second has begun: a record is stamped a second after the one before it, and a commit made
    earlier than its grant does not count."""
    grant = made.records("grant")[-1]
    stamp = int(git(made.project.repo, "log", "-1", "--format=%ct", grant.commit))
    while time.time() < stamp:
        time.sleep(0.05)
    return grant


def session_left_a_commit(made, step="the pull request is open"):
    """A draft whose approval in a session was interrupted. Returns the commit it left on the owner branch."""
    with_policy(made)
    made.grant = begun(made)
    made.project.git("push", "--quiet", "origin", "refs/heads/main:refs/heads/main")
    to_draft(made)
    STEPS[step](made)
    assert made.factory("approve", "task", NEW, "--from", BRANCH, "--session").code == 130
    return remote_refs(made.remote)[OWNER_REF]


@pytest.mark.req("SR-047", "SR-056", "FR-180")
@pytest.mark.parametrize("words", [["--session"], []])
def test_issue_174_a_commit_of_a_session_that_has_ended_is_withdrawn_and_signed_anew(made, words):  # noqa: F811
    left, ended = session_left_a_commit(made), made.grant
    assert made.factory("session", "close").code == 0
    if words:
        assert made.factory("session", "open").code == 0
        made.grant = begun(made)
        without_the_owner(made)
    answer = made.factory("approve", "task", NEW, "--from", BRANCH, *words)
    assert answer.code == 0 and f"the commit {left}" in answer.out and f"{ended.id} ended with" in answer.out, answer
    approval = in_force(made)
    assert remote_refs(made.remote)[OWNER_REF] != left
    assert [pull["state"] for pull in made.github.pulls] == ["closed", "closed"]             # withdrawn, merged
    if words:
        assert signed_by_the_session(made, OWNER_BRANCH) and signed_in(approval, made.grant)
    else:
        assert signer_of(made, OWNER_BRANCH) == approval.signer == "owner@role-human"


@pytest.mark.req("SR-047", "FR-180")
@pytest.mark.parametrize("target, name", [("github", "close_pull_request"), ("owner_draft", "withdraw")])
def test_issue_174_the_withdrawal_itself_may_be_interrupted(made, target, name):  # noqa: F811
    session_left_a_commit(made)
    made.factory("session", "close")
    stopped(made, made.github if target == "github" else owner_draft, name)
    assert made.factory("approve", "task", NEW, "--from", BRANCH).code == 130
    answer = made.factory("approve", "task", NEW, "--from", BRANCH)
    assert answer.code == 0 and in_force(made).signer == "owner@role-human", answer


@pytest.mark.req("FR-180")
def test_issue_174_the_owner_key_goes_on_with_a_commit_of_a_session_that_is_still_open(made):  # noqa: F811
    left = session_left_a_commit(made)
    answer = made.factory("approve", "task", NEW, "--from", BRANCH)
    assert answer.code == 0 and f"its commit {left}" in answer.text, answer
    assert remote_refs(made.remote)[OWNER_REF] == left and in_force(made).signer == "owner@role-human"


def owner_commit(made, key, *, tree=None, parent=None, message=None):
    """What an approval of the draft would commit, with these differences."""
    repo, head = made.project.repo, git(made.project.repo, "rev-parse", DRAFT_REF)
    return draft_module._sign(repo, git(repo, "rev-parse", f"{tree or head}^{{tree}}"), parent or git(repo, "rev-parse", "main"),
                              message or f"Draft of {NEW} approved\n\nFrom {BRANCH} at {head}", key, "owner@role-human")


FOREIGN = {
    "signed by a key that may not approve": lambda made: (owner_commit(made, made.project.factory), "no good signature"),
    "other files": lambda made: (owner_commit(made, made.project.human, tree=f"{BRANCH}~1"), "its files are not those of the draft"),
    "another parent": lambda made: (owner_commit(made, made.project.human, parent=git(made.project.repo, "rev-parse", BRANCH)),
                                    "does not lie directly on"),
    "another draft": lambda made: (owner_commit(made, made.project.human, message=f"Draft of {NEW} approved\n\nFrom {BRANCH} at {'0' * 40}"),
                                   f"is not made from {BRANCH}"),
}


@pytest.mark.req("FR-180", "SR-006")
@pytest.mark.parametrize("place", ["here", "there", "both"])
@pytest.mark.parametrize("foreign", FOREIGN)
def test_issue_174_a_foreign_branch_of_the_same_name_is_refused_and_left_as_it_is(made, foreign, place):  # noqa: F811
    to_draft(made)
    commit, reason = FOREIGN[foreign](made)
    if place != "here":
        made.project.git("push", "--quiet", "origin", f"{commit}:{OWNER_REF}")
    if place != "there":
        made.project.git("update-ref", OWNER_REF, commit)
    before, here = remote_refs(made.remote), git(made.project.repo, "for-each-ref")
    refused = made.factory("approve", "task", NEW, "--from", BRANCH, "--json")
    assert refused.code == 1 and refused.json["error"]["code"] == "draft_refused", refused
    text, lift = refused.json["error"]["text"], refused.json["next"]["action"]
    assert commit in text and reason in text and "nothing signed" in text
    assert (f"git push origin --delete {OWNER_BRANCH}" in lift, f"git branch -D {OWNER_BRANCH}" in lift) == (place != "here", place != "there")
    assert (remote_refs(made.remote), git(made.project.repo, "for-each-ref")) == (before, here)
    assert made.records() == [] and made.github.pulls == []


@pytest.mark.req("FR-180")
def test_issue_174_when_main_moved_before_the_merge_the_refusal_names_what_is_left(made):  # noqa: F811
    to_draft(made)
    STEPS["the pull request is open"](made)
    made.factory("approve", "task", NEW, "--from", BRANCH)
    made.project.commit("main", {"README.md": b"moved\n"}, key=made.project.human)
    made.project.git("push", "--quiet", "origin", "refs/heads/main:refs/heads/main")
    refused = made.factory("approve", "task", NEW, "--from", BRANCH)
    assert refused.code == 1 and "the draft needs a new intent" in refused.out, refused
    assert f"the branch {OWNER_BRANCH} of an earlier approval is left" in refused.out and f"git branch -D {OWNER_BRANCH}" in refused.next
    assert made.records() == []


def after_the_merge(made, path):
    """GitHub merged the draft, the command stopped, and another change of this file landed on main of GitHub."""
    to_draft(made)
    STEPS["GitHub has merged"](made)
    made.factory("approve", "task", NEW, "--from", BRANCH)
    changed_on_main(made, path)


def changed_on_main(made, path):
    """Somebody else changes this file on main of GitHub."""
    other = made.tmp / "other"
    subprocess.run(["git", "clone", "--quiet", "--branch", "main", str(made.remote), str(other)], check=True, capture_output=True)
    (other / path).write_bytes((other / path).read_bytes() + b"\n# more\n" if (other / path).exists() else b"moved\n")
    git(other, "add", path)
    git(other, "-c", "user.name=x", "-c", "user.email=x@example.org", "commit", "--quiet", "-m", "another change")
    git(other, "push", "--quiet", "origin", "main")


@pytest.mark.req("FR-180")
def test_issue_174_main_that_moved_after_the_merge_does_not_stop_the_second_signature(made):  # noqa: F811
    after_the_merge(made, "NOTES.md")
    answer = made.factory("approve", "task", NEW, "--from", BRANCH)
    assert answer.code == 0 and in_force(made), answer


@pytest.mark.req("FR-180", "FR-030")
def test_issue_174_a_draft_changed_on_main_after_the_merge_is_not_signed_unread(made):  # noqa: F811
    after_the_merge(made, "tests/acceptance/test_report.py")
    refused = made.factory("approve", "task", NEW, "--from", BRANCH)
    assert refused.code == 1 and f"not as they were shown: tests {NEW}" in refused.out, refused
    assert refused.next == f"factory approve task {NEW}" and made.records() == []


@pytest.mark.req("FR-180", "FR-174")
def test_issue_174_a_draft_that_moved_after_its_merge_is_signed_only_as_it_was_read(made):  # noqa: F811
    to_draft(made)
    read = git(made.project.repo, "rev-parse", DRAFT_REF)
    STEPS["main is brought here"](made)
    made.factory("approve", "task", NEW, "--from", BRANCH)
    newer = made.project.commit(BRANCH, {"tests/acceptance/test_report.py": b"def test_report():\n    assert False\n"}, key=made.project.factory)
    made.project.git("push", "--quiet", "origin", f"{DRAFT_REF}:{DRAFT_REF}")
    refused = made.factory("approve", "task", NEW, "--from", BRANCH)
    assert refused.code == 1 and f"as it was at {read}" in refused.out and made.records() == [], refused
    assert made.factory("approve", "task", NEW, "--from", BRANCH, "--draft-head", read).code == 0
    assert len(made.records("approval")) == 1 and remote_refs(made.remote)[DRAFT_REF] == git(made.project.repo, "rev-parse", BRANCH), newer


@pytest.mark.req("FR-180")
def test_issue_174_a_second_approval_does_not_take_up_one_that_is_still_running(made):  # noqa: F811
    to_draft(made)
    merge, answers = made.github.merge_pull_request, []

    def while_it_merges(*given):
        answers.append(made.factory("approve", "task", NEW, "--from", BRANCH, "--json"))
        merge(*given)

    made.monkeypatch.setattr(made.github, "merge_pull_request", while_it_merges)
    made.factory("approve", "task", NEW, "--from", BRANCH)
    assert [answer.json["error"]["code"] for answer in answers] == ["at_work"] and in_force(made)


@pytest.mark.req("FR-180")
def test_issue_174_a_check_that_failed_is_named_again_and_the_approval_goes_on_once_it_has_passed(made):  # noqa: F811
    to_draft(made)
    add_check = made.github.add_check
    made.github.add_check = lambda *args, **options: None
    made.monkeypatch.setattr(seams, "sleep", lambda seconds: made.clock.advance(10))
    typed = ("approve", "task", NEW, "--from", BRANCH, "--poll", "1")
    assert "has not run" in made.factory(*typed).out and "has not run" in made.factory(*typed).out
    for name in ("verify-trusted", "approval-gate"):
        add_check(made.github.pulls[0]["head"]["sha"], name)
    assert made.factory(*typed).code == 0 and in_force(made) and len(made.github.pulls) == 1


# ------------------------------------------------- what is signed is what was shown, and what is read is the branch itself

def with_a_support_file_of_main(folder, inputs):
    """The task of the draft names a support file that main holds already; the draft does not write it."""
    scripted_agent(folder, inputs)
    task = folder / "tasks" / f"{inputs['task']}.yaml"
    if inputs["phase"] == "draft":
        task.write_text(task.read_text(encoding="utf-8").replace("test_support: []", f"test_support: [{SUPPORT_FILE}]"), encoding="utf-8")


def with_a_requirement_of_main(folder, inputs):
    """The second task of the plan serves a requirement that main holds already."""
    planning_agent(folder, inputs)
    if inputs["phase"] == "draft":
        (folder / "requirements" / "REQ-0003.yaml").unlink()
        task = folder / "tasks" / "TASK-0004.yaml"
        task.write_text(task.read_text(encoding="utf-8").replace("REQ-0003", "REQ-0001"), encoding="utf-8")


@pytest.mark.req("FR-180", "FR-181", "FR-030")
@pytest.mark.parametrize("interrupted", [True, False])
@pytest.mark.parametrize("agent, path, differs", [(with_a_support_file_of_main, SUPPORT_FILE, f"tests {NEW}"),
                                                  (with_a_requirement_of_main, "requirements/REQ-0001.yaml", "requirement REQ-0001")])
def test_issue_174_a_state_outside_the_draft_that_changed_between_the_two_signatures_is_not_signed_unread(
        made, agent, path, differs, interrupted):  # noqa: F811
    made.drafting.agent = agent
    to_draft(made)
    plan = draft_module.read_draft(made.project.repo, NEW)
    made.project.git("reset", "--quiet", "--hard")                               # the files of main, as in the clone of an owner
    plain = ("approve", "plan", plan.plan) if plan.has_plan else ("approve", "task", NEW)
    if interrupted:
        STEPS["GitHub has merged"](made)
        assert made.factory(*plain, "--from", BRANCH).code == 130
        changed_on_main(made, path)
    else:                                                                       # the change lands while the draft branch is deleted
        delete = draft_module.delete

        def delete_while_main_moves(*given):
            delete(*given)
            changed_on_main(made, path)
            made.pull_main()

        made.monkeypatch.setattr(draft_module, "delete", delete_while_main_moves)
    refused = made.factory(*plain, "--from", BRANCH, "--json")
    assert refused.code == 1 and refused.json["error"]["code"] == "merged_not_signed", refused
    assert f"not as they were shown: {differs}" in refused.json["error"]["text"] and made.records() == []
    assert refused.json["next"]["command"] == "factory " + " ".join(plain)
    assert made.factory(*plain).code == 0 and len(made.records("approval")) == 1                 # shown again, then signed


def planted(made, branch):
    """A branch on the remote whose name ends in the full name of another one, at a commit of its own."""
    commit = git(made.project.repo, "-c", "user.name=x", "-c", "user.email=x@example.org", "commit-tree", "-m", "planted", "main^{tree}")
    made.project.git("push", "--quiet", "origin", f"{commit}:refs/heads/a/refs/heads/{branch}")


@pytest.mark.req("FR-180", "SR-024")
def test_issue_174_a_branch_whose_name_ends_in_that_of_another_does_not_stand_for_it(made):  # noqa: F811
    to_draft(made)
    task = "factory/TASK-0001/RUN-20261229T000000Z-abcdef"
    for branch in ("main", OWNER_BRANCH, task):
        planted(made, branch)
    repo = made.project.repo
    assert draft_module._remote_head(repo, "origin", "main") == made.remote_main()
    assert owner_draft.heads(repo, "origin", NEW) == (None, None)
    assert project_setup.default_branch_problems(repo, "origin", "main") == []
    order = {"task": "TASK-0001", "run": task.rsplit("/")[-1]}
    assert task_branch.task_branch_heads(repo, "origin", order) == (None, None)
    assert made.factory("approve", "task", NEW, "--from", BRANCH).code == 0 and in_force(made)


@pytest.mark.req("SR-047", "SR-056", "FR-180")
def test_issue_174_a_policy_that_changed_after_the_merge_stops_the_second_signature(made):  # noqa: F811
    after_the_merge(made, ".factory/policy.yaml")
    refused = made.factory("approve", "task", NEW, "--from", BRANCH)
    assert refused.code == 1 and ".factory/policy.yaml on main has changed since" in refused.out and made.records() == [], refused
