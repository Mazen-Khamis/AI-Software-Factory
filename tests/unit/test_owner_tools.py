"""Tests of the scripts of the owner (tools/owner/): their arguments, and the status table from recorded data.

Nothing here calls GitHub, and no real key is used. What the scripts do with
the factory is tested where the factory is tested; here it is shown that they
take what the guide says, refuse what is malformed, and that the overview is
made from records and API answers alone.
"""

import os
import re
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[2]
OWNER = ROOT / "tools" / "owner"
GUIDE = ROOT / "docs" / "04-engineering-process" / "integration-setup.md"
SCRIPTS = ("agent_trial.py", "approve.py", "approve_change.py", "decide.py", "forge_evidence.py", "merge.py", "merge_owner.py",
           "reject_change.py",
           "run_task.py", "verify_step.py")
HUMAN_KEY_SCRIPTS = ("approve.py", "approve_change.py", "decide.py", "reject_change.py")

sys.path.insert(0, str(OWNER))
import agent_trial        # noqa: E402
import approve            # noqa: E402
import approve_change     # noqa: E402
import common             # noqa: E402
import decide             # noqa: E402
import forge_evidence     # noqa: E402
import merge as merge_script   # noqa: E402
import merge_owner        # noqa: E402
import owner              # noqa: E402
import reject_change      # noqa: E402
import run_task           # noqa: E402
import verify_step        # noqa: E402

RUN = "RUN-20261126T224700Z-eac8f1"
REPO = "owner/trusscalc"


def parse(module, *arguments):
    return module.build_parser().parse_args(list(arguments))


def refuses(module, *arguments):
    with pytest.raises(SystemExit) as stopped:
        parse(module, *arguments)
    return stopped.value.code


# ----------------------------------------------------------------- arguments

@pytest.mark.support
def test_scripts_take_the_arguments_the_guide_gives_them_in_the_order_it_gives_them():
    assert vars(parse(run_task, "rec", REPO)) == {"repo_dir": ".", "key": "rec", "repo": REPO, "task": "TASK-0001", "wait": 30,
                                                  "adapter": "test"}
    assert parse(run_task, "rec", REPO, "--adapter", "claude-code").adapter == "claude-code"
    assert vars(parse(agent_trial, "twice", "rec", REPO)) == {"repo_dir": ".", "trial": "twice", "key": "rec", "repo": REPO,
                                                             "task": "TASK-0001", "wait": 30}
    assert vars(parse(verify_step, "rec", REPO, RUN)) == {"repo_dir": ".", "key": "rec", "repo": REPO, "run": RUN, "wait": 30}
    assert vars(parse(approve, "hum")) == {"repo_dir": ".", "key": "hum", "task": "TASK-0001",
                                           "note": "Approval for the integration tests."}
    assert vars(parse(decide, "hum", "BLK-20261125T235619Z-f8e271", "retry", "Start once more.")) == {
        "repo_dir": ".", "key": "hum", "blocker": "BLK-20261125T235619Z-f8e271", "decision": "retry", "reason": "Start once more."}
    assert vars(parse(approve_change, "hum", REPO, RUN)) == {"repo_dir": ".", "key": "hum", "repo": REPO, "run": RUN,
                                                             "note": "Approved for the integration tests."}
    assert vars(parse(reject_change, "hum", REPO, RUN, "Not wanted.")) == {"repo_dir": ".", "key": "hum", "repo": REPO,
                                                                           "run": RUN, "reason": "Not wanted."}
    assert vars(parse(merge_script, "rec", REPO, RUN)) == {"repo_dir": ".", "key": "rec", "repo": REPO, "run": RUN}
    assert vars(parse(forge_evidence, "rec", RUN, "--repo-dir", "x")) == {"repo_dir": "x", "key": "rec", "run": RUN}


@pytest.mark.support
@pytest.mark.parametrize("module,arguments", [
    (run_task, ("rec",)), (verify_step, ("rec", REPO)), (approve, ()), (decide, ("hum", "BLK-1", "retry")),
    (run_task, ("rec", REPO, "--adapter", "codex")), (agent_trial, ("rec", REPO)), (agent_trial, ("anything", "rec", REPO)),
    (approve_change, ("hum", REPO)), (reject_change, ("hum", REPO, RUN)), (merge_script, ("rec", REPO)), (forge_evidence, ("rec",)),
    (approve_change, ("hum", REPO, "RUN-1")), (merge_script, ("rec", REPO, "TASK-0001")), (forge_evidence, ("rec", RUN.lower())),
    (reject_change, ("hum", REPO, "20261126T224700Z-eac8f1", "x")), (verify_step, ("rec", REPO, RUN + "x")),
], ids=lambda value: value.__name__ if hasattr(value, "__name__") else " ".join(value) or "nothing")
def test_missing_argument_and_malformed_run_identifier_end_the_script_before_anything_is_done(module, arguments, capsys):
    assert refuses(module, *arguments) == 2
    assert "usage:" in capsys.readouterr().err


@pytest.mark.support
@pytest.mark.parametrize("name", SCRIPTS + ("owner.py",))
def test_every_script_has_a_help_text_that_says_how_it_is_called_and_what_it_does(name):
    shown = subprocess.run([sys.executable, str(OWNER / name), "--help"], capture_output=True, text=True, cwd=ROOT)
    assert shown.returncode == 0, shown.stderr
    assert f"python {name}" in shown.stdout and "usage:" in shown.stdout
    assert len(shown.stdout.splitlines()) > 8


@pytest.mark.req("SR-006")
def test_only_the_four_scripts_of_the_owner_take_a_human_key_and_none_holds_a_path_to_it():
    """The human key is an argument the owner types. No script has a default, a variable or a configuration for it."""
    for name in SCRIPTS + ("owner.py", "common.py"):
        text = (OWNER / name).read_text(encoding="utf-8")
        assert ("HUMAN_KEY" in text) == (name in HUMAN_KEY_SCRIPTS), name
        assert "factory_human" not in text and "HUM" not in re.sub(r"HUMAN", "", text), name
        assert "ssh-add" not in text and "SSH_AUTH_SOCK" not in text, name
    for module in (approve, approve_change, decide, reject_change):
        key = next(a for a in module.build_parser()._actions if a.dest == "key")
        assert key.default is None and key.nargs is None and key.option_strings == []       # required, positional


