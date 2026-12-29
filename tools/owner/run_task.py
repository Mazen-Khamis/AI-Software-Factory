"""Run one task with the recording key, and wait for its verification.

    python run_task.py <recording key> <owner>/<repository> [--task TASK-0001] [--repo-dir FOLDER]
                       [--adapter test|claude-code]

Writes the work order, the task branch and the run record, pushes the records
branch, opens the pull request, waits for `verify-trusted`, and writes the
evidence or a blocker. Needs the recording key only; it never approves,
rejects or merges.

With the adapter `test` (the default) no model is called. With the adapter
`claude-code` the agent job of the project is dispatched: it calls the model
with the access of the project and uses the owner's subscription. The work
order then names the access identifier, read from the repository variable
FACTORY_CREDENTIAL_ID, and the records branch is pushed before the dispatch,
because the job reads its work order there.

Since work package 12 this script is a thin wrapper: what it does is the function
`controller_of`, `follow_agent` and `follow_verification` of `factory.cli.commands`, which the command `factory run` calls as well.
Unlike that command it starts a new run every time the core permits one, and
it does not ask the checks of the project before the start.
"""

import subprocess
import sys
import time

import common

ADAPTERS = ("test", "claude-code")
CREDENTIAL_VARIABLE = "FACTORY_CREDENTIAL_ID"
# what `advance` says while a run has not ended
STILL_OPEN = ("nothing: the run is pending", "nothing: the run is running", "start requested again",
              "termination requested", "not started")


def build_parser():
    parser = common.parser(__doc__)
    parser.add_argument("key", metavar="RECORDING_KEY", help="path of the recording key of the factory")
    parser.add_argument("repo", metavar="OWNER/NAME", help="the repository on GitHub")
    parser.add_argument("--task", default="TASK-0001", help="the task to run (default: TASK-0001)")
    parser.add_argument("--wait", type=int, default=30, metavar="SECONDS",
                        help="pause between two looks at the run and at the verification (default: 30)")
    parser.add_argument("--adapter", default="test", choices=ADAPTERS,
                        help="the adapter of the frame of the project (default: test, which calls no model)")
    return parser


def run_one(repo_dir, name, key, task="TASK-0001", wait=30, out=print, adapter_name="test", sleep=time.sleep):
    """Start one run and follow it to its evidence or blocker. Returns the last step, or None if nothing started."""
    from factory.cli import commands
    from factory.programs import program
    from factory.runs import StartedRun
    from factory.verification import Verification

    main = subprocess.run([program("git"), "-C", str(repo_dir), "rev-parse", "refs/heads/main"],
                          capture_output=True, text=True, check=True).stdout.strip()
    records = commands.records_of(repo_dir)
    github = commands.github_of(name)
    controller = commands.controller_of(repo_dir, records, github, name, key, adapter_name)

    def say(step):
        """One step as a sentence per line, not as the object the core returned."""
        out("\n".join(commands.step_lines(step)))

    started = controller.start_task(task, main)
    if not isinstance(started, StartedRun):
        reasons = getattr(started, "reasons", ())
        out("not started: " + ("; ".join(reasons) or "the core gave no reason"))
        if getattr(started, "blocker_id", None):
            out(f"records written: {started.blocker_id}")
        return None
    out(f"started: run {started.run_id}, work order {started.work_order_id}"
        + (f"; the answer to the start is not known yet (blocker {started.unresolved})" if started.unresolved else ""))
    # until the run has ended: package, task branch, run record
    step = commands.follow_agent(controller, started.run_id, wait, say, sleep)
    records.push_records("origin", signing_key=key)
    if step.branch is None:                             # no task branch: the run did not complete, nothing to verify
        return step

    # opens the pull request, then waits for verify-trusted
    step = commands.follow_verification(Verification(repo_dir, records, github, key), started.run_id, wait, say, sleep)
    records.push_records("origin", signing_key=key)
    return step


def main(argv=None):
    args = build_parser().parse_args(argv)
    common.require_released_checkout()
    step = run_one(args.repo_dir, args.repo, args.key, args.task, args.wait, adapter_name=args.adapter)
    return 0 if step is not None else 1


if __name__ == "__main__":
    sys.exit(main())
