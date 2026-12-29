"""Setting up a project, and checking it before work and before a merge.

Specifications: docs/03-architecture/spec/github-and-ci.md, sections 7 and 8;
ADR-0005, point 6; ADR-0006, point 5. Requirements: SR-023, SR-040, SR-007.

What is here:

    project_files           the files a new project needs, as the version the factory ships
    create_records_branch   the orphan branch `factory-records`, signed with the recording key
    owner_problems          who the owner is (section 8.2, SR-023)
    check_project           the checks of section 8.3, before work and before a merge
    default_branch_problems the local default branch is the one of the remote
    write_rule_missing      the blocker `rule_missing`

The core changes no setting and signs nothing with a human key. It writes the
files of a project into a folder; the commit that adds them is signed by the
owner himself. The checks only read: the repository through Git, GitHub
through the interface `GitHub` with the owner's login.

Who the owner is does not depend on the content of the repository: the key of
role human on the list of signers must be an SSH signing key of the GitHub
account that owns the repository, as GitHub publishes it. An agent can write
a file that names an owner; it cannot add a key to the owner's account.
"""

from __future__ import annotations

import calendar
import os
import subprocess
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

from factory.adapters import Clock
from factory.merge_rule import GitHubError, keys_valid_now, parse_signers
from factory.programs import program
from factory.records import new_record_id
from factory.records_branch import FRAME_PATH, RECORDS_BRANCH, SIGNERS_PATH, RecordsBranch, WriteRefused
from factory.task_branch import listed_head

REQUIRED_CHECKS = ("verify-trusted", "approval-gate")
ACTIONS_APP_ID = 15368        # the app GitHub Actions, the only source the required checks may come from (section 7.1)
# Section 7.3: the workflows of a project and the only events that may start each.
EVENT_POLICY = {".github/workflows/verify-trusted.yml": ("pull_request_target",),
                ".github/workflows/approval-gate.yml": ("pull_request_target",),
                ".github/workflows/factory-agent.yml": ("workflow_dispatch",),
                ".github/workflows/factory-draft.yml": ("workflow_dispatch",),       # the drafting job (RC-013)
                ".github/workflows/public-view.yml": ("push", "schedule", "workflow_dispatch")}  # the public view (FR-194, RC-018)
RECORDS_RULES = {"deletion": "restrict deletions", "non_fast_forward": "block force pushes",
                 "required_linear_history": "require linear history"}
SHIPPED = Path(__file__).resolve().parent / "project_files"
RECORDS_README = b"Records of the AI Software Factory. Written only by the factory; never changed.\n"
_GOOD = 'Good "git" signature for '


@dataclass(frozen=True)
class SetupReport:
    """What the checks of section 8.3 found.

    `problems` refuse work and a merge. `notes` say what the API did not
    answer and the owner therefore confirms himself; they refuse nothing.
    """
    problems: tuple[str, ...] = ()
    notes: tuple[str, ...] = ()

    @property
    def passed(self) -> bool:
        return not self.problems


# ------------------------------------------------------------------- git

def _git(repo: Path | str, *args: str, stdin: bytes | None = None, env: dict[str, str] | None = None) -> subprocess.CompletedProcess:
    return subprocess.run([program("git"), "-C", str(repo), *args], input=stdin, env=dict(os.environ, LC_ALL="C", TZ="UTC", **(env or {})),
                          stdin=None if stdin is not None else subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE)


def _show(repo: Path | str, commit: str, path: str) -> bytes | None:
    shown = _git(repo, "show", f"{commit}:{path}")
    return shown.stdout if shown.returncode == 0 else None


# ----------------------------------------------------- files of a project

def shipped_files() -> dict[str, bytes]:
    """Path in a project -> content, for every file the factory ships to a project."""
    return {path.relative_to(SHIPPED).as_posix(): path.read_bytes()
            for path in sorted(SHIPPED.rglob("*")) if path.is_file() and "__pycache__" not in path.parts}


