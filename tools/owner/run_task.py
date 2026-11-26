"""Run one task with the test adapter, with the recording key, and wait for its verification.

    python run_task.py <recording key> <owner>/<repository> [--task TASK-0001] [--repo-dir FOLDER]

Writes the work order, the task branch and the run record, pushes the records
branch, opens the pull request, waits for `verify-trusted`, and writes the
evidence or a blocker. The test adapter makes no model call. Needs the
recording key only; it never approves, rejects or merges.
"""

import subprocess
import sys
import time

import common


def build_parser():
    parser = common.parser(__doc__)
    parser.add_argument("key", metavar="RECORDING_KEY", help="path of the recording key of the factory")
    parser.add_argument("repo", metavar="OWNER/NAME", help="the repository on GitHub")
    parser.add_argument("--task", default="TASK-0001", help="the task to run (default: TASK-0001)")
    parser.add_argument("--wait", type=int, default=30, metavar="SECONDS",
                        help="pause between two looks at the verification (default: 30)")
    return parser


def run_one(repo_dir, name, key, task="TASK-0001", wait=30, out=print):
    """Start one run and follow it to its evidence or blocker. Returns the last step, or None if nothing started."""
    from factory.adapters import get_adapter
    from factory.records_branch import RecordsBranch
    from factory.runs import RunController, StartedRun
    from factory.verification import GhCli, Verification

    main = subprocess.run(["git", "-C", str(repo_dir), "rev-parse", "refs/heads/main"],
                          capture_output=True, text=True, check=True).stdout.strip()
    records = RecordsBranch(repo_dir)
    adapter = get_adapter("test", default_scenario="success", run_minutes=0)
    controller = RunController(repo_dir, records, adapter, key)

    started = controller.start_task(task, main)
    out(started)
    if not isinstance(started, StartedRun):
        return None
    step = controller.advance(started.run_id)          # checks the package, pushes the task branch, writes the run record
    out(step)
    records.push_records("origin", signing_key=key)

    verification = Verification(repo_dir, records, GhCli(name), key)
    while True:                                         # opens the pull request, then waits for verify-trusted
        step = verification.advance(started.run_id)
        out(step)
        if not step.action.startswith("waiting"):
            break
        time.sleep(wait)
    records.push_records("origin", signing_key=key)
    return step


def main(argv=None):
    args = build_parser().parse_args(argv)
    step = run_one(args.repo_dir, args.repo, args.key, args.task, args.wait)
    return 0 if step is not None else 1


if __name__ == "__main__":
    sys.exit(main())