@pytest.mark.support
def test_name_of_the_repository_is_read_from_the_address_of_its_remote():
    for url in ("https://github.com/owner/trusscalc.git", "https://github.com/owner/trusscalc", "git@github.com:owner/trusscalc.git",
                "ssh://git@github.com/owner/trusscalc.git\n"):
        assert common.name_from_remote(url) == "owner/trusscalc"
    for url in ("https://example.org/owner/trusscalc.git", "C:/somewhere/origin.git", ""):
        with pytest.raises(ValueError):
            common.name_from_remote(url)
    assert common.repository_name("nowhere", "given/name") == "given/name"


# -------------------------------------------------------------------- owner

@pytest.mark.support
def test_owner_command_has_status_and_runs_and_nothing_that_approves_rejects_decides_or_merges(monkeypatch):
    monkeypatch.delenv("FACTORY_INTEGRATION_REPO", raising=False)
    monkeypatch.delenv("FACTORY_RECORDING_KEY", raising=False)
    monkeypatch.setenv("FACTORY_REPO", "factory")
    parser = owner.build_parser()
    commands = next(a for a in parser._actions if a.dest == "command").choices
    assert set(commands) == {"status", "runs", "shipped", "use"}
    assert vars(parser.parse_args(["use"])) == {"command": "use", "repo_dir": ".", "repo": None}
    assert vars(parser.parse_args(["shipped", "--before", "a" * 40, "--factory", "b" * 40])) == {
        "command": "shipped", "repo_dir": ".", "repo": None, "before": "a" * 40, "factory": "b" * 40, "factory_repo": "factory"}
    for bad in (["shipped"], ["shipped", "--before", "a" * 40], ["shipped", "--before", "main", "--factory", "b" * 40],
                ["shipped", "--before", "a" * 40, "--factory", "b" * 7]):          # both commits, each named in full
        with pytest.raises(SystemExit):
            parser.parse_args(bad)
    assert vars(parser.parse_args(["status"])) == {"command": "status", "repo_dir": ".", "repo": None, "full": False}
    assert vars(parser.parse_args(["runs", "4", "--key", "rec"])) == {"command": "runs", "repo_dir": ".", "repo": None, "count": 4,
                                                                    "key": "rec", "task": "TASK-0001", "wait": 30}
    for bad in (["runs"], ["runs", "0"], ["runs", "11"], ["runs", "four"], ["approve"], ["merge", RUN], []):
        with pytest.raises(SystemExit):
            parser.parse_args(bad)
    monkeypatch.setenv("FACTORY_INTEGRATION_REPO", "C:/clone")
    monkeypatch.setenv("FACTORY_RECORDING_KEY", "C:/keys/rec")
    args = owner.build_parser().parse_args(["runs", "2"])
    assert (args.repo_dir, args.key) == ("C:/clone", "C:/keys/rec")


def record(kind, identifier, **data):
    return SimpleNamespace(kind=kind, id=identifier, data=data)


def recorded():
    """Records, pull requests and check runs in the form the records branch and the API of GitHub give them."""
    heads = {"a": "a" * 40, "b": "b" * 40, "d": "d" * 40}
    runs = {name: f"RUN-20261126T22000{i}Z-00000{name}" for i, name in enumerate("abcdef")}
    orders = [record("workorder", f"WO-20261126T22000{i}Z-0000{i}0", run=run, task="TASK-0001")
              for i, run in enumerate(runs.values())]

    def run(name, outcome="completed", head=None):
        return record("run", runs[name], outcome=outcome, implementation_commit=head or heads.get(name, "none"))

    def evidence(suffix, name, result="passed"):
        return record("evidence", f"EV-20261126T220100Z-{suffix}", agent_run=runs[name], result=result)

    def change(kind, prefix, suffix, name):
        return record(kind, f"{prefix}-20261126T220200Z-{suffix}", covers=[{"kind": "change", "commit": heads[name]}])

    def blocker(suffix, name, code):
        return record("blocker", f"BLK-20261126T220300Z-{suffix}", reason={"code": code}, affects={"run": runs[name]})

    records = [
        record("approval", "APR-20261126T210000Z-5a5a5a", covers=[{"kind": "frame"}, {"kind": "tests"}]),
        *orders,
        run("a"), run("b"), run("c", outcome="failed"), run("d"), run("e", head="e" * 40),
        evidence("0000a1", "a"), evidence("0000b1", "b"), evidence("0000d1", "d"), evidence("0000d2", "d"),
        change("approval", "APR", "0000a2", "a"), change("approval", "APR", "0000b2", "b"), change("approval", "APR", "0000d3", "d"),
        change("rejection", "REJ", "0000d4", "d"),
        blocker("0000b3", "b", "base_moved"), blocker("0000c1", "c", "package_rejected"),
        record("decision", "DEC-20261126T220400Z-0000c2", blocker="BLK-20261126T220300Z-0000c1", decision="retry"),
    ]

    def pull(number, name, state="open", merged=None):
        return {"number": number, "state": state, "merged_at": merged, "head": {"ref": f"factory/TASK-0001/{runs[name]}"}}

    pulls = {p["head"]["ref"]: p for p in (pull(9, "a", "closed", "2026-11-27T08:00:00Z"), pull(10, "b"),
                                            pull(12, "d", "closed"), pull(13, "e"))}

    def check(identifier, name, conclusion, started, status="completed", app="github-actions"):
        return {"id": identifier, "name": name, "status": status, "conclusion": conclusion, "started_at": started, "app": {"slug": app}}

    checks = {
        heads["a"]: [check(1, "verify-trusted", "success", "2026-11-26T22:01:00Z"), check(2, "attest", "success", "2026-11-26T22:02:00Z"),
                     check(3, "approval-gate", "failure", "2026-11-26T22:01:00Z"), check(4, "approval-gate", "success", "2026-11-26T22:30:00Z")],
        heads["b"]: [check(5, "verify-trusted", "success", "2026-11-26T22:05:00Z"), check(6, "approval-gate", "success", "2026-11-26T22:31:00Z")],
        heads["d"]: [check(7, "verify-trusted", "success", "2026-11-26T22:09:00Z"), check(8, "approval-gate", "success", "2026-11-26T22:10:00Z"),
                     check(9, "approval-gate", "failure", "2026-11-26T22:40:00Z"),
                     check(10, "approval-gate", "success", "2026-11-26T22:50:00Z", app="another-app")],
        "e" * 40: [check(11, "verify-trusted", None, "2026-11-26T22:55:00Z", status="in_progress")],
    }
    return records, pulls, checks, runs, heads


