"""Change packages for tests, built the way the agent job builds them, and a remote for task branches.

A package is made in a scratch clone at a base commit with `git add -A` and
`git diff --cached --binary <base>` (ADR-0002, point 2; E1, test 1.20).
"""

import hashlib
import shutil
import subprocess

from factory.adapters import Package
from factory.package_check import scan_with_gitleaks

GITLEAKS_INSTALLED = shutil.which("gitleaks") is not None


def no_scanner_stand_in(patch):
    """Used only where Gitleaks is not installed (outside the devcontainer): finds nothing.

    The tests of the scanner itself are skipped there; the other tests are about
    the rest of the check and would otherwise all be rejected for the missing scanner.
    """
    return None


def scanner():
    return scan_with_gitleaks if GITLEAKS_INSTALLED else no_scanner_stand_in


def _git(folder, *args, stdin=None):
    result = subprocess.run(["git", "-C", str(folder), "-c", "user.name=Test", "-c", "user.email=test@example.invalid",
                             "-c", "core.autocrlf=false", "-c", "commit.gpgsign=false", *args],
                            input=stdin, capture_output=True, check=True)
    return result.stdout


def manifest_for(patch, run_id, base, files):
    return {"run_id": run_id, "base_commit": base, "files": sorted(files),
            "sha256": hashlib.sha256(patch).hexdigest(), "size": len(patch)}


def build_package(project, run_id, base, files=None, index_ops=(), made_at=None):
    """A package that changes `files` (path -> bytes, None removes) relative to `made_at` (default: the base).

    `index_ops` are extra `git update-index` argument lists, for what a file
    system cannot express portably: a mode, a symbolic link, a submodule. A
    string `<blob:TEXT>` in them is replaced by the identifier of a blob with that content.
    """
    number = len(list(project.tmp.glob("scratch-*")))
    scratch = project.tmp / f"scratch-{number}"
    subprocess.run(["git", "clone", "--quiet", "--no-checkout", str(project.repo), str(scratch)], check=True)
    _git(scratch, "config", "core.autocrlf", "false")
    _git(scratch, "checkout", "--quiet", "--detach", made_at or base)
    for path, content in (files or {}).items():
        target = scratch / path
        if content is None:
            target.unlink()
        else:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(content)
    _git(scratch, "add", "-A")
    for op in index_ops:
        args = []
        for arg in op:
            if "<blob:" in arg:
                text = arg[arg.index("<blob:") + 6:arg.index(">")]
                blob = _git(scratch, "hash-object", "-w", "--stdin", stdin=text.encode()).decode().strip()
                arg = arg.replace(f"<blob:{text}>", blob)
            args.append(arg)
        _git(scratch, "update-index", *args)
    patch = _git(scratch, "diff", "--cached", "--binary", made_at or base)
    changed = _git(scratch, "diff", "--cached", "--name-only", made_at or base).decode().split()
    return Package(patch, manifest_for(patch, run_id, base, changed))


def with_path(package, old, new):
    """The same package with a path replaced in the text of the patch and in the manifest: a crafted package."""
    patch = package.patch.replace(old.encode(), new.encode())
    files = [new if f == old else f for f in package.manifest["files"]]
    return Package(patch, manifest_for(patch, package.manifest["run_id"], package.manifest["base_commit"], files))


def add_remote(project, name="origin"):
    """A bare repository as the remote of the project, with its default branch pushed. Returns its path."""
    bare = project.tmp / f"{name}.git"
    subprocess.run(["git", "init", "--quiet", "--bare", "--initial-branch=main", str(bare)], check=True)
    project.git("remote", "add", name, str(bare))
    project.git("push", "--quiet", name, "refs/heads/main:refs/heads/main")
    return bare


def remote_refs(bare):
    out = subprocess.run(["git", "-C", str(bare), "for-each-ref", "--format=%(refname) %(objectname)"],
                         capture_output=True, text=True, check=True).stdout
    return dict(line.split() for line in out.splitlines())
