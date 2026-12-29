"""A project the command line `factory` can be run against, without a model and without GitHub.

The project is a temporary repository with throwaway keys and a bare
repository as its remote. The agent is the test adapter, or, with
`platform=True`, the adapter of a real agent in front of the simulated
platform of `helpers.fake_platform`. GitHub is a fake that does what the
platform does by itself: a pull request that is opened starts one run of
`verify-trusted`, which ends after a number of looks, and a label that is
added lets `approval-gate` pass.

`factory()` calls `factory.cli.main` in this process and returns the exit
code and both channels. What a real call takes from the machine is replaced:
the guard of the factory checkout passes (the tests of the guard itself use
the real one), a person sits at standard input, and a pause moves the clock
of the test instead of waiting.
"""

import json
import re
import subprocess
from datetime import datetime, timezone
from pathlib import Path

import jsonschema

import factory.adapters
import factory.verification
from factory.adapters import FakeClock
from factory.cli import app as cli_main, commands, output
from factory.application import guard, key_agent, seams
from factory.merge import RECHECK_LABEL, shipped_files
from helpers.fake_github import REPOSITORY, FakeGitHub
from helpers.packages import add_remote, scanner
from helpers.records_project import FRAME, public
from helpers.task_project import TASK, TEST_FRAME, TaskProject

ROOT = Path(__file__).resolve().parents[2]
SCHEMAS = ROOT / "schemas" / "cli"
REPO = "owner/trusscalc"
FIRST_RUN = 45480000001
DONE, OK, BAD = "completed", "success", "failure"


class WorkingGitHub(FakeGitHub):
    """The fake of GitHub, with what the platform does by itself."""

    def __init__(self, project, remote, verification="passed", looks=1):
        super().__init__()
        self.project, self.remote = project, remote
        self.verification = verification          # how `verify-trusted` ends: passed or failed
        self.looks = looks                        # how often a run is seen in progress before it has ended
        self.verifications = []                   # the pull request of every verification run that was started
        self._left = {}

    def create_pull_request(self, branch, base, title, body):
        self.heads[branch] = self._remote_git("rev-parse", f"refs/heads/{branch}")
        pull = super().create_pull_request(branch, base, title, body)
        if branch.startswith("owner/"):               # both required checks pass on an owner change (ADR-0009)
            for name in ("verify-trusted", "approval-gate"):
                self.add_check(pull["head"]["sha"], name)
            return pull
        number = FIRST_RUN + len(self.runs)
        self.add_run(number, pull["number"], pull["head"]["sha"], [("in_progress", None)])
        self.verifications.append(pull["number"])
        self._left[number] = self.looks
        return pull

    def open_pull_requests(self, branch):
        """A push to the branch of an open pull request moves its head and starts `verify-trusted` again."""
        pulls = super().open_pull_requests(branch)
        for pull in pulls:
            head = self._remote_git("rev-parse", f"refs/heads/{branch}")
            if head != pull["head"]["sha"]:
                pull["head"]["sha"] = head
                number = FIRST_RUN + len(self.runs)
                self.add_run(number, pull["number"], head, [("in_progress", None)])
                self._left[number] = self.looks
        return pulls

    def workflow_runs(self, workflow):
        for number, left in list(self._left.items()):
            if left > 0:
                self._left[number] = left - 1
                continue
            del self._left[number]
            self._finish(number)
        return super().workflow_runs(workflow)

    def _finish(self, number):
        """The run of `verify-trusted` ends, uploads its result and leaves its check on the head."""
        run = next(r for r in self.runs if r["id"] == number)
        pull = next(p for p in self.pulls if run["display_title"] == f"verify-trusted pr-{p['number']} {p['head']['sha']}")
        _, task, run_id = pull["head"]["ref"].split("/")
        order = next(r.data for r in self.project.read() if r.kind == "workorder" and r.data["run"] == run_id)
        passed = self.verification == "passed"
        run["attempts"] = [(DONE, OK if passed else BAD)]
        self.add_result(number, {
            "schema": "factory/result/1", "repository_id": REPOSITORY["id"], "run": {"id": number, "attempt": 1},
            "task": task, "run_ref": run_id, "pull_request": pull["number"], "implementation_commit": pull["head"]["sha"],
            "definition_commit": order["base_commit"], "test_state": order["starts_from"]["states"]["tests"],
            "result": "passed" if passed else "failed", "environment": {"runner": "ubuntu-24.04", "python": "3.12.16"},
            "tests": {"total": 3, "failed": 0 if passed else 1, "errors": 0, "skipped": 0},
            **({} if passed else {"failed_tests": ["tests.acceptance.test_truss_forces::test_forces"]})})
        self.add_check(pull["head"]["sha"], "verify-trusted", OK if passed else BAD)

    def add_label(self, pull_request, label):
        super().add_label(pull_request, label)
        if label == RECHECK_LABEL:                # `approval-gate` runs again and passes
            head = next(p for p in self.pulls if p["number"] == pull_request)["head"]["sha"]
            self.add_check(head, "approval-gate", started=f"2026-11-25T10:{20 + len(self.checks[head]):02d}:00Z")

    def merge_pull_request(self, pull_request, head):
        super().merge_pull_request(pull_request, head)
        next(p for p in self.pulls if p["number"] == pull_request)["merged_at"] = "2026-11-25T11:00:00Z"


