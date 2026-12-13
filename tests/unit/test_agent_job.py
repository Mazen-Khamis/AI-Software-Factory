"""Tests of the agent job the factory ships: the workflow `factory-agent.yml` and its script.

Specifications: adapter contract, sections 4.1 and 4.2; model provider, sections 2, 4, 5 and 7, with the
parts of MP-03 and MP-10 that the job holds. The workflow is checked statically, and the script is run on
prepared folders. Whether the job does on GitHub what it says is shown by the integration tests of work
package 11, which need real runs.
"""

import ast
import copy
import hashlib
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest
import yaml

from factory.records import load_record
from helpers.fake_platform import FORMS, agent_result, job_script, written_report
from helpers.records_project import IDENTITY, keygen, public

ROOT = Path(__file__).resolve().parents[2]
SHIPPED = ROOT / "src" / "factory" / "project_files"
WORKFLOW_FILE = SHIPPED / ".github" / "workflows" / "factory-agent.yml"
AGENT_FILES = SHIPPED / ".factory" / "agent"
TEXT = WORKFLOW_FILE.read_text(encoding="utf-8")
WORKFLOW = yaml.safe_load(TEXT)
JOB = WORKFLOW["jobs"]["agent"]
STEPS = {step["name"]: step for step in JOB["steps"]}
ORDER = load_record(ROOT / "tests" / "fixtures" / "records" / "valid" / "workorder.yaml")
RUN = ORDER["run"]
INPUTS = {"run_id": RUN, "turns": 30, "agent_minutes": 20, "job_minutes": 30}
script = job_script()


def names():
    return [step["name"] for step in JOB["steps"]]


@pytest.fixture
def job_env(monkeypatch, tmp_path):
    """The environment the workflow gives every step."""
    values = {"RUN_ID": RUN, "TURNS": "30", "AGENT_MINUTES": "20", "JOB_MINUTES": "30", "RUN_ATTEMPT": "1",
              "PLATFORM_RUN": "1000000001", "REPOSITORY": "owner/trusscalc", "CREDENTIAL_ID": "CRED-trusscalc-1",
              "GITHUB_OUTPUT": str(tmp_path / "github-output")}
    for name, value in values.items():
        monkeypatch.setenv(name, value)
    return values


def outputs(tmp_path):
    file = tmp_path / "github-output"
    return dict(line.split("=", 1) for line in file.read_text(encoding="utf-8").splitlines()) if file.is_file() else {}


# ------------------------------------------------------------------ workflow

@pytest.mark.req("IR-008", "IR-007")
def test_workflow_is_started_by_dispatch_only_with_the_inputs_name_and_concurrency_of_section_4_1():
    assert WORKFLOW[True] == {"workflow_dispatch": {"inputs": {
        name: {"description": WORKFLOW[True]["workflow_dispatch"]["inputs"][name]["description"], "required": True, "type": "string"}
        for name in ("run_id", "turns", "agent_minutes", "job_minutes")}}}
    assert WORKFLOW["run-name"] == "agent ${{ inputs.run_id }}"                  # the run is found by its identifier
    assert WORKFLOW["concurrency"] == {"group": "factory-agent-${{ inputs.run_id }}", "cancel-in-progress": False}
    assert WORKFLOW["name"] == "factory-agent" and list(WORKFLOW["jobs"]) == ["agent"]


@pytest.mark.req("SR-007", "SR-021")
def test_permissions_are_read_only_without_an_identity_token():
    assert WORKFLOW["permissions"] == {"contents": "read", "actions": "read"}
    assert "permissions" not in JOB and "write" not in json.dumps(WORKFLOW["permissions"])
    assert "id-token" not in TEXT and "attestations" not in TEXT


@pytest.mark.req("IR-006", "SR-008")
def test_time_limits_of_the_job_and_of_the_agent_step_come_from_the_inputs():
    assert JOB["timeout-minutes"] == "${{ fromJSON(inputs.job_minutes) }}"
    assert STEPS["Run the agent"]["timeout-minutes"] == "${{ fromJSON(inputs.agent_minutes) }}"
    assert script.JOB_MINUTES_CEILING == 120
    assert [name for name, step in STEPS.items() if "timeout-minutes" in step] == ["Run the agent"]


@pytest.mark.req("IR-008")
def test_first_step_refuses_every_attempt_but_the_first_before_anything_else():
    first = JOB["steps"][0]
    assert first["name"] == "Refuse every attempt but the first" and "uses" not in first and "if" not in first
    assert 'if [ "$RUN_ATTEMPT" != "1" ]; then' in first["run"] and "exit 1" in first["run"]
    assert JOB["env"]["RUN_ATTEMPT"] == "${{ github.run_attempt }}"
    assert 'if [ "$DISPATCHED_REF" != "refs/heads/$DEFAULT_BRANCH" ]; then' in first["run"]     # from the default branch only
    assert "secrets." not in json.dumps(first) and "github.token" not in json.dumps(first)


@pytest.mark.req("IR-008", "SR-008")
def test_steps_are_in_the_order_of_section_4_2():
    order = ["Refuse every attempt but the first", "Look for an earlier claim", "Claim the run", "Check out the records branch",
             "Read the work order", "Check out the commit the work order starts from", "Take the Git folder out of the reach of the agent",
             "Install the agent in the pinned version", "Run the agent", "Make the package", "Write the report",
             "Upload the change package", "Upload the report"]
    positions = [names().index(name) for name in order]
    assert positions == sorted(positions)
    # the claim succeeds only if no earlier run claimed, and everything after it needs the claim
    assert STEPS["Claim the run"]["if"] == "steps.look.outputs.duplicate == 'false'"
    assert STEPS["Write the report of a duplicate"]["if"] == "steps.look.outputs.duplicate == 'true'"
    for name in ("Check out the records branch", "Read the work order"):
        assert STEPS[name]["if"] == "steps.claim.outcome == 'success'"
    for name in names()[names().index("Check out the commit the work order starts from"):names().index("Run the agent")]:
        assert STEPS[name]["if"] == "steps.order.outcome == 'success'", name
    # the report is written also after a failure or a step timeout of the agent; a duplicate writes its own
    assert STEPS["Write the report"]["if"] == "always() && steps.claim.outcome == 'success'"
    assert STEPS["Make the package"]["if"] == "always() && steps.agent.outcome == 'success'"
    assert STEPS["Upload the change package"]["if"] == "always() && steps.package.outputs.made == 'true'"


