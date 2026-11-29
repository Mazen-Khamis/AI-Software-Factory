"""A throwaway project whose human key has a passphrase, for trying a signature in a real terminal.

    python tests/helpers/passphrase_project.py <empty folder> "<passphrase>"

Makes, in that folder, a project with two tasks, a bare repository as its
remote, and throwaway keys: the human key is encrypted with the passphrase
given. Prints the folder of the project and the path of the human key.
Nothing here is a key of the owner, and nothing reaches GitHub: the remote of
the project is the bare repository next to it.

The tests use `make`; the owner uses the script for the manual trial of the
passphrase prompt (report of the fixes to work package 12, finding F1).
"""

import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from helpers.packages import add_remote  # noqa: E402
from helpers.task_project import TaskProject  # noqa: E402


def make(folder, passphrase: str) -> TaskProject:
    """The project, with its records branch on the remote and the passphrase on its human key."""
    project = TaskProject(Path(folder))
    add_remote(project)
    project.git("push", "--quiet", "origin", "refs/heads/factory-records:refs/heads/factory-records")
    # the same key pair, now encrypted: the public key on the list of signers stays as it is
    subprocess.run(["ssh-keygen", "-q", "-p", "-f", str(project.human), "-P", "", "-N", passphrase],
                   check=True, stdin=subprocess.DEVNULL, capture_output=True)
    return project


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    target = Path(sys.argv[1])
    target.mkdir(parents=True, exist_ok=True)
    if any(target.iterdir()):
        sys.exit(f"{target} is not empty; name an empty folder")
    made = make(target, sys.argv[2])
    print(f"project:   {made.repo}")
    print(f"human key: {made.human}")