@pytest.mark.support
def test_status_table_shows_for_every_run_what_the_records_and_github_say():
    records, pulls, checks, runs, heads = recorded()
    rows = {row["run"]: row for row in owner.status_rows(records, pulls, checks)}
    assert list(rows) == list(runs.values())                                  # every work order, oldest first
    assert rows[runs["a"]] == {
        "run": runs["a"], "outcome": "completed", "pr": "9", "state": "merged", "head": "aaaaaaa",
        "evidence": "EV…0000a1 passed", "approval": "APR…0000a2", "rejection": "-", "blocker": "-",
        "verify-trusted": "success", "approval-gate": "success"}                # the latest gate run counts, not the first
    b = rows[runs["b"]]
    assert (b["pr"], b["state"], b["blocker"]) == ("10", "open", "BLK…0000b3 base_moved (open)")
    c = rows[runs["c"]]                                                         # a failed run: no branch, no pull request
    assert (c["outcome"], c["pr"], c["state"], c["head"], c["evidence"]) == ("failed", "-", "-", "-", "-")
    assert c["blocker"] == "BLK…0000c1 package_rejected (retry)" and c["verify-trusted"] == "-"
    d = rows[runs["d"]]                                                         # forged evidence, approved, then rejected
    assert d["evidence"] == "EV…0000d1 passed, EV…0000d2 passed" and d["approval"] == "APR…0000d3"
    assert (d["rejection"], d["state"], d["approval-gate"]) == ("REJ…0000d4", "closed", "failure")   # another app does not count
    e = rows[runs["e"]]
    assert (e["evidence"], e["approval"], e["verify-trusted"], e["approval-gate"]) == ("-", "-", "in_progress", "-")
    f = rows[runs["f"]]                                                         # a work order without a run record
    assert (f["outcome"], f["pr"], f["head"]) == ("open", "-", "-")
    full = owner.status_rows(records, pulls, checks, full=True)[0]
    assert full["head"] == heads["a"] and full["evidence"] == "EV-20261126T220100Z-0000a1 passed"


@pytest.mark.support
def test_status_table_is_text_with_one_line_per_run_under_aligned_headings():
    records, pulls, checks, runs, _ = recorded()
    text = owner.table(owner.status_rows(records, pulls, checks))
    lines = text.splitlines()
    assert len(lines) == 2 + len(runs)
    assert lines[0].split() == list(owner.COLUMNS) and set(lines[1]) == {"-", " "}
    starts = [lines[0].index(column) for column in owner.COLUMNS]
    assert lines[2][starts[2]:].startswith("9 ") and lines[2][starts[3]:].startswith("merged")
    assert all(line == line.rstrip() for line in lines)
    assert owner.table([]) == "no run on the records branch"


@pytest.mark.support
def test_runs_start_one_after_the_other_and_stop_at_the_first_that_does_not_end_with_passed_evidence():
    printed, calls = [], []
    outcomes = iter(["evidence written: passed", "evidence written: passed", "blocker written: verification_failed",
                     "evidence written: passed"])

    def run_one(repo_dir, name, key, task, wait, out):
        calls.append((repo_dir, name, key, task, wait))
        number = len(calls)
        return SimpleNamespace(run_id=f"RUN-{number}", pull_request=8 + number, action=next(outcomes), written=(f"EV-{number}",))

    args = SimpleNamespace(repo_dir="clone", repo=REPO, key="rec", task="TASK-0001", wait=0, count=2)
    assert owner.runs(args, run_one, printed.append) == 0
    assert calls == [("clone", REPO, "rec", "TASK-0001", 0)] * 2
    assert printed[-2:] == ["RUN-1  pull request 9  EV-1", "RUN-2  pull request 10  EV-2"]

    printed.clear()
    args.count = 4
    assert owner.runs(args, run_one, printed.append) == 1                     # the third run ends with a blocker
    assert len(calls) == 3 and "stopped at run 1: blocker written: verification_failed" in printed
    assert not any(line.startswith("RUN-") for line in printed)

    args.key = None
    with pytest.raises(SystemExit, match="no recording key"):
        owner.runs(args, run_one, printed.append)
    assert owner.runs(SimpleNamespace(repo_dir="clone", repo=REPO, key="rec", task="T", wait=0, count=1),
                      lambda *a: None, printed.append) == 1                   # a start that is refused


# ------------------------------------------------------------------ shipped

class Replacement:
    """A project whose shipped files the owner replaces by hand, a factory repository, and a fake of GitHub.

    The project holds the shipped files of an older version. `factory` is a
    second repository with a commit that holds a newer gate script under
    src/factory/project_files, as the factory repository does. Every key is a
    throwaway key.
    """

    GATE = ".factory/gate/approval_gate.py"

    def __init__(self, tmp_path):
        from factory.project_setup import shipped_files
        from helpers.fake_github import FakeGitHub
        from helpers.records_project import Project, public
        self.project = Project(tmp_path)
        self.old = shipped_files()
        self.project.commit("main", self.old, key=self.project.human)
        self.before = self.project.head("main")
        self.new = dict(self.old, **{self.GATE: self.old[self.GATE] + b"# a newer version\n"})
        (tmp_path / "other").mkdir()
        self.factory = Project(tmp_path / "other", name="factory")
        self.factory_commit = self.factory.commit("main", {f"src/factory/project_files/{path}": content
                                                           for path, content in self.new.items()})
        self.github = FakeGitHub()
        self.github.set_up(public(self.project.human))
        self.github.remote = self.project.repo                   # GitHub reports the head the clone has

    def check(self, before=None):
        printed = []
        args = SimpleNamespace(repo_dir=str(self.project.repo), repo=REPO, before=before or self.before,
                               factory=self.factory_commit, factory_repo=str(self.factory.repo))
        code = owner.shipped(args, github=self.github, out=printed.append)
        return code, [line for line in printed if line.startswith(("ok", "FAILED"))], printed


