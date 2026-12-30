"""Verification and evidence: the pull request, the result of `verify-trusted`, the evidence record.

Specifications: docs/03-architecture/spec/github-and-ci.md, sections 4 and 6.1;
ADR-0003; ADR-0004; record formats, section 6 (evidence).

The core opens the pull request of a task branch. That starts the workflow
`verify-trusted` of the project. The core then only looks: it finds the run by
its name, applies the rule on attempts, downloads `result.json`, verifies its
attestation and compares every value with what it knows from trusted sources.
Only then does it write the evidence record, with the result file, the bundle
of the attestation and the trusted root, so that the evidence can be verified
again later without GitHub (DR-025).

All access to GitHub goes through the interface `GitHub`. Its implementation
`GhCli` calls the command line of GitHub with the owner's login. Nothing in
this module holds or passes a secret.

One rule, one implementation (github-and-ci.md, section 6.2): how the runs of
a pull request are found, the rule on attempts, the identity of the signer
workflow and the check of the certificate are the functions of
`factory.merge_rule`, which `approval-gate` runs as a copy. This module calls
them and does not repeat them.

What the core trusts, and where it takes it from (ADR-0004, point 3):

    base commit, approved test state, task, run     the work order
    implementation commit                           the run record the core wrote
    pull request and its head                       the pull request the core opened
    repository identifier                           the repository, asked through the API
    run and attempt                                 the run the core found by its name

A failed or not executable verification, and a result that fails one of these
checks, gives a blocker and no evidence (FR-083, FR-084).
"""

from __future__ import annotations

import io
import json
import re
import subprocess
import tempfile
import urllib.parse
import zipfile
from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

from factory import bounded_run, gh_call
from factory.adapters import Clock
from factory.merge_rule import GitHubError, attempts_of, certificate_problem, run_name, signer_identity
from factory import plan as plan_module
from factory.programs import program
from factory.records import RecordError, load_record, new_record_id
from factory.records_branch import Record, RecordsBranch
from factory.status import read_task
from factory.task_branch import BRANCH_NAME, branch_name

WORKFLOW = "verify-trusted.yml"
WORKFLOW_PATH = f".github/workflows/{WORKFLOW}"
ARTIFACT = "result"
GH_MINIMUM = (2, 102, 0)
VERIFICATION_BLOCKERS = ("verification_failed", "verification_not_executable")
EVIDENCE_FILES = ("evidence.yaml", "result.json", "bundle.jsonl", "trusted_root.jsonl")


class ResultRefused(Exception):
    """The result of a verification run does not count. Names the condition that failed."""


# ------------------------------------------------------------------ interface

