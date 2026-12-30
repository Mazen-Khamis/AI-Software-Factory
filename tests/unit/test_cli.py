"""Tests of the command line `factory` (docs/03-architecture/spec/command-line.md, section 6: CL-01 to CL-13).

Every test runs against the test adapter or the simulated platform, and a
fake of GitHub: no model is called, nothing reaches a network, and every key
is a throwaway key made in the temporary folder of the test. `factory` is
called in this process through `factory.cli.main`, so its exit code and both
channels are looked at as the owner sees them.
"""

import json
import re
import subprocess
import sys
import tomllib
from pathlib import Path

import pytest
import yaml

import factory.records_branch
import factory.verification
from factory import shell
from factory.cli import app, commands, output
from factory.application import answer, config, guard, key_agent, overview as overview_view, seams, views
from factory.application.errors import Usage
from helpers.cli_project import REPO, ROOT, SCHEMAS, CliProject, check_json
from helpers.records_project import fixture
from helpers.task_project import OTHER_TASK, TASK

REAL_GUARD = guard.problem
REAL_TERMINAL = seams.stdin_is_terminal
COLOUR = "\x1b["
OWNER = ROOT / "tools" / "owner"
HUMAN_KEY_COMMANDS = ("approve task", "approve change", "reject", "decide", "session open")


@pytest.fixture
def made(tmp_path, monkeypatch, capsys):
    return CliProject(tmp_path, monkeypatch, capsys)


@pytest.fixture
def failing(tmp_path, monkeypatch, capsys):
    """A project whose verification fails."""
    return CliProject(tmp_path, monkeypatch, capsys, verification="failed")


def written_since(made, before):
    return [identifier for identifier in made.ids() if identifier not in before]


# ------------------------------------------------------------------- CL-01

@pytest.mark.req("IR-020", "FR-060", "FR-120")
def test_cl01_walking_skeleton_through_factory_only_and_the_chain_shows_requirement_test_and_evidence(made):
    approved = made.factory("approve", "task", TASK)
    assert approved.code == 0 and approved.next == f"factory run {TASK}", approved
    ran = made.factory("run", TASK)
    run = made.run_id()
    assert ran.code == 0 and ran.next == f"factory approve change {run}", ran
    for phase in ("running", "collecting", "verifying"):               # every change of phase is a line of its own
        assert re.search(rf"^{run}  {phase}  \(after \d+:\d\d, time limit 20 min\)", ran.out, flags=re.M), (phase, ran)
    assert made.factory("approve", "change", run).next == f"factory merge {run}"
    merged = made.factory("merge", run)
    assert merged.code == 0 and merged.out.startswith("merged: main is at "), merged
    assert made.project.head("main") == made.remote_main()             # the local main followed the merge (issue #139)

    kinds = [r.kind for r in made.records()]
    assert kinds == ["approval", "workorder", "run", "evidence", "approval"]       # one of each, written through `factory`
    evidence, change = made.records("evidence")[0], made.records("approval")[1]
    order, record = made.records("workorder")[0].data, made.records("run")[0].data
    head = record["implementation_commit"]

    chain = made.factory("chain", "REQ-0001")
    assert chain.code == 0, chain
    states = order["starts_from"]["states"]
    lines = chain.out.splitlines()
    # requirement, acceptance test and evidence, each with its state
    assert lines[0].startswith(f"requirement REQ-0001  state {states['requirement'][:19]}")
    assert f"task {TASK}  verified  state {states['task'][:19]}" in chain.out
    assert f"acceptance tests  state {states['tests'][:19]}" in chain.out and "tests/acceptance/test_truss_forces.py" in chain.out
    assert f"evidence {evidence.id}  passed  test state {states['tests'][:19]}…  commit {head[:7]}" in chain.out
    # and every other link of the chain, in its order
    links = [f"approval of the states {made.records('approval')[0].id}  current", f"work order {order['id']}  base {order['base_commit'][:7]}",
             f"run {run}  completed  commit {head[:7]}  merged", f"evidence {evidence.id}",
             f"approval of the change {change.id}  commit {head[:7]}  evidence {evidence.id}",
             f"merge commit {made.remote_main()[:7]} on the default branch"]
    positions = [chain.out.index(link) for link in links]
    assert positions == sorted(positions)

    data = made.factory("chain", "REQ-0001", "--json").json["data"]
    task = data["tasks"][0]
    assert data["requirement"] == {"id": "REQ-0001", "state": states["requirement"]}
    assert (task["id"], task["status"], task["tests"]["state"]) == (TASK, "verified", states["tests"])
    assert task["runs"][0]["evidence"] == [{"id": evidence.id, "result": "passed", "test_state": states["tests"],
                                           "implementation_commit": head}]
    assert task["runs"][0]["merge_commit"] == made.remote_main() and task["runs"][0]["phase"] == "merged"
    assert [t["status"] for t in data["tasks"]] == ["verified", "not approved"]


# ------------------------------------------------------------------- CL-02

@pytest.mark.req("FR-146")
def test_cl02_inbox_lists_the_blocker_of_a_failed_verification_with_its_reason_from_its_record(failing):
    made = failing
    run = made.to_evidence()
    (blocker,) = made.records("blocker")
    assert blocker.data["reason"]["code"] == "verification_failed"
    inbox = made.factory("inbox")
    line = next(line for line in inbox.out.splitlines() if line.startswith("blocker"))
    assert blocker.data["reason"]["text"] in line and "verification_failed" in line and run[-6:] in line
    assert f'factory decide {blocker.id} retry --note "<why>"' in line
    assert inbox.next == f'factory decide {blocker.id} retry --note "<why>"'
    (item,) = [i for i in made.factory("inbox", "--json").json["data"]["items"] if i["kind"] == "blocker"]
    assert item == {"kind": "blocker", "task": TASK, "run": run, "record": blocker.id,
                    "reason": f"verification_failed: {blocker.data['reason']['text']}",
                    "command": f'factory decide {blocker.id} retry --note "<why>"', "plan": None}


@pytest.mark.req("FR-146")
def test_cl02_inbox_lists_the_change_that_waits_for_approval_after_a_passed_verification(made):
    first = made.factory("inbox")
    assert [line.split()[:3] + [line.split()[3]] for line in first.out.splitlines()[2:4]] == [
        ["states", "to", "approve", TASK], ["states", "to", "approve", OTHER_TASK]]
    assert "no approval of the current states" in first.out and first.next == f"factory approve task {TASK}"
    run = made.to_evidence()
    evidence = made.records("evidence")[0].id
    inbox = made.factory("inbox")
    line = next(line for line in inbox.out.splitlines() if line.startswith("change to approve"))
    assert evidence in line and f"factory approve change {run}" in line
    assert inbox.next == f"factory approve change {run}"                 # what is nearest to its end comes first
    items = made.factory("inbox", "--json").json["data"]["items"]
    assert [(i["kind"], i["task"], i["run"]) for i in items] == [("approve_states", OTHER_TASK, None), ("approve_change", TASK, run)]

    made.factory("approve", "change", run)
    assert [i["kind"] for i in made.factory("inbox", "--json").json["data"]["items"]] == ["approve_states", "merge"]
    made.factory("merge", run)
    made.pull_main()
    made.factory("approve", "task", OTHER_TASK)
    last = made.factory("inbox")
    assert last.out == "Next: Nothing waits for you.\n" and last.code == 0     # said once (finding F6)


@pytest.mark.req("FR-146")
def test_cl02_inbox_lists_an_open_run_with_the_command_that_follows_it(made):
    made.factory("approve", "task", TASK)
    assert made.factory("run", TASK, "--no-wait").code == 0
    run = made.run_id()
    items = made.factory("inbox", "--json").json["data"]["items"]
    assert [(i["kind"], i["run"], i["command"]) for i in items if i["kind"] == "open_run"] == [("open_run", run, f"factory resume {run}")]


# ------------------------------------------------------------------- CL-03

@pytest.mark.req("FR-066")
def test_cl03_every_writing_subcommand_run_twice_writes_no_second_record_and_exits_0(made):
    def twice(*arguments, words):
        first = made.factory(*arguments)
        assert first.code == 0, first
        before, events, executions = made.ids(), list(made.github.events), made.adapter.executions(made.run_id()) if made.records("workorder") else 0
        pulls, verifications = len(made.github.pulls), list(made.github.verifications)
        second = made.factory(*arguments)
        assert second.code == 0 and re.search(words, second.out), second
        assert made.ids() == before                                       # no record
        assert [e for e in made.github.events[len(events):] if e[0] in ("merged", "closed", "comment")] == []   # no merge
        assert len(made.github.pulls) == pulls and made.github.verifications == verifications
        if made.records("workorder"):
            assert made.adapter.executions(made.run_id()) == executions <= 1       # no dispatch
        as_json = made.factory(*arguments, "--json").json
        assert as_json["outcome"] == "nothing_to_do" and made.ids() == before
        return second

    twice("approve", "task", TASK, words="exists already")
    twice("run", TASK, words="exists already.*nothing was started")
    run = made.run_id()
    assert twice("resume", run, words="nothing to follow, nothing was done").next == f"factory approve change {run}"
    twice("verify", run, words="nothing was done")
    twice("approve", "change", run, words="exists already")
    twice("merge", run, words="merged already.*nothing was merged")
    assert len(made.records("workorder")) == len(made.records("run")) == len(made.records("evidence")) == 1
    assert [e[0] for e in made.github.events].count("merged") == 1


@pytest.mark.req("FR-066")
def test_cl03_decision_and_rejection_run_twice_write_no_second_record(failing, tmp_path, monkeypatch, capsys):
    made = failing
    run = made.to_evidence()
    blocker = made.records("blocker")[0].id
    assert made.factory("decide", blocker, "retry", "--note", "Start once more.").code == 0
    before = made.ids()
    again = made.factory("decide", blocker[-6:], "retry", "--note", "Start once more.")
    assert again.code == 0 and "exists already; nothing was written" in again.out and made.ids() == before
    other = made.factory("decide", blocker, "abandon", "--note", "No.")          # a decision is not changed
    assert other.code == 1 and "has a decision already: retry" in other.text and made.ids() == before

    # the decision `retry` is the transition that makes a new start a new attempt, with a new identity
    made.github.verification = "passed"
    assert made.factory("run", TASK).code == 0
    second = made.run_id()
    assert second != run and len(made.records("workorder")) == 2
    assert made.factory("reject", second, "--reason", "Not wanted.").code == 0
    before = made.ids()
    again = made.factory("reject", second, "--reason", "Not wanted.")
    assert again.code == 0 and "exists already; nothing was written" in again.out and made.ids() == before
    assert [e[0] for e in made.github.events].count("closed") == 1


@pytest.mark.req("FR-066", "FR-067")
def test_cl03_run_twice_while_its_run_is_open_starts_no_second_agent(made):
    made.factory("approve", "task", TASK)
    first = made.factory("run", TASK, "--no-wait")
    run = made.run_id()
    assert first.code == 0 and first.next == f"factory resume {run}", first
    assert made.adapter.executions(run) == 1 and made.records("run") == []        # dispatched, and still open
    second = made.factory("run", TASK)
    assert second.code == 0 and "exists already (agent: open); nothing was started" in second.out, second
    assert second.next == f"factory resume {run}"
    assert len(made.records("workorder")) == 1 and made.adapter.executions(run) == 1
    assert made.factory("run", TASK, "--json").json["data"]["phase"] == "agent"
    assert made.factory("resume", run[-6:]).code == 0                             # and the open run is followed to its evidence
    assert len(made.records("evidence")) == 1 and made.adapter.executions(run) == 1


