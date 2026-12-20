"""Overview and routine work for the owner of a project of the factory.

    python owner.py status [--full]      one table: every run with what the records and GitHub say about it
    python owner.py runs <n>             start n runs of the test adapter one after the other, each to its evidence
    python owner.py shipped --before <commit> --factory <commit>
                                         the check after shipped files were replaced by hand (ADR-0008, point 5)
    python owner.py use                  the use of every access, per model, summed from the run records

`status` only reads: the local records branch as it is (fetch it first) and,
with GET requests, the pull requests and check runs on GitHub. `runs` uses the
recording key, named by `--key` or by the variable FACTORY_RECORDING_KEY.
`shipped` only reads: the local clone (fetch it first), the factory repository
and, with GET requests, the default branch and its protection rule on GitHub.
It prints one line per check and ends with 0 only if all of them hold.
`use` only reads the local records branch (fetch it first): the sums are the
use the factory observed, and a run that reported no usage counts as unknown,
never as zero (model provider, section 6).

No subcommand uses the human key. Approvals, rejections, decisions and merges
stay separate commands that the owner types himself: approve.py, decide.py,
approve_change.py, reject_change.py and merge.py in this folder.

Since work package 12 `status`, `shipped` and `use` are thin wrappers over the
functions of `factory.cli`, which the commands `factory status`, `factory
shipped` and `factory use` call as well.
"""

import argparse
import os
import re
import sys
from pathlib import Path

import common
import run_task

COLUMNS = ("run", "outcome", "pr", "state", "head", "evidence", "approval", "rejection", "blocker",
           "verify-trusted", "approval-gate")
CHECKS = ("verify-trusted", "approval-gate")


def build_parser():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True, metavar="COMMAND")
    shared = argparse.ArgumentParser(add_help=False)
    shared.add_argument("--repo-dir", default=os.environ.get("FACTORY_INTEGRATION_REPO") or ".", metavar="FOLDER",
                        help="the local clone of the project repository (default: FACTORY_INTEGRATION_REPO, or the working directory)")
    shared.add_argument("--repo", metavar="OWNER/NAME",
                        help="the repository on GitHub (default: read from the remote origin of the clone)")

    status = commands.add_parser("status", parents=[shared], help="one table of every run; reads only")
    status.add_argument("--full", action="store_true", help="show whole identifiers and commits instead of short ones")

    runs = commands.add_parser("runs", parents=[shared], help="start n runs of the test adapter, one after the other")
    runs.add_argument("count", type=_count, metavar="N", help="how many runs to start (1 to 10)")
    runs.add_argument("--key", default=os.environ.get("FACTORY_RECORDING_KEY"), metavar="RECORDING_KEY",
                      help="path of the recording key (default: FACTORY_RECORDING_KEY)")
    runs.add_argument("--task", default="TASK-0001", help="the task to run (default: TASK-0001)")
    runs.add_argument("--wait", type=int, default=30, metavar="SECONDS", help="pause between two looks at a verification")

    shipped = commands.add_parser("shipped", parents=[shared],
                                  help="check a replacement of shipped files made by the owner by hand; reads only")
    shipped.add_argument("--before", required=True, type=_commit, metavar="COMMIT",
                         help="the head of the default branch of the project before the exception")
    shipped.add_argument("--factory", required=True, type=_commit, metavar="COMMIT",
                         help="the merged commit of the factory repository the files were taken from")
    shipped.add_argument("--factory-repo", default=os.environ.get("FACTORY_REPO") or str(Path(__file__).resolve().parents[2]),
                         metavar="FOLDER", help="the local clone of the factory repository (default: FACTORY_REPO, or the one of this script)")
    commands.add_parser("use", parents=[shared], help="the use per access identifier and model; reads only")
    return parser


def _commit(text):
    if not re.fullmatch(r"[0-9a-f]{40}", text):
        raise argparse.ArgumentTypeError(f"{text!r} is not a full commit identifier (40 hexadecimal digits)")
    return text


def _count(text):
    try:
        number = int(text)
    except ValueError:
        raise argparse.ArgumentTypeError(f"{text!r} is not a number") from None
    if not 1 <= number <= 10:
        raise argparse.ArgumentTypeError("the number of runs must be between 1 and 10")
    return number


# ------------------------------------------------------------------- status

def status_rows(records, pulls, checks, full=False):
    """One row per work order, oldest first, from recorded data alone: `factory.application.status_table.status_rows`."""
    from factory.application import status_table

    return status_table.status_rows(records, pulls, checks, full)


def table(rows):
    """The rows as text, one line per run under one line of headings: `factory.application.status_table.table`."""
    from factory.application import status_table

    return status_table.table(rows, COLUMNS)


def collect(repo_dir, name):
    """Read the records branch and, with GET requests only, the pull requests and check runs on GitHub."""
    from factory.cli import commands

    return commands.collect(repo_dir, commands.github_of(name))


def status(args):
    name = common.repository_name(args.repo_dir, args.repo)
    records, pulls, checks = collect(args.repo_dir, name)
    print(table(status_rows(records, pulls, checks, args.full)))
    return 0


# --------------------------------------------------------------------- runs

def runs(args, run_one=run_task.run_one, out=print):
    """Start the runs one after the other. Stops at the first that does not end with passed evidence."""
    if not args.key:
        raise SystemExit("no recording key: give --key, or set FACTORY_RECORDING_KEY")
    name = common.repository_name(args.repo_dir, args.repo)
    done = []
    for number in range(1, args.count + 1):
        out(f"=== run {number} of {args.count}")
        step = run_one(args.repo_dir, name, args.key, args.task, args.wait, out)
        if step is None or step.action != "evidence written: passed":
            out(f"stopped at run {number}: {step.action if step else 'the run was not started'}")
            break
        done.append((step.run_id, step.pull_request, step.written[0]))
    out("")
    for run_id, pull_request, evidence in done:
        out(f"{run_id}  pull request {pull_request}  {evidence}")
    return 0 if len(done) == args.count else 1


# ------------------------------------------------------------------ shipped

def shipped(args, github=None, out=print):
    from factory.cli import commands

    github = github or commands.github_of(common.repository_name(args.repo_dir, args.repo))
    results = commands.shipped_checks(args.repo_dir, github, args.before, args.factory_repo, args.factory)
    out(f"head before: {args.before}")
    out(f"commit of the factory: {args.factory}")
    for line in commands.shipped_lines(results):
        out(line)
    return 0 if all(holds for _, holds, _ in results) else 1


# ---------------------------------------------------------------------- use

def use(args, out=print):
    from factory.cli import commands
    from factory.use import use_table

    out(use_table(commands.use_rows(args.repo_dir)))
    return 0


def main(argv=None):
    args = build_parser().parse_args(argv)
    if args.command == "runs":                          # the one subcommand that takes a key
        common.require_released_checkout()
    return {"status": status, "runs": runs, "shipped": shipped, "use": use}[args.command](args)


if __name__ == "__main__":
    sys.exit(main())