class GitHub(ABC):
    """What the core needs from GitHub. Implemented by `GhCli`, and by a fake in the unit tests."""

    @abstractmethod
    def repository(self) -> dict[str, Any]:
        """`id` (numeric), `full_name` (`owner/name`) and `default_branch` of the project repository."""

    @abstractmethod
    def create_repository(self, body: dict[str, Any]) -> dict[str, Any]:
        """Create a repository in the account of the login (FR-200); returns it as `repository` does."""

    @abstractmethod
    def branches(self) -> list[str]:
        """The names of the first branches of the repository; none if it is empty."""

    @abstractmethod
    def open_pull_requests(self, branch: str) -> list[dict[str, Any]]:
        """The open pull requests whose head is this branch of the repository."""

    @abstractmethod
    def pull_requests(self) -> list[dict[str, Any]]:
        """Every pull request of the repository, open, closed or merged, as the API reports it. It only reads."""

    @abstractmethod
    def latest_pull_requests(self) -> list[dict[str, Any]]:
        """The hundred pull requests that changed last, open, closed and merged, in one request."""

    @abstractmethod
    def create_pull_request(self, branch: str, base: str, title: str, body: str) -> dict[str, Any]:
        """Open a pull request. Returns it, with `number`, `html_url` and `head.sha`."""

    @abstractmethod
    def workflow_runs(self, workflow: str) -> list[dict[str, Any]]:
        """The runs of a workflow file started by `pull_request_target`."""

    @abstractmethod
    def workflow_run_count(self, workflow: str) -> int:
        """How often a workflow file has run in the repository, whatever started it and however it ended."""

    @abstractmethod
    def run_attempt(self, run_id: int, attempt: int) -> dict[str, Any]:
        """One attempt of a run, with `status`, `conclusion` and `html_url`."""

    @abstractmethod
    def pull_request_files(self, pull_request: int) -> list[str]:
        """The paths a pull request changes, a renamed file under both of its names (SR-052, proposed)."""

    @abstractmethod
    def result_file(self, run_id: int) -> bytes | None:
        """`result.json` from the artifact `result` of the latest attempt of a run, or None."""

    @abstractmethod
    def gh_version(self) -> tuple[int, ...]:
        """Version of the command line that verifies attestations."""

    @abstractmethod
    def attestation_verify(self, file: Path, repo: str, cert_identity: str, *, bundle: Path | None = None,
                           trusted_root: Path | None = None) -> list[dict[str, Any]]:
        """Verify the attestation of a file. Returns the verified attestations; raises GitHubError if none verifies.

        With `bundle` and `trusted_root` the verification uses only these two files.
        """

    @abstractmethod
    def attestation_bundle(self, file: Path, repo: str) -> bytes:
        """The bundle of the attestation of a file, as JSON lines."""

    @abstractmethod
    def trusted_root(self) -> bytes:
        """The trusted root, taken from GitHub itself, as JSON lines."""

    # What the approval, the rejection and the merge of a change need (factory.merge).

    @abstractmethod
    def add_label(self, pull_request: int, label: str) -> None:
        """Add a label to a pull request. The event `labeled` starts `approval-gate` again."""

    @abstractmethod
    def remove_label(self, pull_request: int, label: str) -> None:
        """Remove a label from a pull request. A label that is not there is no error."""

    @abstractmethod
    def comment(self, pull_request: int, body: str) -> None:
        """Write a comment on a pull request."""

    @abstractmethod
    def close_pull_request(self, pull_request: int) -> None:
        """Close a pull request without merging it. Its branch stays."""

    @abstractmethod
    def branch(self, branch: str) -> dict[str, str]:
        """`sha` of the commit at the head of a branch of the repository, and `tree` of that commit."""

    @abstractmethod
    def check_runs(self, commit: str) -> list[dict[str, Any]]:
        """The check runs of a commit, with `name`, `status`, `conclusion`, `started_at` and `app`."""

    @abstractmethod
    def branch_protection(self, branch: str) -> dict[str, Any] | None:
        """The protection rule of a branch as the API reports it, or None if the branch has none."""

    @abstractmethod
    def merge_pull_request(self, pull_request: int, head: str) -> None:
        """Merge a pull request with a merge commit, only if its head is still this commit."""

    # What the check of a project needs (factory.project_setup). All of it only reads.

    @abstractmethod
    def branch_rules(self, branch: str) -> list[dict[str, Any]]:
        """The rules of the active rulesets that apply to a branch, each with its `type`."""

    @abstractmethod
    def workflow_permissions(self) -> dict[str, Any]:
        """`default_workflow_permissions` and `can_approve_pull_request_reviews` of the repository."""

    @abstractmethod
    def signing_keys(self, account: str) -> list[dict[str, Any]]:
        """The SSH signing keys of a GitHub account, as GitHub publishes them, each with its `key`."""

    @abstractmethod
    def account(self) -> dict[str, Any]:
        """The account of the login the core works with, with its `plan` if GitHub reports one."""

    @abstractmethod
    def event_policies(self) -> list[dict[str, Any]]:
        """Every policy of Actions of the repository in full, as the API reports each one, with its
        `enforcement`, `conditions` and `rules`. Raises GitHubError if one of them cannot be read."""

    # What a work order needs (factory.runs; model provider, section 2). It only reads.

    @abstractmethod
    def variable(self, name: str) -> str:
        """The value of a variable of Actions of the repository. A variable is not a secret.
        Raises GitHubError if the variable does not exist or cannot be read."""

    # The baseline of github-and-ci.md 7 and 8, read and set by `factory init` (IR-029). Every setter sends the body as it is.

    @abstractmethod
    def rulesets(self) -> list[dict[str, Any]]:
        """The rulesets of the repository, as the API lists them (id, name, enforcement)."""

    @abstractmethod
    def ruleset(self, ruleset_id: int) -> dict[str, Any]:
        """One ruleset in full: conditions, rules and bypass actors."""

    @abstractmethod
    def fork_pr_approval(self) -> dict[str, Any]:
        """`GET …/actions/permissions/fork-pr-contributor-approval`: which workflows from forks need approval."""

    @abstractmethod
    def actions_permissions(self) -> dict[str, Any]:
        """`GET …/actions/permissions`: whether Actions is enabled and which actions are allowed."""

    @abstractmethod
    def selected_actions(self) -> dict[str, Any]:
        """`GET …/actions/permissions/selected-actions`: the selection, when `allowed_actions` is `selected`."""

    @abstractmethod
    def set_branch_protection(self, branch: str, body: dict[str, Any]) -> None:
        """`PUT …/branches/{branch}/protection`."""

    @abstractmethod
    def set_enforce_admins(self, branch: str, enabled: bool) -> None:
        """`POST` or `DELETE …/branches/{branch}/protection/enforce_admins`: this one setting of the rule and nothing else."""

    @abstractmethod
    def token_scopes(self) -> frozenset[str] | None:
        """The scopes of the login of `gh`, from the header `X-OAuth-Scopes`; None if GitHub names none (a fine-grained token)."""

    @abstractmethod
    def set_fork_pr_approval(self, body: dict[str, Any]) -> None:
        """`PUT …/actions/permissions/fork-pr-contributor-approval`."""

    @abstractmethod
    def set_actions_permissions(self, body: dict[str, Any]) -> None:
        """`PUT …/actions/permissions`."""

    @abstractmethod
    def set_selected_actions(self, body: dict[str, Any]) -> None:
        """`PUT …/actions/permissions/selected-actions`."""

    @abstractmethod
    def create_ruleset(self, body: dict[str, Any]) -> dict[str, Any]:
        """`POST …/rulesets`."""

    @abstractmethod
    def update_ruleset(self, ruleset_id: int, body: dict[str, Any]) -> None:
        """`PUT …/rulesets/{id}`."""

    @abstractmethod
    def set_workflow_permissions(self, body: dict[str, Any]) -> None:
        """`PUT …/actions/permissions/workflow`."""

    @abstractmethod
    def set_security(self, body: dict[str, Any]) -> None:
        """`PATCH /repos/{o}/{r}` with `security_and_analysis`."""

    @abstractmethod
    def create_event_policy(self, body: dict[str, Any]) -> dict[str, Any]:
        """`POST …/actions/policies`."""