@pytest.mark.req("FR-030", "SR-008")
def test_approval_of_the_same_states_is_written_again_only_when_it_is_the_transition_the_owner_authorises(failing):
    """`approve task` twice writes one approval; after a decision `abandon` the same command writes a new one."""
    made = failing
    made.to_evidence()
    blocker = made.records("blocker")[0].id
    assert "exists already" in made.factory("approve", "task", TASK).out
    made.factory("decide", blocker, "abandon", "--note", "Not this way.")
    refused = made.factory("run", TASK)                                   # the run exists, and its task was abandoned
    assert refused.code == 0 and refused.next == f"factory approve task {TASK}", refused
    again = made.factory("approve", "task", TASK)
    assert again.code == 0 and "written in commit" in again.out
    assert len([r for r in made.records("approval")]) == 2
    made.github.verification = "passed"
    assert made.factory("run", TASK).code == 0 and len(made.records("workorder")) == 2     # a new attempt, with a new identity


# ------------------------------------------------------------------- CL-04

@pytest.mark.support
def test_cl04_each_exit_code_of_section_5_is_produced(made, tmp_path, monkeypatch):
    assert made.factory("inbox").code == 0                                         # done
    assert made.factory("approve", "task", TASK).code == 0
    assert made.factory("approve", "task", TASK).code == 0                         # nothing to do because it was done before
    refused = made.factory("run", OTHER_TASK)                                      # blocked by a rule of the factory
    assert refused.code == 1 and "REFUSED (not_approved)" in refused.out and "no approval of the current states" in refused.out
    assert refused.next == f"factory approve task {OTHER_TASK}"                    # what lifts the refusal

    for arguments in (["launch"], ["run"], ["decide", "BLK-20261125T235619Z-f8e271", "perhaps", "--note", "x"],
                      ["reject", "RUN-20261125T235619Z-f8e271"], ["resume", "RUN-20261125T235619Z-f8e271"],
                      ["resume", "f8e271"], ["resume", "not-a-run"], ["chain", "REQ-0009"], ["run", "TASK-1"],
                      ["merge", "owner"], ["shipped", "--before", "main", "--factory", "b" * 40]):
        wrong = made.factory(*arguments)
        assert wrong.code == 2 and wrong.out.startswith("Next: ") and wrong.err.startswith("usage: "), wrong
    assert "no run RUN-20261125T235619Z-f8e271 on the records branch" in made.factory("resume", "RUN-20261125T235619Z-f8e271").err

    monkeypatch.setenv("FACTORY_RECORDING_KEY", str(tmp_path / "no-such-key"))
    missing = made.factory("run", TASK)                                            # a key file missing
    assert missing.code == 3 and "does not exist" in missing.err and made.records("workorder") == []
    monkeypatch.setenv("FACTORY_RECORDING_KEY", str(made.project.factory))
    elsewhere = made.factory("inbox", "--project", tmp_path / "home")              # the project not set up
    assert elsewhere.code == 3 and "is not a Git repository" in elsewhere.err

    made.github.offline_only = True                                                # GitHub does not answer
    silent = made.factory("status")
    assert silent.code == 4 and "GitHub did not answer as expected" in silent.err, silent
    made.github.offline_only = False

    monkeypatch.setattr(seams, "sleep", lambda seconds: (_ for _ in ()).throw(KeyboardInterrupt()))
    stopped = made.factory("run", TASK)                                            # interrupted by the owner
    assert stopped.code == 130 and stopped.next == f"factory resume {made.run_id()}", stopped
    assert set(app.EXIT_CODES.values()) == {0, 1, 2, 3, 4, 130}


@pytest.mark.support
def test_cl04_tool_that_cannot_be_run_is_the_environment_and_an_answer_gh_cannot_read_is_the_platform(made, monkeypatch):
    def unreadable():
        raise factory.verification.GitHubError("gh api failed: HTTP 502")

    def missing():
        raise factory.verification.GitHubError("gh api could not be run: FileNotFoundError")

    monkeypatch.setattr(made.github, "pull_requests", unreadable)
    assert made.factory("status", "--json").json["outcome"] == "platform"
    monkeypatch.setattr(made.github, "pull_requests", missing)
    answer = made.factory("status", "--json")
    assert answer.code == 3 and answer.json["error"]["code"] == "tool_missing"
    assert answer.json["next"] == {"action": "install gh 2.102.0 or later, or name it with --gh or FACTORY_GH"}


# ------------------------------------------------------------------- CL-05

@pytest.mark.support
def test_cl05_run_interrupted_while_the_run_is_open_is_followed_by_resume_and_no_record_is_written_twice(made, monkeypatch):
    made.factory("approve", "task", TASK)

    def interrupt(seconds):
        raise KeyboardInterrupt

    monkeypatch.setattr(seams, "sleep", interrupt)
    stopped = made.factory("run", TASK)
    run = made.run_id()
    assert stopped.code == 130, stopped
    # after an interruption the command says what exists and prints the command that continues
    assert f"interrupted. The run {run} of {TASK} has its work order and no run record yet; no record is half written." in stopped.out
    assert stopped.next == f"factory resume {run}"
    assert len(made.records("workorder")) == 1 and made.records("run") == []

    monkeypatch.setattr(seams, "sleep", made.pause)
    resumed = made.factory("resume", run)
    assert resumed.code == 0 and resumed.next == f"factory approve change {run}", resumed
    kinds = [r.kind for r in made.records()]
    assert kinds == ["approval", "workorder", "stop", "run", "evidence"]           # each record once; the interruption (ADR-0024)
    assert made.records("run")[0].id == run and made.adapter.executions(run) == 1  # the agent ran once
    assert f"work order {made.records('workorder')[0].id} written" not in resumed.out


@pytest.mark.support
def test_cl05_interrupted_as_json_names_the_run_and_the_command_that_continues(made, monkeypatch):
    made.factory("approve", "task", TASK)
    monkeypatch.setattr(seams, "sleep", lambda seconds: (_ for _ in ()).throw(KeyboardInterrupt()))
    stopped = made.factory("run", TASK, "--json")
    run = made.run_id()
    assert stopped.code == 130
    assert stopped.json == {"schema": "factory/cli/1", "command": "run", "outcome": "interrupted", "data": {"run": run, "task": TASK},
                            "next": {"command": f"factory resume {run}"},
                            "error": {"code": "interrupted", "text": stopped.json["error"]["text"]}}
    assert "dispatched once" in stopped.err and "interrupted. The run" in stopped.err     # progress and hints: standard error


# ------------------------------------------------------------------- CL-06

KEY_COMMANDS = {
    "approve task": ["approve", "task", TASK], "approve change": ["approve", "change", "RUN-20261126T224700Z-eac8f1"],
    "reject": ["reject", "eac8f1", "--reason", "Not wanted."], "decide": ["decide", "BLK-20261125T235619Z-f8e271", "retry", "--note", "x"],
    "run": ["run", TASK], "resume": ["resume", "eac8f1"], "verify": ["verify", "RUN-20261126T224700Z-eac8f1"],
    "merge": ["merge", "eac8f1"], "merge owner": ["merge", "owner", "owner/new-task"],
    "session open": ["session", "open"], "session close": ["session", "close"],
    "init": ["init"],                                                     # guarded without --dry-run (ADR-0014, SR-048)
    "intent": ["intent", "TASK-0003", "Report the force of every member."],
}


def git(folder, *args):
    done = subprocess.run(["git", "-C", str(folder), "-c", "user.name=test", "-c", "user.email=test@example.invalid",
                           "-c", "commit.gpgsign=false", "-c", "core.autocrlf=false", *args], capture_output=True, text=True)
    assert done.returncode == 0, done.stderr
    return done.stdout.strip()


@pytest.fixture
def checkout(tmp_path):
    """A repository that looks like a clean checkout of main of the factory."""
    folder = tmp_path / "factory"
    (folder / "src" / "factory").mkdir(parents=True)
    (folder / "src" / "factory" / "__init__.py").write_bytes(b"")
    (folder / ".gitignore").write_bytes(b"__pycache__/\n")
    git(tmp_path, "init", "-q", "-b", "main", str(folder))
    git(folder, "add", "-A")
    git(folder, "commit", "-q", "-m", "the released state")
    return folder


def nothing_is_read(monkeypatch):
    """From now on a record that is read, and a question to GitHub, fail the test."""
    def read(*args, **kwargs):
        raise AssertionError("a record was read before the guard had passed")

    def asked(*args, **kwargs):
        raise AssertionError("GitHub was asked before the guard had passed")

    monkeypatch.setattr(factory.records_branch.RecordsBranch, "read_records", read)
    monkeypatch.setattr(factory.verification, "GhCli", asked)


@pytest.mark.req("SR-006")
@pytest.mark.parametrize("name", sorted(KEY_COMMANDS))
@pytest.mark.parametrize("state", ["a work branch", "uncommitted changes"])
def test_cl06_subcommand_with_a_key_stops_with_exit_3_before_it_reads_a_record(name, state, checkout, tmp_path, monkeypatch, capsys):
    if state == "a work branch":
        git(checkout, "checkout", "-q", "-b", "wp/12-command-line")
    else:
        (checkout / "src" / "factory" / "__init__.py").write_bytes(b"CHANGED = True\n")
    monkeypatch.setattr(guard, "FACTORY", checkout)
    monkeypatch.setattr(seams, "stdin_is_terminal", lambda: True)
    monkeypatch.setenv("FACTORY_HUMAN_KEY", str(tmp_path / "human"))
    monkeypatch.setenv("FACTORY_RECORDING_KEY", str(tmp_path / "recording"))
    monkeypatch.setenv("USERPROFILE", str(tmp_path))
    monkeypatch.chdir(tmp_path)                                  # not a repository: a command that went on would say so
    nothing_is_read(monkeypatch)
    for more in ([], ["--json"]):
        code = app.main(KEY_COMMANDS[name] + more)
        shown = capsys.readouterr()
        assert code == 3, shown
        says = "not on main" if state == "a work branch" else "not committed"
        if more:
            answer = json.loads(shown.out)
            check_json(answer)
            assert answer["outcome"] == "environment" and answer["error"]["code"] == "checkout_not_released"
            assert says in answer["error"]["text"] and "action" in answer["next"]
        else:
            first, then = shown.out.splitlines()[:2]              # the project is named, and no record of it was read
            assert first.startswith("project: ") and then.startswith("Next: bring the factory checkout")
            assert says in shown.err and "Nothing was done" in shown.err


