"""Look at the verification of one completed run again, with the recording key, until it is recorded.

    python verify_step.py <recording key> <owner>/<repository> <RUN-…> [--repo-dir FOLDER]

Opens the pull request if there is none, waits while `verify-trusted` runs,
then writes the evidence or a blocker and pushes the records branch. A run
whose verification is recorded already is left alone.
"""

import sys
import time

import common


def build_parser():
    parser = common.parser(__doc__)
    parser.add_argument("key", metavar="RECORDING_KEY", help="path of the recording key of the factory")
    parser.add_argument("repo", metavar="OWNER/NAME", help="the repository on GitHub")
    parser.add_argument("run", metavar="RUN", type=common.run_identifier, help="identifier of the agent run")
    parser.add_argument("--wait", type=int, default=30, metavar="SECONDS",
                        help="pause between two looks at the verification (default: 30)")
    return parser


def main(argv=None):
    args = build_parser().parse_args(argv)
    common.require_released_checkout()
    from factory.records_branch import RecordsBranch
    from factory.verification import GhCli, Verification

    records = RecordsBranch(args.repo_dir)
    verification = Verification(args.repo_dir, records, GhCli(args.repo), args.key)
    while True:
        step = verification.advance(args.run)
        print(step)
        if not step.action.startswith("waiting"):
            break
        time.sleep(args.wait)
    records.push_records("origin", signing_key=args.key)
    return 0


if __name__ == "__main__":
    sys.exit(main())
