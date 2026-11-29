"""What docs/04-engineering-process/walking-skeleton.md says the commands do, shown against the test adapter.

The document is written from the code and has not been run by its writer
against GitHub. These tests hold the claims of it that the owner relies on:
how another pass on the same task starts (`factory approve task --again`),
what stays the same from pass to pass (the reading of "the same initial
state" for stage A), what a run that ends at its turn limit leaves behind,
and that every command the document names exists. No model, no GitHub,
throwaway keys only.
"""

import re

import pytest

from factory.cli import app
from helpers.cli_project import ROOT, CliProject
from helpers.task_project import TASK

DOCUMENT = ROOT / "docs" / "04-engineering-process" / "walking-skeleton.md"
ONE_PASS = ["approval", "workorder", "run", "evidence", "approval"]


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


def approved_states(made):
    """The states each approval of states names, oldest first."""
    return [{c["kind"]: c["state"] for c in r.data["covers"]} for r in made.records("approval")
            if r.data["covers"][0]["kind"] != "change"]


@pytest.mark.req("QR-003", "FR-060", "FR-030")
def test_three_passes_on_the_same_task_each_started_by_the_owner_with_again(made):
    """Section 2.3: another pass is the owner's explicit decision, given with `factory approve task --again`."""
    assert made.factory("approve", "task", TASK).code == 0
    runs = [one_pass(made)]
    for number in (2, 3):
        # without --again the commands answer that the pass was done, and nothing starts
        again = made.factory("approve", "task", TASK)
        assert again.code == 0 and "exists already; nothing was written" in again.out
        refused = made.factory("run", TASK)
        assert refused.code == 0 and f"the run {runs[-1]} of {TASK} exists already (merged); nothing was started" in refused.out
        assert len(made.records("workorder")) == number - 1

        approved = made.factory("approve", "task", TASK, "--again", "--note", f"Walking skeleton, pass {number}.")
        assert approved.code == 0 and "written in commit" in approved.out, approved
        assert f"asked for with --again: the next run of {TASK} is a new attempt" in approved.out
        assert approved.next == f"factory run {TASK}"
        runs.append(one_pass(made))
    assert len(set(runs)) == 3

    # the same initial state: the same approved states of frame, requirement, task and tests in every pass
    states = approved_states(made)
    assert len(states) == 3 and states[0] == states[1] == states[2] and set(states[0]) == {"frame", "requirement", "task", "tests"}
    # the same decisions and the same kinds of records, in the same order, with new identifiers
    assert [r.kind for r in made.records()] == ONE_PASS * 3
    assert [e.data["result"] for e in made.records("evidence")] == ["passed"] * 3
    assert len({r.id for r in made.records()}) == 15
    # code merged by earlier passes is not reset: each run started from the main the pass before left
    bases = [o.data["base_commit"] for o in made.records("workorder")]
    assert len(set(bases)) == 3
    chain = made.factory("chain", "REQ-0001")
    assert chain.out.count("  completed  ") == 3 and chain.out.count("merge commit ") == 3
    assert chain.out.count("  current  ") == 3 and f"task {TASK}  verified" in chain.out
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
def test_document_of_the_walking_skeleton_names_only_commands_that_exist_and_no_script():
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
    assert "factory approve task TASK-0001 --again" in text
    assert parser.parse_args(["approve", "task", TASK, "--again"]).again is True
    # no step uses a script of tools/owner; the folder is named once, where the facts for the record ask for findings
    scripts = sorted(p.name for p in (ROOT / "tools" / "owner").glob("*.py"))
    assert "approve.py" in scripts and [name for name in scripts if name in text] == []
    assert text.count("tools/owner") == 1 and "tools\\owner" not in text
    for criterion in ("runs through completely from a fresh clone every time", "ends in a correctly recorded blocker",
                      "One command shows the chain"):
        assert criterion in text
    # the readings of stage A the owner decided, and the order he ran
    for reading in ("The same approved states of frame, requirement, task and tests", "is not reset",
                    "Resetting a project is open for stage B", "Stays open for stage A", "python -m pytest tests/acceptance",
                    "Three passes with the test adapter, one of them from a second fresh clone"):
        assert reading in text, reading
    order = [text.index(step) for step in ("### 3.1 Step 0: the shipped files are current", "### 3.2 Step 1: the owner change",
                                           "### 3.3 Step 2: `TASK-0001` to the merge", "### 3.4 Step 3: `TASK-0002`",
                                           "## 4. The chain")]
    assert order == sorted(order)
    assert "Only you write that file" in text
