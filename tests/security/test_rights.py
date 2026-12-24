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
                "secrets": set(re.findall(r"secrets\.([A-Za-z0-9_]+)", text)) | ({"?"} if "secrets[" in text else set()),
                "secret steps": [step.get("name") for step in job["steps"] if "secrets." in str(step)],
                "steps": [step.get("name") for step in job["steps"]],
                "checkouts": [c.get("ref", "") for c in checkouts],
                "persisted": [c for c in checkouts if c.get("persist-credentials") is not False],
                "run": "\n".join(step.get("run", "") for step in job["steps"]),
            }
    return jobs


@pytest.mark.req("SR-007")
def test_document_names_every_job_of_every_shipped_workflow_with_exactly_its_permissions():
    stated, real = documented(), shipped()
    assert set(stated) == set(real) and len(real) == 7
    for job, row in stated.items():
        assert row["permissions"] == real[job]["permissions"], job
        named = set() if row["secrets"] == "none" else set(re.findall(r"`([A-Z][A-Z0-9_]+)`", row["secrets"]))
        assert named == real[job]["secrets"], job
    with_a_secret = [job for job in real if real[job]["secrets"]]
    assert with_a_secret == [("factory-agent.yml", "agent"), ("factory-draft.yml", "draft")]      # the two that run an agent
    for job in with_a_secret:
        assert stated[job]["secrets"] == "`CLAUDE_CODE_OAUTH_TOKEN`, in the step `Run the agent` only"
        assert real[job]["secret steps"] == ["Run the agent"] and real[job]["permissions"] == {"contents": "read", "actions": "read"}


@pytest.mark.req("SR-007", "SR-008")
def test_the_agent_job_holds_its_secret_in_one_step_that_comes_after_the_check_of_the_access():
    """Model provider, section 2: the job compares the access identifier before the step that holds the secret."""
    job = shipped()[("factory-agent.yml", "agent")]
    assert job["permissions"] == {"contents": "read", "actions": "read"}
    assert job["secret steps"] == ["Run the agent"]
    order = job["steps"]
    assert order.index("Refuse every attempt but the first") == 0
    assert order.index("Claim the run") < order.index("Read the work order") < order.index("Run the agent")
    text = (WORKFLOWS / "factory-agent.yml").read_text(encoding="utf-8")
    workflow = yaml.safe_load(text)
    steps = {step["name"]: step for step in workflow["jobs"]["agent"]["steps"]}
    # the step with the secret runs only after the work order was read and accepted, and the agent was installed
    assert steps["Run the agent"]["if"] == "steps.install.outcome == 'success'"
    assert steps["Install the agent in the pinned version"]["if"] == "steps.order.outcome == 'success'"
    assert steps["Read the work order"]["if"] == "steps.claim.outcome == 'success'"
    # the token of the job is given to the one step that asks GitHub, and to no other
    assert [name for name, step in steps.items() if "github.token" in str(step)] == ["Look for an earlier claim"]
    assert len(re.findall(r"secrets\.\w", text)) == 1 and "secrets[" not in text
    assert "id-token" not in text and "GITHUB_TOKEN" not in text


@pytest.mark.req("SR-007", "SR-008")
def test_the_register_of_accesses_has_the_columns_of_the_specification_and_holds_no_secret():
    register = DOCUMENT.read_text(encoding="utf-8").split("## 6. Register of accesses")[1]
    rows = [[cell.strip() for cell in line.strip().strip("|").split("|")] for line in register.splitlines() if line.startswith("|")]
    assert rows[0] == ["Identifier", "Project repository", "Provider", "Made on",
                       "Paid usage beyond the subscription confirmed off (date)", "Revoked on", "Reason", "Revocation tried (MP-07)"]
    assert all(len(row) == 8 for row in rows)
    for row in rows[2:]:
        assert row[0] == "" or re.fullmatch(r"CRED-[a-z0-9][a-z0-9-]*-[1-9][0-9]*", row[0]), row
    # no token of the provider and nothing that looks like one: such a token starts with `sk-`
    assert not re.search(r"sk-[A-Za-z0-9_-]{8,}", register) and "oat01" not in register


