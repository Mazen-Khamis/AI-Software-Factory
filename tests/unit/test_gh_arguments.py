"""Tests of the arguments the factory passes to `gh`, and of what it says when `gh` fails.

`gh api` sends POST as soon as a parameter is given with `-f` or `-F` and no
method is named. GitHub answers a POST to a reading endpoint with 404. The
first real change of the owner (OC-01, 29 Nov 2026) was refused for this:
`GhCommand.result_file` listed the artifacts of a run with `-F per_page=100`
and without `--method GET`. Only the path of an owner change calls it in the
job `approval-gate`, so no merge of a task had met it. The message was
"gh api -H failed: gh: Not Found (HTTP 404)", which named neither the
endpoint nor the method.

Here `gh` is replaced by a function that records its arguments. Three things
are tested, and no call goes to GitHub:

- every class that calls `gh api` is asked for everything it reads, and every
  reading call with a parameter names the method GET: the rule for a merge,
  its copy the gate script, `factory.verification.GhCli` and the platform of
  the adapter `claude-code`;
- every call of `GhCli` and of `GhPlatform`, reading or writing, is compared
  with an explicit list of arguments (GH_CLI_CALLS, GH_PLATFORM_CALLS). The
  list names every method of the interface, so a new call fails until it is
  written down here;
- a call of `gh` that fails names the method, the endpoint and the exit status
  in the core (`factory.gh_call`). The gate script is a shipped file and keeps
  its message until the next release of the shipped files.
"""

import importlib.util
import io
import json
import subprocess
import sys
import zipfile
from pathlib import Path

import pytest

from factory import bounded_run, gh_call, merge_rule, verification
from factory.adapters import claude_code
from factory.application import answer
from factory.merge import SHIPPED

COPY = SHIPPED / ".factory" / "gate" / "approval_gate.py"
REPO, RUN, COMMIT = "owner/trusscalc", 45490000001, "4" * 40
R = f"repos/{REPO}"
ACCEPT = ["-H", "Accept: application/vnd.github+json"]
GET = ["api", "--method", "GET", *ACCEPT]
PAGES = ["api", "--paginate", "--slurp", "--method", "GET", *ACCEPT]
AGENT_WORKFLOW = claude_code.WORKFLOW
BODY = "the body of a comment, which no message may repeat"
SETTING = {"enforce_admins": True}                          # a body of a setting goes on standard input, never on the command line


@pytest.fixture(autouse=True)
def bounded_calls_are_recorded_too(monkeypatch):
    """The calls with a hard limit go through `bounded_run.run`; here they reach the same stand-in as every other call."""
    monkeypatch.setattr(bounded_run, "run", lambda command, seconds, **more: subprocess.run(command))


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


# What GitHub answers in form, by the end of the endpoint. Enough for every caller to go on to its next call.
ANSWERS = {
    "/artifacts": {"artifacts": [{"name": "result", "id": 7, "created_at": "2026-11-29T10:00:00Z"}]},
    "/actions/policies": {"total_count": 1, "policies": [{"id": 5}]},
    "/actions/variables/FACTORY_AGENT": {"value": "claude-code"},
    "/approval-gate.yml/runs": {"total_count": 1, "workflow_runs": []},
    "/branches/owner%2Ftopic": {"commit": {"sha": COMMIT, "commit": {"tree": {"sha": "5" * 40}}}},
    "/factory-agent.yml/runs": {"total_count": 0, "workflow_runs": []},
    "/attempts/1/jobs": {"jobs": []},
    "/annotations": [],
    "/branches": [{"name": "main"}],
}


