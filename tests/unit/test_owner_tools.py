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
SCRIPTS = ("approve.py", "approve_change.py", "decide.py", "forge_evidence.py", "merge.py", "reject_change.py",
           "run_task.py", "verify_step.py")
HUMAN_KEY_SCRIPTS = ("approve.py", "approve_change.py", "decide.py", "reject_change.py")

sys.path.insert(0, str(OWNER))
import approve            # noqa: E402
import approve_change     # noqa: E402
import common             # noqa: E402
import decide             # noqa: E402
import forge_evidence     # noqa: E402
import merge as merge_script   # noqa: E402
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
    assert vars(parse(run_task, "rec", REPO)) == {"repo_dir": ".", "key": "rec", "repo": REPO, "task": "TASK-0001", "wait": 30}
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
    assert set(commands) == {"status", "runs", "shipped"}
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


# ------------------------------------------------------------------ the guide

@pytest.mark.support
def test_guide_calls_the_scripts_from_tools_owner_and_holds_no_copy_of_their_code():
    text = GUIDE.read_text(encoding="utf-8")
    assert "```python" not in text
    for name in SCRIPTS + ("owner.py",):
        assert f"python %S%\\{name}" in text or name == "verify_step.py", name
        compile((OWNER / name).read_text(encoding="utf-8"), name, "exec")
    assert "factory-env.bat" in text and "ssh-add -t 3600 %HUM%" in text
    agent = text.split("## 15. The human key in a key agent")[1].split("## Open")[0]
    assert "every process that runs as your user can sign with it" in agent and "ADR-0005" in agent
    assert os.sep not in "".join(SCRIPTS)
