"""Tests of the drafting job the factory ships: the workflow `factory-draft.yml` and its script (RC-013, ADR-0016).

Requirements IR-031 and SR-051. The workflow is checked statically; the script is run on prepared
folders: a project with a draft branch whose commits are signed with the recording key, checked out as the
job checks it out. Nothing here calls a model or GitHub. The command `factory intent` around the job is
tested in test_intent.py.
"""

import ast
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

from helpers.fake_draft import job_script, scripted_agent
from helpers.records_project import Project

ROOT = Path(__file__).resolve().parents[2]
SHIPPED = ROOT / "src" / "factory" / "project_files"
WORKFLOW_FILE = SHIPPED / ".github" / "workflows" / "factory-draft.yml"
AGENT_FILE = SHIPPED / ".github" / "workflows" / "factory-agent.yml"
TEXT = WORKFLOW_FILE.read_text(encoding="utf-8")
WORKFLOW = yaml.safe_load(TEXT)
JOB = WORKFLOW["jobs"]["draft"]
STEPS = {step["name"]: step for step in JOB["steps"]}
AGENT_STEPS = {step["name"]: step for step in yaml.safe_load(AGENT_FILE.read_text(encoding="utf-8"))["jobs"]["agent"]["steps"]}
INPUTS = ("task", "draft_commit", "phase", "requirement", "model", "plan", "turns", "agent_minutes", "job_minutes")
TASK, REQUIREMENT, MODEL = "TASK-0003", "REQ-0002", "claude-sonnet-5-5"
PLAN = "PLN-20261213T100000Z-1a2b3c"                                   # the identifier the core reserves for a plan (RC-015)
FOLDER = f".factory/intents/{TASK}"
script = job_script()


def names():
    return [step["name"] for step in JOB["steps"]]


# ------------------------------------------------------------------ workflow

@pytest.mark.req("IR-031")
def test_workflow_is_started_by_dispatch_only_with_the_inputs_of_the_core_and_one_phase_of_a_draft_at_a_time():
    assert list(WORKFLOW[True]) == ["workflow_dispatch"]
    assert list(WORKFLOW[True]["workflow_dispatch"]["inputs"]) == list(INPUTS)
    assert all(spec["required"] is True and spec["type"] == "string" for spec in WORKFLOW[True]["workflow_dispatch"]["inputs"].values())
    assert WORKFLOW["run-name"] == "draft ${{ inputs.task }} ${{ inputs.draft_commit }}"      # found by the core by this name
    assert WORKFLOW["concurrency"] == {"group": "factory-draft-${{ inputs.task }}", "cancel-in-progress": False}
    assert WORKFLOW["name"] == "factory-draft" and list(WORKFLOW["jobs"]) == ["draft"]


@pytest.mark.req("IR-031", "SR-007")
def test_permissions_are_read_only_and_the_job_reads_the_default_branch_and_the_draft_at_one_commit_each():
    assert WORKFLOW["permissions"] == {"contents": "read", "actions": "read"}
    assert "permissions" not in JOB and "id-token" not in TEXT and "github.token" not in TEXT
    checkouts = [step["with"] for step in JOB["steps"] if step.get("uses", "").startswith("actions/checkout@")]
    assert [c["ref"] for c in checkouts] == ["${{ github.sha }}", "${{ inputs.draft_commit }}"]
    assert [c["path"] for c in checkouts] == ["trusted", "project"]
    assert all(c["persist-credentials"] is False for c in checkouts)
    assert checkouts[1]["fetch-depth"] == 20 and "fetch-depth" not in checkouts[0]     # enough history to see the base, no branch
    assert "factory-records" not in TEXT and "records" not in [c["path"] for c in checkouts]
    assert JOB["env"]["BASE_COMMIT"] == "${{ github.sha }}" and JOB["env"]["DRAFT_COMMIT"] == "${{ inputs.draft_commit }}"
    code = "\n".join(line for line in TEXT.splitlines() if not line.lstrip().startswith("#"))
    assert "pull_request" not in code and "git push" not in code and "cache" not in code.lower()