class RecordedGh:
    """Stands in for `subprocess.run`: keeps every command and answers as GitHub would in form.

    With `status` and `stderr` every call fails as `gh` fails; with `error` no call can be run at all.
    """

    def __init__(self, status=0, stderr=b"", error=None):
        self.commands, self.status, self.stderr, self.error = [], status, stderr, error

    def __call__(self, command, **options):
        args = list(command[1:])
        self.commands.append(args)
        if self.error is not None:
            raise self.error
        if self.status:
            return subprocess.CompletedProcess(command, self.status, b"", self.stderr)
        return subprocess.CompletedProcess(command, 0, self.answer(args, options), b"")

    def answer(self, args, options) -> bytes:
        if args == ["--version"]:
            return b"gh version 2.102.0 (2026-11-01)\n"
        if args[:2] == ["attestation", "verify"]:
            return b'[{"verificationResult": {}}]'
        if args[:2] == ["attestation", "download"]:
            (Path(options["cwd"]) / "sha256-result.jsonl").write_bytes(b"{}\n")
            return b""
        path = next((arg for arg in args if arg.startswith(("repos/", "users/")) or arg == "user"), "").split("?")[0]
        if path.endswith("/zip"):
            return archive()
        for end, answer in ANSWERS.items():
            if path.endswith(end) and "--slurp" not in args:
                return json.dumps(answer).encode()
        return b"[]" if "--slurp" in args else b"{}"

    def api_calls(self):
        return [args for args in self.commands if args and args[0] == "api"]


def with_parameter(args):
    return any(arg in ("-f", "-F", "--field", "--raw-field") for arg in args)


def method_of(args):
    return args[args.index("--method") + 1] if "--method" in args else None


def path_of(args):
    return next(arg for arg in args if arg.startswith("repos/")).removeprefix(f"repos/{REPO}/")


# ------------------------------------------------ reading calls with a parameter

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
            gh.event_policies, lambda: gh.variable("FACTORY_AGENT"), lambda: gh.workflow_run_count("approval-gate.yml"),
            gh.rulesets, lambda: gh.ruleset(1), gh.fork_pr_approval, gh.actions_permissions, gh.selected_actions],         (module.GitHubError, KeyError, TypeError)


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
              {"pulls", "actions/workflows/verify-trusted.yml/runs", "actions/workflows/approval-gate.yml/runs",
               f"commits/{COMMIT}/check-runs", "rulesets"}),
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


# --------------------------------------------- every call, against an explicit list

class Call:
    """One method of an interface: how the test calls it, and the commands `gh` must be given for it, in order.

    `reads` says whether the method only reads. `asked` is how its first command is named when it fails.
    """

    def __init__(self, name, make, commands, reads, asked):
        self.name, self.make, self.commands, self.reads, self.asked = name, make, commands, reads, asked


FILE, BUNDLE, ROOT_FILE = Path("result.json"), Path("bundle.jsonl"), Path("trusted_root.jsonl")
IDENTITY = f"https://github.com/{REPO}/.github/workflows/verify-trusted.yml@refs/heads/main"

