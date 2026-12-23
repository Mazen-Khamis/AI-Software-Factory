"""Tests of what the factory ships to a project: the workflow `verify-trusted` and its script.

The workflow is checked statically against github-and-ci.md, section 4.2, and
ADR-0003, point 3. Whether it does on GitHub what it says is shown by the
integration tests.
"""

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

from factory.records import load_record, state_of

SHIPPED = Path(__file__).resolve().parents[2] / "src" / "factory" / "project_files"
WORKFLOW_FILE = SHIPPED / ".github" / "workflows" / "verify-trusted.yml"
SCRIPT = SHIPPED / ".factory" / "verify" / "make_result.py"
TEXT = WORKFLOW_FILE.read_text(encoding="utf-8")
WORKFLOW = yaml.safe_load(TEXT)
TRIGGERS = WORKFLOW[True]            # YAML reads the key `on` as the boolean true
JOBS = WORKFLOW["jobs"]


def steps(job):
    return JOBS[job]["steps"]


def uses(job):
    return [step["uses"] for step in steps(job) if "uses" in step]


# ------------------------------------------------------------------- workflow

@pytest.mark.req("FR-080", "SR-021")
def test_workflow_is_started_by_pull_request_target_only_with_the_run_name_of_the_specification():
    assert TRIGGERS == {"pull_request_target": {"types": ["opened", "synchronize", "reopened"]}}
    assert WORKFLOW["run-name"] == ("verify-trusted pr-${{ github.event.pull_request.number }} "
                                    "${{ github.event.pull_request.head.sha }}")
    assert WORKFLOW["name"] == "verify-trusted"


@pytest.mark.req("SR-021")
def test_permissions_of_both_jobs():
    assert WORKFLOW["permissions"] == {"contents": "read"}
    assert "permissions" not in JOBS["verify-trusted"]                 # the job that runs the code: read only
    assert JOBS["attest"]["permissions"] == {"contents": "read", "id-token": "write", "attestations": "write"}
    assert set(JOBS) == {"verify-trusted", "attest"}
    assert "write" not in json.dumps(JOBS["verify-trusted"])


@pytest.mark.req("SR-021")
def test_no_secret_no_cache_and_no_unsafe_checkout_anywhere():
    assert "secrets." not in TEXT and "secrets[" not in TEXT
    assert "GITHUB_TOKEN" not in TEXT and "github.token" not in TEXT
    code = "\n".join(line for line in TEXT.splitlines() if not line.lstrip().startswith("#"))
    # the only mention of a cache is the option that switches the cache of pytest off
    assert "cache" not in code.lower().replace("-p no:cacheprovider", "")
    assert "allow-unsafe-pr-checkout" not in TEXT                      # left at its default, false
    for job in JOBS:
        for step in steps(job):
            assert "cache" not in json.dumps(step.get("with", {})).lower()


@pytest.mark.req("SR-021")
def test_every_action_is_pinned_to_a_full_commit_with_its_version_in_a_comment():
    lines = [line for line in TEXT.splitlines() if "uses:" in line]
    assert len(lines) == 7
    for line in lines:
        assert re.search(r"uses: actions/[a-z-]+@[0-9a-f]{40} # v\d+\.\d+\.\d+$", line), line


@pytest.mark.req("SR-021", "FR-080")
def test_two_checkouts_of_exact_commits_without_credentials():
    checkouts = [step for step in steps("verify-trusted") if step.get("uses", "").startswith("actions/checkout@")]
    assert [(c["with"]["path"], c["with"]["ref"]) for c in checkouts] == [
        ("trusted", "${{ github.sha }}"),
        ("candidate", "${{ github.event.pull_request.head.sha }}"),
        ("records", "factory-records"),              # for an owner branch only, as data (ADR-0022, decision 1)
    ]
    assert checkouts[2]["if"] == "steps.kind.outputs.kind == 'owner'"
    assert all(c["with"]["persist-credentials"] is False for c in checkouts)


@pytest.mark.req("SR-021")
def test_attest_needs_the_verification_checks_out_nothing_and_runs_no_command():
    attest = JOBS["attest"]
    assert attest["needs"] == "verify-trusted"
    assert attest["if"] == "always() && needs.verify-trusted.outputs.result_written == 'true'"
    assert [u.split("@")[0] for u in uses("attest")] == ["actions/download-artifact", "actions/attest-build-provenance"]
    assert not any("run" in step for step in attest["steps"])
    assert attest["steps"][1]["with"] == {"subject-path": "result.json"}
    assert JOBS["verify-trusted"]["outputs"] == {"result_written": "${{ steps.uploaded.outputs.written }}"}