@pytest.mark.req("SR-021")
def test_every_action_is_pinned_and_no_checkout_leaves_a_credential():
    lines = [line for line in TEXT.splitlines() if "uses:" in line]
    assert len(lines) == 7
    for line in lines:
        assert re.search(r"uses: actions/[a-z-]+@[0-9a-f]{40} # v\d+\.\d+\.\d+$", line), line
    checkouts = [step["with"] for step in JOB["steps"] if step.get("uses", "").startswith("actions/checkout@")]
    assert [c["ref"] for c in checkouts] == ["${{ github.sha }}", "factory-records", "${{ steps.order.outputs.checkout }}"]
    assert all(c["persist-credentials"] is False for c in checkouts)
    assert [c["path"] for c in checkouts] == ["trusted", "records", "project"]
    verify = (SHIPPED / ".github" / "workflows" / "verify-trusted.yml").read_text(encoding="utf-8")
    for action in ("actions/checkout@", "actions/setup-python@", "actions/upload-artifact@"):
        assert set(re.findall(re.escape(action) + r"\S+ # \S+", TEXT)) == set(re.findall(re.escape(action) + r"\S+ # \S+", verify))
    code = "\n".join(line for line in TEXT.splitlines() if not line.lstrip().startswith("#"))
    assert "cache" not in code.lower() and "pull_request" not in code


@pytest.mark.req("SR-001")
def test_gitleaks_is_the_pinned_one_of_the_specification():
    verify = yaml.safe_load((SHIPPED / ".github" / "workflows" / "verify-trusted.yml").read_text(encoding="utf-8"))
    pinned = next(step["env"] for step in verify["jobs"]["verify-trusted"]["steps"] if "GITLEAKS_VERSION" in step.get("env", {}))
    assert STEPS["Install Gitleaks in the pinned version"]["env"] == pinned
    assert "sha256sum -c -" in STEPS["Install Gitleaks in the pinned version"]["run"]
    assert '--gitleaks "$WORK/bin/gitleaks"' in STEPS["Make the package"]["run"]


@pytest.mark.req("SR-021", "SR-020")
def test_the_agent_is_installed_from_a_lock_file_in_a_version_that_has_the_restricted_mode():
    package = json.loads((AGENT_FILES / "package.json").read_text(encoding="utf-8"))
    lock = json.loads((AGENT_FILES / "package-lock.json").read_text(encoding="utf-8"))
    version = package["dependencies"]["@anthropic-ai/claude-code"]
    assert re.fullmatch(r"\d+\.\d+\.\d+", version)                              # exact, no range
    assert tuple(int(part) for part in version.split(".")) >= (2, 1, 259)        # github-and-ci.md, section 10
    packages = lock["packages"]
    assert packages["node_modules/@anthropic-ai/claude-code"]["version"] == version
    for name in ("node_modules/@anthropic-ai/claude-code", "node_modules/@anthropic-ai/claude-code-linux-x64"):
        assert packages[name]["version"] == version and packages[name]["integrity"].startswith("sha512-")
        assert packages[name]["resolved"].startswith("https://registry.npmjs.org/@anthropic-ai/")
    assert set(packages) - {""} == {name for name in packages if name.startswith("node_modules/@anthropic-ai/claude-code")}
    install = STEPS["Install the agent in the pinned version"]["run"]
    assert 'npm ci --prefix "$WORK/tools"' in install and "npm install" not in TEXT
    assert '--version > "$WORK/agent-version"' in install                        # the report records the version
    assert STEPS["Set up Node"]["with"]["node-version"] == "22.23.5"


@pytest.mark.req("SR-020", "SR-008")
def test_the_agent_runs_with_the_command_of_section_4_2_and_the_instruction_on_standard_input():
    run = STEPS["Run the agent"]["run"]
    command = " ".join(run[run.index('"$WORK/tools/node_modules/.bin/claude"'):run.index('echo "$?"')].replace("\\\n", " ").split())
    assert command == ('"$WORK/tools/node_modules/.bin/claude" -p --restricted --permission-prompts none '
                       '--output-format json --model "$MODEL" --max-turns "$TURNS" '
                       '--tools "Read,Edit,Write,Glob,Grep" --allowedTools "Read,Edit,Write,Glob,Grep" '
                       '--strict-mcp-config < "$WORK/instruction.txt" > "$WORK/result.json" 2> "$WORK/agent-stderr.txt"')
    assert "--mcp-config" not in TEXT and "bypassPermissions" not in TEXT and "dangerously" not in TEXT
    assert "Bash" not in command                                                 # no shell tool
    # the instruction never passes through the shell or an expression: it is a file on standard input
    assert "instruction" not in json.dumps(STEPS["Run the agent"].get("env", {})) and "inputs." not in run
    assert STEPS["Run the agent"]["working-directory"] == "project"
    assert STEPS["Take the Git folder out of the reach of the agent"]["run"] == 'mv project/.git "$WORK/project.git"'