GH_CLI_CALLS = [
    Call("repository", lambda gh: gh.repository(), [["api", *ACCEPT, R]], True, f"gh api GET {R}"),
    Call("create_repository", lambda gh: gh.create_repository({"name": "plates"}),
         [["api", "--method", "POST", *ACCEPT, "user/repos", "--input", "-"]], False, "gh api POST user/repos"),
    Call("branches", lambda gh: gh.branches(), [[*GET, f"{R}/branches"]], True, f"gh api GET {R}/branches"),
    Call("open_pull_requests", lambda gh: gh.open_pull_requests("task/TASK-0001"),
         [["api", *ACCEPT, f"{R}/pulls", "--method", "GET", "-f", "state=open", "-f", "head=owner:task/TASK-0001"]],
         True, f"gh api GET {R}/pulls"),
    Call("pull_requests", lambda gh: gh.pull_requests(),
         [[*PAGES, f"{R}/pulls", "-f", "state=all", "-F", "per_page=100"]], True, f"gh api GET {R}/pulls"),
    Call("latest_pull_requests", lambda gh: gh.latest_pull_requests(),
         [["api", *ACCEPT, f"{R}/pulls", "--method", "GET", "-f", "state=all", "-f", "sort=updated", "-f", "direction=desc",
           "-F", "per_page=100"]], True, f"gh api GET {R}/pulls"),
    Call("pull_request_files", lambda gh: gh.pull_request_files(11),
         [[*PAGES, f"{R}/pulls/11/files", "-F", "per_page=100"]], True, f"gh api GET {R}/pulls/11/files"),
    Call("create_pull_request", lambda gh: gh.create_pull_request("task/TASK-0001", "main", "the title", BODY),
         [["api", *ACCEPT, f"{R}/pulls", "--method", "POST", "-f", "head=task/TASK-0001", "-f", "base=main",
           "-f", "title=the title", "-f", f"body={BODY}"]], False, f"gh api POST {R}/pulls"),
    Call("workflow_runs", lambda gh: gh.workflow_runs("verify-trusted.yml"),
         [[*PAGES, f"{R}/actions/workflows/verify-trusted.yml/runs", "-f", "event=pull_request_target", "-F", "per_page=100"]],
         True, f"gh api GET {R}/actions/workflows/verify-trusted.yml/runs"),
    Call("run_attempt", lambda gh: gh.run_attempt(RUN, 2),
         [["api", *ACCEPT, f"{R}/actions/runs/{RUN}/attempts/2"]], True, f"gh api GET {R}/actions/runs/{RUN}/attempts/2"),
    Call("workflow_run_count", lambda gh: gh.workflow_run_count("approval-gate.yml"),
         [["api", *ACCEPT, f"{R}/actions/workflows/approval-gate.yml/runs", "--method", "GET", "-F", "per_page=1"]],
         True, f"gh api GET {R}/actions/workflows/approval-gate.yml/runs"),
    Call("result_file", lambda gh: gh.result_file(RUN),
         [["api", *ACCEPT, f"{R}/actions/runs/{RUN}/artifacts"], ["api", f"{R}/actions/artifacts/7/zip"]],
         True, f"gh api GET {R}/actions/runs/{RUN}/artifacts"),
    Call("rulesets", lambda gh: gh.rulesets(), [["api", *ACCEPT, f"{R}/rulesets", "--method", "GET", "-F", "per_page=100"]],
         True, f"gh api GET {R}/rulesets"),
    Call("ruleset", lambda gh: gh.ruleset(1), [["api", *ACCEPT, f"{R}/rulesets/1"]], True, f"gh api GET {R}/rulesets/1"),
    Call("fork_pr_approval", lambda gh: gh.fork_pr_approval(),
         [["api", *ACCEPT, f"{R}/actions/permissions/fork-pr-contributor-approval"]], True,
         f"gh api GET {R}/actions/permissions/fork-pr-contributor-approval"),
    Call("actions_permissions", lambda gh: gh.actions_permissions(),
         [["api", *ACCEPT, f"{R}/actions/permissions"]], True, f"gh api GET {R}/actions/permissions"),
    Call("selected_actions", lambda gh: gh.selected_actions(),
         [["api", *ACCEPT, f"{R}/actions/permissions/selected-actions"]], True, f"gh api GET {R}/actions/permissions/selected-actions"),
    Call("set_fork_pr_approval", lambda gh: gh.set_fork_pr_approval(SETTING),
         [["api", "--method", "PUT", *ACCEPT, f"{R}/actions/permissions/fork-pr-contributor-approval", "--input", "-"]], False,
         f"gh api PUT {R}/actions/permissions/fork-pr-contributor-approval"),
    Call("set_actions_permissions", lambda gh: gh.set_actions_permissions(SETTING),
         [["api", "--method", "PUT", *ACCEPT, f"{R}/actions/permissions", "--input", "-"]], False,
         f"gh api PUT {R}/actions/permissions"),
    Call("set_selected_actions", lambda gh: gh.set_selected_actions(SETTING),
         [["api", "--method", "PUT", *ACCEPT, f"{R}/actions/permissions/selected-actions", "--input", "-"]], False,
         f"gh api PUT {R}/actions/permissions/selected-actions"),
    Call("set_branch_protection", lambda gh: gh.set_branch_protection("main", SETTING),
         [["api", "--method", "PUT", *ACCEPT, f"{R}/branches/main/protection", "--input", "-"]], False,
         f"gh api PUT {R}/branches/main/protection"),
    Call("set_enforce_admins", lambda gh: (gh.set_enforce_admins("main", False), gh.set_enforce_admins("main", True)),
         [["api", "--method", "DELETE", *ACCEPT, f"{R}/branches/main/protection/enforce_admins"],
          ["api", "--method", "POST", *ACCEPT, f"{R}/branches/main/protection/enforce_admins"]], False,
         f"gh api DELETE {R}/branches/main/protection/enforce_admins"),
    Call("token_scopes", lambda gh: gh.token_scopes(), [["api", "--method", "GET", "--include", "user"]], True, "gh api GET user"),
    Call("create_ruleset", lambda gh: gh.create_ruleset(SETTING),
         [["api", "--method", "POST", *ACCEPT, f"{R}/rulesets", "--input", "-"]], False, f"gh api POST {R}/rulesets"),
    Call("update_ruleset", lambda gh: gh.update_ruleset(1, SETTING),
         [["api", "--method", "PUT", *ACCEPT, f"{R}/rulesets/1", "--input", "-"]], False, f"gh api PUT {R}/rulesets/1"),
    Call("set_workflow_permissions", lambda gh: gh.set_workflow_permissions(SETTING),
         [["api", "--method", "PUT", *ACCEPT, f"{R}/actions/permissions/workflow", "--input", "-"]], False,
         f"gh api PUT {R}/actions/permissions/workflow"),
    Call("set_security", lambda gh: gh.set_security(SETTING),
         [["api", "--method", "PATCH", *ACCEPT, R, "--input", "-"]], False, f"gh api PATCH {R}"),
    Call("create_event_policy", lambda gh: gh.create_event_policy(SETTING),
         [["api", "--method", "POST", *ACCEPT, f"{R}/actions/policies", "--input", "-"]], False, f"gh api POST {R}/actions/policies"),
    Call("gh_version", lambda gh: gh.gh_version(), [["--version"]], True, "gh --version"),
    Call("attestation_verify", lambda gh: gh.attestation_verify(FILE, REPO, IDENTITY, bundle=BUNDLE, trusted_root=ROOT_FILE),
         [["attestation", "verify", str(FILE), "--repo", REPO, "--cert-identity", IDENTITY, "--deny-self-hosted-runners",
           "--format", "json", "--bundle", str(BUNDLE), "--custom-trusted-root", str(ROOT_FILE)]],
         True, "gh attestation verify"),
    Call("attestation_bundle", lambda gh: gh.attestation_bundle(FILE, REPO),
         [["attestation", "download", str(FILE.resolve()), "--repo", REPO]], True, "gh attestation download"),
    Call("trusted_root", lambda gh: gh.trusted_root(), [["attestation", "trusted-root"]], True, "gh attestation trusted-root"),
    Call("add_label", lambda gh: gh.add_label(11, "factory"),
         [["api", *ACCEPT, f"{R}/issues/11/labels", "--method", "POST", "-f", "labels[]=factory"]],
         False, f"gh api POST {R}/issues/11/labels"),
    Call("remove_label", lambda gh: gh.remove_label(11, "needs review"),
         [["api", "--method", "DELETE", *ACCEPT, f"{R}/issues/11/labels/needs%20review"]],
         False, f"gh api DELETE {R}/issues/11/labels/needs%20review"),
    Call("comment", lambda gh: gh.comment(11, BODY),
         [["api", *ACCEPT, f"{R}/issues/11/comments", "--method", "POST", "-f", f"body={BODY}"]],
         False, f"gh api POST {R}/issues/11/comments"),
    Call("close_pull_request", lambda gh: gh.close_pull_request(11),
         [["api", *ACCEPT, f"{R}/pulls/11", "--method", "PATCH", "-f", "state=closed"]], False, f"gh api PATCH {R}/pulls/11"),
    Call("branch", lambda gh: gh.branch("owner/topic"),
         [["api", *ACCEPT, f"{R}/branches/owner%2Ftopic"]], True, f"gh api GET {R}/branches/owner%2Ftopic"),
    Call("check_runs", lambda gh: gh.check_runs(COMMIT),
         [[*PAGES, f"{R}/commits/{COMMIT}/check-runs", "-F", "per_page=100"]], True, f"gh api GET {R}/commits/{COMMIT}/check-runs"),
    Call("branch_protection", lambda gh: gh.branch_protection("main"),
         [["api", *ACCEPT, f"{R}/branches/main/protection"]], True, f"gh api GET {R}/branches/main/protection"),
    Call("merge_pull_request", lambda gh: gh.merge_pull_request(11, COMMIT),
         [["pr", "merge", "11", "--repo", REPO, "--merge", "--match-head-commit", COMMIT]], False, "gh pr merge"),
    Call("branch_rules", lambda gh: gh.branch_rules("main"),
         [[*GET, f"{R}/rules/branches/main"]], True, f"gh api GET {R}/rules/branches/main"),
    Call("workflow_permissions", lambda gh: gh.workflow_permissions(),
         [[*GET, f"{R}/actions/permissions/workflow"]], True, f"gh api GET {R}/actions/permissions/workflow"),
    Call("signing_keys", lambda gh: gh.signing_keys("owner"),
         [[*GET, "users/owner/ssh_signing_keys"]], True, "gh api GET users/owner/ssh_signing_keys"),
    Call("account", lambda gh: gh.account(), [[*GET, "user"]], True, "gh api GET user"),
    Call("event_policies", lambda gh: gh.event_policies(),
         [[*GET, f"{R}/actions/policies?per_page=100"], [*GET, f"{R}/actions/policies/5"]],
         True, f"gh api GET {R}/actions/policies"),
    Call("variable", lambda gh: gh.variable("FACTORY_AGENT"),
         [[*GET, f"{R}/actions/variables/FACTORY_AGENT"]], True, f"gh api GET {R}/actions/variables/FACTORY_AGENT"),
]