def project_files(project: str, human_public_key: str, recording_public_key: str, *, agent: str,
                  owner: str = "owner@role-human", recorder: str = "factory@role-factory",
                  confidentiality: str = "open") -> dict[str, bytes]:
    """The files a new project needs on its default branch (section 8.1, step 3): path -> content.

    The frame, the list of signers with the human key and the recording key,
    and every file the factory ships: the gate script, the script of the
    verification and the workflows. The keys are the public parts, as in a
    `.pub` file; a comment after the key is dropped. `agent` is the name of
    the adapter the project uses, as the registry of adapters knows it; the
    core has no default for it. Nothing is committed
    here: the commit that adds these files is signed by the owner.
    """
    if confidentiality == "local only":
        raise ValueError("the factory does not work on a project of the level 'local only' (SR-040)")
    lines = []
    for principal, key in ((owner, human_public_key), (recorder, recording_public_key)):
        parts = key.split()
        if len(parts) < 2:
            raise ValueError(f"the key of {principal} is not a public SSH key")
        lines.append(f"{principal} {parts[0]} {parts[1]}\n")
    if len({line.split()[2] for line in lines}) != 2:
        raise ValueError("the human key and the recording key must be two different keys")
    signers = "".join(lines).encode("utf-8")
    parse_signers(signers)                                # the same strict reading as every later check
    frame = {"schema": "factory/frame/1", "project": project, "owner": owner, "approvers": [owner],
             "confidentiality": confidentiality, "agent": agent}
    files = dict(shipped_files())
    files[FRAME_PATH] = yaml.safe_dump(frame, sort_keys=False).encode("utf-8")
    files[SIGNERS_PATH] = signers
    return files


def write_project_files(folder: Path | str, files: dict[str, bytes]) -> list[str]:
    """Write the files into a folder, byte for byte, and refuse to replace one that differs. Returns the paths written."""
    folder = Path(folder)
    different = [path for path, content in files.items() if (folder / path).is_file() and (folder / path).read_bytes() != content]
    if different:
        raise FileExistsError(f"these files exist with other content and are not replaced: {', '.join(sorted(different))}")
    for path, content in files.items():
        target = folder / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(content)
    return sorted(files)