@pytest.mark.req("SR-006")
def test_cl06_the_guard_is_the_one_of_tools_owner_and_reading_subcommands_do_not_ask_it(checkout, made, monkeypatch):
    """The guard is reused, not rewritten: `factory` asks the functions of tools/owner/common.py."""
    sys.path.insert(0, str(OWNER))
    import common
    assert REAL_GUARD(ROOT) == (common.checkout_problem(ROOT) or common.package_problem(ROOT))
    assert "takes the package factory from" in REAL_GUARD(checkout)             # clean and on main, but another folder
    git(checkout, "checkout", "-q", "--detach", "HEAD")
    assert "detached HEAD" in REAL_GUARD(checkout)
    text = (ROOT / "src" / "factory" / "application" / "guard.py").read_text(encoding="utf-8")
    assert "symbolic-ref" not in text and "status" not in text.replace("'git status')", "")     # no second copy of the check

    monkeypatch.setattr(guard, "problem", lambda folder=None: "it is on the branch 'wp/12-command-line', not on main")
    for arguments in (["inbox"], ["status"], ["chain", "REQ-0001"], ["use"]):       # they take no key
        assert made.factory(*arguments).code == 0
    doctor = made.factory("doctor")                                                 # it reports the checkout, and refuses nothing itself
    assert doctor.code == 3 and re.search(r"factory checkout clean on main\s+MISSING\s+it is on the branch", doctor.out)


# ------------------------------------------------------------------- CL-07

@pytest.mark.req("FR-030", "FR-033")
def test_cl07_every_subcommand_with_the_human_key_prints_what_it_signs_before_the_passphrase_is_asked(
        tmp_path, monkeypatch, capsys):
    """The passphrase is asked for by ssh-keygen when the record is signed, inside `write_record`."""
    made = CliProject(tmp_path, monkeypatch, capsys, verification="failed")
    shown_before, write = [], factory.records_branch.RecordsBranch.write_record

    def signing(self, record, path, key):
        if Path(key) == made.project.human:
            shown_before.append((path, capsys.readouterr().out))
        return write(self, record, path, key)

    monkeypatch.setattr(factory.records_branch.RecordsBranch, "write_record", signing)

    assert made.factory("approve", "task", TASK).code == 0
    path, text = shown_before.pop()
    states = made.records("approval")[0].data["covers"]
    assert path.startswith("approvals/states/") and "signs: approval of the states of TASK-0001" in text
    assert "as owner@role-human" in text
    for cover in states:                                                  # the states with their hashes
        assert f"approves: {cover['kind']} {cover['ref']} {cover['state']}" in text

    made.factory("run", TASK)
    blocker = made.records("blocker")[0]
    assert made.factory("decide", blocker.id, "retry", "--note", "Start once more.").code == 0
    path, text = shown_before.pop()
    assert path.startswith("decisions/") and f"signs: the decision retry on the blocker {blocker.id}" in text
    assert blocker.data["reason"]["text"] in text and "reason: Start once more." in text

    made.github.verification = "passed"
    made.factory("run", TASK)
    run, record, evidence = made.run_id(), made.records("run")[-1].data, made.records("evidence")[0].id
    assert made.factory("approve", "change", run).code == 0
    path, text = shown_before.pop()
    assert path.startswith("approvals/changes/") and f"signs: approval of the change of {run}" in text
    assert f"approves: change {TASK} commit {record['implementation_commit']} evidence {evidence}" in text   # head commit and evidence

    made.factory("approve", "task", OTHER_TASK)
    shown_before.clear()
    made.factory("merge", run)
    made.pull_main()
    made.factory("approve", "task", OTHER_TASK)
    shown_before.clear()
    made.factory("run", OTHER_TASK)
    other, head = made.run_id(), made.records("run")[-1].data["implementation_commit"]
    assert made.factory("reject", other, "--reason", "Not wanted.").code == 0
    path, text = shown_before.pop()
    assert path.startswith("rejections/changes/") and f"signs: rejection of the change of {other}" in text
    assert f"rejects: change {OTHER_TASK} commit {head}" in text and "reason: Not wanted." in text
    assert shown_before == []                                             # nothing else was signed with the human key


@pytest.mark.req("SR-006")
def test_cl07_only_the_four_subcommands_of_the_table_take_the_human_key_and_no_option_signs_without_showing():
    parser = app.build_parser()
    # the commands and their operations; the modules that came to the application from beside the commands are left out, as before
    beside = {"activity", "config", "errors", "guard", "init_run", "key_agent", "plan_run", "portfolio", "registry", "scrub", "views",
              "workflow"}
    text = "".join(path.read_text(encoding="utf-8") for folder in ("cli/commands", "application")
                   for path in sorted((ROOT / "src" / "factory" / folder).glob("*.py")) if path.stem not in beside)
    with_human = re.findall(r'def (\w+)\(context: Context[^)]*\) -> Result:\n    """[^\n]*\n    '
                            r'key(?:, in_session)? = (?:None if session_only else )?_(?:with_key\(context, "human"\)|approving_key\(context, session_only\)'
                            r'|rejecting_key\(context, run, reason, session_only\))', text)
    # `approve change` signs with the session key instead while a session is open (RC-005); `_approving_key` says which.
    # `reject` checks the reason, then signs with the session key with --session (RC-005, O-8 as corrected); `_rejecting_key` does both
    # `approve plan` signs the approval of a plan of several tasks with the human key (RC-015, proposed)
    assert sorted(with_human) == ["approve_change_command", "approve_plan", "approve_task", "decide", "reject", "session_open"]
    options = {action.dest for sub in _leaves(parser) for action in sub._actions}
    assert not {"yes", "force", "quiet", "no_show", "batch", "passphrase"} & options
    assert "ssh-add" not in text and "SSH_AUTH_SOCK" not in text and "passphrase" not in text.replace("the passphrase", "")


def _leaves(parser):
    for action in parser._actions:
        if hasattr(action, "choices") and isinstance(action.choices, dict):
            for sub in action.choices.values():
                yield from _leaves(sub)
            return
    yield parser


# ------------------------------------------------------------------- CL-08

READING = (["doctor"], ["inbox"], ["status"], ["status", "--all"], ["chain", "REQ-0001"], ["overview"], ["look"], ["use"], ["roles"], ["session", "status"],
           ["projects", "add", "."], ["projects", "list"], ["portfolio"], ["projects", "remove", "trusscalc"])


@pytest.mark.support
def test_cl08_json_of_every_reading_subcommand_validates_against_its_schema(made, monkeypatch):
    monkeypatch.setattr(seams, "tool_version", lambda executable, *arguments: "gh version 2.102.0 (2026-01-01)")
    made.to_evidence()
    for arguments in READING:
        answer = made.factory(*arguments, "--json")
        made_json = answer.json                                          # one object, checked against both schemas
        assert answer.code == 0 and made_json["outcome"] == "done" and made_json["error"] is None, answer
        assert " ".join(arguments).startswith(made_json["command"]) and made_json["data"], answer
        assert answer.err == ""
    status = made.factory("status", "--json").json["data"]
    (row,) = status["runs"]
    assert status["total"] == 1 and row["run"] == made.run_id() and row["task"] == TASK       # identifiers in full
    assert row["evidence"] == f"{made.records('evidence')[0].id} passed" and row["verify-trusted"] == "success"
    assert len(row["head"]) == 40 and row["pr"] == "7" and row["state"] == "open"
    doctor = made.factory("doctor", "--json").json["data"]
    assert [c["name"] for c in doctor["checks"]] == [
        "git", "gh", "gitleaks", "factory checkout clean on main", "human key present (not read)",
        "recording key present (not read)", "FACTORY_ASSISTANT_API_KEY (value not read)", "ANTHROPIC_API_KEY not set",
        "no key in an ssh-agent", "login of gh on GitHub", "project", "shipped files", "rules of the project (github-and-ci.md, 8.3)",
        "local main is the one of origin (github-and-ci.md, 8.5)"]
    assert doctor["failed"] == 0


# ---------------------------------------------------------------- overview

def waiting(kind, record=None, usable=True):
    return {"kind": kind, "task": TASK, "run": None, "record": record, "reason": f"reason of {kind}",
            "command": "factory …" if usable else None}


@pytest.mark.req("FR-147")
@pytest.mark.parametrize("items, unreadable, status, rule, records", [
    ([], [], "ok", "nothing_waits", []),
    ([waiting("open_run", "WO-1")], [], "attention", "run_in_progress", ["WO-1"]),
    ([waiting("open_run", "WO-1"), waiting("approve_change", "EV-1"), waiting("merge", "APR-1")], [],
     "attention", "decision_waiting", ["EV-1", "APR-1"]),
    ([waiting("approve_states")], ["REQ-0002 cannot be read"], "unknown", "states_unreadable", []),
    ([waiting("approve_states", usable=False), waiting("approve_change", "EV-1")], [], "unknown", "states_unreadable", []),
    ([waiting("approve_change", "EV-1"), waiting("blocker", "BLK-1"), waiting("blocker", "BLK-2")], ["REQ-0002 cannot be read"],
     "blocked", "blocker_open", ["BLK-1", "BLK-2"]),
])
def test_overview_light_is_the_first_rule_of_section_4_2_that_holds_with_its_reason_and_records(
        items, unreadable, status, rule, records):
    light = overview_view.light(items, unreadable)
    assert (light["status"], light["rule"], light["records"]) == (status, rule, records)
    assert light["text"] and ("(and 1 more)" in light["text"]) == (len(records) == 2)


@pytest.mark.req("FR-147")
def test_overview_shows_requirements_tasks_runs_and_what_waits_without_github_without_a_key_and_writes_nothing(made, monkeypatch):
    before = made.factory("overview", "--json").json["data"]
    assert before["light"]["rule"] == "decision_waiting" and before["runs"] == [] and before["run_counts"]["total"] == 0
    assert before["frame"]["project"] and before["requirements"][0]["tasks"][0] == {
        "id": TASK, "status": "not approved", "runs": 0, "latest_run": None, "plan": None, "last_stop": None,
        "next": {"code": "approve_states", "text": before["waiting"][0]["reason"], "command": before["waiting"][0]["command"], "who": "owner"}}
    run = made.to_evidence()
    evidence = made.records("evidence")[0].id
    records_head = made.project.git("rev-parse", "refs/heads/factory-records")

    def no_github(*arguments):
        raise AssertionError("overview asked for GitHub")

    monkeypatch.setattr(factory.verification, "GhCli", no_github)
    monkeypatch.delenv("FACTORY_HUMAN_KEY")
    monkeypatch.delenv("FACTORY_RECORDING_KEY")
    answer = made.factory("overview", "--json")
    data = answer.json["data"]
    assert answer.code == 0 and data["light"] == {
        "status": "attention", "rule": "decision_waiting", "records": [evidence], "text": data["waiting"][0]["reason"] + " (and 1 more)"}
    task = next(t for r in data["requirements"] for t in r["tasks"] if t["id"] == TASK)
    assert task["next"]["code"] == "approve_change"
    assert {**task, "next": None} == {"id": TASK, "status": "verified", "runs": 1, "latest_run": run, "plan": None, "next": None, "last_stop": None}
    (shown,) = data["runs"]
    assert shown["run"] == run and shown["evidence"][0]["id"] == evidence and shown["evidence"][0]["result"] == "passed"
    assert shown["phase"] == "ready_for_review" and data["run_counts"] == {"total": 1, "open": 0, "merged": 0}
    assert data["last_activity"]["record"] == evidence and data["repository"] is None and len(data["needs_github"]) == 2
    assert data["waiting"] == made.factory("inbox", "--json").json["data"]["items"]
    assert [(e["rule"], e["status"], e["record"]) for e in data["exceptions"]] == [
        ("decision_waiting", "attention", None), ("decision_waiting", "attention", evidence)]
    assert data["exceptions"][0]["command"] == data["waiting"][0]["command"]
    head, reason = shown["implementation_commit"], data["waiting"][1]["reason"]
    assert head[:7] in reason and head[:8] not in reason                                 # no long hash in a reason
    text = made.factory("overview").out
    assert "attention  (decision_waiting)" in text and "only GitHub knows it" in text
    assert made.project.git("rev-parse", "refs/heads/factory-records") == records_head


