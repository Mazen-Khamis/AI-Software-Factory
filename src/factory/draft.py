"""Drafts of a task from an intent of the human (RC-013, ADR-0016).

A draft lives on the branch `draft/TASK-NNNN`, in the folder
`.factory/intents/TASK-NNNN/` and, once the drafting agent has written it,
in the requirement, the task and the acceptance tests the task names. The
core writes every commit of the branch, signed with the recording key; the
agent reaches the branch only through a patch the core applies. Nothing of
the branch is read by the gate, and nothing is in force before
`factory approve task TASK-NNNN --from draft/TASK-NNNN` merges it as an
owner change and signs the states of the task.
"""

from __future__ import annotations

import functools
import json
import os
import re
import subprocess
import tempfile
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

import yaml

from factory import bounded_run
from factory import plan as plan_module
from factory import roles, shell
from factory.application import overview as overview_view
from factory.programs import program
from factory.records import new_record_id
from factory.records_branch import _NO_PROGRAMS, Record
from factory.status import ArtifactError, read_requirement, read_task
from factory.task_branch import listed_head

INTENTS = ".factory/intents"
WORKFLOW = "factory-draft.yml"
RUN_TITLE = "draft {}"
MAX_DRAFTS = 3                                   # rejected drafts after which the branch is left to the human
LIMITS = {"turns": 40, "time_minutes": 20}       # of one phase of the drafting job
ANSWER_WITHIN = 60                               # seconds one call of the remote may take
COMMIT = re.compile(r"[0-9a-f]{40}")
_UNSET = ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_CONFIG", "GIT_CONFIG_COUNT", "GIT_CONFIG_PARAMETERS")


class DraftError(Exception):
    """Why the draft could not be read or written. The text is for the owner."""


def branch_of(task: str) -> str:
    return f"draft/{task}"


def folder_of(task: str) -> str:
    return f"{INTENTS}/{task}"


@dataclass(frozen=True)
class Draft:
    """What the branch of a draft holds at its head."""
    task: str
    head: str
    base: str                 # the commit of the default branch the intent was written at
    requirement: str          # the requirement the draft adds
    model: str
    files: tuple[str, ...]    # the files of the intent folder
    rejections: int           # how many drafts the human rejected
    has_draft: bool           # the task file is on the branch
    plan: str | None = None   # the identifier reserved for a plan, if the intent needs more than one task (RC-015, proposed)
    has_plan: bool = False    # the plan file is on the branch: the draft is a plan of several tasks

    @property
    def branch(self) -> str:
        return branch_of(self.task)

    @property
    def phase_due(self) -> str | None:
        """The phase of the drafting job that is to run next, or None while the human is asked."""
        folder = folder_of(self.task)
        if f"{folder}/questions.md" not in self.files:
            return "questions"
        if f"{folder}/answers.md" in self.files and not self.has_draft:
            return "draft"
        return None

    @property
    def plan_path(self) -> str | None:
        return f"plans/{self.plan}.yaml" if self.plan else None

    def draft_paths(self) -> list[str]:
        """Where the draft itself lies: requirements, tasks, the acceptance tests and, for a plan, the plan file."""
        return ["requirements", "tasks", "tests/acceptance", *([self.plan_path] if self.plan else [])]

    def allowed_paths(self, phase: str) -> list[str]:
        """What the agent may change in this phase: the patch is cut to these paths."""
        if phase == "questions":
            return [f"{folder_of(self.task)}/questions.md"]
        return [*self.draft_paths(), f"{folder_of(self.task)}/notes.md"]

    def job_inputs(self, phase: str) -> dict[str, str]:
        return {"task": self.task, "draft_commit": self.head, "phase": phase, "requirement": self.requirement,
                "model": self.model, "plan": self.plan or "", "turns": str(LIMITS["turns"]),
                "agent_minutes": str(LIMITS["time_minutes"]), "job_minutes": str(LIMITS["time_minutes"] + 10)}


# ----------------------------------------------------------------------- reading