def create_records_branch(repo_dir: Path | str, recording_key: Path | str, branch: str = RECORDS_BRANCH,
                          head_file: Path | str | None = None) -> str:
    """Create the records branch as an orphan branch whose first commit adds only `README.md` (section 8.1, step 4).

    The commit is signed with the recording key and shares no history with the
    default branch. No working tree is touched and nothing is pushed. Raises
    WriteRefused if the branch exists or the key is not the recording key of
    the list of signers. Returns the commit.
    """
    records = RecordsBranch(repo_dir, branch=branch, head_file=head_file)
    if _git(repo_dir, "rev-parse", "--verify", "--quiet", f"refs/heads/{branch}").returncode == 0:
        raise WriteRefused(f"the branch {branch} exists already")
    principal = records.principal_of(recording_key)
    if not principal.endswith("@role-factory"):
        raise WriteRefused(f"the records branch is started with the recording key, not with the key of {principal}")
    with tempfile.TemporaryDirectory(prefix="factory-records-") as tmp:
        index = {"GIT_INDEX_FILE": str(Path(tmp) / "index")}
        blob = _git(repo_dir, "hash-object", "-w", "--no-filters", "--stdin", stdin=RECORDS_README).stdout.decode().strip()
        _git(repo_dir, "update-index", "--add", "--cacheinfo", f"100644,{blob},README.md", env=index)
        tree = _git(repo_dir, "write-tree", env=index).stdout.decode().strip()
        identity = {"GIT_AUTHOR_NAME": principal, "GIT_AUTHOR_EMAIL": principal,
                    "GIT_COMMITTER_NAME": principal, "GIT_COMMITTER_EMAIL": principal}
        key = Path(os.path.abspath(recording_key))
        signed = subprocess.run([program("git"), "-C", str(repo_dir), "-c", "gpg.format=ssh", "-c", f"user.signingkey={key}",
                                 "commit-tree", "-S", "-m", "Start the records branch", tree],
                                env=dict(os.environ, LC_ALL="C", TZ="UTC", **identity), stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        if signed.returncode != 0 or not tree:
            raise WriteRefused(f"the first commit could not be signed: {signed.stderr.decode('utf-8', errors='replace').strip()}")
        commit = signed.stdout.decode().strip()
    created = _git(repo_dir, "update-ref", f"refs/heads/{branch}", commit, "0" * 40)
    if created.returncode != 0:
        raise WriteRefused(f"the branch {branch} could not be created: {created.stderr.decode('utf-8', errors='replace').strip()}")
    records.read_records()                                 # the new branch passes every check of a read
    return commit


# ------------------------------------------------------------------ owner

def owner_problems(repo_dir: Path | str, github, commit: str, now: int | None = None) -> list[str]:
    """Why the owner of the project is not established; empty if he is (section 8.2, SR-023).

    The list of signers must hold exactly one key of the owner, a principal of
    role human, that is valid at the time of the check `now` (the clock by
    default): a key retired with `valid-before` stays on the list (ADR-0008,
    point 1) and does not count. That key must be one of the SSH signing keys
    of the GitHub account that owns the repository. The commit that added the
    frame must verify as signed by the owner against the list as it is: a
    retired key still verifies a commit of before its limit.
    """
    frame_bytes, signers_bytes = _show(repo_dir, commit, FRAME_PATH), _show(repo_dir, commit, SIGNERS_PATH)
    if frame_bytes is None or signers_bytes is None:
        return [f"{FRAME_PATH} or {SIGNERS_PATH} is missing at the commit {commit}"]
    try:
        frame = yaml.safe_load(frame_bytes.decode("utf-8"))
        owner = frame["owner"]
        valid = keys_valid_now(signers_bytes, owner, int(time.time()) if now is None else now)
    except (yaml.YAMLError, UnicodeDecodeError, KeyError, TypeError, ValueError) as exc:
        return [f"the frame or the list of signers cannot be read: {exc}"]
    if not isinstance(owner, str) or not owner.endswith("@role-human") or len(valid) != 1:
        return [f"the list of signers does not hold exactly one key of the owner {owner} with the role human "
                "that is valid at the time of this check"]
    (_, key), = valid
    try:
        repository = github.repository()
        account = repository["owner"]["login"]
        published = {entry.get("key", "").split()[1] for entry in github.signing_keys(account) if len(entry.get("key", "").split()) >= 2}
    except (GitHubError, KeyError, TypeError) as exc:
        return [f"the SSH signing keys of the account that owns the repository could not be read: {exc}"]
    problems = []
    if key not in published:
        problems.append(f"the key of {owner} that is valid now is not an SSH signing key of the GitHub account {account}, "
                        "which owns the repository")

    added = _git(repo_dir, "log", "--diff-filter=A", "--format=%H", commit, "--", FRAME_PATH).stdout.decode().split()
    if not added:
        return problems + [f"no commit of the default branch added {FRAME_PATH}"]
    first = added[-1]
    with tempfile.TemporaryDirectory(prefix="factory-owner-") as tmp:
        signers_file = Path(tmp) / "allowed_signers"
        signers_file.write_bytes(signers_bytes)
        verified = _git(repo_dir, "-c", "gpg.format=ssh", "-c", f"gpg.ssh.allowedSignersFile={signers_file}",
                        "-c", "gpg.minTrustLevel=fully", "verify-commit", first)
    output = (verified.stderr + b"\n" + verified.stdout).decode("utf-8", errors="replace")
    signer = next((line.split(_GOOD, 1)[1].split()[0] for line in output.splitlines() if _GOOD in line), None)
    if verified.returncode != 0 or signer != owner:
        problems.append(f"the commit {first} that added the frame is not signed with the key of {owner}")
    return problems


# ---------------------------------------------------------------- checks

def protection_problems(github, default: str) -> list[str]:
    """Why the protection rule of the default branch is missing or incomplete (section 7.1)."""
    try:
        rule = github.branch_protection(default)
    except GitHubError as exc:
        return [f"the protection rule of {default} could not be read: {exc}"]
    return protection_rule_problems(rule, default)


def protection_rule_problems(rule: dict[str, Any] | None, default: str) -> list[str]:
    """Why a protection rule, as the API reports it, is not the one of section 7.1; None is no rule."""
    if rule is None:
        return [f"{default} has no protection rule"]
    problems = []
    status = rule.get("required_status_checks") or {}
    checks = {c.get("context"): c.get("app_id") for c in status.get("checks") or []}
    contexts = set(status.get("contexts") or []) | set(checks)
    for name in REQUIRED_CHECKS:
        if name not in contexts:
            problems.append(f"the protection rule of {default} does not require the check {name}")
        elif checks.get(name) != ACTIONS_APP_ID:
            problems.append(f"the protection rule of {default} does not bind the check {name} to the app GitHub Actions")
    if status.get("strict") is not True:
        problems.append(f"the protection rule of {default} does not require the branch to be up to date")
    if (rule.get("enforce_admins") or {}).get("enabled") is not True:
        problems.append(f"the protection rule of {default} does not hold for administrators (\"Do not allow bypassing the above settings\" is off)")
    reviews = rule.get("required_pull_request_reviews")
    if reviews is None:
        problems.append(f"the protection rule of {default} does not require a pull request")
    elif reviews.get("required_approving_review_count", 0) != 0:
        problems.append(f"the protection rule of {default} requires {reviews['required_approving_review_count']} reviews; "
                        "one account can give none")
    for field, meaning in (("allow_force_pushes", "allows a force push"), ("allow_deletions", "allows the deletion of the branch")):
        if (rule.get(field) or {}).get("enabled") is not False:
            problems.append(f"the protection rule of {default} {meaning}")
    return problems


def records_rules(github) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """The rules that apply to the records branch and, in full, the rulesets they come from. Raises GitHubError."""
    rules = github.branch_rules(RECORDS_BRANCH)
    return rules, [github.ruleset(number) for number in sorted({rule["ruleset_id"] for rule in rules if "ruleset_id" in rule})]


def records_rules_problems(github) -> list[str]:
    """Why the ruleset of the records branch is missing, incomplete or open to a bypass (section 7.2)."""
    try:
        rules, rulesets = records_rules(github)
    except GitHubError as exc:
        return [f"the rulesets of {RECORDS_BRANCH} could not be read: {exc}"]
    return rules_problems(rules) + bypass_problems(rulesets)


def rules_problems(rules: list[dict[str, Any]]) -> list[str]:
    """Why the rules that apply to the records branch lack one of section 7.2."""
    types = {rule.get("type") for rule in rules}
    return [f"no active ruleset of {RECORDS_BRANCH} has the rule \"{meaning}\"" for kind, meaning in RECORDS_RULES.items()
            if kind not in types]


def bypass_problems(rulesets: list[dict[str, Any]]) -> list[str]:
    """Why one of the rulesets, read in full, lets someone bypass it."""
    return [f"the ruleset {ruleset.get('name', ruleset.get('id'))} of {RECORDS_BRANCH} lets {len(ruleset['bypass_actors'])} actors bypass it"
            for ruleset in rulesets if ruleset.get("bypass_actors")]


FORK_POLICIES = ("first_time_contributors_new_to_github", "first_time_contributors", "all_external_contributors")  # weakest first


def fork_approval_problems(github) -> list[str]:
    """Why workflows from forks do not need approval for all outside collaborators (section 7.3)."""
    try:
        return fork_policy_problems(github.fork_pr_approval())
    except GitHubError as exc:
        return [f"the approval of workflows from forks could not be read: {exc}"]


def fork_policy_problems(policy: dict[str, Any]) -> list[str]:
    """Why the policy read is weaker than "all outside collaborators"."""
    found = policy.get("approval_policy")
    if found != FORK_POLICIES[-1]:
        return [f"workflows from forks need approval for {found!r}, not for all outside collaborators"]
    return []


def allowed_actions_problems(github) -> list[str]:
    """Why the allowed actions are not those of GitHub and the ones the workflows name (section 7.3)."""
    try:
        permissions = github.actions_permissions()
        selected = github.selected_actions() if permissions.get("allowed_actions") == "selected" else None
    except GitHubError as exc:
        return [f"the allowed actions could not be read: {exc}"]
    return actions_problems(permissions, selected)


def actions_problems(permissions: dict[str, Any], selected: dict[str, Any] | None) -> list[str]:
    """Why the permissions of Actions, and the selection if there is one, are not those of section 7.3."""
    if permissions.get("enabled") is False:
        return ["GitHub Actions is disabled for the repository"]
    if permissions.get("allowed_actions") != "selected" or selected is None:
        return [f"allowed actions are {permissions.get('allowed_actions')!r}, not a selection of those by GitHub and the ones the workflows name"]
    problems = []
    if selected.get("github_owned_allowed") is not True:
        problems.append("the actions of GitHub are not allowed; the workflows use them")
    if selected.get("verified_allowed"):
        problems.append("every action of a verified creator is allowed; only those by GitHub and the ones the workflows name should be")
    return problems


def permissions_problems(github) -> list[str]:
    """Why the default permissions of workflows are not those of section 7.3."""
    try:
        permissions = github.workflow_permissions()
    except GitHubError as exc:
        return [f"the default permissions of workflows could not be read: {exc}"]
    return workflow_permission_problems(permissions)


def workflow_permission_problems(permissions: dict[str, Any]) -> list[str]:
    """Why the default permissions of workflows, as the API reports them, are not those of section 7.3."""
    problems = []
    if permissions.get("default_workflow_permissions") != "read":
        problems.append("the default permissions of workflows are not read-only")
    if permissions.get("can_approve_pull_request_reviews") is not False:
        problems.append("GitHub Actions is allowed to create and approve pull requests")
    return problems


def secret_scanning_problems(repository: dict[str, Any]) -> list[str]:
    """Why secret scanning or push protection is off (section 7.3), from the answer for the repository."""
    security = repository.get("security_and_analysis") or {}
    name = repository.get("full_name", "the repository")
    return [f"{meaning} is not switched on for {name}"
            for field, meaning in (("secret_scanning", "secret scanning"), ("secret_scanning_push_protection", "push protection"))
            if (security.get(field) or {}).get("status") != "enabled"]


def shipped_problems(repo_dir: Path | str, default: str, commit: str) -> list[str]:
    """Why a file the factory ships is not on the default branch as shipped; compared by blob identifier."""
    problems = []
    for path, content in shipped_files().items():
        hashed = _git(repo_dir, "hash-object", "--no-filters", "--stdin", stdin=content)
        there = _git(repo_dir, "rev-parse", "--verify", "--quiet", f"{commit}:{path}")
        if there.returncode != 0:
            problems.append(f"{path} is not on {default}")
        elif there.stdout.strip() != hashed.stdout.strip():
            problems.append(f"{path} on {default} is not the version the factory ships")
    return problems


def event_policy_problems(github, owner_id: Any) -> list[str]:
    """Why the event policy of Actions is not the one of section 7.3; empty if it is.

    For every workflow of the table EVENT_POLICY there must be an active
    policy that names the workflow, allows exactly the events of its row and
    restricts the actor to the account `owner_id`, which owns the repository.
    Every active policy that names the workflow must do so: how GitHub
    combines two policies for one workflow is not known to the factory, so
    none of them may allow more. A policy that cannot be read, has another
    form than the one recorded on 27 Nov 2026, or selects workflows by a
    pattern or an exclusion is a failure, not a pass.
    """
    try:
        policies = github.event_policies()
    except GitHubError as exc:
        return [f"the event policy of Actions could not be read: {exc}"]
    return policies_problems(policies, owner_id)


def policies_problems(policies: list[dict[str, Any]], owner_id: Any) -> list[str]:
    """Why the policies of Actions, as the API reports them, are not the ones of section 7.3."""
    read: list[tuple[Any, str, list[str], set[str] | None, set[tuple[Any, Any]] | None]] = []
    problems: list[str] = []
    try:
        for policy in policies:
            if policy.get("target", "actions") != "actions":
                continue
            number, paths = policy["id"], policy["conditions"]["workflow_path"]
            include, exclude = list(paths["include"]), list(paths.get("exclude") or [])
            events = actors = None
            for rule in policy["rules"]:
                if rule["type"] == "restrict_action_events":
                    events = set(rule["parameters"]["allowed_events"])
                elif rule["type"] == "restrict_actions_actors":
                    actors = {(actor["type"], actor["id"]) for actor in rule["parameters"]["allowed_actors"]}
            if not all(isinstance(path, str) for path in include + exclude) or not isinstance(policy["enforcement"], str):
                raise TypeError("a workflow path or the enforcement is not text")
            if policy["enforcement"] == "active" and (exclude or any(c in path for path in include for c in "*?[~")):
                problems.append(f"the event policy {number} selects workflows by a pattern or an exclusion; "
                                "the factory judges only policies that name each workflow by its path")
            read.append((number, policy["enforcement"], include, events, actors))
    except (KeyError, TypeError, AttributeError) as exc:
        return [f"the event policy of Actions could not be read: its answer has another form than expected ({type(exc).__name__}: {exc})"]

    for workflow, expected in EVENT_POLICY.items():
        naming = [entry for entry in read if workflow in entry[2]]
        active = [entry for entry in naming if entry[1] == "active"]
        if not naming:
            problems.append(f"no event policy of Actions names {workflow}")
        elif not active:
            states = ", ".join(sorted({entry[1] for entry in naming}))
            problems.append(f"the event policy of Actions for {workflow} is not active (enforcement: {states})")
        for number, _, _, events, actors in active:
            allowed = " and ".join(expected)
            if events is None:
                problems.append(f"the event policy {number} does not restrict the events of {workflow}; section 7.3 allows only {allowed}")
            elif events != set(expected):
                problems.append(f"the event policy {number} allows {workflow} the events {', '.join(sorted(events)) or 'none'}; "
                                f"section 7.3 allows only {allowed}")
            if actors != {("User", owner_id)} or owner_id is None:
                problems.append(f"the event policy {number} does not restrict the actor for {workflow} to the account that owns the repository")
    return problems


def check_project(repo_dir: Path | str, github, commit: str | None = None, clock: Clock | None = None) -> SetupReport:
    """The checks of section 8.3, before work on a project starts and before every merge.

    `commit` is the head of the default branch whose files count; by default
    the local one. `clock` gives the time of the check, for the keys of the
    owner. Never raises for a failed check: what failed is in `problems`, in
    the order of the table of section 8.3.
    """
    problems: list[str] = []
    notes: list[str] = []
    try:
        repository = github.repository()
        default = repository["default_branch"]
    except (GitHubError, KeyError, TypeError) as exc:
        return SetupReport((f"the repository could not be read on GitHub: {exc}",))
    if commit is None:
        found = _git(repo_dir, "rev-parse", "--verify", "--quiet", f"refs/heads/{default}^{{commit}}")
        if found.returncode != 0:
            return SetupReport((f"the local repository has no branch {default}",))
        commit = found.stdout.decode().strip()

    problems += protection_problems(github, default)                                     # 7.1
    problems += records_rules_problems(github)                                           # 7.2
    problems += permissions_problems(github)                                             # 7.3, permissions
    problems += fork_approval_problems(github)                                           # 7.3, forks
    problems += allowed_actions_problems(github)                                         # 7.3, allowed actions
    problems += secret_scanning_problems(repository)                                     # 7.3, secrets
    problems += shipped_problems(repo_dir, default, commit)                              # shipped files
    now = calendar.timegm((clock or Clock()).now().utctimetuple())
    problems += owner_problems(repo_dir, github, commit, now)                            # 8.2

    frame_bytes = _show(repo_dir, commit, FRAME_PATH)                                    # SR-040
    try:
        level = yaml.safe_load(frame_bytes.decode("utf-8"))["confidentiality"] if frame_bytes else None
    except (yaml.YAMLError, UnicodeDecodeError, KeyError, TypeError):
        level = None
    if level == "open":
        pass
    elif level == "restricted":
        if repository.get("private") is not True:
            problems.append("the project is restricted, but its repository on GitHub is not private")
        try:
            plan = (github.account().get("plan") or {}).get("name")
            if plan in (None, "free"):
                problems.append(f"the project is restricted, and the plan of the owner ({plan or 'not reported'}) "
                                "has no protection rules for a private repository")
        except GitHubError as exc:
            problems.append(f"the plan of the owner could not be read: {exc}")
    else:
        problems.append(f"the frame has the confidentiality level {level!r}; the factory works on open and restricted projects")

    problems += event_policy_problems(github, (repository.get("owner") or {}).get("id"))  # 7.3, event policy
    return SetupReport(tuple(problems), tuple(notes))


def default_branch_problems(repo_dir: Path | str, remote: str, branch: str, env: dict[str, str] | None = None) -> list[str]:
    """Why the local default branch is not the one of the remote; empty if both are at the same commit.

    The core reads the artifacts of a project from the local default branch.
    If that branch is behind or ahead of the remote, it would work on files
    that are not the project's. A repository without this remote has nothing
    to compare and passes; a remote that does not answer does not. `env` is
    added to the environment of the call to the remote.
    """
    if _git(repo_dir, "remote", "get-url", remote).returncode != 0:
        return []
    local = _git(repo_dir, "rev-parse", "--verify", "--quiet", f"refs/heads/{branch}^{{commit}}")
    if local.returncode != 0:
        return [f"the local repository has no branch {branch}"]
    listed = _git(repo_dir, "ls-remote", remote, f"refs/heads/{branch}", env=env)
    if listed.returncode != 0:
        return [f"the branch {branch} of {remote} could not be read: {listed.stderr.decode('utf-8', errors='replace').strip()}"]
    there = listed_head(listed.stdout.decode("utf-8", errors="replace"), f"refs/heads/{branch}")
    here = local.stdout.decode().strip()
    if not there:
        return [f"{remote} has no branch {branch}"]
    if there != here:
        return [f"the local branch {branch} is at {here}, but {remote} has it at {there}; bring them together first"]
    return []


# --------------------------------------------------------------- blocker

def write_rule_missing(records: RecordsBranch, recording_key: Path | str, task: str, run: str, problems: tuple[str, ...] | list[str],
                       clock: Clock | None = None) -> str:
    """Write the blocker `rule_missing` for a task, or return the open one that exists for the same task and run.

    `run` is the identifier of the run, or "none" before a start. The text
    names every check that failed. Returns the identifier of the blocker.
    """
    found = records.read_records()
    decided = {r.data["blocker"] for r in found if r.kind == "decision"}
    for record in found:
        if (record.kind == "blocker" and record.data["reason"]["code"] == "rule_missing" and record.id not in decided
                and record.data["affects"] == {"task": task, "run": run}):
            return record.id
    now = (clock or Clock()).now()
    blocker = {
        "schema": "factory/blocker/1",
        "id": new_record_id("BLK", {r.id for r in found}, now),
        "created": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "by": "factory",
        "reason": {"code": "rule_missing", "text": "The project is not set up as the factory needs it: " + "; ".join(problems) + "."},
        "affects": {"task": task, "run": run},
        "event": {"kind": "rule_missing", "ref": "check of the project (github-and-ci.md, section 8.3)"},
    }
    with tempfile.TemporaryDirectory(prefix="factory-blocker-") as tmp:
        file = Path(tmp) / "blocker.yaml"
        file.write_bytes(yaml.safe_dump(blocker, sort_keys=False, allow_unicode=True).encode("utf-8"))
        records.write_record(file, f"blockers/{blocker['id']}.yaml", recording_key)
    return blocker["id"]


# ------------------------------------------- replacing shipped files (8.6)

def replacement_checks(repo_dir: Path | str, github, before: str, factory_repo: Path | str,
                       factory_commit: str) -> list[tuple[str, bool, str]]:
    """The check after the owner replaced shipped files by the exception of ADR-0008, point 5, step 5.

    `before` is the head of the default branch before the exception;
    `factory_commit` is the commit of the factory repository `factory_repo`
    the files were taken from. Returns one (check, holds, detail) per check,
    always all five, in the order of the decision record. Reads only: the
    local clone of the project, which must hold the head GitHub reports, the
    factory repository, and GitHub with reading calls.
    """
    shipped_prefix = "src/factory/project_files/"
    names = ("the default branch is exactly one commit ahead of the head before",
             "that commit is signed with a human key on the list of signers",
             "that commit changes only shipped files",
             "every shipped file equals the version of the named commit of the factory",
             "the protection rule of the default branch is complete")
    results: list[tuple[str, bool, str]] = []

    def protection() -> tuple[str, bool, str]:
        # the rule is complete again, with "Do not allow bypassing the above settings"
        problems = protection_problems(github, default)
        return names[4], not problems, "; ".join(problems)

    try:
        default = github.repository()["default_branch"]
        head = github.branch(default)["sha"]
    except (GitHubError, KeyError, TypeError) as exc:
        return [(name, False, f"not checked: the head of the default branch could not be read from GitHub: {exc}") for name in names]
    for commit, what in ((head, f"the head {head} of {default} on GitHub; fetch first"), (before, f"the head before, {before}")):
        if _git(repo_dir, "cat-file", "-e", f"{commit}^{{commit}}").returncode != 0:
            return [(name, False, f"not checked: the local repository does not hold {what}") for name in names[:4]] + [protection()]
    before = _git(repo_dir, "rev-parse", f"{before}^{{commit}}").stdout.decode().strip()

    # 1. exactly one commit, directly on top of the head before
    parents = _git(repo_dir, "rev-list", "--parents", "-1", head).stdout.decode().split()[1:]
    ahead = _git(repo_dir, "rev-list", "--count", f"{before}..{head}").stdout.decode().strip()
    behind = _git(repo_dir, "rev-list", "--count", f"{head}..{before}").stdout.decode().strip()
    one = parents == [before]
    results.append((names[0], one, "" if one else
                    f"{default} is at {head}: {ahead} commits ahead of {before} and {behind} behind, with the parents {parents or 'none'}"))

    # 2. signed with a human key of the list as it was before the exception
    signers_bytes = _show(repo_dir, before, SIGNERS_PATH)
    signer, detail = None, f"{SIGNERS_PATH} cannot be read at {before}"
    if signers_bytes is not None:
        try:
            parse_signers(signers_bytes)
            with tempfile.TemporaryDirectory(prefix="factory-shipped-") as tmp:
                signers_file = Path(tmp) / "allowed_signers"
                signers_file.write_bytes(signers_bytes)
                verified = _git(repo_dir, "-c", "gpg.format=ssh", "-c", f"gpg.ssh.allowedSignersFile={signers_file}",
                                "-c", "gpg.minTrustLevel=fully", "verify-commit", head)
            output = (verified.stderr + b"\n" + verified.stdout).decode("utf-8", errors="replace")
            if verified.returncode == 0:
                signer = next((line.split(_GOOD, 1)[1].split()[0] for line in output.splitlines() if _GOOD in line), None)
            detail = f"the commit {head} carries no good signature of a key on the list" if signer is None else \
                f"the commit {head} is signed by {signer}, which is not a human key"
        except ValueError as exc:
            detail = f"the list of signers at {before} cannot be read: {exc}"
    human = signer is not None and signer.endswith("@role-human")
    results.append((names[1], human, f"signed by {signer}" if human else detail))

    # 3. and 4. need the shipped files of the named commit of the factory
    listed = _git(factory_repo, "ls-tree", "-r", f"{factory_commit}^{{commit}}", "--", shipped_prefix.rstrip("/"))
    shipped: dict[str, str] = {}
    for line in listed.stdout.decode("utf-8", errors="replace").splitlines():
        meta, _, path = line.partition("\t")
        if path.startswith(shipped_prefix) and "__pycache__" not in path:
            shipped[path[len(shipped_prefix):]] = meta.split()[2]
    if listed.returncode != 0 or not shipped:
        why = f"the factory repository {factory_repo} holds no shipped files at the commit {factory_commit}"
        results += [(names[2], False, f"not checked: {why}"), (names[3], False, f"not checked: {why}")]
    else:
        changed = _git(repo_dir, "diff", "--no-renames", "--name-only", before, head).stdout.decode("utf-8", errors="replace").splitlines()
        other = sorted(path for path in changed if path not in shipped)
        only = one and not other
        results.append((names[2], only, f"{len(changed)} files changed" if only else
                        (f"it also changes {', '.join(other)}" if other else "not one commit on top of the head before")))
        differ = []
        for path, blob in sorted(shipped.items()):
            there = _git(repo_dir, "rev-parse", "--verify", "--quiet", f"{head}:{path}")
            if there.returncode != 0:
                differ.append(f"{path} is missing")
            elif there.stdout.decode().strip() != blob:
                differ.append(f"{path} differs")
        results.append((names[3], not differ, f"{len(shipped)} files" if not differ else "; ".join(differ)))

    results.append(protection())
    return results
