"""A temporary project repository with throwaway keys, for tests of records and status.

No real key is used: every key is made with ssh-keygen in the temporary folder of
the test. Commits are built with Git plumbing, independently of the code under test,
so that forged and invalid commits can be made as well.
"""

import os
import subprocess
import tempfile
from pathlib import Path

from factory.records_branch import RecordsBranch

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "records" / "valid"
IDENTITY = {"GIT_AUTHOR_NAME": "Test", "GIT_AUTHOR_EMAIL": "test@example.invalid",
            "GIT_COMMITTER_NAME": "Test", "GIT_COMMITTER_EMAIL": "test@example.invalid"}

APPROVED_COMMIT = "9a0b1c2d3e4f5a6b7c8d9e0f1a2b3c4d5e6f7a8b"
# name of the fixture -> path on the records branch
PATHS = {
    "approval-states.yaml": "approvals/states/APR-20261124T201000Z-1a2b3c.yaml",
    "approval-plan.yaml": "approvals/states/APR-20261213T101000Z-2b3c4d.yaml",
    "approval-change.yaml": f"approvals/changes/{APPROVED_COMMIT}/APR-20261124T210000Z-aa11bb.yaml",
    "rejection.yaml": f"rejections/changes/{APPROVED_COMMIT}/REJ-20261124T211500Z-c0ffee.yaml",
    "workorder.yaml": "workorders/WO-20261124T201503Z-3f9a0c.yaml",
    "run.yaml": "runs/RUN-20261124T201503Z-3f9a0c.yaml",
    "blocker.yaml": "blockers/BLK-20261124T204000Z-4a5b6c.yaml",
    "decision.yaml": "decisions/DEC-20261124T205000Z-7d8e9f.yaml",
    "plan-control.yaml": "plan-controls/PLC-20261213T120000Z-3c4d5e.yaml",
    "role-run.yaml": "role-runs/RR-20261124T204410Z-4d5e6f.yaml",
    "review.yaml": "reviews/REV-20261124T204452Z-5e6f7a.yaml",
    "stop.yaml": "stops/STP-20261226T090000Z-6a7b8c.yaml",
}
EVIDENCE_FOLDER = "evidence/EV-20261124T203000Z-0d1e2f"

FRAME = b"""schema: factory/frame/1
project: trusscalc
owner: owner@role-human
approvers: [owner@role-human]
confidentiality: open
agent: claude-code
"""


def fixture(name):
    return (FIXTURES / name).read_bytes().replace(b"\r\n", b"\n")


def evidence_files(folder=EVIDENCE_FOLDER):
    return {f"{folder}/evidence.yaml": fixture("evidence.yaml"),
            f"{folder}/result.json": fixture("result.json"),
            f"{folder}/bundle.jsonl": b'{"bundle": "example"}\n',
            f"{folder}/trusted_root.jsonl": b'{"root": "example"}\n'}


def keygen(folder, name, passphrase=""):
    key = folder / name
    subprocess.run(["ssh-keygen", "-q", "-t", "ed25519", "-N", passphrase, "-C", "", "-f", str(key)], check=True)
    return key


def public(key):
    return " ".join(Path(str(key) + ".pub").read_text(encoding="utf-8").split()[:2])


def signed_policy(key, content, folder):
    """The detached signature of a policy, as the owner makes it: `ssh-keygen -Y sign -n factory-policy` (ADR-0013)."""
    folder.mkdir(parents=True, exist_ok=True)
    file = Path(tempfile.mkdtemp(dir=folder)) / "policy.yaml"     # ssh-keygen writes no second signature over a first
    file.write_bytes(content)
    subprocess.run(["ssh-keygen", "-Y", "sign", "-f", str(key), "-n", "factory-policy", str(file)], check=True, capture_output=True)
    return file.with_name("policy.yaml.sig").read_bytes()