@pytest.mark.req("SR-001", "SR-008")
def test_the_result_of_the_agent_is_never_printed():
    """Model provider, section 5: the job prints only the summary fields, never the full result."""
    for step in JOB["steps"]:
        run = step.get("run", "")
        assert "set -x" not in run and "xtrace" not in run
        assert not re.search(r"(cat|tee|echo|printf)[^\n]*(result\.json|agent-stderr|instruction\.txt)", run), step["name"]
    uploaded = [step["with"]["path"] for step in JOB["steps"] if step.get("uses", "").startswith("actions/upload-artifact@")]
    assert "result.json" not in json.dumps(uploaded) and "stderr" not in json.dumps(uploaded)
    assert [step["with"]["name"] for step in JOB["steps"] if step.get("uses", "").startswith("actions/upload-artifact@")] == [
        "change-package", "agent-report"]
    source = (AGENT_FILES / "agent_job.py").read_text(encoding="utf-8")
    printed = re.findall(r"print\((.*)", source)
    assert not any("token" in line and "GH_TOKEN" in line for line in printed)


@pytest.mark.req("SR-008")
def test_mp03_the_workflow_checks_the_model_name_again_before_it_builds_the_command():
    """MP-03, the part of the workflow. The same pattern stands in the schema, in the script and in the step."""
    run = STEPS["Run the agent"]["run"]
    pattern = re.search(r"printf '%s' \"\$MODEL\" \| grep -Eqx '([^']+)'", run).group(1)
    schema = json.loads((ROOT / "schemas" / "factory-workorder-1.schema.json").read_text(encoding="utf-8"))
    in_schema = schema["allOf"][0]["then"]["properties"]["model_requested"]["pattern"]
    assert f"^{pattern}$" == in_schema == "^claude-[a-z0-9.-]{1,60}$" and script.MODEL.pattern == pattern
    assert run.index("grep -Eqx") < run.index("-p --restricted")                 # checked before the command line
    assert STEPS["Run the agent"]["env"]["MODEL"] == "${{ steps.order.outputs.model }}"     # through the environment, never interpolated
    assert "${{" not in run
    for good in ("claude-sonnet-5-5", "claude-opus-5.5", "claude-" + "a" * 60):
        assert re.fullmatch(pattern, good)
    for bad in ("", "sonnet", "claude-", "Claude-sonnet", "claude-sonnet 5", "claude-sonnet;id", "claude-$(id)",
                "claude-sonnet\n--tools Bash", "claude-" + "a" * 61, "gpt-9", "claude-sonnet --dangerously-skip-permissions"):
        assert not re.fullmatch(pattern, bad), bad


@pytest.mark.req("SR-008", "DR-021")
def test_the_access_identifier_reaches_the_job_as_a_variable_and_is_compared_before_the_secret_is_in_reach():
    assert JOB["env"]["CREDENTIAL_ID"] == "${{ vars.FACTORY_CREDENTIAL_ID }}"
    assert names().index("Read the work order") < names().index("Run the agent")
    assert "CREDENTIAL_ID" in (AGENT_FILES / "agent_job.py").read_text(encoding="utf-8")
    assert [name for name, step in STEPS.items() if "secrets." in str(step)] == ["Run the agent"]


@pytest.mark.support
def test_shipped_files_of_the_agent_job_are_lf_only_and_belong_to_the_package():
    from factory.project_setup import shipped_files
    files = shipped_files()
    for path in (".github/workflows/factory-agent.yml", ".factory/agent/agent_job.py", ".factory/agent/package.json",
                 ".factory/agent/package-lock.json"):
        assert path in files and b"\r" not in files[path] and not files[path].startswith(b"\xef\xbb\xbf"), path
    assert "project_files/.factory/agent/*.json" in (ROOT / "pyproject.toml").read_text(encoding="utf-8")


