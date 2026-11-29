"""Merge a change of the owner, by the core. Needs no key.

    python merge_owner.py <owner>/<repository> owner/<topic> [--repo-dir FOLDER]

For a pull request of a branch `owner/<topic>` (ADR-0009). Merges only if
every commit of the branch carries a signature of the owner's key that is
valid now, the change holds only what an owner change may hold, the branch
lies on top of `main`, and `verify-trusted` and `approval-gate` passed on its
head; it says which condition does not hold. Exit code 0 only after a merge
whose tree is the one the owner signed. Runs only from a clean checkout of
`main`, like the scripts with a key.

Since work package 12 this script is a thin wrapper: what it does is the function
`merge_owner_change` of `factory.cli.commands`, which the command `factory merge owner` calls as well.
"""

import sys

import common


def build_parser():
    parser = common.parser(__doc__)
    parser.add_argument("repo", metavar="OWNER/NAME", help="the repository on GitHub")
    parser.add_argument("branch", metavar="owner/TOPIC", help="the owner branch whose pull request is merged")
    return parser


def main(argv=None):
    args = build_parser().parse_args(argv)
    common.require_released_checkout()
    from factory.cli import commands
    from factory.merge import ChangeRefused

    try:
        step = commands.merge_owner_change(args.repo_dir, commands.github_of(args.repo), args.branch)
    except ChangeRefused as exc:
        print(f"nothing merged: {exc}")
        return 1
    print(step.action)
    for reason in step.reasons:
        print("  -", reason)
    return 0 if step.merged and not step.reasons else 1


if __name__ == "__main__":
    sys.exit(main())
