"""The plan of `factory init`: what a local clone and its repository on GitHub have, and what they lack.

Requirements FR-175, FR-176, IR-029 and SR-048 (RC-010); the baseline is
github-and-ci.md, sections 7 and 8; the steps follow the proposal
factory-init.md. The planner only reads: the clone through Git, GitHub through
the interface `GitHub` with the login the owner gave `gh`, and the public parts
of the two keys. It holds no secret and names no key by its bytes.

    observe_clone     what the local clone has (an edge: Git)
    observe_github    what the repository on GitHub has (an edge: the interface GitHub)
    steps_of          the steps of the plan from both observations (pure)
    plan              both observations, the steps, and the check of 8.3 when nothing else is open
    write_missing     the files a confirmed run writes, each by itself, then staged and nothing else

A step says what was observed, what is desired, the work that is needed, whether
it is blocked or waits for something the owner does, whose authority the work
needs (none, owner-confirm, owner-github) and a diagnosis for the owner. What
GitHub did not answer is "unavailable" and blocks: a rule that cannot be
verified is not met (RC-010). The steps `init` performs itself are in
`factory.application.init_run`; the actions of Git are in `project_publish`.
"""

from __future__ import annotations

import calendar
import os
import subprocess
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Any

from factory import shell
from factory.adapters import Clock
from factory.merge_rule import GitHubError, keys_valid_now
from factory.project_setup import (
    RECORDS_RULES, REQUIRED_CHECKS, _git, _show, actions_problems, bypass_problems, check_project, fork_policy_problems,
    policies_problems, project_files, protection_rule_problems, records_rules, rules_problems, secret_scanning_problems,
    shipped_files, workflow_permission_problems,
)
from factory.project_publish import OWNER_BRANCH
from factory.records_branch import FRAME_PATH, RECORDS_BRANCH, SIGNERS_PATH
from factory.session import NAMESPACE, POLICY_PATH, SIGNATURE_PATH

NONE, CONFIRM, GITHUB = "none", "owner-confirm", "owner-github"             # whose authority the work needs
CLONE, FILE, KEY, REMOTE, CHECK = "clone", "file", "key", "github", "check"  # kinds of a step
READY, INCOMPLETE, BLOCKED = "READY", "SETUP INCOMPLETE", "BLOCKED"
UNAVAILABLE = "unavailable"
OWNER, RECORDER = "owner@role-human", "factory@role-factory"
# How a file of the factory stands in the working tree and on the local default branch.
MISSING, SAME, DIFFERS, PRESENT = "missing", "same", "differs", "present"
OWN_FILES = (FRAME_PATH, SIGNERS_PATH, POLICY_PATH)     # written once; afterwards their content is the owner's
README = "README.md"                                    # only where `factory project create` hands one over (FR-200); then as those


@dataclass(frozen=True)
class Step:
    id: str
    kind: str
    observed: str
    desired: str
    work: str = ""                  # empty: nothing to do
    blocked: bool = False
    waiting: bool = False           # nothing to do now: it waits for a step before it, or for the owner
    authority: str = NONE
    diagnosis: str = ""

    @property
    def open(self) -> bool:
        """Whether init does this step now."""
        return bool(self.work) and not self.blocked and not self.waiting

    @property
    def state(self) -> str:
        """One word for the owner: ok, to do (init does it), waiting, owner (a command of theirs), BLOCKED."""
        if self.blocked:
            return BLOCKED
        if self.waiting:
            return "waiting"
        if not self.work:
            return "ok"
        if self.kind == REMOTE:
            return "to do"
        return "owner" if self.authority == GITHUB else "to do"

    def as_dict(self) -> dict[str, Any]:
        return {"id": self.id, "kind": self.kind, "state": self.state, "observed": self.observed, "desired": self.desired,
                "work": self.work, "blocked": self.blocked, "waiting": self.waiting, "authority": self.authority,
                "diagnosis": self.diagnosis}


@dataclass(frozen=True)
class Inputs:
    """What a new frame and list of signers are made from. Public keys only; a private key is never read."""
    agent: str | None = None
    confidentiality: str = "open"
    human_public_key: str | None = None
    recording_public_key: str | None = None
    human_key: str | None = None            # the path of the human key as configured; init names its .pub file, never opens it
    readme: bytes | None = None             # the README of a project that is created with its repository