def read_draft(repo: Path | str, task: str) -> Draft | None:
    """The draft of the task from its local branch, or None if there is none."""
    found = _git(repo, "rev-parse", "--verify", "--quiet", f"refs/heads/{branch_of(task)}^{{commit}}")
    return read_draft_at(repo, task, found.stdout.decode().strip()) if found.returncode == 0 else None


def read_draft_at(repo: Path | str, task: str, head: str) -> Draft:
    """The draft of the task as this commit holds it: the head of its branch, or the owner commit that merged it."""
    folder = folder_of(task)
    files = tuple(sorted(_out(repo, "ls-tree", "-r", "--name-only", head, "--", folder).splitlines()))
    header = parse_intent(_show(repo, head, f"{folder}/intent.md"))
    rejected = _show(repo, head, f"{folder}/rejected.md") if f"{folder}/rejected.md" in files else b""
    has_draft = _git(repo, "cat-file", "-e", f"{head}:tasks/{task}.yaml").returncode == 0
    plan = header.get("plan")
    has_plan = plan is not None and _git(repo, "cat-file", "-e", f"{head}:plans/{plan}.yaml").returncode == 0
    return Draft(task, head, header["base"], header["requirement"], header["model"], files,
                 rejected.decode("utf-8", errors="replace").count("\n## Rejected "), has_draft, plan, has_plan)


def file_text(repo: Path | str, draft: Draft, name: str) -> str:
    """A file of the intent folder at the head of the draft, as text."""
    return _show(repo, draft.head, f"{folder_of(draft.task)}/{name}").decode("utf-8", errors="replace")


def parse_intent(text: bytes) -> dict[str, str]:
    """The header of intent.md: `base`, `requirement`, `model`, `created`, and `plan` since RC-015 (older intents lack it).
    Raises DraftError if one of the four is missing."""
    header = dict(re.findall(r"^(created|base|requirement|model|plan): (\S+)$", text.decode("utf-8", errors="replace"), re.M))
    missing = [name for name in ("created", "base", "requirement", "model") if name not in header]
    if missing or not COMMIT.fullmatch(header["base"]):
        raise DraftError(f"intent.md has no valid header line for {', '.join(missing) or 'base'}")
    return header


def intent_file(task: str, text: str, base: str, requirement: str, model: str, now: datetime, plan: str) -> bytes:
    """`intent.md`: a header the core reads back, then the intent of the human as typed."""
    head = (f"# Intent for {task}\n\ncreated: {now.strftime('%Y-%m-%dT%H:%M:%SZ')}\nbase: {base}\n"
            f"requirement: {requirement}\nmodel: {model}\nplan: {plan}\n\n## Intent\n\n")
    return (head + text.strip() + "\n").encode("utf-8")


def next_requirement(repo: Path | str, commit: str) -> str:
    """The first identifier of a requirement the project does not have at the commit."""
    taken = set(overview_view.requirements_of(repo, commit))
    return next(f"REQ-{number:04d}" for number in range(1, 10000) if f"REQ-{number:04d}" not in taken)


# ----------------------------------------------------------------------- writing

def start(repo: Path | str, remote: str, task: str, text: str, base: str, key: Path | str, principal: str,
          now: datetime, model: str) -> Draft:
    """Open the draft branch with the intent. Raises DraftError if the task or the branch exists."""
    branch = branch_of(task)
    if _git(repo, "cat-file", "-e", f"{base}:tasks/{task}.yaml").returncode == 0:
        raise DraftError(f"the task {task} exists on the default branch; a draft is for a task that does not exist yet")
    if _git(repo, "rev-parse", "--verify", "--quiet", f"refs/heads/{branch}").returncode == 0 or _remote_head(repo, remote, branch):
        raise DraftError(f"the branch {branch} exists; continue with it, {shell.in_words(shell.line(f'factory intent {task}'))}, or delete it first")
    requirement = next_requirement(repo, base)
    file = intent_file(task, text, base, requirement, model, now, new_record_id("PLN", plan_module.plans_of(repo, base), now))
    tree = _tree_with(repo, base, {f"{folder_of(task)}/intent.md": file})
    commit = _sign(repo, tree, base, f"Intent for {task}", key, principal)
    _push(repo, remote, branch, commit, "0" * 40)
    return read_draft(repo, task)


