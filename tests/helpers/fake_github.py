"""A fake of the interface `GitHub`, for the unit tests of the verification.

It holds pull requests, runs of `verify-trusted` with their attempts, result
files, and what `gh attestation verify` would return. Nothing here reaches a
network. Every call is counted, so that a test can show what was not called.
"""

import copy
import json

from factory.verification import GitHub, GitHubError

REPOSITORY = {"id": 1100000001, "full_name": "owner/trusscalc", "default_branch": "main"}
IDENTITY = "https://github.com/owner/trusscalc/.github/workflows/verify-trusted.yml@refs/heads/main"


class FakeGitHub(GitHub):
    def __init__(self, heads=None):
        self.heads = heads or {}              # branch -> commit, as the remote holds it
        self.pulls = []
        self.runs = []
        self.results = {}                     # run id -> bytes of result.json
        self.certificates = {}                # run id -> certificate of the attestation of that result
        self.version = (2, 102, 0)
        self.verify_error = None
        self.bundle = b'{"bundle": "from GitHub"}\n'
        self.root = b'{"trusted root": "from GitHub"}\n'
        self.calls = []
        self.offline_only = False             # when true, everything but an offline verification fails

    def _called(self, name):
        self.calls.append(name)
        if self.offline_only:
            raise GitHubError(f"no network: {name} was called")

    # ---------------------------------------------------------- the interface

    def repository(self):
        self._called("repository")
        return dict(REPOSITORY)

    def open_pull_requests(self, branch):
        self._called("open_pull_requests")
        return [p for p in self.pulls if p["head"]["ref"] == branch and p["state"] == "open"]

    def create_pull_request(self, branch, base, title, body):
        self._called("create_pull_request")
        pull = {"number": 7 + len(self.pulls), "state": "open", "title": title, "body": body, "base": {"ref": base},
                "head": {"ref": branch, "sha": self.heads[branch]},
                "html_url": f"https://github.com/owner/trusscalc/pull/{7 + len(self.pulls)}"}
        self.pulls.append(pull)
        return pull

    def workflow_runs(self, workflow):
        self._called("workflow_runs")
        assert workflow == "verify-trusted.yml"
        return [{k: v for k, v in run.items() if k != "attempts"} for run in self.runs]

    def run_attempt(self, run_id, attempt):
        self._called("run_attempt")
        run = next(r for r in self.runs if r["id"] == run_id)
        status, conclusion = run["attempts"][attempt - 1]
        return {"id": run_id, "run_attempt": attempt, "status": status, "conclusion": conclusion,
                "html_url": f"https://github.com/owner/trusscalc/actions/runs/{run_id}/attempts/{attempt}"}

    def result_file(self, run_id):
        self._called("result_file")
        return self.results.get(run_id)

    def gh_version(self):
        self._called("gh_version")
        return self.version

    def attestation_verify(self, file, repo, cert_identity, *, bundle=None, trusted_root=None):
        self.calls.append("attestation_verify" + (" offline" if bundle and trusted_root else ""))
        if self.offline_only and not (bundle and trusted_root):
            raise GitHubError("no network: an online verification was asked for")
        self.last_verify = {"repo": repo, "cert_identity": cert_identity,
                            "bundle": bundle.read_bytes() if bundle else None,
                            "trusted_root": trusted_root.read_bytes() if trusted_root else None,
                            "content": file.read_bytes()}
        if self.verify_error:
            raise GitHubError(self.verify_error)
        data = json.loads(file.read_bytes())
        certificate = self.certificates.get(data["run"]["id"])
        if certificate is None or cert_identity != certificate.get("subjectAlternativeName"):
            raise GitHubError("no attestation matched the expected signer")       # what gh does for another workflow
        return [{"verificationResult": {"signature": {"certificate": copy.deepcopy(certificate)}}}]

    def attestation_bundle(self, file, repo):
        self._called("attestation_bundle")
        return self.bundle

    def trusted_root(self):
        self._called("trusted_root")
        return self.root

    # ------------------------------------------------------------- for tests

    def add_run(self, run_id, pull_request, head, attempts, created="2026-11-25T10:00:00Z"):
        """A run of verify-trusted named for a pull request and head; `attempts` are (status, conclusion) pairs."""
        self.runs.append({"id": run_id, "display_title": f"verify-trusted pr-{pull_request} {head}",
                          "run_attempt": len(attempts), "created_at": created, "attempts": list(attempts),
                          # fields the core must not rely on; a wrong value here must change nothing:
                          "head_sha": "d" * 40, "pull_requests": []})

    def add_result(self, run_id, data, certificate=None, attempt=None):
        """The result file of a run and the certificate of its attestation."""
        self.results[run_id] = (json.dumps(data, indent=2) + "\n").encode("utf-8")
        self.certificates[run_id] = certificate or self.certificate(run_id, attempt or data["run"]["attempt"])

    @staticmethod
    def certificate(run_id, attempt, **changes):
        return {"subjectAlternativeName": IDENTITY, "sourceRepositoryIdentifier": str(REPOSITORY["id"]),
                "runInvocationURI": f"https://github.com/owner/trusscalc/actions/runs/{run_id}/attempts/{attempt}",
                "runnerEnvironment": "github-hosted", **changes}
