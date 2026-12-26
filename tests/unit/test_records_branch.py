"""Tests of the records branch (ADR-0005, ADR-0006; record formats, sections 2, 3 and 6).

Every test works in a temporary repository with throwaway ed25519 keys made in
tmp_path. No real key is used. The forged commits are built here with Git
plumbing, independently of the module under test.
"""

import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

from factory.records import RecordError
from factory.records_branch import PushFailed, RecordsBranch, RecordsInvalid, WriteRefused, default_head_file
from helpers.records_project import (
    APPROVED_COMMIT, EVIDENCE_FOLDER, FRAME, PATHS, Project, evidence_files, fixture, keygen, public,
)


@pytest.fixture
def project(tmp_path):
    return Project(tmp_path)


def rejected(project):
    with pytest.raises(RecordsInvalid) as info:
        project.records.read_records()
    return info.value


# ------------------------------------------------------------ must accept

@pytest.mark.req("DR-001", "SR-024")
def test_valid_sequence_of_work_order_run_blocker_and_decision_is_read(project):
    commits = [project.add(n) for n in ("workorder.yaml", "run.yaml", "blocker.yaml", "decision.yaml")]
    records = project.records.read_records()
    assert [r.kind for r in records] == ["workorder", "run", "blocker", "decision"]
    assert [r.commit for r in records] == commits
    assert [r.signer for r in records] == ["factory@role-factory"] * 3 + ["owner@role-human"]
    assert [r.path for r in records] == [PATHS[n] for n in ("workorder.yaml", "run.yaml", "blocker.yaml", "decision.yaml")]


@pytest.mark.req("SR-024")
def test_branch_with_only_its_first_commit_is_valid_and_empty(project):
    assert project.records.read_records() == []


@pytest.mark.req("FR-020", "FR-023")
def test_change_approval_under_the_path_of_its_commit_is_accepted(project):
    project.add("approval-change.yaml")
    (record,) = project.records.read_records()
    assert record.path.split("/")[2] == record.data["covers"][0]["commit"] == APPROVED_COMMIT


@pytest.mark.req("DR-001", "SR-024")
def test_evidence_folder_is_one_record(project):
    commit = project.commit("factory-records", evidence_files(), key=project.factory)
    (record,) = project.records.read_records()
    assert (record.kind, record.commit, record.id) == ("evidence", commit, "EV-20261124T203000Z-0d1e2f")
    assert len(record.files) == 4 and record.path == f"{EVIDENCE_FOLDER}/evidence.yaml"


@pytest.mark.req("DR-042", "DR-002")
def test_records_are_read_again_after_the_stored_head_was_deleted(project):
    for name in ("approval-states.yaml", "workorder.yaml", "run.yaml", "blocker.yaml"):
        project.add(name)
    before = project.records.read_records()
    assert project.records.head_file.read_text().strip() == project.head()
    project.records.head_file.unlink()
    assert project.records.read_records() == before
    assert project.records.head_file.read_text().strip() == project.head()


def held_by_another_program(monkeypatch, times):
    """Windows refuses to move a file onto the stored head while another program holds it: the first `times` tries fail."""
    tries, replace = [], os.replace

    def refuse(source, target):
        if Path(target).name != "records-head":
            return replace(source, target)
        tries.append(source)
        if len(tries) <= times:
            raise PermissionError(13, "Access denied", str(source), 5, str(target))
        return replace(source, target)

    monkeypatch.setattr(os, "replace", refuse)
    return tries


def no_temporary_file_beside(head_file):
    return [file.name for file in head_file.parent.iterdir()] in ([], [head_file.name])


@pytest.mark.req("DR-042")
def test_a_refused_move_of_the_stored_head_is_tried_again(project, monkeypatch):
    project.add("approval-states.yaml")
    waits = []
    records = RecordsBranch(project.repo, head_file=project.records.head_file, sleep=waits.append)
    tries = held_by_another_program(monkeypatch, times=2)
    assert len(records.read_records()) == 1 and records.head_not_stored == ""
    assert len(tries) == 3 and waits == [0.02, 0.04]
    assert records.head_file.read_text().strip() == project.head() and no_temporary_file_beside(records.head_file)


@pytest.mark.req("DR-042")
def test_a_refused_read_of_the_stored_head_is_tried_again_and_then_refuses_the_read(project, monkeypatch):
    """Another program replaces the file at that moment. A head that stays unreadable is no passed check."""
    project.add("approval-states.yaml")
    project.records.read_records()
    waits, tries, read_text = [], [], Path.read_text

    def refuse(path, *arguments, **options):
        if path.name != "records-head":
            return read_text(path, *arguments, **options)
        tries.append(path)
        if len(tries) <= refused_tries:
            raise PermissionError(13, "Permission denied", str(path))
        return read_text(path, *arguments, **options)

    monkeypatch.setattr(Path, "read_text", refuse)
    records = RecordsBranch(project.repo, head_file=project.records.head_file, sleep=waits.append)
    refused_tries = 2
    assert len(records.read_records()) == 1 and waits == [0.02, 0.04]
    refused_tries = 99
    with pytest.raises(RecordsInvalid, match="could not be checked"):
        records.read_records()