def add_files(repo: Path | str, remote: str, draft: Draft, files: dict[str, bytes | None], message: str,
              key: Path | str, principal: str) -> Draft:
    """One signed commit on the draft branch that writes or removes these files; pushed. Returns the new draft."""
    tree = _tree_with(repo, draft.head, files)
    commit = _sign(repo, tree, draft.head, message, key, principal)
    _push(repo, remote, draft.branch, commit, draft.head)
    return read_draft(repo, draft.task)


def reject(repo: Path | str, remote: str, draft: Draft, reason: str, now: datetime, key: Path | str, principal: str) -> Draft:
    """The human rejects the draft: the reason is appended to rejected.md and the files of the draft are taken off."""
    folder = folder_of(draft.task)
    earlier = _show(repo, draft.head, f"{folder}/rejected.md") if f"{folder}/rejected.md" in draft.files else b"# Rejected drafts\n"
    stamp = now.strftime("%Y-%m-%dT%H:%M:%SZ")
    note = earlier + f"\n## Rejected {draft.rejections + 1} ({stamp}, draft {draft.head})\n\n{reason.strip()}\n".encode("utf-8")
    gone: dict[str, bytes | None] = {path: None for path in draft_files(repo, draft)}
    return add_files(repo, remote, draft, {**gone, f"{folder}/rejected.md": note}, f"Reject draft {draft.rejections + 1} of {draft.task}",
                     key, principal)


def draft_files(repo: Path | str, draft: Draft) -> list[str]:
    """The files of the branch outside the intent folder that differ from the base: the draft itself."""
    changed = _out(repo, "diff", "--name-only", "--no-renames", draft.base, draft.head).splitlines()
    return sorted(path for path in changed if not path.startswith(folder_of(draft.task) + "/"))


def rejected_head(repo: Path | str, draft: Draft) -> str | None:
    """The commit of the last rejected draft, as rejected.md names it; None if no draft was rejected."""
    if f"{folder_of(draft.task)}/rejected.md" not in draft.files:
        return None
    found = re.findall(r"^## Rejected \d+ \(\S+, draft ([0-9a-f]{40})\)$", file_text(repo, draft, "rejected.md"), re.M)
    return found[-1] if found else None


def redraft_changes(repo: Path | str, draft: Draft) -> list[str]:
    """How the draft differs from the last rejected one, file by file: what the human holds against the reason."""
    rejected = rejected_head(repo, draft)
    if rejected is None or not draft.has_draft:
        return []
    paths = draft.draft_paths()
    status = {path: code for code, path in (line.split("\t") for line in
              _out(repo, "diff", "--name-status", "--no-renames", rejected, draft.head, "--", *paths).splitlines())}
    verbs, counts = {"A": "adds", "D": "removes", "M": "changes"}, {}
    for line in _out(repo, "diff", "--numstat", "--no-renames", rejected, draft.head, "--", *paths).splitlines():
        added, removed, path = line.split("\t")
        if added != "-":                                                   # a binary file has no line counts
            counts[path] = f" (+{added} -{removed})" if status[path] == "M" else f" (+{added})" if status[path] == "A" else ""
    return [f"{verbs.get(code, code)} {path}{counts.get(path, '')}" for path, code in sorted(status.items())]