class Answer:
    """What one call of `factory` gave back."""

    def __init__(self, code, out, err, arguments):
        self.code, self.raw_out, self.err, self.arguments = code, out, err, arguments
        # The first line of every output names the project, or that the call spans the registry. It is kept apart, so that
        # a test of what a subcommand says looks at `out` as before; `project_line` and `json_project` hold what was taken off.
        first, _, rest = out.partition("\n")
        named = re.sub(r"\x1b\[[0-9;]*m", "", first).startswith(("project: ", "projects: "))
        self.project_line = re.sub(r"\x1b\[[0-9;]*m", "", first) if named else None
        self.out = rest if named else out
        self.json_project = None

    @property
    def text(self):
        return self.out + self.err

    @property
    def next(self):
        lines = [line for line in self.out.splitlines() if line.startswith("Next: ")]
        assert len(lines) == 1, f"exactly one line Next: is expected in\n{self.out}"
        step, *below = self.out[self.out.index(lines[0]):].rstrip().splitlines()
        assert all(re.match(r"  (cmd|PowerShell|cmd and PowerShell|bash): ", line) for line in below), "only its commands follow the line Next:"
        return "\n".join([step.removeprefix("Next: "), *below])

    @property
    def json(self):
        """The one JSON object of standard output, checked against the schemas of schemas/cli/."""
        made = json.loads(self.out)               # fails if standard output is anything but one JSON object
        assert len(self.out.strip().splitlines()) == 1 and self.project_line is None
        check_json(made)
        self.json_project = made["data"].pop("project", None)     # with --json the project is a field of the data
        return made

    def __repr__(self):
        return f"factory {' '.join(self.arguments)} -> {self.code}\n--- out\n{self.out}--- err\n{self.err}"


def schema(name):
    return json.loads((SCHEMAS / f"{name.replace(' ', '-')}.schema.json").read_text(encoding="utf-8"))


def check_json(made):
    """The object has the form of section 5, and its data the form of its subcommand."""
    jsonschema.validate(made, schema("envelope"), cls=jsonschema.Draft202012Validator)
    if made["command"]:
        jsonschema.validate(made["data"], schema(made["command"]), cls=jsonschema.Draft202012Validator)
    else:
        assert made["data"] == {}
    assert cli_main.EXIT_CODES[made["outcome"]] in (0, 1, 2, 3, 4, 130)