@pytest.mark.req("FR-147")
@pytest.mark.req("FR-147")
def test_a_reason_names_a_commit_by_seven_characters_and_a_state_by_twelve():
    text = views.brief(f"the change {'a1' * 20} has the state sha256:{'0f' * 32}, not sha256:{'9' * 64}; RUN-20261203T214738Z-76a60b")
    assert text == "the change a1a1a1a has the state sha256:0f0f0f0f0f0f…, not sha256:999999999999…; RUN-20261203T214738Z-76a60b"


@pytest.mark.req("FR-147")
def test_overview_is_blocked_by_an_open_blocker_and_names_its_record(failing):
    failing.to_evidence()
    blocker = failing.records("blocker")[0].id
    light = failing.factory("overview", "--json").json["data"]["light"]
    assert light["status"] == "blocked" and light["rule"] == "blocker_open" and light["records"] == [blocker]


@pytest.mark.support
def test_cl08_shipped_as_json_validates_and_fails_with_exit_1_when_a_check_does_not_hold(made):
    answer = made.factory("shipped", "--before", made.project.main, "--factory", "f" * 40, "--factory-repo", ROOT, "--json")
    data = answer.json["data"]
    assert answer.code == 1 and answer.json["outcome"] == "refused" and answer.json["error"]["code"] == "shipped_check_failed"
    assert len(data["checks"]) == 5 and not data["checks"][0]["ok"]
    text = made.factory("shipped", "--before", made.project.main, "--factory", "f" * 40, "--factory-repo", ROOT)
    assert "FAILED   the default branch is exactly one commit ahead of the head before" in text.out
    assert text.next.startswith("repair: the default branch is exactly one commit ahead")


@pytest.mark.support
def test_cl08_plain_and_a_pipe_give_no_colour_codes_and_a_terminal_gives_colour_and_frames(made, monkeypatch):
    made.to_evidence()
    for arguments in READING[1:]:
        assert COLOUR not in made.factory(*arguments).text                 # the output of the tests is a pipe
    made.in_a_terminal()
    for arguments in READING[1:]:
        fancy = made.factory(*arguments)
        assert COLOUR in fancy.out, fancy
        plain = made.factory(*arguments, "--plain")
        assert COLOUR not in plain.text and not set("╭┌│─") & set(plain.text), plain
    framed = made.factory("inbox").out                                       # rounded, or square on an old console
    assert ("╭" in framed or "┌" in framed) and "│" in framed
    assert "\x1b[32m" in made.factory("chain", "REQ-0001").out               # green for passed and completed
    monkeypatch.setenv("NO_COLOR", "1")
    assert COLOUR not in made.factory("inbox").text
    monkeypatch.delenv("NO_COLOR")
    # the same content in both forms: every word of the plain form is in the form of a terminal
    plain, fancy = made.factory("chain", "REQ-0001", "--plain").out, made.factory("chain", "REQ-0001").out
    clean = re.sub(r"\x1b\[[0-9;]*m", "", fancy)
    for word in re.findall(r"[A-Z]+-[\w-]+|sha256:\w+", plain):
        assert word in clean, word
    # a run that is followed in a terminal: the phases are still lines of their own
    made.factory("approve", "task", OTHER_TASK)
    followed = made.factory("run", OTHER_TASK, "--plain")
    assert followed.code == 0 and COLOUR not in followed.text and f"{made.run_id()}  verifying" in followed.out


@pytest.mark.support
def test_cl08_waiting_line_names_run_phase_time_and_limit_and_is_drawn_in_place_only_in_a_terminal(made):
    made.factory("approve", "task", TASK)
    made.in_a_terminal()
    followed = made.factory("run", TASK)
    run = made.run_id()
    clean = re.sub(r"\x1b\[[0-9;?]*[a-zA-Z]", "", followed.out)
    for phase in ("running", "collecting", "verifying"):
        assert re.search(rf"{run}  {phase}  \(after \d+:\d\d, time limit 20 min\)", clean), (phase, clean)
    assert followed.code == 0 and COLOUR in followed.out
    line = output.Waiting(output.Output(plain=True), run, 20)
    line.phase = "running"
    assert re.fullmatch(rf"{run}  running  \d+:\d\d of 20 min", line.__rich__().plain)       # run, phase, time, limit


# ------------------------------------------------------------------- CL-09

TOKENS = ("sk-ant-oat01-" + "A1b2C3d4" * 6, "ghp_" + "a1B2c3D4" * 5, "github_pat_" + "11ABCDEFG0" * 4)
KEY_HEAD = "-----BEGIN OPENSSH PRIVATE KEY-----"
MODEL_TEXT = "TEXT-OF-THE-MODEL: I changed the file as asked."


@pytest.mark.req("SR-001")
def test_cl09_no_output_contains_a_token_prefix_a_private_key_header_or_the_text_of_a_model_result(tmp_path, monkeypatch, capsys):
    """Recorded results of the agent, with such text put into them, are the input."""
    from helpers import fake_platform

    for name in ("success", "max_turns"):
        monkeypatch.setitem(fake_platform.RESULTS[name], "result", f"{MODEL_TEXT} {TOKENS[0]} {TOKENS[1]}\n{KEY_HEAD}\nb3BlbnNzaA==\n")
    made = CliProject(tmp_path, monkeypatch, capsys, platform=True)
    shown = [made.factory("approve", "task", TASK), made.factory("run", TASK)]
    run = made.run_id()
    assert shown[-1].code == 0 and made.platform.executions(run) == 1, shown[-1]
    made.factory("approve", "task", OTHER_TASK)
    made.platform.default_scenario = "max_turns"                               # a run that fails, with its blocker
    shown += [made.factory(*arguments, *form) for form in ([], ["--json"]) for arguments in (
        ["inbox"], ["status", "--all"], ["chain", "REQ-0001"], ["use"], ["doctor"], ["resume", run], ["verify", run])]
    # what GitHub answers is passed on to the owner; a token in it is not
    made.github.merge_error = f"remote: the token {TOKENS[1]} was rejected; {TOKENS[2]} {KEY_HEAD} b3BlbnNzaA== -----END OPENSSH PRIVATE KEY-----"
    shown += [made.factory("approve", "change", run), made.factory("merge", run), made.factory("merge", run, "--json")]
    assert shown[-2].code == 1 and "GitHub refused the merge" in shown[-2].out and "[removed: has the form of a secret]" in shown[-2].out
    made.in_a_terminal()
    shown += [made.factory("inbox"), made.factory("chain", "REQ-0001"), made.factory("merge", run)]
    for answer in shown:
        for forbidden in ("sk-ant", "oat01", "ghp_", "github_pat_", "PRIVATE KEY", "b3BlbnNzaA", "TEXT-OF-THE-MODEL", "I changed the file"):
            assert forbidden not in answer.text, (forbidden, answer)
    # the keys are paths only: no command reads a private key file
    for key in (made.project.human, made.project.factory):
        body = key.read_text(encoding="utf-8").splitlines()[1]
        assert all(body not in answer.text for answer in shown)


@pytest.mark.req("SR-001")
def test_cl09_text_with_the_form_of_a_secret_is_replaced_in_every_form_of_the_output():
    for secret in (*TOKENS, "gho_" + "x" * 30, f"{KEY_HEAD}\nAAAA\n-----END OPENSSH PRIVATE KEY-----"):
        assert output.scrub(f"before {secret} after") == "before [removed: has the form of a secret] after"
        assert output.scrubbed({"error": {"text": [f"x {secret}"]}}) == {"error": {"text": ["x [removed: has the form of a secret]"]}}
    kept = "RUN-20261129T082811Z-bba8f9 sha256:" + "a" * 64 + " CRED-trusscalc-1 task-branch"
    assert output.scrub(kept) == kept                                           # identifiers and states are not secrets


# ------------------------------------------------------------------- CL-10

@pytest.mark.support
def test_cl10_shortened_identifier_that_matches_two_records_is_refused_with_exit_2_and_lists_both(made):
    first = fixture("workorder.yaml")
    second = first.replace(b"WO-20261124T201503Z-3f9a0c", b"WO-20261124T201504Z-4a0b1d").replace(
        b"RUN-20261124T201503Z-3f9a0c", b"RUN-20261124T201504Z-3f9a0c")
    made.project.commit("factory-records", {"workorders/WO-20261124T201503Z-3f9a0c.yaml": first}, key=made.project.factory)
    made.project.commit("factory-records", {"workorders/WO-20261124T201504Z-4a0b1d.yaml": second}, key=made.project.factory)
    both = ("RUN-20261124T201503Z-3f9a0c", "RUN-20261124T201504Z-3f9a0c")
    for arguments in (["resume", "3f9a0c"], ["verify", "3f9a0c"], ["merge", "3f9a0c"], ["approve", "change", "3f9a0c"],
                      ["reject", "3f9a0c", "--reason", "x"]):
        answer = made.factory(*arguments)
        assert answer.code == 2 and f"3f9a0c matches 2 runs: {both[0]}, {both[1]}" in answer.err, answer
    answer = made.factory("resume", "3f9a0c", "--json")
    assert answer.json["error"]["code"] == "identifier_ambiguous" and all(run in answer.json["error"]["text"] for run in both)
    assert commands.resolve(both[1], "RUN", both) == both[1]                    # the whole identifier names one
    with pytest.raises(Usage, match="no blocker abcdef"):
        commands.resolve("abcdef", "BLK", [])
    assert len(made.records("workorder")) == 2 and made.records("run") == []    # nothing was started or written


# ------------------------------------------------------------------- CL-11

@pytest.mark.support
def test_cl11_run_interrupted_right_after_the_dispatch_is_found_by_resume_which_starts_no_second_agent(tmp_path, monkeypatch, capsys):
    made = CliProject(tmp_path, monkeypatch, capsys, platform=True)
    made.factory("approve", "task", TASK)
    dispatch = made.platform.dispatch

    def dispatch_and_interrupt(inputs):
        dispatch(inputs)                                       # GitHub has the run; the answer never reaches the command
        raise KeyboardInterrupt

    made.platform.dispatch = dispatch_and_interrupt
    stopped = made.factory("run", TASK)
    run = made.run_id()
    assert stopped.code == 130 and stopped.next == f"factory resume {run}", stopped
    assert len(made.platform.dispatches) == 1 and made.records("run") == []
    made.platform.dispatch = dispatch

    resumed = made.factory("resume", run)
    assert resumed.code == 0 and resumed.next == f"factory approve change {run}", resumed
    assert len(made.platform.dispatches) == 1                                   # found by its name, not dispatched again
    assert len(made.platform.platform_runs(run)) == 1 and made.platform.executions(run) == 1
    assert [r.kind for r in made.records()] == ["approval", "workorder", "stop", "run", "evidence"]
    assert made.records("run")[0].data["provenance"]["credential"] == "CRED-trusscalc-1"


