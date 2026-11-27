"""A temporary project whose change is verified, for the tests of the rule for a merge and of the merge.

The project has the files the factory ships on its default branch, a completed
agent run of the test adapter, the task branch on the remote, a pull request on
the fake of GitHub with a passed run of `verify-trusted`, and the evidence
record that the core wrote for it. What is missing is the decision of the owner.
"""

import subprocess

import yaml

from factory.adapters import FakeClock, get_adapter
from factory.merge import Merge, shipped_files
from factory.runs import RunController, StartedRun
from factory.verification import Verification
from helpers.fake_github import REPOSITORY, FakeGitHub
from helpers.packages import add_remote, scanner
from helpers.records_project import public
from helpers.task_project import TASK, TaskProject

RUN_NO = 45480000001          # the verification run on the platform
PULL = 7
DONE, OK, BAD = "completed", "success", "failure"


class VerifiedChange:
    def __init__(self, tmp_path, verified=True):
        self.project = TaskProject(tmp_path)
        self.project.commit("main", shipped_files())
        self.remote = add_remote(self.project)
        self.clock = FakeClock()
        adapter = get_adapter("test", clock=self.clock, default_scenario="success")
        self.controller = RunController(self.project.repo, self.project.records, adapter,
                                        self.project.factory, self.clock, scan=scanner())
        self.project.approve()
        started = self.controller.start_task(TASK, self.project.main)
        assert isinstance(started, StartedRun), started
        self.clock.advance(1)
        self.branch = self.controller.advance(started.run_id).branch
        self.run_id = started.run_id
        self.order = self.project.of_kind("workorder")[0].data
        self.run = self.project.of_kind("run")[0].data
        self.head = self.run["implementation_commit"]
        self.base = self.order["base_commit"]
        self.new_github()
        if verified:
            step = self.verification.advance(self.run_id)
            assert step.action == "evidence written: passed", step
            self.evidence = step.written[0]
            self.github.calls.clear()
        self.verified_records = self.project.head()       # the records branch before any decision of the owner

    def new_github(self, attempts=((DONE, OK),)):
        """A fresh fake of GitHub: the open pull request, a completed verification, its result, rule and check."""
        self.github = FakeGitHub({self.branch: self.head})
        self.github.remote = self.remote
        self.github.pulls.append({"number": PULL, "state": "open", "title": f"{TASK} {self.run_id}", "body": "",
                                  "base": {"ref": "main"}, "head": {"ref": self.branch, "sha": self.head},
                                  "html_url": f"https://github.com/owner/trusscalc/pull/{PULL}"})
        self.github.add_run(RUN_NO, PULL, self.head, attempts)
        self.github.add_result(RUN_NO, self.result(run={"id": RUN_NO, "attempt": len(attempts)}))
        self.github.set_up(public(self.project.human))
        self.github.add_check(self.head, "verify-trusted")
        self.verification = Verification(self.project.repo, self.project.records, self.github,
                                         self.project.factory, self.clock)
        self.merge = Merge(self.project.repo, self.project.records, self.github, self.clock)
        return self.github

    def result(self, **changes):
        """The result file of an honest, passed verification of this change."""
        data = {"schema": "factory/result/1", "repository_id": REPOSITORY["id"], "run": {"id": RUN_NO, "attempt": 1},
                "task": TASK, "run_ref": self.run_id, "pull_request": PULL, "implementation_commit": self.head,
                "definition_commit": self.base, "test_state": self.order["starts_from"]["states"]["tests"],
                "result": "passed", "environment": {"runner": "ubuntu-24.04", "python": "3.12.16"},
                "tests": {"total": 3, "failed": 0, "errors": 0, "skipped": 0}}
        data.update(changes)
        return data

    # ------------------------------------------------------------ decisions

    def approve(self):
        """The owner approves the change; returns the identifier of the approval."""
        return self.merge.approve_change(self.run_id, self.project.human).written[0]

    def gate_passes(self, conclusion="success", started="2026-11-25T10:20:00Z", **more):
        """`approval-gate` ran on the head and ended with this conclusion."""
        self.github.add_check(self.head, "approval-gate", conclusion, started=started, **more)

    # ------------------------------------------------- records made by hand

    def signers_file(self, commit=None):
        """The list of signers of the default branch, as a file outside the repository."""
        file = self.project.tmp / "signers-for-the-rule"
        shown = subprocess.run(["git", "-C", str(self.project.repo), "show",
                                f"{commit or self.project.main}:.factory/allowed_signers"], capture_output=True, check=True)
        file.write_bytes(shown.stdout)
        return file

    def stored(self, path, commit=None):
        """Content of a file of the records branch."""
        return subprocess.run(["git", "-C", str(self.project.repo), "show", f"{commit or self.project.head()}:{path}"],
                              capture_output=True, check=True).stdout

    def forged_evidence(self, evidence_id, parent=None, key=None, result_file=None, **changes):
        """An evidence record like the real one, with fields changed, added by a commit that moves no branch.

        Signed with the recording key unless another key is given: what someone
        who holds that key could write. `result_file` replaces the result file.
        """
        folder = f"evidence/{self.evidence}"
        data = yaml.safe_load(self.stored(f"{folder}/evidence.yaml", self.verified_records))
        data.update(id=evidence_id, **changes)
        files = {f"evidence/{evidence_id}/evidence.yaml": yaml.safe_dump(data, sort_keys=False).encode("utf-8"),
                 f"evidence/{evidence_id}/result.json": result_file or self.stored(f"{folder}/result.json", self.verified_records),
                 f"evidence/{evidence_id}/bundle.jsonl": self.stored(f"{folder}/bundle.jsonl", self.verified_records),
                 f"evidence/{evidence_id}/trusted_root.jsonl": self.stored(f"{folder}/trusted_root.jsonl", self.verified_records)}
        return self.project.commit("factory-records", files, key=key or self.project.factory,
                                   parents=[parent or self.verified_records], move=False)

    def forged_approval(self, approval_id, parent, key=None, by="owner@role-human", commit=None, evidence=None):
        """An approval of the change, added by a commit that moves no branch. Signed with the human key unless another is given."""
        commit = commit or self.head
        data = {"schema": "factory/approval/1", "id": approval_id, "created": "2026-11-25T10:10:00Z", "by": by,
                "covers": [{"kind": "change", "ref": TASK, "commit": commit, "evidence": evidence or self.evidence}]}
        return self.project.commit("factory-records", {f"approvals/changes/{commit}/{approval_id}.yaml":
                                                       yaml.safe_dump(data, sort_keys=False).encode("utf-8")},
                                   key=key or self.project.human, parents=[parent], move=False)
