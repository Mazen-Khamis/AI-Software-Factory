"""A read that asks Git about many commits at once judges them as a read that asks one by one (issue #141).

The signatures of a cold read are verified in parallel and the objects are read with one process. Every case here is read
twice, with what was gathered at once and with nothing gathered, and both must give the same records or refuse the same
commit for the same reason. Throwaway keys only.
"""

import hashlib
import json
import subprocess
import sys
import time
import zlib
from pathlib import Path

import pytest
import yaml

from factory import local_cache, records_facts
from factory.records_branch import RecordsBranch, RecordsInvalid
from helpers.records_project import APPROVED_COMMIT, PATHS, Project, evidence_files, fixture, keygen, public

pytestmark = pytest.mark.req("SR-024", "FR-148")
BRANCH = "factory-records"
GRANT = "SES-20261205T090000Z-5e5510"
SESSION_APPROVAL = f"approvals/changes/{APPROVED_COMMIT}/APR-20261205T100000Z-5e55a1.yaml"


@pytest.fixture
def project(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "state"))
    monkeypatch.setattr(records_facts, "COMMITS_PER_PROCESS", 2)            # several processes also for a short branch
    made = Project(tmp_path)
    made.session = keygen(made.keys, "session")
    made.now = time.time()                                                  # one time for the reads that are compared
    return made


def grant(project, key=None, content=None):
    data = {**yaml.safe_load(fixture("grant.yaml")), "id": GRANT, "session_key": public(project.session)}
    return project.commit(BRANCH, {f"sessions/{GRANT}.yaml": content or yaml.safe_dump(data).encode()}, key=key or project.human)


def session_approval(project):
    data = {**yaml.safe_load(fixture("approval-session.yaml")), "by": f"{GRANT}@role-session", "session": GRANT}
    return project.commit(BRANCH, {SESSION_APPROVAL: yaml.safe_dump(data).encode()}, key=project.session)


def verdict(project, remember=False):
    """The records of a cold read, or the commit it refuses and why."""
    folder = local_cache.state_folder(project.repo)
    (folder / "passed-checks.json").unlink(missing_ok=True)
    try:
        return RecordsBranch(project.repo, head_file=project.tmp / "no-head" / "head", remember_checks=remember,
                             clock=lambda: project.now).read_records()
    except RecordsInvalid as refused:
        return refused.commit, refused.reason
    finally:
        (project.tmp / "no-head" / "head").unlink(missing_ok=True)


def same_verdict(project, monkeypatch):
    """The verdict of the read that gathers, after comparing it with the one that asks Git about each commit alone."""
    gathered = verdict(project)
    assert verdict(project, remember=True) == gathered
    with monkeypatch.context() as alone:
        alone.setattr(RecordsBranch, "_gather", lambda *arguments: records_facts.Facts())
        assert verdict(project) == gathered
    return gathered


# ------------------------------------------------------------ good branches

def good_branch(project):
    for name in ("workorder.yaml", "run.yaml", "approval-states.yaml"):
        project.add(name)
    project.commit(BRANCH, evidence_files(), key=project.factory)
    grant(project)
    session_approval(project)
    project.add("blocker.yaml")
    project.add("decision.yaml")


def test_a_branch_with_every_role_gives_the_same_records_and_asks_about_no_commit_alone(project, monkeypatch):
    good_branch(project)
    records = same_verdict(project, monkeypatch)
    assert [record.signer.rsplit("@")[-1] for record in records] == [
        "role-factory", "role-factory", "role-human", "role-factory", "role-human", "role-session", "role-factory", "role-human"]
    monkeypatch.setattr(RecordsBranch, "_signer", lambda *arguments: pytest.fail("a signature was verified on its own"))
    monkeypatch.setattr(RecordsBranch, "_show", lambda self, commit, path, show=RecordsBranch._show: (
        show(self, commit, path) if path.startswith(".factory/") else pytest.fail("a record was read on its own")))
    assert verdict(project) == records