GH_PLATFORM_CALLS = [
    Call("runs", lambda gh: gh.runs("RUN-0001"),
         [[*GET, f"{R}/actions/workflows/{AGENT_WORKFLOW}/runs", "--paginate", "--slurp",
           "-f", "event=workflow_dispatch", "-F", "per_page=100"]], True, f"gh api GET {R}/actions/workflows/{AGENT_WORKFLOW}/runs"),
    Call("latest", lambda gh: gh.latest(),
         [[*GET, f"{R}/actions/workflows/{AGENT_WORKFLOW}/runs", "-f", "event=workflow_dispatch", "-F", "per_page=100"]],
         True, f"gh api GET {R}/actions/workflows/{AGENT_WORKFLOW}/runs"),
    Call("attempt", lambda gh: gh.attempt(RUN),
         [[*GET, f"{R}/actions/runs/{RUN}/attempts/1"]], True, f"gh api GET {R}/actions/runs/{RUN}/attempts/1"),
    Call("jobs", lambda gh: gh.jobs(RUN),
         [[*GET, f"{R}/actions/runs/{RUN}/attempts/1/jobs", "-F", "per_page=100"]],
         True, f"gh api GET {R}/actions/runs/{RUN}/attempts/1/jobs"),
    Call("annotations", lambda gh: gh.annotations(7),
         [[*GET, f"{R}/check-runs/7/annotations", "-F", "per_page=100"]], True, f"gh api GET {R}/check-runs/7/annotations"),
    Call("artifact", lambda gh: gh.artifact(RUN, "result"),
         [[*GET, f"{R}/actions/runs/{RUN}/artifacts", "-F", "per_page=100"], ["api", f"{R}/actions/artifacts/7/zip"]],
         True, f"gh api GET {R}/actions/runs/{RUN}/artifacts"),
    Call("dispatch", lambda gh: gh.dispatch({"run_id": "RUN-0001", "turns": "30"}),
         [["workflow", "run", AGENT_WORKFLOW, "--repo", REPO, "--ref", "main", "-f", "run_id=RUN-0001", "-f", "turns=30"]],
         False, "gh workflow run"),
    Call("cancel", lambda gh: gh.cancel(RUN), [["run", "cancel", str(RUN), "--repo", REPO]], False, "gh run cancel"),
]

