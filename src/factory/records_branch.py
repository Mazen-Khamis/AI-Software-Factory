"""The records branch: write one signed record per commit, read and check all of them.

Decisions: ADR-0005 (two signing identities) and ADR-0006 (records branch).
Formats and paths: docs/03-architecture/spec/record-formats.md, sections 2, 3 and 6.

Basis of trust (SR-024)
    `.factory/allowed_signers` and `.factory/frame.yaml` are read from the commit
    at the head of the default branch with `git show <commit>:<path>`. They are
    never read from the working tree and never from another branch, so a key that
    an agent adds on its own branch has no role. The role of a key is the suffix
    of its principal: `@role-human` or `@role-factory`.

Who signs what (ADR-0005, point 2; ADR-0006, point 6)
    Approvals, rejections and decisions are signed with a key of the human role, and the
    principal must be an approver in the frame (SR-005, FR-023). Work orders, run
    records, evidence and blockers are signed with the recording key of the
    factory. The first commit of the branch adds only `README.md` and is signed
    with the recording key.

Session keys (ADR-0013, RC-005)
    A grant, signed with the human key, names the public key of a session. From
    the commit after the grant on, that key is a permitted signer with the
    principal `<grant id>@role-session`, in Git's namespace only: the list of
    signers of the default branch is extended by one line per grant that lies
    earlier on the branch. A session key signs four kinds of record and
    nothing else: the approval of a change, of a task's states or of a plan,
    the rejection of a change and the decision on a blocker, each of which
    names its session (the last three kinds since ADR-0022), and the end of its
    own session. Whether such a record counts (policy, time, count, no end
    record) is the rule for a merge, not a check of this module.

The human key (SR-006)
    This module has no configuration for the human key, and nothing in the
    factory stores its location. `write_record` signs a record whose field `by`
    names a human only with the key that the caller passes explicitly. That call
    is the command the owner runs himself, on his own machine. If the key has a
    passphrase, as ADR-0005 demands, `ssh-keygen` asks for it on the terminal;
    an automatic step has no terminal and no passphrase, and cannot sign. The
    public key is read from `<key>.pub`, so that looking up the role does not
    need the passphrase.

Invalid records (ADR-0006, point 3)
    If one commit of the branch fails a check, the records are invalid:
    `read_records` raises `RecordsInvalid` with the commit and the reason, and
    `write_record` and `push_records` write nothing. An invalid branch is
    reported, never recorded as a blocker on the same branch.

Retiring a key (github-and-ci.md, section 8.4)
    A key that is taken off the list of signers would make every record it
    signed invalid. A key is therefore never removed: its line gets the option
    `valid-before="<time in UTC>"`. Git verifies a signature at the committer
    time of its commit, so the records the key signed before that time stay
    valid, and nothing it signs later counts. The committer time is written by
    the signer, so a commit could be dated back. That is why the committer
    time of every commit of the branch must be later than that of its parent:
    a commit added today cannot carry a time before the head it is added to.
    A committer time may also lie at most FUTURE_TOLERANCE seconds after the
    UTC time of the check; otherwise a commit dated far ahead would let no
    honest record follow it. The writer dates a record at least one second
    after its parent; if that lies more than WRITE_AHEAD seconds after the
    present, it waits instead of dating the record forward (ADR-0008, point 2).
    Git is run with the time zone UTC, because it compares in local time.

Rollback (ADR-0006, point 4)
    The last head that was checked is kept in a small file outside the
    repository. A new head must descend from it. If the file is lost, the check
    starts again from the current head; no engineering knowledge is in the file
    (DR-042).
"""

from __future__ import annotations

import os
import re
import subprocess
import tempfile
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from factory import local_cache, records_facts, shell
from factory.records import RecordError, load_record, parse_record
from factory.programs import program

DEFAULT_BRANCH = "main"
# No hook and no monitor command of the clone runs when the records are read or written (issue #139): a folder that is not there.
_NO_PROGRAMS = ("-c", f"core.hooksPath={Path(__file__).with_name('no-hooks')}", "-c", "core.fsmonitor=false")
RECORDS_BRANCH = "factory-records"
SIGNERS_PATH = ".factory/allowed_signers"
FRAME_PATH = ".factory/frame.yaml"

ROLE_HUMAN = "human"
ROLE_FACTORY = "factory"
ROLE_SESSION = "session"
_ROLE_SUFFIX = {"@role-human": ROLE_HUMAN, "@role-factory": ROLE_FACTORY, "@role-session": ROLE_SESSION}

# kind of record (the middle part of the field `schema`) -> the roles whose key may sign it
ROLES_OF_KIND = {
    "approval": (ROLE_HUMAN, ROLE_SESSION),
    "rejection": (ROLE_HUMAN, ROLE_SESSION),
    "decision": (ROLE_HUMAN, ROLE_SESSION),          # ADR-0022: a decision on a blocker, in a session under the policy
    "grant": (ROLE_HUMAN,),
    "session-end": (ROLE_SESSION,),
    "workorder": (ROLE_FACTORY,),
    "run": (ROLE_FACTORY,),
    "evidence": (ROLE_FACTORY,),
    "blocker": (ROLE_FACTORY,),
    "plan-control": (ROLE_FACTORY,),                 # pause and resumption of a plan (RC-015, proposed)
    "role-run": (ROLE_FACTORY,),                     # a run of a role of the team, and its review (RC-016, proposed): the core
    "review": (ROLE_FACTORY,),                       # writes them with the recording key; a role holds no key
    "stop": (ROLE_FACTORY,),                         # why a plan or a run stopped (ADR-0024, proposed; application.stops)
}