class Project:
    """A temporary project repository with a default branch and a records branch."""

    def __init__(self, tmp_path, name="project"):
        self.tmp = tmp_path
        self.repo = tmp_path / name
        self.keys = tmp_path / "keys"
        self.keys.mkdir(exist_ok=True)
        self.human = keygen(self.keys, "human")
        self.factory = keygen(self.keys, "factory")
        self.guest = keygen(self.keys, "guest")        # a human who is not an approver
        self.stranger = keygen(self.keys, "stranger")  # a key that is in no list
        self.repo.mkdir()
        self.git("init", "--quiet", "--initial-branch=main")
        self.git("config", "core.autocrlf", "false")
        self.git("config", "commit.gpgsign", "false")
        self.git("config", "gpg.format", "ssh")                         # the owner's clone signs with the human key already
        self.git("config", "user.signingkey", f"{self.human}.pub")
        self.signers = (f"owner@role-human {public(self.human)}\n"
                        f"factory@role-factory {public(self.factory)}\n"
                        f"guest@role-human {public(self.guest)}\n").encode()
        # signed with the human key, as the owner signs the commit that adds the frame (github-and-ci.md, 8.2)
        self.commit("main", {".factory/frame.yaml": FRAME, ".factory/allowed_signers": self.signers,
                             "README.md": b"project\n"}, parents=[], key=self.human)
        self.git("symbolic-ref", "HEAD", "refs/heads/main")
        self.git("reset", "--quiet", "--hard", "main")
        self.root = self.commit("factory-records", {"README.md": b"Records of the factory.\n"},
                                key=self.factory, parents=[])
        self.records = RecordsBranch(self.repo, head_file=tmp_path / f"{name}-state" / "records-head")

    def git(self, *args, env=None, stdin=None, check=True):
        result = subprocess.run(["git", "-C", str(self.repo), *args], input=stdin,
                                env={**os.environ, **IDENTITY, **(env or {})}, capture_output=True)
        if check and result.returncode != 0:
            raise AssertionError(f"git {' '.join(args)}: {result.stderr.decode(errors='replace')}")
        return result.stdout.decode().strip()

    def head(self, branch="factory-records"):
        return self.git("rev-parse", f"refs/heads/{branch}")

    def tree(self, parent, files):
        """Tree of `parent` with the files changed: bytes add or replace, None removes, (mode, bytes) sets a mode."""
        index = {"GIT_INDEX_FILE": str(self.tmp / "test-index")}
        (self.tmp / "test-index").unlink(missing_ok=True)
        if parent:
            self.git("read-tree", parent, env=index)
        for path, content in files.items():
            if content is None:
                self.git("update-index", "--force-remove", path, env=index)
                continue
            mode, data = content if isinstance(content, tuple) else ("100644", content)
            blob = self.git("hash-object", "-w", "--no-filters", "--stdin", stdin=data)
            self.git("update-index", "--add", "--cacheinfo", f"{mode},{blob},{path}", env=index)
        return self.git("write-tree", env=index)

    def commit(self, branch, files, key=None, parents=None, move=True, when=None):
        """Commit the files on the branch with plumbing, signed with `key` or unsigned. Returns the commit."""
        if parents is None:
            parents = [self.head(branch)]
        tree = self.tree(parents[0] if parents else None, files)
        args = ["commit-tree", tree, "-m", "test commit"]
        for parent in parents:
            args += ["-p", parent]
        if key:
            args = ["-c", "gpg.format=ssh", "-c", f"user.signingkey={key}", *args, "-S"]
        # One second after the latest parent, as the factory writes its records: the times of the
        # records branch must only increase. `when` sets another time, for the tests of that rule.
        if when is None and parents:
            when = max(int(self.git("log", "-1", "--format=%ct", parent)) for parent in parents) + 1
        dates = {"GIT_AUTHOR_DATE": f"{when} +0000", "GIT_COMMITTER_DATE": f"{when} +0000"} if when is not None else None
        commit = self.git(*args, env=dates)
        if move:
            self.git("update-ref", f"refs/heads/{branch}", commit)
        return commit

    def add(self, name, key=None, content=None):
        """Add one fixture as a record, signed with the key of its role unless another key is given."""
        data = content if content is not None else fixture(name)
        default = self.human if name.startswith(("approval", "decision", "rejection")) else self.factory
        return self.commit("factory-records", {PATHS[name]: data}, key=key or default)

    def source(self, name, content=None):
        """A local file with the content of a fixture, as input of write_record."""
        file = self.tmp / "input" / name
        file.parent.mkdir(exist_ok=True)
        file.write_bytes(content if content is not None else fixture(name))
        return file
