"""Decide on a blocker, with the human key. Only the owner runs this, on his own machine.

    python decide.py <human key> <BLK-…> retry|abandon "<reason>" [--repo-dir FOLDER]

`retry` allows a new start of the task; `abandon` allows one only after a new
approval of its states. Writes the decision record and pushes the records
branch. Refuses a blocker that does not exist and one that has a decision
already. The blocker record itself is never changed.

Since work package 12 this script is a thin wrapper: what it does is the function
`decide_blocker` of `factory.cli.commands`, which the command `factory decide` calls as well.
"""

import sys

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
    from factory.cli import commands
    from factory.application.errors import CommandError

    try:
        done = commands.decide_blocker(args.repo_dir, args.key, args.blocker, args.decision, args.reason)
    except CommandError as exc:
        sys.exit(exc.text)
    if not done["written"]:
        sys.exit(f"the blocker {args.blocker} has a decision already")
    print("decided in commit", done["commit"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
