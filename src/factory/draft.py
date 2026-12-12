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

from factory.cli import views
from factory.status import ArtifactError, read_requirement, read_task

INTENTS = ".factory/intents"
WORKFLOW = "factory-draft.yml"
RUN_TITLE = "draft {}"
MAX_DRAFTS = 3                                   # rejected drafts after which the branch is left to the human
LIMITS = {"turns": 40, "time_minutes": 20}       # of one phase of the drafting job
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

    def draft_paths(self) -> list[str]:
        """Where the draft itself lies: the requirement, the task and the acceptance tests."""
        return [f"requirements/{self.requirement}.yaml", f"tasks/{self.task}.yaml", "tests/acceptance"]

    def allowed_paths(self, phase: str) -> list[str]:
        """What the agent may change in this phase: the patch is cut to these paths."""
        if phase == "questions":
            return [f"{folder_of(self.task)}/questions.md"]
        return [*self.draft_paths(), f"{folder_of(self.task)}/notes.md"]

    def job_inputs(self, phase: str) -> dict[str, str]:
        return {"task": self.task, "draft_commit": self.head, "phase": phase, "requirement": self.requirement,
                "model": self.model, "turns": str(LIMITS["turns"]), "agent_minutes": str(LIMITS["time_minutes"]),
                "job_minutes": str(LIMITS["time_minutes"] + 10)}


# ----------------------------------------------------------------------- reading

def read_draft(repo: Path | str, task: str) -> Draft | None:
    """The draft of the task from its local branch, or None if there is none."""
    found = _git(repo, "rev-parse", "--verify", "--quiet", f"refs/heads/{branch_of(task)}^{{commit}}")
    if found.returncode != 0:
        return None
    head = found.stdout.decode().strip()
    folder = folder_of(task)
    files = tuple(sorted(_out(repo, "ls-tree", "-r", "--name-only", head, "--", folder).splitlines()))
    header = parse_intent(_show(repo, head, f"{folder}/intent.md"))
    rejected = _show(repo, head, f"{folder}/rejected.md") if f"{folder}/rejected.md" in files else b""
    has_draft = _git(repo, "cat-file", "-e", f"{head}:tasks/{task}.yaml").returncode == 0
    return Draft(task, head, header["base"], header["requirement"], header["model"], files,
                 rejected.decode("utf-8", errors="replace").count("\n## Rejected "), has_draft)


def file_text(repo: Path | str, draft: Draft, name: str) -> str:
    """A file of the intent folder at the head of the draft, as text."""
    return _show(repo, draft.head, f"{folder_of(draft.task)}/{name}").decode("utf-8", errors="replace")


def parse_intent(text: bytes) -> dict[str, str]:
    """The header of intent.md: `base`, `requirement`, `model`, `created`. Raises DraftError if one is missing."""
    header = dict(re.findall(r"^(created|base|requirement|model): (\S+)$", text.decode("utf-8", errors="replace"), re.M))
    missing = [name for name in ("created", "base", "requirement", "model") if name not in header]
    if missing or not COMMIT.fullmatch(header["base"]):
        raise DraftError(f"intent.md has no valid header line for {', '.join(missing) or 'base'}")
    return header


def intent_file(task: str, text: str, base: str, requirement: str, model: str, now: datetime) -> bytes:
    """`intent.md`: a header the core reads back, then the intent of the human as typed."""
    head = (f"# Intent for {task}\n\ncreated: {now.strftime('%Y-%m-%dT%H:%M:%SZ')}\nbase: {base}\n"
            f"requirement: {requirement}\nmodel: {model}\n\n## Intent\n\n")
    return (head + text.strip() + "\n").encode("utf-8")


def next_requirement(repo: Path | str, commit: str) -> str:
    """The first identifier of a requirement the project does not have at the commit."""
    taken = set(views.requirements_of(repo, commit))
    return next(f"REQ-{number:04d}" for number in range(1, 10000) if f"REQ-{number:04d}" not in taken)


# ----------------------------------------------------------------------- writing