@pytest.mark.req("FR-080", "FR-084")
def test_steps_of_the_verification_job_are_in_the_order_of_the_specification():
    job = steps("verify-trusted")
    names = [step["name"] for step in job]
    order = ["Check the name of the head branch", "Check out the default branch at the commit of this run",
             "Check out the head of the pull request", "Set up Python", "Compute the test state",
             "Scan the commits of the pull request for secrets", "Copy the approved tests over the candidate and run them",
             "Write result.json", "Upload result.json", "Say that the result exists", "Fail unless the result is passed"]
    # two more steps, for an owner branch only (ADR-0009); see the tests of the owner branch below
    owner_only = ["Check out the records branch", "Install PyYAML in the pinned version", "Judge the owner change"]
    assert [name for name in names if name not in owner_only] == order
    assert names.index(owner_only[1]) < names.index("Scan the commits of the pull request for secrets") < names.index(owner_only[2])
    by_name = {step["name"]: step for step in job}
    # the branch name reaches the shell only through the environment
    assert JOBS["verify-trusted"]["env"]["HEAD_REF"] == "${{ github.event.pull_request.head.ref }}"
    assert "${{" not in "".join(step.get("run", "") for step in job)
    assert "factory/TASK-[0-9]{4}/RUN-[0-9]{8}T[0-9]{6}Z-[0-9a-f]{6}" in by_name[order[0]]["run"]
    # the tests may fail; the result is written whatever they did, once the test state is known
    assert by_name[order[6]]["continue-on-error"] is True
    assert by_name[order[7]]["if"] == "always() && steps.state.outcome == 'success'"
    assert by_name[order[8]]["with"]["name"] == "result"
    # for a task branch, the steps of the tests run; for an owner branch, they do not
    assert by_name[order[4]]["if"] == by_name[order[6]]["if"] == "steps.kind.outputs.kind == 'task'"
    # the job is red unless the result is passed
    assert by_name[order[10]]["if"] == "always()" and 'test "$RESULT" = "passed"' in by_name[order[10]]["run"]
    assert by_name["Set up Python"]["with"] == {"python-version": "3.12.16"}


@pytest.mark.req("SR-021", "FR-080")
def test_gitleaks_is_pinned_by_checksum_and_scans_before_any_code_of_the_branch_runs():
    job = steps("verify-trusted")
    scan = next(step for step in job if step.get("id") == "scan")
    assert scan["env"] == {"GITLEAKS_VERSION": "8.30.1",
                           "GITLEAKS_SHA256": "551f6fc83ea457d62a0d98237cbad105af8d557003051f41f3e7ca7b3f2470eb"}
    assert "sha256sum -c -" in scan["run"] and "gitleaks\" git" in scan["run"]
    assert "--log-opts=\"${DEFINITION_SHA}..${HEAD_SHA}\"" in scan["run"]
    position = [step.get("id") for step in job]
    assert position.index("scan") < position.index("tests")
    before = job[:position.index("tests")]
    assert not any("candidate" in step.get("run", "") and "pip" in step.get("run", "") for step in before)


@pytest.mark.support
def test_shipped_files_are_utf8_without_bom_and_lf_only():
    for file in (WORKFLOW_FILE, SCRIPT):
        raw = file.read_bytes()
        raw.decode("utf-8")
        assert not raw.startswith(b"\xef\xbb\xbf")
        if os.name != "nt":                      # a Windows checkout may hold CRLF in the working tree
            assert b"\r" not in raw, file.name


# --------------------------------------------------------------------- script

TASK_YAML = b"""schema: factory/task/1
id: TASK-0001
requirement: REQ-0001
acceptance_tests: [tests/acceptance/test_hello.py]
test_support:
  - tests/acceptance/conftest.py
allowed_paths: [src/hello/]
instruction: Implement hello.
limits: {time_minutes: 20, turns: 30, runs: 3}
model: claude-sonnet-5-5
"""
HEAD_REF = "factory/TASK-0001/RUN-20261124T201503Z-3f9a0c"
JUNIT = ('<?xml version="1.0"?><testsuites><testsuite name="pytest" errors="{errors}" failures="{failures}" '
         'skipped="{skipped}" tests="{tests}"></testsuite></testsuites>')