@dataclass(frozen=True)
class Clone:
    """What the local clone has, as observed. `files` maps a path of the factory to (in the tree, on main)."""
    folder: str
    is_repository: bool = False
    head_branch: str | None = None          # the branch HEAD points to; None if detached
    head_commit: str | None = None
    remote_url: str | None = None
    repository: str | None = None           # owner/name of the remote origin, if it is on GitHub
    local_main: str | None = None           # the commit of the local branch main; None if the branch does not exist
    remote_main: str | None = None          # the commit of main on origin; None if none; UNAVAILABLE if it did not answer
    main_ahead: int | None = None           # commits of the local main that origin lacks, when both exist and are related
    main_behind: bool = False               # the local main is an ancestor of the one of origin
    local_records: bool = False
    remote_records: bool | str = False
    owner_ahead: int | None = None          # commits of the owner branch beyond main, when HEAD is that branch
    remote_owner: str | None = None         # the commit of the owner branch on origin
    files: dict[str, tuple[str, str]] = field(default_factory=dict)
    signers: bytes | None = None            # the list of signers of main, else of the tree
    signed_policy: bool = False
    gpg_format: str | None = None           # gpg.format of the clone, as configured locally; None if not set
    signing_key: str | None = None          # user.signingkey of the clone, as configured locally; None if not set


@dataclass(frozen=True)
class Baseline:
    """What the repository on GitHub has: for each item its problems (none: it holds), or the text of the error."""
    protection: list[str] | str
    records_rules: list[str] | str
    permissions: list[str] | str
    secret_scanning: list[str] | str
    event_policy: list[str] | str
    signing_key: list[str] | str
    fork_approval: list[str] | str = field(default_factory=list)
    allowed_actions: list[str] | str = field(default_factory=list)
    protected: bool | str = False           # whether main has a protection rule at all: the files then go through ADR-0009
    publish: dict[str, Any] | None | str = None  # the open pull request of the owner branch, if any
    runs: list[str] | str = field(default_factory=list)  # which gate workflows have not run yet: the rule of 7.1 waits for them


@dataclass(frozen=True)
class Plan:
    repository: str | None
    steps: tuple[Step, ...]
    files: dict[str, bytes]                 # path -> content, for every step of kind file that is open
    to_stage: tuple[str, ...] = ()          # files of the factory in the working tree that are not on main yet

    @property
    def result(self) -> str:
        if any(step.blocked for step in self.steps):
            return BLOCKED
        return INCOMPLETE if any(step.open or step.waiting for step in self.steps) else READY

    def with_blocked(self, step_id: str, why: str) -> "Plan":
        """The same plan with one step blocked: GitHub refused to make its change (RC-010: BLOCKED, never a weaker setup)."""
        steps = tuple(replace(step, blocked=True, waiting=False, diagnosis=why) if step.id == step_id else step for step in self.steps)
        return replace(self, steps=steps)


# ------------------------------------------------------------- the clone

def _standing(repo: Path, path: str, shipped: bytes | None, on_main: bool) -> tuple[str, str]:
    """How a file stands in the tree and on main: missing, same or differs for a shipped file, present otherwise."""
    def judge(content: bytes | None) -> str:
        if content is None:
            return MISSING
        if shipped is None:
            return PRESENT
        return SAME if content == shipped else DIFFERS

    file = repo / path
    in_tree = file.read_bytes() if file.is_file() else None
    return judge(in_tree), judge(_show(repo, "main", path) if on_main else None)


def observe_clone(folder: Path | str, repository: str | None = None) -> Clone:
    """What the local clone has. Asks the remote for its heads once; never changes anything.

    `repository` is the name the owner gave with --repo; without it the name is
    read from the address of the remote origin.
    """
    repo = Path(folder)
    found = _git(repo, "rev-parse", "--show-toplevel")
    if found.returncode != 0:
        return Clone(str(repo))
    top = Path(found.stdout.decode().strip())
    head = _git(top, "symbolic-ref", "--quiet", "--short", "HEAD")
    head_branch = head.stdout.decode().strip() if head.returncode == 0 else None
    head_commit = _commit_of(top, "HEAD")
    url = _git(top, "config", "--get", "remote.origin.url")           # as configured, before any insteadOf rewriting
    remote_url = url.stdout.decode().strip() if url.returncode == 0 and url.stdout.strip() else None
    local_main = _commit_of(top, "refs/heads/main")
    remote_main, remote_records, remote_owner = _remote_heads(top) if remote_url else (None, False, None)
    owner_ahead = None
    if head_branch == OWNER_BRANCH and head_commit:
        counted = _git(top, "rev-list", "--count", f"{local_main}..HEAD" if local_main else "HEAD")
        owner_ahead = int(counted.stdout.decode().strip()) if counted.returncode == 0 else None
    shipped = shipped_files()
    files = {path: _standing(top, path, shipped.get(path), local_main is not None) for path in (*OWN_FILES, *sorted(shipped))}
    signers = _show(top, "main", SIGNERS_PATH) if local_main else None
    if signers is None and (top / SIGNERS_PATH).is_file():
        signers = (top / SIGNERS_PATH).read_bytes()
    if repository is None and remote_url:
        from factory.application.config import name_from_remote          # here, not at the top: factory.application imports this module
        try:
            repository = name_from_remote(remote_url)
        except ValueError:
            repository = None
    return Clone(str(top), True, head_branch, head_commit, remote_url, repository, local_main, remote_main,
                 _ahead(top, local_main, remote_main), _behind(top, local_main, remote_main),
                 _commit_of(top, f"refs/heads/{RECORDS_BRANCH}") is not None, remote_records, owner_ahead, remote_owner, files, signers,
                 (top / SIGNATURE_PATH).is_file() or (local_main is not None and _show(top, "main", SIGNATURE_PATH) is not None),
                 _local_config(top, "gpg.format"), _local_config(top, "user.signingkey"))