def test_the_number_of_processes_that_read_does_not_grow_with_the_records(project, monkeypatch):
    """Issue #141: a cold read started five processes per record."""
    monkeypatch.setattr(records_facts, "COMMITS_PER_PROCESS", 32)
    calls, git = [], RecordsBranch._git
    monkeypatch.setattr(RecordsBranch, "_git", lambda self, *words, **options: calls.append(words) or git(self, *words, **options))
    project.add("workorder.yaml")
    verdict(project)
    few = len(calls)
    for name in ("run.yaml", "blocker.yaml", "decision.yaml", "plan-control.yaml", "approval-states.yaml"):
        project.add(name)
    calls.clear()
    assert len(verdict(project)) == 6 and len(calls) == few


def test_every_call_of_git_forbids_the_programs_of_the_clone(project, monkeypatch):
    """The options of issue #139 go with the calls for many commits as well: no hook, no monitor command."""
    good_branch(project)
    calls, run = [], subprocess.run
    monkeypatch.setattr(subprocess, "run", lambda words, **options: calls.append(words) or run(words, **options))
    verdict(project)
    assert {"diff-tree", "cat-file", "verify-commit"} <= {word for words in calls for word in words}
    assert all(any(word.startswith("core.hooksPath=") for word in words) and "core.fsmonitor=false" in words for words in calls)


# ------------------------------------------------------- the first bad commit

def unsigned(project):
    return project.commit(BRANCH, {PATHS["run.yaml"]: fixture("run.yaml")})


def by_a_stranger(project):
    return project.add("run.yaml", key=project.stranger)


def by_the_wrong_role(project):
    return project.add("run.yaml", key=project.human)


def by_no_approver(project):
    return project.add("approval-states.yaml", key=project.guest)


def not_a_record(project):
    return project.commit(BRANCH, {"notes.txt": b"x\n"}, key=project.factory)


def not_conforming(project):
    return project.add("run.yaml", content=b"schema: factory/run/1\n")


def changes_a_file(project):
    return project.commit(BRANCH, {"README.md": b"changed\n"}, key=project.factory)


def executable(project):
    return project.commit(BRANCH, {PATHS["run.yaml"]: ("100755", fixture("run.yaml"))}, key=project.factory)


def used_twice(project):
    copy = PATHS["workorder.yaml"].replace("workorders", "runs").replace("WO-", "RUN-")
    project.commit(BRANCH, {copy: fixture("run.yaml")}, key=project.factory)
    project.git("update-ref", f"refs/heads/{BRANCH}", project.commit(BRANCH, {PATHS["workorder.yaml"]: None}, key=project.factory))
    return project.git("rev-parse", BRANCH)


def run_after(project, seconds):
    parent = int(project.git("log", "-1", "--format=%ct", BRANCH))
    return project.commit(BRANCH, {PATHS["run.yaml"]: fixture("run.yaml")}, key=project.factory, when=parent + seconds)


def not_later_than_its_parent(project):
    return run_after(project, 0)


def far_ahead(project):
    return run_after(project, 86400)


def two_parents(project):
    head = project.head()
    side = project.commit(BRANCH, {PATHS["blocker.yaml"]: fixture("blocker.yaml")}, key=project.factory, move=False)
    return project.commit(BRANCH, {PATHS["run.yaml"]: fixture("run.yaml")}, key=project.factory, parents=[head, side])


def session_before_its_grant(project):
    bad = session_approval(project)
    grant(project)
    return bad


def grant_by_the_factory(project):
    bad = grant(project, key=project.factory)
    session_approval(project)                                    # good, if the grant counted
    return bad


def grant_by_a_stranger(project):
    bad = grant(project, key=project.stranger)
    session_approval(project)
    return bad


def grant_that_does_not_conform(project):
    bad = grant(project, content=f"schema: factory/grant/1\nid: {GRANT}\n".encode())
    session_approval(project)
    return bad


def a_run_in_the_place_of_a_grant(project):
    bad = grant(project, content=fixture("run.yaml"))
    session_approval(project)
    return bad


