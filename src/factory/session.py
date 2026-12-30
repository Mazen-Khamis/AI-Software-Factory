"""A session: a key of its own that signs the approvals and the rejections of changes, under a signed policy (ADR-0013, RC-005).

Three things live here, and nothing of the command line or of GitHub:

    the policy      `.factory/policy.yaml` of the default branch with its detached signature,
                    made by the human with `ssh-keygen -Y sign` in the namespace `factory-policy`;
                    read at one commit, verified against the human approvers of that commit
    the key files   one ed25519 key pair without passphrase in the state folder of the
                    project, made at `session open` and deleted at `session close`
    the session     the grant on the records branch that names the public key, and the
                    checks the core makes before it signs with the key: time, count, no
                    end record, the policy of the grant is the policy of the default branch.
                    An approval and a rejection pass the same checks and count alike
                    (RC-005, O-8 as the human corrected it on 6 Dec 2026)

The human key is never touched here: the grant is written by the caller with the
key it holds. Nothing of the private session key is read into a variable of the
program; `ssh-keygen` and Git read the file.
"""

from __future__ import annotations

import hashlib
import subprocess
import tempfile
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import yaml

from factory import local_cache, shell
from factory.programs import program
from factory.records import form_problem
from factory.records_branch import ROLE_HUMAN, Record, role_of, session_principal

POLICY_PATH = ".factory/policy.yaml"
SIGNATURE_PATH = ".factory/policy.yaml.sig"
NAMESPACE = "factory-policy"              # the signature namespace of a policy file; commits are in "git"
LONGEST_HOURS, MOST_APPROVALS = 12, 50    # the bounds of every session, whatever the policy says (FR-171 as RC-020 rewords it)
DEFAULT_HOURS, DEFAULT_APPROVALS = 4, 10  # what a policy that sets no max_hours or no max_approvals means (FR-171, RC-020)
# The kinds a session signs under ADR-0022, (b), besides the change: each only if the policy lists it and the project.
SERVER_KINDS = ("states", "plan", "decision", "plan-control")
GATE_KNOWS_SESSIONS = "@role-session"     # the gate of a project must name the role before a session is opened
_TIME = "%Y-%m-%dT%H:%M:%SZ"


class PolicyInvalid(Exception):
    """The default branch holds no policy a session can be opened under."""


class SessionRefused(Exception):
    """A session key file exists, but no grant on the records branch names it."""