@pytest.mark.req("SR-021")
def test_every_action_is_pinned_to_the_same_commit_as_in_the_agent_job():
    lines = [line for line in TEXT.splitlines() if "uses:" in line]
    assert len(lines) == 6
    for line in lines:
        assert re.search(r"uses: actions/[a-z-]+@[0-9a-f]{40} # v\d+\.\d+\.\d+$", line), line
    agent = AGENT_FILE.read_text(encoding="utf-8")
    for action in ("actions/checkout@", "actions/setup-python@", "actions/setup-node@", "actions/upload-artifact@"):
        assert set(re.findall(re.escape(action) + r"\S+ # \S+", TEXT)) == set(re.findall(re.escape(action) + r"\S+ # \S+", agent))
    for name in ("Install Gitleaks in the pinned version", "Install PyYAML in the pinned version", "Set up Node"):
        assert STEPS[name].get("env") == AGENT_STEPS[name].get("env") and STEPS[name].get("with") == AGENT_STEPS[name].get("with")


@pytest.mark.req("IR-031", "SR-051")
def test_steps_check_the_draft_before_the_agent_and_the_agent_has_file_tools_and_no_git_folder():
    order = ["Refuse every attempt but the first", "Check out the default branch at the commit of this run",
             "Check out the draft branch at the commit the core named", "Check the draft checkout and write the instruction",
             "Take the Git folder out of the reach of the agent", "Install the agent in the pinned version", "Run the agent",
             "Make the package", "Write the report", "Upload the draft package", "Upload the report"]
    positions = [names().index(name) for name in order]
    assert positions == sorted(positions)
    first = JOB["steps"][0]
    assert 'if [ "$RUN_ATTEMPT" != "1" ]; then' in first["run"] and 'if [ "$DISPATCHED_REF" != "refs/heads/$DEFAULT_BRANCH" ]; then' in first["run"]
    check = STEPS["Check the draft checkout and write the instruction"]
    assert check["run"] == ("python trusted/.factory/agent/draft_job.py check --project project "
                            "--signers trusted/.factory/allowed_signers --work \"$WORK\"")
    for name in names()[names().index("Take the Git folder out of the reach of the agent"):names().index("Run the agent")]:
        assert STEPS[name]["if"] == "steps.check.outcome == 'success'", name
    agent = STEPS["Run the agent"]
    assert agent["if"] == "steps.install.outcome == 'success'" and agent["working-directory"] == "project"
    assert agent["timeout-minutes"] == "${{ fromJSON(inputs.agent_minutes) }}" and JOB["timeout-minutes"] == "${{ fromJSON(inputs.job_minutes) }}"
    assert '--tools "Read,Edit,Write,Glob,Grep"' in agent["run"] and "--restricted" in agent["run"] and '< "$WORK/instruction.txt"' in agent["run"]
    assert [name for name, step in STEPS.items() if "secrets." in str(step)] == ["Run the agent"]
    assert agent["env"]["CLAUDE_CODE_OAUTH_TOKEN"] == "${{ secrets.CLAUDE_CODE_OAUTH_TOKEN }}"
    assert STEPS["Make the package"]["if"] == "always() && steps.agent.outcome == 'success'"
    assert STEPS["Write the report"]["if"] == "always()" and STEPS["Upload the draft package"]["if"] == "always() && steps.package.outputs.made == 'true'"
    assert STEPS["Upload the draft package"]["with"]["name"] == "draft-package" and STEPS["Upload the report"]["with"]["name"] == "draft-report"