# The class, the module whose `subprocess.run` it calls, its interface, its error, and its list.
LISTED = {
    "GhCli": (verification.GhCli, verification, verification.GitHub, verification.GitHubError, GH_CLI_CALLS),
    "GhPlatform": (claude_code.GhPlatform, claude_code, claude_code.Platform, claude_code.PlatformError, GH_PLATFORM_CALLS),
}
EVERY_CALL = [pytest.param(name, call, id=f"{name}.{call.name}") for name, entry in LISTED.items() for call in entry[4]]

# `GhCommand` of the rule for a merge, which the gate script holds as a copy. `asked` is not used: its
# message is that of the shipped file and changes with the next release of the shipped files (finding O-30).
GH_COMMAND_CALLS = [
    Call("repository", lambda gh: gh.repository(), [], True, None),              # from the environment of the job, no call
    Call("gh_version", lambda gh: gh.gh_version(), [["--version"]], True, None),
    Call("workflow_runs", lambda gh: gh.workflow_runs("verify-trusted.yml"),
         [[*PAGES, f"{R}/actions/workflows/verify-trusted.yml/runs", "-f", "event=pull_request_target", "-F", "per_page=100"]],
         True, None),
    Call("run_attempt", lambda gh: gh.run_attempt(RUN, 2), [["api", *ACCEPT, f"{R}/actions/runs/{RUN}/attempts/2"]], True, None),
    Call("pull_request_files", lambda gh: gh.pull_request_files(11), [[*PAGES, f"{R}/pulls/11/files", "-F", "per_page=100"]], True, None),
    Call("result_file", lambda gh: gh.result_file(RUN),
         [[*GET, f"{R}/actions/runs/{RUN}/artifacts", "-F", "per_page=100"], ["api", f"{R}/actions/artifacts/7/zip"]], True, None),
    Call("attestation_verify", lambda gh: gh.attestation_verify(FILE, REPO, IDENTITY, bundle=BUNDLE, trusted_root=ROOT_FILE),
         [["attestation", "verify", str(FILE), "--repo", REPO, "--cert-identity", IDENTITY, "--deny-self-hosted-runners",
           "--format", "json", "--bundle", str(BUNDLE), "--custom-trusted-root", str(ROOT_FILE)]], True, None),
]