@pytest.fixture
def replacement(tmp_path):
    return Replacement(tmp_path)


def check_names(checks, word):
    return [line.split(":")[0].removeprefix(word).strip() for line in checks if line.startswith(word)]


@pytest.mark.req("SR-023", "FR-033")
def test_gc19_replacement_of_shipped_files_by_one_signed_commit_passes_every_check(replacement):
    r = replacement
    r.project.commit("main", {r.GATE: r.new[r.GATE]}, key=r.project.human)
    code, checks, printed = r.check()
    assert code == 0 and len(checks) == 5, printed
    assert check_names(checks, "ok") == [
        "the default branch is exactly one commit ahead of the head before",
        "that commit is signed with a human key on the list of signers",
        "that commit changes only shipped files",
        "every shipped file equals the version of the named commit of the factory",
        "the protection rule of the default branch is complete"]
    assert printed[0] == f"head before: {r.before}" and printed[1] == f"commit of the factory: {r.factory_commit}"
    assert printed[-1].startswith("all checks hold")
    assert set(r.github.calls) <= {"repository", "branch", "branch_protection"}          # reading calls only


@pytest.mark.req("SR-023", "FR-033")
def test_gc19_commit_that_also_changes_a_file_that_is_not_shipped_fails(replacement):
    r = replacement
    r.project.commit("main", {r.GATE: r.new[r.GATE], "src/extra.py": b"print('not shipped')\n"}, key=r.project.human)
    code, checks, printed = r.check()
    assert code == 1 and check_names(checks, "FAILED") == ["that commit changes only shipped files"], printed
    assert "it also changes src/extra.py" in "\n".join(checks)
    assert printed[-1].startswith("1 of 5 checks failed")


@pytest.mark.req("SR-023", "FR-033")
def test_gc19_rule_left_without_do_not_allow_bypassing_fails(replacement):
    r = replacement
    r.project.commit("main", {r.GATE: r.new[r.GATE]}, key=r.project.human)
    r.github.protect(enforce_admins={"enabled": False})
    code, checks, printed = r.check()
    assert code == 1 and check_names(checks, "FAILED") == ["the protection rule of the default branch is complete"], printed
    assert '"Do not allow bypassing the above settings" is off' in checks[-1]
    r.github.protection = None                                           # the rule was deleted instead of changed
    code, checks, _ = r.check()
    assert code == 1 and "has no protection rule" in checks[-1]


@pytest.mark.req("SR-023", "FR-033")
def test_gc19_every_other_way_the_exception_can_go_wrong_fails_its_own_check(replacement):
    r = replacement
    project, gate = r.project, {r.GATE: r.new[r.GATE]}
    one_ahead = "the default branch is exactly one commit ahead of the head before"
    signed = "that commit is signed with a human key on the list of signers"
    equal = "every shipped file equals the version of the named commit of the factory"

    def tried(*commits):
        for files, key in commits:
            project.commit("main", files, key=key)
        code, checks, printed = r.check()
        project.git("update-ref", "refs/heads/main", r.before)
        assert code == 1, printed
        return check_names(checks, "FAILED"), "\n".join(checks)

    names, _ = tried()                                                     # nothing was committed
    assert names[0] == one_ahead
    names, _ = tried((gate, project.human), ({"README.md": b"more\n"}, project.human))   # two commits
    assert one_ahead in names
    for key in (None, project.factory, project.stranger):                  # unsigned, the recording key, an unknown key
        names, text = tried((gate, key))
        assert names == [signed], text
    names, text = tried(({r.GATE: r.old[r.GATE] + b"# another edit\n"}, project.human))   # not the version of the factory
    assert names == [equal] and f"{r.GATE} differs" in text
    names, text = tried(({r.GATE: None}, project.human))
    assert names == [equal] and f"{r.GATE} is missing" in text

    project.commit("main", gate, key=project.human)
    code, checks, _ = r.check(before="0" * 40)                             # a head before that the clone does not hold
    assert code == 1 and len(check_names(checks, "FAILED")) == 4 and "does not hold the head before" in checks[0]
    r.factory_commit = "f" * 40                                            # a commit the factory repository does not hold
    code, checks, _ = r.check()
    assert code == 1 and check_names(checks, "FAILED") == ["that commit changes only shipped files", equal]


# ------------------------------------------------------------ factory-env.bat

@pytest.mark.req("SR-006")
def test_environment_script_sets_the_variables_checks_the_tools_and_reads_no_key():
    raw = (OWNER / "factory-env.bat").read_bytes()
    text = raw.decode("ascii")                                                  # plain ASCII for the command prompt
    for variable in ("FACTORY_GH_DIR", "FACTORY_VENV", "FACTORY_REPO", "FACTORY_INTEGRATION_REPO", "FACTORY_KEYS",
                     "REC", "HUM", "FACTORY_RECORDING_KEY", "S", "R", "PATH"):
        assert re.search(rf'^\s*(if defined {variable} )?set "{variable}=', text, flags=re.M), variable
    top = text.split("rem ------------------------------------------------------------ variables")[0]
    assert top.count('set "') == 5                                              # the paths the owner may change, at the top
    for tool in ("git", "gh", "gitleaks"):
        assert f"where {tool} >nul" in text and f"echo ok       {tool}" in text and f"echo MISSING  {tool}" in text
    # a key is only ever a path: nothing prints, copies or loads the file it names
    commands = [line.strip().lower() for line in text.splitlines() if not line.strip().lower().startswith("rem")]
    for line in commands:
        assert not re.match(r"(type|more|copy|xcopy|certutil|ssh-add|ssh-keygen|findstr)\b", line), line
        assert "ssh-add" not in line and "ssh-keygen" not in line
    with_human = [line for line in commands if "%hum%" in line]
    assert with_human == ['echo set      hum=%hum% (a path only; used by the commands you type yourself)']
    assert [line for line in commands if "%rec%" in line and "exist" in line] == [
        'if exist "%rec%.pub" (echo ok       recording key %rec%) else (echo missing  recording key %rec%)']
    attributes = (ROOT / ".gitattributes").read_text(encoding="utf-8")
    assert "*.bat text eol=crlf" in attributes