def _git(repo_dir: Path | str, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run([program("git"), "-C", str(repo_dir), *args], stdin=subprocess.DEVNULL, capture_output=True)


def _show(repo_dir: Path | str, commit: str, path: str) -> bytes | None:
    shown = _git(repo_dir, "show", f"{commit}:{path}")
    return shown.stdout if shown.returncode == 0 else None


def _epoch(stamp: str) -> int:
    return int(datetime.strptime(stamp, _TIME).replace(tzinfo=timezone.utc).timestamp())


def time_text(epoch: int) -> str:
    return datetime.fromtimestamp(epoch, timezone.utc).strftime(_TIME)


# ---------------------------------------------------------------- the policy

@dataclass(frozen=True)
class Policy:
    hash: str                 # sha256: of the bytes of the policy file
    signer: str               # the human approver whose signature verified
    tasks: Any                # "all" or a list of task identifiers
    max_hours: int
    max_approvals: int
    approves: tuple = ("change",)   # the kinds a session may sign: change, plan-change (RC-015) and the SERVER_KINDS (ADR-0022)
    plans: Any = None         # "all" or a list of plans whose routine changes a session may approve; None: no plan
    projects: Any = None      # "all" or a list of owner/name; None in a policy written before ADR-0022: every project
    budget_per_plan_usd: float | None = None   # the most a plan approved in a session may cost (ADR-0022, b)

    def allows_task(self, task: str) -> bool:
        return self.tasks == "all" or task in self.tasks

    def allows_plan(self, plan: str) -> bool:
        """Whether a session under this policy may approve routine changes of the plan (FR-171 as RC-015 rewords it)."""
        return "plan-change" in self.approves and self.names_plan(plan)

    def names_plan(self, plan: str) -> bool:
        return self.plans == "all" or plan in (self.plans or [])

    def allows_project(self, project: str | None) -> bool:
        return self.projects is None or self.projects == "all" or project in self.projects

    def refusals(self, kind: str, project: str | None, task: str | None = None, plan: str | None = None,
                 cost: float | None = None) -> list[str]:
        """Why this policy does not let a session sign a record of one of the SERVER_KINDS; empty if it does (SR-056).

        `cost` is the budget in US dollars of the plan an approval of a plan covers; None if the plan names none.
        """
        found = []
        if kind not in self.approves:
            found.append(f"the policy does not list {kind} in approves")
        if self.projects is None or not self.allows_project(project):
            found.append(f"the policy does not list the project {project} in projects")
        if task is not None and not self.allows_task(task):
            found.append(f"the policy does not allow a session to decide on {task}")
        if plan is not None and not self.names_plan(plan):
            found.append(f"the policy does not list the plan {plan} in plans")
        if kind == "plan" and (cost is None or self.budget_per_plan_usd is None or cost > self.budget_per_plan_usd):
            found.append(f"the budget of the plan ({'none' if cost is None else f'{cost:.2f} USD'}) is not within the budget per plan "
                         f"of the policy ({self.budget_per_plan_usd} USD)")
        return found


def policy_hash(content: bytes) -> str:
    return "sha256:" + hashlib.sha256(content).hexdigest()


def read_policy(repo_dir: Path | str, commit: str) -> Policy:
    """The policy of the default branch at `commit`, verified against the human approvers of that commit.

    Raises PolicyInvalid with the reason if there is none, it does not conform, or its signature does not verify.
    """
    content, signature = _show(repo_dir, commit, POLICY_PATH), _show(repo_dir, commit, SIGNATURE_PATH)
    if content is None:
        raise PolicyInvalid(f"{POLICY_PATH} does not exist at {commit}; no session can be opened without a policy")
    if signature is None:
        raise PolicyInvalid(f"{SIGNATURE_PATH} does not exist at {commit}; the policy is not signed")
    try:
        data = yaml.safe_load(content.decode("utf-8"))
    except (yaml.YAMLError, UnicodeDecodeError):
        raise PolicyInvalid(f"{POLICY_PATH} at {commit} is not valid YAML") from None
    problem = form_problem(data)
    if problem or data.get("schema") != "factory/policy/1":
        raise PolicyInvalid(f"{POLICY_PATH} at {commit} does not conform to factory/policy/1: {problem or 'wrong schema'}")
    signer = _policy_signer(repo_dir, commit, content, signature)
    session = data["session"]
    return Policy(policy_hash(content), signer, session["tasks"], session.get("max_hours", DEFAULT_HOURS),
                  session.get("max_approvals", DEFAULT_APPROVALS),
                  tuple(session["approves"]), session.get("plans"), session.get("projects"), session.get("budget_per_plan_usd"))


def _policy_signer(repo_dir: Path | str, commit: str, content: bytes, signature: bytes) -> str:
    """The human approver of the frame at `commit` whose key signed the policy in the namespace of policies."""
    signers, frame = _show(repo_dir, commit, ".factory/allowed_signers"), _show(repo_dir, commit, ".factory/frame.yaml")
    if signers is None or frame is None:
        raise PolicyInvalid(f"the list of signers or the frame does not exist at {commit}")
    approvers = [a for a in (yaml.safe_load(frame.decode("utf-8")) or {}).get("approvers", []) if role_of(a) == ROLE_HUMAN]
    with tempfile.TemporaryDirectory(prefix="factory-policy-") as tmp:
        signers_file, signature_file = Path(tmp) / "allowed_signers", Path(tmp) / "policy.sig"
        signers_file.write_bytes(signers)
        signature_file.write_bytes(signature)
        for approver in approvers:
            verified = subprocess.run([program("ssh-keygen"), "-Y", "verify", "-f", str(signers_file), "-I", approver,
                                       "-n", NAMESPACE, "-s", str(signature_file)], input=content, capture_output=True)
            if verified.returncode == 0:
                return approver
    raise PolicyInvalid(f"the signature of {POLICY_PATH} at {commit} verifies for no human approver of the frame "
                        f"in the namespace {NAMESPACE}")


def policy_clause(repo_dir: Path | str, commit: str, wanted_hash: str) -> dict[str, Any] | None:
    """The session clause of the policy at `commit`, if that file is the one `wanted_hash` names; None otherwise.

    Nothing is verified here: the hash is the one a signed grant names, and the
    file with that hash is the one the human signed when the session was opened.
    `projects` and `budget_per_plan_usd` are null for a policy of before ADR-0022, which has neither.
    """
    content = _show(repo_dir, commit, POLICY_PATH)
    if content is None or policy_hash(content) != wanted_hash:
        return None
    clause = yaml.safe_load(content.decode("utf-8"))["session"]
    return {"hash": wanted_hash, "tasks": clause["tasks"], "max_hours": clause.get("max_hours", DEFAULT_HOURS),
            "max_approvals": clause.get("max_approvals", DEFAULT_APPROVALS),
            "approves": clause["approves"], "plans": clause.get("plans"), "projects": clause.get("projects"),
            "budget_per_plan_usd": clause.get("budget_per_plan_usd")}


def gate_knows_sessions(repo_dir: Path | str, commit: str) -> bool:
    """Whether the gate script on the default branch at `commit` names the role of a session (ADR-0013, remaining risks)."""
    gate = _show(repo_dir, commit, ".factory/gate/approval_gate.py")
    return gate is not None and GATE_KNOWS_SESSIONS.encode("ascii") in gate


# -------------------------------------------------------------- the key files

def key_file(repo_dir: Path | str) -> Path:
    """Where the private session key of a project lies while a session is open: in the state folder of the user."""
    return local_cache.state_folder(repo_dir) / "session" / "key"


def public_key(key: Path) -> str:
    """Type and key of the public half, read from `<key>.pub`."""
    return " ".join(key.with_name(key.name + ".pub").read_text(encoding="utf-8").split()[:2])


def key_state(repo_dir: Path | str) -> str:
    """Whether a session key file lies in the state folder: part of what the command center derives its answers from."""
    return "session key" if key_file(repo_dir).is_file() else "no session key"


def make_key(repo_dir: Path | str) -> Path:
    """A new ed25519 key pair without passphrase and without comment, in the state folder. Raises OSError."""
    key = key_file(repo_dir)
    key.parent.mkdir(parents=True, exist_ok=True)
    made = subprocess.run([program("ssh-keygen"), "-q", "-t", "ed25519", "-N", "", "-C", "", "-f", str(key)],
                          stdin=subprocess.DEVNULL, capture_output=True, text=True)
    if made.returncode != 0:
        raise OSError(f"the session key could not be made: {made.stderr.strip()}")
    return key


def delete_key(repo_dir: Path | str, sleep=time.sleep) -> bool:
    """Delete both key files; True if one of them existed. A file Windows holds for a moment is tried again. Raises OSError."""
    key = key_file(repo_dir)
    existed = False
    for file in (key, key.with_name(key.name + ".pub")):
        existed = file.exists() or existed
        local_cache.remove(file, sleep)
    return existed


# ----------------------------------------------------------------- the session

@dataclass(frozen=True)
class OpenSession:
    """The grant of a session whose key file is on this machine, and the project (owner/name) it is used for, if known."""
    grant: Record
    key: Path
    project: str | None = None

    @property
    def id(self) -> str:
        return self.grant.id

    @property
    def principal(self) -> str:
        return session_principal(self.grant.id)

    @property
    def valid_until(self) -> int:
        return _epoch(self.grant.data["valid_until"])

    @property
    def max_approvals(self) -> int:
        return self.grant.data["max_approvals"]

    @property
    def policy_hash(self) -> str:
        return self.grant.data["policy"]

    @property
    def plans(self) -> list[str]:
        """The plans whose routine changes this session covers (RC-015, proposed); empty for a session of changes only."""
        return list(self.grant.data.get("plans", []))

    def decisions(self, records: list[Record]) -> list[Record]:
        """What counts toward the limit of this session, in the order of the branch: the approvals and the rejections it
        signed, its decisions on blockers, and the pauses and resumptions written in it (ADR-0022)."""
        return [r for r in records if r.kind in ("approval", "rejection", "decision", "plan-control") and r.data.get("session") == self.id]

    def end(self, records: list[Record]) -> Record | None:
        return next((r for r in records if r.kind == "session-end" and r.data["session"] == self.id), None)

    def over(self, records: list[Record], now: int) -> list[str]:
        """Why the session has ended: its end record, or its time; empty while it is open. The count ends nothing."""
        found = []
        if (end := self.end(records)) is not None:
            found.append(f"the session {self.id} ended with {end.id}")
        if now >= self.valid_until:
            found.append(f"the session {self.id} was valid until {self.grant.data['valid_until']}, which has passed")
        return found

    def problems(self, records: list[Record], now: int, policy: Policy | None = None, task: str | None = None,
                 plan: str | None = None) -> list[str]:
        """Why the session cannot approve or reject now; empty if it can. `policy` is the one of the default branch, if asked for.

        With `plan`, why it cannot approve a routine change of that plan by
        itself (grade 1, FR-183): the policy must allow `plan-change` for the
        plan and the grant must name it.
        """
        found = self.over(records, now)
        if len(self.decisions(records)) >= self.max_approvals:
            found.append(f"the session {self.id} has given its {self.max_approvals} decisions (approvals and rejections count alike)")
        if policy is not None and policy.hash != self.policy_hash:
            found.append(f"the policy of the default branch ({policy.hash}) is not the one the session was opened under "
                         f"({self.policy_hash})")
        if policy is not None and not policy.allows_project(self.project):
            found.append(f"the policy does not list the project {self.project} in projects")
        if policy is not None and task is not None and plan is None and "change" not in policy.approves:
            found.append("the policy does not list change in approves")
        if policy is not None and task is not None and not policy.allows_task(task):
            found.append(f"the policy does not allow a session to decide on {task}")
        if plan is not None and policy is not None and not policy.allows_plan(plan):
            found.append(f"the policy does not allow a session to approve changes of the plan {plan} by itself")
        if plan is not None and plan not in self.plans:
            found.append(f"the session {self.id} was not opened for the plan {plan}: it was opened before this plan was on the "
                         "default branch, or without it" + ("" if policy is not None and not policy.allows_plan(plan) else
                         "; stop the server and start it again with " + shell.in_words("factory serve --session")
                         + ": the new session covers the plan"))
        return found


def find_open(repo_dir: Path | str, records: list[Record]) -> OpenSession | None:
    """The session whose key file lies in the state folder, with its grant; None if no key file exists.

    Raises SessionRefused if a key file exists that no grant on the records branch names.
    """
    key = key_file(repo_dir)
    if not key.is_file():
        return None
    try:
        held = public_key(key)
    except OSError as exc:
        raise SessionRefused(f"the session key {key} cannot be read: {exc.strerror}") from None
    for grant in (r for r in records if r.kind == "grant"):
        if " ".join(grant.data["session_key"].split()[:2]) == held:
            return OpenSession(grant, key)
    raise SessionRefused(f"a session key lies in {key.parent}, but no grant on the records branch names it")


def policy_or_none(repo_dir: Path | str, commit: str) -> Policy | None:
    """The policy of the default branch at `commit`, or None if it holds no valid one."""
    try:
        return read_policy(repo_dir, commit)
    except PolicyInvalid:
        return None


def still_counts(approval: Record, records: list[Record], now: int, policy: Policy | None) -> bool:
    """Whether an approval of a change that counted when it was signed still does; one of the human key always.

    One of a session counts until the time of its grant, also after the end of the session if it lies before the end record
    (SR-047, RC-023), and only under the policy it names; `policy` is the one of the default branch. The rule for a merge
    decides; this only says whether a second approval is of use.
    """
    if "session" not in approval.data:
        return True
    session = OpenSession(next(r for r in records if r.kind == "grant" and r.id == approval.data["session"]), Path())
    before = records[:records.index(approval)]
    return not session.over(before, now) and policy is not None and policy.hash == approval.data["policy"]


def counts_until(approvals: list[Record], records: list[Record]) -> str | None:
    """Until when the approvals of a change count at most: the latest time of their grants; None with one of the human key."""
    if any("session" not in approval.data for approval in approvals):
        return None
    grants = {r.id: r.data["valid_until"] for r in records if r.kind == "grant"}
    return max((grants[approval.data["session"]] for approval in approvals), default=None)


def grant_record(grant_id: str, by: str, key: Path, policy: Policy, now: int, plans: list[str] = ()) -> dict[str, Any]:
    """The grant of a new session: valid until the policy's hours, within the bounds of ADR-0013 and ADR-0022; `plans` it may
    cover (RC-015)."""
    hours = min(policy.max_hours, LONGEST_HOURS)
    grant = {"schema": "factory/grant/1", "id": grant_id, "created": time_text(now), "by": by,
             "session_key": public_key(key), "policy": policy.hash, "valid_until": time_text(now + hours * 3600),
             "max_approvals": min(policy.max_approvals, MOST_APPROVALS)}
    if plans:
        grant["plans"] = list(plans)
    return grant


def end_record(end_id: str, session: OpenSession, records: list[Record], now: int) -> dict[str, Any]:
    return {"schema": "factory/session-end/1", "id": end_id, "created": time_text(now), "by": session.principal,
            "session": session.id, "approvals": len(session.decisions(records))}      # approvals and rejections alike