@pytest.mark.parametrize("bad", [
    unsigned, by_a_stranger, by_the_wrong_role, by_no_approver, not_a_record, not_conforming, changes_a_file, executable, used_twice,
    not_later_than_its_parent, far_ahead, two_parents, session_before_its_grant, grant_by_the_factory, grant_by_a_stranger,
    grant_that_does_not_conform, a_run_in_the_place_of_a_grant], ids=lambda bad: bad.__name__)
@pytest.mark.parametrize("later", [None, unsigned], ids=["nothing after it", "an unsigned commit after it"])
def test_the_first_bad_commit_is_named_with_the_same_reason(project, monkeypatch, bad, later):
    project.add("workorder.yaml")
    project.add("role-run.yaml")
    project.add("review.yaml")
    named = bad(project)
    if later is not None:
        project.commit(BRANCH, {PATHS["plan-control.yaml"]: fixture("plan-control.yaml")})
    commit, reason = same_verdict(project, monkeypatch)
    assert commit == named and reason


def test_a_retired_key_counts_up_to_its_limit_and_not_one_second_longer(project, monkeypatch):
    """ADR-0008: Git compares the committer time with valid-before, whichever process verifies the commit."""
    from datetime import datetime, timezone
    for name in ("workorder.yaml", "run.yaml", "blocker.yaml"):
        project.add(name)
    last = project.add("plan-control.yaml")
    signed_at = int(project.git("log", "-1", "--format=%ct", last))
    for limit, counts in ((signed_at, True), (signed_at - 1, False)):
        moment = datetime.fromtimestamp(limit, timezone.utc).strftime("%Y%m%d%H%M%SZ")
        project.commit("main", {".factory/allowed_signers": project.signers.replace(
            b"factory@role-factory ", f'factory@role-factory valid-before="{moment}" '.encode())})
        found = same_verdict(project, monkeypatch)
        assert (len(found) == 4) if counts else (found[0] == last and "no good signature" in found[1])


# ----------------------------------------------------------- tampered objects

def write_object(project, name, kind, content):
    """Put this content under the name of another object, as a program with access to the folder .git could."""
    file = Path(project.repo) / ".git" / "objects" / name[:2] / name[2:]
    file.chmod(0o644)
    file.write_bytes(zlib.compress(f"{kind} {len(content)}\0".encode() + content))


def test_a_record_whose_content_does_not_have_its_hash_is_refused(project, monkeypatch):
    project.add("workorder.yaml")
    commit = project.add("run.yaml")
    project.add("blocker.yaml")
    blob = project.git("rev-parse", f"{commit}:{PATHS['run.yaml']}")
    write_object(project, blob, "blob", fixture("run.yaml").replace(b"outcome: completed", b"outcome: failed"))
    assert same_verdict(project, monkeypatch)[0] == commit


def test_a_signed_commit_under_the_name_of_an_unsigned_one_is_refused(project, monkeypatch):
    """The good signature of one commit never counts for another name."""
    project.add("workorder.yaml")
    forged = project.commit(BRANCH, {PATHS["run.yaml"]: fixture("run.yaml")})
    signed = project.commit(BRANCH, {PATHS["run.yaml"]: fixture("run.yaml")}, key=project.factory, parents=[f"{forged}~1"], move=False)
    content = subprocess.run(["git", "-C", str(project.repo), "cat-file", "commit", signed], capture_output=True, check=True).stdout
    assert hashlib.sha1(b"commit %d\0" % len(content) + content).hexdigest() == signed
    write_object(project, forged, "commit", content)
    assert isinstance(same_verdict(project, monkeypatch), tuple)


GOOD = b'Good "git" signature for a@role-factory with ED25519 key SHA256:x\n'


def signers_found(tmp_path, code, stderr, wanted=b"list"):
    """What is known of the signers of two commits when Git answers this for them."""
    with records_facts.Verifiers() as threads:
        facts = records_facts.Facts(signers=records_facts.read_signers(
            lambda *words, **options: subprocess.CompletedProcess(words, code, b"", stderr), {b"list": ["c1", "c2"]}, tmp_path, threads))
        return [facts.of(commit, wanted).signer for commit in ("c1", "c2")]


