"""A fake of the interface `GitHub`, for the unit tests of the verification.

It holds pull requests, runs of `verify-trusted` with their attempts, result
files, and what `gh attestation verify` would return. For the merge it also
holds labels, comments, check runs and the protection rule of the default
branch, and it merges in the bare repository that stands for the remote.
Nothing here reaches a network. Every call is counted, so that a test can show
what was not called.
"""

import copy
import json
import subprocess
from pathlib import Path

from factory.verification import GitHub, GitHubError

POLICY_FIXTURE = Path(__file__).resolve().parents[1] / "fixtures" / "github" / "actions-policies.json"


def recorded_policy():
    """The policy of the integration repository in full, as GitHub answered on 27 Nov 2026."""
    recorded = json.loads(POLICY_FIXTURE.read_text(encoding="utf-8"))
    return recorded["GET repos/{owner}/{repo}/actions/policies/17727"]


def policies_of_section_7_3():
    """One policy per row of the table of section 7.3, each in the recorded form."""
    rows = ((".github/workflows/verify-trusted.yml", ["pull_request_target"]),
            (".github/workflows/approval-gate.yml", ["pull_request_target"]),
            (".github/workflows/factory-agent.yml", ["workflow_dispatch"]),
            (".github/workflows/factory-draft.yml", ["workflow_dispatch"]),
            (".github/workflows/public-view.yml", ["push", "schedule", "workflow_dispatch"]))
    made = []
    for number, (workflow, events) in enumerate(rows, start=1):
        policy = recorded_policy()
        policy["id"], policy["name"] = number, f"factory-{number}"
        policy["conditions"]["workflow_path"]["include"] = [workflow]
        next(r for r in policy["rules"] if r["type"] == "restrict_action_events")["parameters"]["allowed_events"] = events
        made.append(policy)
    return made

REPOSITORY = {"id": 1100000001, "full_name": "owner/trusscalc", "default_branch": "main", "private": False,
              "owner": {"login": "owner", "id": 1100000002},
              "security_and_analysis": {"secret_scanning": {"status": "enabled"},
                                        "secret_scanning_push_protection": {"status": "enabled"}}}
IDENTITY = "https://github.com/owner/trusscalc/.github/workflows/verify-trusted.yml@refs/heads/main"