def apply_patch(repo: Path | str, remote: str, draft: Draft, phase: str, patch: bytes, key: Path | str, principal: str,
                records: list[Record] = ()) -> Draft:
    """Apply what the drafting job returned, as one signed commit; refused unless it stays inside the allowed paths.

    A plan the job drafted gets its budget from the core, derived from the
    tasks of the plan and the run records of the project (`records`); what the
    agent wrote under `budget` is replaced (RC-015, proposed).
    """
    with tempfile.TemporaryDirectory(prefix="factory-draft-") as tmp:
        index = {"GIT_INDEX_FILE": str(Path(tmp) / "index")}
        _out(repo, "read-tree", draft.head, env=index)
        applied = _git(repo, "apply", "--cached", "--binary", "--whitespace=nowarn", env=index, stdin=patch)
        if applied.returncode != 0:
            raise DraftError(f"the patch of the drafting job does not apply to {draft.head}: {_text(applied.stderr)}")
        tree = _out(repo, "write-tree", env=index)
    changed = _out(repo, "diff-tree", "-r", "--name-only", "--no-renames", draft.head, tree).splitlines()
    outside = [path for path in changed if not any(path == allowed or path.startswith(allowed + "/")
                                                   for allowed in draft.allowed_paths(phase))]
    if outside:
        raise DraftError(f"the drafting job changed a file outside the allowed paths of the phase {phase}: {outside[0]}")
    if not changed:
        raise DraftError(f"the drafting job changed nothing in the phase {phase}")
    if phase == "draft":
        if draft.plan_path in changed:
            tree = _with_team_and_budget(repo, tree, draft, records)
        problems = draft_problems(repo, tree, draft, changed)
        if problems:
            raise DraftError("the draft of the drafting job is not committed: " + "; ".join(problems))
    message = f"Questions for {draft.task} by the drafting agent" if phase == "questions" else f"Draft {draft.rejections + 1} of {draft.task} by the drafting agent"
    commit = _sign(repo, tree, draft.head, message, key, principal)
    _push(repo, remote, draft.branch, commit, draft.head)
    return read_draft(repo, draft.task)


def _with_team_and_budget(repo: Path | str, tree: str, draft: Draft, records: list[Record]) -> str:
    """The tree with the team and the budget of the plan derived by the core, whatever the agent wrote for them (FR-181,
    FR-185); the tree as it is if the plan cannot be read yet."""
    try:
        plan = yaml.safe_load(_show(repo, tree, draft.plan_path).decode("utf-8"))
        tasks = {entry["id"]: read_task(repo, tree, entry["id"]) for entry in plan["tasks"]}
        attempts = int(plan["attempts"]["max"])
        plan["team"] = roles.select(plan, tasks)
    except (ValueError, yaml.YAMLError, ArtifactError, KeyError, TypeError):
        return tree                                    # draft_problems names what is wrong
    plan["budget"] = plan_module.budget_for(list(tasks.values()), attempts, records, plan["team"])
    content = yaml.safe_dump(plan, sort_keys=False, allow_unicode=True).encode("utf-8")
    return _tree_with(repo, tree, {draft.plan_path: content})


def draft_problems(repo: Path | str, tree: str, draft: Draft, changed: list[str]) -> list[str]:
    """Why the files the job wrote cannot become the draft: a YAML or JSON file that does not parse, a requirement or a
    task that is missing, does not fit its form or exists on the default branch already, a plan that does not fit its
    form or names tasks the draft does not write. The job checks the same before it packages; the core commits nothing
    the check fails, whatever the job did."""
    problems, unparsed = [], set()
    present = [path for path in changed if _git(repo, "cat-file", "-e", f"{tree}:{path}").returncode == 0]
    for path in present:
        if not path.endswith((".yaml", ".yml", ".json")):
            continue
        try:
            text = _show(repo, tree, path).decode("utf-8")
            json.loads(text) if path.endswith(".json") else yaml.safe_load(text)
        except (ValueError, yaml.YAMLError) as exc:
            problems.append(f"{path} is not valid {'JSON' if path.endswith('.json') else 'YAML'}: {' '.join(str(exc).split())}")
            unparsed.add(path)
    for path in (f"requirements/{draft.requirement}.yaml", f"tasks/{draft.task}.yaml"):
        if path not in present:
            problems.append(f"{path} was not written")
    for path in present:
        if path in unparsed or not path.startswith(("requirements/", "tasks/")):
            continue
        if _git(repo, "cat-file", "-e", f"{draft.base}:{path}").returncode == 0:
            problems.append(f"{path} exists on the default branch; a draft adds requirements and tasks and changes none")
            continue
        try:
            read_requirement(repo, tree, Path(path).stem) if path.startswith("requirements/") else read_task(repo, tree, Path(path).stem)
        except ArtifactError as exc:
            problems.append(f"{exc.path}: {' '.join(exc.reason.split())}")
    if draft.plan_path in present and draft.plan_path not in unparsed:
        problems += _plan_problems(repo, tree, draft, present)
    return problems