def git(folder, *args):
    return subprocess.run(["git", "-C", str(folder), "-c", "user.name=Test", "-c", "user.email=test@example.invalid",
                           "-c", "core.autocrlf=false", "-c", "commit.gpgsign=false", *args],
                          check=True, capture_output=True, text=True).stdout.strip()


@pytest.fixture
def checkouts(tmp_path):
    """A trusted checkout with a task and its tests, a candidate that changed the test, and a work folder."""
    trusted = tmp_path / "trusted"
    files = {"tasks/TASK-0001.yaml": TASK_YAML,
             "tests/acceptance/test_hello.py": b"def test_hello():\n    assert True\n",
             "tests/acceptance/conftest.py": b"# support\n"}
    trusted.mkdir()
    git(trusted, "init", "--quiet", "--initial-branch=main")
    for path, content in files.items():
        (trusted / path).parent.mkdir(parents=True, exist_ok=True)
        (trusted / path).write_bytes(content)
    git(trusted, "add", "--all")
    git(trusted, "commit", "--quiet", "--message", "start")
    candidate = tmp_path / "candidate"
    (candidate / "tests" / "acceptance").mkdir(parents=True)
    (candidate / "tests" / "acceptance" / "test_hello.py").write_bytes(b"def test_hello():\n    pass  # weakened\n")
    return trusted, candidate, tmp_path / "work"


def script(command, *args, env=None, check=True):
    environment = {**os.environ, "HEAD_REF": HEAD_REF, "REPOSITORY_ID": "1100000001", "RUN_ID": "45480000001",
                   "RUN_ATTEMPT": "2", "PULL_REQUEST": "7", "HEAD_SHA": "9" * 40, "DEFINITION_SHA": "3" * 40,
                   "RUNNER_IMAGE": "ubuntu-24.04", **(env or {})}
    environment.pop("GITHUB_OUTPUT", None)
    result = subprocess.run([sys.executable, str(SCRIPT), command, *map(str, args)], env=environment,
                            capture_output=True, text=True)
    if check:
        assert result.returncode == 0, result.stderr
    return result


@pytest.mark.req("FR-080", "FR-081")
def test_test_state_of_the_script_equals_state_of_the_factory(checkouts):
    trusted, _, work = checkouts
    script("state", "--trusted", trusted, "--work", work)
    state = json.loads((work / "state.json").read_text())
    files = ["tests/acceptance/test_hello.py", "tests/acceptance/conftest.py"]
    assert state["test_state"] == state_of(trusted, "HEAD", files)
    assert (state["task"], state["run_ref"]) == ("TASK-0001", "RUN-20261124T201503Z-3f9a0c")
    assert (work / "acceptance-tests").read_bytes() == b"tests/acceptance/test_hello.py\0"


@pytest.mark.req("FR-080", "SR-020")
def test_approved_tests_replace_those_of_the_task_branch(checkouts):
    trusted, candidate, work = checkouts
    script("state", "--trusted", trusted, "--work", work)
    script("copy", "--trusted", trusted, "--candidate", candidate, "--work", work)
    for path in ("tests/acceptance/test_hello.py", "tests/acceptance/conftest.py"):
        assert (candidate / path).read_bytes() == (trusted / path).read_bytes()


@pytest.mark.req("SR-020")
@pytest.mark.skipif(os.name == "nt", reason="symbolic links need a privilege on Windows")
def test_copy_does_not_write_through_a_symbolic_link_of_the_task_branch(checkouts, tmp_path):
    trusted, candidate, work = checkouts
    outside = tmp_path / "outside"
    outside.mkdir()
    (candidate / "tests" / "acceptance" / "test_hello.py").unlink()
    (candidate / "tests" / "acceptance").rmdir()
    (candidate / "tests" / "acceptance").symlink_to(outside, target_is_directory=True)
    script("state", "--trusted", trusted, "--work", work)
    result = script("copy", "--trusted", trusted, "--candidate", candidate, "--work", work, check=False)
    assert result.returncode == 1 and "symbolic link" in result.stderr
    assert list(outside.iterdir()) == []