def test_a_signature_is_used_only_with_the_list_of_signers_it_was_verified_against(tmp_path):
    assert signers_found(tmp_path, 0, GOOD * 2) == ["a@role-factory"] * 2
    assert signers_found(tmp_path, 0, GOOD * 2, wanted=b"another list") == [None, None]


@pytest.mark.parametrize("code, stderr", [
    (1, GOOD + b"no signature\n"), (1, GOOD * 2), (0, GOOD), (0, GOOD * 3), (0, b'Good "git" signature with ED25519 key SHA256:x\n' + GOOD)])
def test_an_answer_that_is_not_one_good_signature_per_commit_gives_no_signer(tmp_path, code, stderr):
    assert signers_found(tmp_path, code, stderr) == [None, None]


def test_when_no_process_can_be_started_for_many_commits_each_is_asked_alone(project, monkeypatch):
    good_branch(project)
    records, git = verdict(project), RecordsBranch._git

    def refuse_many(self, *words, **options):
        if "verify-commit" in words and len(words) - words.index("verify-commit") > 2:
            raise PermissionError(13, "Access denied")
        return git(self, *words, **options)

    monkeypatch.setattr(RecordsBranch, "_git", refuse_many)
    assert verdict(project) == records


# ------------------------------------------------------------------ the cache

def reading(project):
    return RecordsBranch(project.repo, head_file=project.records.head_file, remember_checks=True)


@pytest.mark.parametrize("change", [
    lambda entries, key, other: entries.update({key: None}),                              # a record that would be left out in silence
    lambda entries, key, other: entries.update({key: entries[other]}),                    # the record of another commit
    lambda entries, key, other: entries.update({key: {"kind": "run"}}),
    lambda entries, key, other: entries.update({key: "passed"}),
    lambda entries, key, other: entries[key].update(id="RUN-20261124T201503Z-ffffff")], ids=["none", "another", "part", "text", "identifier"])
def test_an_entry_of_the_cache_that_is_not_the_record_of_its_commit_is_checked_again(project, change):
    other, commit = project.add("workorder.yaml"), project.add("run.yaml")
    records = reading(project).read_records()
    file = local_cache.state_folder(project.repo) / "passed-checks.json"
    kept = json.loads(file.read_text(encoding="utf-8"))
    change(kept["commits"], f"{commit}:record", f"{other}:record")
    file.write_text(json.dumps(kept), encoding="utf-8")
    assert reading(project).read_records() == records


@pytest.mark.parametrize("commits", [[], "x", 1, None])
def test_a_cache_with_the_right_basis_and_no_entries_is_an_empty_cache(project, commits):
    project.add("workorder.yaml")
    records = reading(project).read_records()
    kept = local_cache.load(project.repo, "passed-checks")
    local_cache.store(project.repo, "passed-checks", {**kept, "commits": commits})
    assert reading(project).read_records() == records


def test_a_cache_file_another_program_holds_is_an_empty_cache(project, monkeypatch):
    """Windows refuses to read a file another program holds: the read verifies every commit and answers."""
    project.add("workorder.yaml")
    records = reading(project).read_records()
    monkeypatch.setattr(local_cache.time, "sleep", lambda seconds: None)
    read_text = Path.read_text

    def refuse(self, *arguments, **options):
        if self.name == "passed-checks.json":
            raise PermissionError(13, "Access denied", str(self))
        return read_text(self, *arguments, **options)

    monkeypatch.setattr(Path, "read_text", refuse)
    assert reading(project).read_records() == records


def test_two_processes_that_read_and_write_the_cache_at_once_give_the_same_records(project):
    good_branch(project)
    script = ("import sys; from factory.records_branch import RecordsBranch\n"
              "for _ in range(5):\n    print([r.id for r in RecordsBranch(sys.argv[1], remember_checks=True).read_records()])")
    running = [subprocess.Popen([sys.executable, "-c", script, str(project.repo)], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
               for _ in range(3)]
    answers = [process.communicate() for process in running]
    assert [process.returncode for process in running] == [0, 0, 0], answers
    assert {line for out, _ in answers for line in out.splitlines()} == {str([r.id for r in project.records.read_records()])}
    assert len(local_cache.load(project.repo, "passed-checks")["commits"]) == 9
