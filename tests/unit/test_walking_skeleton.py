"""What docs/04-engineering-process/walking-skeleton.md says the commands do, shown against the test adapter.

The document is written from the code and has not been run against GitHub.
These tests hold the claims of it that the owner relies on before he has run
it: how a second pass on the same task starts (its point G2), what a run that
ends at its turn limit leaves behind (its section 3.4), and that every
command it names exists. No model, no GitHub, throwaway keys only.
"""

import re
import sys

import pytest

from factory.cli import app
from helpers.cli_project import ROOT, CliProject
from helpers.task_project import TASK

DOCUMENT = ROOT / "docs" / "04-engineering-process" / "walking-skeleton.md"
OWNER = ROOT / "tools" / "owner"


@pytest.fixture
def made(tmp_path, monkeypatch, capsys):
    return CliProject(tmp_path, monkeypatch, capsys)


def one_pass(made):
    """Steps 2 to 7 of the table of section 2.2. Returns the run."""
    ran = made.factory("run", TASK)
    assert ran.code == 0 and "written: passed" in ran.out, ran
    run = made.run_id()
    assert made.factory("approve", "change", run).code == 0
    merged = made.factory("merge", run)
    assert merged.code == 0 and merged.out.startswith("merged: main is at "), merged
    made.pull_main()
    return run


@pytest.mark.req("QR-003", "FR-060")
def test_second_pass_on_the_same_task_starts_only_after_a_new_approval_which_only_the_script_writes(made, monkeypatch, capsys):
    assert made.factory("approve", "task", TASK).code == 0
    first = one_pass(made)

    # with `factory` alone the pass cannot be repeated: both commands answer that it was done
    again = made.factory("approve", "task", TASK)
    assert again.code == 0 and "exists already; nothing was written" in again.out
    refused = made.factory("run", TASK)
    assert refused.code == 0 and f"the run {first} of {TASK} exists already (merged); nothing was started" in refused.out
    assert len(made.records("workorder")) == 1

    # the script writes a new approval of the same states, and the next pass starts
    sys.path.insert(0, str(OWNER))
    import approve
    import common
    monkeypatch.setattr(common, "require_released_checkout", lambda folder=None: None)
    assert approve.main([str(made.project.human), "--task", TASK, "--note", "Walking skeleton, pass 2.",
                         "--repo-dir", str(made.project.repo)]) == 0
    assert "approved in commit" in capsys.readouterr().out
    states = [r for r in made.records("approval") if r.data["covers"][0]["kind"] != "change"]
    assert len(states) == 2 and states[0].data["covers"] == states[1].data["covers"]      # the same states, approved again
    second = one_pass(made)
    assert second != first

    # each pass gave the same kinds of records in the same order, with new identifiers
    kinds = [r.kind for r in made.records()]
    assert kinds == ["approval", "workorder", "run", "evidence", "approval"] * 2
    assert [e.data["result"] for e in made.records("evidence")] == ["passed", "passed"]
    chain = made.factory("chain", "REQ-0001")
    assert chain.out.count("  completed  ") == 2 and chain.out.count("merge commit ") == 2
    assert f"task {TASK}  verified" in chain.out
    assert [i for i in made.factory("inbox", "--json").json["data"]["items"] if i["task"] == TASK] == []


@pytest.mark.req("FR-066", "FR-120")
def test_run_that_ends_at_its_turn_limit_leaves_a_recorded_blocker_and_no_change(tmp_path, monkeypatch, capsys):
    made = CliProject(tmp_path, monkeypatch, capsys, platform=True)
    made.platform.default_scenario = "max_turns"
    made.factory("approve", "task", TASK)
    ran = made.factory("run", TASK)
    run, (blocker,) = made.run_id(), made.records("blocker")
    turns = made.records("workorder")[0].data["limits"]["turns"]
    sentence = f"The run ended at its turn limit of {turns} turns."

    assert ran.code == 1 and "collecting" not in ran.out, ran
    assert f"blocker {blocker.id} written: turn_limit" in ran.out and sentence in ran.out
    assert ran.next == f'factory decide {blocker.id} retry --note "<why>"'
    # correctly recorded: work order, run record and blocker, and nothing on the platform
    (record,) = made.records("run")
    assert (record.data["outcome"], record.data["reason"]["code"], record.data["implementation_commit"]) == ("failed", "turn_limit", "none")
    assert blocker.data["reason"] == {"code": "turn_limit", "text": sentence}
    assert blocker.data["affects"] == {"task": TASK, "run": run}
    assert {r.kind: r.signer for r in made.records() if r.kind != "approval"} == {
        "workorder": "factory@role-factory", "run": "factory@role-factory", "blocker": "factory@role-factory"}
    assert made.github.pulls == [] and made.records("evidence") == []

    inbox = next(line for line in made.factory("inbox").out.splitlines() if line.startswith("blocker"))
    assert f"turn_limit: {sentence}" in inbox and TASK in inbox
    status = made.factory("status").out.splitlines()[2].split()
    assert status[1:5] == ["failed", "-", "-", "-"] and "turn_limit" in status and "(open)" in status
    again = made.factory("run", TASK)                                  # a second start starts nothing
    assert again.code == 0 and "exists already (needs a decision); nothing was started" in again.out
    assert len(made.records("workorder")) == 1 and made.platform.executions(run) == 1
    chain = made.factory("chain", "REQ-0001").out
    assert f"task {TASK}  approved" in chain and f"run {run}  failed" in chain
    assert f"blocker {blocker.id}  turn_limit  open" in chain
    assert "evidence " not in chain and "merge commit" not in chain


@pytest.mark.support
def test_document_of_the_walking_skeleton_names_only_commands_that_exist_and_is_marked_not_reviewed():
    text = DOCUMENT.read_text(encoding="utf-8")
    assert "**Not reviewed.**" in text.split("\n")[2]
    parser = app.build_parser()
    for words in sorted(set(re.findall(r"`factory ((?:[a-z]+ ?)+)", text))):
        arguments = words.split()
        if arguments[0] == "checkout":                                 # the line of `doctor` about the checkout, not a command
            continue
        with pytest.raises(SystemExit) as stopped:                     # --help of the subcommand the words name
            parser.parse_args([*arguments[:2 if arguments[0] == "approve" else 1], "--help"])
        assert stopped.value.code == 0, words
    scripts = set(re.findall(r"tools\\owner\\([\w-]+\.(?:py|bat))", text))
    assert scripts == {"approve.py", "factory-env.bat"}                 # the one script of the steps, and the file that is not used
    for criterion in ("runs through completely from a fresh clone every time", "ends in a correctly recorded blocker",
                      "One command shows the chain"):
        assert criterion in text
    assert "approvals.md" not in text and "Only you write that file" in text