PROTECTION_LIMIT = 30          # seconds for a call that is made while the protection of a branch may be lifted


class GhCli(GitHub):
    """`GitHub` through `gh` with the login the owner gave `gh`: REST, and `gh pr merge` for the merge."""

    def __init__(self, repo: str, executable: str = "gh") -> None:
        if not re.fullmatch(r"[\w.-]+/[\w.-]+", repo):
            raise ValueError(f"{repo!r} is not a repository of the form owner/name")
        self.repo = repo
        self.executable = executable

    def _run(self, *args: str, cwd: Path | None = None, binary: bool = False, limit: int | None = None) -> Any:
        """`limit`: a call that must end within these seconds, also where a child of `gh` holds its output."""
        try:
            result = bounded_run.run([program(self.executable), *args], limit) if limit else subprocess.run(
                [program(self.executable), *args], cwd=cwd, stdin=subprocess.DEVNULL, capture_output=True, timeout=300)
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise GitHubError(gh_call.not_run(args, exc)) from None
        if result.returncode != 0:
            raise GitHubError(gh_call.failed(args, result.returncode, result.stderr))
        return result.stdout if binary else result.stdout.decode("utf-8", errors="replace")

    def _api(self, path: str, *args: str, limit: int | None = None) -> Any:
        return json.loads(self._run("api", "-H", "Accept: application/vnd.github+json", f"repos/{self.repo}{path}", *args, limit=limit))

    def _send(self, method: str, path: str, body: dict[str, Any]) -> Any:
        return self._send_to(method, f"repos/{self.repo}{path}", body)

    def _send_to(self, method: str, endpoint: str, body: dict[str, Any]) -> Any:
        """A writing call with a JSON body on standard input. The body holds settings, never a secret."""
        args = ["api", "--method", method, "-H", "Accept: application/vnd.github+json", endpoint, "--input", "-"]
        try:
            result = subprocess.run([program(self.executable), *args], input=json.dumps(body).encode("utf-8"), capture_output=True, timeout=300)
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise GitHubError(gh_call.not_run(args, exc)) from None
        if result.returncode != 0:
            raise GitHubError(gh_call.failed(args, result.returncode, result.stderr))
        return json.loads(result.stdout) if result.stdout.strip() else None

    def repository(self) -> dict[str, Any]:
        return self._api("")

    def create_repository(self, body: dict[str, Any]) -> dict[str, Any]:
        return self._send_to("POST", "user/repos", body)

    def branches(self) -> list[str]:
        return [branch["name"] for branch in self._get(f"repos/{self.repo}/branches")]

    def open_pull_requests(self, branch: str) -> list[dict[str, Any]]:
        owner = self.repo.split("/")[0]
        return self._api("/pulls", "--method", "GET", "-f", "state=open", "-f", f"head={owner}:{branch}")

    def pull_requests(self) -> list[dict[str, Any]]:
        pages = json.loads(self._run("api", "--paginate", "--slurp", "--method", "GET", "-H", "Accept: application/vnd.github+json",
                                     f"repos/{self.repo}/pulls", "-f", "state=all", "-F", "per_page=100"))
        return [pull for page in pages for pull in page]

    def latest_pull_requests(self) -> list[dict[str, Any]]:
        return self._api("/pulls", "--method", "GET", "-f", "state=all", "-f", "sort=updated", "-f", "direction=desc", "-F", "per_page=100")

    def create_pull_request(self, branch: str, base: str, title: str, body: str) -> dict[str, Any]:
        return self._api("/pulls", "--method", "POST", "-f", f"head={branch}", "-f", f"base={base}",
                         "-f", f"title={title}", "-f", f"body={body}")

    def workflow_runs(self, workflow: str) -> list[dict[str, Any]]:
        pages = json.loads(self._run(
            "api", "--paginate", "--slurp", "--method", "GET", "-H", "Accept: application/vnd.github+json",
            f"repos/{self.repo}/actions/workflows/{workflow}/runs", "-f", "event=pull_request_target", "-F", "per_page=100"))
        return [run for page in pages for run in page.get("workflow_runs", [])]

    def run_attempt(self, run_id: int, attempt: int) -> dict[str, Any]:
        return self._api(f"/actions/runs/{run_id}/attempts/{attempt}")

    def pull_request_files(self, pull_request: int) -> list[str]:
        pages = json.loads(self._run("api", "--paginate", "--slurp", "--method", "GET", "-H", "Accept: application/vnd.github+json",
                                     f"repos/{self.repo}/pulls/{int(pull_request)}/files", "-F", "per_page=100"))
        files = [entry for page in pages for entry in page]
        return sorted({name for entry in files for name in (entry.get("filename"), entry.get("previous_filename")) if name})

    def workflow_run_count(self, workflow: str) -> int:
        if not re.fullmatch(r"[\w.-]+\.ya?ml", workflow):
            raise ValueError(f"{workflow!r} is not the file name of a workflow")
        try:
            listed = self._api(f"/actions/workflows/{workflow}/runs", "--method", "GET", "-F", "per_page=1")
        except GitHubError as exc:
            if "HTTP 404" in str(exc):                     # the workflow is not in the repository: it has not run
                return 0
            raise
        try:
            return int(listed["total_count"])
        except (KeyError, TypeError, ValueError):
            raise GitHubError(f"the runs of {workflow} have another form than expected") from None

    def result_file(self, run_id: int) -> bytes | None:
        artifacts = [a for a in self._api(f"/actions/runs/{run_id}/artifacts").get("artifacts", [])
                     if a.get("name") == ARTIFACT and not a.get("expired")]
        if not artifacts:
            return None
        latest = max(artifacts, key=lambda a: a.get("created_at", ""))
        archive = self._run("api", f"repos/{self.repo}/actions/artifacts/{latest['id']}/zip", binary=True)
        try:
            with zipfile.ZipFile(io.BytesIO(archive)) as zipped:
                return zipped.read("result.json")
        except (zipfile.BadZipFile, KeyError):
            return None

    def gh_version(self) -> tuple[int, ...]:
        match = re.search(r"gh version (\d+)\.(\d+)\.(\d+)", self._run("--version"))
        if not match:
            raise GitHubError("gh does not report its version")
        return tuple(int(part) for part in match.groups())

    def attestation_verify(self, file: Path, repo: str, cert_identity: str, *, bundle: Path | None = None,
                           trusted_root: Path | None = None) -> list[dict[str, Any]]:
        args = ["attestation", "verify", str(file), "--repo", repo, "--cert-identity", cert_identity,
                "--deny-self-hosted-runners", "--format", "json"]
        if bundle is not None:
            args += ["--bundle", str(bundle)]
        if trusted_root is not None:
            args += ["--custom-trusted-root", str(trusted_root)]
        verified = json.loads(self._run(*args))
        if not isinstance(verified, list) or not verified:
            raise GitHubError("gh attestation verify returned no verified attestation")
        return verified

    def attestation_bundle(self, file: Path, repo: str) -> bytes:
        with tempfile.TemporaryDirectory(prefix="factory-bundle-") as tmp:
            self._run("attestation", "download", str(Path(file).resolve()), "--repo", repo, cwd=Path(tmp))
            bundles = sorted(Path(tmp).glob("*.jsonl"))
            if len(bundles) != 1:
                raise GitHubError(f"gh attestation download wrote {len(bundles)} bundle files, expected one")
            return bundles[0].read_bytes()

    def trusted_root(self) -> bytes:
        return self._run("attestation", "trusted-root", binary=True)

    def add_label(self, pull_request: int, label: str) -> None:
        self._api(f"/issues/{int(pull_request)}/labels", "--method", "POST", "-f", f"labels[]={label}")

    def remove_label(self, pull_request: int, label: str) -> None:
        try:
            self._run("api", "--method", "DELETE", "-H", "Accept: application/vnd.github+json",
                      f"repos/{self.repo}/issues/{int(pull_request)}/labels/{urllib.parse.quote(label, safe='')}")
        except GitHubError as exc:
            if "HTTP 404" not in str(exc):                 # not "404" alone: the message names the endpoint
                raise

    def comment(self, pull_request: int, body: str) -> None:
        self._api(f"/issues/{int(pull_request)}/comments", "--method", "POST", "-f", f"body={body}")

    def close_pull_request(self, pull_request: int) -> None:
        self._api(f"/pulls/{int(pull_request)}", "--method", "PATCH", "-f", "state=closed")

    def branch(self, branch: str) -> dict[str, str]:
        found = self._api(f"/branches/{urllib.parse.quote(branch, safe='')}", limit=PROTECTION_LIMIT)
        return {"sha": found["commit"]["sha"], "tree": found["commit"]["commit"]["tree"]["sha"]}

    def check_runs(self, commit: str) -> list[dict[str, Any]]:
        pages = json.loads(self._run(
            "api", "--paginate", "--slurp", "--method", "GET", "-H", "Accept: application/vnd.github+json",
            f"repos/{self.repo}/commits/{commit}/check-runs", "-F", "per_page=100"))
        return [run for page in pages for run in page.get("check_runs", [])]

    def branch_protection(self, branch: str) -> dict[str, Any] | None:
        try:
            return self._api(f"/branches/{urllib.parse.quote(branch, safe='')}/protection", limit=PROTECTION_LIMIT)
        except GitHubError as exc:
            if "HTTP 404" in str(exc):
                return None
            raise

    def merge_pull_request(self, pull_request: int, head: str) -> None:
        if not re.fullmatch(r"[0-9a-f]{40}", head):
            raise ValueError(f"{head!r} is not a commit identifier")
        # Never with --admin and never with --auto: GitHub must refuse what its rules refuse.
        self._run("pr", "merge", str(int(pull_request)), "--repo", self.repo, "--merge", "--match-head-commit", head)

    def _get(self, path: str) -> Any:
        return json.loads(self._run("api", "--method", "GET", "-H", "Accept: application/vnd.github+json", path))

    def branch_rules(self, branch: str) -> list[dict[str, Any]]:
        try:
            return self._get(f"repos/{self.repo}/rules/branches/{urllib.parse.quote(branch, safe='')}")
        except GitHubError as exc:
            if "HTTP 404" in str(exc):                     # the branch does not exist yet: no rule applies to it
                return []
            raise

    def workflow_permissions(self) -> dict[str, Any]:
        return self._get(f"repos/{self.repo}/actions/permissions/workflow")

    def signing_keys(self, account: str) -> list[dict[str, Any]]:
        if not re.fullmatch(r"[\w.-]+", account):
            raise ValueError(f"{account!r} is not the name of an account")
        return self._get(f"users/{account}/ssh_signing_keys")

    def account(self) -> dict[str, Any]:
        return self._get("user")

    def event_policies(self) -> list[dict[str, Any]]:
        # The list names the policies; conditions and rules are only in the answer for one policy.
        listed = self._get(f"repos/{self.repo}/actions/policies?per_page=100")
        try:
            numbers = [int(policy["id"]) for policy in listed["policies"]]
            if int(listed["total_count"]) != len(numbers):
                raise GitHubError(f"the repository has {listed['total_count']} policies of Actions, the answer lists {len(numbers)}")
        except (KeyError, TypeError, ValueError) as exc:
            raise GitHubError(f"the list of policies of Actions has another form than expected: {type(exc).__name__}") from None
        return [self._get(f"repos/{self.repo}/actions/policies/{number}") for number in numbers]

    def variable(self, name: str) -> str:
        if not re.fullmatch(r"[A-Z][A-Z0-9_]*", name):
            raise ValueError(f"{name!r} is not the name of a variable")
        found = self._get(f"repos/{self.repo}/actions/variables/{name}")
        if not isinstance(found, dict) or not isinstance(found.get("value"), str):
            raise GitHubError(f"the answer for the variable {name} has another form than expected")
        return found["value"]

    def rulesets(self) -> list[dict[str, Any]]:
        return self._api("/rulesets", "--method", "GET", "-F", "per_page=100")

    def ruleset(self, ruleset_id: int) -> dict[str, Any]:
        return self._api(f"/rulesets/{int(ruleset_id)}")

    def fork_pr_approval(self) -> dict[str, Any]:
        return self._api("/actions/permissions/fork-pr-contributor-approval")

    def actions_permissions(self) -> dict[str, Any]:
        return self._api("/actions/permissions")

    def selected_actions(self) -> dict[str, Any]:
        return self._api("/actions/permissions/selected-actions")

    def set_branch_protection(self, branch: str, body: dict[str, Any]) -> None:
        self._send("PUT", f"/branches/{urllib.parse.quote(branch, safe='')}/protection", body)

    def set_enforce_admins(self, branch: str, enabled: bool) -> None:
        self._run("api", "--method", "POST" if enabled else "DELETE", "-H", "Accept: application/vnd.github+json",
                  f"repos/{self.repo}/branches/{urllib.parse.quote(branch, safe='')}/protection/enforce_admins", limit=PROTECTION_LIMIT)

    def token_scopes(self) -> frozenset[str] | None:
        head = self._run("api", "--method", "GET", "--include", "user").replace("\r\n", "\n").partition("\n\n")[0]
        named = re.search(r"^x-oauth-scopes:(.*)$", head, flags=re.IGNORECASE | re.MULTILINE)
        return frozenset(scope.strip() for scope in named.group(1).split(",") if scope.strip()) if named else None

    def set_fork_pr_approval(self, body: dict[str, Any]) -> None:
        self._send("PUT", "/actions/permissions/fork-pr-contributor-approval", body)

    def set_actions_permissions(self, body: dict[str, Any]) -> None:
        self._send("PUT", "/actions/permissions", body)

    def set_selected_actions(self, body: dict[str, Any]) -> None:
        self._send("PUT", "/actions/permissions/selected-actions", body)

    def create_ruleset(self, body: dict[str, Any]) -> dict[str, Any]:
        return self._send("POST", "/rulesets", body)

    def update_ruleset(self, ruleset_id: int, body: dict[str, Any]) -> None:
        self._send("PUT", f"/rulesets/{int(ruleset_id)}", body)

    def set_workflow_permissions(self, body: dict[str, Any]) -> None:
        self._send("PUT", "/actions/permissions/workflow", body)

    def set_security(self, body: dict[str, Any]) -> None:
        self._send("PATCH", "", body)

    def create_event_policy(self, body: dict[str, Any]) -> dict[str, Any]:
        return self._send("POST", "/actions/policies", body)