@pytest.mark.req("FR-081", "FR-084", "DR-022")
@pytest.mark.parametrize("junit,pytest_exit,scan,tests,expected", [
    (dict(tests=3, failures=0, errors=0, skipped=0), "0", "success", "success", "passed"),
    (dict(tests=3, failures=1, errors=0, skipped=0), "1", "success", "success", "failed"),
    (dict(tests=3, failures=0, errors=1, skipped=0), "1", "success", "success", "failed"),
    (dict(tests=3, failures=0, errors=0, skipped=0), "0", "failure", "skipped", "failed"),          # a secret was found
    (dict(tests=0, failures=0, errors=0, skipped=0), "5", "success", "success", "not executable"),  # no test collected
    (dict(tests=2, failures=0, errors=0, skipped=2), "0", "success", "success", "not executable"),  # nothing ran
    (None, None, "success", "failure", "not executable"),                                          # could not install
    (dict(tests=3, failures=0, errors=0, skipped=0), None, "success", "success", "not executable"),
    (dict(tests=3, failures=0, errors=0, skipped=0), "0", "success", "cancelled", "not executable"),
    (dict(tests=3, failures=1, errors=0, skipped=0), "0", "success", "success", "not executable"),  # contradiction
], ids=["passed", "failed", "error", "secret", "none collected", "all skipped", "no report", "no exit code",
        "cancelled", "contradiction"])
def test_result_file_conforms_and_its_result_follows_the_run(checkouts, junit, pytest_exit, scan, tests, expected):
    trusted, _, work = checkouts
    script("state", "--trusted", trusted, "--work", work)
    if junit is not None:
        (work / "junit.xml").write_text(JUNIT.format(**junit))
    if pytest_exit is not None:
        (work / "pytest-exit").write_text(pytest_exit + "\n")
    output = work / "result.json"
    printed = script("result", "--work", work, "--output", output, env={"SCAN_OUTCOME": scan, "TESTS_OUTCOME": tests})
    data = load_record(output)                                     # conforms to factory/result/1
    assert data["result"] == expected and f"result: {expected}" in printed.stdout
    assert data == {
        "schema": "factory/result/1", "repository_id": 1100000001, "run": {"id": 45480000001, "attempt": 2},
        "task": "TASK-0001", "run_ref": "RUN-20261124T201503Z-3f9a0c", "pull_request": 7,
        "implementation_commit": "9" * 40, "definition_commit": "3" * 40,
        "test_state": json.loads((work / "state.json").read_text())["test_state"], "result": expected,
        "environment": {"runner": "ubuntu-24.04", "python": ".".join(map(str, sys.version_info[:3]))},
        "tests": ({"total": junit["tests"], "failed": junit["failures"], "errors": junit["errors"],
                   "skipped": junit["skipped"]} if junit else {"total": 0, "failed": 0, "errors": 0, "skipped": 0}),
    }


@pytest.mark.req("FR-084")
@pytest.mark.parametrize("head_ref,task,word", [
    ("feature/anything", TASK_YAML, "not a task branch"),
    ("factory/TASK-0002/RUN-20261124T201503Z-3f9a0c", TASK_YAML, "does not exist"),
    (HEAD_REF, TASK_YAML.replace(b"[tests/acceptance/test_hello.py]", b"[../outside.py]"), "not a path inside"),
    (HEAD_REF, TASK_YAML.replace(b"[tests/acceptance/test_hello.py]", b"[tests/acceptance/missing.py]"), "not a file"),
    (HEAD_REF, TASK_YAML.replace(b"acceptance_tests: [tests/acceptance/test_hello.py]\n", b""), "no field"),
    (HEAD_REF, TASK_YAML.replace(b"[tests/acceptance/test_hello.py]", b"tests/acceptance/test_hello.py"), "not a list"),
], ids=["branch", "task missing", "path outside", "file missing", "field missing", "not a list"])
def test_what_cannot_be_verified_as_specified_is_not_executable(checkouts, head_ref, task, word):
    trusted, _, work = checkouts
    (trusted / "tasks" / "TASK-0001.yaml").write_bytes(task)
    git(trusted, "commit", "--quiet", "--allow-empty", "--all", "--message", "task")
    result = script("state", "--trusted", trusted, "--work", work, env={"HEAD_REF": head_ref}, check=False)
    assert result.returncode == 1
    assert "not executable" in result.stderr and word in result.stderr
    assert not (work / "state.json").exists()


