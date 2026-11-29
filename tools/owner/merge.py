"""Merge the change of one run, by the core. Needs the recording key only, and the owner types it himself.

    python merge.py <recording key> <owner>/<repository> <RUN-…> [--repo-dir FOLDER]

Merges only if every condition of the specification of GitHub and CI,
section 9, holds, and says which one does not. If `main` has moved since the
work order, it writes a blocker `base_moved` with the recording key and merges
nothing. Exit code 0 only after a merge whose tree is the verified one.

Since work package 12 this script is a thin wrapper: what it does is the function
`merge_change` of `factory.cli.commands`, which the command `factory merge` calls as well.
"""

import sys

import common


def build_parser():
    parser = common.parser(__doc__)
    parser.add_argument("key", metavar="RECORDING_KEY", help="path of the recording key of the factory")
    parser.add_argument("repo", metavar="OWNER/NAME", help="the repository on GitHub")
    parser.add_argument("run", metavar="RUN", type=common.run_identifier, help="identifier of the agent run")
    return parser


def main(argv=None):
    args = build_parser().parse_args(argv)
    common.require_released_checkout()
    from factory.cli import commands

    step = commands.merge_change(args.repo_dir, commands.github_of(args.repo), args.key, args.run)
    print(step.action)
    for reason in step.reasons:
        print("  -", reason)
    return 0 if step.merged and not step.reasons else 1


if __name__ == "__main__":
    sys.exit(main())
