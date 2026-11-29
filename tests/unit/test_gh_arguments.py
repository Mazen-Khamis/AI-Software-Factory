"""Tests of the arguments the factory passes to `gh api`.

`gh api` sends POST as soon as a parameter is given with `-f` or `-F` and no
method is named. GitHub answers a POST to a reading endpoint with 404. The
first real change of the owner (OC-01, 29 Nov 2026) was refused for this:
`GhCommand.result_file` listed the artifacts of a run with `-F per_page=100`
and without `--method GET`. Only the path of an owner change calls it in the
job `approval-gate`, so no merge of a task had met it.

Here `gh` is replaced by a function that records its arguments. Every class
that calls `gh api` is asked for everything it reads: the rule for a merge,
its copy the gate script, `factory.verification.GhCli` and the platform of
the adapter `claude-code`. No call goes to GitHub.
"""

import importlib.util
import io
import json
import subprocess
import sys
import zipfile

import pytest

from factory import merge_rule, verification
from factory.adapters import claude_code
from factory.merge import SHIPPED

COPY = SHIPPED / ".factory" / "gate" / "approval_gate.py"
REPO, RUN, COMMIT = "owner/trusscalc", 45490000001, "4" * 40


def load_copy():
    spec = importlib.util.spec_from_file_location("approval_gate_for_gh_arguments", COPY)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module                    # dataclasses look their module up by its name
    spec.loader.exec_module(module)
    return module


def archive() -> bytes:
    data = io.BytesIO()
    with zipfile.ZipFile(data, "w") as zipped:
        zipped.writestr("result.json", "{}")
    return data.getvalue()


class RecordedGh:
    """Stands in for `subprocess.run`: keeps every command and answers as GitHub would in form."""

    def __init__(self):
        self.commands = []

    def __call__(self, command, **_):
        args = list(command[1:])
        self.commands.append(args)
        path = next((arg for arg in args if arg.startswith(("repos/", "users/")) or arg == "user"), "")
        if path.endswith("/zip"):
            answer = archive()
        elif path.split("?")[0].endswith("/artifacts"):
            answer = json.dumps({"artifacts": [{"name": "result", "id": 7, "created_at": "2026-11-29T10:00:00Z"}]}).encode()
        else:
            answer = b"[]" if "--slurp" in args else b"{}"
        return subprocess.CompletedProcess(command, 0, answer, b"")

    def api_calls(self):
        return [args for args in self.commands if args and args[0] == "api"]


def with_parameter(args):
    return any(arg in ("-f", "-F", "--field", "--raw-field") for arg in args)


def method_of(args):
    return args[args.index("--method") + 1] if "--method" in args else None


def path_of(args):
    return next(arg for arg in args if arg.startswith("repos/")).removeprefix(f"repos/{REPO}/")


def ask(calls, errors):
    """Make every call. An answer of another form than the caller expects is its own matter, not of this test."""
    for call in calls:
        try:
            call()
        except errors:
            pass


def rule_reads(module):
    gh = module.GhCommand(REPO, 1100000001, "main")
    return [lambda: gh.workflow_runs("verify-trusted.yml"), lambda: gh.run_attempt(RUN, 1), lambda: gh.result_file(RUN)], module.GitHubError


def cli_reads(module):
    gh = module.GhCli(REPO)
    return [gh.repository, lambda: gh.open_pull_requests("task/TASK-0001"), gh.pull_requests,
            lambda: gh.workflow_runs("verify-trusted.yml"), lambda: gh.run_attempt(RUN, 1), lambda: gh.result_file(RUN),
            lambda: gh.branch("main"), lambda: gh.check_runs(COMMIT), lambda: gh.branch_protection("main"),
            lambda: gh.branch_rules("main"), gh.workflow_permissions, lambda: gh.signing_keys("owner"), gh.account,
            gh.event_policies, lambda: gh.variable("FACTORY_AGENT")], (module.GitHubError, KeyError, TypeError)


def platform_reads(module):
    gh = module.GhPlatform(REPO)
    return [lambda: gh.runs("RUN-0001"), lambda: gh.attempt(RUN), lambda: gh.jobs(RUN), lambda: gh.annotations(7),
            lambda: gh.artifact(RUN, "result")], module.PlatformError


CALLERS = {
    "the rule for a merge": (lambda: merge_rule, rule_reads,
                             {"actions/workflows/verify-trusted.yml/runs", f"actions/runs/{RUN}/artifacts"}),
    "the gate script": (load_copy, rule_reads,
                        {"actions/workflows/verify-trusted.yml/runs", f"actions/runs/{RUN}/artifacts"}),
    "GhCli": (lambda: verification, cli_reads,
              {"pulls", "actions/workflows/verify-trusted.yml/runs", f"commits/{COMMIT}/check-runs"}),
    "the platform of claude-code": (lambda: claude_code, platform_reads,
                                    {f"actions/workflows/{claude_code.WORKFLOW}/runs", f"actions/runs/{RUN}/attempts/1/jobs",
                                     "check-runs/7/annotations", f"actions/runs/{RUN}/artifacts"}),
}


@pytest.mark.req("FR-033")
@pytest.mark.parametrize("caller", list(CALLERS))
def test_every_reading_call_of_gh_api_with_a_parameter_names_the_method_get(caller, monkeypatch):
    load, reads, expected = CALLERS[caller]
    module, gh = load(), RecordedGh()
    monkeypatch.setattr(module.subprocess, "run", gh)
    calls, errors = reads(module)
    ask(calls, errors)

    assert len(gh.api_calls()) >= len(calls)
    with_parameters = [args for args in gh.api_calls() if with_parameter(args)]
    assert {path_of(args) for args in with_parameters} == expected       # the test looks at the calls it means to
    for args in with_parameters:
        assert method_of(args) == "GET", f"gh {' '.join(args)} would be sent as POST"
    for args in gh.api_calls():                                          # and nothing that reads names another method
        assert method_of(args) in (None, "GET"), f"gh {' '.join(args)}"


@pytest.mark.req("FR-033")
@pytest.mark.parametrize("load", [lambda: merge_rule, load_copy], ids=["the rule for a merge", "the gate script"])
def test_result_file_lists_the_artifacts_of_the_run_with_get_and_reads_the_result(load, monkeypatch):
    """The call OC-01 was refused at, in the module and in the copy the job `approval-gate` runs."""
    module, gh = load(), RecordedGh()
    monkeypatch.setattr(module.subprocess, "run", gh)

    assert module.GhCommand(REPO, 1100000001, "main").result_file(RUN) == b"{}"

    listing, download = gh.commands
    assert listing[0] == "api" and f"repos/{REPO}/actions/runs/{RUN}/artifacts" in listing
    assert listing[listing.index("-F") + 1] == "per_page=100"
    assert method_of(listing) == "GET", f"gh {' '.join(listing)} would be sent as POST"
    assert download == ["api", f"repos/{REPO}/actions/artifacts/7/zip"]


@pytest.mark.req("FR-033")
def test_every_writing_call_of_gh_api_names_its_method(monkeypatch):
    """A call that writes says so itself; none leaves the method to what `gh` makes of its parameters."""
    gh = RecordedGh()
    monkeypatch.setattr(verification.subprocess, "run", gh)
    cli = verification.GhCli(REPO)
    cli.create_pull_request("task/TASK-0001", "main", "title", "body")
    cli.add_label(11, "factory")
    cli.remove_label(11, "factory")
    cli.comment(11, "body")
    cli.close_pull_request(11)

    assert [method_of(args) for args in gh.api_calls()] == ["POST", "POST", "DELETE", "POST", "PATCH"]