EVIDENCE_FILES = ("bundle.jsonl", "evidence.yaml", "result.json", "trusted_root.jsonl")

_ID = r"\d{8}T\d{6}Z-[0-9a-f]{6}"
_PATHS = (
    ("approval", re.compile(rf"^approvals/states/(APR-{_ID})\.yaml$")),
    ("approval", re.compile(rf"^approvals/changes/([0-9a-f]{{40}})/(APR-{_ID})\.yaml$")),
    ("rejection", re.compile(rf"^rejections/changes/([0-9a-f]{{40}})/(REJ-{_ID})\.yaml$")),
    ("workorder", re.compile(rf"^workorders/(WO-{_ID})\.yaml$")),
    ("run", re.compile(rf"^runs/(RUN-{_ID})\.yaml$")),
    ("blocker", re.compile(rf"^blockers/(BLK-{_ID})\.yaml$")),
    ("decision", re.compile(rf"^decisions/(DEC-{_ID})\.yaml$")),
    ("grant", re.compile(rf"^sessions/(SES-{_ID})\.yaml$")),
    ("session-end", re.compile(rf"^sessions/ends/(END-{_ID})\.yaml$")),
    ("plan-control", re.compile(rf"^plan-controls/(PLC-{_ID})\.yaml$")),
    ("role-run", re.compile(rf"^role-runs/(RR-{_ID})\.yaml$")),
    ("review", re.compile(rf"^reviews/(REV-{_ID})\.yaml$")),
    ("stop", re.compile(rf"^stops/(STP-{_ID})\.yaml$")),
    ("evidence", re.compile(rf"^evidence/(EV-{_ID})/evidence\.yaml$")),
)
_KEY_TYPE = re.compile(r"^(ssh-|ecdsa-|sk-)")
# Options of a line of allowed_signers. A time must be whole and in UTC: without the Z, ssh-keygen reads local time.
_SIGNER_OPTION = re.compile(r'namespaces="[^",]*"|valid-(after|before)="\d{14}Z"')
_FILE_MODE = "100644"
# A committer time may lie at most this many seconds after the UTC time of the check (ADR-0008, point 2).
FUTURE_TOLERANCE = 600
# The writer dates no record further ahead of the present than this; it waits instead.
WRITE_AHEAD = 60
_ZERO = "0" * 40


class RecordsInvalid(Exception):
    """The records branch failed a check. Names the commit and the reason."""

    def __init__(self, commit: str, reason: str) -> None:
        self.commit = commit
        self.reason = reason
        super().__init__(f"records invalid at commit {commit or '(none)'}: {reason}")


class WriteRefused(Exception):
    """A record was not written. Nothing was changed."""


class HeadNotStored(OSError):
    """The last checked head could not be written to its file. It says nothing about the records."""


class PushFailed(Exception):
    """The records branch could not be pushed."""


class _GitError(Exception):
    pass


@dataclass(frozen=True)
class Record:
    """One valid record of the branch."""

    kind: str                 # approval, rejection, decision, workorder, run, evidence, blocker
    id: str
    path: str                 # path of the record file on the branch
    commit: str               # the commit that added it
    signer: str               # principal whose key signed that commit
    data: dict[str, Any]      # content of the record file
    files: tuple[str, ...] = field(default=())   # every file the commit added


@dataclass(frozen=True)
class _Trust:
    commit: str                       # head of the default branch
    signers_text: bytes               # allowed_signers at that commit
    principal_of_key: dict[str, str]  # base64 public key -> principal
    approvers: tuple[str, ...]


class _PassedChecks:
    """The commits of the records branch whose check passed, kept in the local cache between calls.

    A commit identifier is the hash of the commit: of the record it adds, of
    its parent and of its signature. The check of a commit depends on nothing
    else but the trusted basis: the allowed signers and the approvers of the
    frame. The cache is kept under the hash of that basis and is empty for any
    other, so a changed signers file or frame checks every commit again. Only
    a check that passed is added. The checks of the history as a whole
    (parents, times, identifiers used once) are made every time.
    """

    NAME = "passed-checks"

    def __init__(self, repo_dir: Path, trust: _Trust) -> None:
        self.repo_dir = repo_dir
        self.basis = local_cache.digest(trust.signers_text, "\n".join(trust.approvers))
        kept = local_cache.load(repo_dir, self.NAME)
        commits = kept.get("commits") if kept.get("basis") == self.basis else None
        self.commits: dict[str, Any] = {key: entry for key, entry in commits.items() if self._has_form(key, entry)} \
            if isinstance(commits, dict) else {}
        self.changed = False

    @staticmethod
    def _has_form(key: str, entry: Any) -> bool:
        """Whether an entry is one this class wrote: nothing for a first commit, else the record of just that commit."""
        commit, _, place = key.partition(":")
        if entry is None or place != "record":
            return entry is None and place == "first"
        return (isinstance(entry, dict) and set(entry) == {"kind", "id", "path", "commit", "signer", "data", "files"}
                and entry["commit"] == commit and isinstance(entry["data"], dict) and entry["data"].get("id") == entry["id"]
                and isinstance(entry["files"], list) and entry["path"] in entry["files"])

    @staticmethod
    def _key(commit: str, first: bool) -> str:
        return f"{commit}:{'first' if first else 'record'}"

    def has(self, commit: str, first: bool) -> bool:
        return self._key(commit, first) in self.commits

    def record(self, commit: str, first: bool) -> Record | None:
        kept = self.commits[self._key(commit, first)]
        return None if kept is None else Record(**{**kept, "files": tuple(kept["files"])})

    def add(self, commit: str, first: bool, record: Record | None) -> None:
        self.commits[self._key(commit, first)] = None if record is None else {
            "kind": record.kind, "id": record.id, "path": record.path, "commit": record.commit, "signer": record.signer,
            "data": record.data, "files": list(record.files)}
        self.changed = True

    def save(self) -> None:
        if self.changed:
            local_cache.store(self.repo_dir, self.NAME, {"basis": self.basis, "commits": self.commits})