def _plan_problems(repo: Path | str, tree: str, draft: Draft, present: list[str]) -> list[str]:
    """Why the plan the job drafted is no plan of this draft (FR-181)."""
    try:
        plan = plan_module.read_plan(repo, tree, draft.plan)
    except ArtifactError as exc:
        return [f"{exc.path}: {' '.join(exc.reason.split())}"]
    ids = plan_module.task_ids(plan)
    problems = []
    if plan["intent"] != draft.task or ids[0] != draft.task:
        problems.append(f"{draft.plan_path} must name {draft.task} as its intent and first task")
    if len(set(ids)) != len(ids):
        problems.append(f"{draft.plan_path} names a task twice")
    problems += [f"{draft.plan_path} names {task}, which this draft does not write" for task in ids if f"tasks/{task}.yaml" not in present]
    for entry in plan["tasks"]:
        problems += [f"{draft.plan_path}: {entry['id']} comes after {other}, which is not before it in the plan"
                     for other in entry.get("after", []) if other not in ids[:ids.index(entry["id"])]]
    return problems


def delete(repo: Path | str, remote: str, draft: Draft) -> None:
    """The branch of the draft is removed, on the remote and here, after it was merged; only if it is still at the merged head."""
    remove_branch(repo, remote, draft.branch, draft.head)


def remove_branch(repo: Path | str, remote: str, branch: str, head: str) -> None:
    """Remove a branch on the remote and here, only while it is at `head`; what an interrupted removal left goes as well."""
    if _remote_head(repo, remote, branch) is not None:
        pushed = _ask_remote(repo, "push", "--no-verify", "--quiet", f"--force-with-lease=refs/heads/{branch}:{head}", remote,
                             "--delete", f"refs/heads/{branch}")
        if pushed.returncode != 0:
            raise DraftError(f"the branch {branch} could not be deleted on {remote}: {_text(pushed.stderr)}")
    _git(repo, "update-ref", "-d", f"refs/heads/{branch}", head)


# ---------------------------------------------------------------------- approval

def approval_problems(repo: Path | str, draft: Draft, default_head: str) -> list[str]:
    """Why the draft may not be approved as it stands; empty if it may (FR-180)."""
    if draft.base != default_head:
        return [f"the draft was written at {draft.base}, the default branch is at {default_head}; the draft needs a new intent"]
    if not draft.has_draft:
        return [f"the branch {draft.branch} holds no draft of {draft.task} yet"]
    files = draft_files(repo, draft)
    problems = _plan_problems(repo, draft.head, draft, files) if draft.has_plan else []
    tasks = plan_module.task_ids(plan_module.read_plan(repo, draft.head, draft.plan)) if draft.has_plan and not problems else [draft.task]
    allowed, named = {draft.plan_path} if draft.has_plan else set(), {}
    try:
        for task_id in tasks:
            task = read_task(repo, draft.head, task_id)
            requirement = read_requirement(repo, draft.head, task["requirement"])
            allowed |= {f"requirements/{requirement['id']}.yaml", f"tasks/{task_id}.yaml"}
            for path in [*task["acceptance_tests"], *task["test_support"]]:
                named.setdefault(path, task_id)
        if not draft.has_plan and task["requirement"] != draft.requirement:
            problems.append(f"tasks/{draft.task}.yaml names another requirement than {draft.requirement}, which the draft adds")
    except ArtifactError as exc:
        return [f"{exc.path}: {exc.reason}"]
    others = set()
    for other in overview_view.tasks_of(repo, default_head):
        try:
            found = read_task(repo, default_head, other)
            others |= set(found["acceptance_tests"]) | set(found["test_support"])
        except ArtifactError:
            continue
    for path in files:
        if path in allowed:
            if path.startswith(("requirements/", "tasks/")) and _git(repo, "cat-file", "-e", f"{default_head}:{path}").returncode == 0:
                problems.append(f"{path} exists on the default branch; a draft adds requirements and tasks and changes none")
            continue
        if not path.startswith("tests/acceptance/"):
            problems.append(f"{path} is outside what a draft may change")
        elif path in others:
            problems.append(f"{path} belongs to the acceptance tests of another task")
        elif path not in named:
            problems.append(f"{path} is not named by a task of the draft")
    for path, task_id in sorted(named.items()):
        if _git(repo, "cat-file", "-e", f"{draft.head}:{path}").returncode != 0:
            problems.append(f"{path} is named by {task_id} and missing on the branch")
    return problems