def _local_config(top: Path, name: str) -> str | None:
    """One setting of the configuration of the clone itself (`--local`), None if not set there."""
    found = _git(top, "config", "--local", "--get", name)
    return found.stdout.decode().strip() or None if found.returncode == 0 else None


def _commit_of(top: Path, ref: str) -> str | None:
    found = _git(top, "rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}")
    return found.stdout.decode().strip() if found.returncode == 0 else None


def _remote_heads(top: Path) -> tuple[str | None, bool | str, str | None]:
    """The commits of main and of the owner branch on origin, and whether origin has the records branch.
    main and the records branch read UNAVAILABLE if origin did not answer."""
    listed = _git(top, "ls-remote", "origin", "refs/heads/main", f"refs/heads/{RECORDS_BRANCH}", f"refs/heads/{OWNER_BRANCH}")
    if listed.returncode != 0:
        return UNAVAILABLE, UNAVAILABLE, None
    heads = {line.split()[1]: line.split()[0] for line in listed.stdout.decode().splitlines() if line.strip()}
    return heads.get("refs/heads/main"), f"refs/heads/{RECORDS_BRANCH}" in heads, heads.get(f"refs/heads/{OWNER_BRANCH}")


def _behind(top: Path, local_main: str | None, remote_main: str | None) -> bool:
    """Whether the local main is an ancestor of the one of origin: a pull brings them together."""
    if not local_main or not remote_main or remote_main == UNAVAILABLE or local_main == remote_main:
        return False
    return _git(top, "merge-base", "--is-ancestor", local_main, remote_main).returncode == 0


def _ahead(top: Path, local_main: str | None, remote_main: str | None) -> int | None:
    """How many commits the local main has that origin lacks; None unless both exist and origin's is an ancestor."""
    if not local_main or not remote_main or remote_main == UNAVAILABLE:
        return None
    if _git(top, "merge-base", "--is-ancestor", remote_main, local_main).returncode != 0:
        return None
    counted = _git(top, "rev-list", "--count", f"{remote_main}..{local_main}")
    return int(counted.stdout.decode().strip()) if counted.returncode == 0 else None


# ------------------------------------------------------------ GitHub

def owner_key(signers: bytes | None, inputs: Inputs, now: int) -> str | None:
    """The public key of the owner that counts now: from the list of signers, else the one given; None if neither."""
    if signers is not None:
        try:
            valid = keys_valid_now(signers, OWNER, now)
        except ValueError:
            valid = []
        if len(valid) == 1:
            return f"{valid[0][0]} {valid[0][1]}"
    if inputs.human_public_key and len(inputs.human_public_key.split()) >= 2:
        return " ".join(inputs.human_public_key.split()[:2])
    return None