def role_of(principal: str) -> str:
    """Role of a principal, from its suffix. Raises ValueError for any other principal."""
    for suffix, role in _ROLE_SUFFIX.items():
        if principal.endswith(suffix) and len(principal) > len(suffix):
            return role
    raise ValueError(f"principal {principal!r} ends with none of @role-human, @role-factory and @role-session")


def session_principal(grant_id: str) -> str:
    """The principal of the key a grant names."""
    return f"{grant_id}@role-session"


def with_sessions(trust: _Trust, records: list[Record]) -> _Trust:
    """The trust with one signer per grant among the records: the session key, in Git's namespace only (ADR-0013, point 3)."""
    lines, principal_of_key = [], dict(trust.principal_of_key)
    for grant in (r for r in records if r.kind == "grant"):
        key_type, key = grant.data["session_key"].split()[:2]
        principal = session_principal(grant.id)
        lines.append(f'{principal} namespaces="git" {key_type} {key}\n')
        principal_of_key[key] = principal
    return _Trust(trust.commit, trust.signers_text + "".join(lines).encode("utf-8"), principal_of_key, trust.approvers)


def default_head_file(repo_dir: Path | str) -> Path:
    """Where the last checked head is kept: outside the repository, per repository."""
    return local_cache.state_folder(repo_dir) / "records-head"