@pytest.mark.req("SR-006")
def test_environment_script_adds_the_github_cli_to_the_path_after_the_activation():
    """activate.bat of an environment that is already active restores the PATH from before its first
    activation, so an entry added before the call is lost and gh is not found (27 Nov 2026)."""
    text = (OWNER / "factory-env.bat").read_bytes().decode("ascii")
    commands = [line.strip() for line in text.splitlines() if line.strip() and not line.strip().lower().startswith("rem")]
    path = [i for i, line in enumerate(commands) if line.lower().startswith('set "path=')]
    activation = [i for i, line in enumerate(commands) if "activate.bat" in line and line.lower().startswith("call ")]
    assert len(path) == 1 and len(activation) == 1
    assert commands[path[0]] == 'set "PATH=%FACTORY_GH_DIR%;%PATH%"'
    block_end = next(i for i in range(activation[0], len(commands)) if commands[i] == ")")
    assert path[0] > block_end                                                  # outside and after the whole if block
    assert path[0] < next(i for i, line in enumerate(commands) if line.startswith("where gh "))


# ------------------------------------------- only from a clean checkout of main

# every script that takes a key, the human one or the recording one, and merge_owner.py, which takes none but merges
KEY_SCRIPTS = SCRIPTS


def git(folder, *args):
    done = subprocess.run(["git", "-C", str(folder), "-c", "user.name=test", "-c", "user.email=test@example.invalid",
                           "-c", "commit.gpgsign=false", "-c", "core.autocrlf=false", *args], capture_output=True, text=True)
    assert done.returncode == 0, done.stderr
    return done.stdout.strip()


@pytest.fixture
def checkout(tmp_path):
    """A repository that looks like a clean checkout of main of the factory: one commit, the scripts of the owner in it."""
    folder = tmp_path / "factory"
    (folder / "tools" / "owner").mkdir(parents=True)
    (folder / "src" / "factory").mkdir(parents=True)
    (folder / "src" / "factory" / "__init__.py").write_bytes(b"")
    (folder / ".gitignore").write_bytes(b"__pycache__/\n")
    (folder / ".gitattributes").write_bytes(b"*.bat text eol=crlf\n")
    script = (OWNER / "factory-env.bat").read_bytes().decode("ascii")
    # nothing of this machine is activated by the tests: the environment of the copy does not exist
    venv = re.search(r'^set "FACTORY_VENV=.*"\r?$', script, flags=re.M).group(0).strip()
    script = script.replace(venv, f'set "FACTORY_VENV={tmp_path / "no-such-environment"}"')
    (folder / "tools" / "owner" / "factory-env.bat").write_bytes(script.encode("ascii"))
    git(tmp_path, "init", "-q", "-b", "main", str(folder))
    git(folder, "add", "-A")
    git(folder, "commit", "-q", "-m", "the released state")
    return folder


CHANGES = {
    "another branch": lambda folder: git(folder, "checkout", "-q", "-b", "wp/11-run-limit"),
    "detached HEAD": lambda folder: git(folder, "checkout", "-q", "--detach", "HEAD"),
    "changed file": lambda folder: (folder / "src" / "factory" / "__init__.py").write_bytes(b"CHANGED = True\n"),
    "staged change": lambda folder: ((folder / "src" / "factory" / "__init__.py").write_bytes(b"CHANGED = True\n"),
                                     git(folder, "add", "-A")),
    "new file": lambda folder: (folder / "src" / "factory" / "new_module.py").write_bytes(b"NEW = True\n"),
    "deleted file": lambda folder: (folder / ".gitattributes").unlink(),
}
SAYS = {"another branch": "not on main", "detached HEAD": "on no branch", "changed file": "not committed",
        "staged change": "not committed", "new file": "not committed", "deleted file": "not committed"}


@pytest.mark.req("SR-006")
def test_clean_checkout_of_main_is_accepted_and_ignored_files_do_not_count(checkout):
    assert common.checkout_problem(checkout) is None
    (checkout / "src" / "factory" / "__pycache__").mkdir()
    (checkout / "src" / "factory" / "__pycache__" / "x.pyc").write_bytes(b"x")
    assert common.checkout_problem(checkout) is None


@pytest.mark.req("SR-006")
@pytest.mark.parametrize("change", sorted(CHANGES))
def test_checkout_that_is_not_main_or_not_clean_is_refused_with_its_reason(checkout, change):
    """The finding of 28 Nov 2026: a script of the owner ran the uncommitted code of a work branch."""
    CHANGES[change](checkout)
    assert SAYS[change] in common.checkout_problem(checkout)
    with pytest.raises(SystemExit) as stopped:
        common.require_released_checkout(checkout)
    assert str(stopped.value).startswith("REFUSED: the factory checkout") and "Nothing was done" in str(stopped.value)


@pytest.mark.req("SR-006")
def test_detached_head_is_refused_also_at_the_commit_of_main(checkout):
    git(checkout, "checkout", "-q", "--detach", "main")
    assert git(checkout, "rev-parse", "HEAD") == git(checkout, "rev-parse", "main")
    assert "detached HEAD" in common.checkout_problem(checkout)


@pytest.mark.req("SR-006")
def test_folder_that_is_no_repository_or_only_lies_inside_one_is_refused(checkout, tmp_path):
    assert "not the top folder" in common.checkout_problem(tmp_path / "nothing-here")
    assert "not the top folder" in common.checkout_problem(checkout / "tools")


