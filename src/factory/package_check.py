"""The core's check of a change package (ADR-0002, points 3 and 4).

A package is untrusted input: it was made in the job that ran the code of the
agent. The check applies it with Git in a fresh, temporary worktree at the base
commit and then judges the resulting tree, not the text of the patch. Nothing
from the package is executed, and nothing in it is read as configuration.

Every Git command of the check runs with a controlled configuration:

- the system configuration is off and the global one is an empty file;
- hooks are off (`core.hooksPath` points to an empty folder);
- no file system monitor, no attributes file of the user;
- every filter, diff and merge driver that the local configuration of the
  repository defines is switched off for the command.

The tree is accepted only if every changed path lies inside `allowed_paths` of
the work order, every new or changed file is a regular, non-executable file
(mode 100644), nothing protected changes, and the changed paths are exactly the
files the manifest names. Protected are the acceptance tests of the task and
their support files, and everything under `.factory/`, `.github/`, `.claude/`,
`requirements/` and `tasks/`, also where `allowed_paths` would cover it (SR-020).

Tests that the agent adds inside its allowed paths are accepted like any other
file (FR-062). They are not acceptance tests and count as no evidence.

The secret scanner is Gitleaks (docs/03-architecture/spec/github-and-ci.md,
section 5). The check fails closed: without a scanner, or when the scanner
fails, the package is rejected. A scan that finds nothing does not prove that
there is no secret (SR-001).
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

from factory.adapters import Package
from factory.programs import program

PROTECTED_FOLDERS = (".factory/", ".github/", ".claude/", "requirements/", "tasks/")
REGULAR_FILE = "100644"
_DRIVER = re.compile(r"^(filter|diff|merge)\..+\.(clean|smudge|process|textconv|command|driver)$")
_UNSET = ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_CONFIG", "GIT_CONFIG_COUNT",
          "GIT_CONFIG_PARAMETERS", "GIT_OBJECT_DIRECTORY", "GIT_ALTERNATE_OBJECT_DIRECTORIES")


@dataclass(frozen=True)
class Accepted:
    """The package applied, and its tree passed the check."""
    tree: str                  # the tree to commit on top of the base commit
    files: tuple[str, ...]     # the changed paths


@dataclass(frozen=True)
class Rejected:
    """The package is not used. `reason` never contains a secret."""
    reason: str


class ControlledGit:
    """Runs Git on one repository with a configuration that nothing from outside can shape."""

    def __init__(self, repo: Path | str, scratch: Path | str) -> None:
        self.repo = Path(repo)
        scratch = Path(scratch).absolute()                # these paths go into Git options, and Git runs inside the repository
        self._empty_config = scratch / "gitconfig"
        self._empty_config.write_bytes(b"")
        self._no_hooks = scratch / "no-hooks"
        self._no_hooks.mkdir(exist_ok=True)
        self._options = ["-c", f"core.hooksPath={self._no_hooks}", "-c", "core.fsmonitor=false",
                         "-c", f"core.attributesFile={self._empty_config}"]
        local = self.run("config", "--local", "--name-only", "--list", check=False)
        for key in local.stdout.decode("utf-8", errors="replace").split():
            if _DRIVER.match(key):
                self._options += ["-c", f"{key}="]

    def run(self, *args: str, cwd: Path | str | None = None, stdin: bytes | None = None, check: bool = True,
            user_config: bool = False, interactive: bool = False) -> subprocess.CompletedProcess:
        """Run one Git command. `user_config` lets it read the user's configuration, for the
        credentials of a remote; hooks stay off. `interactive` leaves the terminal to ssh-keygen."""
        env = {k: v for k, v in os.environ.items() if k not in _UNSET}
        env.update(LC_ALL="C", GIT_TERMINAL_PROMPT="0")
        if not user_config:
            env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=str(self._empty_config), GIT_ATTR_NOSYSTEM="1")
        options = getattr(self, "_options", [])
        command = [program("git"), "-C", str(cwd or self.repo), *options, *args]
        if interactive:
            result = subprocess.run(command, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        else:
            result = subprocess.run(command, env=env, input=stdin, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                    stdin=None if stdin is not None else subprocess.DEVNULL)
        if check and result.returncode != 0:
            raise GitFailed(args[0], result.stderr.decode("utf-8", errors="replace").strip())
        return result

    def out(self, *args: str, **kwargs: Any) -> str:
        return self.run(*args, **kwargs).stdout.decode("utf-8", errors="replace").strip()


class GitFailed(Exception):
    def __init__(self, command: str, reason: str) -> None:
        self.command = command
        self.reason = reason
        super().__init__(f"git {command}: {reason or 'failed'}")


# -------------------------------------------------------------- secret scan

def scan_with_gitleaks(patch: bytes) -> str | None:
    """Why the secret scanner refuses the patch, or None if it found nothing.

    Runs `gitleaks stdin` in an empty folder, so that no configuration of the
    project can relax it. Fails closed. The finding itself is never returned.
    """
    try:
        scanner = program("gitleaks")
    except FileNotFoundError:
        return "the secret scanner Gitleaks is not installed; a package is not accepted without a scan"
    with tempfile.TemporaryDirectory(prefix="factory-scan-") as empty:
        env = {k: v for k, v in os.environ.items() if not k.startswith("GITLEAKS_")}
        try:
            result = subprocess.run([scanner, "stdin", "--no-banner", "--redact"], input=patch, cwd=empty,
                                    env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=120)
        except (OSError, subprocess.TimeoutExpired) as exc:
            return f"the secret scanner could not be run ({type(exc).__name__}); a package is not accepted without a scan"
    if result.returncode == 0:
        return None
    if result.returncode == 1:
        return "the secret scanner found a possible secret in the package"
    return f"the secret scanner failed with exit code {result.returncode}; a package is not accepted without a scan"


# -------------------------------------------------------------------- check

def _inside(path: str, allowed_paths: list[str]) -> bool:
    return any(path.startswith(entry) if entry.endswith("/") else path == entry for entry in allowed_paths)


def _protected(path: str, task: dict[str, Any]) -> str | None:
    """Why the path is protected, or None. Compared without regard to case, as some file systems do."""
    lowered = path.lower()
    for folder in PROTECTED_FOLDERS:
        if lowered.startswith(folder) or lowered == folder.rstrip("/"):
            return f"everything under {folder} is protected"
    if lowered in {p.lower() for p in task["acceptance_tests"]}:
        return "it is an acceptance test of the task"
    if lowered in {p.lower() for p in task["test_support"]}:
        return "it is a support file of the acceptance tests"
    return None


def start_commit(work_order: dict[str, Any]) -> str:
    """The commit the agent of a work order starts from: the base commit, or for a correction attempt the head of the
    task branch it continues (RC-015, proposed)."""
    return work_order.get("continues", {}).get("commit") or work_order["base_commit"]


def check_package_tree(repo: Path | str, work_order: dict[str, Any], task: dict[str, Any], package: Package,
                       scan: Callable[[bytes], str | None] = scan_with_gitleaks) -> Accepted | Rejected:
    """Apply the package at the commit the work order starts from and check the resulting tree.

    Returns `Accepted` with the tree and the changed files, or `Rejected` with
    the reason. Leaves no worktree behind and changes no reference.
    """
    refusal = scan(package.patch)
    if refusal is not None:
        return Rejected(refusal)

    base = start_commit(work_order)
    scratch = Path(tempfile.mkdtemp(prefix="factory-check-"))
    worktree = scratch / "tree"
    git = ControlledGit(repo, scratch)
    try:
        try:
            git.run("worktree", "add", "--detach", "--quiet", str(worktree), base)
        except GitFailed as exc:
            return Rejected(f"no worktree could be made at the base commit {base}: {exc.reason}")

        applied = git.run("apply", "--index", "--binary", "-", cwd=worktree, stdin=package.patch, check=False)
        if applied.returncode != 0:
            detail = applied.stderr.decode("utf-8", errors="replace").strip().splitlines()
            return Rejected("Git refused to apply the package: " + (detail[0] if detail else "no reason given"))

        raw = git.run("diff", "--cached", "--no-renames", "--raw", "-z", base, cwd=worktree).stdout
        fields = raw.decode("utf-8", errors="surrogateescape").split("\0")
        changed: list[str] = []
        for meta, path in zip(fields[0::2], fields[1::2]):
            _, new_mode, _, _, status = meta.lstrip(":").split(" ")
            protected = _protected(path, task)
            if protected:
                return Rejected(f"the package changes {path}, which is protected: {protected}")
            if not _inside(path, work_order["allowed_paths"]):
                return Rejected(f"the package changes {path}, which is outside the allowed paths "
                                f"({', '.join(work_order['allowed_paths'])})")
            if status != "D" and new_mode != REGULAR_FILE:
                return Rejected(f"the package gives {path} the mode {new_mode}; only regular files "
                                f"that are not executable ({REGULAR_FILE}) are accepted")
            changed.append(path)
        if not changed:
            return Rejected("the package changes nothing")
        named = package.manifest.get("files")
        if not isinstance(named, list) or sorted(named) != sorted(changed):
            return Rejected(f"the manifest names the files {named}, but the package changes {sorted(changed)}")
        return Accepted(git.out("write-tree", cwd=worktree), tuple(sorted(changed)))
    except GitFailed as exc:
        return Rejected(f"the package could not be checked: {exc}")
    finally:
        git.run("worktree", "remove", "--force", str(worktree), check=False)
        shutil.rmtree(worktree, ignore_errors=True)
        git.run("worktree", "prune", check=False)
        shutil.rmtree(scratch, ignore_errors=True)