def observe_github(github, key: str | None) -> Baseline:
    """The baseline of sections 7 and 8 as GitHub reports it. An item GitHub does not answer is its error text.

    The reads are made here and judged by the functions of the check of 8.3, so
    that an item that could not be read is never taken for one that differs.
    """
    def read(find):
        try:
            return find()
        except (GitHubError, KeyError, TypeError) as exc:
            return f"{UNAVAILABLE}: {exc}"

    def signing_key_problems() -> list[str]:
        if key is None:
            return ["no public key of the owner is known: the list of signers has none that is valid now, and no human key was named"]
        account = github.repository()["owner"]["login"]
        published = {entry["key"].split()[1] for entry in github.signing_keys(account) if len(entry.get("key", "").split()) >= 2}
        if key.split()[1] not in published:
            return [f"the key of {OWNER} is not an SSH signing key of the GitHub account {account}, which owns the repository"]
        return []

    def run_problems() -> list[str]:
        return [f"{name} has not run yet in the repository" for name in REQUIRED_CHECKS if github.workflow_run_count(f"{name}.yml") == 0]

    def ruleset_problems() -> list[str]:
        rules, rulesets = records_rules(github)
        return rules_problems(rules) + bypass_problems(rulesets)

    def actions() -> list[str]:
        permissions = github.actions_permissions()
        return actions_problems(permissions, github.selected_actions() if permissions.get("allowed_actions") == "selected" else None)

    rule = read(lambda: github.branch_protection("main"))
    protected = rule if isinstance(rule, str) else rule is not None
    return Baseline(protection=rule if isinstance(rule, str) else protection_rule_problems(rule, "main"),
                    records_rules=read(ruleset_problems),
                    fork_approval=read(lambda: fork_policy_problems(github.fork_pr_approval())), allowed_actions=read(actions),
                    permissions=read(lambda: workflow_permission_problems(github.workflow_permissions())),
                    secret_scanning=read(lambda: secret_scanning_problems(github.repository())),
                    event_policy=read(lambda: policies_problems(github.event_policies(), github.repository()["owner"]["id"])),
                    signing_key=read(signing_key_problems), protected=protected,
                    publish=read(lambda: next(iter(github.open_pull_requests(OWNER_BRANCH)), None)) if protected is True else None,
                    runs=read(run_problems))


def unavailable(why: str) -> Baseline:
    """The baseline when GitHub cannot be asked at all."""
    text = f"{UNAVAILABLE}: {why}"
    return Baseline(text, text, text, text, text, text, fork_approval=text, allowed_actions=text, protected=text, runs=text)


# ------------------------------------------------------------- the steps

def wanted_files(clone: Clone, inputs: Inputs) -> tuple[dict[str, bytes], dict[str, str]]:
    """The content of every file of the factory a new project needs, and why one of them cannot be made."""
    name = (clone.repository or clone.folder).replace("\\", "/").rstrip("/").rsplit("/", 1)[-1]
    files = dict(shipped_files())
    files[POLICY_PATH] = (f"schema: factory/policy/1\nproject: {name}\nsession:\n  approves: [change]\n  tasks: all\n"
                          "  max_hours: 4\n  max_approvals: 10\n").encode("utf-8")
    if inputs.readme is not None:
        files[README] = inputs.readme
    reasons = {}
    if not inputs.agent:
        reasons[FRAME_PATH] = "name the adapter of the project with --agent"
    for role, key in (("human", inputs.human_public_key), ("recording", inputs.recording_public_key)):
        if not key:
            reasons[SIGNERS_PATH] = f"the public key file of the {role} key was not found (the path of the key, with .pub)"
    if not reasons:
        try:
            made = project_files(name, inputs.human_public_key, inputs.recording_public_key, agent=inputs.agent,
                                 confidentiality=inputs.confidentiality)
            files[FRAME_PATH], files[SIGNERS_PATH] = made[FRAME_PATH], made[SIGNERS_PATH]
        except ValueError as exc:
            reasons[FRAME_PATH] = reasons[SIGNERS_PATH] = str(exc)
    for path, other in ((FRAME_PATH, SIGNERS_PATH), (SIGNERS_PATH, FRAME_PATH)):     # one call makes both: neither without the other
        if other in reasons and path not in reasons:
            reasons[path] = f"made together with {other}: {reasons[other]}"
    return files, reasons


def _clone_steps(clone: Clone) -> list[Step]:
    if not clone.is_repository:
        return [Step("repository", CLONE, f"{clone.folder} is not a Git repository", "the clone of the repository on GitHub",
                     blocked=True, diagnosis="init sets up an existing clone; creating a repository is deferred (RC-010). "
                     "Clone the repository, or name the clone with --project")]
    steps = [Step("repository", CLONE, f"a Git repository at {clone.folder}", "the clone of the repository on GitHub")]
    if clone.repository and clone.remote_url:
        steps.append(Step("remote", CLONE, f"origin is {clone.repository}", "the remote origin is the repository on GitHub"))
    else:
        found = f"origin is {clone.remote_url}, not on GitHub" if clone.remote_url else "no remote origin"
        steps.append(Step("remote", CLONE, found, "the remote origin is the repository on GitHub", blocked=True,
                          diagnosis="add the repository on GitHub as the remote origin: " + shell.in_words('git remote add origin ADDRESS')))
    steps.append(_branch_step(clone))
    return steps