class RecordsBranch:
    """The records branch of one project repository."""

    def __init__(self, repo_dir: Path | str, *, default_branch: str = DEFAULT_BRANCH,
                 branch: str = RECORDS_BRANCH, head_file: Path | str | None = None,
                 clock=time.time, sleep=time.sleep, remember_checks: bool = False) -> None:
        self.repo_dir = Path(repo_dir)
        # Whether the check of a commit that passed is kept in the local cache and not made again (FR-148, proposed).
        # Only the reading commands ask for it; a command that writes a record checks every commit itself.
        self.remember_checks = remember_checks
        self._clock, self._sleep = clock, sleep       # the UTC time in seconds, and how to wait
        self.default_branch = default_branch
        self.branch = branch
        self.head_file = Path(head_file) if head_file else default_head_file(repo_dir)
        self.head_not_stored = ""              # after a read: why its head could not be stored, or empty

    # ----------------------------------------------------------------- git

    def _git(self, *args: str, env: dict[str, str] | None = None, stdin: bytes | None = None,
             interactive: bool = False) -> subprocess.CompletedProcess:
        # UTC: Git compares the time of a commit with valid-before of a signer in the local time zone.
        full_env = dict(os.environ, LC_ALL="C", TZ="UTC", **(env or {}))
        if interactive:
            # ssh-keygen may ask for a passphrase on the terminal: do not take stdin away.
            return subprocess.run([program("git"), "-C", str(self.repo_dir), *_NO_PROGRAMS, *args], env=full_env,
                                  stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        return subprocess.run([program("git"), "-C", str(self.repo_dir), *_NO_PROGRAMS, *args], env=full_env, input=stdin,
                              stdin=None if stdin is not None else subprocess.DEVNULL,
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE)

    def _out(self, *args: str, **kwargs) -> str:
        result = self._git(*args, **kwargs)
        if result.returncode != 0:
            raise _GitError(f"git {' '.join(args)}: {_text(result.stderr) or 'failed'}")
        return result.stdout.decode("utf-8", errors="replace").strip()

    def _commit_of(self, ref: str) -> str | None:
        result = self._git("rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}")
        return result.stdout.decode().strip() if result.returncode == 0 else None

    def _show(self, commit: str, path: str) -> bytes:
        result = self._git("show", f"{commit}:{path}")
        if result.returncode != 0:
            raise _GitError(f"{path} cannot be read at commit {commit}")
        return result.stdout

    # --------------------------------------------------------------- trust

    def _trust(self) -> _Trust:
        """The trusted basis, from the head of the default branch only."""
        commit = self._commit_of(f"refs/heads/{self.default_branch}")
        if commit is None:
            raise RecordsInvalid("", f"the default branch {self.default_branch} does not exist")
        try:
            signers_text = self._show(commit, SIGNERS_PATH)
            frame_bytes = self._show(commit, FRAME_PATH)
        except _GitError as exc:
            raise RecordsInvalid(commit, f"basis of trust on {self.default_branch}: {exc}") from None
        try:
            principal_of_key = _parse_signers(signers_text)
        except ValueError as exc:
            raise RecordsInvalid(commit, f"{SIGNERS_PATH} on {self.default_branch}: {exc}") from None
        try:
            frame = parse_record(frame_bytes, "frame.yaml")
        except RecordError as exc:
            raise RecordsInvalid(commit, f"{FRAME_PATH} on {self.default_branch}: {exc.reason}") from None
        if frame.get("schema") != "factory/frame/1":
            raise RecordsInvalid(commit, f"{FRAME_PATH} on {self.default_branch} is not a frame")
        return _Trust(commit, signers_text, principal_of_key, tuple(frame["approvers"]))

    # ------------------------------------------------------------- reading

    def read_records(self) -> list[Record]:
        """Check the whole branch and return its records, oldest first.

        Raises RecordsInvalid, with the commit and the reason, and nothing else.
        """
        try:
            head = self._head_to_read()
            records = self._check_history(head, self._trust())
        except RecordsInvalid:
            raise
        except (_GitError, OSError) as exc:
            raise RecordsInvalid("", f"the records could not be checked: {exc}") from None
        # The branch passed every check. A head that cannot be stored says nothing about the records: the read
        # answers, the next read compares with the head stored before, and `write_record` refuses to go on.
        self.head_not_stored = ""
        try:
            self._store_head(head)
        except HeadNotStored as exc:
            self.head_not_stored = str(exc)
        return records

    def _check_history(self, head: str, trust: _Trust) -> list[Record]:
        """Check every commit up to `head`, oldest first, and return the records. The first bad commit is the one refused.

        What Git says about the commits is gathered for all of them at once; the commits are judged here one after the
        other, each against the signers that were permitted when it was made.
        """
        commits, broken = self._commits_in_order(head)
        records: list[Record] = []
        seen: dict[str, str] = {}
        passed = _PassedChecks(self.repo_dir, trust) if self.remember_checks else None
        with tempfile.TemporaryDirectory(prefix="factory-signers-") as tmp, records_facts.Verifiers() as threads:
            facts = self._gather(commits, passed, trust, Path(tmp), threads)
            signers_file, signers_text = Path(tmp) / "allowed_signers", trust.signers_text
            signers_file.write_bytes(signers_text)
            for index, commit in enumerate(commits):
                first = index == 0
                if passed is not None and passed.has(commit, first):
                    record = passed.record(commit, first)
                else:
                    record = self._check_commit(commit, first=first, trust=trust, signers_file=signers_file,
                                                facts=facts.of(commit, signers_text))
                    if passed is not None:
                        passed.add(commit, first, record)           # reached only when the check passed
                if record is None:
                    continue
                if record.id in seen:
                    raise RecordsInvalid(commit, f"the identifier {record.id} was already used in commit {seen[record.id]}")
                seen[record.id] = commit
                records.append(record)
                if record.kind == "grant":                          # from here on the session key is a permitted signer
                    signers_text = with_sessions(trust, records).signers_text
                    signers_file.write_bytes(signers_text)
        if broken is not None:
            raise broken
        if passed is not None:
            passed.save()
        return records

    def _commits_in_order(self, head: str) -> tuple[list[str], RecordsInvalid | None]:
        """The commits up to `head`, oldest first, as far as their parents and times are in order; and what is wrong with the next."""
        commits: list[str] = []
        times: dict[str, int] = {}
        now = int(self._clock())
        for line in self._out("rev-list", "--topo-order", "--reverse", "--parents", "--timestamp", head).splitlines():
            stamp, commit, *parents = line.split()
            times[commit] = int(stamp)
            if not commits and parents:
                return commits, RecordsInvalid(commit, "the first commit of the branch must have no parent")
            if commits and len(parents) != 1:
                return commits, RecordsInvalid(commit, f"has {len(parents)} parents; every commit must have exactly one")
            if parents and parents[0] in times and times[commit] <= times[parents[0]]:
                return commits, RecordsInvalid(commit, f"its committer time {times[commit]} is not later than that of its parent "
                                                       f"({times[parents[0]]}); the times of the records branch must only increase")
            if times[commit] > now + FUTURE_TOLERANCE:
                return commits, RecordsInvalid(commit, f"its committer time {times[commit]} lies in the future, more than "
                                                       f"{FUTURE_TOLERANCE} seconds after the time of this check ({now})")
            commits.append(commit)
        return commits, None

    def _gather(self, commits: list[str], passed: _PassedChecks | None, trust: _Trust, folder: Path,
                threads: records_facts.Verifiers) -> records_facts.Facts:
        """What Git says about the commits that are not checked yet, for all of them at once (issue #141).

        A grant extends the list of signers for the commits after it, and is not checked itself at this point. That is no
        gap: `_check_history` takes a signature from here only if its own list, made from checked grants, is the same.
        """
        unchecked = {commit for index, commit in enumerate(commits) if passed is None or not passed.has(commit, index == 0)}
        if not unchecked:
            return records_facts.Facts()
        facts = records_facts.Facts(records_facts.read_changes(self._git, [commit for commit in commits if commit in unchecked]))
        added = {commit: list(records_facts.added_files(changes)) for commit, changes in facts.changes.items()}
        facts.contents = records_facts.read_contents(self._git, [
            blob for files in added.values() for _, blob, status, path in files if status == "A" and path.endswith(".yaml")])
        signers_text, grants, commits_of = trust.signers_text, [], {}
        for index, commit in enumerate(commits):
            if commit in unchecked:
                commits_of.setdefault(signers_text, []).append(commit)
                grant = _grant_added(commit, added.get(commit, []), facts.contents)
            else:
                grant = passed.record(commit, index == 0)
            if grant is not None and grant.kind == "grant":
                grants.append(grant)
                signers_text = with_sessions(trust, grants).signers_text
        facts.signers = records_facts.read_signers(self._git, commits_of, folder, threads)
        return facts

    def _check_commit(self, commit: str, *, first: bool, trust: _Trust, signers_file: Path,
                      facts: records_facts.CommitFacts = records_facts.CommitFacts()) -> Record | None:
        """Check one commit: only added files, one record, signature, role. What `facts` does not hold is asked of Git."""
        changes = facts.changes
        if changes is None:
            raw = self._git(*records_facts.DIFF_WORDS, commit)
            if raw.returncode != 0:
                raise RecordsInvalid(commit, f"its changes cannot be read: {_text(raw.stderr)}")
            changes = raw.stdout
        added, blob_of = [], {}
        for new_mode, blob, status, path in records_facts.added_files(changes):
            if status != "A":
                raise RecordsInvalid(commit, f"changes {path} (status {status}); a commit may only add files")
            if new_mode != _FILE_MODE:
                raise RecordsInvalid(commit, f"adds {path} with mode {new_mode}; only regular files ({_FILE_MODE}) are allowed")
            added.append(path)
            blob_of[path] = blob
        if not added:
            raise RecordsInvalid(commit, "adds no file")

        principal = facts.signer or self._signer(commit, signers_file)
        try:
            role = role_of(principal)
        except ValueError as exc:
            raise RecordsInvalid(commit, str(exc)) from None

        if first:
            if added != ["README.md"]:
                raise RecordsInvalid(commit, "the first commit of the branch must add only README.md")
            if role != ROLE_FACTORY:
                raise RecordsInvalid(commit, f"the first commit must be signed with the recording key, not by {principal}")
            return None

        kind, record_path = _record_of(commit, added)
        try:
            content = facts.contents.get(blob_of[record_path])
            data = parse_record(self._show(commit, record_path) if content is None else content, Path(record_path).name)
        except RecordError as exc:
            raise RecordsInvalid(commit, f"{record_path}: {exc.reason}") from None
        except _GitError as exc:
            raise RecordsInvalid(commit, str(exc)) from None
        problem = _path_problem(kind, record_path, data)
        if problem:
            raise RecordsInvalid(commit, f"{record_path}: {problem}")

        if role not in ROLES_OF_KIND[kind]:
            raise RecordsInvalid(
                commit, f"{record_path}: a record of kind {kind} must be signed with a key of role "
                        f"{' or '.join(ROLES_OF_KIND[kind])}, but the commit is signed by {principal}")
        if role == ROLE_FACTORY:
            if data["by"] != "factory":
                raise RecordsInvalid(commit, f"{record_path}: field 'by' is {data['by']}, but the commit is signed with the recording key")
        elif data["by"] != principal:
            raise RecordsInvalid(commit, f"{record_path}: field 'by' is {data['by']}, but the commit is signed by {principal}")
        elif role == ROLE_HUMAN and principal not in trust.approvers:
            raise RecordsInvalid(commit, f"{record_path}: {principal} is not an approver in the frame of the project")
        elif role == ROLE_SESSION and (problem := _session_problem(kind, principal, data)):
            raise RecordsInvalid(commit, f"{record_path}: {problem}")
        return Record(kind, data["id"], record_path, commit, principal, data, tuple(sorted(added)))

    def _signer(self, commit: str, signers_file: Path) -> str:
        """Principal of the good signature of a commit, checked against the trusted signers only."""
        result = self._git(*records_facts.verify_words(signers_file), commit)
        output = _text(result.stderr + b"\n" + result.stdout)
        match = records_facts.GOOD_SIGNATURE.search(output)
        if result.returncode != 0 or not match:
            detail = output.splitlines()[0] if output else "the commit is not signed"
            raise RecordsInvalid(commit, f"has no good signature of a permitted signer: {detail}")
        return match.group(1)

    # ------------------------------------------------------------ rollback

    def _head_to_read(self) -> str:
        """The head of the branch, which must descend from the head checked last (ADR-0006, point 4).

        Another process may be writing: it moves the branch and then stores its head. So the stored head is read first, and
        two heads that do not fit are both read again after a moment. A branch that was set back stays so and is refused.
        """
        for wait in (*local_cache.REPLACE_WAITS, None):
            stored = self._stored_head()
            head = self._commit_of(f"refs/heads/{self.branch}")
            if head is None:
                raise RecordsInvalid("", f"the branch {self.branch} does not exist")
            if stored in (None, head) or self._git("merge-base", "--is-ancestor", stored, head).returncode == 0:
                return head
            if wait is not None:
                self._sleep(wait)
        raise RecordsInvalid(head, f"the branch does not descend from the last checked head {stored}; it was set back or replaced")

    def _stored_head(self) -> str | None:
        try:
            stored = local_cache.read_text(self.head_file, encoding="ascii", sleep=self._sleep).strip()
        except FileNotFoundError:
            return None   # lost or never written: start again from the current head (DR-042)
        if not re.fullmatch(r"[0-9a-f]{40,64}", stored):
            raise RecordsInvalid("", f"the stored head in {self.head_file} is not a commit identifier")
        return stored

    def _store_head(self, head: str) -> None:
        """Keep the head as the reference point of the next read (ADR-0006, point 4). Raises HeadNotStored."""
        try:
            local_cache.write_in_one_step(self.head_file, head + "\n", encoding="ascii", sleep=self._sleep)
        except OSError as exc:
            raise HeadNotStored(f"the last checked head could not be stored in {self.head_file}: {exc}") from None

    # ------------------------------------------------------------- writing

    def write_record(self, record: Path | str, path: str, signing_key: Path | str) -> str:
        """Add one record to the branch in one signed commit and return the commit.

        `record` is the file of the record, or for evidence the folder with its
        four files. `path` is where it goes on the branch: the file, or for
        evidence the folder `evidence/EV-…`. `signing_key` is the private key
        file; its role must match the field `by` of the record.

        Raises RecordsInvalid if the branch is invalid, RecordError if the record
        does not conform to its format, and WriteRefused for every other reason.
        In each case nothing is written.
        """
        signing_key = _absolute(signing_key)
        existing = self.read_records()                     # item: check the whole branch first
        if self.head_not_stored:
            raise WriteRefused(f"{self.head_not_stored}; no record is written without that reference point")
        head = self._out("rev-parse", f"refs/heads/{self.branch}")
        trust = with_sessions(self._trust(), existing)
        files, kind, data, record_path = _files_to_write(Path(record), path)
        files = {target: shell.plain(content.decode('latin-1')).encode('latin-1') for target, content in files.items()}

        if data["id"] in {r.id for r in existing}:
            raise WriteRefused(f"the identifier {data['id']} already exists on the branch")
        for target in files:
            if self._git("cat-file", "-e", f"{head}:{target}").returncode == 0:
                raise WriteRefused(f"{target} already exists on the branch; a record is never overwritten")

        principal = self._principal_of_key(Path(signing_key), trust)
        role = role_of(principal)
        by = data["by"]
        if ROLES_OF_KIND[kind] == (ROLE_FACTORY,):
            if role != ROLE_FACTORY:
                raise WriteRefused(f"a record with by: factory must be signed with the recording key, not with the key of {principal}")
        elif role == ROLE_FACTORY:
            raise WriteRefused(f"a record by {by} must be signed with the human key of {by}, not with the recording key")
        elif role not in ROLES_OF_KIND[kind]:
            raise WriteRefused(f"a record of kind {kind} is signed with a key of role {' or '.join(ROLES_OF_KIND[kind])}, "
                               f"not with the key of {principal}")
        elif principal != by:
            raise WriteRefused(f"the record is by {by}, but the key belongs to {principal}")
        elif role == ROLE_HUMAN and principal not in trust.approvers:
            raise WriteRefused(f"{principal} is not an approver in the frame of the project")
        elif role == ROLE_SESSION and (problem := _session_problem(kind, principal, data)):
            raise WriteRefused(problem)

        commit = self._append(head, files, f"Add {kind} {data['id']}", principal, Path(signing_key), trust)
        self._move_branch(commit, head)
        self._store_head(commit)
        return commit

    def principal_of(self, signing_key: Path | str) -> str:
        """The principal a key has on the list of signers of the default branch. Raises WriteRefused if it has none.

        Reads only the public key, so that no passphrase is asked for.
        """
        return self._principal_of_key(_absolute(signing_key), self._trust())

    def _principal_of_key(self, key: Path, trust: _Trust) -> str:
        public_file = key.with_name(key.name + ".pub")
        try:
            if public_file.is_file():
                public = public_file.read_text(encoding="utf-8")
            else:
                done = subprocess.run([program("ssh-keygen"), "-y", "-f", str(key)], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
                if done.returncode != 0:
                    raise WriteRefused(f"the public key of {key} cannot be read: {_text(done.stderr)}")
                public = done.stdout.decode("utf-8", errors="replace")
        except OSError as exc:
            raise WriteRefused(f"the signing key {key} cannot be read: {exc.strerror}") from None
        parts = public.split()
        if len(parts) < 2 or not _KEY_TYPE.match(parts[0]):
            raise WriteRefused(f"{public_file} does not hold a public SSH key")
        principal = trust.principal_of_key.get(parts[1])
        if principal is None:
            raise WriteRefused(f"the signing key is not in {SIGNERS_PATH} of the default branch")
        return principal

    def _append(self, parent: str, files: dict[str, bytes], message: str, principal: str,
                key: Path, trust: _Trust) -> str:
        """Create a signed commit on top of `parent` that adds `files`, without touching a working tree.

        The commit object is checked like every commit that is read, before any
        reference points to it. Returns the commit; moves no reference.
        """
        with tempfile.TemporaryDirectory(prefix="factory-write-") as tmp:
            index = {"GIT_INDEX_FILE": str(Path(tmp) / "index")}
            try:
                self._out("read-tree", parent, env=index)
                for target, content in files.items():
                    blob = self._out("hash-object", "-w", "--no-filters", "--stdin", stdin=content)
                    self._out("update-index", "--add", "--cacheinfo", f"{_FILE_MODE},{blob},{target}", env=index)
                tree = self._out("write-tree", env=index)
            except _GitError as exc:
                raise WriteRefused(str(exc)) from None
            identity = {"GIT_AUTHOR_NAME": principal, "GIT_AUTHOR_EMAIL": principal,
                        "GIT_COMMITTER_NAME": principal, "GIT_COMMITTER_EMAIL": principal}
            # The committer time must be later than that of the parent, also for two records within one second.
            try:
                after_parent = int(self._out("log", "-1", "--format=%ct", parent)) + 1
            except (_GitError, ValueError) as exc:
                raise WriteRefused(f"the time of the head of the branch cannot be read: {exc}") from None
            # Never date a record forward: wait until one second after the parent is close to the present.
            # The parent was just checked, so it lies at most FUTURE_TOLERANCE ahead and the wait is bounded.
            while after_parent - self._clock() > WRITE_AHEAD:
                self._sleep(after_parent - self._clock() - WRITE_AHEAD)
            moment = max(int(self._clock()), after_parent)
            identity["GIT_AUTHOR_DATE"] = identity["GIT_COMMITTER_DATE"] = f"{moment} +0000"
            signed = self._git("-c", "gpg.format=ssh", "-c", f"user.signingkey={key}",
                               "commit-tree", "-S", "-p", parent, "-m", message, tree,
                               env=identity, interactive=True)
            if signed.returncode != 0:
                raise WriteRefused(f"the commit could not be signed: {_text(signed.stderr)}")
            commit = signed.stdout.decode().strip()
            signers_file = Path(tmp) / "allowed_signers"
            signers_file.write_bytes(trust.signers_text)
            try:
                self._check_commit(commit, first=False, trust=trust, signers_file=signers_file)
            except RecordsInvalid as exc:
                raise WriteRefused(f"the new commit would make the records invalid: {exc.reason}") from None
            return commit

    def _move_branch(self, new: str, old: str) -> None:
        moved = self._git("update-ref", f"refs/heads/{self.branch}", new, old)
        if moved.returncode != 0:
            raise WriteRefused(f"the branch {self.branch} changed while the record was written: {_text(moved.stderr)}")

    # ------------------------------------------------------------- pushing

    def push_records(self, remote: str, signing_key: Path | str | None = None) -> str:
        """Push the records branch and return its head.

        If the remote has moved, its branch is fetched and checked like every
        read, the commits that exist only here are created again on top of it,
        newly signed with `signing_key`, and the push is tried once more.
        Raises RecordsInvalid if the local or the fetched branch is invalid, and
        PushFailed with the reason for everything else.
        """
        self.read_records()
        head = self._out("rev-parse", f"refs/heads/{self.branch}")
        refspec = f"refs/heads/{self.branch}:refs/heads/{self.branch}"
        tracking = f"refs/remotes/{remote}/{self.branch}"
        first = self._git("push", remote, refspec)
        if first.returncode == 0:
            self._git("update-ref", tracking, head)
            return head

        seen_before = self._commit_of(tracking)
        fetched = self._git("fetch", "--no-tags", remote, f"refs/heads/{self.branch}")
        remote_head = self._commit_of("FETCH_HEAD") if fetched.returncode == 0 else None
        if remote_head is None:
            raise PushFailed(f"push refused, and the branch could not be fetched: {_text(first.stderr)} / {_text(fetched.stderr)}")
        if self._git("merge-base", "--is-ancestor", remote_head, head).returncode == 0:
            raise PushFailed(f"push refused although the remote has not moved: {_text(first.stderr)}")
        if seen_before and self._git("merge-base", "--is-ancestor", seen_before, remote_head).returncode != 0:
            raise RecordsInvalid(remote_head, f"the branch on {remote} does not descend from its last known head {seen_before}; it was set back or replaced")
        base = self._git("merge-base", head, remote_head)
        if base.returncode != 0:
            raise RecordsInvalid(remote_head, f"the branch on {remote} shares no history with the local branch")

        trust = with_sessions(self._trust(), self._check_history(remote_head, self._trust()))   # the fetched branch, as in every read
        if signing_key is None:
            raise PushFailed(f"the branch on {remote} has moved; a signing key is needed to create the local commits again")
        key = _absolute(signing_key)
        try:
            principal = self._principal_of_key(key, trust)
            new_head = remote_head
            for commit in self._out("rev-list", "--reverse", f"{remote_head}..{head}").splitlines():
                paths = self._out("diff-tree", "--no-renames", "-r", "--no-commit-id", "--name-only", commit).splitlines()
                files = {p: self._show(commit, p) for p in paths}
                for p in paths:
                    if self._git("cat-file", "-e", f"{new_head}:{p}").returncode == 0:
                        raise PushFailed(f"{p} exists on {remote} as well; the local record cannot be added on top")
                message = self._out("log", "-1", "--format=%s", commit)
                new_head = self._append(new_head, files, message, principal, key, trust)
            self._check_history(new_head, trust)           # also finds an identifier used on both sides
        except (WriteRefused, _GitError) as exc:
            raise PushFailed(f"the local commits could not be created again on top of {remote}: {exc}") from None
        self._move_branch(new_head, head)
        # The old local head was never published. The rewritten branch replaces it as reference point.
        self._store_head(new_head)

        second = self._git("push", remote, refspec)
        if second.returncode != 0:
            raise PushFailed(f"push refused again after one retry: {_text(second.stderr)}")
        self._git("update-ref", tracking, new_head)
        return new_head


# ------------------------------------------------------------------ helpers

def _text(raw: bytes) -> str:
    return raw.decode("utf-8", errors="replace").strip()


def _absolute(path: Path | str) -> Path:
    """The path as an absolute one, from the working directory of this process.

    Git runs with `-C <repository>`: a relative path in a Git option, like the
    signing key, would be read from the repository, not from where the caller stands.
    """
    return Path(os.path.abspath(path))


def _parse_signers(text: bytes) -> dict[str, str]:
    """allowed_signers -> {base64 public key: principal}. Strict: one principal per line, with a role."""
    result: dict[str, str] = {}
    try:
        lines = text.decode("utf-8").splitlines()
    except UnicodeDecodeError:
        raise ValueError("is not valid UTF-8") from None
    for number, line in enumerate(lines, start=1):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        tokens = line.split()
        at = next((i for i, t in enumerate(tokens) if i >= 1 and _KEY_TYPE.match(t)), None)
        if at is None or at + 1 >= len(tokens):
            raise ValueError(f"line {number}: no public key found")
        principal, options, key = tokens[0], tokens[1:at], tokens[at + 1]
        if any(c in principal for c in ",*?!"):
            raise ValueError(f"line {number}: exactly one principal without a pattern is allowed, not {principal!r}")
        for option in ",".join(options).split(","):
            if option and not _SIGNER_OPTION.fullmatch(option):
                raise ValueError(f"line {number}: the option {option!r} is not allowed; allowed are namespaces=\"…\" "
                                 "and valid-after or valid-before with a time in UTC, like valid-before=\"20261127120000Z\"")
        try:
            role_of(principal)
        except ValueError as exc:
            raise ValueError(f"line {number}: {exc}") from None
        if key in result and result[key] != principal:
            raise ValueError(f"line {number}: the same key is listed for {result[key]} and {principal}")
        result[key] = principal
    if not result:
        raise ValueError("names no signer")
    return result


def _record_of(commit: str, added: list[str]) -> tuple[str, str]:
    """Kind and record file of the one record a commit adds."""
    if len(added) == 1:
        for kind, pattern in _PATHS:
            if kind != "evidence" and pattern.match(added[0]):
                return kind, added[0]
        raise RecordsInvalid(commit, f"adds {added[0]}, which is not the path of a record")
    folders = {p.rsplit("/", 1)[0] for p in added if "/" in p}
    names = sorted(p.rsplit("/", 1)[-1] for p in added)
    if len(folders) == 1 and len(added) == len(EVIDENCE_FILES) and tuple(names) == EVIDENCE_FILES:
        record_path = f"{folders.pop()}/evidence.yaml"
        if _PATHS[-1][1].match(record_path):
            return "evidence", record_path
    raise RecordsInvalid(
        commit, f"adds {len(added)} files ({', '.join(sorted(added))}); a commit must add exactly one record: "
                "one file, or one evidence folder with its four files")


def _grant_added(commit: str, files: list[tuple[str, str, str, str]], contents: dict[str, bytes]) -> Record | None:
    """The grant a commit adds, read before the commit is checked; None if it adds none that conforms to its format."""
    try:
        kind, path = _record_of(commit, [path for *_, path in files])
        if kind != "grant":
            return None
        data = parse_record(contents[files[0][1]], Path(path).name)
    except (RecordsInvalid, RecordError, KeyError):
        return None                                                 # the check of the commit says what is wrong
    return None if _path_problem(kind, path, data) else Record(kind, data["id"], path, commit, "", data)


def _session_problem(kind: str, principal: str, data: dict[str, Any]) -> str | None:
    """Why a record signed with a session key is not one the key may sign, or None (ADR-0013, point 3; ADR-0022, b)."""
    grant_id = principal.rsplit("@", 1)[0]
    if data.get("session") != grant_id:
        return f"names the session {data.get('session')}, but the commit is signed with the key of {grant_id}"
    return None


def _path_problem(kind: str, record_path: str, data: dict[str, Any]) -> str | None:
    """Why the content does not fit the path, or None (record formats, section 2)."""
    schema_kind = data["schema"].split("/")[1]
    if schema_kind != kind:
        return f"holds a record of kind {schema_kind}, but the path is that of kind {kind}"
    if kind == "evidence":
        if record_path != f"evidence/{data['id']}/evidence.yaml":
            return f"the identifier {data['id']} does not fit the folder"
        return None
    if Path(record_path).stem != data["id"]:
        return f"the identifier {data['id']} does not fit the file name"
    if kind == "approval":
        covers = data["covers"]
        is_change = covers[0].get("kind") == "change"
        if record_path.startswith("approvals/changes/"):
            if not is_change:
                return "an approval of states lies under approvals/changes/"
            if record_path.split("/")[2] != covers[0]["commit"]:
                return f"lies under the commit {record_path.split('/')[2]}, but approves the commit {covers[0]['commit']}"
        elif is_change:
            return "an approval of a change must lie under approvals/changes/<commit>/"
    if kind == "rejection":
        commit = data["covers"][0]["commit"]
        if record_path.split("/")[2] != commit:
            return f"lies under the commit {record_path.split('/')[2]}, but rejects the commit {commit}"
    return None


def _files_to_write(source: Path, path: str) -> tuple[dict[str, bytes], str, dict[str, Any], str]:
    """Read and check what write_record is to add: {path on the branch: content}, kind, data, record path."""
    path = path.strip("/")
    if source.is_dir():
        names = tuple(sorted(p.name for p in source.iterdir()))
        if names != EVIDENCE_FILES or not all((source / n).is_file() for n in names):
            raise WriteRefused(f"an evidence folder must hold exactly {', '.join(EVIDENCE_FILES)}; {source} holds {', '.join(names) or 'nothing'}")
        data = load_record(source / "evidence.yaml")
        files = {f"{path}/{n}": (source / n).read_bytes() for n in names}
        record_path = f"{path}/evidence.yaml"
    else:
        data = load_record(source)
        files = {path: source.read_bytes()}
        record_path = path
    kind = data["schema"].split("/")[1]
    if kind not in ROLES_OF_KIND:
        raise WriteRefused(f"{source} is of kind {kind}, which is not a record of the records branch")
    matches = [k for k, pattern in _PATHS if pattern.match(record_path)]
    if kind not in matches:
        raise WriteRefused(f"the path {path} does not fit a record of kind {kind}")
    problem = _path_problem(kind, record_path, data)
    if problem:
        raise WriteRefused(f"{path}: {problem}")
    return files, kind, data, record_path
