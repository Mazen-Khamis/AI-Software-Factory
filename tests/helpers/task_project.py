"""A temporary project with two approved-able tasks on `main`, for tests of the run lifecycle.

Builds on `Project` (throwaway keys, records branch). The frame names the
adapter `test`, so that the test adapter can be used for the project.
"""

import itertools

import yaml

from factory.status import current_states
from helpers.records_project import FRAME, Project, fixture

TASK = "TASK-0001"
OTHER_TASK = "TASK-0002"
TEST_FILE = "tests/acceptance/test_truss_forces.py"
SUPPORT_FILE = "tests/acceptance/conftest.py"
SOURCE_FILE = "src/trusscalc/forces.py"

TEST_FRAME = FRAME.replace(b"agent: claude-code", b"agent: test")


class TaskProject(Project):
    def __init__(self, tmp_path, frame=TEST_FRAME):
        super().__init__(tmp_path)
        self.commit("main", {
            ".factory/frame.yaml": frame,
            "requirements/REQ-0001.yaml": fixture("requirement.yaml"),
            "tasks/TASK-0001.yaml": fixture("task.yaml"),
            "tasks/TASK-0002.yaml": fixture("task.yaml").replace(b"id: TASK-0001", b"id: TASK-0002"),
            TEST_FILE: b"def test_forces():\n    assert False, 'not implemented yet'\n",
            SUPPORT_FILE: b"# fixtures of the acceptance tests\n",
            SOURCE_FILE: b"def forces():\n    return []\n",
        })
        self._numbers = itertools.count(1)

    @property
    def main(self):
        return self.head("main")

    def read(self):
        return self.records.read_records()

    def of_kind(self, kind):
        return [r for r in self.read() if r.kind == kind]

    def _new_id(self, kind):
        number = next(self._numbers)
        return f"{kind}-20250101T0000{number:02d}Z-{number:06x}"

    def _write(self, data, path):
        source = self.tmp / "input" / f"{data['id']}.yaml"
        source.parent.mkdir(exist_ok=True)
        source.write_bytes(yaml.safe_dump(data, sort_keys=False).encode("utf-8"))
        self.records.write_record(source, path, self.human)
        return data["id"]

    def approve(self, task=TASK):
        """The owner approves the current states of a task."""
        states = current_states(self.repo, self.main, task)
        data = yaml.safe_load(fixture("approval-states.yaml"))
        data["id"] = self._new_id("APR")
        data["covers"] = [{"kind": kind, "ref": states.refs()[kind], "state": state}
                          for kind, state in states.as_dict().items()]
        return self._write(data, f"approvals/states/{data['id']}.yaml")

    def decide(self, blocker, decision):
        """The owner closes a blocker with `retry` or `abandon`."""
        data = yaml.safe_load(fixture("decision.yaml"))
        data.update(id=self._new_id("DEC"), blocker=blocker, decision=decision,
                    reason="Decided by the owner in a test.")
        return self._write(data, f"decisions/{data['id']}.yaml")