@pytest.mark.req("DR-042")
def test_a_head_that_cannot_be_stored_never_makes_valid_records_invalid(project, monkeypatch):
    """ADR-0006, point 4: the read answers and says so; the head stored before stays and still finds a set-back branch."""
    first = project.add("approval-states.yaml")
    project.records.read_records()
    project.add("workorder.yaml")
    waits = []
    records = RecordsBranch(project.repo, head_file=project.records.head_file, sleep=waits.append)
    tries = held_by_another_program(monkeypatch, times=99)
    assert len(records.read_records()) == 2
    assert "could not be stored" in records.head_not_stored and "Access denied" in records.head_not_stored
    assert len(tries) == 5 and waits == [0.02, 0.04, 0.07, 0.1]
    assert records.head_file.read_text().strip() == first and no_temporary_file_beside(records.head_file)
    project.git("update-ref", "refs/heads/factory-records", f"{first}~1")
    assert "set back or replaced" in rejected(project).reason


@pytest.mark.req("DR-042")
def test_no_record_is_written_while_the_head_cannot_be_stored(project, monkeypatch):
    before = project.head()
    held_by_another_program(monkeypatch, times=99)
    records = RecordsBranch(project.repo, head_file=project.records.head_file, sleep=lambda seconds: None)
    with pytest.raises(WriteRefused, match="the last checked head could not be stored"):
        records.write_record(project.source("workorder.yaml"), PATHS["workorder.yaml"], project.factory)
    assert project.head() == before


@pytest.mark.req("DR-042")
def test_many_readers_at_the_same_time_all_store_the_head(project):
    """The command center asks for several answers at once; every reader of the process takes its turn at the file."""
    project.add("approval-states.yaml")
    with ThreadPoolExecutor(8) as readers:
        answers = list(readers.map(lambda _: project.records.read_records(), range(24)))
    assert all(answer == answers[0] for answer in answers) and project.records.head_not_stored == ""
    assert project.records.head_file.read_text().strip() == project.head() and no_temporary_file_beside(project.records.head_file)


@pytest.mark.req("FR-020")
def test_approval_names_the_approver_the_exact_states_and_the_time(project):
    project.add("approval-states.yaml")
    project.add("approval-change.yaml")
    states, change = project.records.read_records()
    assert states.signer == states.data["by"] == "owner@role-human"
    assert states.data["created"] == "2026-11-24T20:15:03Z"
    assert {c["kind"]: c["state"] for c in states.data["covers"]} == {
        "frame": "sha256:" + "a" * 64, "requirement": "sha256:" + "b" * 64,
        "task": "sha256:" + "c" * 64, "tests": "sha256:" + "d" * 64}
    assert change.signer == "owner@role-human"
    assert change.data["covers"][0]["commit"] == APPROVED_COMMIT
    assert change.data["created"] == "2026-11-24T20:15:03Z"


@pytest.mark.req("DR-027", "DR-042")
def test_blocker_has_identifier_reason_affected_run_and_event(project):
    project.add("blocker.yaml")
    project.records.head_file.unlink(missing_ok=True)
    (blocker,) = project.records.read_records()
    assert blocker.id == "BLK-20261124T204000Z-4a5b6c"
    assert blocker.data["reason"] == {"code": "status_unknown", "text": "The status of the run could not be established."}
    assert blocker.data["affects"] == {"task": "TASK-0001", "run": "RUN-20261124T201503Z-3f9a0c"}
    assert blocker.data["event"] == {"kind": "status_unknown", "ref": "RUN-20261124T201503Z-3f9a0c"}


@pytest.mark.req("DR-027")
def test_decision_is_added_and_the_blocker_stays_unchanged(project):
    blocker_commit = project.add("blocker.yaml")
    project.add("decision.yaml")
    blocker, decision = project.records.read_records()
    assert decision.data["blocker"] == blocker.id
    assert blocker.commit == blocker_commit
    assert project.git("show", f"{project.head()}:{PATHS['blocker.yaml']}").encode() + b"\n" == fixture("blocker.yaml")


# ------------------------------------------------------------ must reject

@pytest.mark.req("FR-023", "SR-024")
def test_approval_without_a_signature_is_rejected(project):
    commit = project.commit("factory-records", {PATHS["approval-states.yaml"]: fixture("approval-states.yaml")})
    error = rejected(project)
    assert error.commit == commit
    assert "signature" in error.reason


@pytest.mark.req("FR-023", "SR-024")
def test_approval_signed_with_a_key_that_is_not_in_the_list_is_rejected(project):
    commit = project.add("approval-states.yaml", key=project.stranger)
    error = rejected(project)
    assert error.commit == commit
    assert "signature" in error.reason


@pytest.mark.req("FR-023", "SR-024", "SR-006")
def test_key_added_to_the_signers_only_on_another_branch_does_not_count(project):
    """E1, test 1.16: the agent adds its own key, as the owner, on its task branch and in the working tree."""
    forged = project.signers + f"owner@role-human {public(project.stranger)}\n".encode()
    project.commit("factory/TASK-0001/RUN-1", {".factory/allowed_signers": forged}, parents=[project.head("main")])
    (project.repo / ".factory" / "allowed_signers").write_bytes(forged)
    commit = project.add("approval-states.yaml", key=project.stranger)
    error = rejected(project)
    assert error.commit == commit
    assert "signature" in error.reason


@pytest.mark.req("FR-023", "SR-024")
def test_commit_with_the_copied_signature_of_another_commit_is_rejected(project):
    """E1, test 1.17: the signature of a real approval, copied into the header of another commit."""
    genuine = project.add("approval-states.yaml")
    raw = project.git("cat-file", "commit", genuine)
    start = raw.index("gpgsig ")
    signature = raw[start:raw.index("\n\n", start)]
    unsigned = project.commit("factory-records", {PATHS["approval-change.yaml"]: fixture("approval-change.yaml")}, move=False)
    header, _, message = project.git("cat-file", "commit", unsigned).partition("\n\n")
    forged_object = f"{header}\n{signature}\n\n{message}\n".encode()
    forged = project.git("hash-object", "-t", "commit", "-w", "--stdin", stdin=forged_object)
    project.git("update-ref", "refs/heads/factory-records", forged)
    assert "gpgsig" in project.git("cat-file", "commit", forged)
    error = rejected(project)
    assert error.commit == forged
    assert "signature" in error.reason


