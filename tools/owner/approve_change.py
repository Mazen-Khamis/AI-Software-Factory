"""Approve the change of one run, with the human key. Only the owner runs this, on his own machine.

    python approve_change.py <human key> <owner>/<repository> <RUN-…> [--note TEXT] [--repo-dir FOLDER]

Writes `approvals/changes/<commit>/APR-….yaml` for the head of the pull request
of the run and its latest passed evidence, pushes the records branch and adds
the label `factory-recheck`, which starts `approval-gate` again. Run a second
time for the same run, it writes no second approval and only starts the gate
again. Read the change first: `gh pr diff <number> --repo <owner>/<repository>`.

Since work package 12 this script is a thin wrapper: what it does is the function
`approve_change` of `factory.cli.commands`, which the command `factory approve change` calls as well.
"""

import sys

import common


def build_parser():
    parser = common.parser(__doc__)
    parser.add_argument("key", metavar="HUMAN_KEY", help="path of your human key")
    parser.add_argument("repo", metavar="OWNER/NAME", help="the repository on GitHub")
    parser.add_argument("run", metavar="RUN", type=common.run_identifier, help="identifier of the agent run")
    parser.add_argument("--note", default="Approved for the integration tests.", help="the note of the approval")
    return parser


def main(argv=None):
    args = build_parser().parse_args(argv)
    common.require_released_checkout()
    from factory.cli import commands

    step = commands.approve_change(args.repo_dir, commands.github_of(args.repo), args.key, args.run, args.note)
    print("\n".join(commands.step_lines(step)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