@pytest.mark.support
def test_script_uses_the_standard_library_and_pyyaml_only():
    import sys
    imported = set()
    for node in ast.walk(ast.parse((AGENT_FILES / "agent_job.py").read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            imported |= {alias.name.split(".")[0] for alias in node.names}
        elif isinstance(node, ast.ImportFrom):
            imported.add((node.module or "").split(".")[0])
    assert imported - {"yaml", "__future__"} <= set(sys.stdlib_module_names)


# ---------------------------------------------------------------- the inputs

@pytest.mark.req("SR-008")
def test_inputs_are_accepted_only_in_their_form_and_below_the_ceiling(job_env, monkeypatch):
    assert script.checked_inputs() == INPUTS
    for name, value in (("RUN_ID", "RUN-1"), ("RUN_ID", f"{RUN} --ref x"), ("TURNS", "0"), ("TURNS", "3 0"), ("TURNS", "030"),
                        ("AGENT_MINUTES", "-5"), ("AGENT_MINUTES", "1e3"), ("JOB_MINUTES", "121"), ("JOB_MINUTES", "19"),
                        ("JOB_MINUTES", "")):
        monkeypatch.setenv(name, value)
        with pytest.raises(script.Refused):
            script.checked_inputs()
        monkeypatch.setenv(name, job_env[name])
    monkeypatch.setenv("JOB_MINUTES", "120")
    monkeypatch.setenv("AGENT_MINUTES", "110")
    assert script.checked_inputs()["job_minutes"] == 120


# ------------------------------------------------------------------ the claim

def run_answer(number, title, **changes):
    run = copy.deepcopy(FORMS["GET repos/{owner}/{repo}/actions/workflows/{workflow}/runs"]["workflow_runs"][0])
    run.update(id=number, display_title=title, event="workflow_dispatch", **changes)
    return run


def jobs_answer(claim):
    job = copy.deepcopy(FORMS["GET repos/{owner}/{repo}/actions/runs/{run}/attempts/1/jobs"]["jobs"][0])
    job["steps"].append({**job["steps"][0], "name": "Claim the run", "number": 4, "conclusion": claim})
    return {"total_count": 1, "jobs": [job]}


@pytest.mark.req("IR-008")
def test_claim_finds_an_earlier_run_that_claimed_and_looks_at_first_attempts_only():
    asked = []
    listed = [run_answer(11, f"agent {RUN}"), run_answer(12, f"agent {RUN}"), run_answer(13, f"agent {RUN}"),
              run_answer(14, "agent RUN-20261124T201503Z-ffffff")]
    claims = {11: "skipped", 12: "success", 14: "success"}

    def get(path):
        asked.append(path)
        if path.startswith("actions/workflows/factory-agent.yml/runs?"):
            return {"total_count": len(listed), "workflow_runs": listed}
        return jobs_answer(claims[int(path.split("/")[2])])

    assert script.earlier_claim(RUN, "13", get) == 12
    assert asked == ["actions/workflows/factory-agent.yml/runs?event=workflow_dispatch&per_page=100&page=1",
                     "actions/runs/11/attempts/1/jobs?per_page=100", "actions/runs/12/attempts/1/jobs?per_page=100"]
    claims[12] = "skipped"
    assert script.earlier_claim(RUN, "13", get) is None            # its own run and the run of another identifier never count
    claims[12] = "failure"
    assert script.earlier_claim(RUN, "13", get) is None


@pytest.mark.req("IR-008")
def test_claim_reads_every_page_of_the_list_of_runs():
    pages = {1: [run_answer(number, "agent RUN-20261124T201503Z-ffffff") for number in range(100, 200)],
             2: [run_answer(12, f"agent {RUN}")]}

    def get(path):
        if "runs?" in path:
            return {"workflow_runs": pages[int(path.rsplit("=", 1)[1])]}
        return jobs_answer("success")

    assert script.earlier_claim(RUN, "13", get) == 12


@pytest.mark.req("IR-008")
def test_look_says_duplicate_or_not_and_fails_closed(job_env, monkeypatch, tmp_path, capsys):
    monkeypatch.setenv("GH_TOKEN", "not-a-real-token-of-the-job")
    monkeypatch.setattr(script, "api", lambda path, token, base: {"workflow_runs": []})
    assert script.main(["look"]) == 0 and outputs(tmp_path) == {"duplicate": "false"}
    monkeypatch.setattr(script, "api", lambda path, token, base: {"workflow_runs": [run_answer(12, f"agent {RUN}")]}
                        if "runs?" in path else jobs_answer("success"))
    (tmp_path / "github-output").unlink()
    assert script.main(["look"]) == 0 and outputs(tmp_path) == {"duplicate": "true"}
    # an answer of another form, or no answer: no claim, and so no agent
    (tmp_path / "github-output").unlink()
    monkeypatch.setattr(script, "api", lambda path, token, base: {"message": "Not Found"})
    assert script.main(["look"]) == 1 and outputs(tmp_path) == {}
    assert "not-a-real-token-of-the-job" not in capsys.readouterr().out
    monkeypatch.delenv("GH_TOKEN")
    assert script.main(["look"]) == 1


@pytest.mark.support
def test_report_of_a_duplicate_names_the_run_and_nothing_else(job_env, tmp_path):
    assert script.main(["duplicate", "--out", str(tmp_path / "report")]) == 0
    assert json.loads((tmp_path / "report" / "agent-report.json").read_text(encoding="utf-8")) == {
        "schema": "factory/agent-report/1", "run_id": RUN, "platform_run": {"id": 1000000001, "attempt": 1}, "duplicate": True}


# ------------------------------------------------------------ the work order

@pytest.mark.req("FR-007", "SR-008")
def test_a_work_order_that_matches_the_inputs_and_the_access_is_accepted():
    assert script.order_problem(ORDER, INPUTS, "CRED-trusscalc-1") is None


@pytest.mark.req("SR-008", "DR-021")
@pytest.mark.parametrize("seen", ["CRED-trusscalc-2", "CRED-other-1", "", "cred-trusscalc-1", "CRED-trusscalc-1 "])
def test_mp10_job_that_sees_another_access_identifier_than_its_work_order_refuses(seen):
    """MP-10, the part of the job: the refusal comes in the step before the one that holds the secret."""
    problem = script.order_problem(ORDER, INPUTS, seen)
    assert problem and ("access" in problem or "FACTORY_CREDENTIAL_ID" in problem)


@pytest.mark.req("SR-008")
@pytest.mark.parametrize("model", ["sonnet", "claude-", "claude-sonnet-5-5 --tools Bash", "claude-$(id)", "CLAUDE-SONNET", "", None,
                                   "claude-" + "x" * 61])
def test_mp03_job_refuses_a_work_order_whose_model_name_is_outside_the_pattern(model):
    problem = script.order_problem({**ORDER, "model_requested": model}, INPUTS, "CRED-trusscalc-1")
    assert problem and "model name" in problem


@pytest.mark.req("FR-007", "SR-008")
@pytest.mark.parametrize("change,word", [
    ({"limits": {"time_minutes": 20, "turns": 31}}, "limits of the work order"),
    ({"limits": {"time_minutes": 21, "turns": 30}}, "limits of the work order"),
    ({"limits": {"time_minutes": "20", "turns": 30}}, "limits"),
    ({"limits": {"time_minutes": True, "turns": 30}}, "limits"),
    ({"run": "RUN-20261124T201503Z-ffffff"}, "another run"),
    ({"schema": "factory/workorder/2"}, "schema"),
    ({"by": "owner@role-human"}, "written by the factory"),
    ({"base_commit": "main"}, "base commit"),
    ({"instruction": "  "}, "instruction"),
    ({"allowed_paths": []}, "allowed paths"),
    ({"allowed_paths": ["../other"]}, "allowed paths"),
    ({"allowed_paths": ["/etc/"]}, "allowed paths"),
    ({"allowed_paths": ["--all"]}, "allowed paths"),
    ({"allowed_paths": ["src/.git/"]}, "allowed paths"),
    ({"allowed_paths": "src/"}, "allowed paths"),
    ({"adapter": "test"}, "adapter"),
    ({"credential": None}, "access identifier"),
    ({"credential": "the token itself"}, "access identifier"),
])
def test_job_refuses_a_work_order_that_does_not_fit(change, word):
    problem = script.order_problem({**ORDER, **change}, INPUTS, "CRED-trusscalc-1")
    assert problem and word in problem
    assert script.order_problem(["not", "a", "mapping"], INPUTS, "CRED-trusscalc-1")


def records_git(tmp_path, *args, key=None):
    """Git in the records checkout of a test; a commit is signed with `key` if one is given."""
    sign = ["-c", "gpg.format=ssh", "-c", f"user.signingkey={key}", "-c", "commit.gpgsign=true"] if key else ["-c", "commit.gpgsign=false"]
    subprocess.run(["git", "-C", str(tmp_path / "records"), "-c", "core.autocrlf=false", *sign, *args], check=True,
                   capture_output=True, env={**__import__("os").environ, **IDENTITY})


def records_folder(tmp_path, *orders, signed_by="factory"):
    """A checkout of a records branch whose work orders one commit added, signed with the recording key
    unless the test asks for another signer; and the list of signers of the default branch."""
    keys = tmp_path / "keys"
    keys.mkdir(exist_ok=True)
    found = {name: (keys / name if (keys / name).is_file() else keygen(keys, name)) for name in ("factory", "human", "stranger")}
    (tmp_path / "allowed_signers").write_bytes(f"factory@role-factory {public(found['factory'])}\n"
                                                f"owner@role-human {public(found['human'])}\n".encode())
    folder = tmp_path / "records" / "workorders"
    folder.mkdir(parents=True)
    records_git(tmp_path, "init", "--quiet", "--initial-branch=factory-records")
    for number, order in enumerate(orders):
        (folder / f"WO-{number}.yaml").write_bytes(yaml.safe_dump(order, sort_keys=False).encode("utf-8"))
    (folder / "broken.yaml").write_bytes(b"\xff: [")
    records_git(tmp_path, "add", "--all")
    records_git(tmp_path, "commit", "--quiet", "-m", "Add work orders", key=found.get(signed_by))
    return tmp_path / "records"


def order_step(tmp_path, records, work=None):
    return script.main(["order", "--records", str(records), "--signers", str(tmp_path / "allowed_signers"),
                        "--work", str(work or tmp_path / "work")])


@pytest.mark.req("FR-007", "DR-024")
def test_order_step_hands_over_base_commit_model_and_instruction(job_env, tmp_path):
    other = {**ORDER, "run": "RUN-20261124T201503Z-ffffff"}
    work = tmp_path / "work"
    assert order_step(tmp_path, records_folder(tmp_path, other, ORDER), work) == 0
    assert outputs(tmp_path) == {"base_commit": ORDER["base_commit"], "checkout": ORDER["base_commit"], "model": "claude-sonnet-5-5"}
    assert (work / "instruction.txt").read_bytes() == ORDER["instruction"].encode("utf-8")
    assert json.loads((work / "order.json").read_text(encoding="utf-8")) == ORDER
    assert not (work / "start-failed.txt").exists()


@pytest.mark.req("FR-182")
def test_order_step_checks_out_the_head_of_the_task_branch_a_correction_attempt_continues(job_env, tmp_path):
    head = "3" * 40
    attempt = {**ORDER, "attempt": 2, "after": "RUN-20261124T201503Z-ffffff",
               "continues": {"branch": f"factory/{ORDER['task']}/RUN-20261124T201503Z-ffffff", "commit": head}}
    assert order_step(tmp_path, records_folder(tmp_path, attempt), tmp_path / "work") == 0
    assert outputs(tmp_path)["checkout"] == head and outputs(tmp_path)["base_commit"] == ORDER["base_commit"]


@pytest.mark.req("SR-008", "DR-021")
def test_mp10_order_step_fails_and_leaves_nothing_the_agent_step_could_run_with(job_env, monkeypatch, tmp_path, capsys):
    monkeypatch.setenv("CREDENTIAL_ID", "CRED-trusscalc-2")               # the access was replaced after the dispatch
    work = tmp_path / "work"
    assert order_step(tmp_path, records_folder(tmp_path, ORDER), work) == 1
    assert outputs(tmp_path) == {}                                        # no base commit, no model: nothing to check out or run
    assert not (work / "instruction.txt").exists() and not (work / "order.json").exists()
    reason = (work / "start-failed.txt").read_text(encoding="utf-8")
    assert "access identifier of the repository is not the one of the work order" in reason
    assert "::error::" in capsys.readouterr().out
    # the report then says why the run did not start
    monkeypatch.setenv("ORDER_OUTCOME", "failure")
    monkeypatch.setenv("AGENT_OUTCOME", "skipped")
    report = script.build_report(work)
    assert report["start_failed"] == reason and report["agent"] == {"began": False, "exit_code": None, "version": None}
    assert report["result"] is None and report["package"]["made"] is False


@pytest.mark.req("FR-007")
@pytest.mark.parametrize("count", [0, 2])
def test_order_step_refuses_unless_exactly_one_work_order_names_the_run(job_env, tmp_path, count):
    records = records_folder(tmp_path, *([ORDER] * count))
    assert order_step(tmp_path, records) == 1
    assert f"holds {count} work orders" in (tmp_path / "work" / "start-failed.txt").read_text(encoding="utf-8")


@pytest.mark.req("SR-020", "SR-007")
@pytest.mark.parametrize("signed_by,word", [(None, "no good signature"), ("stranger", "no good signature"),
                                            ("human", "not with the recording key")])
def test_order_step_refuses_a_work_order_whose_commit_is_not_signed_with_the_recording_key(job_env, tmp_path, signed_by, word):
    """The work order decides what the agent runs and with which access: the job takes it only from a commit
    of the records branch that the recording key of the default branch signed."""
    records = records_folder(tmp_path, ORDER, signed_by=signed_by)
    assert order_step(tmp_path, records) == 1
    assert word in (tmp_path / "work" / "start-failed.txt").read_text(encoding="utf-8")
    assert outputs(tmp_path) == {} and not (tmp_path / "work" / "instruction.txt").exists()


@pytest.mark.req("SR-020")
def test_order_step_refuses_a_work_order_that_a_later_commit_or_the_checkout_changed(job_env, tmp_path):
    records = records_folder(tmp_path, ORDER)
    file = records / "workorders" / "WO-0.yaml"
    changed = {**ORDER, "instruction": "Do something else."}
    file.write_bytes(yaml.safe_dump(changed, sort_keys=False).encode("utf-8"))         # changed in the checkout only
    assert order_step(tmp_path, records) == 1
    assert "not what its signed commit holds" in (tmp_path / "work" / "start-failed.txt").read_text(encoding="utf-8")
    records_git(tmp_path, "commit", "--quiet", "--all", "-m", "Change a work order")      # and by an unsigned commit
    assert order_step(tmp_path, records) == 1
    assert not (tmp_path / "work" / "instruction.txt").exists()


@pytest.mark.req("SR-020")
def test_order_step_refuses_without_the_list_of_signers_or_without_the_history(job_env, tmp_path):
    records = records_folder(tmp_path, ORDER)
    (tmp_path / "allowed_signers").unlink()
    assert order_step(tmp_path, records) == 1
    assert "list of signers" in (tmp_path / "work" / "start-failed.txt").read_text(encoding="utf-8")
    plain = tmp_path / "plain" / "records" / "workorders"
    plain.mkdir(parents=True)                                              # a folder that is no checkout at all
    (plain / "WO-0.yaml").write_bytes(yaml.safe_dump(ORDER, sort_keys=False).encode("utf-8"))
    (tmp_path / "allowed_signers").write_bytes(b"")
    assert script.main(["order", "--records", str(plain.parent), "--signers", str(tmp_path / "allowed_signers"),
                        "--work", str(tmp_path / "work2")]) == 1
    assert "cannot be found" in (tmp_path / "work2" / "start-failed.txt").read_text(encoding="utf-8")


@pytest.mark.req("SR-020")
def test_workflow_gives_the_order_step_the_history_of_the_records_and_the_trusted_list_of_signers():
    assert STEPS["Check out the records branch"]["with"]["fetch-depth"] == 0
    assert "--signers trusted/.factory/allowed_signers" in STEPS["Read the work order"]["run"]


# ------------------------------------------------------------------ the report

@pytest.mark.req("IR-040", "SR-001")
def test_summary_keeps_numbers_and_names_and_drops_every_text_of_the_model():
    result = agent_result("success")
    result["result"] = "THE ANSWER OF THE MODEL, WHICH MUST NOT LEAVE THE JOB"
    result["usage"]["note"] = "A TEXT INSIDE THE USAGE"
    kept = script.summary_of(result)
    assert "ANSWER" not in json.dumps(kept) and "TEXT" not in json.dumps(kept) and "result" not in kept
    assert kept["subtype"] == "success" and kept["num_turns"] == 3 and kept["total_cost_usd"] == 0.00101039
    counts = ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens", "output_tokens")
    assert [kept["usage"][name] for name in counts] == [6, 3157, 16839, 420]
    assert kept["usage"]["server_tool_use"] == {"web_search_requests": 0, "web_fetch_requests": 0}
    # the names the result holds as text inside its counts are dropped with every other text
    assert "service_tier" not in kept["usage"] and "iterations" not in kept["usage"]
    reported = result["modelUsage"]["claude-haiku-5-5"]
    assert kept["modelUsage"] == {"claude-haiku-5-5": {k: v for k, v in reported.items() if not isinstance(v, str)}}
    assert kept["modelUsage"]["claude-haiku-5-5"]["outputTokens"] == 420
    # how the agent ended and when its access ends, as the result names them (model provider, section 5)
    assert kept["terminal_reason"] == "completed" and kept["credential_expires_at"] == "2027-01-01T00:00:00.000Z"
    assert kept["permission_denials"] == [] and "error_text" not in kept
    assert script.summary_of("text") is None and script.summary_of(None) is None


@pytest.mark.req("IR-040")
def test_summary_keeps_the_short_text_of_an_error_and_the_names_of_denied_tools_only():
    error = agent_result("model_not_available")
    error["result"] = "The model is not available   on this plan. " + "x" * 2000
    kept = script.summary_of(error)
    assert kept["error_text"].startswith("The model is not available on this plan. x") and len(kept["error_text"]) == 500
    assert script.summary_of(agent_result("error_during_execution"))["error_text"] == "TEXT OF THE ERROR REMOVED"
    limit = script.summary_of(agent_result("max_turns"))
    assert limit["error_text"] == "TEXT OF THE ERROR REMOVED" and limit["terminal_reason"] == "max_turns"
    assert "result" not in agent_result("max_turns")              # as recorded: a result at the turn limit has no answer
    denied = script.summary_of(agent_result("denied_tool"))
    assert denied["permission_denials"] == ["Write"] and "REMOVED" not in json.dumps(denied)
    assert denied["subtype"] == "success" and denied["is_error"] is False     # as recorded: the run went on


@pytest.mark.req("IR-040", "IR-005")
def test_report_states_what_the_steps_left_behind():
    report = json.loads(written_report(RUN, 1000000001, result=agent_result("success"),
                                       package={"made": True, "reason": None, "secret_found": False, "sha256": "0" * 64, "files": 1}))
    assert report["schema"] == "factory/agent-report/1" and report["run_id"] == RUN and report["duplicate"] is False
    assert report["platform_run"] == {"id": 1000000001, "attempt": 1}
    assert report["agent"] == {"began": True, "exit_code": 0, "version": "2.1.330 (Claude Code)"}
    assert report["credential"] == "CRED-trusscalc-1" and report["start_failed"] is None
    assert report["result"]["session_id"] == "00000000-0000-4000-8000-000000000001" and report["result_readable"] is True
    assert report["package"]["made"] is True

    killed = json.loads(written_report(RUN, 1000000001, exit_code=None, agent_outcome="failure"))
    assert killed["agent"]["began"] is True and killed["agent"]["exit_code"] is None
    assert killed["result"] is None and killed["result_readable"] is None        # nothing was written: not a broken result
    assert killed["package"] == {"made": False, "reason": "the step that makes the package did not run", "secret_found": False}

    broken = json.loads(written_report(RUN, 1000000001, raw_result=b"<html>502 Bad Gateway</html>", exit_code=1))
    assert broken["result"] is None and broken["result_readable"] is False
    assert json.loads(written_report(RUN, 1000000001, credential="sk-what-looks-like-a-token"))["credential"] is None


@pytest.mark.req("SR-001")
def test_report_command_prints_the_summary_only(job_env, tmp_path, capsys):
    work = tmp_path / "work"
    work.mkdir()
    result = agent_result("success")
    result["result"] = "THE ANSWER OF THE MODEL"
    (work / "result.json").write_text(json.dumps(result), encoding="utf-8")
    (work / "agent-exit").write_text("0\n", encoding="utf-8")
    (work / "agent-began").write_bytes(b"")
    assert script.main(["report", "--work", str(work), "--out", str(tmp_path / "report")]) == 0
    printed = capsys.readouterr().out
    assert "ANSWER" not in printed and "result success" in printed and "turns 3" in printed
    assert "ANSWER" not in (tmp_path / "report" / "agent-report.json").read_text(encoding="utf-8")


# ----------------------------------------------------------------- the package

@pytest.fixture
def project(tmp_path):
    """A checked-out base commit whose Git folder was taken away, as in the job, and the work order for it."""
    folder = tmp_path / "project"
    folder.mkdir()

    def git(*args):
        return subprocess.run(["git", "-C", str(folder), "-c", "user.name=T", "-c", "user.email=t@example.invalid",
                               "-c", "commit.gpgsign=false", "-c", "core.autocrlf=false", *args],
                              check=True, capture_output=True, text=True).stdout.strip()

    git("init", "--quiet", "--initial-branch=main")
    (folder / "src" / "trusscalc").mkdir(parents=True)
    (folder / "src" / "trusscalc" / "forces.py").write_bytes(b"def forces():\n    raise NotImplementedError\n")
    (folder / "tests").mkdir()
    (folder / "tests" / "test_forces.py").write_bytes(b"def test_forces():\n    assert True\n")
    git("add", "--all")
    git("commit", "--quiet", "--message", "base")
    base = git("rev-parse", "HEAD")
    git_dir = tmp_path / "project.git"
    shutil.move(str(folder / ".git"), str(git_dir))
    return folder, git_dir, {**ORDER, "base_commit": base}


def good_state():
    return {"began": True, "exit_code": 0, "result": script.summary_of(agent_result("success")), "result_readable": True}


def scanner(tmp_path, exit_code):
    """Stands in for Gitleaks: a program that reads the patch and ends with the given exit code."""
    import sys
    program = tmp_path / f"scanner-{exit_code}.py"
    program.write_text(f"import sys\nsys.stdin.buffer.read()\nsys.exit({exit_code})\n", encoding="utf-8")
    launcher = tmp_path / (f"scanner-{exit_code}.cmd" if sys.platform == "win32" else f"scanner-{exit_code}.sh")
    if sys.platform == "win32":
        launcher.write_text(f'@"{sys.executable}" "{program}" %*\n', encoding="utf-8")
    else:
        launcher.write_text(f'#!/bin/sh\nexec "{sys.executable}" "{program}" "$@"\n', encoding="utf-8")
        launcher.chmod(0o755)
    return str(launcher)


@pytest.mark.req("SR-020")
def test_package_holds_only_the_allowed_paths_as_a_patch_against_the_base_commit(project, tmp_path):
    folder, git_dir, order = project
    (folder / "src" / "trusscalc" / "forces.py").write_bytes(b"def forces():\n    return [0.0]\n")
    (folder / "src" / "trusscalc" / "new.py").write_bytes(b"X = 1\n")
    (folder / "tests" / "test_forces.py").write_bytes(b"def test_forces():\n    assert False\n")       # outside the allowlist
    (folder / "README.md").write_bytes(b"written by the agent\n")                                  # outside, and new
    out = tmp_path / "package"
    made = script.make_package(folder, git_dir, order, good_state(), scanner(tmp_path, 0), out)
    patch = (out / "change.patch").read_bytes()
    manifest = json.loads((out / "manifest.json").read_text(encoding="utf-8"))
    assert made == {"made": True, "reason": None, "secret_found": False, "sha256": manifest["sha256"], "files": 2}
    assert manifest == {"run_id": RUN, "base_commit": order["base_commit"], "sha256": hashlib.sha256(patch).hexdigest(),
                        "size": len(patch), "files": ["src/trusscalc/forces.py", "src/trusscalc/new.py"]}
    assert b"test_forces" not in patch and b"README" not in patch
    # the patch applies to the base commit, as the core will apply it
    clean = tmp_path / "clean"
    subprocess.run(["git", "clone", "--quiet", "--bare", str(git_dir), str(clean)], check=True, capture_output=True)
    index = {"GIT_INDEX_FILE": str(tmp_path / "index")}
    import os
    env = {**os.environ, **index}
    subprocess.run(["git", "--git-dir", str(clean), "read-tree", order["base_commit"]], check=True, env=env)
    applied = subprocess.run(["git", "--git-dir", str(clean), "apply", "--cached", "--check", str(out / "change.patch")],
                             capture_output=True, env=env)
    assert applied.returncode == 0, applied.stderr


@pytest.mark.req("SR-001")
def test_no_package_when_the_scanner_finds_a_secret_or_cannot_decide(project, tmp_path):
    folder, git_dir, order = project
    (folder / "src" / "trusscalc" / "forces.py").write_bytes(b"KEY = 'something the scanner dislikes'\n")
    found = script.make_package(folder, git_dir, order, good_state(), scanner(tmp_path, 1), tmp_path / "a")
    assert found == {"made": False, "reason": "the secret scanner found a possible secret in the changes", "secret_found": True}
    failed = script.make_package(folder, git_dir, order, good_state(), scanner(tmp_path, 2), tmp_path / "b")
    assert failed["made"] is False and failed["secret_found"] is False and "no package without a scan" in failed["reason"]
    missing = script.make_package(folder, git_dir, order, good_state(), str(tmp_path / "no-such-scanner"), tmp_path / "c")
    assert missing["made"] is False and "no package without a scan" in missing["reason"]
    assert not (tmp_path / "a").exists() and not (tmp_path / "b").exists() and not (tmp_path / "c").exists()


@pytest.mark.req("SR-001")
@pytest.mark.skipif(shutil.which("gitleaks") is None, reason="needs Gitleaks, as the devcontainer has it")
def test_the_real_scanner_holds_back_a_package_with_a_secret_pattern(project, tmp_path):
    folder, git_dir, order = project
    secret = "ghp_" + "A1b2C3d4E5f6G7h8I9j0" + "K1l2M3n4O5p6Q7r8"         # the form of a token; no token of anyone
    (folder / "src" / "trusscalc" / "forces.py").write_bytes(f'TOKEN = "{secret}"\n'.encode())
    made = script.make_package(folder, git_dir, order, good_state(), shutil.which("gitleaks"), tmp_path / "out")
    assert made["made"] is False and made["secret_found"] is True


@pytest.mark.req("IR-005")
def test_no_package_unless_the_agent_ended_with_success_and_changed_something(project, tmp_path):
    folder, git_dir, order = project
    out = tmp_path / "out"
    nothing = script.make_package(folder, git_dir, order, good_state(), scanner(tmp_path, 0), out)
    assert nothing == {"made": False, "reason": "the agent changed nothing inside the allowed paths", "secret_found": False}
    (folder / "src" / "trusscalc" / "forces.py").write_bytes(b"def forces():\n    return [0.0]\n")
    for state in ({**good_state(), "exit_code": 1}, {**good_state(), "exit_code": None},
                  {**good_state(), "result": script.summary_of(agent_result("max_turns"))},
                  {**good_state(), "result": script.summary_of(agent_result("model_not_available"))},
                  {**good_state(), "result": None}):
        assert script.make_package(folder, git_dir, order, state, scanner(tmp_path, 0), out)["reason"] == "the agent did not end with success"
    assert not out.exists()
    big = {**order}
    (folder / "src" / "trusscalc" / "big.txt").write_bytes(b"line\n" * 300000)
    assert "limit" in script.make_package(folder, git_dir, big, good_state(), scanner(tmp_path, 0), out)["reason"]


@pytest.mark.req("SR-020")
def test_a_path_of_the_allowlist_is_read_as_a_path_never_as_a_pattern_and_a_missing_one_is_no_error(project, tmp_path):
    folder, git_dir, order = project
    (folder / "src" / "trusscalc" / "forces.py").write_bytes(b"def forces():\n    return [0.0]\n")
    (folder / "tests" / "test_forces.py").write_bytes(b"changed\n")
    order = {**order, "allowed_paths": ["src/trusscalc/forces.py", "docs/", "*"]}       # `*` is the name of a file, not everything
    out = tmp_path / "out"
    made = script.make_package(folder, git_dir, order, good_state(), scanner(tmp_path, 0), out)
    assert made["made"] is True
    assert json.loads((out / "manifest.json").read_text(encoding="utf-8"))["files"] == ["src/trusscalc/forces.py"]


@pytest.mark.req("IR-005")
def test_package_command_reports_through_the_output_of_the_step(project, job_env, tmp_path):
    folder, git_dir, order = project
    work = tmp_path / "work"
    work.mkdir()
    (work / "order.json").write_text(json.dumps(order), encoding="utf-8")
    (work / "result.json").write_text(json.dumps(agent_result("success")), encoding="utf-8")
    (work / "agent-exit").write_text("0\n", encoding="utf-8")
    (folder / "src" / "trusscalc" / "forces.py").write_bytes(b"def forces():\n    return [0.0]\n")
    arguments = ["package", "--project", str(folder), "--git-dir", str(git_dir), "--work", str(work),
                 "--gitleaks", scanner(tmp_path, 0), "--out", str(work / "package")]
    assert script.main(arguments) == 0 and outputs(tmp_path) == {"made": "true"}
    assert json.loads((work / "package-state.json").read_text(encoding="utf-8"))["made"] is True
    (work / "order.json").unlink()
    assert script.main(arguments) == 1