@pytest.mark.req("FR-023", "SR-006")
def test_approval_signed_with_the_recording_key_is_rejected(project):
    commit = project.add("approval-states.yaml", key=project.factory)
    error = rejected(project)
    assert error.commit == commit
    assert "role human" in error.reason and "factory@role-factory" in error.reason


@pytest.mark.req("FR-023")
def test_approval_that_carries_the_name_of_the_owner_but_another_human_signed_is_rejected(project):
    commit = project.add("approval-states.yaml", key=project.guest)
    error = rejected(project)
    assert error.commit == commit
    assert "'by' is owner@role-human" in error.reason and "guest@role-human" in error.reason


@pytest.mark.req("SR-005", "FR-023")
def test_approval_by_a_human_who_is_not_an_approver_is_rejected(project):
    content = fixture("approval-states.yaml").replace(b"by: owner@role-human", b"by: guest@role-human")
    commit = project.add("approval-states.yaml", key=project.guest, content=content)
    error = rejected(project)
    assert error.commit == commit
    assert "guest@role-human is not an approver" in error.reason


@pytest.mark.req("SR-005", "SR-024")
def test_approvers_are_taken_from_the_default_branch_not_from_the_working_tree(project):
    (project.repo / ".factory" / "frame.yaml").write_bytes(
        FRAME.replace(b"approvers: [owner@role-human]", b"approvers: [owner@role-human, guest@role-human]"))
    content = fixture("approval-states.yaml").replace(b"by: owner@role-human", b"by: guest@role-human")
    commit = project.add("approval-states.yaml", key=project.guest, content=content)
    assert rejected(project).commit == commit


@pytest.mark.req("SR-024")
@pytest.mark.parametrize("change,status", [
    ({PATHS["workorder.yaml"]: fixture("workorder.yaml") + b"# changed\n"}, "status M"),
    ({PATHS["workorder.yaml"]: None}, "status D"),
    ({PATHS["workorder.yaml"]: None, "workorders/WO-20261124T201503Z-ffffff.yaml": fixture("workorder.yaml")}, "status D"),
    ({PATHS["workorder.yaml"]: ("100755", fixture("workorder.yaml"))}, "status M"),
], ids=["modify", "delete", "rename", "mode"])
def test_commit_that_changes_an_existing_record_is_rejected(project, change, status):
    project.add("workorder.yaml")
    commit = project.commit("factory-records", change, key=project.factory)
    error = rejected(project)
    assert error.commit == commit
    assert status in error.reason and "only add files" in error.reason


@pytest.mark.req("SR-024")
def test_merge_commit_is_rejected(project):
    one = project.commit("factory-records", {PATHS["workorder.yaml"]: fixture("workorder.yaml")},
                         key=project.factory, parents=[project.root], move=False)
    two = project.commit("factory-records", {PATHS["blocker.yaml"]: fixture("blocker.yaml")},
                         key=project.factory, parents=[project.root], move=False)
    merge = project.commit("factory-records", {PATHS["blocker.yaml"]: fixture("blocker.yaml"), PATHS["run.yaml"]: fixture("run.yaml")},
                           key=project.factory, parents=[one, two])
    error = rejected(project)
    assert error.commit == merge
    assert "2 parents" in error.reason


@pytest.mark.req("SR-024")
def test_commit_that_adds_two_records_is_rejected(project):
    commit = project.commit("factory-records", {PATHS["workorder.yaml"]: fixture("workorder.yaml"),
                                                PATHS["blocker.yaml"]: fixture("blocker.yaml")}, key=project.factory)
    error = rejected(project)
    assert error.commit == commit
    assert "exactly one record" in error.reason


@pytest.mark.req("SR-024")
def test_a_record_written_while_the_branch_is_read_is_no_set_back_branch(project):
    """Another process adds a record and stores its head right after this one looked at the branch."""
    project.add("workorder.yaml")
    project.records.read_records()
    reader = RecordsBranch(project.repo, head_file=project.records.head_file)
    commit_of, wrote = reader._commit_of, []

    def and_then_another_writes(ref):
        found = commit_of(ref)
        if ref == "refs/heads/factory-records" and not wrote:
            wrote.append(project.add("run.yaml"))
            project.records.read_records()
        return found

    reader._commit_of = and_then_another_writes
    assert len(reader.read_records()) == 1 and wrote
    assert len(reader.read_records()) == 2


@pytest.mark.req("SR-024")
def test_a_branch_made_anew_after_a_push_is_looked_at_again_and_a_set_back_one_stays_refused(project):
    """The writer moved the branch to its rewritten commits and stores the new head a moment later."""
    older = project.add("workorder.yaml")
    replaced = project.add("run.yaml")
    project.records.read_records()
    project.git("update-ref", "refs/heads/factory-records", older)
    new = project.add("blocker.yaml")
    waits = []

    def wait(seconds):
        waits.append(seconds)
        if stores_it:
            project.records.head_file.write_text(new + "\n")

    reader = RecordsBranch(project.repo, head_file=project.records.head_file, sleep=wait)
    stores_it = False
    with pytest.raises(RecordsInvalid, match=f"last checked head {replaced}; it was set back"):
        reader.read_records()
    assert waits == [0.02, 0.04, 0.07, 0.1]
    stores_it = True
    assert len(reader.read_records()) == 2


