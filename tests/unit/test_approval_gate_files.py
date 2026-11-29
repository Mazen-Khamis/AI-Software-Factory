"""Tests of what the factory ships to a project for the merge: the workflow `approval-gate` and the gate script.

The workflow is checked statically against github-and-ci.md, section 6.2, and
ADR-0005, point 4. What the gate script decides is tested in test_merge_rule.py;
whether the job does on GitHub what it says is shown by the integration tests.
"""

import json
import re
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]
SHIPPED = ROOT / "src" / "factory" / "project_files"
WORKFLOW_FILE = SHIPPED / ".github" / "workflows" / "approval-gate.yml"
SCRIPT = SHIPPED / ".factory" / "gate" / "approval_gate.py"
TEXT = WORKFLOW_FILE.read_text(encoding="utf-8")
WORKFLOW = yaml.safe_load(TEXT)
TRIGGERS = WORKFLOW[True]            # YAML reads the key `on` as the boolean true
JOB = WORKFLOW["jobs"]["approval-gate"]
STEPS = JOB["steps"]
CODE = "\n".join(line for line in TEXT.splitlines() if not line.lstrip().startswith("#"))


@pytest.mark.req("FR-033", "FR-022")
def test_workflow_is_started_by_pull_request_target_also_by_a_label_with_the_run_name_of_the_specification():
    assert TRIGGERS == {"pull_request_target": {"types": ["opened", "synchronize", "reopened", "labeled"]}}
    assert WORKFLOW["run-name"] == ("approval-gate pr-${{ github.event.pull_request.number }} "
                                    "${{ github.event.pull_request.head.sha }}")
    assert WORKFLOW["name"] == "approval-gate"
    assert set(WORKFLOW["jobs"]) == {"approval-gate"}                  # the name of the required check


@pytest.mark.req("FR-033")
def test_job_always_runs_so_that_a_skipped_job_can_never_count_as_a_passed_check():
    """GitHub reports a skipped job as a success of a required check."""
    assert "if" not in JOB
    # One step has a condition: the checkout of the commits of an owner branch (ADR-0009). A step that is
    # skipped does not skip the job, and the step that applies the rule, the last one, has no condition.
    assert {step["name"]: step["if"] for step in STEPS if "if" in step} == {
        "Check out the head of an owner branch": "startsWith(github.event.pull_request.head.ref, 'owner/')"}
    assert "if" not in STEPS[-1] and STEPS[-1]["name"] == "Apply the rule for a merge"
    assert not any(step.get("continue-on-error") for step in STEPS) and "continue-on-error" not in JOB


@pytest.mark.req("FR-033", "SR-021")
def test_permissions_are_read_only_and_exactly_those_of_the_specification():
    assert WORKFLOW["permissions"] == {"contents": "read", "actions": "read", "attestations": "read"}
    assert "permissions" not in JOB
    assert "write" not in CODE


@pytest.mark.req("SR-021")
def test_no_secret_of_the_repository_no_cache_and_the_job_token_in_one_step_only():
    assert "secrets." not in TEXT and "secrets[" not in TEXT
    assert "cache" not in CODE.lower()
    assert "allow-unsafe-pr-checkout" not in TEXT
    with_token = [step["name"] for step in STEPS if "github.token" in json.dumps(step) or "GITHUB_TOKEN" in json.dumps(step)]
    assert with_token == ["Apply the rule for a merge"]
    assert STEPS[-1]["env"] == {"GH_TOKEN": "${{ github.token }}"}


@pytest.mark.req("FR-033", "SR-021")
def test_no_code_and_no_checkout_of_the_task_branch():
    checkouts = [step for step in STEPS if step.get("uses", "").startswith("actions/checkout@")]
    assert [(c["with"]["path"], c["with"]["ref"]) for c in checkouts] == [
        ("trusted", "${{ github.event.repository.default_branch }}"),
        ("records", "factory-records"),
        ("candidate", "${{ github.event.pull_request.head.sha }}"),
    ]
    assert all(c["with"]["persist-credentials"] is False for c in checkouts)
    assert checkouts[1]["with"]["fetch-depth"] == 0                    # the whole history of the records is checked
    # A task branch is never checked out: the one checkout of a head is for an owner branch only (ADR-0009),
    # whose commits the rule reads and never runs. The name of the branch reaches the script through the
    # environment and is used in that one condition, nowhere else.
    assert checkouts[2]["name"] == "Check out the head of an owner branch" and "if" in checkouts[2]
    assert TEXT.count("head.ref") == 2 and TEXT.count("HEAD_REF") == 1 and "github.head_ref" not in TEXT
    code = [step.get("run", "") for step in STEPS]
    assert not any("candidate/" in run or "cd candidate" in run or "pip install" in run and "candidate" in run for run in code)
    assert JOB["env"] == {"HEAD_REF": "${{ github.event.pull_request.head.ref }}",
                          "HEAD_SHA": "${{ github.event.pull_request.head.sha }}",
                          "PULL_REQUEST": "${{ github.event.pull_request.number }}",
                          "DEFAULT_BRANCH": "${{ github.event.repository.default_branch }}"}
    assert "${{" not in "".join(step.get("run", "") for step in STEPS)
    assert [step["name"] for step in STEPS if "head.sha" in json.dumps(step.get("with", {}))] == [
        "Check out the head of an owner branch"]