def _branch_step(clone: Clone) -> Step:
    desired = "HEAD is main, at the commit of main on origin"
    if clone.head_branch == OWNER_BRANCH:
        return Step("default-branch", CLONE, f"HEAD is {OWNER_BRANCH}: the setup is being published (ADR-0009)", desired,
                    diagnosis="init switches back to main once the pull request is open")
    if clone.head_branch != "main":
        found = f"HEAD is {clone.head_branch}" if clone.head_branch else "HEAD is detached"
        return Step("default-branch", CLONE, found, desired, blocked=True, diagnosis=f"switch to main first: {shell.in_words('git switch main')}")
    if clone.remote_main == UNAVAILABLE:
        return Step("default-branch", CLONE, "HEAD is main; origin did not answer", desired, blocked=True,
                    diagnosis="the remote origin could not be asked for its branches (network, or no access)")
    if clone.local_main is None and clone.remote_main is None:
        return Step("default-branch", CLONE, "HEAD is main, without a commit yet", desired,
                    diagnosis="the first commit creates main; init stages the files for it")
    if clone.local_main is None:
        return Step("default-branch", CLONE, "no local branch main; origin has one", desired, blocked=True,
                    diagnosis=f"bring main here first: {shell.in_words('git fetch origin main:main')}, then {shell.in_words('git switch main')}")
    if clone.remote_main is None or clone.main_ahead:
        count = clone.main_ahead if clone.remote_main else "all"
        return Step("default-branch", CLONE, f"main is at {clone.local_main[:7]}: {count} commits that origin lacks", desired,
                    work="push main to origin", authority=CONFIRM, diagnosis="init runs git push origin main after your confirmation")
    if clone.main_behind:
        return Step("default-branch", CLONE, f"main is at {clone.local_main[:7]}, behind origin at {clone.remote_main[:7]}", desired,
                    blocked=True, diagnosis=f"bring main up to date first: {shell.in_words('git pull --ff-only origin main')}")
    if clone.main_ahead is None:
        return Step("default-branch", CLONE, f"main is at {clone.local_main[:7]}, origin has it at {clone.remote_main[:7]}",
                    desired, blocked=True, diagnosis="bring the local branch main and the one of origin together first")
    return Step("default-branch", CLONE, f"main is at {clone.local_main[:7]}, as on origin", desired)


def _file_steps(clone: Clone, baseline: Baseline, files: dict[str, bytes], reasons: dict[str, str]) -> list[Step]:
    pull = baseline.publish if isinstance(baseline.publish, dict) else None
    steps = []
    for path, (in_tree, on_main) in clone.files.items():
        desired = f"{path} on main" + ("" if path in (*OWN_FILES, README) else ", the version the factory ships")
        step_id = f"file {path}"
        if on_main in (SAME, PRESENT):
            note = {MISSING: f"the working tree lacks it: {shell.in_words(shell.line(f'git checkout -- {path}'))}",
                    DIFFERS: "the working tree differs from main"}.get(in_tree, "")
            if path == POLICY_PATH and not clone.signed_policy:
                note = ("not signed yet; a session needs: "
                        + shell.in_words(shell.line(f'ssh-keygen -Y sign -f "<human key>" -n {NAMESPACE} {POLICY_PATH}')))
            steps.append(Step(step_id, FILE, "on main", desired, diagnosis=note))
        elif on_main == DIFFERS:
            steps.append(Step(step_id, FILE, "on main with other content", desired, blocked=True,
                              diagnosis="not the version the factory ships; init replaces no file. A shipped file changes "
                                        "by the exception of ADR-0008, point 5"))
        elif in_tree == DIFFERS:
            steps.append(Step(step_id, FILE, "in the working tree with other content", desired, blocked=True,
                              diagnosis="init replaces no file; move it away, or bring it to the version the factory ships"))
        elif pull is not None:
            steps.append(Step(step_id, FILE, f"in pull request #{pull['number']}, not on main yet", desired, waiting=True,
                              diagnosis="the step publish waits for its merge"))
        elif path not in (*OWN_FILES, README) and baseline.protected is True:
            steps.append(Step(step_id, FILE, "missing on main, which is protected" if in_tree == MISSING else
                              "in the working tree; main is protected", desired, blocked=True,
                              diagnosis="a shipped file reaches a protected main only by the exception of ADR-0008, point 5; "
                                        "an owner branch may not add it (ADR-0009, point 3)"))
        elif in_tree in (SAME, PRESENT) and clone.owner_ahead:
            steps.append(Step(step_id, FILE, f"committed on {OWNER_BRANCH}, not on main yet", desired,
                              diagnosis="the step publish brings it into a pull request"))
        elif in_tree in (SAME, PRESENT):
            steps.append(Step(step_id, FILE, "in the working tree, not on main yet", desired,
                              diagnosis="the step commit puts it on main"))
        elif path in reasons:
            steps.append(Step(step_id, FILE, "missing", desired, blocked=True, diagnosis=reasons[path]))
        else:
            steps.append(Step(step_id, FILE, "missing", desired, work=f"write {path}", authority=CONFIRM,
                              diagnosis="written after your confirmation, and staged"))
    return steps