@pytest.mark.req("SR-024")
def test_branch_that_was_set_back_below_the_stored_head_is_rejected(project):
    older = project.add("workorder.yaml")
    newer = project.add("run.yaml")
    assert len(project.records.read_records()) == 2
    project.git("update-ref", "refs/heads/factory-records", older)
    error = rejected(project)
    assert error.commit == older
    assert newer in error.reason and "set back" in error.reason


@pytest.mark.req("SR-024")
def test_first_commit_must_be_signed_with_the_recording_key_and_add_only_the_readme(tmp_path):
    project = Project(tmp_path)
    project.commit("factory-records", {"README.md": b"Records.\n"}, key=project.human, parents=[])
    assert "recording key" in rejected(project).reason
    project.commit("factory-records", {"README.md": b"Records.\n", PATHS["workorder.yaml"]: fixture("workorder.yaml")},
                   key=project.factory, parents=[])
    assert "only README.md" in rejected(project).reason


@pytest.mark.req("SR-024", "FR-020")
def test_change_approval_under_the_path_of_another_commit_is_rejected(project):
    path = PATHS["approval-change.yaml"].replace(APPROVED_COMMIT, "1" * 40)
    commit = project.commit("factory-records", {path: fixture("approval-change.yaml")}, key=project.human)
    error = rejected(project)
    assert error.commit == commit
    assert APPROVED_COMMIT in error.reason


@pytest.mark.req("SR-024")
def test_record_that_does_not_conform_to_its_format_is_rejected_with_the_reason(project):
    content = fixture("blocker.yaml").replace(b"by: factory", b"by: factory\ncolour: red")
    commit = project.add("blocker.yaml", content=content)
    error = rejected(project)
    assert error.commit == commit
    assert "colour" in error.reason


@pytest.mark.req("SR-024")
def test_principal_without_a_role_makes_the_basis_of_trust_invalid(project):
    signers = project.signers + f"somebody {public(project.stranger)}\n".encode()
    main = project.commit("main", {".factory/allowed_signers": signers})
    error = rejected(project)
    assert error.commit == main
    assert "role" in error.reason


# ---------------------------------------------------------------- writing

@pytest.mark.req("DR-001", "SR-024")
def test_write_record_adds_one_signed_commit_with_only_this_file_and_touches_no_working_tree(project):
    before = project.head()
    commit = project.records.write_record(project.source("workorder.yaml"), PATHS["workorder.yaml"], project.factory)
    assert project.head() == commit
    assert project.git("rev-parse", f"{commit}^") == before
    assert project.git("diff-tree", "--no-commit-id", "--name-status", "-r", commit) == f"A\t{PATHS['workorder.yaml']}"
    assert project.git("symbolic-ref", "HEAD") == "refs/heads/main"
    assert project.git("status", "--porcelain") == ""
    (record,) = project.records.read_records()
    assert (record.commit, record.signer) == (commit, "factory@role-factory")
    assert project.git("cat-file", "blob", f"{commit}:{PATHS['workorder.yaml']}").encode() + b"\n" == fixture("workorder.yaml")


@pytest.mark.req("FR-020", "FR-023", "SR-006")
def test_approval_is_written_with_the_human_key_that_the_caller_passes(project):
    commit = project.records.write_record(project.source("approval-change.yaml"), PATHS["approval-change.yaml"], project.human)
    (record,) = project.records.read_records()
    assert (record.commit, record.signer, record.kind) == (commit, "owner@role-human", "approval")


@pytest.mark.req("DR-001")
def test_write_record_adds_an_evidence_folder_in_one_commit(project):
    folder = project.tmp / "input" / "evidence"
    folder.mkdir(parents=True)
    for path, content in evidence_files().items():
        (folder / path.rsplit("/", 1)[1]).write_bytes(content)
    commit = project.records.write_record(folder, EVIDENCE_FOLDER, project.factory)
    assert len(project.git("diff-tree", "--no-commit-id", "--name-only", "-r", commit).splitlines()) == 4
    (record,) = project.records.read_records()
    assert record.kind == "evidence"


@pytest.mark.req("SR-006", "FR-023")
def test_write_record_refuses_a_human_record_with_the_recording_key(project):
    before = project.head()
    with pytest.raises(WriteRefused, match="human key"):
        project.records.write_record(project.source("approval-states.yaml"), PATHS["approval-states.yaml"], project.factory)
    assert project.head() == before


@pytest.mark.req("SR-024")
def test_write_record_refuses_a_factory_record_with_a_human_key(project):
    before = project.head()
    with pytest.raises(WriteRefused, match="recording key"):
        project.records.write_record(project.source("workorder.yaml"), PATHS["workorder.yaml"], project.human)
    assert project.head() == before


@pytest.mark.req("SR-005", "FR-023")
def test_write_record_refuses_the_key_of_another_human_and_a_human_who_is_not_an_approver(project):
    with pytest.raises(WriteRefused, match="belongs to guest@role-human"):
        project.records.write_record(project.source("decision.yaml"), PATHS["decision.yaml"], project.guest)
    content = fixture("decision.yaml").replace(b"by: owner@role-human", b"by: guest@role-human")
    with pytest.raises(WriteRefused, match="not an approver"):
        project.records.write_record(project.source("decision.yaml", content), PATHS["decision.yaml"], project.guest)
    with pytest.raises(WriteRefused, match="not in .factory/allowed_signers"):
        project.records.write_record(project.source("decision.yaml"), PATHS["decision.yaml"], project.stranger)
    assert project.head() == project.root