@pytest.mark.req("FR-033")
@pytest.mark.parametrize("load", [lambda: merge_rule, load_copy], ids=["the rule for a merge", "the gate script"])
def test_every_call_of_gh_command_passes_gh_exactly_the_listed_arguments(load, monkeypatch):
    """The module and the copy the job `approval-gate` runs; the list names every public method of the class."""
    module = load()
    made = module.GhCommand
    assert {name for name in vars(made) if not name.startswith("_")} == {call.name for call in GH_COMMAND_CALLS}
    for call in GH_COMMAND_CALLS:
        gh = RecordedGh()
        monkeypatch.setattr(module.subprocess, "run", gh)
        call.make(made(REPO, 1100000001, "main"))
        assert gh.commands == call.commands, call.name
        for args in call.commands:
            if args[0] == "api":
                assert gh_call.api_method(args) == "GET", f"gh {' '.join(args)} reads and would be sent as POST"


@pytest.mark.req("IR-041", "IR-008")
@pytest.mark.parametrize("name", list(LISTED))
def test_the_list_of_calls_names_every_method_of_the_interface(name):
    """A method added to `GitHub` or `Platform` fails here until its arguments are written into the list."""
    made, _, interface, _, calls = LISTED[name]
    listed = [call.name for call in calls]
    assert len(listed) == len(set(listed))
    assert set(listed) == set(interface.__abstractmethods__)
    public = {method for method in vars(made) if not method.startswith("_") and callable(vars(made)[method])}
    assert public == set(listed), "the class calls gh in a method the interface does not have"


