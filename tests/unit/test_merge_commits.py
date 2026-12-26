"""The merge commit of every run, found with one process for all of them (issue #141; FR-148).

The answer must be the one Git gives when it is asked for each run alone, as the factory did before; `asked_alone` is
that way of asking.
"""

import subprocess
from types import SimpleNamespace

import pytest

from factory.application import views
from helpers.records_project import Project

pytestmark = pytest.mark.req("FR-148")


@pytest.fixture
def project(tmp_path):
    return Project(tmp_path)


def view(change, base, run="RUN-1"):
    return views.RunView(run, "TASK-0001", SimpleNamespace(data={"base_commit": base}),
                         SimpleNamespace(data={"implementation_commit": change}))


def asked_alone(project, change, base):
    for ref in ("refs/heads/main", "refs/remotes/origin/main"):
        done = subprocess.run(["git", "-C", str(project.repo), "merge-base", "--is-ancestor", change, ref], capture_output=True)
        if done.returncode == 0:
            listed = project.git("rev-list", "--first-parent", "--parents", f"{base}..{ref}", check=False)
            for commit, *parents in map(str.split, reversed(listed.splitlines())):
                if change in parents[1:] or commit == change:
                    return commit
            return change
    return None


def commit_file(project, name, parents, move=False):
    return project.commit("main", {f"{name}.txt": name.encode()}, parents=parents, move=move)


def history(project):
    """A default branch with every way a change can have come in; the changes with their bases."""
    start = project.head("main")
    merged = commit_file(project, "merged", [start])
    first = commit_file(project, "merged", [start, merged], move=True)
    direct = commit_file(project, "direct", [first], move=True)                       # fast forward: the change is a first parent
    old_base = commit_file(project, "late", [start])                                  # started long before it was merged
    inner = commit_file(project, "inner", [direct])
    side = commit_file(project, "side", [direct, inner])                              # merged into a side branch first
    second = commit_file(project, "late", [direct, old_base], move=True)
    third = commit_file(project, "both", [second, side], move=True)
    not_merged = commit_file(project, "open", [third])
    fetched = commit_file(project, "fetched", [third, not_merged])                    # merged on GitHub, not pulled
    only_there = commit_file(project, "elsewhere", [start])
    project.git("update-ref", "refs/remotes/origin/main", fetched)
    return [(merged, start), (direct, first), (old_base, start), (inner, direct), (side, direct), (not_merged, third),
            (only_there, start), (merged, third), (inner, side), (inner, only_there), ("0" * 40, start), (merged, "0" * 40), (start, start)]


def test_the_merge_commit_is_the_one_git_names_for_each_run_alone(project):
    changes = history(project)
    known = {}
    found = [views.merge_commit(project.repo, view(change, base, f"RUN-{number}"), known=known) for number, (change, base) in enumerate(changes)]
    assert found == [asked_alone(project, change, base) for change, base in changes]
    assert len(set(found)) > 5 and None in found


def test_many_runs_are_found_with_a_number_of_processes_that_does_not_grow(project, monkeypatch):
    """Issue #141: two processes per run after every new record."""
    base, runs = project.head("main"), []
    for number in range(8):
        change = commit_file(project, f"change-{number}", [base])
        runs.append(view(change, base, f"RUN-{number}"))
        base = commit_file(project, f"change-{number}", [base, change], move=True)
    calls, git = [], views._git
    monkeypatch.setattr(views, "_git", lambda *words: calls.append(words) or git(*words))
    known = {}
    assert all(views.merge_commit(project.repo, run, known=known) for run in runs) and len(calls) == 2
    calls.clear()                                                                      # the next derivation, the branch has not moved
    known = {}
    assert all(views.merge_commit(project.repo, run, known=known) for run in runs) and len(calls) == 1


def test_a_rewritten_default_branch_forgets_the_merge_it_no_longer_has(project):
    start = project.head("main")
    change = commit_file(project, "change", [start])
    merge = commit_file(project, "change", [start, change], move=True)
    run = view(change, start)
    assert views.merge_commit(project.repo, run) == merge
    project.git("update-ref", "refs/heads/main", start)
    assert views.merge_commit(project.repo, run) is None
    again = project.commit("main", {"change.txt": b"change"}, parents=[start, change], when=1_800_000_000)
    assert again != merge and views.merge_commit(project.repo, run) == again


def test_a_history_git_cannot_read_is_asked_for_again(project, monkeypatch):
    start = project.head("main")
    change = commit_file(project, "change", [start])
    merge = commit_file(project, "change", [start, change], move=True)
    git = views._git
    with monkeypatch.context() as broken:
        broken.setattr(views, "_git", lambda repo, *words: subprocess.CompletedProcess(words, 128, "", "locked")
                       if words[0] == "rev-list" else git(repo, *words))
        assert views.merge_commit(project.repo, view(change, start)) is None
    assert views.merge_commit(project.repo, view(change, start)) == merge