@pytest.mark.req("SR-006")
@pytest.mark.skipif(sys.platform == "win32", reason="needs a POSIX shell script as SSH_ASKPASS")
def test_human_key_with_a_passphrase_cannot_sign_without_the_passphrase(project, monkeypatch):
    """An automatic step has no terminal and no passphrase: nothing is written."""
    locked = keygen(project.keys, "locked", passphrase="a throwaway passphrase")
    signers = project.signers.replace(public(project.human).encode(), public(locked).encode())
    project.commit("main", {".factory/allowed_signers": signers})
    askpass = project.tmp / "askpass.sh"
    askpass.write_text("#!/bin/sh\nexit 1\n")
    askpass.chmod(0o755)
    monkeypatch.setenv("SSH_ASKPASS", str(askpass))
    monkeypatch.setenv("SSH_ASKPASS_REQUIRE", "force")
    with pytest.raises(WriteRefused, match="could not be signed"):
        project.records.write_record(project.source("approval-states.yaml"), PATHS["approval-states.yaml"], locked)
    assert project.head() == project.root


@pytest.mark.req("SR-024")
def test_write_record_writes_nothing_when_the_branch_is_invalid(project):
    bad = project.commit("factory-records", {PATHS["blocker.yaml"]: fixture("blocker.yaml")})   # unsigned
    with pytest.raises(RecordsInvalid) as info:
        project.records.write_record(project.source("workorder.yaml"), PATHS["workorder.yaml"], project.factory)
    assert info.value.commit == bad
    assert project.head() == bad


@pytest.mark.req("SR-024")
def test_write_record_never_overwrites_and_never_reuses_an_identifier(project):
    project.records.write_record(project.source("workorder.yaml"), PATHS["workorder.yaml"], project.factory)
    head = project.head()
    with pytest.raises(WriteRefused, match="already exists"):
        project.records.write_record(project.source("workorder.yaml"), PATHS["workorder.yaml"], project.factory)
    assert project.head() == head


@pytest.mark.req("SR-024")
def test_write_record_refuses_a_path_that_does_not_fit_kind_or_identifier(project):
    for path in ("blockers/WO-20261124T201503Z-3f9a0c.yaml", "workorders/WO-20261124T201503Z-000000.yaml", "workorder.yaml"):
        with pytest.raises(WriteRefused):
            project.records.write_record(project.source("workorder.yaml"), path, project.factory)
    with pytest.raises(WriteRefused, match="approves the commit"):
        project.records.write_record(project.source("approval-change.yaml"),
                                     PATHS["approval-change.yaml"].replace(APPROVED_COMMIT, "2" * 40), project.human)
    with pytest.raises(WriteRefused, match="approvals/changes"):
        project.records.write_record(project.source("approval-change.yaml"),
                                     "approvals/states/APR-20261124T210000Z-aa11bb.yaml", project.human)
    assert project.head() == project.root


@pytest.mark.req("FR-007")
def test_write_record_refuses_a_record_that_does_not_conform_and_names_the_reason(project):
    source = project.source("blocker.yaml", fixture("blocker.yaml").replace(b"by: factory", b"by: factory\ncolour: red"))
    with pytest.raises(RecordError) as info:
        project.records.write_record(source, PATHS["blocker.yaml"], project.factory)
    assert "colour" in info.value.reason
    assert project.head() == project.root


# ---------------------------------------------------------------- pushing

@pytest.fixture
def remote(project):
    bare = project.tmp / "remote.git"
    subprocess.run(["git", "init", "--quiet", "--bare", "--initial-branch=main", str(bare)], check=True)
    project.git("remote", "add", "origin", str(bare))
    project.git("push", "--quiet", "origin", "main")
    return bare


def other_place(project, remote):
    """A second clone of the project, as on another machine, with its own stored head."""
    path = project.tmp / "other"
    subprocess.run(["git", "clone", "--quiet", str(remote), str(path)], check=True)
    subprocess.run(["git", "-C", str(path), "config", "core.autocrlf", "false"], check=True)
    subprocess.run(["git", "-C", str(path), "branch", "--quiet", "factory-records", "origin/factory-records"], check=True)
    return RecordsBranch(path, head_file=project.tmp / "other-state" / "records-head")


@pytest.mark.req("DR-001")
def test_push_records_pushes_the_branch(project, remote):
    project.records.write_record(project.source("workorder.yaml"), PATHS["workorder.yaml"], project.factory)
    head = project.records.push_records("origin")
    assert head == project.head()
    assert subprocess.run(["git", "-C", str(remote), "rev-parse", "refs/heads/factory-records"],
                          capture_output=True, text=True).stdout.strip() == head


@pytest.mark.req("DR-001", "SR-024")
def test_push_records_succeeds_after_the_remote_moved_by_one_valid_commit(project, remote):
    project.records.push_records("origin")
    other = other_place(project, remote)
    theirs = other.write_record(project.source("blocker.yaml"), PATHS["blocker.yaml"], project.factory)
    other.push_records("origin")

    mine = project.records.write_record(project.source("workorder.yaml"), PATHS["workorder.yaml"], project.factory)
    head = project.records.push_records("origin", signing_key=project.factory)

    assert head == project.head() != mine
    assert project.git("rev-parse", f"{head}^") == theirs
    assert subprocess.run(["git", "-C", str(remote), "rev-parse", "refs/heads/factory-records"],
                          capture_output=True, text=True).stdout.strip() == head
    records = project.records.read_records()
    assert [r.kind for r in records] == ["blocker", "workorder"]
    assert records[1].signer == "factory@role-factory"