@pytest.mark.req("IR-041", "IR-008")
@pytest.mark.parametrize("name, call", EVERY_CALL)
def test_every_call_passes_gh_exactly_the_listed_arguments(name, call, monkeypatch):
    made, module, _, _, _ = LISTED[name]
    gh = RecordedGh()
    monkeypatch.setattr(module.subprocess, "run", gh)

    call.make(made(REPO))

    assert gh.commands == call.commands


@pytest.mark.req("FR-033", "IR-041", "IR-008")
@pytest.mark.parametrize("name, call", EVERY_CALL)
def test_every_listed_call_of_gh_api_sends_the_method_its_kind_needs(name, call):
    """Over the list itself: what reads is sent as GET, with a parameter only if GET is named; what writes names its method."""
    for args in call.commands:
        if args[0] != "api":
            continue
        if call.reads:
            assert gh_call.api_method(args) == "GET", f"gh {' '.join(args)} reads and would be sent as POST"
            assert not with_parameter(args) or method_of(args) == "GET"
        else:
            assert method_of(args) in ("POST", "PATCH", "PUT", "DELETE"), f"gh {' '.join(args)} writes and names no method"
    if not call.reads:
        assert call.name in ("create_repository", "create_pull_request", "add_label", "remove_label", "comment", "close_pull_request",
                             "merge_pull_request", "dispatch", "cancel", "set_branch_protection", "set_enforce_admins", "create_ruleset", "update_ruleset",
                             "set_workflow_permissions", "set_security", "create_event_policy", "set_fork_pr_approval",
                             "set_actions_permissions", "set_selected_actions")


# ------------------------------------------------------- what a failed call says

@pytest.mark.support
@pytest.mark.parametrize("args, name", [
    (["api", "-H", "Accept: x", f"{R}/actions/runs/1/artifacts", "-F", "per_page=100"], f"gh api POST {R}/actions/runs/1/artifacts"),
    (["api", "--method", "GET", "-H", "Accept: x", f"{R}/actions/runs/1/artifacts", "-F", "per_page=100"],
     f"gh api GET {R}/actions/runs/1/artifacts"),
    (["api", f"{R}/actions/artifacts/7/zip"], f"gh api GET {R}/actions/artifacts/7/zip"),
    (["api", "-X", "patch", f"{R}/pulls/11", "-f", "state=closed"], f"gh api PATCH {R}/pulls/11"),
    (["api", "--paginate", "--slurp", "--method", "GET", f"{R}/pulls?state=all", "--jq", ".[0]"], f"gh api GET {R}/pulls"),
    (["api", "--input", "body.json", f"{R}/pulls"], f"gh api POST {R}/pulls"),
    (["api"], "gh api GET"),
    (["pr", "merge", "11", "--repo", REPO], "gh pr merge"),
    (["run", "cancel", "45490000001"], "gh run cancel"),
    (["attestation", "trusted-root"], "gh attestation trusted-root"),
    (["--version"], "gh --version"),
    ([], "gh"),
], ids=["the call of OC-01", "the call of OC-01, fixed", "no method and no parameter", "the short option", "a query and a filter",
        "a body from a file", "no endpoint", "pr merge", "run cancel", "a word with a hyphen", "version", "nothing"])
def test_a_call_is_named_by_method_and_endpoint_and_never_by_a_parameter(args, name):
    """`gh api` is named with the method it sends; the first case is what OC-01 would have been told."""
    assert gh_call.call_name(args) == name
    assert gh_call.failed(args, 1, b"gh: Not Found (HTTP 404)\n") == f"{name} failed with exit status 1: gh: Not Found (HTTP 404)"
    assert gh_call.not_run(args, FileNotFoundError("gh")) == f"{name} could not be run: FileNotFoundError"