def fetch(repo: Path | str, remote: str, commit: str) -> None:
    """The commit of the remote is in this clone afterwards; no branch moves."""
    if _git(repo, "cat-file", "-e", f"{commit}^{{commit}}").returncode == 0:
        return
    fetched = _ask_remote(repo, "fetch", "--quiet", remote, commit)
    if fetched.returncode != 0:
        raise DraftError(f"{commit} could not be fetched from {remote}: {_text(fetched.stderr)}")


def differs(repo: Path | str, old: str, new: str, path: str) -> bool:
    """Whether the file is another one at the second commit."""
    return _out(repo, "diff", "--name-only", "--no-renames", old, new, "--", path) != ""


def bring_default(repo: Path | str, remote: str, commit: str, default: str = "main") -> None:
    """The local default branch moves forward to the merge commit, as `git pull --ff-only` would."""
    fetch(repo, remote, commit)
    if _git(repo, "merge-base", "--is-ancestor", f"refs/heads/{default}", commit).returncode != 0:
        raise DraftError(f"the local branch {default} holds commits that {default} of {remote} does not have; bring them together first")
    checked_out = _out(repo, "symbolic-ref", "-q", "HEAD") == f"refs/heads/{default}"
    moved = (_git(repo, "merge", "--ff-only", "--quiet", commit) if checked_out
             else _git(repo, "update-ref", f"refs/heads/{default}", commit))
    if moved.returncode != 0:
        raise DraftError(f"the local branch {default} could not be moved to {commit}: {_text(moved.stderr)}")


# --------------------------------------------------------------------------- git

@functools.lru_cache(maxsize=1)
def _scratch() -> Path:
    """A folder with an empty configuration file: nothing from outside shapes a Git call."""
    folder = Path(tempfile.mkdtemp(prefix="factory-draft-git-"))
    (folder / "gitconfig").write_bytes(b"")
    return folder


def git_call(repo: Path | str, *args: str, env: dict[str, str] | None = None,
             user_config: bool = False) -> tuple[list[str], dict[str, str]]:
    """The command and the environment of a Git call that runs no hook and no fsmonitor command of the clone."""
    environment = {name: value for name, value in os.environ.items() if name not in _UNSET}
    environment.update(LC_ALL="C", TZ="UTC", GIT_TERMINAL_PROMPT="0", **(env or {}))
    if not user_config:                            # the user's configuration is read for the credentials of a remote only
        environment.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=str(_scratch() / "gitconfig"))
    return [program("git"), "-C", str(repo), *_NO_PROGRAMS, "-c", "core.quotePath=false", *args], environment