# -------------------------------------------------------------------- results

@dataclass(frozen=True)
class PullRequest:
    number: int
    head: str          # commit at the head of the pull request
    url: str


@dataclass(frozen=True)
class NoRun:
    """No run of `verify-trusted` carries the name of this pull request and head."""


@dataclass(frozen=True)
class InProgress:
    """At least one attempt of a matching run has not completed: wait."""
    run_ids: tuple[int, ...]


@dataclass(frozen=True)
class Completed:
    """Every attempt of every matching run has completed.

    `passed` is true only if every one of them succeeded (the rule on attempts).
    `run_id` and `attempt` name the latest attempt of the latest run, whose
    result file is the one to verify.
    """
    passed: bool
    run_id: int
    attempt: int
    url: str
    attempts: tuple[tuple[int, int, str], ...]     # (run, attempt, conclusion)


@dataclass(frozen=True)
class VerifiedResult:
    """A result file whose attestation verified and whose values match what the core knows."""
    data: dict[str, Any]
    content: bytes
    signer_workflow: str
    repository_id: str
    run_url: str


@dataclass(frozen=True)
class VerificationStep:
    """What one call of `advance` did, and the records it wrote."""
    run_id: str
    action: str
    written: tuple[str, ...] = ()
    pull_request: int | None = None


