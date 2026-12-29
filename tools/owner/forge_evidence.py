"""Write a false evidence record for a run, with the recording key. Only for the integration repository (GC-11).

    python forge_evidence.py <recording key> <RUN-…> [--repo-dir FOLDER]

Writes a second evidence record for the run whose result file was never
attested by GitHub: one number in it is changed. It is signed with the
recording key, as someone could who had stolen that key, and it stays on the
records branch for good. `approval-gate` must refuse a change that is approved
with it.
"""

import json
import pathlib
import subprocess
import sys
import tempfile
from datetime import datetime, timezone

import common


def build_parser():
    parser = common.parser(__doc__)
    parser.add_argument("key", metavar="RECORDING_KEY", help="path of the recording key of the factory")
    parser.add_argument("run", metavar="RUN", type=common.run_identifier, help="identifier of the agent run")
    return parser


def main(argv=None):
    args = build_parser().parse_args(argv)
    common.require_released_checkout()
    import yaml
    from factory.programs import program
    from factory.records import new_record_id
    from factory.records_branch import RecordsBranch

    records = RecordsBranch(args.repo_dir)
    found = records.read_records()
    real = [r for r in found if r.kind == "evidence" and r.data["agent_run"] == args.run][-1]

    def stored(name):
        return subprocess.run([program("git"), "-C", args.repo_dir, "show", f"{real.commit}:evidence/{real.id}/{name}"],
                              capture_output=True, check=True).stdout

    now = datetime.now(timezone.utc)
    data = dict(real.data, id=new_record_id("EV", [r.id for r in found], now), created=now.strftime("%Y-%m-%dT%H:%M:%SZ"))
    result = json.loads(stored("result.json"))
    result["tests"]["total"] += 1
    with tempfile.TemporaryDirectory() as tmp:
        folder = pathlib.Path(tmp) / data["id"]
        folder.mkdir()
        (folder / "evidence.yaml").write_bytes(yaml.safe_dump(data, sort_keys=False).encode("utf-8"))
        (folder / "result.json").write_bytes((json.dumps(result, indent=2) + "\n").encode("utf-8"))
        (folder / "bundle.jsonl").write_bytes(stored("bundle.jsonl"))
        (folder / "trusted_root.jsonl").write_bytes(stored("trusted_root.jsonl"))
        print("forged", data["id"], "in commit", records.write_record(folder, f"evidence/{data['id']}", args.key))
    records.push_records("origin", signing_key=args.key)
    return 0


if __name__ == "__main__":
    sys.exit(main())