@pytest.mark.req("SR-024")
def test_push_records_fails_with_the_reason_when_the_remote_moved_by_an_invalid_commit(project, remote):
    project.records.push_records("origin")
    forged = project.tmp / "forged"
    subprocess.run(["git", "clone", "--quiet", "--branch", "factory-records", str(remote), str(forged)], check=True)
    subprocess.run(["git", "-C", str(forged), "-c", "user.name=Test", "-c", "user.email=test@example.invalid",
                    "-c", "commit.gpgsign=false", "-c", "core.autocrlf=false", "commit", "--quiet", "--allow-empty", "-m", "unsigned"], check=True)
    subprocess.run(["git", "-C", str(forged), "push", "--quiet", "origin", "factory-records"], check=True)
    bad = subprocess.run(["git", "-C", str(forged), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()

    project.records.write_record(project.source("workorder.yaml"), PATHS["workorder.yaml"], project.factory)
    local = project.head()
    with pytest.raises(RecordsInvalid) as info:
        project.records.push_records("origin", signing_key=project.factory)
    assert info.value.commit == bad
    assert project.head() == local


@pytest.mark.req("SR-024")
def test_push_records_needs_a_key_when_the_remote_moved(project, remote):
    project.records.push_records("origin")
    other = other_place(project, remote)
    other.write_record(project.source("blocker.yaml"), PATHS["blocker.yaml"], project.factory)
    other.push_records("origin")
    project.records.write_record(project.source("workorder.yaml"), PATHS["workorder.yaml"], project.factory)
    local = project.head()
    with pytest.raises(PushFailed, match="signing key"):
        project.records.push_records("origin")
    assert project.head() == local


# ------------------------------------------------------------ stored head

@pytest.mark.support
def test_stored_head_lies_outside_the_repository_under_the_state_folder(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "state"))
    repo = tmp_path / "somewhere" / "trusscalc"
    file = default_head_file(repo)
    assert file.name == "records-head"
    assert file.parent.name.startswith("trusscalc-")
    assert file.parent.parent == tmp_path / "state" / "factory"
    assert repo.resolve() not in file.resolve().parents
    monkeypatch.delenv("XDG_STATE_HOME")
    assert default_head_file(repo).parent.parent == Path.home() / ".local" / "state" / "factory"


# ------------------------------------------------- rejection of a change

@pytest.mark.req("FR-034", "FR-023")
def test_rejection_of_a_change_is_written_with_the_human_key_and_read_with_its_reason(project):
    commit = project.records.write_record(project.source("rejection.yaml"), PATHS["rejection.yaml"], project.human)
    (record,) = project.records.read_records()
    assert (record.commit, record.signer, record.kind) == (commit, "owner@role-human", "rejection")
    assert record.data["covers"] == [{"kind": "change", "ref": "TASK-0001", "commit": APPROVED_COMMIT}]
    assert record.data["reason"].strip()


@pytest.mark.req("FR-034", "SR-006", "FR-023")
def test_rejection_is_refused_with_the_recording_key_and_from_a_human_who_is_not_an_approver(project):
    before = project.head()
    with pytest.raises(WriteRefused, match="human key"):
        project.records.write_record(project.source("rejection.yaml"), PATHS["rejection.yaml"], project.factory)
    content = fixture("rejection.yaml").replace(b"by: owner@role-human", b"by: guest@role-human")
    with pytest.raises(WriteRefused, match="not an approver"):
        project.records.write_record(project.source("rejection.yaml", content), PATHS["rejection.yaml"], project.guest)
    assert project.head() == before
    forged = project.commit("factory-records", {PATHS["rejection.yaml"]: fixture("rejection.yaml")}, key=project.factory)
    error = rejected(project)
    assert error.commit == forged and "role human" in error.reason


@pytest.mark.req("FR-034", "SR-024")
def test_rejection_under_the_path_of_another_commit_and_without_a_reason_is_refused(project):
    before = project.head()
    with pytest.raises(WriteRefused, match="rejects the commit"):
        project.records.write_record(project.source("rejection.yaml"),
                                     PATHS["rejection.yaml"].replace(APPROVED_COMMIT, "1" * 40), project.human)
    content = fixture("rejection.yaml").replace(b"reason: The change", b"reason: ''  # The change")
    with pytest.raises(RecordError, match="reason"):
        project.records.write_record(project.source("rejection.yaml", content), PATHS["rejection.yaml"], project.human)
    with pytest.raises(WriteRefused, match="does not fit"):
        project.records.write_record(project.source("rejection.yaml"),
                                     PATHS["approval-change.yaml"].replace("APR-20261124T210000Z-aa11bb", "REJ-20261124T211500Z-c0ffee"),
                                     project.human)
    assert project.head() == before


@pytest.mark.req("SR-024")
def test_signing_key_given_as_a_relative_path_is_found_from_where_the_caller_stands(project, monkeypatch):
    """Git runs inside the repository; a relative path of the key in a Git option would be read from there."""
    monkeypatch.chdir(project.keys.parent)
    relative = Path(project.keys.name) / project.factory.name
    assert not relative.is_absolute() and not (project.repo / relative).exists()
    commit = project.records.write_record(project.source("workorder.yaml"), PATHS["workorder.yaml"], relative)
    (record,) = project.records.read_records()
    assert (record.commit, record.signer) == (commit, "factory@role-factory")
    assert project.records.principal_of(str(relative)) == "factory@role-factory"


# ------------------------------------- retiring a key, and times that only increase

def utc(seconds):
    from datetime import datetime, timezone
    return datetime.fromtimestamp(seconds, timezone.utc).strftime("%Y%m%d%H%M%SZ")


def commit_time(project, commit):
    return int(project.git("log", "-1", "--format=%ct", commit))


def retire_factory_key(project, valid_before, new_key=None):
    """The owner changes the list of signers on the default branch: the recording key counts only until a time."""
    new_key = new_key or project.stranger
    signers = (f"owner@role-human {public(project.human)}\n"
               f'factory@role-factory valid-before="{valid_before}" {public(project.factory)}\n'
               f"recorder@role-factory {public(new_key)}\n").encode()
    project.commit("main", {".factory/allowed_signers": signers})
    return new_key


def both_read(project, head=None):
    """What the core and the rule for a merge read from the branch; they must agree."""
    from factory import merge_rule
    signers = project.tmp / "signers-now"
    signers.write_bytes(project.git("show", "main:.factory/allowed_signers").encode() + b"\n")
    core = [(r.id, r.signer) for r in project.records.read_records()] if head is None else None
    rule = [(e.id, e.signer) for e in merge_rule.read_records(project.repo, head or "refs/heads/factory-records", signers,
                                                              ("owner@role-human",))]
    assert core is None or core == rule
    return rule


def both_refuse(project, word):
    from factory import merge_rule
    assert word in rejected(project).reason
    signers = project.tmp / "signers-now"
    signers.write_bytes(project.git("show", "main:.factory/allowed_signers").encode() + b"\n")
    with pytest.raises(merge_rule.RuleError, match=word):
        merge_rule.read_records(project.repo, "refs/heads/factory-records", signers, ("owner@role-human",))


@pytest.mark.req("SR-024", "DR-002")
def test_key_taken_off_the_list_makes_the_history_invalid_but_a_retired_key_keeps_it(project):
    project.add("workorder.yaml")
    last = project.add("run.yaml")
    assert len(both_read(project)) == 2
    removed = (f"owner@role-human {public(project.human)}\nrecorder@role-factory {public(project.stranger)}\n").encode()
    project.commit("main", {".factory/allowed_signers": removed})
    both_refuse(project, "no good signature of a permitted signer")          # every record the key signed is lost

    new_key = retire_factory_key(project, utc(commit_time(project, last)))
    assert [signer for _, signer in both_read(project)] == ["factory@role-factory"] * 2      # the history stays valid
    project.records.write_record(project.source("blocker.yaml"), PATHS["blocker.yaml"], new_key)
    assert [signer for _, signer in both_read(project)][-1] == "recorder@role-factory"


@pytest.mark.req("SR-024", "SR-006")
def test_retired_key_signs_nothing_that_counts_whatever_time_its_commit_claims(project):
    project.add("workorder.yaml")
    last = project.add("run.yaml")
    retired_at = commit_time(project, last)
    retire_factory_key(project, utc(retired_at))
    before = project.head()

    with pytest.raises(WriteRefused, match="would make the records invalid"):          # through the factory
        project.records.write_record(project.source("blocker.yaml"), PATHS["blocker.yaml"], project.factory)
    assert project.head() == before

    blocker = {PATHS["blocker.yaml"]: fixture("blocker.yaml")}
    project.commit("factory-records", blocker, key=project.factory)                     # by hand, at the honest time
    both_refuse(project, "no good signature of a permitted signer")
    project.git("update-ref", "refs/heads/factory-records", before)

    for when in (retired_at, retired_at - 3600):                                        # dated back to when the key counted
        project.commit("factory-records", blocker, key=project.factory, when=when)
        both_refuse(project, "the times of the records branch must only increase")
        project.git("update-ref", "refs/heads/factory-records", before)
    assert len(both_read(project)) == 2


@pytest.mark.req("SR-024")
def test_commit_times_of_the_records_branch_must_increase_and_the_factory_writes_them_so(project):
    first = project.records.write_record(project.source("workorder.yaml"), PATHS["workorder.yaml"], project.factory)
    second = project.records.write_record(project.source("run.yaml"), PATHS["run.yaml"], project.factory)
    third = project.records.write_record(project.source("blocker.yaml"), PATHS["blocker.yaml"], project.factory)
    times = [commit_time(project, c) for c in (project.root, first, second, third)]
    assert times == sorted(set(times)), times                    # strictly increasing, also within one second
    project.commit("factory-records", {PATHS["decision.yaml"]: fixture("decision.yaml")}, key=project.human, when=times[-1])
    both_refuse(project, "the times of the records branch must only increase")


@pytest.mark.req("SR-024")
def test_retired_key_is_judged_the_same_in_every_time_zone(project, monkeypatch):
    """Git compares in local time; the factory runs it in UTC. A reader east or west of UTC must see the same."""
    project.add("workorder.yaml")
    last = project.add("run.yaml")
    retire_factory_key(project, utc(commit_time(project, last)))
    for zone in ("Asia/Tokyo", "America/Los_Angeles", "UTC"):
        monkeypatch.setenv("TZ", zone)
        assert len(both_read(project)) == 2
    retire_factory_key(project, utc(commit_time(project, last) - 1))                    # one second before its last record
    for zone in ("Asia/Tokyo", "America/Los_Angeles", "UTC"):
        monkeypatch.setenv("TZ", zone)
        both_refuse(project, "no good signature of a permitted signer")


@pytest.mark.req("SR-024")
@pytest.mark.parametrize("option,accepted", [
    ('valid-before="20261127120000Z"', True),
    ('valid-after="20261127120000Z"', True),
    ('namespaces="git",valid-before="20261127120000Z"', True),
    ('valid-before="20261127120000"', False),            # local time: every reader would judge differently
    ('valid-before="20261127"', False),
    ('valid-before="20261127120000Z",cert-authority', False),
    ('cert-authority', False),
])
def test_only_whole_times_in_utc_are_allowed_as_limits_of_a_key(project, option, accepted):
    from factory import merge_rule
    from factory.records_branch import _parse_signers
    text = f"factory@role-factory {option} {public(project.factory)}\n".encode()
    for parse in (_parse_signers, merge_rule.parse_signers):
        if accepted:
            assert parse(text) == {public(project.factory).split()[1]: "factory@role-factory"}
        else:
            with pytest.raises(ValueError, match="is not allowed"):
                parse(text)


# ------------------------------------------------ times in the future (ADR-0008, point 2)

@pytest.mark.req("SR-024")
def test_gc18_commit_dated_far_in_the_future_is_refused_by_core_and_rule_alike(project):
    import time
    from factory import merge_rule, records_branch
    assert merge_rule.FUTURE_TOLERANCE == records_branch.FUTURE_TOLERANCE == 600
    project.add("workorder.yaml")
    before = project.head()
    run = {PATHS["run.yaml"]: fixture("run.yaml")}

    for ahead in (700, 86400, 10 * 365 * 86400):                                                   # correctly signed, but not yet
        project.commit("factory-records", run, key=project.factory, when=int(time.time()) + ahead)
        both_refuse(project, "lies in the future")
        with pytest.raises(RecordsInvalid):                                                        # and nothing is added to it
            project.records.write_record(project.source("blocker.yaml"), PATHS["blocker.yaml"], project.factory)
        project.git("update-ref", "refs/heads/factory-records", before)
    assert len(both_read(project)) == 1
    project.commit("factory-records", run, key=project.factory, when=int(time.time()) + 300)       # within the tolerance
    assert len(both_read(project)) == 2


@pytest.mark.req("SR-024")
def test_gc18_the_time_of_the_check_decides_not_the_time_of_the_commit(project):
    """The same history is refused while its last time is ahead of the reader, and read once the reader has reached it."""
    from factory import merge_rule
    last = project.add("workorder.yaml")
    stamp = commit_time(project, last)
    signers = project.tmp / "signers-now"
    signers.write_bytes(project.git("show", "main:.factory/allowed_signers").encode() + b"\n")

    def rule(now):
        return merge_rule.read_records(project.repo, "refs/heads/factory-records", signers, ("owner@role-human",), now=now)

    def core(now, name):
        return RecordsBranch(project.repo, head_file=project.tmp / name / "records-head", clock=lambda: now)

    assert len(rule(stamp - 600)) == 1                                       # exactly the tolerance
    assert len(core(stamp - 600, "on-time").read_records()) == 1
    with pytest.raises(merge_rule.RuleError, match="lies in the future"):
        rule(stamp - 601)
    with pytest.raises(RecordsInvalid) as info:
        core(stamp - 601, "early").read_records()
    assert "lies in the future" in info.value.reason


@pytest.mark.req("SR-024")
def test_writer_waits_instead_of_dating_a_record_forward(project):
    """The head lies five minutes ahead of the writer's clock: the next record must be later, so the writer waits."""
    from factory import records_branch
    last = project.add("workorder.yaml")
    head_time = commit_time(project, last)

    class Time:
        def __init__(self, now):
            self.now, self.waits = now, []

        def clock(self):
            return self.now

        def sleep(self, seconds):
            assert seconds > 0
            self.waits.append(seconds)
            self.now += seconds

    time = Time(head_time - 300)
    slow = RecordsBranch(project.repo, head_file=project.tmp / "slow-state" / "records-head", clock=time.clock, sleep=time.sleep)
    written = slow.write_record(project.source("run.yaml"), PATHS["run.yaml"], project.factory)
    assert commit_time(project, written) == head_time + 1                    # one second after its parent, no further
    assert sum(time.waits) == 300 + 1 - records_branch.WRITE_AHEAD           # it waited until that is at most a minute ahead
    assert commit_time(project, written) - time.now <= records_branch.WRITE_AHEAD

    time.waits.clear()                                                       # a head within a minute: no wait
    time.now = commit_time(project, written) - 30
    second = slow.write_record(project.source("blocker.yaml"), PATHS["blocker.yaml"], project.factory)
    assert time.waits == [] and commit_time(project, second) == commit_time(project, written) + 1
    time.now += 3600                                                         # a head in the past: the present time
    third = slow.write_record(project.source("decision.yaml"), PATHS["decision.yaml"], project.human)
    assert time.waits == [] and commit_time(project, third) == int(time.now)


@pytest.mark.req("SR-024", "DR-002")
def test_gc16_after_a_key_is_retired_every_record_it_signed_before_still_verifies(project):
    """Both keys are retired at the time of their last record; nothing of the history is lost, for core and rule."""
    commits = [project.add(name) for name in ("workorder.yaml", "run.yaml", "blocker.yaml", "decision.yaml")]
    earlier = both_read(project)
    assert [signer for _, signer in earlier] == ["factory@role-factory"] * 3 + ["owner@role-human"]
    new_factory, new_human = keygen(project.keys, "factory-2"), keygen(project.keys, "human-2")
    limit = utc(commit_time(project, commits[-1]))
    signers = (f'owner@role-human valid-before="{limit}" {public(project.human)}\n'
               f'factory@role-factory valid-before="{limit}" {public(project.factory)}\n'
               f"owner@role-human {public(new_human)}\n"
               f"factory@role-factory {public(new_factory)}\n").encode()
    project.commit("main", {".factory/allowed_signers": signers})
    assert both_read(project) == earlier                                     # every record, with the signer it had
    head = project.head()
    with pytest.raises(WriteRefused):                                        # and the retired key adds nothing
        project.records.write_record(project.source("approval-states.yaml"), PATHS["approval-states.yaml"], project.human)
    assert project.head() == head