class FakeGitHub(GitHub):
    # Every method that changes something on GitHub. A reading command and a dry run reach none of them.
    WRITES = frozenset({"create_repository", "create_pull_request", "add_label", "remove_label", "comment", "close_pull_request", "merge_pull_request",
                        "set_branch_protection", "set_enforce_admins", "create_ruleset", "update_ruleset", "set_workflow_permissions", "set_security",
                        "create_event_policy", "set_fork_pr_approval", "set_actions_permissions", "set_selected_actions"})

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
        self.remote = None                    # the bare repository that stands for GitHub's copy
        self.labels = {}                      # pull request -> labels
        self.events = []                      # (what, pull request, detail), in the order they happened
        self.checks = {}                      # commit -> check runs
        self.protection = None                # the protection rule of the default branch, or None
        self.merge_error = None               # what GitHub answers instead of merging
        self.merge_tree = None                # a tree the merge commit gets instead of the right one
        # what the check of a project reads; `set_up` fills it as a project that is set up completely
        self.repository_changes = {}          # fields of the repository that differ from REPOSITORY
        self.rules = {}                       # branch -> rules of its active rulesets; None: the API refuses
        self.permissions = {}                 # default permissions of workflows
        self.keys = {}                        # account -> public SSH signing keys ("ssh-ed25519 AAAA…")
        self.plan = "free"
        self.policies = None                  # the policies of Actions in full; None: the API does not answer
        self.variables = {}                   # the variables of Actions of the repository; none is a secret
        self.run_counts = {}                  # workflow file -> how often it has run; a file not listed is not on main
        self.ruleset_list = []                # the rulesets in full; `rules` is derived from them when init creates one
        self.sent = []                        # (method, body) of every setting init sent, in order
        self.fork_policy = {"approval_policy": "all_external_contributors"}
        self.actions = {"enabled": True, "allowed_actions": "selected"}
        self.selected = {"github_owned_allowed": True, "verified_allowed": False, "patterns_allowed": []}
        self.scopes = frozenset({"repo", "workflow"})     # of the login of gh; None: GitHub names none
        self.exists = True                    # whether GitHub has the repository
        self.refuse = {}                      # method -> the error GitHub answers instead of doing it

    def _called(self, name):
        self.calls.append(name)
        if self.offline_only:
            raise GitHubError(f"no network: {name} was called")
        if name in self.refuse:
            raise GitHubError(self.refuse[name])

    # ---------------------------------------------------------- the interface

    def repository(self):
        self._called("repository")
        if not self.exists:
            raise GitHubError("gh api GET repos/owner/plates failed with exit status 1: gh: Not Found (HTTP 404)")
        return {**copy.deepcopy(REPOSITORY), **copy.deepcopy(self.repository_changes)}

    def create_repository(self, body):
        """The repository as GitHub makes it: empty, a number of its own, the bare repository `remote` behind it."""
        self._called("create_repository")
        self.sent.append(("create_repository", copy.deepcopy(body)))
        subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(self.remote)], check=True)
        full = f"owner/{body['name']}"
        self.exists = True
        self.repository_changes |= {"id": 77, "full_name": full, "html_url": f"https://github.com/{full}", **copy.deepcopy(body)}
        return self.repository()

    def branches(self):
        self._called("branches")
        return self._remote_git("for-each-ref", "--format=%(refname:short)", "refs/heads").split()

    def branch_rules(self, branch):
        self._called("branch_rules")
        if self.rules is None:
            raise GitHubError("HTTP 403")
        return copy.deepcopy(self.rules.get(branch, []))

    def workflow_permissions(self):
        self._called("workflow_permissions")
        return dict(self.permissions)

    def signing_keys(self, account):
        self._called("signing_keys")
        return [{"id": number, "key": key, "title": "signing key"} for number, key in enumerate(self.keys.get(account, []))]

    def account(self):
        self._called("account")
        return {"login": "owner", "plan": {"name": self.plan}}

    def variable(self, name):
        self._called("variable")
        if name not in self.variables:
            raise GitHubError("gh api failed: gh: Not Found (HTTP 404)")
        return self.variables[name]

    def workflow_run_count(self, workflow):
        self._called("workflow_run_count")
        if workflow not in self.run_counts:
            raise GitHubError("HTTP 404: Not Found")                      # a workflow file main does not have
        return self.run_counts[workflow]

    def event_policies(self):
        self._called("event_policies")
        if self.policies is None:
            raise GitHubError("HTTP 404: Not Found")
        return copy.deepcopy(self.policies)

    def open_pull_requests(self, branch):
        self._called("open_pull_requests")
        return [p for p in self.pulls if p["head"]["ref"] == branch and p["state"] == "open"]

    def pull_requests(self):
        self._called("pull_requests")
        return copy.deepcopy(self.pulls)

    def latest_pull_requests(self):
        self._called("latest_pull_requests")
        return copy.deepcopy(self.pulls[-100:])

    def pull_request_files(self, pull_request):
        """The paths the pull request changes: as a test set them in `files`, else the diff of the remote (SR-052, proposed)."""
        self._called("pull_request_files")
        pull = next(p for p in self.pulls if p["number"] == pull_request)
        if "files" in pull:
            return list(pull["files"])
        base = self._remote_git("merge-base", f"refs/heads/{pull['base']['ref']}", pull["head"]["sha"])
        return sorted(self._remote_git("diff", "--name-only", base, pull["head"]["sha"]).split())

    def create_pull_request(self, branch, base, title, body):
        self._called("create_pull_request")
        pull = {"number": 7 + len(self.pulls), "state": "open", "title": title, "body": body, "base": {"ref": base},
                "head": {"ref": branch, "sha": self.heads.get(branch, "0" * 40),      # a branch of the clone GitHub never saw
                         "repo": {"full_name": REPOSITORY["full_name"]}},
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
        if file.read_bytes() not in self.results.values():
            raise GitHubError("no attestation found for the digest of the file")    # the file is not the attested one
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

    def add_label(self, pull_request, label):
        self._called("add_label")
        self.labels.setdefault(pull_request, [])
        if label not in self.labels[pull_request]:
            self.labels[pull_request].append(label)
            self.events.append(("labeled", pull_request, label))        # only this starts approval-gate again

    def remove_label(self, pull_request, label):
        self._called("remove_label")
        if label in self.labels.get(pull_request, []):
            self.labels[pull_request].remove(label)
            self.events.append(("unlabeled", pull_request, label))

    def comment(self, pull_request, body):
        self._called("comment")
        self.events.append(("comment", pull_request, body))

    def close_pull_request(self, pull_request):
        self._called("close_pull_request")
        next(p for p in self.pulls if p["number"] == pull_request)["state"] = "closed"
        self.events.append(("closed", pull_request, ""))

    def _remote_git(self, *args):
        return subprocess.run(["git", "-C", str(self.remote), "-c", "user.name=GitHub", "-c", "user.email=noreply@example.invalid",
                               *args], capture_output=True, text=True, check=True).stdout.strip()

    def branch(self, branch):
        self._called("branch")
        return {"sha": self._remote_git("rev-parse", f"refs/heads/{branch}"),
                "tree": self._remote_git("rev-parse", f"refs/heads/{branch}^{{tree}}")}

    def check_runs(self, commit):
        self._called("check_runs")
        return copy.deepcopy(self.checks.get(commit, []))

    def branch_protection(self, branch):
        self._called("branch_protection")
        return copy.deepcopy(self.protection)

    def merge_pull_request(self, pull_request, head):
        self._called("merge_pull_request")
        pull = next(p for p in self.pulls if p["number"] == pull_request)
        if self.merge_error:
            raise GitHubError(self.merge_error)
        if pull["state"] != "open" or pull["head"]["sha"] != head:
            raise GitHubError("Head branch was modified. Review and try the merge again.")     # --match-head-commit
        base = self._remote_git("rev-parse", f"refs/heads/{pull['base']['ref']}")
        tree = self.merge_tree or self._remote_git("rev-parse", f"{head}^{{tree}}")
        merged = self._remote_git("commit-tree", tree, "-p", base, "-p", head, "-m", f"Merge pull request #{pull_request}")
        self._remote_git("update-ref", f"refs/heads/{pull['base']['ref']}", merged)
        pull["state"] = "closed"
        self.events.append(("merged", pull_request, head))

    # ------------------------------------------------- the baseline, as init sets it (IR-029)

    def rulesets(self):
        self._called("rulesets")
        return [{k: v for k, v in r.items() if k in ("id", "name", "target", "enforcement")} for r in self.ruleset_list]

    def ruleset(self, ruleset_id):
        self._called("ruleset")
        found = next((r for r in self.ruleset_list if r["id"] == ruleset_id), None)
        if found is None:
            raise GitHubError("HTTP 404: Not Found")
        return copy.deepcopy(found)

    def fork_pr_approval(self):
        self._called("fork_pr_approval")
        return dict(self.fork_policy)

    def actions_permissions(self):
        self._called("actions_permissions")
        return dict(self.actions)

    def selected_actions(self):
        self._called("selected_actions")
        if self.actions.get("allowed_actions") != "selected":
            raise GitHubError("HTTP 409: Conflict")                     # no selection while every action is allowed
        return copy.deepcopy(self.selected)

    def set_fork_pr_approval(self, body):
        self._called("set_fork_pr_approval")
        self.sent.append(("set_fork_pr_approval", copy.deepcopy(body)))
        self.fork_policy = dict(body)

    def set_actions_permissions(self, body):
        self._called("set_actions_permissions")
        self.sent.append(("set_actions_permissions", copy.deepcopy(body)))
        if body.get("allowed_actions") == "selected" and self.actions.get("allowed_actions") != "selected":
            self.selected = {"github_owned_allowed": False, "verified_allowed": False, "patterns_allowed": []}   # a new selection is empty
        self.actions = dict(body)

    def set_selected_actions(self, body):
        self._called("set_selected_actions")
        self.sent.append(("set_selected_actions", copy.deepcopy(body)))
        self.selected = copy.deepcopy(body)

    def set_enforce_admins(self, branch, enabled):
        self._called("set_enforce_admins")
        self.sent.append(("set_enforce_admins", enabled))
        self.protection["enforce_admins"] = {"enabled": enabled}

    def token_scopes(self):
        self._called("token_scopes")
        return self.scopes

    def set_branch_protection(self, branch, body):
        self._called("set_branch_protection")
        self.sent.append(("set_branch_protection", copy.deepcopy(body)))
        status = body.get("required_status_checks")
        rule = {"enforce_admins": {"enabled": bool(body.get("enforce_admins"))},
                "allow_force_pushes": {"enabled": bool(body.get("allow_force_pushes"))},
                "allow_deletions": {"enabled": bool(body.get("allow_deletions"))}}
        if status is not None:
            rule["required_status_checks"] = {"strict": status["strict"], "contexts": [c["context"] for c in status["checks"]],
                                              "checks": copy.deepcopy(status["checks"])}
        if body.get("required_pull_request_reviews") is not None:
            rule["required_pull_request_reviews"] = copy.deepcopy(body["required_pull_request_reviews"])
        if body.get("restrictions"):
            rule["restrictions"] = {"users": [{"login": u} for u in body["restrictions"]["users"]],
                                    "teams": [{"slug": t} for t in body["restrictions"]["teams"]],
                                    "apps": [{"slug": a} for a in body["restrictions"]["apps"]]}
        for name in ("required_linear_history", "block_creations", "required_conversation_resolution", "lock_branch", "allow_fork_syncing"):
            if name in body:
                rule[name] = {"enabled": bool(body[name])}
        self.protection = rule

    def _apply_ruleset(self, ruleset):
        for ref in ruleset["conditions"]["ref_name"]["include"]:
            branch = ref.removeprefix("refs/heads/")
            kept = [r for r in self.rules.get(branch, []) if r.get("ruleset_id") != ruleset["id"]]
            self.rules[branch] = kept + ([{**r, "ruleset_id": ruleset["id"]} for r in ruleset["rules"]]
                                         if ruleset["enforcement"] == "active" else [])

    def create_ruleset(self, body):
        self._called("create_ruleset")
        self.sent.append(("create_ruleset", copy.deepcopy(body)))
        made = {"id": 100 + len(self.ruleset_list), **copy.deepcopy(body)}
        self.ruleset_list.append(made)
        if self.rules is None:
            self.rules = {}
        self._apply_ruleset(made)
        return {"id": made["id"], "name": made["name"]}

    def update_ruleset(self, ruleset_id, body):
        self._called("update_ruleset")
        self.sent.append(("update_ruleset", copy.deepcopy(body)))
        found = next(r for r in self.ruleset_list if r["id"] == ruleset_id)
        found.update(copy.deepcopy(body))
        self._apply_ruleset(found)

    def set_workflow_permissions(self, body):
        self._called("set_workflow_permissions")
        self.sent.append(("set_workflow_permissions", copy.deepcopy(body)))
        self.permissions.update(body)

    def set_security(self, body):
        self._called("set_security")
        self.sent.append(("set_security", copy.deepcopy(body)))
        security = {**(REPOSITORY["security_and_analysis"] if "security_and_analysis" not in self.repository_changes
                       else self.repository_changes["security_and_analysis"])}
        security.update(copy.deepcopy(body["security_and_analysis"]))
        self.repository_changes["security_and_analysis"] = security

    def create_event_policy(self, body):
        self._called("create_event_policy")
        self.sent.append(("create_event_policy", copy.deepcopy(body)))
        made = recorded_policy()
        made["id"], made["name"], made["enforcement"] = 200 + len(self.policies or []), body["name"], body["enforcement"]
        made["conditions"] = copy.deepcopy(body["conditions"])
        made["rules"] = copy.deepcopy(body["rules"])
        self.policies = (self.policies or []) + [made]
        return {"id": made["id"], "name": made["name"]}

    def fresh_repository(self):
        """What a repository the owner just created has: no rule, no ruleset, the defaults of Actions, no policy."""
        self.protection, self.rules, self.ruleset_list, self.policies = None, {}, [], []
        self.permissions = {"default_workflow_permissions": "write", "can_approve_pull_request_reviews": True}
        self.repository_changes["security_and_analysis"] = {"secret_scanning": {"status": "disabled"},
                                                            "secret_scanning_push_protection": {"status": "disabled"}}
        self.run_counts = {}
        self.fork_policy = {"approval_policy": "first_time_contributors"}
        self.actions = {"enabled": True, "allowed_actions": "all"}

    # ------------------------------------------------------------- for tests

    def protect(self, **changes):
        """The protection rule of github-and-ci.md, section 7.1, as the API reports it."""
        self.protection = {
            "required_status_checks": {"strict": True, "contexts": ["verify-trusted", "approval-gate"],
                                       "checks": [{"context": "verify-trusted", "app_id": 15368},
                                                  {"context": "approval-gate", "app_id": 15368}]},
            "enforce_admins": {"enabled": True},
            "required_pull_request_reviews": {"required_approving_review_count": 0},
            "allow_force_pushes": {"enabled": False},
            "allow_deletions": {"enabled": False},
            **changes,
        }

    def set_up(self, human_public_key, **protection):
        """Everything section 7 and 8.2 ask for: both rules, the settings of Actions, and the owner's signing key."""
        self.protect(**protection)
        self.ruleset_list = [{"id": 1, "name": "records", "target": "branch", "enforcement": "active", "bypass_actors": [],
                          "conditions": {"ref_name": {"include": ["refs/heads/factory-records"], "exclude": []}},
                          "rules": [{"type": "deletion"}, {"type": "non_fast_forward"}, {"type": "required_linear_history"}]}]
        self.rules = {"factory-records": [{"type": "deletion", "ruleset_id": 1}, {"type": "non_fast_forward", "ruleset_id": 1},
                                          {"type": "required_linear_history", "ruleset_id": 1}]}
        self.permissions = {"default_workflow_permissions": "read", "can_approve_pull_request_reviews": False}
        self.keys = {"owner": [human_public_key]}
        self.policies = policies_of_section_7_3()
        self.run_counts = {"verify-trusted.yml": 1, "approval-gate.yml": 1, "factory-agent.yml": 0}

    def add_check(self, commit, name, conclusion="success", status="completed", started="2026-11-25T10:05:00Z",
                  app="github-actions"):
        """A check run on a commit, as a job of GitHub Actions leaves it."""
        runs = self.checks.setdefault(commit, [])
        runs.append({"id": 9000 + len(runs), "name": name, "status": status,
                     "conclusion": conclusion if status == "completed" else None,
                     "started_at": started, "app": {"slug": app}})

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