@pytest.mark.req("SR-006")
def test_a_filter_of_the_clone_is_refused_unless_the_owner_sets_it_alike_as_for_git_lfs(checkout, tmp_path, monkeypatch):
    own, ran = tmp_path / "owner.gitconfig", tmp_path / "ran"
    own.write_text('[user]\n\tname = t\n\temail = t@example.invalid\n[filter "up"]\n\tclean = tr a-z A-Z\n\trequired\n', encoding="utf-8")
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", str(own))
    (checkout / ".gitattributes").write_bytes(b"*.up filter=up\n")
    (checkout / "x.up").write_bytes(b"low\n")
    git(checkout, "add", ".")
    git(checkout, "commit", "-q", "-m", "a filtered file")
    git(checkout, "config", "filter.up.clean", "tr a-z A-Z")
    (checkout / "x.up").write_bytes(b"low\n")
    assert common.checkout_problem(checkout) is None
    for key in ("filter.up.clean", "filter.a=b.process"):
        git(checkout, "config", key, f'touch "{ran.as_posix()}"')
        (checkout / "x.up").write_bytes(b"new\n")                        # the same length: only then Git asks the filter
        assert repr(key) in common.checkout_problem(checkout) and "git config --local --edit" in common.checkout_problem(checkout)
        git(checkout, "config", "--unset-all", key)
    assert not ran.exists()


@pytest.mark.req("SR-006")
def test_a_key_that_is_not_utf_8_and_a_submodule_are_refused_by_their_own_reason(checkout):
    config = checkout / ".git" / "config"
    before = config.read_bytes()
    config.write_bytes(before + b'[filter "\xff"]\n\tclean = x\n')
    assert "not UTF-8" in common.checkout_problem(checkout)
    config.write_bytes(before)
    git(checkout, "update-index", "--add", "--cacheinfo", f"160000,{git(checkout, 'rev-parse', 'HEAD')},part")
    git(checkout, "commit", "-q", "-m", "a submodule")
    assert "it holds a submodule" in common.checkout_problem(checkout)


@pytest.mark.req("SR-006")
def test_python_environment_that_takes_the_factory_from_another_folder_is_refused(checkout, monkeypatch):
    """The environment of the owner installs the factory from his clone. One that points at another clone runs other code."""
    import factory
    assert common.package_problem(ROOT) is None                         # these tests run the code of their own checkout
    assert "takes the package factory from" in common.package_problem(checkout)
    with pytest.raises(SystemExit, match="takes the package factory from"):
        common.require_released_checkout(checkout)                       # the checkout itself is clean and on main
    monkeypatch.setattr(factory, "__path__", [str(checkout / "src" / "factory")])
    assert common.package_problem(checkout) is None
    common.require_released_checkout(checkout)                           # both hold: nothing is raised


@pytest.mark.req("SR-006")
@pytest.mark.parametrize("module,arguments", [
    (approve, ("hum",)), (decide, ("hum", "BLK-20261125T235619Z-f8e271", "retry", "Start once more.")),
    (approve_change, ("hum", REPO, RUN)), (reject_change, ("hum", REPO, RUN, "Not wanted.")),
    (merge_script, ("rec", REPO, RUN)), (forge_evidence, ("rec", RUN)), (verify_step, ("rec", REPO, RUN)),
    (run_task, ("rec", REPO)), (agent_trial, ("twice", "rec", REPO)), (owner, ("runs", "1", "--key", "rec")),
    (merge_owner, (REPO, "owner/new-task")),
])
def test_every_script_that_takes_a_key_stops_before_it_does_anything_when_the_checkout_is_refused(
        module, arguments, checkout, tmp_path, monkeypatch):
    """Human key, recording key, or no key but a merge: on a work branch, no script reads a record or asks GitHub."""
    git(checkout, "checkout", "-q", "-b", "wp/11-run-limit")
    monkeypatch.setattr(common, "FACTORY", checkout)
    monkeypatch.chdir(tmp_path)                                          # not a repository: a script that went on would fail otherwise
    with pytest.raises(SystemExit) as stopped:
        module.main(list(arguments))
    assert "REFUSED" in str(stopped.value) and "not on main" in str(stopped.value)


@pytest.mark.req("SR-006")
def test_the_guard_is_the_first_thing_every_script_with_a_key_does_and_help_still_works():
    for name in KEY_SCRIPTS:
        text = (OWNER / name).read_text(encoding="utf-8")
        body = text.split("def main(argv=None):\n")[1]
        assert body.startswith("    args = build_parser().parse_args(argv)\n    common.require_released_checkout()\n"), name
    text = (OWNER / "owner.py").read_text(encoding="utf-8")
    assert 'if args.command == "runs":' in text and text.count("common.require_released_checkout()") == 1
    for name in ("status", "shipped", "use"):                           # they take no key
        assert f'args.command == "{name}"' not in text
    with pytest.raises(SystemExit) as stopped:                          # the help text is shown from any checkout
        approve.main(["--help"])
    assert stopped.value.code == 0


def environment_script(checkout, tmp_path):
    """Call the copy of factory-env.bat of a checkout in a command prompt. Returns (output, variables after it)."""
    caller = tmp_path / "call-it.cmd"
    caller.write_bytes(("@echo off\r\n"
                        'set "S=left over"\r\nset "HUM=left over"\r\nset "REC=left over"\r\n'
                        f'call "{checkout}\\tools\\owner\\factory-env.bat"\r\n'
                        "echo EXIT=[%ERRORLEVEL%]\r\necho S=[%S%]\r\necho HUM=[%HUM%]\r\necho REC=[%REC%]\r\n"
                        "echo FACTORY_REPO=[%FACTORY_REPO%]\r\necho VIRTUAL_ENV=[%VIRTUAL_ENV%]\r\necho R=[%R%]\r\n").encode("ascii"))
    environment = {k: v for k, v in os.environ.items() if k.upper() != "VIRTUAL_ENV"}
    done = subprocess.run(["cmd", "/d", "/c", str(caller)], capture_output=True, text=True, env=environment, timeout=120,
                          stdin=subprocess.DEVNULL)
    values = dict(re.findall(r"^(\w+)=\[(.*)\]$", done.stdout, flags=re.M))
    return done.stdout + done.stderr, values