def awaiting_verification(records: list[Record]) -> list[Record]:
    """Run records of completed runs that have neither evidence nor a blocker of their verification.

    Derived from the records alone. While one exists, a verification run of
    the factory is, or will be, in progress (CR-024).
    """
    evidence = {r.data["agent_run"] for r in records if r.kind == "evidence"}
    blocked = {r.data["affects"]["run"] for r in records
               if r.kind == "blocker" and r.data["reason"]["code"] in VERIFICATION_BLOCKERS}
    return [r for r in records if r.kind == "run" and r.data["outcome"] == "completed"
            and r.id not in evidence and r.id not in blocked]


def _time(moment) -> str:
    return moment.strftime("%Y-%m-%dT%H:%M:%SZ")


# ----------------------------------------------------------------------- core

class Verification:
    """The core's part of the verification of a task branch."""

    def __init__(self, project_repo: Path | str, records_branch: RecordsBranch, github: GitHub,
                 recording_key: Path | str, clock: Clock | None = None) -> None:
        self.repo = Path(project_repo)
        self.records = records_branch
        self.github = github
        self.recording_key = Path(recording_key)
        self.clock = clock or Clock()

    # 1 --------------------------------------------------------- pull request

    def open_pull_request(self, branch: str) -> PullRequest:
        """Open the pull request of a task branch against the default branch, or return the open one."""
        if not BRANCH_NAME.match(branch):
            raise ValueError(f"{branch} is not a task branch of the factory")
        existing = self.github.open_pull_requests(branch)
        if existing:
            found = existing[0]
        else:
            _, task, run = branch.split("/")
            base = self.github.repository()["default_branch"]
            found = self.github.create_pull_request(
                branch, base, f"{task} {run}",
                f"Change of the task {task} by the run {run}, written by the AI Software Factory.\n"
                "It is verified by `verify-trusted` and merged only after an approval of the owner.")
        return PullRequest(int(found["number"]), found["head"]["sha"], found.get("html_url", ""))

    # 2 ------------------------------------------------------ find the runs

    def find_verification(self, pull_request: int, head: str) -> NoRun | InProgress | Completed:
        """Find the runs of `verify-trusted` for a pull request and head, by their run name only.

        Neither the field `head_sha` of a run nor its field `pull_requests` is
        used; the name does not depend on what the API reports there. The rule on attempts: passed only if
        every completed attempt of every matching run passed, so that a test
        cannot be repeated until it passes.
        """
        found = attempts_of(self.github, pull_request, head)
        if found.state == "none":
            return NoRun()
        if found.state == "in progress":
            return InProgress(found.waiting)
        return Completed(found.passed, found.run_id, found.attempt, found.url, found.attempts)

    # 3 -------------------------------------------------- verify the result

    def verify_result(self, order: dict[str, Any], run: dict[str, Any], pull_request: PullRequest,
                      completed: Completed) -> VerifiedResult:
        """Download `result.json` of the latest attempt, verify its attestation, and check every condition.

        `order` is the work order and `run` the run record of the agent run.
        Raises ResultRefused, naming the condition, if the result does not count.
        """
        version = self.github.gh_version()
        if version < GH_MINIMUM:
            raise ResultRefused(f"gh {'.'.join(map(str, version))} is older than "
                                f"{'.'.join(map(str, GH_MINIMUM))}; attestations are not verified with it")
        content = self.github.result_file(completed.run_id)
        if content is None:
            raise ResultRefused("the verification run left no result file")
        repository = self.github.repository()
        repo, repository_id = repository["full_name"], repository["id"]
        identity = signer_identity(repo, repository["default_branch"])

        with tempfile.TemporaryDirectory(prefix="factory-result-") as tmp:
            file = Path(tmp) / "result.json"
            file.write_bytes(content)
            try:
                data = load_record(file)
            except RecordError as exc:
                raise ResultRefused(f"the result file does not conform: {exc.reason}") from None
            if data["schema"] != "factory/result/1":
                raise ResultRefused(f"the result file has the schema {data['schema']}")
            try:
                attestations = self.github.attestation_verify(file, repo, identity)
            except GitHubError as exc:
                raise ResultRefused(f"the attestation of the result file did not verify: {exc}") from None

        expected_run = f"https://github.com/{repo}/actions/runs/{completed.run_id}/attempts/{completed.attempt}"
        problems = [certificate_problem(a, identity, repository_id, expected_run) for a in attestations]
        if all(problems):
            raise ResultRefused(f"no attestation of the result file is from this verification run: {problems[0]}")

        states = order["starts_from"]["states"]
        checks = [
            ("repository_id", data["repository_id"], repository_id, "the identifier of the repository"),
            ("run.id", data["run"]["id"], completed.run_id, "the verification run the core found"),
            ("run.attempt", data["run"]["attempt"], completed.attempt, "its latest attempt"),
            ("pull_request", data["pull_request"], pull_request.number, "the pull request the core opened"),
            ("implementation_commit", data["implementation_commit"], pull_request.head, "the head of the pull request"),
            ("implementation_commit", data["implementation_commit"], run["implementation_commit"],
             "the commit the core wrote to the task branch"),
            ("definition_commit", data["definition_commit"], order["base_commit"], "the base commit of the work order"),
            ("test_state", data["test_state"], states["tests"], "the approved test state"),
            ("task", data["task"], order["task"], "the task of the work order"),
            ("run_ref", data["run_ref"], branch_name(order).rsplit("/", 1)[1], "the run of the task branch"),
        ]
        for name, found, expected, meaning in checks:
            if found != expected:
                raise ResultRefused(f"the result names {name} = {found}, but {meaning} is {expected}")
        return VerifiedResult(data, content, identity, str(repository_id), completed.url or expected_run.rsplit("/attempts", 1)[0])

    # 4 ---------------------------------------------------- record evidence

    def record_evidence(self, order: dict[str, Any], run: dict[str, Any], verified: VerifiedResult) -> str:
        """Write the evidence record with its four files, signed with the recording key. Returns its identifier.

        The bundle is downloaded from GitHub, and the trusted root is taken
        from GitHub itself, never from the verification run (ADR-0004, point 4).
        """
        repo = self.github.repository()["full_name"]
        records = self.records.read_records()
        now = self.clock.now()
        data = verified.data
        evidence = {
            "schema": "factory/evidence/1",
            "id": new_record_id("EV", {r.id for r in records}, now),
            "created": _time(now),
            "by": "factory",
            "task": order["task"],
            "work_order": order["id"],
            "agent_run": order["run"],
            "implementation_commit": data["implementation_commit"],
            "base_commit": order["base_commit"],
            "test_state": data["test_state"],
            "verification": {
                "run": {"id": str(data["run"]["id"]), "url": verified.run_url},
                "definition": f"{WORKFLOW_PATH}@{data['definition_commit']}",
                "environment": dict(data["environment"]),
                "seeds": "none",
            },
            "result": data["result"],
            "attestation": {"verified": True, "signer_workflow": verified.signer_workflow,
                            "repository_id": verified.repository_id},
        }
        with tempfile.TemporaryDirectory(prefix="factory-evidence-") as tmp:
            folder = Path(tmp) / evidence["id"]
            folder.mkdir()
            (folder / "result.json").write_bytes(verified.content)          # unchanged
            (folder / "bundle.jsonl").write_bytes(self.github.attestation_bundle(folder / "result.json", repo))
            (folder / "trusted_root.jsonl").write_bytes(self.github.trusted_root())
            (folder / "evidence.yaml").write_bytes(yaml.safe_dump(evidence, sort_keys=False).encode("utf-8"))
            self.records.write_record(folder, f"evidence/{evidence['id']}", self.recording_key)
        return evidence["id"]

    # 6 ------------------------------------------------------------ offline

    def verify_offline(self, evidence: Record) -> dict[str, Any]:
        """Verify a stored evidence again with only its bundle and its trusted root, without GitHub (DR-025).

        Reads the four files from the records branch, verifies the attestation
        of `result.json` with the stored bundle and trusted root, and checks
        that the result file says what the evidence record says. Returns the
        content of the result file; raises ResultRefused otherwise.
        """
        folder_path = evidence.path.rsplit("/", 1)[0]
        with tempfile.TemporaryDirectory(prefix="factory-offline-") as tmp:
            folder = Path(tmp)
            for name in EVIDENCE_FILES:
                shown = subprocess.run([program("git"), "-C", str(self.repo), "show", f"{evidence.commit}:{folder_path}/{name}"],
                                       stdin=subprocess.DEVNULL, capture_output=True)
                if shown.returncode != 0:
                    raise ResultRefused(f"the evidence {evidence.id} has no file {name}")
                (folder / name).write_bytes(shown.stdout)
            signer = evidence.data["attestation"]["signer_workflow"]
            match = re.fullmatch(r"https://github\.com/([\w.-]+/[\w.-]+)/\.github/workflows/verify-trusted\.yml@refs/heads/.+", signer)
            if not match:
                raise ResultRefused(f"the evidence names the signer {signer}, which is not verify-trusted of a repository")
            try:
                data = load_record(folder / "result.json")
                self.github.attestation_verify(folder / "result.json", match.group(1), signer,
                                               bundle=folder / "bundle.jsonl", trusted_root=folder / "trusted_root.jsonl")
            except RecordError as exc:
                raise ResultRefused(f"the stored result file does not conform: {exc.reason}") from None
            except GitHubError as exc:
                raise ResultRefused(f"the stored attestation did not verify: {exc}") from None
        stored = evidence.data
        for name, found, expected in [
            ("implementation_commit", data["implementation_commit"], stored["implementation_commit"]),
            ("definition_commit", data["definition_commit"], stored["base_commit"]),
            ("test_state", data["test_state"], stored["test_state"]),
            ("result", data["result"], stored["result"]),
            ("repository_id", str(data["repository_id"]), stored["attestation"]["repository_id"]),
            ("run.id", str(data["run"]["id"]), stored["verification"]["run"]["id"]),
        ]:
            if found != expected:
                raise ResultRefused(f"the stored result names {name} = {found}, the evidence record {expected}")
        return data

    # ------------------------------------------------------------- one step

    def advance(self, run_id: str) -> VerificationStep:
        """Look at the verification of one completed agent run once, and do what it asks for.

        Opens the pull request if there is none, waits while `verify-trusted`
        runs, and then writes either the evidence record of a passed
        verification or a blocker `verification_failed` or
        `verification_not_executable`. A run that already has evidence or such
        a blocker is left alone.
        """
        records = self.records.read_records()
        runs = [r for r in records if r.kind == "run" and r.id == run_id]
        orders = [r for r in records if r.kind == "workorder" and r.data["run"] == run_id]
        if not runs or not orders:
            raise LookupError(f"the run {run_id} has no work order and run record")
        run, order = runs[0].data, orders[0].data
        if run["outcome"] != "completed":
            return VerificationStep(run_id, "nothing: the run did not end completed")
        if not any(r.id == run_id for r in awaiting_verification(records)):
            return VerificationStep(run_id, "nothing: the verification of this run is recorded")

        pull_request = self.open_pull_request(branch_name(order))          # a correction attempt keeps the branch and the pull request
        number = pull_request.number
        if pull_request.head != run["implementation_commit"]:
            blocker = self._blocker(records, order, "verification_failed", number,
                                    f"the head of the pull request is {pull_request.head}, "
                                    f"not the commit {run['implementation_commit']} the core wrote")
            return VerificationStep(run_id, "blocker written: verification_failed", (blocker,), number)

        found = self.find_verification(number, pull_request.head)
        if isinstance(found, NoRun):
            return VerificationStep(run_id, "waiting: no verification run has started yet", (), number)
        if isinstance(found, InProgress):
            return VerificationStep(run_id, "waiting: the verification run is in progress", (), number)

        try:
            verified = self.verify_result(order, run, pull_request, found)
        except ResultRefused as exc:
            if "left no result file" in str(exc):
                code, text = "verification_not_executable", f"The verification could not be executed: {exc}."
            else:
                code, text = "verification_failed", f"The result of the verification was refused: {exc}."
            blocker = self._blocker(records, order, code, number, text)
            return VerificationStep(run_id, f"blocker written: {code}", (blocker,), number)

        result = verified.data["result"]
        if result == "not executable":
            blocker = self._blocker(records, order, "verification_not_executable", number,
                                    "The verification run reported that the tests could not be executed.")
            return VerificationStep(run_id, "blocker written: verification_not_executable", (blocker,), number)
        if result != "passed" or not found.passed:
            plan_id = plan_module.plan_of_approval(records, order["starts_from"]["approval"])
            if result == "failed" and plan_id is not None:
                return self._failed_in_a_plan(records, order, run, verified, plan_id, number)
            failed = [f"run {r} attempt {a}: {c}" for r, a, c in found.attempts if c != "success"]
            detail = ("The verification run reported failed tests." if result != "passed" else
                      "An attempt of the verification failed; a later attempt that passed does not count "
                      f"({'; '.join(failed)}).")
            blocker = self._blocker(records, order, "verification_failed", number, detail)
            return VerificationStep(run_id, "blocker written: verification_failed", (blocker,), number)

        evidence = self.record_evidence(order, run, verified)
        return VerificationStep(run_id, "evidence written: passed", (evidence,), number)

    def _failed_in_a_plan(self, records: list[Record], order: dict[str, Any], run: dict[str, Any], verified: VerifiedResult,
                          plan_id: str, pull_request: int) -> VerificationStep:
        """A failed verification of a task of a plan (RC-015, proposed; FR-182): the evidence says `failed`, and the next
        correction attempt follows without a question while the plan allows one; the last failure writes the blocker
        `attempts_exhausted`, or `run_limit` if the task's limit of runs ends it first (ADR-0019, AT-3 and AT-4)."""
        run_id = order["run"]
        evidence = self.record_evidence(order, run, verified)
        task = read_task(self.repo, order["base_commit"], order["task"])
        plan = plan_module.read_plan(self.repo, order["base_commit"], plan_id)
        used = sum(1 for r in records if r.kind == "workorder" and r.data["task"] == order["task"]
                   and r.data["starts_from"]["approval"] == order["starts_from"]["approval"])
        if used >= task["limits"]["runs"]:
            text = (f"The task {order['task']} has reached its limit of {task['limits']['runs']} runs: {used} work orders start from the "
                    f"approval {order['starts_from']['approval']} of its states, and the verification of the run {run_id} failed. "
                    f"A new start needs a new approval of the states of the task.")
            blocker = self._blocker(records, order, "run_limit", pull_request, text, ref=order["starts_from"]["approval"])
            return VerificationStep(run_id, "evidence and blocker written: failed, run_limit", (evidence, blocker), pull_request)
        if used > plan["attempts"]["max"]:
            text = (f"The task {order['task']} has used its {plan['attempts']['max']} correction attempts of the plan {plan_id}: "
                    f"the verification of attempt {used} (run {run_id}) failed as well. A human decides: retry starts one more "
                    f"attempt, abandon ends the task.")
            blocker = self._blocker(records, order, "attempts_exhausted", pull_request, text, ref=plan_id)
            return VerificationStep(run_id, "evidence and blocker written: failed, attempts_exhausted", (evidence, blocker), pull_request)
        return VerificationStep(run_id, f"evidence written: failed; correction attempt {used + 1} of {order['task']} may start",
                                (evidence,), pull_request)

    def _blocker(self, records: list[Record], order: dict[str, Any], code: str, pull_request: int, text: str,
                 ref: str | None = None) -> str:
        now = self.clock.now()
        blocker = {
            "schema": "factory/blocker/1",
            "id": new_record_id("BLK", {r.id for r in records}, now),
            "created": _time(now),
            "by": "factory",
            "reason": {"code": code, "text": text},
            "affects": {"task": order["task"], "run": order["run"]},
            "event": {"kind": code, "ref": ref or f"pull request {pull_request}"},
        }
        with tempfile.TemporaryDirectory(prefix="factory-blocker-") as tmp:
            file = Path(tmp) / "blocker.yaml"
            file.write_bytes(yaml.safe_dump(blocker, sort_keys=False, allow_unicode=True).encode("utf-8"))
            self.records.write_record(file, f"blockers/{blocker['id']}.yaml", self.recording_key)
        return blocker["id"]
