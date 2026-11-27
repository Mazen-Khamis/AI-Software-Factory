"""Inspection for SR-007: the rights and credentials of every job are the ones the document states.

The document is docs/04-engineering-process/rights-and-credentials.md. Its
table of section 2 is read here and compared with the workflows the factory
ships. A workflow that gains a permission, a secret or a checkout fails this
test until the document says so, and a human has read the difference.
"""

import re
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]
DOCUMENT = ROOT / "docs" / "04-engineering-process" / "rights-and-credentials.md"
WORKFLOWS = ROOT / "src" / "factory" / "project_files" / ".github" / "workflows"


def documented():
    """(workflow, job) -> row of the table of section 2."""
    text = DOCUMENT.read_text(encoding="utf-8")
    table = text.split("## 2. What each job may do")[1].split("## 3.")[0]
    rows = {}
    for line in table.splitlines():
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if len(cells) == 6 and cells[0].startswith("`") and cells[0].endswith(".yml`"):
            permissions = dict(re.findall(r"`([a-z-]+): (read|write)`", cells[2]))
            rows[(cells[0].strip("`"), cells[1].strip("`"))] = {"permissions": permissions, "secrets": cells[3],
                                                                "checks out": cells[4], "runs code": cells[5]}
    return rows


def shipped():
    """(workflow, job) -> what the workflow file really gives the job."""
    jobs = {}
    for file in sorted(WORKFLOWS.glob("*.yml")):
        text = file.read_text(encoding="utf-8")
        workflow = yaml.safe_load(text)
        for name, job in workflow["jobs"].items():
            checkouts = [step["with"] for step in job["steps"] if step.get("uses", "").startswith("actions/checkout@")]
            jobs[(file.name, name)] = {
                "permissions": job.get("permissions", workflow.get("permissions")),
                "secrets": "secrets." in text or "secrets[" in text,
                "checkouts": [c.get("ref", "") for c in checkouts],
                "persisted": [c for c in checkouts if c.get("persist-credentials") is not False],
                "run": "\n".join(step.get("run", "") for step in job["steps"]),
            }
    return jobs


@pytest.mark.req("SR-007")
def test_document_names_every_job_of_every_shipped_workflow_with_exactly_its_permissions():
    stated, real = documented(), shipped()
    assert set(stated) == set(real) and len(real) == 3
    for job, row in stated.items():
        assert row["permissions"] == real[job]["permissions"], job
        assert row["secrets"] == "none" and real[job]["secrets"] is False, job


@pytest.mark.req("SR-007")
def test_the_job_that_runs_code_of_the_agent_can_only_read_and_holds_no_secret():
    stated, real = documented(), shipped()
    running = [job for job, row in stated.items() if row["runs code"] == "yes"]
    assert running == [("verify-trusted.yml", "verify-trusted")]
    job = real[running[0]]
    assert job["permissions"] == {"contents": "read"} and job["secrets"] is False and job["persisted"] == []
    # every other job runs nothing of the task branch: it checks out no head of a pull request, or nothing at all
    for name, other in real.items():
        if name not in running:
            assert not any("head" in ref for ref in other["checkouts"]), name
            assert "candidate" not in other["run"], name
    assert real[("verify-trusted.yml", "attest")]["checkouts"] == []
    assert [name for name, job in real.items() if (job["permissions"] or {}).get("id-token") == "write"] == [
        ("verify-trusted.yml", "attest")]
    assert not any("write" in (job["permissions"] or {}).get("contents", "") for job in real.values())


@pytest.mark.req("SR-007")
def test_checkouts_of_the_document_are_the_checkouts_of_the_workflows():
    stated, real = documented(), shipped()
    assert stated[("verify-trusted.yml", "attest")]["checks out"] == "nothing"
    assert real[("verify-trusted.yml", "verify-trusted")]["checkouts"] == [
        "${{ github.sha }}", "${{ github.event.pull_request.head.sha }}"]
    assert "head of the pull request" in stated[("verify-trusted.yml", "verify-trusted")]["checks out"]
    assert real[("approval-gate.yml", "approval-gate")]["checkouts"] == [
        "${{ github.event.repository.default_branch }}", "factory-records"]
    assert stated[("approval-gate.yml", "approval-gate")]["checks out"] == "the default branch; the records branch"
    assert all(job["persisted"] == [] for job in real.values())            # no checkout leaves a credential behind


@pytest.mark.req("SR-007", "SR-006")
def test_nothing_in_the_factory_holds_a_path_to_a_human_key_or_asks_a_key_agent():
    """A human key is a path the owner types. The one place that names its usual path sets a variable for him."""
    # factory-env.bat sets the variable HUM; check_devcontainer.sh checks that no key agent is forwarded into the container
    allowed = {ROOT / "tools" / "owner" / "factory-env.bat", ROOT / "tools" / "check_devcontainer.sh"}
    found = []
    for folder in ("src", "tools"):
        for file in sorted((ROOT / folder).rglob("*")):
            if not file.is_file() or "__pycache__" in file.parts or file.suffix in (".pyc",) or file in allowed:
                continue
            text = file.read_text(encoding="utf-8", errors="replace")
            for word in ("factory_human", "ssh-add", "SSH_AUTH_SOCK", "SSH_ASKPASS"):
                if word in text:
                    found.append(f"{file.relative_to(ROOT).as_posix()}: {word}")
    assert found == []


@pytest.mark.req("SR-007")
def test_document_keeps_the_human_key_out_of_every_place_but_the_owners_machine():
    text = DOCUMENT.read_text(encoding="utf-8")
    credentials = text.split("## 1. Credentials")[1].split("## 2.")[0]
    human = next(line for line in credentials.splitlines() if line.startswith("| Human key"))
    assert "only on the owner's own machine" in human and "never in a codespace" in human
    recording = next(line for line in credentials.splitlines() if line.startswith("| Recording key"))
    assert "never in a job" in recording
    codespace = text.split("## 4. The recording key in a codespace")[1].split("## 5.")[0]
    assert "The human key is never supplied to a codespace" in codespace
    assert "BEGIN OPENSSH PRIVATE KEY" not in text and not re.search(r"AAAA[0-9A-Za-z+/]{20,}", text)