@pytest.mark.support
def test_script_uses_the_standard_library_only():
    import ast
    imported = set()
    for node in ast.walk(ast.parse(SCRIPT.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            imported |= {alias.name.split(".")[0] for alias in node.names}
        elif isinstance(node, ast.ImportFrom):
            imported.add((node.module or "").split(".")[0])
    assert imported <= set(sys.stdlib_module_names)
    assert hashlib.sha256(b"").hexdigest()            # (hashlib is what the state identifier uses)


# ----------------------------------------------------------------- actionlint

ROOT = Path(__file__).resolve().parents[2]
ACTIONLINT = shutil.which("actionlint")
needs_actionlint = pytest.mark.skipif(ACTIONLINT is None, reason="actionlint is not installed; it is part of the devcontainer")


def actionlint(*files):
    """Run actionlint without its optional helpers, so that the result is the same everywhere."""
    return subprocess.run([ACTIONLINT, "-shellcheck=", "-pyflakes=", *map(str, files)], capture_output=True, text=True)


@pytest.mark.req("FR-080", "SR-021")
@needs_actionlint
def test_every_shipped_workflow_is_a_valid_workflow_file():
    """GitHub refuses an invalid workflow file only in the repository of a project, when it is used."""
    workflows = sorted((SHIPPED / ".github" / "workflows").glob("*.yml"))
    assert workflows, "no shipped workflow was found"
    result = actionlint(*workflows)
    assert result.returncode == 0 and result.stdout == "", result.stdout + result.stderr


@pytest.mark.support
@needs_actionlint
def test_actionlint_finds_the_error_that_the_first_integration_run_met(tmp_path):
    """`runner.temp` in the env of a job: GitHub answered "Unrecognized named-value: 'runner'" (25 Nov 2026)."""
    broken = tmp_path / "verify-trusted.yml"
    broken.write_text(TEXT.replace("      RUNNER_IMAGE: ubuntu-24.04\n",
                                   "      RUNNER_IMAGE: ubuntu-24.04\n      WORK: ${{ runner.temp }}/verify\n"),
                      encoding="utf-8", newline="\n")
    assert "WORK: ${{ runner.temp }}/verify" in broken.read_text(encoding="utf-8")
    result = actionlint(broken)
    assert result.returncode == 1
    assert 'context "runner" is not allowed here' in result.stdout


@pytest.mark.req("FR-080")
def test_work_folder_is_set_in_the_first_step_not_in_the_env_of_the_job():
    assert "WORK" not in JOBS["verify-trusted"]["env"]
    assert "runner." not in json.dumps(JOBS["verify-trusted"]["env"])
    first = steps("verify-trusted")[0]["run"]
    assert 'echo "WORK=$RUNNER_TEMP/verify" >> "$GITHUB_ENV"' in first
    later = "".join(step.get("run", "") for step in steps("verify-trusted")[1:])
    assert '"$WORK' in later and "$RUNNER_TEMP" not in later


@pytest.mark.support
def test_actionlint_is_pinned_to_the_same_version_and_checksum_everywhere():
    dockerfile = (ROOT / ".devcontainer" / "Dockerfile").read_text(encoding="utf-8")
    ci = (ROOT / ".github" / "workflows" / "tests.yml").read_text(encoding="utf-8")
    check = (ROOT / "tools" / "check_devcontainer.sh").read_text(encoding="utf-8")
    version = re.search(r"ARG ACTIONLINT_VERSION=(\S+)", dockerfile).group(1)
    checksum = re.search(r"ARG ACTIONLINT_SHA256_AMD64=([0-9a-f]{64})", dockerfile).group(1)
    assert f"ACTIONLINT_VERSION: {version}" in ci and f"ACTIONLINT_SHA256: {checksum}" in ci
    assert f'ACTIONLINT_EXPECTED="{version}"' in check
    assert "sha256sum -c -" in ci.split("actionlint.tar.gz")[2]
    assert "src/factory/project_files/.github/workflows/*.yml" in ci


# ------------------------------------------------------------ owner branch (ADR-0009)

@pytest.mark.req("FR-033", "SR-007")
def test_owner_branch_is_judged_by_the_gate_script_of_the_default_branch_and_runs_no_code_of_the_pull_request():
    """ADR-0009, decision point 4: code and data of the trusted copy only; no acceptance test."""
    job = steps("verify-trusted")
    by_name = {step["name"]: step for step in job}
    first = by_name["Check the name of the head branch"]
    assert first["id"] == "kind" and "owner/[A-Za-z0-9][A-Za-z0-9._-]{0,99}" in first["run"]
    assert first["run"].count("exit 1") == 1 and "neither a task branch of the factory nor an owner branch" in first["run"]
    judge = by_name["Judge the owner change"]
    assert judge["run"] == ("python trusted/.factory/gate/approval_gate.py --owner-verify result.json "
                            "--trusted trusted --candidate candidate --records records")
    assert judge["if"] == "always() && steps.kind.outputs.kind == 'owner' && steps.pyyaml.outcome == 'success'"
    assert judge["env"] == {"SCAN_OUTCOME": "${{ steps.scan.outcome }}"}
    install = by_name["Install PyYAML in the pinned version"]
    assert install["if"] == "steps.kind.outputs.kind == 'owner'" and "--require-hashes" in install["run"]
    gate = (SHIPPED / ".github" / "workflows" / "approval-gate.yml").read_text(encoding="utf-8")
    assert install["env"]["PYYAML"] in gate                              # the same pinned package as the gate
    # the steps that run code of the pull request are those of a task branch only
    runs_code = [step["name"] for step in job if "./candidate" in step.get("run", "") or "cd candidate" in step.get("run", "")]
    assert runs_code == ["Copy the approved tests over the candidate and run them"]
    assert by_name[runs_code[0]]["if"] == "steps.kind.outputs.kind == 'task'"
    # the result is uploaded and judged whichever of the two steps wrote it
    assert by_name["Upload result.json"]["if"] == "always() && (steps.result.outcome == 'success' || steps.owner.outcome == 'success')"
    assert by_name["Fail unless the result is passed"]["env"] == {
        "RESULT": "${{ steps.result.outputs.result || steps.owner.outputs.result }}"}


# --------------------------------------------------------- the exit code of pytest reaches the result (16 Dec 2026)

def script_of_tests_step():
    (step,) = [step for step in steps("verify-trusted") if step.get("id") == "tests"]
    return step["run"]


@pytest.mark.req("FR-080")
@pytest.mark.parametrize("code", [0, 1, 2, 5])
def test_pytest_exit_holds_the_exit_code_of_pytest_itself_not_of_xargs(tmp_path, code):
    """Live, 16 Dec 2026: a run with one failing test gave 123 through xargs, which make_result.py read as not executable."""
    work, stub = tmp_path / "work", tmp_path / "bin"
    work.mkdir(), stub.mkdir(), (tmp_path / "candidate").mkdir()
    (work / "acceptance-tests").write_bytes(b"tests/acceptance/test_a.py\0tests/acceptance/test b.py\0")
    python = stub / "python"                                              # a stand-in: pip and the copy do nothing, pytest exits as told
    python.write_text('#!/bin/bash\ncase "$*" in *"-m pytest"*) printf "%s\n" "$@" > "$STUB_LOG"; exit "$STUB_EXIT";; esac\nexit 0\n', encoding="utf-8")
    python.chmod(0o755)
    env = {**os.environ, "PATH": f"{stub}{os.pathsep}{os.environ['PATH']}", "WORK": str(work), "STUB_EXIT": str(code), "STUB_LOG": str(tmp_path / "args")}
    done = subprocess.run(["bash", "-c", script_of_tests_step()], cwd=tmp_path, env=env, capture_output=True, text=True)
    assert done.returncode == 0, done.stderr                              # `set +e`: the step itself does not fail on the tests
    assert (work / "pytest-exit").read_text(encoding="utf-8").strip() == str(code)
    arguments = (tmp_path / "args").read_text(encoding="utf-8").splitlines()
    assert arguments[-2:] == ["tests/acceptance/test_a.py", "tests/acceptance/test b.py"]      # one argument per test, spaces kept
    assert "--junitxml=" + str(work / "junit.xml") in arguments


@pytest.mark.req("FR-080")
def test_no_shipped_workflow_or_tool_pipes_pytest_through_xargs():
    shipped = [path for path in SHIPPED.rglob("*") if path.is_file() and path.suffix in (".yml", ".py", ".sh")]
    assert len(shipped) >= 5
    for path in shipped + sorted((SHIPPED.parents[2] / "tools").glob("*.py")):
        code = [line for line in path.read_text(encoding="utf-8").splitlines() if not line.lstrip().startswith("#")]
        assert not any("xargs" in line for line in code), path
