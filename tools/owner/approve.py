"""Approve the current states of a task, with the human key. Only the owner runs this, on his own machine.

    python approve.py <human key> [--task TASK-0001] [--note TEXT] [--repo-dir FOLDER]

Writes one approval of the states of frame, requirement, task and tests as
they are on `main`, and pushes the records branch. The passphrase of the human
key is asked for once. Read the four states it prints before you confirm with
the passphrase: the approval is your statement that these files are what you
want implemented and tested.

Since work package 12 this script is a thin wrapper: what it does is the function
`approve_states` of `factory.cli.commands`, which the command `factory approve task` calls as well.
Unlike that command it writes a new approval every time it is called.
"""

import sys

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
    from factory.cli import commands

    done = commands.approve_states(args.repo_dir, args.key, args.task, args.note, again=True)
    print("approved in commit", done["commit"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