class CliProject:
    """A project, its remote, the fake of GitHub, and `factory` called against them."""

    def __init__(self, tmp_path, monkeypatch, capsys, *, verification="passed", looks=1, platform=False, identifier="trusscalc"):
        self.tmp, self.capsys, self.monkeypatch = tmp_path, capsys, monkeypatch
        frame = (FRAME if platform else TEST_FRAME).replace(b"project: trusscalc", f"project: {identifier}".encode())
        self.project = TaskProject(tmp_path, frame=frame)
        self.project.commit("main", shipped_files())
        self.remote = add_remote(self.project)
        self.project.git("push", "--quiet", "origin", "refs/heads/factory-records:refs/heads/factory-records")
        self.github = WorkingGitHub(self.project, self.remote, verification, looks)
        self.github.set_up(public(self.project.human))
        self.clock = FakeClock(datetime.now(timezone.utc).replace(microsecond=0))
        self.pauses = 0
        self.platform = None
        if platform:
            self._agent_on_the_platform()
        else:
            self.adapter = factory.adapters.get_adapter("test", clock=self.clock, default_scenario="success", run_minutes=1)
            self.asked_for = []

            def get_adapter(name, **options):
                assert name == "test", name
                self.asked_for.append(options)
                return self.adapter

            monkeypatch.setattr(factory.adapters, "get_adapter", get_adapter)

        self.role_adapter = factory.adapters.get_role_adapter("test", clock=self.clock)     # the Reviewer of `plan run` (RC-016)
        monkeypatch.setattr(seams, "_role_adapter", lambda access, clock: self.role_adapter)
        monkeypatch.setattr(factory.verification, "GhCli", lambda name, *more: self.github)
        monkeypatch.setattr(seams, "new_clock", lambda: self.clock)
        monkeypatch.setattr(seams, "sleep", self.pause)
        monkeypatch.setattr(seams, "stdin_is_terminal", lambda: True)
        monkeypatch.setattr(seams, "package_scanner", scanner)
        monkeypatch.setattr(guard, "problem", lambda folder=None: None)
        monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "state"))
        monkeypatch.setenv("USERPROFILE", str(tmp_path / "home"))           # no configuration file of this machine
        monkeypatch.setenv("FACTORY_HUMAN_KEY", str(self.project.human))
        monkeypatch.setenv("FACTORY_RECORDING_KEY", str(self.project.factory))
        for name in ("FACTORY_PROJECT", "FACTORY_GH", "NO_COLOR", commands.ASSISTANT_KEY_VARIABLE, commands.API_BILLING_KEY_VARIABLE):
            monkeypatch.delenv(name, raising=False)
        monkeypatch.setattr(key_agent, "ask", lambda: (2, ""))             # no ssh-agent of this machine is asked
        monkeypatch.chdir(self.project.repo)

    def _agent_on_the_platform(self):
        """The adapter of a real agent in front of the simulated platform: no model, no GitHub."""
        from factory.adapters.claude_code import ClaudeCodeAdapter
        from helpers.fake_platform import FakePlatform

        self.orders = {}
        self.platform = FakePlatform(self.clock, work_orders=self.orders)
        self.github.variables["FACTORY_CREDENTIAL_ID"] = "CRED-trusscalc-1"
        (self.tmp / "core").mkdir()
        outer = self

        class Adapter(ClaudeCodeAdapter):
            def start(self, work_order):
                outer.orders[work_order["run"]] = work_order
                return super().start(work_order)

        self.adapter = Adapter(clock=self.clock, platform=self.platform, working_directory=self.tmp / "core",
                               sleep=lambda seconds: None)
        self.monkeypatch.setattr(factory.adapters, "get_adapter", lambda name, **options: self.adapter)

    def pause(self, seconds):
        self.pauses += 1
        self.clock.advance(2)

    # ------------------------------------------------------------------ calls

    def factory(self, *arguments, repo=True):
        """Call `factory` with these arguments, in the folder of the project. Returns an `Answer`."""
        arguments = [str(a) for a in arguments] + (["--repo", REPO] if repo else [])
        if arguments[0] == "serve" and "--port" not in arguments:
            arguments += ["--port", "0"]                  # any free port: tests run side by side, and `serve` binds its port first
        self.capsys.readouterr()
        code = cli_main.main(arguments)
        captured = self.capsys.readouterr()
        return Answer(code, captured.out, captured.err, arguments)

    def in_a_terminal(self):
        """From now on the output is that of a terminal."""
        self.monkeypatch.setattr(output, "is_terminal", lambda stream: True)

    # ---------------------------------------------------------------- records

    def records(self, kind=None):
        return [r for r in self.project.read() if kind is None or r.kind == kind]

    def ids(self):
        return [r.id for r in self.project.read()]

    def run_id(self):
        return self.records("workorder")[-1].data["run"]

    def pull_main(self):
        """What the owner does after a merge: bring the local default branch to the one of the remote."""
        self.project.git("pull", "--quiet", "--ff-only", "origin", "main")

    def remote_main(self):
        return subprocess.run(["git", "-C", str(self.remote), "rev-parse", "refs/heads/main"],
                              capture_output=True, text=True, check=True).stdout.strip()

    def to_evidence(self, task=TASK):
        """Approve the states of a task and run it to its evidence or blocker, through `factory`. Returns the run."""
        assert self.factory("approve", "task", task).code == 0
        answer = self.factory("run", task)
        assert answer.code in (0, 1), answer
        return self.run_id()


def other_project(tmp_path, identifier="beamcheck"):
    """A second project with its own identifier and remote, for the tests of several projects (RC-012)."""
    frame = TEST_FRAME.replace(b"project: trusscalc", f"project: {identifier}".encode())
    (tmp_path / identifier).mkdir()
    project = TaskProject(tmp_path / identifier, frame=frame)
    project.commit("main", shipped_files())
    add_remote(project)
    project.git("push", "--quiet", "origin", "refs/heads/factory-records:refs/heads/factory-records")
    return project