# ------------------------------------------------------------------- CL-12

@pytest.mark.support
def test_cl12_with_json_standard_output_is_one_valid_object_in_every_case(failing, tmp_path, monkeypatch):
    made = failing
    cases = [
        (["inbox"], 0, "done"), (["approve", "task", TASK], 0, "done"), (["approve", "task", TASK], 0, "nothing_to_do"),
        (["run", OTHER_TASK], 1, "refused"), (["run", TASK], 1, "refused"),                      # the second ends with a blocker
        (["launch"], 2, "usage"), (["resume"], 2, "usage"), (["resume", "abcdef"], 2, "usage"),
        (["chain", "REQ-0001", "--project", tmp_path / "home"], 3, "environment"),
    ]
    for arguments, code, outcome in cases:
        answer = made.factory(*arguments, "--json")
        assert (answer.code, answer.json["outcome"]) == (code, outcome), answer
        assert (answer.json["error"] is None) == (code == 0) and answer.out.count("\n") == 1
        if code:
            assert answer.json["next"] is not None and answer.json["error"]["text"]
    run, blocker = made.run_id(), made.records("blocker")[0]
    ended = made.factory("resume", run, "--json")                                # the run that reached its blocker
    assert ended.json["data"]["blocker"] == blocker.id and ended.json["data"]["phase"] == "needs_decision"
    assert ended.json["next"] == {"command": f'factory decide {blocker.id} retry --note "<why>"'}
    made.github.offline_only = True
    silent = made.factory("status", "--json")
    assert (silent.code, silent.json["outcome"], silent.json["data"]) == (4, "platform", {})
    made.github.offline_only = False
    # progress and hints go to standard error, and standard output stays one object
    made.factory("decide", blocker.id, "retry", "--note", "Once more.")
    made.github.verification = "passed"
    followed = made.factory("run", TASK, "--json")
    assert followed.code == 0 and followed.json["outcome"] == "done", followed
    assert "dispatched once" in followed.err and "verifying" in followed.err and "dispatched" not in followed.out
    data = followed.json["data"]
    assert data["evidence"] == made.records("evidence")[0].id and data["phase"] == "ready_for_review"
    assert [step["action"] for step in data["steps"]][-1] == "evidence written: passed"
    assert followed.json["next"] == {"command": f"factory approve change {data['run']}"}       # identifiers always in full


@pytest.mark.req("SR-006")
@pytest.mark.parametrize("form", [[], ["--json"]], ids=["text", "json"])
def test_cl12_subcommand_with_the_human_key_and_no_terminal_on_standard_input_signs_nothing_and_exits_3(made, monkeypatch, form):
    run = made.to_evidence()
    monkeypatch.setattr(seams, "stdin_is_terminal", REAL_TERMINAL)          # the tests have no terminal on standard input
    assert REAL_TERMINAL() is False
    signed = []
    monkeypatch.setattr(factory.records_branch.RecordsBranch, "write_record",
                        lambda self, record, path, key: signed.append(path))
    before = made.ids()
    for arguments in (["approve", "task", OTHER_TASK], ["approve", "change", run], ["reject", run, "--reason", "No."],
                      ["decide", "BLK-20261125T235619Z-f8e271", "retry", "--note", "x"]):
        answer = made.factory(*arguments, *form)
        assert answer.code == 3, answer
        if form:
            assert answer.json["outcome"] == "environment" and answer.json["error"]["code"] == "no_terminal"
        else:
            assert "signs only with a terminal on standard input" in answer.err and "signs:" not in answer.text
            assert answer.next == "run this command yourself, in a terminal"
    assert signed == [] and made.ids() == before and made.github.events == []
    assert made.factory("resume", run, *form).code == 0                         # a subcommand with the recording key needs none


# ------------------------------------------------------------------- CL-13

@pytest.mark.support
def test_cl13_resume_of_a_run_whose_verification_is_running_follows_it_to_its_evidence_without_a_second_run(
        tmp_path, monkeypatch, capsys):
    made = CliProject(tmp_path, monkeypatch, capsys, looks=3)
    made.factory("approve", "task", TASK)

    def interrupt_while_verifying(seconds):
        if made.github.verifications:                           # the pull request is open and verify-trusted runs
            raise KeyboardInterrupt
        made.pause(seconds)

    monkeypatch.setattr(seams, "sleep", interrupt_while_verifying)
    stopped = made.factory("run", TASK)
    run = made.run_id()
    assert stopped.code == 130 and f"The run {run} of {TASK} has its run record" in stopped.out, stopped
    assert stopped.next == f"factory resume {run}" and made.records("evidence") == []
    assert made.github.verifications == [7] and made.factory("inbox", "--json").json["data"]["items"][-1]["kind"] == "open_run"

    monkeypatch.setattr(seams, "sleep", made.pause)
    executions = made.adapter.executions(run)
    resumed = made.factory("resume", run)
    assert resumed.code == 0 and resumed.next == f"factory approve change {run}", resumed
    assert f"{run}  verifying" in resumed.out and "running" not in resumed.out          # it went on in the verification phase
    assert made.github.verifications == [7] and len(made.github.runs) == 1               # no second verification run
    assert made.github.calls.count("create_pull_request") == 1 and len(made.github.pulls) == 1
    assert made.adapter.executions(run) == executions == 1                               # and no second agent
    assert [r.kind for r in made.records()] == ["approval", "workorder", "run", "stop", "evidence"]

    # `verify` is `resume` limited to the verification phase
    made.factory("approve", "task", OTHER_TASK)
    assert made.factory("run", OTHER_TASK, "--no-wait").code == 0
    other = made.run_id()
    early = made.factory("verify", other)
    assert early.code == 1 and "has no run record yet; there is nothing to verify" in early.out and early.next == f"factory resume {other}"


# ---------------------------------------------------------- the rest of section 5

@pytest.mark.req("FR-066")
def test_blocked_run_exits_1_names_the_rule_and_the_next_command_and_a_refused_merge_says_what_lifts_it(failing):
    made = failing
    made.factory("approve", "task", TASK)
    ran = made.factory("run", TASK)
    blocker = made.records("blocker")[0]
    assert ran.code == 1 and f"blocker {blocker.id} written: verification_failed" in ran.out, ran
    assert blocker.data["reason"]["text"] in ran.out and ran.next == f'factory decide {blocker.id} retry --note "<why>"'
    made.factory("decide", blocker.id, "retry", "--note", "Once more.")
    made.github.verification = "passed"
    made.factory("run", TASK)
    run = made.run_id()
    early = made.factory("merge", run)                                    # approved by nobody
    assert early.code == 1 and "nothing merged: a condition for the merge does not hold" in early.out, early
    assert "REFUSED (merge_refused)" in early.out and [e for e in made.github.events if e[0] == "merged"] == []
    assert early.next.startswith("wait until verify-trusted and approval-gate are green") or early.next == "factory status"
    made.factory("approve", "change", run)
    made.project.commit("main", {"README.md": b"moved\n"})                # the default branch moves before the merge
    made.project.git("push", "--quiet", "origin", "refs/heads/main:refs/heads/main")
    moved = made.factory("merge", run)
    base_moved = made.records("blocker")[-1]
    assert moved.code == 1 and base_moved.data["reason"]["code"] == "base_moved" and "blocker written: base_moved" in moved.out
    assert moved.next == f'factory decide {base_moved.id} retry --note "<why>"'
    again = made.factory("merge", run, "--json")                          # the second writes no second blocker
    assert again.code == 1 and len(made.records("blocker")) == 2 and again.json["next"] == {
        "command": f'factory decide {base_moved.id} retry --note "<why>"'}