@pytest.mark.req("SR-021")
def test_every_action_is_pinned_to_a_full_commit_and_to_the_commits_verify_trusted_uses():
    lines = [line.strip() for line in TEXT.splitlines() if "uses:" in line]
    assert len(lines) == 4
    for line in lines:
        assert re.search(r"uses: actions/[a-z-]+@[0-9a-f]{40} # v\d+\.\d+\.\d+$", line), line
    other = (SHIPPED / ".github" / "workflows" / "verify-trusted.yml").read_text(encoding="utf-8")
    for line in lines:
        assert line.split("uses: ")[1] in other
    assert JOB["runs-on"] == "ubuntu-24.04" and JOB["timeout-minutes"] == 10


@pytest.mark.req("FR-033", "FR-081")
def test_gh_is_installed_in_the_pinned_version_with_the_checksum_of_the_devcontainer():
    install = STEPS[0]
    assert install["name"] == "Install gh in the pinned version"
    dockerfile = (ROOT / ".devcontainer" / "Dockerfile").read_text(encoding="utf-8")
    version = re.search(r"ARG GH_VERSION=(\S+)", dockerfile).group(1)
    checksum = re.search(r"ARG GH_SHA256_AMD64=([0-9a-f]{64})", dockerfile).group(1)
    assert install["env"] == {"GH_VERSION": version, "GH_SHA256": checksum}
    assert tuple(int(part) for part in version.split(".")) >= (2, 102, 0)
    run = install["run"]
    assert run.index("sha256sum -c -") < run.index("tar -xzf") < run.index("--version")
    assert 'echo "GATE=$RUNNER_TEMP/gate" >> "$GITHUB_ENV"' in run
    assert "runner." not in json.dumps(JOB["env"])
    assert STEPS[-1]["run"] == ('python trusted/.factory/gate/approval_gate.py --records records --trusted trusted '
                                '--candidate candidate --gh "$GATE/bin/gh"')


@pytest.mark.req("FR-033")
def test_pyyaml_is_installed_in_one_pinned_version_with_require_hashes_and_nothing_else_is_installed():
    step = next(s for s in STEPS if s["name"] == "Install PyYAML in the pinned version")
    assert re.fullmatch(r"pyyaml==\d+\.\d+\.\d+ --hash=sha256:[0-9a-f]{64}", step["env"]["PYYAML"])
    assert "--require-hashes" in step["run"] and "--only-binary :all:" in step["run"] and "--no-deps" in step["run"]
    assert CODE.count("pip install") == 1
    setup = next(s for s in STEPS if s["name"] == "Set up Python")
    assert setup["with"] == {"python-version": "3.12.16"}


@pytest.mark.req("FR-033")
def test_steps_are_in_the_order_of_the_specification():
    assert [step["name"] for step in STEPS] == [
        "Install gh in the pinned version", "Check out the default branch", "Check out the records branch",
        "Check out the head of an owner branch", "Set up Python", "Install PyYAML in the pinned version", "Apply the rule for a merge"]


@pytest.mark.support
def test_shipped_gate_files_are_utf8_without_bom_and_lf_only():
    for file in (WORKFLOW_FILE, SCRIPT):
        raw = file.read_bytes()
        assert not raw.startswith(b"\xef\xbb\xbf") and b"\r" not in raw and raw.endswith(b"\n"), file.name
        raw.decode("utf-8")


@pytest.mark.support
def test_gate_script_is_shipped_with_the_package():
    text = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    assert "project_files/.factory/gate/*.py" in text and "project_files/.github/workflows/*.yml" in text
