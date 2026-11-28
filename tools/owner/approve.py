"""Approve the current states of a task, with the human key. Only the owner runs this, on his own machine.

    python approve.py <human key> [--task TASK-0001] [--note TEXT] [--repo-dir FOLDER]

Writes one approval of the states of frame, requirement, task and tests as
they are on `main`, and pushes the records branch. The passphrase of the human
key is asked for once. Read the four states it prints before you confirm with
the passphrase: the approval is your statement that these files are what you
want implemented and tested.
"""

import pathlib
import subprocess
import sys
import tempfile
from datetime import datetime, timezone

import common


def build_parser():
    parser = common.parser(__doc__)
    parser.add_argument("key", metavar="HUMAN_KEY", help="path of your human key")
    parser.add_argument("--task", default="TASK-0001", help="the task whose states are approved (default: TASK-0001)")
    parser.add_argument("--note", default="Approval for the integration tests.", help="the note of the approval")
    return parser


def main(argv=None):
    args = build_parser().parse_args(argv)
    common.require_released_checkout()
    import yaml
    from factory.records import new_record_id
    from factory.records_branch import RecordsBranch
    from factory.status import current_states

    repo = args.repo_dir
    main_head = subprocess.run(["git", "-C", repo, "rev-parse", "refs/heads/main"],
                               capture_output=True, text=True, check=True).stdout.strip()
    records = RecordsBranch(repo)
    states = current_states(repo, main_head, args.task)
    now = datetime.now(timezone.utc)
    approval = {
        "schema": "factory/approval/1",
        "id": new_record_id("APR", [r.id for r in records.read_records()], now),
        "created": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "by": "owner@role-human",
        "covers": [{"kind": k, "ref": states.refs()[k], "state": s} for k, s in states.as_dict().items()],
        "note": args.note,
    }
    for cover in approval["covers"]:
        print("approves:", cover["kind"], cover["ref"], cover["state"])
    with tempfile.TemporaryDirectory() as tmp:
        file = pathlib.Path(tmp) / "approval.yaml"
        file.write_bytes(yaml.safe_dump(approval, sort_keys=False).encode("utf-8"))
        print("approved in commit", records.write_record(file, f"approvals/states/{approval['id']}.yaml", args.key))
    records.push_records("origin")
    return 0


if __name__ == "__main__":
    sys.exit(main())
