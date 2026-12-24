"""Tests of the shipped workflow `public-view.yml`: the public read-only view by GitHub Pages (FR-194, RC-018, stage C.1e).

The workflow is checked statically: what starts it, what its jobs may do, what it installs and what it runs. That the
export it runs refuses a project that is not open is the test of the export (FR-166); that GitHub publishes the page
is the live acceptance (VR-022).
"""

import re
import shlex
import subprocess
import tomllib
from pathlib import Path

import pytest
import yaml

from factory.cli import app
from factory.project_setup import EVENT_POLICY, SHIPPED, shipped_files

ROOT = Path(__file__).resolve().parents[2]
PATH = ".github/workflows/public-view.yml"
TEXT = (SHIPPED / PATH).read_text(encoding="utf-8")
WORKFLOW = yaml.safe_load(TEXT)
JOBS = WORKFLOW["jobs"]
EXPORT = {step["name"]: step for step in JOBS["export"]["steps"]}
FULL_COMMIT = re.compile(r"[0-9a-f]{40}")


def triggers(workflow: dict) -> dict:
    return workflow[True]                 # YAML reads the key `on` as the boolean true


@pytest.mark.req("FR-194", "SR-021")
def test_only_a_push_to_main_the_schedule_and_a_start_by_hand_start_the_view():
    assert triggers(WORKFLOW) == {"push": {"branches": ["main"]},
                                  "schedule": [{"cron": "*/30 * * * *"}],  # every 30 minutes: a push to the records branch starts nothing
                                  "workflow_dispatch": None}
    assert "pull_request" not in TEXT                                     # neither pull_request nor pull_request_target


@pytest.mark.req("FR-194", "SR-007")
def test_the_job_that_runs_the_factory_can_only_read_and_the_one_that_publishes_runs_nothing():
    assert WORKFLOW["permissions"] == {"contents": "read"}
    assert "permissions" not in JOBS["export"]                            # the workflow's: read the repository, nothing else
    assert JOBS["deploy"]["permissions"] == {"pages": "write", "id-token": "write"}
    assert set(JOBS) == {"export", "deploy"} and JOBS["deploy"]["needs"] == "export"
    assert all("uses" in step and "run" not in step for step in JOBS["deploy"]["steps"])
    assert JOBS["deploy"]["environment"]["name"] == "github-pages"


@pytest.mark.req("FR-194", "SR-021")
def test_every_action_is_pinned_to_a_full_commit_with_its_version_in_a_comment():
    lines = [line for line in TEXT.splitlines() if "uses:" in line]
    assert len(lines) == 6
    for line in lines:
        assert re.search(r"uses: actions/[a-z-]+@[0-9a-f]{40} # v\d+\.\d+\.\d+$", line), line


@pytest.mark.req("FR-194", "SR-055")
def test_no_secret_no_token_and_no_checkout_that_keeps_a_credential():
    assert "secrets." not in TEXT and "secrets[" not in TEXT
    assert "GITHUB_TOKEN" not in TEXT and "github.token" not in TEXT and not re.search(r"^\s*token:", TEXT, re.M)
    checkouts = [step["with"] for step in JOBS["export"]["steps"] if step.get("uses", "").startswith("actions/checkout@")]
    assert [checkout["ref"] for checkout in checkouts] == ["main", "factory-records"]
    assert all(checkout["persist-credentials"] is False for checkout in checkouts)


@pytest.mark.req("FR-194", "FR-166")
def test_nothing_is_published_when_the_export_fails():
    """Every step after the export runs only if it succeeded: no condition, no continue-on-error, anywhere."""
    for job in JOBS.values():
        for step in job["steps"]:
            assert "if" not in step and "continue-on-error" not in step, step["name"]
        assert "if" not in job and "continue-on-error" not in job
    names = list(EXPORT)
    assert names.index("Export the command center") == names.index("Upload the page") - 1 == len(names) - 2


@pytest.mark.req("FR-194", "FR-166")
def test_the_view_runs_the_real_export_command_into_the_folder_it_uploads():
    step = EXPORT["Export the command center"]
    assert step["working-directory"] == "project"
    words = shlex.split(step["run"])
    assert words == ["factory", "export", "--public", "$WORK/site"]
    parsed = app.build_parser().parse_args(words[1:])
    assert parsed.label == "export" and str(parsed.public) == "$WORK/site"
    assert EXPORT["Upload the page"]["with"] == {"path": "${{ env.WORK }}/site"}


@pytest.mark.req("FR-194", "SR-021")
def test_the_factory_is_installed_from_one_full_commit_of_its_public_repository():
    assert WORKFLOW["env"]["FACTORY_REPOSITORY"] == "https://github.com/Mazen-Khamis/AI-Software-Factory"
    assert FULL_COMMIT.fullmatch(WORKFLOW["env"]["FACTORY_COMMIT"])       # never a tag or a branch
    install = EXPORT["Install the factory at its commit"]["run"]
    assert 'pip install --quiet --no-deps --no-build-isolation "git+${FACTORY_REPOSITORY}@${FACTORY_COMMIT}"' in install
    assert "grep -Eqx '[0-9a-f]{40}'" in EXPORT["Check the commit of the factory"]["run"]      # checked again in the run


@pytest.mark.req("FR-194", "SR-021")
def test_every_dependency_of_the_factory_is_pinned_with_its_hash():
    install = EXPORT["Install the factory at its commit"]
    assert '--require-hashes --only-binary :all: --no-deps -r "$WORK/requirements.txt"' in install["run"]
    pinned = {}
    for line in install["env"]["REQUIREMENTS"].splitlines():
        name, version, digest = re.fullmatch(r"([a-z0-9-]+)==([\w.]+) --hash=sha256:([0-9a-f]{64})", line).groups()
        pinned[name] = version
    declared = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]["dependencies"]
    names = {re.match(r"[A-Za-z0-9_.-]+", dependency)[0].lower().replace("_", "-") for dependency in declared}
    assert names <= set(pinned) and "setuptools" in pinned                # setuptools builds the factory without isolation


@pytest.mark.req("FR-194")
def test_the_pinned_commit_is_one_of_the_history_of_this_factory():
    commit = WORKFLOW["env"]["FACTORY_COMMIT"]
    if subprocess.run(["git", "-C", str(ROOT), "rev-parse", "--git-dir"], capture_output=True).returncode != 0:
        pytest.skip("no Git folder: the factory is not a checkout here")
    shallow = subprocess.run(["git", "-C", str(ROOT), "rev-parse", "--is-shallow-repository"], capture_output=True, text=True)
    if shallow.stdout.strip() == "true":
        pytest.skip("a shallow checkout (as in CI) holds not the whole history; the test needs a full clone")
    found = subprocess.run(["git", "-C", str(ROOT), "merge-base", "--is-ancestor", commit, "HEAD"], capture_output=True)
    assert found.returncode == 0, f"{commit} is not in the history of HEAD"


@pytest.mark.req("FR-194", "SR-007")
def test_the_view_is_shipped_and_the_event_policy_allows_each_shipped_workflow_exactly_its_triggers():
    assert PATH in shipped_files()
    workflows = {path for path in shipped_files() if path.startswith(".github/workflows/")}
    assert set(EVENT_POLICY) == workflows
    for path in workflows:
        assert set(EVENT_POLICY[path]) == set(triggers(yaml.safe_load(shipped_files()[path]))), path