def start(repo: Path | str, remote: str, task: str, text: str, base: str, key: Path | str, principal: str,
          now: datetime, model: str) -> Draft:
    """Open the draft branch with the intent. Raises DraftError if the task or the branch exists."""
    branch = branch_of(task)
    if _git(repo, "cat-file", "-e", f"{base}:tasks/{task}.yaml").returncode == 0:
        raise DraftError(f"the task {task} exists on the default branch; a draft is for a task that does not exist yet")
    if _git(repo, "rev-parse", "--verify", "--quiet", f"refs/heads/{branch}").returncode == 0 or _remote_head(repo, remote, branch):
        raise DraftError(f"the branch {branch} exists; continue with it (factory intent {task}) or delete it first")
    requirement = next_requirement(repo, base)
    file = intent_file(task, text, base, requirement, model, now)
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


def apply_patch(repo: Path | str, remote: str, draft: Draft, phase: str, patch: bytes, key: Path | str, principal: str) -> Draft:
    """Apply what the drafting job returned, as one signed commit; refused unless it stays inside the allowed paths."""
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
        problems = draft_problems(repo, tree, draft, changed)
        if problems:
            raise DraftError("the draft of the drafting job is not committed: " + "; ".join(problems))
    message = f"Questions for {draft.task} by the drafting agent" if phase == "questions" else f"Draft {draft.rejections + 1} of {draft.task} by the drafting agent"
    commit = _sign(repo, tree, draft.head, message, key, principal)
    _push(repo, remote, draft.branch, commit, draft.head)
    return read_draft(repo, draft.task)


def draft_problems(repo: Path | str, tree: str, draft: Draft, changed: list[str]) -> list[str]:
    """Why the files the job wrote cannot become the draft: a YAML or JSON file that does not parse, a requirement or a
    task that is missing or does not fit its form. The job checks the same before it packages; the core commits nothing
    the check fails, whatever the job did."""
    records = {f"requirements/{draft.requirement}.yaml": (read_requirement, draft.requirement),
               f"tasks/{draft.task}.yaml": (read_task, draft.task)}
    problems, unparsed = [], set()
    for path in changed:
        if not path.endswith((".yaml", ".yml", ".json")) or _git(repo, "cat-file", "-e", f"{tree}:{path}").returncode != 0:
            continue                                   # not a YAML or JSON file, or a removed one
        try:
            text = _show(repo, tree, path).decode("utf-8")
            json.loads(text) if path.endswith(".json") else yaml.safe_load(text)
        except (ValueError, yaml.YAMLError) as exc:
            problems.append(f"{path} is not valid {'JSON' if path.endswith('.json') else 'YAML'}: {' '.join(str(exc).split())}")
            unparsed.add(path)
    for path, (read, name) in records.items():
        if path in unparsed:
            continue
        if _git(repo, "cat-file", "-e", f"{tree}:{path}").returncode != 0:
            problems.append(f"{path} was not written")
            continue
        try:
            read(repo, tree, name)
        except ArtifactError as exc:
            problems.append(f"{exc.path}: {' '.join(exc.reason.split())}")
    return problems


def delete(repo: Path | str, remote: str, draft: Draft) -> None:
    """The branch of the draft is removed, on the remote and here, after it was merged."""
    pushed = _git(repo, "push", "--no-verify", "--quiet", remote, "--delete", f"refs/heads/{draft.branch}", user_config=True)
    if pushed.returncode != 0:
        raise DraftError(f"the branch {draft.branch} could not be deleted on {remote}: {_text(pushed.stderr)}")
    _git(repo, "update-ref", "-d", f"refs/heads/{draft.branch}", draft.head)


# ---------------------------------------------------------------------- approval

def approval_problems(repo: Path | str, draft: Draft, default_head: str) -> list[str]:
    """Why the draft may not be approved as it stands; empty if it may (FR-180)."""
    if draft.base != default_head:
        return [f"the draft was written at {draft.base}, the default branch is at {default_head}; the draft needs a new intent"]
    if not draft.has_draft:
        return [f"the branch {draft.branch} holds no draft of {draft.task} yet"]
    problems = []
    try:
        task = read_task(repo, draft.head, draft.task)
        requirement = read_requirement(repo, draft.head, draft.requirement)
        if task["requirement"] != requirement["id"]:
            problems.append(f"tasks/{draft.task}.yaml names the requirement {task['requirement']}, the draft adds {requirement['id']}")
        named = set(task["acceptance_tests"]) | set(task["test_support"])
    except ArtifactError as exc:
        return [f"{exc.path}: {exc.reason}"]
    others = set()
    for other in views.tasks_of(repo, default_head):
        try:
            found = read_task(repo, default_head, other)
            others |= set(found["acceptance_tests"]) | set(found["test_support"])
        except ArtifactError:
            continue
    allowed = {f"requirements/{draft.requirement}.yaml", f"tasks/{draft.task}.yaml"}
    for path in draft_files(repo, draft):
        if path in allowed:
            continue
        if not path.startswith("tests/acceptance/"):
            problems.append(f"{path} is outside what a draft may change")
        elif path in others:
            problems.append(f"{path} belongs to the acceptance tests of another task")
        elif path not in named:
            problems.append(f"{path} is not named by tasks/{draft.task}.yaml")
    for path in sorted(named):
        if _git(repo, "cat-file", "-e", f"{draft.head}:{path}").returncode != 0:
            problems.append(f"{path} is named by the task and missing on the branch")
    return problems