windows_only = pytest.mark.skipif(os.name != "nt", reason="factory-env.bat runs in the command prompt of Windows only")


@windows_only
@pytest.mark.req("SR-006")
def test_environment_script_sets_its_variables_from_a_clean_checkout_of_main(checkout, tmp_path):
    output, values = environment_script(checkout, tmp_path)
    assert "ok       factory checkout on main, nothing uncommitted" in output and "REFUSED" not in output
    assert values["EXIT"] == "0"
    assert values["S"] == str(checkout / "tools" / "owner") and values["FACTORY_REPO"] == str(checkout)
    assert values["HUM"].endswith("factory_human") and values["VIRTUAL_ENV"] == ""
    # no integration repository next to this checkout: the script says so and still ends (it ended with a syntax error before)
    assert "MISSING  R:" in output and values["R"] == ""
    integration = tmp_path / "factory-stage-a-integration"
    git(tmp_path, "init", "-q", "-b", "main", str(integration))
    git(integration, "remote", "add", "origin", "https://github.com/owner/trusscalc.git")
    output, values = environment_script(checkout, tmp_path)
    assert (values["EXIT"], values["R"]) == ("0", "owner/trusscalc") and "ok       R=owner/trusscalc" in output


@windows_only
@pytest.mark.req("SR-006")
@pytest.mark.parametrize("change", sorted(CHANGES))
def test_environment_script_refuses_and_sets_nothing_unless_the_checkout_is_clean_and_on_main(checkout, tmp_path, change):
    CHANGES[change](checkout)
    output, values = environment_script(checkout, tmp_path)
    assert output.count("REFUSED") == 1 and "Nothing was set" in output, output
    assert values == {"EXIT": "1", "S": "", "HUM": "", "REC": "", "FACTORY_REPO": "", "VIRTUAL_ENV": "", "R": ""}
    assert "ok       git" not in output                                  # it stopped before anything else


@windows_only
@pytest.mark.req("SR-006")
def test_environment_script_never_runs_or_prints_the_name_of_a_branch(checkout, tmp_path):
    git(checkout, "checkout", "-q", "-b", "x&echo.INJECTED&rem")
    output, values = environment_script(checkout, tmp_path)
    assert values["EXIT"] == "1" and "INJECTED" not in output and "another branch than main" in output


@pytest.mark.req("SR-006")
def test_environment_script_checks_the_checkout_before_it_activates_or_sets_anything_for_the_scripts():
    text = (OWNER / "factory-env.bat").read_bytes().decode("ascii")
    commands = [line.strip() for line in text.splitlines() if line.strip() and not line.strip().lower().startswith("rem")]
    refusal = commands.index("exit /b 1")
    assert commands[refusal + 1] == ":released"
    assert all("activate.bat" not in line and not line.lower().startswith("where ") for line in commands[:refusal])
    cleared = commands[commands.index('set "FACTORY_REFUSED="', commands.index("if not defined FACTORY_REFUSED goto :released")):refusal]
    assert {'set "S="', 'set "HUM="', 'set "REC="', 'set "FACTORY_RECORDING_KEY="', 'set "FACTORY_REPO="'} <= set(cleared)
    assert "symbolic-ref --short -q HEAD" in text and "status --porcelain" in text
    assert "%FACTORY_BRANCH%" not in text                               # the name of the branch is never expanded


@pytest.mark.support
def test_agents_file_binds_the_agent_to_its_own_clone_and_the_workflow_says_why():
    rules = (ROOT / "AGENTS.md").read_text(encoding="utf-8")
    rule = next(line for line in rules.splitlines() if line.startswith("9. "))
    # the clone of the agent lies in the home folder of its own Windows user since 5 Dec 2026 (D-5 of RC-003)
    assert "home folder of the Windows user `factory-agent`" in rule and "never in the owner's clone" in rule
    workflow = (ROOT / "docs" / "04-engineering-process" / "development-workflow.md").read_text(encoding="utf-8")
    assert "**Two working copies**" in workflow and "rule 9 of `AGENTS.md`" in workflow
    assert "REFUSED" in GUIDE.read_text(encoding="utf-8")


# ------------------------------------------------------------------ the guide

@pytest.mark.support
def test_guide_calls_the_scripts_from_tools_owner_and_holds_no_copy_of_their_code():
    text = GUIDE.read_text(encoding="utf-8")
    assert "```python" not in text
    for name in SCRIPTS + ("owner.py",):
        assert (f'python "%S%\\{name}"' in text and f'python "$env:S\\{name}"' in text) or name == "verify_step.py", name
        compile((OWNER / name).read_text(encoding="utf-8"), name, "exec")
    assert "factory-env.bat" in text and 'ssh-add -t 3600 "%HUM%"' in text and 'ssh-add -t 3600 "$env:HUM"' in text
    agent = text.split("## 15. The human key in a key agent")[1].split("## Open")[0]
    assert "every process that runs as your user can sign with it" in agent and "ADR-0005" in agent
    assert os.sep not in "".join(SCRIPTS)


# ------------------------------------------------- work package 11: use, trials

@pytest.mark.req("CR-009")
def test_owner_use_prints_the_sums_of_the_run_records_of_the_local_records_branch(monkeypatch):
    import yaml
    import factory.records_branch

    run = yaml.safe_load((ROOT / "tests" / "fixtures" / "records" / "valid" / "run.yaml").read_text(encoding="utf-8"))
    unknown = yaml.safe_load((ROOT / "tests" / "fixtures" / "records" / "valid" / "run-start-failed.yaml").read_text(encoding="utf-8"))
    asked = []

    class Records:
        def __init__(self, repo_dir):
            asked.append(repo_dir)

        def read_records(self):
            return [SimpleNamespace(kind="run", data=run), SimpleNamespace(kind="run", data=unknown),
                    SimpleNamespace(kind="blocker", data={})]

    monkeypatch.setattr(factory.records_branch, "RecordsBranch", Records)
    printed = []
    assert owner.use(SimpleNamespace(repo_dir="clone", repo=None), printed.append) == 0
    assert asked == ["clone"]
    lines = printed[0].splitlines()
    assert lines[2].split()[:8] == ["CRED-trusscalc-1", "claude-sonnet-5-5", "2", "1", "8", "387", "6534", "71932"]
    assert lines[2].split()[8] == "0.0372"
    assert "their use is not zero, it is not known" in printed[0] and "not a payment" in printed[0]


