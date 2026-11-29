"""Integration tests of a change of the owner through an owner branch (ADR-0009), against GitHub.

WRITTEN, NOT RUN. They were written without a run on GitHub, from the decision record and from the
answers of the API the other integration tests already read. The first time the owner runs them is
their own test.

ADR-0009 asks that OC-01 and OC-05 run against GitHub before the decision is relied on. They need the
workflows and the gate script of this version on the default branch of the project (brought in by the
exception of ADR-0008), and pull requests the owner makes himself. Like the other integration tests,
these only look: none opens, merges or changes anything. A test whose variable is not set is skipped
and names the variable.

    FACTORY_INTEGRATION_REPO       the local clone of the project, `main` pulled, and the heads of the
                                   pull requests fetched (`git fetch origin pull/<n>/head`)
    FACTORY_OWNER_PR_RETIRED       OC-01: an open pull request of a branch `owner/…` whose commit is signed
                                   with a human key that the list of signers of `main` has retired
    FACTORY_OWNER_PR_DATED_BACK    OC-01: the same, with a commit dated back before the limit of that key
    FACTORY_OWNER_PR_UNCHECKED     OC-05: an open pull request of an owner branch whose checks did not pass,
                                   after the owner tried to merge it with GitHub's own button
    FACTORY_OWNER_PR_BUTTON        OC-05: a pull request of an honest owner change that the owner merged with
                                   GitHub's own button after both checks had passed
"""

import calendar
import json
import os
import subprocess
import time
from pathlib import Path

import pytest

from factory.merge_rule import OWNER_BRANCH, check_owner_change

pytestmark = pytest.mark.integration

REPO = os.environ.get("FACTORY_INTEGRATION_REPO")
CHECKS = ("verify-trusted", "approval-gate")


class Live:
    def __init__(self):
        if not REPO:
            pytest.skip("FACTORY_INTEGRATION_REPO is not set; it names the local clone of the project repository")
        self.repo = Path(REPO)
        url = self.git("remote", "get-url", "origin")
        self.name = url.removesuffix(".git").split("github.com")[-1].lstrip(":/")

    def git(self, *args, check=True):
        done = subprocess.run(["git", "-C", str(self.repo), *args], capture_output=True, text=True)
        if check and done.returncode != 0:
            pytest.fail(f"git {' '.join(args)}: {done.stderr.strip()}")
        return done.stdout.strip()

    def api(self, path):
        done = subprocess.run(["gh", "api", "-H", "Accept: application/vnd.github+json", f"repos/{self.name}/{path}"],
                              capture_output=True, text=True)
        if done.returncode != 0:
            pytest.fail(f"GET {path}: {done.stderr.strip()}")
        return json.loads(done.stdout)

    def pull(self, variable):
        """The pull request the owner named in a variable. Skips if the variable is not set."""
        number = os.environ.get(variable)
        if not number:
            pytest.skip(f"{variable} is not set; it names the pull request to look at (see the head of this file)")
        pull = self.api(f"pulls/{int(number)}")
        assert OWNER_BRANCH.fullmatch(pull["head"]["ref"]), f"pull request {number} is not of an owner branch"
        for commit in (pull["base"]["sha"], pull["head"]["sha"]):
            if subprocess.run(["git", "-C", str(self.repo), "cat-file", "-e", f"{commit}^{{commit}}"]).returncode != 0:
                pytest.fail(f"the commit {commit} of pull request {number} is not in the local clone; fetch it first")
        return pull

    def conclusions(self, head):
        """The conclusion of the latest run of each required check on a commit, from GitHub Actions only."""
        runs = self.api(f"commits/{head}/check-runs?per_page=100")["check_runs"]
        found = {}
        for name in CHECKS:
            mine = [r for r in runs if r["name"] == name and (r.get("app") or {}).get("slug") == "github-actions"]
            latest = max(mine, key=lambda r: (r.get("started_at") or "", r["id"]), default=None)
            found[name] = (latest or {}).get("conclusion") if latest and latest["status"] == "completed" else None
        return found


@pytest.fixture(scope="module")
def live():
    return Live()


@pytest.mark.req("SR-024", "FR-033")
@pytest.mark.parametrize("variable", ["FACTORY_OWNER_PR_RETIRED", "FACTORY_OWNER_PR_DATED_BACK"])
def test_oc01_owner_commit_signed_with_a_retired_key_is_refused_by_both_checks_and_by_the_core(live, variable):
    """Also for a commit dated back before the limit: the key is judged at the time of the check."""
    pull = live.pull(variable)
    base, head = pull["base"]["sha"], pull["head"]["sha"]
    conclusions = live.conclusions(head)
    print("checks:", conclusions, "| mergeable state:", pull.get("mergeable_state"))
    assert conclusions == {"verify-trusted": "failure", "approval-gate": "failure"}
    assert pull["state"] == "open" and pull["merged"] is False
    problems = check_owner_change(live.repo, base, head)
    print("the core says:", problems)
    assert problems and any("no good signature" in problem or "valid at the time of this check" in problem for problem in problems)
    if variable.endswith("DATED_BACK"):
        committed = int(live.git("log", "-1", "--format=%ct", head))
        print("the commit claims the time", time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(committed)))
        assert committed < time.time() - 3600, "this commit is not dated back"


@pytest.mark.req("FR-033")
def test_oc05_owner_change_whose_checks_did_not_pass_is_not_merged_by_the_button_of_github(live):
    pull = live.pull("FACTORY_OWNER_PR_UNCHECKED")
    conclusions = live.conclusions(pull["head"]["sha"])
    print("checks:", conclusions, "| mergeable state:", pull.get("mergeable_state"))
    assert any(conclusion != "success" for conclusion in conclusions.values())
    assert pull["state"] == "open" and pull["merged"] is False
    assert pull.get("mergeable_state") == "blocked", "GitHub does not say that the protection rule blocks this merge"
    default = live.api("")["default_branch"]
    assert live.api(f"branches/{default}")["commit"]["sha"] != pull["head"]["sha"]


@pytest.mark.req("FR-032", "FR-033")
def test_oc05_owner_change_merged_by_the_button_of_github_after_the_checks_is_what_the_core_would_have_merged(live):
    pull = live.pull("FACTORY_OWNER_PR_BUTTON")
    base, head = pull["base"]["sha"], pull["head"]["sha"]
    assert pull["merged"] is True
    assert live.conclusions(head) == {"verify-trusted": "success", "approval-gate": "success"}
    merge = pull["merge_commit_sha"]
    live.git("fetch", "--quiet", "origin", merge)
    parents = live.git("rev-list", "--parents", "-n", "1", merge).split()[1:]
    print("merge commit", merge, "parents", parents)
    assert parents == [base, head], "not a merge commit of exactly the base and the head that were checked"
    assert live.git("rev-parse", f"{merge}^{{tree}}") == live.git("rev-parse", f"{head}^{{tree}}")
    # the rule of the core holds for this base and head, judged at the time of the merge
    merged_at = calendar.timegm(time.strptime(pull["merged_at"], "%Y-%m-%dT%H:%M:%SZ"))
    assert check_owner_change(live.repo, base, head, merged_at) == []