@pytest.mark.req("FR-084", "FR-066")
@pytest.mark.parametrize("name, call", EVERY_CALL)
def test_every_failed_call_names_method_endpoint_and_exit_status(name, call, monkeypatch):
    made, module, _, error, _ = LISTED[name]
    monkeypatch.setattr(module.subprocess, "run", RecordedGh(status=3, stderr=b"gh: Bad Gateway (HTTP 502)\n"))

    with pytest.raises(error) as failed:
        call.make(made(REPO))

    assert str(failed.value) == f"{call.asked} failed with exit status 3: gh: Bad Gateway (HTTP 502)"
    assert BODY not in str(failed.value) and "Accept" not in str(failed.value)


@pytest.mark.req("FR-084", "FR-066")
@pytest.mark.parametrize("name, call", EVERY_CALL)
def test_every_call_that_cannot_be_run_names_what_was_asked_and_why_it_did_not_run(name, call, monkeypatch):
    """No exit status exists when `gh` never ran. The command line tells a missing `gh` by this text."""
    made, module, _, error, _ = LISTED[name]
    monkeypatch.setattr(module.subprocess, "run", RecordedGh(error=FileNotFoundError("gh")))
    with pytest.raises(error) as missing:
        call.make(made(REPO))
    assert str(missing.value) == f"{call.asked} could not be run: FileNotFoundError"

    monkeypatch.setattr(module.subprocess, "run", RecordedGh(error=subprocess.TimeoutExpired("gh", 300)))
    with pytest.raises(error) as late:
        call.make(made(REPO))
    assert str(late.value) == f"{call.asked} could not be run: TimeoutExpired"


@pytest.mark.req("FR-084")
def test_command_line_still_tells_a_missing_gh_from_an_answer_of_github(monkeypatch):
    monkeypatch.setattr(verification.subprocess, "run", RecordedGh(error=FileNotFoundError("gh")))
    with pytest.raises(verification.GitHubError) as missing:
        verification.GhCli(REPO).pull_requests()
    assert answer.translate(missing.value).code == "tool_missing"

    monkeypatch.setattr(verification.subprocess, "run", RecordedGh(status=1, stderr=b"gh: Bad Gateway (HTTP 502)"))
    with pytest.raises(verification.GitHubError) as unreadable:
        verification.GhCli(REPO).pull_requests()
    problem = answer.translate(unreadable.value)
    assert problem.code == "github_error" and f"gh api GET {R}/pulls failed with exit status 1" in str(problem)


@pytest.mark.req("FR-084")
def test_only_the_answer_404_of_github_counts_as_not_there_and_not_a_number_in_the_endpoint(monkeypatch):
    """The message names the endpoint now, and a pull request can have the number 404."""
    cli = verification.GhCli(REPO)
    monkeypatch.setattr(verification.subprocess, "run", RecordedGh(status=1, stderr=b"gh: Not Found (HTTP 404)"))
    cli.remove_label(11, "factory")                                      # the label is not there: nothing to remove
    assert cli.branch_protection("main") is None

    monkeypatch.setattr(verification.subprocess, "run", RecordedGh(status=1, stderr=b"gh: Bad Gateway (HTTP 502)"))
    with pytest.raises(verification.GitHubError, match="issues/404/labels/factory failed with exit status 1"):
        cli.remove_label(404, "factory")
    with pytest.raises(verification.GitHubError, match="HTTP 502"):
        verification.GhCli("owner/project-404").branch_protection("main")


@pytest.mark.req("FR-066")
def test_platform_takes_a_refusal_from_what_gh_said_and_not_from_a_number_in_the_endpoint(monkeypatch):
    monkeypatch.setattr(claude_code.subprocess, "run", RecordedGh(status=1, stderr=b"gh: Not Found (HTTP 404)"))
    with pytest.raises(claude_code.PlatformError) as refused:
        claude_code.GhPlatform(REPO).attempt(RUN)
    assert refused.value.refused is True

    monkeypatch.setattr(claude_code.subprocess, "run", RecordedGh(status=1, stderr=b"dial tcp: no such host"))
    with pytest.raises(claude_code.PlatformError) as lost:
        claude_code.GhPlatform("owner/HTTP-404").attempt(RUN)
    assert lost.value.refused is False and "HTTP-404/actions/runs" in str(lost.value)
