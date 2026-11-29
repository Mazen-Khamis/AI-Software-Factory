"""Decide on a blocker, with the human key. Only the owner runs this, on his own machine.

    python decide.py <human key> <BLK-…> retry|abandon "<reason>" [--repo-dir FOLDER]

`retry` allows a new start of the task; `abandon` allows one only after a new
approval of its states. Writes the decision record and pushes the records
branch. Refuses a blocker that does not exist and one that has a decision
already. The blocker record itself is never changed.
"""

import pathlib
import sys
import tempfile
from datetime import datetime, timezone

import common


def build_parser():
    parser = common.parser(__doc__)
    parser.add_argument("key", metavar="HUMAN_KEY", help="path of your human key")
    parser.add_argument("blocker", metavar="BLOCKER", help="identifier of the blocker (BLK-…)")
    parser.add_argument("decision", metavar="DECISION", help="retry or abandon")
    parser.add_argument("reason", metavar="REASON", help="why you decide so")
    return parser


def main(argv=None):
    args = build_parser().parse_args(argv)
    common.require_released_checkout()
    import yaml
    from factory.records import new_record_id
    from factory.records_branch import RecordsBranch

    if args.decision not in ("retry", "abandon"):
        sys.exit("the decision must be retry or abandon")
    records = RecordsBranch(args.repo_dir)
    found = records.read_records()
    blockers = [r for r in found if r.kind == "blocker" and r.id == args.blocker]
    if not blockers:
        sys.exit(f"no blocker {args.blocker} on the records branch")
    if any(r.kind == "decision" and r.data["blocker"] == args.blocker for r in found):
        sys.exit(f"the blocker {args.blocker} has a decision already")
    blocker = blockers[0].data
    print("blocker:", blocker["reason"]["code"], "-", blocker["reason"]["text"])
    print("affects:", blocker["affects"])
    now = datetime.now(timezone.utc)
    record = {
        "schema": "factory/decision/1",
        "id": new_record_id("DEC", [r.id for r in found], now),
        "created": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "by": "owner@role-human",
        "blocker": args.blocker,
        "decision": args.decision,
        "reason": args.reason,
    }
    with tempfile.TemporaryDirectory() as tmp:
        file = pathlib.Path(tmp) / "decision.yaml"
        file.write_bytes(yaml.safe_dump(record, sort_keys=False).encode("utf-8"))
        print("decided in commit", records.write_record(file, f"decisions/{record['id']}.yaml", args.key))
    records.push_records("origin")
    return 0


if __name__ == "__main__":
    sys.exit(main())