def _commit_step(clone: Clone, baseline: Baseline) -> Step:
    desired = "every file of the factory on main, in a commit signed with the human key"
    to_commit = [path for path, (in_tree, on_main) in clone.files.items()
                 if in_tree in (SAME, PRESENT) and on_main not in (SAME, PRESENT)]
    if clone.owner_ahead:
        return Step("commit", KEY, f"committed on {OWNER_BRANCH}", desired, diagnosis="the step publish follows")
    if isinstance(baseline.publish, dict):
        return Step("commit", KEY, f"committed on {OWNER_BRANCH}, in pull request #{baseline.publish['number']}", desired,
                    diagnosis="the step publish waits for its merge")
    if all(on_main in (SAME, PRESENT) for _, on_main in clone.files.values()):
        return Step("commit", KEY, "every file of the factory is on main", desired)
    if not to_commit:
        return Step("commit", KEY, "nothing to commit yet", desired, waiting=True, authority=CONFIRM,
                    work="commit the files of the factory, signed with the human key",
                    diagnosis="after the files above are written: init runs git commit -S with the human key then")
    found = f"{len(to_commit)} files of the factory are not on main"
    if isinstance(baseline.protected, str):
        return Step("commit", KEY, found, desired, blocked=True,
                    diagnosis="GitHub did not answer whether main is protected, so init does not know whether to commit on main "
                              "or on an owner branch (ADR-0009)")
    if baseline.protected:
        return Step("commit", KEY, found, desired, authority=CONFIRM,
                    work=f"commit the files of the factory on the branch {OWNER_BRANCH}, signed with the human key",
                    diagnosis="main is protected: the files go through a pull request of an owner branch (ADR-0009); "
                              "ssh-keygen asks the passphrase of the human key")
    return Step("commit", KEY, found, desired, work="commit the files of the factory on main, signed with the human key",
                authority=CONFIRM, diagnosis='init runs git commit -S with the human key as user.signingkey; '
                                             'ssh-keygen asks the passphrase, the factory reads neither key nor passphrase')


def _publish_step(clone: Clone, baseline: Baseline) -> Step | None:
    """The pull request of the owner branch, when main is protected (ADR-0009); None when nothing goes that way."""
    desired = f"the files of the factory on main through a pull request of {OWNER_BRANCH} (ADR-0009)"
    if isinstance(baseline.publish, dict):
        number = baseline.publish["number"]
        return Step("publish", KEY, f"pull request #{number} is open", desired, waiting=True, authority=GITHUB,
                    work="merge the pull request", diagnosis=f"{shell.in_words(f'factory merge owner {number}')}, then {shell.in_words('git switch main')} "
                                                            f"and {shell.in_words('git pull')}")
    if clone.owner_ahead:
        if clone.remote_owner == clone.head_commit:
            return Step("publish", KEY, f"{OWNER_BRANCH} is on origin, without a pull request", desired, authority=CONFIRM,
                        work=f"open a pull request for {OWNER_BRANCH}", diagnosis="init opens it after your confirmation")
        return Step("publish", KEY, f"{OWNER_BRANCH} has {clone.owner_ahead} commits that origin lacks", desired, authority=CONFIRM,
                    work=f"push {OWNER_BRANCH} and open a pull request", diagnosis="init does both after your confirmation")
    to_commit = any(in_tree in (SAME, PRESENT) and on_main not in (SAME, PRESENT) for in_tree, on_main in clone.files.values())
    if baseline.protected is True and to_commit:
        return Step("publish", KEY, "not started", desired, waiting=True, work=f"push {OWNER_BRANCH} and open a pull request",
                    diagnosis="after the step commit")
    return None