@pytest.mark.req("SR-007")
def test_the_job_that_runs_code_of_the_agent_can_only_read_and_holds_no_secret():
    stated, real = documented(), shipped()
    running = [job for job, row in stated.items() if row["runs code"] == "yes"]
    assert running == [("verify-trusted.yml", "verify-trusted")]
    job = real[running[0]]
    assert job["permissions"] == {"contents": "read"} and job["secrets"] == set() and job["persisted"] == []
    # every other job runs nothing of the task branch: it checks out no head of a pull request, or nothing at all
    # The one exception (ADR-0009): the gate fetches the commits of an owner branch, as data for its script.
    gate = ("approval-gate.yml", "approval-gate")
    for name, other in real.items():
        if name not in running:
            heads = [ref for ref in other["checkouts"] if "head" in ref]
            assert heads == (["${{ github.event.pull_request.head.sha }}"] if name == gate else []), name
            assert "candidate" not in other["run"].replace("--candidate candidate", ""), name
    workflow = yaml.safe_load((ROOT / "src" / "factory" / "project_files" / ".github" / "workflows" / gate[0]).read_text(encoding="utf-8"))
    fetched = [step for step in workflow["jobs"][gate[1]]["steps"] if "head.sha" in str(step.get("with", {}))]
    assert [step["if"] for step in fetched] == ["startsWith(github.event.pull_request.head.ref, 'owner/')"]
    assert not any(word in real[gate]["run"] for word in ("pip install ./", "pytest", "cd candidate", "candidate/"))
    assert real[("verify-trusted.yml", "attest")]["checkouts"] == []
    assert [name for name, job in real.items() if (job["permissions"] or {}).get("id-token") == "write"] == [
        ("public-view.yml", "deploy"), ("verify-trusted.yml", "attest")]                 # both check out nothing
    assert not any("write" in (job["permissions"] or {}).get("contents", "") for job in real.values())


@pytest.mark.req("SR-007")
def test_checkouts_of_the_document_are_the_checkouts_of_the_workflows():
    stated, real = documented(), shipped()
    assert stated[("verify-trusted.yml", "attest")]["checks out"] == "nothing"
    assert real[("verify-trusted.yml", "verify-trusted")]["checkouts"] == [
        "${{ github.sha }}", "${{ github.event.pull_request.head.sha }}", "factory-records"]   # the last for an owner branch only
    assert "head of the pull request" in stated[("verify-trusted.yml", "verify-trusted")]["checks out"]
    assert real[("approval-gate.yml", "approval-gate")]["checkouts"] == [
        "${{ github.event.repository.default_branch }}", "factory-records", "${{ github.event.pull_request.head.sha }}"]
    assert stated[("approval-gate.yml", "approval-gate")]["checks out"] == (
        "the default branch; the records branch; for an owner branch only, the head of the pull request, read and never run")
    assert real[("factory-agent.yml", "agent")]["checkouts"] == [
        "${{ github.sha }}", "factory-records", "${{ steps.order.outputs.checkout }}"]
    assert stated[("factory-agent.yml", "agent")]["checks out"] == (
        "the default branch at the commit of the run; the records branch; the commit the work order starts from "
        "(its base commit, or the head of the task branch a correction attempt continues)")
    assert all(job["persisted"] == [] for job in real.values())            # no checkout leaves a credential behind


@pytest.mark.req("SR-007", "SR-006")
def test_nothing_in_the_factory_holds_a_path_to_a_human_key_or_asks_a_key_agent():
    """A human key is a path the owner types. The one place that names its usual path sets a variable for him."""
    # factory-env.bat sets the variable HUM; check_devcontainer.sh checks that no key agent is forwarded into the container;
    # key_agent.py asks the agent, for `factory doctor`, only how many keys it holds (added 5 Dec 2026 with that check)
    allowed = {ROOT / "tools" / "owner" / "factory-env.bat", ROOT / "tools" / "check_devcontainer.sh",
               ROOT / "src" / "factory" / "application" / "key_agent.py"}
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