@pytest.mark.support
def test_shipped_files_of_the_drafting_job_are_lf_only_and_the_script_uses_the_standard_library_pyyaml_and_the_shipped_scripts_only():
    from factory.project_setup import shipped_files
    files = shipped_files()
    for path in (".github/workflows/factory-draft.yml", ".factory/agent/draft_job.py"):
        assert path in files and b"\r" not in files[path] and not files[path].startswith(b"\xef\xbb\xbf"), path
    imported = set()
    for node in ast.walk(ast.parse((SHIPPED / ".factory" / "agent" / "draft_job.py").read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            imported |= {alias.name.split(".")[0] for alias in node.names}
        elif isinstance(node, ast.ImportFrom):
            imported.add((node.module or "").split(".")[0])
    assert imported - {"agent_job", "approval_gate", "yaml", "__future__"} <= set(sys.stdlib_module_names)


# ---------------------------------------------------------------- the inputs

@pytest.fixture
def job_env(monkeypatch, tmp_path):
    values = {"TASK": TASK, "DRAFT_COMMIT": "a" * 40, "PHASE": "questions", "REQUIREMENT": REQUIREMENT, "MODEL": MODEL, "PLAN": PLAN,
              "BASE_COMMIT": "b" * 40, "TURNS": "40", "AGENT_MINUTES": "20", "JOB_MINUTES": "30", "RUN_ATTEMPT": "1",
              "PLATFORM_RUN": "2000000001", "GITHUB_OUTPUT": str(tmp_path / "github-output")}
    for name, value in values.items():
        monkeypatch.setenv(name, value)
    return values


@pytest.mark.req("SR-008")
def test_inputs_are_accepted_only_in_their_form(job_env, monkeypatch):
    assert script.checked_inputs() == {"task": TASK, "requirement": REQUIREMENT, "model": MODEL, "plan": PLAN, "draft_commit": "a" * 40,
                                       "base_commit": "b" * 40, "phase": "questions", "turns": 40, "agent_minutes": 20, "job_minutes": 30}
    for name, value in (("TASK", "TASK-1"), ("TASK", f"{TASK} --ref x"), ("PHASE", "plan"), ("REQUIREMENT", "REQ-2"), ("PLAN", "PLN-1"),
                        ("MODEL", "gpt-5"), ("DRAFT_COMMIT", "a" * 39), ("BASE_COMMIT", ""), ("TURNS", "0"), ("JOB_MINUTES", "121"),
                        ("JOB_MINUTES", "19")):
        monkeypatch.setenv(name, value)
        with pytest.raises(script.Refused):
            script.checked_inputs()
        monkeypatch.setenv(name, job_env[name])


# --------------------------------------------------------------- the checkout

def intent_file(base, requirement):
    """`intent.md` as the core writes it (record-formats.md, 5.1)."""
    lines = [f"# Intent for {TASK}", "", "created: 2026-12-11T20:00:00Z", f"base: {base}", f"requirement: {requirement}",
             f"model: {MODEL}", f"plan: {PLAN}", "", "## Intent", "", "Report the force of every member.", ""]
    return chr(10).join(lines).encode("utf-8")


class Checkouts:
    """A project with a draft branch, checked out as the job checks it out: `trusted` at the base, `project` at the draft."""

    def __init__(self, tmp_path):
        self.project = Project(tmp_path)
        self.project.commit("main", {"requirements/REQ-0001.yaml": b"schema: factory/requirement/1\nid: REQ-0001\nstatement: x\n"
                                                                   b"acceptance_criteria: [y]\n"}, key=self.project.human)
        self.base = self.project.head("main")
        self.folder = tmp_path / "checkouts"
        self.signers = tmp_path / "signers"
        self.signers.write_bytes(self.project.signers)
        self.commits = []

    def intent(self, base=None, requirement=REQUIREMENT, key="factory"):
        return self.add({f"{FOLDER}/intent.md": intent_file(base or self.base, requirement)}, key=key, parents=[base or self.base])

    def add(self, files, key="factory", parents=None):
        signing = getattr(self.project, key) if key else None
        commit = self.project.commit(f"draft/{TASK}", files, key=signing, parents=parents or [self.commits[-1]], move=False)
        self.commits.append(commit)
        return commit

    def checked_out(self, head=None):
        head = head or self.commits[-1]
        shutil.rmtree(self.folder, ignore_errors=True)
        for name, commit in (("trusted", self.base), ("project", head)):
            subprocess.run(["git", "clone", "--quiet", "--no-checkout", str(self.project.repo), str(self.folder / name)], check=True)
            subprocess.run(["git", "-C", str(self.folder / name), "checkout", "--quiet", "--detach", commit], check=True, capture_output=True)
        return self.folder / "project"

    def inputs(self, phase="questions", head=None):
        return {"task": TASK, "requirement": REQUIREMENT, "model": MODEL, "plan": PLAN, "draft_commit": head or self.commits[-1],
                "base_commit": self.base, "phase": phase, "turns": 40, "agent_minutes": 20, "job_minutes": 30}


@pytest.fixture
def checkouts(tmp_path):
    return Checkouts(tmp_path)


@pytest.mark.req("IR-031", "SR-051")
def test_check_accepts_a_draft_of_signed_commits_that_changes_the_intent_folder_only(checkouts):
    checkouts.intent()
    checkouts.add({f"{FOLDER}/questions.md": b"1. Which members?\n"})
    checkouts.add({f"{FOLDER}/answers.md": b"All.\n"})
    project = checkouts.checked_out()
    files = script.check_draft_checkout(project, checkouts.inputs("draft"), checkouts.signers)
    assert files == [f"{FOLDER}/answers.md", f"{FOLDER}/intent.md", f"{FOLDER}/questions.md"]


@pytest.mark.req("IR-031", "SR-051")
@pytest.mark.parametrize("what", ["unsigned", "human key", "outside the folder", "not descending", "another base", "another requirement"])
def test_check_refuses_a_draft_checkout_that_is_not_the_trusted_commit_plus_the_intent_folder(checkouts, what):
    if what == "unsigned":
        checkouts.intent(key=None)
    elif what == "human key":
        checkouts.intent(key="human")
    elif what == "outside the folder":
        checkouts.intent()
        checkouts.add({"tasks/TASK-0003.yaml": b"schema: factory/task/1\n"})
    elif what == "not descending":
        older = checkouts.project.git("rev-parse", f"{checkouts.base}^")
        checkouts.intent(base=older)
    elif what == "another base":
        checkouts.intent(base=checkouts.base)
        other = checkouts.project.git("rev-parse", f"{checkouts.base}^")
        checkouts.add({f"{FOLDER}/intent.md": intent_file(other, REQUIREMENT)})
    else:
        checkouts.intent(requirement="REQ-0009")
    project = checkouts.checked_out()
    with pytest.raises(script.Refused) as refused:
        script.check_draft_checkout(project, checkouts.inputs(), checkouts.signers)
    expected = {"unsigned": "no good signature of the recording key", "human key": "no good signature of the recording key",
                "outside the folder": "outside .factory/intents/TASK-0003/", "not descending": "does not descend",
                "another base": "does not name the trusted commit", "another requirement": "does not name the trusted commit"}
    assert expected[what] in str(refused.value)


@pytest.mark.req("SR-051")
def test_instruction_holds_the_intent_the_answers_and_the_reasons_and_nothing_of_the_records_or_a_run(checkouts, tmp_path, job_env, monkeypatch):
    checkouts.project.add("workorder.yaml")                      # the records branch holds a work order of another task
    checkouts.project.add("run.yaml")
    checkouts.intent()
    checkouts.add({f"{FOLDER}/questions.md": b"1. Which members?\n   Assumption if not answered: all.\n"})
    checkouts.add({f"{FOLDER}/answers.md": b"Only the loaded ones.\n"})
    checkouts.add({f"{FOLDER}/rejected.md": b"# Rejected drafts\n\n## Rejected 1 (2026-12-11T21:00:00Z, draft abc)\n\nToo wide.\n"})
    project = checkouts.checked_out()
    for name, value in (("DRAFT_COMMIT", checkouts.commits[-1]), ("BASE_COMMIT", checkouts.base), ("PHASE", "draft")):
        monkeypatch.setenv(name, value)
    work = tmp_path / "work"
    assert script.main(["check", "--project", str(project), "--signers", str(checkouts.signers), "--work", str(work)]) == 0
    text = (work / "instruction.txt").read_text(encoding="utf-8")
    assert "Report the force of every member." in text and "Only the loaded ones." in text and "Too wide." in text
    assert "Which members?" in text and f"requirements/{REQUIREMENT}.yaml" in text and f"tasks/{TASK}.yaml" in text
    assert "schema: factory/task/1" in text and "limits:" in text and f'@pytest.mark.req("{REQUIREMENT}")' in text
    assert f"plans/{PLAN}.yaml" in text and "schema: factory/plan/1" in text and "more than one change" in text    # RC-015: a plan, if needed
    for forbidden in ("WO-", "RUN-", "diff", "trace", "evidence", "factory-records"):
        assert forbidden not in text, forbidden
    assert json.loads((work / "draft.json").read_text(encoding="utf-8"))["phase"] == "draft"
    output = dict(line.split("=", 1) for line in (tmp_path / "github-output").read_text(encoding="utf-8").splitlines())
    assert output == {"model": MODEL}
    # the phase of questions tells the agent the limit of seven and asks for the assumptions
    monkeypatch.setenv("PHASE", "questions")
    assert script.main(["check", "--project", str(project), "--signers", str(checkouts.signers), "--work", str(work)]) == 0
    text = (work / "instruction.txt").read_text(encoding="utf-8")
    assert "at most 7 questions" in text and "Assumption if not answered:" in text and "Only the loaded ones." not in text


@pytest.mark.req("FR-179", "SR-051")
def test_the_instruction_of_a_redraft_starts_from_the_rejected_draft_with_the_reason_as_the_change_request(checkouts, tmp_path, job_env, monkeypatch):
    """Finding of 12 Dec 2026: a reason that said "change nothing else" got a rewritten draft. The rejected draft is the start."""
    checkouts.intent()
    checkouts.add({f"{FOLDER}/questions.md": b"1. Which members?\n   Assumption if not answered: all.\n"})
    checkouts.add({f"{FOLDER}/answers.md": b"All.\n"})
    task_text = f"schema: factory/task/1\nid: {TASK}\n# draft 1 of the task\n"
    draft = {f"tasks/{TASK}.yaml": task_text.encode(), "tests/acceptance/test_report.py": b"def test_report():\n    assert False\n",
             "tests/acceptance/members.json": b"[1, 2]\n"}
    rejected = checkouts.add(draft)
    reason = "Name the members by their number. Change nothing else."
    checkouts.add({**{path: None for path in draft},
                   f"{FOLDER}/rejected.md": f"# Rejected drafts\n\n## Rejected 1 (2026-12-12T08:00:00Z, draft {rejected})\n\n{reason}\n".encode()})
    project = checkouts.checked_out()
    for name, value in (("DRAFT_COMMIT", checkouts.commits[-1]), ("BASE_COMMIT", checkouts.base), ("PHASE", "draft")):
        monkeypatch.setenv(name, value)
    work = tmp_path / "work"
    assert script.main(["check", "--project", str(project), "--signers", str(checkouts.signers), "--work", str(work)]) == 0
    text = (work / "instruction.txt").read_text(encoding="utf-8")
    assert f"Draft 1 was rejected, and the reason of the human is your change request:\n\n{reason}\n" in text
    assert "Start from draft 1" in text and "keep everything the reason does not name as it is" in text and "'## Draft 2'" in text
    assert f"- {FOLDER}/notes.md: what you changed" in text
    assert f"--- tasks/{TASK}.yaml, as in draft 1 ---\n{task_text}" in text
    assert "--- tests/acceptance/members.json, as in draft 1 ---\n[1, 2]\n" in text
    assert "intent.md, as in draft" not in text                        # the intent folder is given as itself, not as the draft
    assert f"{FOLDER}/notes.md" in script.allowed_paths(checkouts.inputs("draft"))
    assert f"{FOLDER}/notes.md" not in script.allowed_paths(checkouts.inputs("questions"))


# ---------------------------------------------------------------- the package

def scanner(tmp_path, exit_code):
    """Stands in for Gitleaks: a program that reads the patch and ends with the given exit code."""
    program = tmp_path / f"scanner-{exit_code}.py"
    program.write_text(f"import sys\nsys.stdin.buffer.read()\nsys.exit({exit_code})\n", encoding="utf-8")
    launcher = tmp_path / (f"scanner-{exit_code}.cmd" if sys.platform == "win32" else f"scanner-{exit_code}.sh")
    if sys.platform == "win32":
        launcher.write_text(f'@"{sys.executable}" "{program}" %*\n', encoding="utf-8")
    else:
        launcher.write_text(f'#!/bin/sh\nexec "{sys.executable}" "{program}" "$@"\n', encoding="utf-8")
        launcher.chmod(0o755)
    return str(launcher)


def agent_wrote(work, folder, inputs):
    work.mkdir(exist_ok=True)
    (work / "draft.json").write_text(json.dumps(inputs), encoding="utf-8")
    (work / "agent-began").write_bytes(b"")
    (work / "agent-exit").write_text("0\n", encoding="utf-8")
    (work / "result.json").write_text(json.dumps({"type": "result", "subtype": "success", "is_error": False, "num_turns": 4}), encoding="utf-8")
    git_dir = work / "project.git"
    shutil.move(str(folder / ".git"), str(git_dir))
    return git_dir


@pytest.mark.req("IR-031", "SR-051")
@pytest.mark.parametrize("phase", ["questions", "draft"])
def test_package_is_cut_to_the_paths_of_the_phase(checkouts, tmp_path, phase):
    checkouts.intent()
    folder = checkouts.checked_out()
    inputs = checkouts.inputs(phase)
    scripted_agent(folder, {**inputs, "phase": "draft"})            # the requirement, the task and one test, in their forms
    (folder / FOLDER / "questions.md").write_bytes(b"1. Which members?\n")
    (folder / FOLDER / "intent.md").write_bytes(b"# changed by the agent\n")
    (folder / "README.md").write_bytes(b"by the agent\n")
    work = tmp_path / "work"
    git_dir = agent_wrote(work, folder, inputs)
    out = work / "package"
    assert script.main(["package", "--project", str(folder), "--git-dir", str(git_dir), "--work", str(work),
                        "--gitleaks", scanner(tmp_path, 0), "--out", str(out)]) == 0
    manifest = json.loads((out / "manifest.json").read_text(encoding="utf-8"))
    expected = {"questions": [f"{FOLDER}/questions.md"],
                "draft": [f"requirements/{REQUIREMENT}.yaml", f"tasks/{TASK}.yaml", "tests/acceptance/test_report.py"]}
    assert manifest["files"] == expected[phase] and manifest["base_commit"] == checkouts.commits[-1]
    patch = (out / "change.patch").read_bytes()
    assert b"changed by the agent" not in patch and b"README" not in patch
    # the patch applies to the draft commit, as the core applies it
    applied = subprocess.run(["git", "-C", str(checkouts.project.repo), "apply", "--check", str(out / "change.patch")],
                             capture_output=True)
    assert applied.returncode == 0, applied.stderr


@pytest.mark.req("FR-179")
@pytest.mark.parametrize("what", ["yaml", "form", "json", "missing"])
def test_no_package_for_a_draft_that_does_not_parse_or_fit_its_form_and_the_reason_names_the_file(checkouts, tmp_path, what):
    """Finding of the first live use (12 Dec 2026): an unquoted ': ' in a requirement reached the branch; only the approval found it."""
    checkouts.intent()
    folder = checkouts.checked_out()
    inputs = checkouts.inputs("draft")
    scripted_agent(folder, inputs)
    requirement, task = folder / "requirements" / f"{REQUIREMENT}.yaml", folder / "tasks" / f"{TASK}.yaml"
    if what == "yaml":
        requirement.write_bytes(b"schema: factory/requirement/1\nid: REQ-0002\nstatement: The report.\n"
                                b"acceptance_criteria:\n  - Assumption: the report lists: every member\n")
    elif what == "form":
        task.write_text(task.read_text(encoding="utf-8").replace("limits: {time_minutes: 20, turns: 30, runs: 3}\n", ""), encoding="utf-8")
    elif what == "json":
        (folder / "tests" / "acceptance" / "members.json").write_bytes(b'{"members": [1, 2,]}\n')
    else:
        task.unlink()
    work = tmp_path / "work"
    git_dir = agent_wrote(work, folder, inputs)
    assert script.main(["package", "--project", str(folder), "--git-dir", str(git_dir), "--work", str(work),
                        "--gitleaks", scanner(tmp_path, 0), "--out", str(work / "package")]) == 0
    state = json.loads((work / "package-state.json").read_text(encoding="utf-8"))
    expected = {"yaml": f"requirements/{REQUIREMENT}.yaml is not valid YAML (line 5, column ",
                "form": f"tasks/{TASK}.yaml does not fit the form of a task: ", "json": "tests/acceptance/members.json is not valid JSON (line 1, column ",
                "missing": f"tasks/{TASK}.yaml was not written"}
    assert state["made"] is False and expected[what] in state["reason"], state
    assert ("limits" in state["reason"]) == (what == "form") and "\n" not in state["reason"]
    assert "every member" not in state["reason"] and "members" not in state["reason"].replace("members.json", "")   # no content of the model
    assert not (work / "package").exists()
    assert script.build_report(work)["package"]["reason"] == state["reason"]      # the reason reaches the core


@pytest.mark.req("IR-031")
def test_init_installs_the_workflow_as_a_shipped_file_and_doctor_names_it_when_it_is_missing(tmp_path):
    """`factory init` writes every shipped file (test_init: "Write 14 files"); the check of shipped files names a missing one."""
    from factory.project_init import OWN_FILES
    from factory.project_setup import shipped_files, shipped_problems
    assert ".github/workflows/factory-draft.yml" in shipped_files() and ".github/workflows/factory-draft.yml" not in OWN_FILES
    project = Project(tmp_path)                                  # a project without the shipped files on main
    problems = shipped_problems(project.repo, "main", project.head("main"))
    assert ".github/workflows/factory-draft.yml is not on main" in problems and ".factory/agent/draft_job.py is not on main" in problems


@pytest.mark.req("SR-001")
def test_no_package_when_the_scanner_finds_a_secret_and_the_report_holds_numbers_and_names_only(checkouts, tmp_path, job_env, monkeypatch):
    checkouts.intent()
    folder = checkouts.checked_out()
    (folder / FOLDER / "questions.md").write_bytes(b"1. Is the key 'something'?\n")
    work = tmp_path / "work"
    git_dir = agent_wrote(work, folder, checkouts.inputs())
    assert script.main(["package", "--project", str(folder), "--git-dir", str(git_dir), "--work", str(work),
                        "--gitleaks", scanner(tmp_path, 1), "--out", str(work / "package")]) == 0
    state = json.loads((work / "package-state.json").read_text(encoding="utf-8"))
    assert state["made"] is False and state["secret_found"] is True and not (work / "package").exists()
    monkeypatch.setenv("CHECK_OUTCOME", "success")
    monkeypatch.setenv("AGENT_OUTCOME", "success")
    assert script.main(["report", "--work", str(work), "--out", str(work / "report")]) == 0
    report = json.loads((work / "report" / "draft-report.json").read_text(encoding="utf-8"))
    assert report["schema"] == "factory/draft-report/1" and report["task"] == TASK and report["phase"] == "questions"
    assert report["package"]["secret_found"] is True and report["agent"] == {"began": True, "exit_code": 0}
    assert report["result"]["num_turns"] == 4 and "something" not in json.dumps(report)