def _records_step(clone: Clone) -> Step:
    desired = f"the orphan branch {RECORDS_BRANCH}, first commit signed with the recording key, local and on origin"
    if clone.remote_records == UNAVAILABLE:
        return Step("records-branch", KEY, "origin did not answer", desired, blocked=True,
                    diagnosis="the remote origin could not be asked for its branches")
    if clone.local_records and clone.remote_records:
        return Step("records-branch", KEY, "local and on origin", desired)
    if clone.local_records:
        return Step("records-branch", KEY, "local, not on origin", desired, work=f"push {RECORDS_BRANCH} to origin",
                    authority=CONFIRM, diagnosis=f"init runs git push origin {RECORDS_BRANCH} after your confirmation")
    if clone.remote_records:
        return Step("records-branch", KEY, "on origin, not local", desired, work=f"fetch {RECORDS_BRANCH}",
                    authority=NONE, diagnosis=f"init runs git fetch origin {RECORDS_BRANCH}:{RECORDS_BRANCH}")
    work = f"create {RECORDS_BRANCH} with the recording key, then push it"
    if clone.files.get(SIGNERS_PATH, (MISSING, MISSING))[1] != PRESENT:
        return Step("records-branch", KEY, "none", desired, work=work, waiting=True, authority=CONFIRM,
                    diagnosis=f"after {SIGNERS_PATH} is on main: the first commit is signed with the recording key of that list")
    return Step("records-branch", KEY, "none", desired, work=work, authority=CONFIRM,
                diagnosis="init creates the orphan branch after your confirmation; its first commit holds only README.md "
                          "and is signed with the recording key (8.1, step 4)")


def _rule_waits_for(clone: Clone, baseline: Baseline) -> str:
    """Why the rule of 7.1 cannot be set yet: the gate workflows must be on main and have run once (RC-010); empty if they have."""
    shipped = [path for path, (in_tree, on_main) in clone.files.items()
               if path not in (*OWN_FILES, README) and on_main != SAME]
    if shipped:
        return f"{len(shipped)} shipped files are not on main yet"
    if isinstance(baseline.runs, str):
        return f"whether the gate workflows have run could not be read ({baseline.runs})"
    return "; ".join(baseline.runs)


RUNS_HOW = ("the rule can name a check only after it has run once: open a pull request from any branch, add the label "
            f"factory-recheck to it: {shell.in_words('gh pr edit NUMBER --add-label factory-recheck')}, wait for both runs to end (red is "
            f"fine), then run {shell.in_words('factory init')} again")


def _github_steps(clone: Clone, baseline: Baseline) -> list[Step]:
    items = (("github protection main", baseline.protection, "the protection rule of main", "(7.1): pull request, the checks "
              "verify-trusted and approval-gate from GitHub Actions, up to date, administrators included, no force push, no deletion"),
             ("github ruleset factory-records", baseline.records_rules, "the ruleset of factory-records", "(7.2): no deletion, "
              "no force push, linear history"),
             ("github workflow permissions", baseline.permissions, "the permissions of workflows",
              "(7.3): read only; Actions may not approve pull requests"),
             ("github fork approval", baseline.fork_approval, "the approval of workflows from forks",
              "(7.3): needed for all outside collaborators"),
             ("github allowed actions", baseline.allowed_actions, "the allowed actions",
              "(7.3): a selection: those by GitHub and the ones the workflows name"),
             ("github secret scanning", baseline.secret_scanning, "secret scanning and push protection", "(7.3): both on"),
             ("github event policy", baseline.event_policy, "the event policy of Actions",
              "(7.3): one active policy per workflow with its events, actor the owner"),
             ("github signing key", baseline.signing_key, "the signing key of the owner",
              "(8.2): the key of the owner is an SSH signing key of the account"))
    steps = []
    for step_id, found, name, rule in items:
        desired = f"{name} {rule}"
        if isinstance(found, str):
            steps.append(Step(step_id, REMOTE, UNAVAILABLE, desired, blocked=True, diagnosis=found))
        elif not found:
            steps.append(Step(step_id, REMOTE, "as desired", desired))
        elif step_id == "github signing key":
            steps.append(Step(step_id, KEY, "; ".join(found), desired, work="add the public key of the owner as an SSH signing key "
                              "of the account", authority=GITHUB, diagnosis=shell.in_words('gh ssh-key add --type signing "<public key file>"') + "; "
                              "init never adds a key to an account"))
        elif step_id == "github protection main" and (waits := _rule_waits_for(clone, baseline)):
            steps.append(Step(step_id, REMOTE, "; ".join(found), desired, work=f"set {name}", waiting=True, authority=GITHUB,
                              diagnosis=f"waits: {waits}. {RUNS_HOW}"))
        else:
            steps.append(Step(step_id, REMOTE, "; ".join(found), desired, work=f"set {name}", authority=GITHUB,
                              diagnosis="init sets it after your confirmation, through your gh login; it never lowers a setting"))
    return steps


