"""A call to the remote of a draft ends in time (question 4 of the night run of 29 Dec 2026)."""

from __future__ import annotations

import subprocess
import time

import pytest

from factory import draft

HEAD = "1" * 40


@pytest.fixture()
def silent(tmp_path, monkeypatch):
    """A clone whose remote never answers: its `ssh` waits, and leaves a child that holds the pipes, as a sign-in window does."""
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    subprocess.run(["git", "-C", str(tmp_path), "-c", "user.name=t", "-c", "user.email=t@example.invalid",
                    "commit", "-q", "--allow-empty", "-m", "first"], check=True)
    monkeypatch.setenv("GIT_SSH_COMMAND", "sleep 20 & sleep 20; true")
    monkeypatch.setattr(draft, "ANSWER_WITHIN", 1)
    return tmp_path


@pytest.mark.req("FR-180")
@pytest.mark.parametrize("call, unsure", [
    (lambda repo, remote, head: draft._remote_head(repo, remote, "draft/TASK-0001"), False),
    (lambda repo, remote, head: draft.fetch(repo, remote, HEAD), False),
    (lambda repo, remote, head: draft._push(repo, remote, "draft/TASK-0001", head, "0" * 40), True),
], ids=["look", "fetch", "push"])
def test_a_remote_that_never_answers_ends_the_call_of_a_draft_with_words(silent, call, unsure):
    head = subprocess.run(["git", "-C", str(silent), "rev-parse", "HEAD"], check=True, capture_output=True, text=True).stdout.strip()
    began = time.monotonic()
    with pytest.raises(draft.DraftError, match="no answer within 1 seconds") as refused:
        call(silent, "ssh://nobody@example.invalid/x", head)
    assert time.monotonic() - began < 10
    assert ("may have arrived" in str(refused.value)) is unsure
    assert subprocess.run(["git", "-C", str(silent), "branch", "--list", "draft/*"], capture_output=True).stdout == b""