def owner_commit(repo: Path | str, remote: str, draft: Draft, branch: str, key: Path | str, principal: str) -> str:
    """The tree of the draft as one commit of the owner on top of the default branch, signed and pushed as `branch`."""
    if _git(repo, "rev-parse", "--verify", "--quiet", f"refs/heads/{branch}").returncode == 0 or _remote_head(repo, remote, branch):
        raise DraftError(f"the branch {branch} exists already")
    tree = _out(repo, "rev-parse", f"{draft.head}^{{tree}}")
    commit = _sign(repo, tree, draft.base, f"Draft of {draft.task} approved\n\nFrom {draft.branch} at {draft.head}\n", key, principal)
    _push(repo, remote, branch, commit, "0" * 40)
    return commit


def bring_default(repo: Path | str, remote: str, commit: str, default: str = "main") -> None:
    """The local default branch moves forward to the merge commit, as `git pull --ff-only` would."""
    fetched = _git(repo, "fetch", "--quiet", remote, commit, user_config=True)
    if fetched.returncode != 0:
        raise DraftError(f"{commit} could not be fetched from {remote}: {_text(fetched.stderr)}")
    checked_out = _out(repo, "symbolic-ref", "-q", "HEAD") == f"refs/heads/{default}"
    moved = (_git(repo, "merge", "--ff-only", "--quiet", commit) if checked_out
             else _git(repo, "update-ref", f"refs/heads/{default}", commit))
    if moved.returncode != 0:
        raise DraftError(f"the local branch {default} could not be moved to {commit}: {_text(moved.stderr)}")


# --------------------------------------------------------------------------- git

@functools.lru_cache(maxsize=1)
def _scratch() -> Path:
    """An empty configuration file and an empty hooks folder: nothing from outside shapes a Git call."""
    folder = Path(tempfile.mkdtemp(prefix="factory-draft-git-"))
    (folder / "gitconfig").write_bytes(b"")
    (folder / "no-hooks").mkdir()
    return folder


def _git(repo: Path | str, *args: str, env: dict[str, str] | None = None, stdin: bytes | None = None,
         user_config: bool = False, interactive: bool = False) -> subprocess.CompletedProcess:
    environment = {name: value for name, value in os.environ.items() if name not in _UNSET}
    environment.update(LC_ALL="C", TZ="UTC", GIT_TERMINAL_PROMPT="0", **(env or {}))
    if not user_config:                            # the user's configuration is read for the credentials of a remote only
        environment.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=str(_scratch() / "gitconfig"))
    command = ["git", "-C", str(repo), "-c", f"core.hooksPath={_scratch() / 'no-hooks'}", "-c", "core.fsmonitor=false",
               "-c", "core.quotePath=false", *args]
    if interactive:                                # the terminal stays with ssh-keygen, for the passphrase
        return subprocess.run(command, env=environment, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    return subprocess.run(command, env=environment, input=stdin, stdin=None if stdin is not None else subprocess.DEVNULL,
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE)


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
    listed = _out(repo, "ls-remote", "--heads", remote, f"refs/heads/{branch}", user_config=True)
    return listed.split()[0] if listed else None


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
    pushed = _git(repo, "push", "--no-verify", "--quiet", f"--force-with-lease=refs/heads/{branch}:{old}", remote,
                  f"{commit}:refs/heads/{branch}", user_config=True)
    if pushed.returncode != 0:
        raise DraftError(f"the push of {branch} to {remote} was refused: {_text(pushed.stderr)}")
    _out(repo, "update-ref", f"refs/heads/{branch}", commit, old)