def _signing_step(clone: Clone, inputs: Inputs) -> Step:
    """The signing configuration of the clone, for the owner's own commits in the project (VR-016, finding 4).

    Set only when nothing of it is set: `gpg.format ssh` and `user.signingkey`
    the path of the `.pub` file of the human key. A setting that is set stays,
    whatever it is; init completes no half configuration.
    """
    desired = "gpg.format ssh and user.signingkey the public half of the human key, in the configuration of this clone"
    if clone.gpg_format or clone.signing_key:
        found = f"gpg.format {clone.gpg_format or 'not set'}, user.signingkey {clone.signing_key or 'not set'}"
        return Step("signing-config", CLONE, found, desired, diagnosis="as configured; init changes no setting that is set")
    if not inputs.human_key or not inputs.human_public_key:
        return Step("signing-config", CLONE, "not set", desired, blocked=True,
                    diagnosis="the public key file of the human key was not found (the path of the key, with .pub)")
    public = f"{os.path.abspath(inputs.human_key)}.pub"
    return Step("signing-config", CLONE, "not set", desired, work=f"set gpg.format ssh and user.signingkey {public}", authority=CONFIRM,
                diagnosis="init runs git config --local for both after your confirmation; it writes the path of the .pub file "
                          "and opens no key")


def steps_of(clone: Clone, baseline: Baseline, files: dict[str, bytes], reasons: dict[str, str],
             inputs: Inputs | None = None) -> list[Step]:
    """Every step of the plan but the check, in the order of the setup."""
    steps = _clone_steps(clone)
    if not clone.is_repository:
        return steps
    publish = _publish_step(clone, baseline)
    return (steps + _file_steps(clone, baseline, files, reasons) + [_commit_step(clone, baseline)]
            + ([publish] if publish else []) + [_records_step(clone)] + _github_steps(clone, baseline)
            + [_signing_step(clone, inputs or Inputs())])


def plan(folder: Path | str, github, inputs: Inputs, clock: Clock | None = None, repository: str | None = None) -> Plan:
    """The plan for a clone. Reads only. `github` is None when the clone names no repository on GitHub."""
    clone = observe_clone(folder, repository)
    if clone.is_repository and inputs.readme is not None:
        clone.files[README] = _standing(Path(clone.folder), README, None, clone.local_main is not None)
    now = calendar.timegm((clock or Clock()).now().utctimetuple())
    files, reasons = wanted_files(clone, inputs)
    baseline = unavailable("the clone names no repository on GitHub") if github is None else \
        observe_github(github, owner_key(clone.signers, inputs, now))
    steps = steps_of(clone, baseline, files, reasons, inputs)
    if clone.is_repository:
        steps.append(_check_step(clone, github, steps, clock))
    to_write = {step.id.removeprefix("file "): files[step.id.removeprefix("file ")] for step in steps if step.kind == FILE and step.open}
    to_stage = tuple(path for path, (in_tree, on_main) in clone.files.items()
                     if in_tree in (SAME, PRESENT) and on_main not in (SAME, PRESENT))
    return Plan(clone.repository, tuple(steps), to_write, to_stage)


def _check_step(clone: Clone, github, steps: list[Step], clock) -> Step:
    desired = "the check of github-and-ci.md 8.3 passes (factory doctor)"
    left = [step for step in steps if step.open or step.blocked or step.waiting]
    if left or clone.local_main is None:
        return Step("check", CHECK, f"not run: {len(left)} steps are open, waiting or blocked", desired, waiting=True,
                    diagnosis="runs when every step above is done")
    problems = check_project(clone.folder, github, clone.local_main, clock).problems
    if problems:
        return Step("check", CHECK, f"{len(problems)} problems: " + "; ".join(problems), desired, blocked=True,
                    diagnosis="what the check names is not met, or could not be verified")
    return Step("check", CHECK, "passed", desired)


# ------------------------------------------------------------- writing

def write_missing(folder: Path | str, files: dict[str, bytes], also_stage: tuple[str, ...] = ()) -> list[str]:
    """Write the files of the plan into the clone, each by itself, then stage them and `also_stage`. Returns the paths written.

    A file that exists is never replaced: the plan lists only missing ones, and
    a file that appeared in between is left alone. A file another program holds
    (PermissionError, as Windows raises it) stops the writing with the files
    before it in place and nothing staged: the next run continues from there,
    and `also_stage` names what the run before it wrote.
    """
    repo = Path(folder)
    written = []
    for path in sorted(files):
        target = repo / path
        if target.exists():
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        try:
            target.write_bytes(files[path])
        except PermissionError as exc:
            raise PermissionError(f"{path} could not be written: another program holds it ({exc.strerror or exc}); "
                                  f"{len(written)} files were written before it and stay") from None
        written.append(path)
    staging = [*written, *(path for path in also_stage if (repo / path).is_file() and path not in written)]
    if staging:
        staged = _git(repo, "add", "--", *staging)
        if staged.returncode != 0:
            raise RuntimeError(f"the written files could not be staged: {staged.stderr.decode('utf-8', errors='replace').strip()}")
    return written
