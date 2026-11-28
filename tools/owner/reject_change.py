"""Reject the change of one run, with the human key. Only the owner runs this, on his own machine.

    python reject_change.py <human key> <owner>/<repository> <RUN-…> "<reason>" [--repo-dir FOLDER]

Writes `rejections/changes/<commit>/REJ-….yaml` with your reason, pushes the
records branch, writes a comment that names the record, and closes the pull
request. The task branch stays. A rejection is not taken back: that commit is
never merged.
"""

import sys

import common


def build_parser():
    parser = common.parser(__doc__)
    parser.add_argument("key", metavar="HUMAN_KEY", help="path of your human key")
    parser.add_argument("repo", metavar="OWNER/NAME", help="the repository on GitHub")
    parser.add_argument("run", metavar="RUN", type=common.run_identifier, help="identifier of the agent run")
    parser.add_argument("reason", metavar="REASON", help="why you reject the change")
    return parser


def main(argv=None):
    args = build_parser().parse_args(argv)
    common.require_released_checkout()
    from factory.merge import Merge
    from factory.records_branch import RecordsBranch
    from factory.verification import GhCli

    print(Merge(args.repo_dir, RecordsBranch(args.repo_dir), GhCli(args.repo)).reject_change(args.run, args.key, args.reason))
    return 0


if __name__ == "__main__":
    sys.exit(main())