class TrialProject:
    """A project for the adapter `claude-code`, and what the scripts of the owner build, replaced by what needs no GitHub."""

    def __init__(self, tmp_path, monkeypatch, scenario="success"):
        from datetime import datetime, timezone

        import factory.adapters
        import factory.verification
        from factory.adapters import FakeClock
        from factory.adapters.claude_code import ClaudeCodeAdapter
        from helpers.fake_github import FakeGitHub
        from helpers.fake_platform import FakePlatform
        from helpers.packages import add_remote
        from helpers.records_project import FRAME
        from helpers.task_project import TaskProject

        self.project = TaskProject(tmp_path, frame=FRAME)
        self.remote = add_remote(self.project)
        self.project.git("push", "--quiet", "origin", "refs/heads/factory-records:refs/heads/factory-records")
        self.clock = FakeClock(datetime.now(timezone.utc).replace(microsecond=0))
        self.orders, self.options = {}, {}
        self.platform = FakePlatform(self.clock, work_orders=self.orders)
        self.platform.default_scenario = scenario
        github = FakeGitHub()
        github.variables["FACTORY_CREDENTIAL_ID"] = "CRED-trusscalc-1"
        outer = self

        class Adapter(ClaudeCodeAdapter):
            def start(self, work_order):
                outer.orders[work_order["run"]] = work_order
                return super().start(work_order)

        def get_adapter(name, **options):
            assert name == "claude-code"
            outer.options = options
            return Adapter(clock=outer.clock, platform=outer.platform, working_directory=tmp_path / "core",
                           sleep=lambda seconds: None, setup_margin_minutes=options.get("setup_margin_minutes", 10))

        (tmp_path / "core").mkdir()
        monkeypatch.setattr(factory.adapters, "get_adapter", get_adapter)
        monkeypatch.setattr(factory.verification, "GhCli", lambda name: github)
        monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "state"))
        self.printed = []

    def trial(self, name, task="TASK-0001"):
        self.project.approve(task)
        return agent_trial.trial(name, self.project.repo, REPO, self.project.factory, task, 0, self.printed.append,
                                 sleep=lambda seconds: self.clock.advance(2))

    def records(self, kind):
        return [r.data for r in self.project.records.read_records() if r.kind == kind]


@pytest.mark.req("IR-008")
def test_trial_twice_sends_two_dispatches_for_one_run_identifier_and_the_agent_runs_once(tmp_path, monkeypatch):
    made = TrialProject(tmp_path, monkeypatch)
    run_id = made.trial("twice")
    assert len(made.platform.dispatches) == 2 and made.platform.dispatches[0] == made.platform.dispatches[1]
    assert len(made.platform.platform_runs(run_id)) == 2 and made.platform.executions(run_id) == 1
    (run,) = made.records("run")
    assert run["outcome"] == "completed" and run["provenance"]["credential"] == "CRED-trusscalc-1"
    assert made.printed[-1] == f"run of the trial twice: {run_id}"
    assert made.options["repo"] == REPO                                   # the adapter is asked for by its name, for this repository


@pytest.mark.req("IR-008")
def test_trial_again_sends_a_second_start_that_dispatches_nothing(tmp_path, monkeypatch):
    made = TrialProject(tmp_path, monkeypatch)
    run_id = made.trial("again")
    assert len(made.platform.dispatches) == 1 and f"second start: Started(run_id='{run_id}')" in made.printed
    assert made.records("run")[0]["outcome"] == "completed"


@pytest.mark.req("SR-008", "DR-021")
def test_trial_mismatch_writes_a_work_order_with_another_access_than_the_repository_holds(tmp_path, monkeypatch):
    """The job of a real run refuses such a work order; here the simulated job is told to behave so."""
    made = TrialProject(tmp_path, monkeypatch, scenario="order_refused")
    run_id = made.trial("mismatch")
    (order,) = made.records("workorder")
    assert order["credential"] == agent_trial.OTHER_ACCESS != "CRED-trusscalc-1"
    (run,) = made.records("run")
    assert (run["id"], run["outcome"], run["reason"]["code"], run["started"]) == (run_id, "failed", "start_failed", "not started")
    assert [b["reason"]["code"] for b in made.records("blocker")] == ["start_failed"]


@pytest.mark.req("IR-006")
def test_trial_job_timeout_gives_the_job_no_margin_over_the_step(tmp_path, monkeypatch):
    made = TrialProject(tmp_path, monkeypatch, scenario="slow")
    made.trial("job-timeout")
    assert made.options["setup_margin_minutes"] == 0
    assert made.platform.dispatches[0]["job_minutes"] == made.platform.dispatches[0]["agent_minutes"] == "20"


@pytest.mark.req("FR-066")
def test_trial_refused_dispatches_on_a_branch_without_the_workflow(tmp_path, monkeypatch):
    made = TrialProject(tmp_path, monkeypatch)
    made.platform.refuse_dispatch = True
    run_id = made.trial("refused")
    assert made.options["default_branch"] == "factory-records"
    (run,) = made.records("run")
    assert (run["id"], run["reason"]["code"]) == (run_id, "start_failed")
    assert [b["event"]["kind"] for b in made.records("blocker")] == ["start_refused"]


@pytest.mark.support
def test_two_dispatches_at_once_fail_only_if_both_fail():
    sent = []
    platform = SimpleNamespace(dispatch=lambda inputs: sent.append(inputs))
    agent_trial.dispatching_twice(platform)
    platform.dispatch({"run_id": RUN})
    assert sent == [{"run_id": RUN}] * 2

    def failing(inputs):
        raise ConnectionError("refused")

    platform = SimpleNamespace(dispatch=failing)
    agent_trial.dispatching_twice(platform)
    with pytest.raises(ConnectionError):
        platform.dispatch({"run_id": RUN})