def _git(repo: Path | str, *args: str, env: dict[str, str] | None = None, stdin: bytes | None = None,
         user_config: bool = False, interactive: bool = False) -> subprocess.CompletedProcess:
    command, environment = git_call(repo, *args, env=env, user_config=user_config)
    if interactive:                                # the terminal stays with ssh-keygen, for the passphrase
        return subprocess.run(command, env=environment, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    return subprocess.run(command, env=environment, input=stdin, stdin=None if stdin is not None else subprocess.DEVNULL,
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE)


def _ask_remote(repo: Path | str, *args: str) -> subprocess.CompletedProcess:
    """A call that speaks to the remote, ended with all it started after ANSWER_WITHIN seconds; it can ask nothing at the terminal."""
    command, environment = git_call(repo, *args, user_config=True)
    try:
        return bounded_run.run(command, ANSWER_WITHIN, environment)
    except bounded_run.Ended:
        unsure = "; it may have arrived all the same" if args[0] == "push" else ""
        return subprocess.CompletedProcess(command, 1, b"", f"no answer within {ANSWER_WITHIN} seconds{unsure}".encode())


def _out(repo: Path | str, *args: str, **options: Any) -> str:
    done = _git(repo, *args, **options)
    if done.returncode != 0:
        raise DraftError(f"git {args[0]}: {_text(done.stderr) or 'failed'}")
    return done.stdout.decode("utf-8", errors="replace").strip()


def _text(raw: bytes) -> str:
    return raw.decode("utf-8", errors="replace").strip()


def _show(repo: Path | str, commit: str, path: str) -> bytes:
    shown = _git(repo, "show", f"{commit}:{path}")
    if shown.returncode != 0:
        raise DraftError(f"{path} is missing at {commit}")
    return shown.stdout


def _remote_head(repo: Path | str, remote: str, branch: str) -> str | None:
    listed = _ask_remote(repo, "ls-remote", "--heads", remote, f"refs/heads/{branch}")
    if listed.returncode != 0:
        raise DraftError(f"git ls-remote: {_text(listed.stderr) or 'failed'}")
    return listed_head(_text(listed.stdout), f"refs/heads/{branch}")


def _tree_with(repo: Path | str, parent: str, files: dict[str, bytes | None]) -> str:
    """The tree of `parent` with these files written (bytes) or removed (None), built in a temporary index."""
    with tempfile.TemporaryDirectory(prefix="factory-draft-") as tmp:
        index = {"GIT_INDEX_FILE": str(Path(tmp) / "index")}
        _out(repo, "read-tree", parent, env=index)
        for path, content in files.items():
            if content is None:
                _out(repo, "update-index", "--force-remove", "--", path, env=index)
            else:
                blob = _out(repo, "hash-object", "-w", "--no-filters", "--stdin", stdin=content)
                _out(repo, "update-index", "--add", "--cacheinfo", f"100644,{blob},{path}", env=index)
        return _out(repo, "write-tree", env=index)


def _sign(repo: Path | str, tree: str, parent: str, message: str, key: Path | str, principal: str) -> str:
    identity = {name: principal for name in ("GIT_AUTHOR_NAME", "GIT_AUTHOR_EMAIL", "GIT_COMMITTER_NAME", "GIT_COMMITTER_EMAIL")}
    signed = _git(repo, "-c", "gpg.format=ssh", "-c", f"user.signingkey={Path(key).absolute()}",
                  "commit-tree", "-S", "-p", parent, "-m", message, tree, env=identity, interactive=True)
    if signed.returncode != 0:
        raise DraftError(f"the commit could not be signed: {_text(signed.stderr)}")
    return signed.stdout.decode().strip()


def _push(repo: Path | str, remote: str, branch: str, commit: str, old: str) -> None:
    """Push the commit as the branch, only if the remote still has `old` there; then move the local branch."""
    pushed = _ask_remote(repo, "push", "--no-verify", "--quiet", f"--force-with-lease=refs/heads/{branch}:{old}", remote,
                         f"{commit}:refs/heads/{branch}")
    if pushed.returncode != 0:
        raise DraftError(f"the push of {branch} to {remote} did not succeed: {_text(pushed.stderr)}")
    _out(repo, "update-ref", f"refs/heads/{branch}", commit, old)