@pytest.mark.support
def test_next_names_the_project_when_the_owner_named_it_and_configuration_is_option_then_variable_then_file(
        made, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    repo = str(made.project.repo)
    named = made.factory("inbox", "--project", repo)
    assert named.code == 0 and named.next == f'factory approve task {TASK} --project "{repo}"'
    monkeypatch.setenv("FACTORY_PROJECT", repo)
    assert made.factory("inbox").next == f"factory approve task {TASK}"

    home = tmp_path / "home" / ".factory"
    home.mkdir(parents=True)
    (home / "config.toml").write_text('project = "from-the-file"\nhuman_key = "file-human"\ngh = "file-gh"\n', encoding="utf-8")
    monkeypatch.delenv("FACTORY_PROJECT")
    monkeypatch.delenv("FACTORY_HUMAN_KEY")
    monkeypatch.setenv("FACTORY_RECORDING_KEY", "variable-recording")
    parser = app.build_parser()
    found = config.load(parser.parse_args(["inbox"]))
    assert (str(found.project), found.human_key, found.recording_key, found.gh) == (
        "from-the-file", "file-human", "variable-recording", "file-gh")
    found = config.load(parser.parse_args(["inbox", "--project", "option", "--recording-key", "option-recording", "--gh", "x"]))
    assert (str(found.project), found.recording_key, found.gh) == ("option", "option-recording", "x")
    assert config.load(parser.parse_args(["--project", "before", "inbox"])).project == Path("before")   # before or after the subcommand
    (home / "config.toml").write_text('token = "anything"\n', encoding="utf-8")        # paths only
    refused = made.factory("inbox", "--project", repo)
    assert refused.code == 3 and "it holds only the paths" in refused.err
    (home / "config.toml").write_text("project = [", encoding="utf-8")
    assert made.factory("inbox", "--project", repo).code == 3
    assert config.name_from_remote("git@github.com:owner/trusscalc.git") == REPO


@pytest.mark.support
def test_repository_is_read_from_the_remote_origin_of_the_project(made):
    unknown = made.factory("status", repo=False)                     # the remote of the test is a folder, not GitHub
    assert unknown.code == 3 and "is not the address of a repository on GitHub" in unknown.err
    assert unknown.next == "name the repository with --repo owner/name"
    made.project.git("remote", "set-url", "origin", "https://github.com/owner/trusscalc.git")
    made.project.git("config", f"url.{made.remote}.insteadOf", "https://github.com/owner/trusscalc.git")
    made.project.git("remote", "set-url", "--push", "origin", str(made.remote))
    assert config.name_from_remote(made.project.git("config", "--get", "remote.origin.url")) == REPO


@pytest.mark.support
def test_doctor_prints_one_line_per_check_and_exits_3_when_one_fails(made, monkeypatch, tmp_path):
    versions = {"git": "git version 2.47.0", "gh": "gh version 2.90.0 (2025-01-01)", "gitleaks": None}
    monkeypatch.setattr(seams, "tool_version", lambda executable, *arguments: versions[Path(executable).stem])
    monkeypatch.setenv("FACTORY_HUMAN_KEY", str(tmp_path / "no-such-key"))
    made.github.protection = None
    answer = made.factory("doctor")
    lines = {line.split("  ")[0]: line for line in answer.out.splitlines()[2:-1]}
    assert answer.code == 3 and len(lines) == 14, answer
    assert re.search(r"^git\s+ok\s+git version 2\.47\.0$", lines["git"])
    assert "MISSING" in lines["gh"] and "attestations need 2.102.0 or later" in lines["gh"]
    assert "MISSING" in lines["gitleaks"] and "cannot be run" in lines["gitleaks"]
    assert "MISSING" in lines["human key present (not read)"] and "no such file" in lines["human key present (not read)"]
    assert re.search(r"recording key present \(not read\)\s+ok", answer.out)
    assert "MISSING" in lines["rules of the project (github-and-ci.md, 8.3)"] and "protection rule" in answer.out
    assert re.search(r"shipped files\s+ok", answer.out)
    assert re.search(r"local main is the one of origin \(github-and-ci.md, 8.5\)\s+ok", answer.out)
    assert answer.err == ("environment: 4 of 14 checks failed: gh, gitleaks, human key present (not read), "
                          "rules of the project (github-and-ci.md, 8.3)\n")
    assert answer.next.startswith("repair: gh (")
    # the keys are not read: a key file that cannot be a key is present all the same
    (tmp_path / "no-such-key").write_bytes(b"\x00not a key")
    assert re.search(r"human key present \(not read\)\s+ok", made.factory("doctor").out)


GH_FOUND = "gh version 2.102.0 (2026-01-01)"


@pytest.mark.req("SR-046", "IR-020")
def test_doctor_says_whether_the_key_variables_are_set_and_never_a_value(made, monkeypatch):
    """A set ANTHROPIC_API_KEY is a warning, not a failure (decided on 5 Dec 2026): the exit code is that of a clean run."""
    monkeypatch.setattr(seams, "tool_version", lambda executable, *arguments: GH_FOUND)
    monkeypatch.setenv("FACTORY_ASSISTANT_API_KEY", "sk-dummy-assistant-xa")      # no digits: the line Next: names TASK-0001
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-dummy-claude-code-xb")
    answer, as_json = made.factory("doctor"), made.factory("doctor", "--json")
    lines = {line.split("  ")[0]: line for line in answer.out.splitlines()[2:-1]}
    assert re.search(r"^FACTORY_ASSISTANT_API_KEY \(value not read\)\s+ok\s+set: the assistant of the command center is on$",
                     lines["FACTORY_ASSISTANT_API_KEY (value not read)"])
    assert re.search(r"^ANTHROPIC_API_KEY not set\s+warning\s+warning: set: the coding agent on this machine bills the API",
                     lines["ANTHROPIC_API_KEY not set"])
    assert answer.code == 0 and answer.err == "" and "MISSING" not in answer.out
    assert as_json.json["outcome"] == "done" and as_json.json["data"]["failed"] == 0
    for text in (answer.out, answer.err, as_json.out, as_json.err):                 # the values stay where they are
        assert "dummy" not in text and "sk-" not in text and "-xa" not in text and "-xb" not in text
    monkeypatch.setenv("FACTORY_ASSISTANT_API_KEY", "")                               # empty is not set
    monkeypatch.delenv("ANTHROPIC_API_KEY")
    answer = made.factory("doctor")
    assert answer.code == 0 and re.search(r"FACTORY_ASSISTANT_API_KEY \(value not read\)\s+ok\s+not set: the assistant is off$",
                                          answer.out, flags=re.M)
    assert re.search(r"^ANTHROPIC_API_KEY not set\s+ok\s+not set$", answer.out, flags=re.M)


@pytest.mark.support
def test_doctor_counts_the_keys_an_ssh_agent_holds_and_shows_no_fingerprint(made, monkeypatch):
    """ADR-0005: the human key is never held unlocked by a key agent."""
    monkeypatch.setattr(seams, "tool_version", lambda executable, *arguments: GH_FOUND)
    listing = ("256 SHA256:dummyfingerprint00000000000000000000000000000 dummy-comment@example.invalid (ED25519)\n"
               "3072 SHA256:dummyfingerprint11111111111111111111111111111 second-dummy (RSA)\n")
    monkeypatch.setattr(key_agent, "ask", lambda: (0, listing))
    answer, as_json = made.factory("doctor"), made.factory("doctor", "--json")
    assert re.search(r"^no key in an ssh-agent\s+warning\s+warning: an ssh-agent holds 2 keys; every process of this user could use them$",
                     answer.out, flags=re.M)
    assert answer.code == 0 and answer.err == "" and as_json.json["data"]["failed"] == 0    # a warning, not a failure
    for text in (answer.out, as_json.out):
        assert "dummy" not in text and "SHA256" not in text and "ED25519" not in text
    assert key_agent.check((0, "256 SHA256:x c (ED25519)\n"))[1].startswith("an ssh-agent holds 1 key;")
    assert key_agent.check((1, "The agent has no identities.\n")) == (True, "an ssh-agent runs and holds no key")
    assert key_agent.check((2, "")) == (True, "no ssh-agent can be reached")
    assert key_agent.check(None) == (True, "ssh-add cannot be run; no agent was asked")


@pytest.mark.req("CR-009")
def test_use_counts_a_run_that_reported_no_usage_as_unknown(made):
    made.to_evidence()
    (row,) = made.factory("use", "--json").json["data"]["rows"]
    assert (row["runs"], row["unknown_runs"], row["tokens"]["input"], row["lower_bound"]) == (1, 0, 0, ["cache_creation", "cache_read"])
    text = made.factory("use").out
    assert "unknown: runs that reported no usage; their use is not zero, it is not known." in text
    assert text.splitlines()[0].split()[:4] == ["access", "model", "runs", "unknown"]


@pytest.mark.support
def test_status_shows_the_latest_runs_by_default_and_every_run_with_all(made, monkeypatch):
    monkeypatch.setattr(seams, "STATUS_ROWS", 1)
    first = made.to_evidence()
    made.factory("reject", first, "--reason", "Once more.")
    made.factory("run", TASK)
    second = made.run_id()
    brief = made.factory("status")
    assert views.short(second) in brief.out and views.short(first) not in brief.out
    assert "the latest 1 of 2 runs; --all shows every run" in brief.out
    every = made.factory("status", "--all")
    assert views.short(first) in every.out and views.short(second) in every.out and "REJ…" in every.out
    assert [r["run"] for r in made.factory("status", "--all", "--json").json["data"]["runs"]] == [first, second]
    assert made.factory("status", "--json").json["data"]["total"] == 2


# ------------------------------------------------------ installation and wrappers

@pytest.mark.req("IR-020")
def test_factory_is_a_console_script_of_the_package_and_rich_is_pinned_to_one_exact_version():
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    assert project["scripts"] == {"factory": "factory.cli:main"}
    rich = [d for d in project["dependencies"] if d.startswith("rich")]
    assert len(rich) == 1 and re.fullmatch(r"rich==\d+\.\d+\.\d+", rich[0])
    assert sorted(re.split(r"[<>=]", d)[0] for d in project["dependencies"]) == ["jsonschema", "pyyaml", "rich"]    # nothing else is new
    shown = subprocess.run([sys.executable, "-m", "factory.cli", "--help"], capture_output=True, text=True, cwd=ROOT)
    assert shown.returncode == 0 and "factory inbox" in shown.stdout and "Exit codes: 0 done" in shown.stdout
    wrong = subprocess.run([sys.executable, "-m", "factory.cli", "launch", "--json"], capture_output=True, text=True, cwd=ROOT)
    assert wrong.returncode == 2 and json.loads(wrong.stdout)["outcome"] == "usage"


@pytest.mark.req("IR-020")
def test_every_subcommand_of_section_4_exists_and_has_a_help_text(capsys):
    table = (ROOT / "docs" / "03-architecture" / "spec" / "command-line.md").read_text(encoding="utf-8")
    rows = re.findall(r"^\| `factory ([^`]+)` \|", table, flags=re.M)
    named = [" ".join(word for word in row.split() if re.fullmatch(r"[a-z]+", word)) for row in rows]
    assert named == ["doctor", "init", "inbox", "status", "chain", "overview", "portfolio", "workflow", "graph", "intent", "approve task", "approve plan",
                     "plan list", "plan status", "plan run", "plan pause", "plan resume", "run", "resume", "verify", "approve change",
                     "reject", "decide", "merge", "merge owner", "ship", "pull", "look", "shipped", "use", "roles", "serve", "export",
                     "session open", "session status", "session close", "project create", "projects add", "projects list", "projects remove",
                     "gm run", "gm proposals", "gm dismiss",
                     "gm ask", "gm show", "gm new", "ops ask", "ops show", "ops new", "ops dismiss"]
    for name in named:
        words = name.split() if name != "merge owner" else ["merge"]
        with pytest.raises(SystemExit) as stopped:
            app.main([*words, "--help"])
        assert stopped.value.code == 0 and f"usage: factory {' '.join(words)}" in capsys.readouterr().out
    labels = {sub.get_default("label") for sub in _leaves(app.build_parser())}
    assert labels == set(named) - {"merge owner"}
    assert commands.DECISIONS == tuple(json.loads((ROOT / "schemas" / "factory-decision-1.schema.json").read_text(
        encoding="utf-8"))["properties"]["decision"]["enum"])               # the decisions the record formats allow


@pytest.mark.support
def test_schemas_under_schemas_cli_are_the_output_of_their_generator():
    import importlib.util
    spec = importlib.util.spec_from_file_location("make_cli_schemas", ROOT / "tools" / "make_cli_schemas.py")
    generator = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(generator)
    generated = generator.schemas()
    assert sorted(p.name for p in SCHEMAS.iterdir()) == sorted(generated)
    for name, schema in generated.items():
        assert (SCHEMAS / name).read_bytes() == (json.dumps(schema, indent=2, ensure_ascii=False) + "\n").encode("utf-8"), name
    labels = {sub.get_default("label") for sub in _leaves(app.build_parser())}
    assert {name.removesuffix(".schema.json").replace("-", " ") for name in generated} == labels | {"envelope"}
    assert set(generator.PHASES) == set(views.PHASES) and generator.OUTCOMES == list(app.EXIT_CODES)


@pytest.mark.support
def test_scripts_of_tools_owner_are_thin_wrappers_over_the_functions_of_the_command_line():
    """The guide and the integration tests keep working: the scripts call what `factory` calls."""
    calls = {"approve.py": "commands.approve_states(", "decide.py": "commands.decide_blocker(",
             "approve_change.py": "commands.approve_change(", "reject_change.py": "commands.reject_change(",
             "merge.py": "commands.merge_change(", "merge_owner.py": "commands.merge_owner_change(",
             "verify_step.py": "commands.follow_verification(", "run_task.py": "commands.follow_agent(",
             "owner.py": "commands.collect("}
    for name, call in calls.items():
        text = (OWNER / name).read_text(encoding="utf-8")
        assert call in text, name
        assert "write_record" not in text and "RunController(" not in text and "Merge(" not in text, name
    assert "commands.controller_of(" in (OWNER / "run_task.py").read_text(encoding="utf-8")
    owner = (OWNER / "owner.py").read_text(encoding="utf-8")
    assert "commands.shipped_checks(" in owner and "commands.use_rows(" in owner and "status_table.status_rows(" in owner
    for name, was in (("agent_trial.py", "run_task.CREDENTIAL_VARIABLE"), ("forge_evidence.py", "records.write_record(")):
        text = (OWNER / name).read_text(encoding="utf-8")                   # the two test tools stay as they are
        assert was in text and "factory.cli" not in text, name


@pytest.mark.support
def test_wrapper_scripts_still_write_what_they_wrote_before(made, monkeypatch, capsys):
    sys.path.insert(0, str(OWNER))
    import approve
    import common
    import decide
    import run_task
    monkeypatch.setattr(common, "require_released_checkout", lambda folder=None: None)
    repo = str(made.project.repo)
    assert approve.main([str(made.project.human), "--repo-dir", repo]) == 0
    assert approve.main([str(made.project.human), "--repo-dir", repo]) == 0      # the script writes an approval every time
    printed = capsys.readouterr().out
    assert printed.count("approved in commit") == 2 and printed.count("approves: frame trusscalc sha256:") == 2
    assert len(made.records("approval")) == 2 and made.records("approval")[0].data["note"] == "Approval for the integration tests."
    step = run_task.run_one(repo, REPO, str(made.project.factory), TASK, 0, lambda line: None, sleep=made.pause)
    assert step.action == "evidence written: passed" and step.pull_request == 7
    again = run_task.run_one(repo, REPO, str(made.project.factory), OTHER_TASK, 0, lambda line: None, sleep=made.pause)
    assert again is None                                                          # not approved: nothing started
    with pytest.raises(SystemExit, match="no blocker BLK-20261125T235619Z-f8e271"):
        decide.main([str(made.project.human), "BLK-20261125T235619Z-f8e271", "retry", "Why.", "--repo-dir", repo])
    assert yaml.safe_load(made.project.git("show", f"factory-records:approvals/states/{made.records('approval')[1].id}.yaml"))["by"] \
        == "owner@role-human"


# ------------------------------- findings of the owner's first use, 29 Nov 2026

NOT_SIGNED = ('the commit could not be signed: error: Load key "C:/keys/human": '
              "incorrect passphrase supplied to decrypt private key")


@pytest.mark.req("FR-146")
def test_f2_status_without_a_local_records_branch_names_the_command_that_fetches_it(made):
    """It said "Nothing waits for you": the refusal fell back to an inbox that could not be read either."""
    made.project.git("update-ref", "-d", "refs/heads/factory-records")
    for arguments in (["status"], ["inbox"], ["chain", "REQ-0001"], ["use"]):
        answer = made.factory(*arguments)
        assert answer.code == 3 and "has no local branch factory-records" in answer.err, answer
        assert answer.next == "git fetch origin factory-records:factory-records"
    assert made.factory("status", "--json").json["next"] == {"command": "git fetch origin factory-records:factory-records"}


@pytest.mark.req("FR-034", "FR-146")
def test_f2_after_a_refused_signature_next_names_the_repair_and_not_the_opposite_of_what_the_owner_did(made, monkeypatch):
    """`factory reject` was refused for the passphrase and proposed `factory approve change` for the same run."""
    run = made.to_evidence()
    write = factory.records_branch.RecordsBranch.write_record

    def not_signed(self, record, path, key):
        if path.startswith(("rejections/", "approvals/changes/")):
            raise factory.records_branch.WriteRefused(NOT_SIGNED)
        return write(self, record, path, key)

    monkeypatch.setattr(factory.records_branch.RecordsBranch, "write_record", not_signed)
    before = made.ids()
    for arguments in (["reject", run, "--reason", "Not wanted."], ["approve", "change", run]):
        answer = made.factory(*arguments)
        assert answer.code == 1 and "REFUSED (signature_failed)" in answer.out, answer
        assert "incorrect passphrase supplied to decrypt private key" in answer.out and "nothing was written" in answer.out
        assert answer.next.startswith(f"run the same command again and type the passphrase of the key {made.project.human}")
        assert f'ssh-keygen -y -f "{made.project.human}"' in answer.next
        assert "factory approve change" not in answer.next and "factory reject" not in answer.next
        as_json = made.factory(*arguments, "--json").json
        assert as_json["error"]["code"] == "signature_failed" and list(as_json["next"]) == ["action"]
    assert made.ids() == before and made.github.events == []


@pytest.mark.req("FR-146")
def test_f2_no_refusal_ends_with_the_inbox_each_names_what_lifts_it(made):
    refused = []

    def collect(answer):
        assert answer.code == 1 and "REFUSED" in answer.out, answer
        refused.append(answer)
        return answer.next

    made.factory("approve", "task", TASK)
    made.factory("approve", "task", OTHER_TASK)
    assert made.factory("run", TASK, "--no-wait").code == 0
    open_run = made.run_id()
    # a start that is refused because another run is open: follow that run
    assert collect(made.factory("run", OTHER_TASK)) == f"factory resume {open_run}"
    # a change whose run is still open cannot be approved, rejected or merged: follow the run
    for arguments in (["approve", "change", open_run], ["reject", open_run, "--reason", "No."], ["merge", open_run]):
        assert collect(made.factory(*arguments)) == f"factory resume {open_run}"
    made.factory("resume", open_run)
    made.factory("reject", open_run, "--reason", "Not wanted.")
    # a rejected change is final: the next step is a new attempt of the task, said in words
    after = collect(made.factory("approve", "change", open_run))
    assert after == f"a rejection is not taken back; a new attempt of the task starts with:\n  {shell.name()}: factory run {TASK}"
    for answer in refused:
        assert answer.next and "Nothing waits" not in answer.out
        assert answer.next not in (f"factory approve task {TASK}", f"factory approve task {OTHER_TASK}")
        assert [line for line in answer.out.splitlines() if line.startswith("Next: ")] == [f"Next: {answer.next}".splitlines()[0]]
    assert len(refused) == 5


@pytest.mark.support
def test_f2_every_kind_of_refusal_of_the_core_carries_its_own_next():
    from factory.merge import ChangeRefused
    from factory.records import RecordError
    from factory.records_branch import RecordsInvalid, WriteRefused
    from factory.status import ArtifactError, ProjectRefused

    errors = [RecordsInvalid("a" * 40, "the signature does not verify"), WriteRefused("the key is not on the list"),
              RecordError("x.yaml", "unknown field"), ArtifactError("tasks/TASK-0001.yaml", "does not exist"),
              ProjectRefused("local only"), ChangeRefused("no open pull request"), factory.adapters.UnknownAdapter("unknown adapter 'x'")]
    for error in errors:
        translated = answer.translate(error)
        assert translated.outcome == "refused" and translated.next, error
    assert answer.translate(WriteRefused(NOT_SIGNED)).code == "signature_failed"
    assert set(answer.NEXT_AFTER) == {"refused", "usage", "environment", "platform"}      # no stop is left without a next step


@pytest.mark.support
def test_f3_steps_of_the_core_are_printed_as_sentences_one_line_each():
    from factory.merge import MergeStep
    from factory.runs import Step
    from factory.verification import VerificationStep

    assert commands.step_lines(MergeStep("RUN-1", "approval written; approval-gate started again", ("APR-1",), 7)) == [
        "approval written; approval-gate started again", "records written: APR-1", "pull request: 7"]
    assert commands.step_lines(MergeStep("RUN-1", "nothing merged: a condition for the merge does not hold", (), 7, ("a", "b"))) == [
        "nothing merged: a condition for the merge does not hold", "pull request: 7", "  - a", "  - b"]
    assert commands.step_lines(Step("RUN-1", "nothing: the run is running")) == ["nothing: the run is running"]
    assert commands.step_lines(Step("RUN-1", "task branch b and run record written: completed", ("RUN-1",), "factory/TASK-0001/RUN-1")) == [
        "task branch b and run record written: completed", "records written: RUN-1", "task branch: factory/TASK-0001/RUN-1"]
    assert commands.step_lines(VerificationStep("RUN-1", "evidence written: passed", ("EV-1",), 7)) == [
        "evidence written: passed", "records written: EV-1", "pull request: 7"]


@pytest.mark.support
def test_f3_wrapper_scripts_print_the_action_the_records_and_the_pull_request_not_the_object(made, monkeypatch, capsys):
    sys.path.insert(0, str(OWNER))
    import approve_change
    import common
    import merge as merge_script
    import reject_change
    import run_task
    import verify_step
    monkeypatch.setattr(common, "require_released_checkout", lambda folder=None: None)
    repo, human, recording = str(made.project.repo), str(made.project.human), str(made.project.factory)
    made.factory("approve", "task", TASK)
    printed = []
    step = run_task.run_one(repo, REPO, recording, TASK, 0, printed.append, sleep=made.pause)
    run = made.run_id()
    text = "\n".join(printed)
    assert step.action == "evidence written: passed"
    assert printed[0] == f"started: run {run}, work order {made.records('workorder')[0].id}"
    assert f"records written: {run}\ntask branch: factory/{TASK}/{run}" in text
    assert f"evidence written: passed\nrecords written: {made.records('evidence')[0].id}\npull request: 7" in text
    capsys.readouterr()
    assert verify_step.main([recording, REPO, run, "--repo-dir", repo, "--wait", "0"]) == 0
    assert capsys.readouterr().out == "nothing: the verification of this run is recorded\n"
    assert approve_change.main([human, REPO, run, "--repo-dir", repo]) == 0
    approval = made.records("approval")[-1].id
    assert capsys.readouterr().out == f"approval written; approval-gate started again\nrecords written: {approval}\npull request: 7\n"
    assert merge_script.main([recording, REPO, run, "--repo-dir", repo]) == 0
    merged = capsys.readouterr().out.splitlines()
    assert merged[0].startswith("merged: main is at ") and merged[1:] == ["pull request: 7"]
    made.pull_main()
    made.factory("approve", "task", OTHER_TASK)
    printed.clear()
    run_task.run_one(repo, REPO, recording, OTHER_TASK, 0, printed.append, sleep=made.pause)
    other = made.run_id()
    capsys.readouterr()
    assert reject_change.main([human, REPO, other, "Not wanted.", "--repo-dir", repo]) == 0
    rejection = made.records("rejection")[0].id
    assert capsys.readouterr().out == f"rejection written; pull request closed\nrecords written: {rejection}\npull request: 8\n"
    printed.clear()
    made.project.commit("main", {"README.md": b"the local default branch moves\n"})       # a start the core refuses
    assert run_task.run_one(repo, REPO, recording, OTHER_TASK, 0, printed.append, sleep=made.pause) is None
    assert len(printed) == 1 and printed[0].startswith("not started: the local branch main is at ")
    for line in text.splitlines() + printed + merged:
        assert "Step(" not in line and "StartedRun(" not in line and "MergeStep(" not in line, line


# ------------------------- which project is used, and no push without something to push

def config_naming(tmp_path, folder):
    """A configuration file in the home folder of the test that names this folder as the project."""
    home = tmp_path / "home" / ".factory"
    home.mkdir(parents=True, exist_ok=True)
    (home / "config.toml").write_text(f"project = '{folder}'\n", encoding="utf-8")
    return home / "config.toml"


@pytest.mark.req("IR-020")
def test_project_is_the_option_then_the_variable_then_the_working_directory_then_the_file(made, tmp_path, monkeypatch):
    repo = made.project.repo.resolve()
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()

    def used(*arguments):
        answer = made.factory("inbox", *arguments)
        as_json = made.factory("inbox", *arguments, "--json")
        as_json.json
        assert answer.project_line.startswith(f"project: {as_json.json_project['folder']} (")
        return answer.code, answer.project_line, as_json.json_project["source"]

    # in the folder of a project, that project is used: a file in the home folder does not move the command away
    file = config_naming(tmp_path, elsewhere)
    assert used() == (0, f"project: {repo} (the working directory)", "working directory")
    (repo / "inside").mkdir()
    monkeypatch.chdir(repo / "inside")                               # also from a folder inside it
    assert used() == (0, f"project: {repo} (the working directory)", "working directory")
    # the file counts where the working directory is no project of the factory
    monkeypatch.chdir(tmp_path)
    assert used() == (3, f"project: {elsewhere.resolve()} (the configuration file {file})", "configuration file")
    config_naming(tmp_path, repo)
    assert used() == (0, f"project: {repo} (the configuration file {file})", "configuration file")
    # the variable comes before the working directory, and the option before the variable
    config_naming(tmp_path, elsewhere)
    monkeypatch.chdir(repo)
    monkeypatch.setenv("FACTORY_PROJECT", str(elsewhere))
    assert used() == (3, f"project: {elsewhere.resolve()} (FACTORY_PROJECT)", "FACTORY_PROJECT")
    assert used("--project", repo) == (0, f"project: {repo} (--project)", "--project")
    monkeypatch.delenv("FACTORY_PROJECT")
    # no project anywhere: the working directory, and the command says what it lacks
    (tmp_path / "home" / ".factory" / "config.toml").unlink()
    monkeypatch.chdir(elsewhere)
    assert used() == (3, f"project: {elsewhere.resolve()} (the working directory)", "working directory")


@pytest.mark.req("IR-020")
def test_clone_that_has_the_records_branch_only_on_origin_is_a_project_of_the_factory(made, tmp_path, monkeypatch):
    clone = tmp_path / "second-clone"
    subprocess.run(["git", "clone", "--quiet", str(made.remote), str(clone)], check=True, capture_output=True)
    assert config.project_here(clone) == clone.resolve() and config.project_here(tmp_path) is None
    config_naming(tmp_path, made.project.repo)
    monkeypatch.chdir(clone)
    answer = made.factory("inbox")
    assert answer.project_line == f"project: {clone.resolve()} (the working directory)"
    assert answer.code == 3 and answer.next == "git fetch origin factory-records:factory-records"     # and it says what it lacks


@pytest.mark.req("IR-020")
def test_every_output_names_the_project_in_its_first_line_and_as_json_in_its_data(made, monkeypatch):
    repo = made.project.repo.resolve()
    line = f"project: {repo} (the working directory)"
    field = {"folder": str(repo), "source": "working directory"}
    monkeypatch.setattr(seams, "tool_version", lambda executable, *arguments: "gh version 2.102.0 (2026-01-01)")
    calls = [["doctor"], ["inbox"], ["status"], ["chain", "REQ-0001"], ["use"],                     # reading
             ["approve", "task", TASK], ["approve", "task", TASK], ["run", OTHER_TASK],             # done, repeated, refused
             ["resume", "abcdef"], ["chain", "REQ-0009"], ["decide", "abcdef", "retry", "--note", "x"]]   # wrong use
    for arguments in calls:
        answer = made.factory(*arguments)
        assert answer.project_line == line and answer.raw_out.startswith(line + "\n"), answer
        as_json = made.factory(*arguments, "--json")
        as_json.json
        assert as_json.json_project == field, as_json
    made.in_a_terminal()
    assert made.factory("inbox").project_line == line                 # also in the form for a terminal
    unread = made.factory("launch")                                   # arguments that could not be read name no project
    assert unread.code == 2 and unread.project_line is None
    assert made.factory("launch", "--json").json["data"] == {}


class Pushes:
    """Counts the pushes of the records branch, and can let them fail as when GitHub does not answer."""

    def __init__(self, monkeypatch):
        self.count, self.fail = 0, False
        push = factory.records_branch.RecordsBranch.push_records
        outer = self

        def counted(records, remote, signing_key=None):
            if outer.fail:
                raise factory.records_branch.PushFailed("the remote did not answer")
            outer.count += 1
            return push(records, remote, signing_key)

        monkeypatch.setattr(factory.records_branch.RecordsBranch, "push_records", counted)

    def since(self):
        count, self.count = self.count, 0
        return count


def remote_records(made):
    return subprocess.run(["git", "-C", str(made.remote), "rev-parse", "refs/heads/factory-records"],
                          capture_output=True, text=True, check=True).stdout.strip()


@pytest.mark.req("FR-030", "FR-033", "FR-034")
def test_command_that_wrote_nothing_does_not_push_and_does_not_touch_github(made, monkeypatch):
    pushes = Pushes(monkeypatch)
    assert made.factory("approve", "task", TASK).code == 0 and pushes.since() == 1
    again = made.factory("approve", "task", TASK)
    assert again.code == 0 and pushes.since() == 0, again
    assert "exists already; nothing was written; nothing to push, the remote was not touched" in again.out

    made.factory("run", TASK)
    run = made.run_id()
    assert made.factory("approve", "change", run).code == 0
    assert remote_records(made) == made.project.head()
    pushes.since()
    made.github.calls.clear()
    events = list(made.github.events)
    again = made.factory("approve", "change", run)                    # no push, no label, no question to GitHub
    assert again.code == 0 and "exists already; nothing was written; nothing to push" in again.out, again
    assert pushes.since() == 0 and made.github.calls == [] and made.github.events == events
    assert again.next == f"factory merge {run}"

    made.factory("merge", run)
    made.pull_main()
    made.factory("approve", "task", OTHER_TASK)
    made.factory("run", OTHER_TASK)
    other = made.run_id()
    assert made.factory("reject", other, "--reason", "Not wanted.").code == 0
    pushes.since()
    made.github.calls.clear()
    again = made.factory("reject", other, "--reason", "Not wanted.")
    assert again.code == 0 and "exists already; nothing was written; nothing to push" in again.out, again
    assert pushes.since() == 0 and made.github.calls == []
    assert commands.unpushed(made.project.repo) is False and remote_records(made) == made.project.head()


@pytest.mark.req("FR-066")
def test_repeated_decision_does_not_push(failing, monkeypatch):
    made = failing
    made.to_evidence()
    blocker = made.records("blocker")[0].id
    pushes = Pushes(monkeypatch)
    assert made.factory("decide", blocker, "retry", "--note", "Once more.").code == 0 and pushes.since() == 1
    again = made.factory("decide", blocker, "retry", "--note", "Once more.")
    assert again.code == 0 and pushes.since() == 0 and "nothing to push, the remote was not touched" in again.out


@pytest.mark.req("FR-030", "FR-033", "FR-034")
def test_record_that_was_written_and_not_pushed_goes_out_with_the_repeat(made, monkeypatch):
    """The push is left out only when there is nothing to push: what an earlier call could not push is pushed."""
    pushes = Pushes(monkeypatch)
    before = remote_records(made)
    pushes.fail = True
    failed = made.factory("approve", "task", TASK)
    assert failed.code == 4 and "could not be pushed" in failed.err, failed
    assert len(made.records("approval")) == 1 and remote_records(made) == before and commands.unpushed(made.project.repo)
    pushes.fail = False
    again = made.factory("approve", "task", TASK)
    assert again.code == 0 and pushes.since() == 1, again
    assert "exists already; nothing was written; the records branch was ahead of origin and is pushed now" in again.out
    assert len(made.records("approval")) == 1 and remote_records(made) == made.project.head()

    made.factory("run", TASK)
    run = made.run_id()
    pushes.since()
    pushes.fail = True
    assert made.factory("approve", "change", run).code == 4 and made.github.events == []      # written, not pushed, gate not started
    pushes.fail = False
    again = made.factory("approve", "change", run)                    # the core pushes it and starts the gate, and writes nothing
    assert again.code == 0 and pushes.since() == 1 and "exists already; approval-gate started again" in again.out, again
    assert [e[0] for e in made.github.events] == ["labeled"] and len(made.records("approval")) == 2
    assert remote_records(made) == made.project.head()

    made.factory("merge", run)
    made.pull_main()
    made.factory("approve", "task", OTHER_TASK)
    made.factory("run", OTHER_TASK)
    other = made.run_id()
    pushes.since()
    pushes.fail = True
    assert made.factory("reject", other, "--reason", "Not wanted.").code == 4
    pushes.fail = False
    again = made.factory("reject", other, "--reason", "Not wanted.")
    assert again.code == 0 and pushes.since() == 1 and "is pushed now" in again.out, again
    assert "its pull request may still be open" in again.out and again.next == "factory status"
    assert len(made.records("rejection")) == 1 and remote_records(made) == made.project.head()


# ------------------------------------------------------ approve task --again

@pytest.mark.req("FR-030", "SR-006")
def test_approve_task_again_writes_a_new_approval_of_the_same_states_and_shows_what_it_signs(made, monkeypatch, capsys):
    """The owner's explicit decision for another attempt; without --again the command stays as it is."""
    first = made.factory("approve", "task", TASK, "--json")
    assert first.code == 0 and first.json["data"]["again"] is False and first.json["data"]["written"] is True
    plain = made.factory("approve", "task", TASK, "--json")
    assert plain.json["outcome"] == "nothing_to_do" and plain.json["data"]["written"] is False

    shown_before, write = [], factory.records_branch.RecordsBranch.write_record

    def signing(self, record, path, key):
        shown_before.append((path, capsys.readouterr().out))
        return write(self, record, path, key)

    monkeypatch.setattr(factory.records_branch.RecordsBranch, "write_record", signing)
    again = made.factory("approve", "task", TASK, "--again", "--note", "Another pass.")
    assert again.code == 0 and again.next == f"factory run {TASK}", again
    (path, text), = shown_before                                    # one record, and what is signed stood above it
    one, two = made.records("approval")
    assert path == f"approvals/states/{two.id}.yaml" and "signs: approval of the states of TASK-0001" in text
    for cover in two.data["covers"]:
        assert f"approves: {cover['kind']} {cover['ref']} {cover['state']}" in text
    assert one.data["covers"] == two.data["covers"] and one.id != two.id and two.data["note"] == "Another pass."
    assert two.signer == "owner@role-human"
    monkeypatch.setattr(factory.records_branch.RecordsBranch, "write_record", write)

    as_json = made.factory("approve", "task", TASK, "--again", "--json")          # every call with --again writes one
    assert as_json.json["outcome"] == "done" and as_json.json["data"]["again"] is True
    assert as_json.json["data"]["approval"] == made.records("approval")[-1].id and len(made.records("approval")) == 3
    assert "signs: approval of the states" in as_json.err
    # it is a subcommand with the human key like the others: no signature without a terminal
    monkeypatch.setattr(seams, "stdin_is_terminal", lambda: False)
    refused = made.factory("approve", "task", TASK, "--again")
    assert refused.code == 3 and len(made.records("approval")) == 3
    other = made.factory("approve", "change", "abcdef", "--again")                # the option belongs to `approve task` only
    assert other.code == 2 and "unrecognized arguments: --again" in other.err
