"""No tracked text file of the repository holds a merge conflict marker.

Finding of 9 Dec 2026: the markers of a conflict reached `main` in the index of the reports, and nothing caught them.
A marker is a line that is exactly `=======`, or that starts with `<<<<<<< ` or `>>>>>>> `, as Git writes them. A file
that quotes markers on purpose, for example a guide that explains a conflict, is listed in QUOTES_MARKERS with its reason.
"""

import re
import subprocess
from pathlib import Path

import pytest

pytestmark = pytest.mark.support

ROOT = Path(__file__).resolve().parents[2]

# Files that quote conflict markers on purpose, each with its reason. None today.
QUOTES_MARKERS = {}

MARKER = re.compile(r"^(<<<<<<< |=======$|>>>>>>> )")
# Folders left out when the tree has no Git, for example the copy the tests run on in a container.
NOT_TRACKED = {".git", ".pytest_cache", ".venv", "__pycache__", "node_modules"}


def tracked_files():
    listed = subprocess.run(["git", "-C", str(ROOT), "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
                            capture_output=True, text=True, encoding="utf-8")
    names = [name for name in listed.stdout.split("\0") if name] if listed.returncode == 0 else \
        [path.relative_to(ROOT).as_posix() for path in ROOT.rglob("*") if not NOT_TRACKED & set(path.parts)]
    return sorted(name for name in names if (ROOT / name).is_file())


def is_text(data):
    return b"\0" not in data[:8000]


def marker_lines(text):
    """The number and the text of every line of `text` that is a conflict marker."""
    return [(number, line) for number, line in enumerate(text.splitlines(), 1) if MARKER.match(line)]


def test_no_tracked_text_file_holds_a_conflict_marker():
    files = tracked_files()
    assert len(files) > 100, "the files of the repository were not found"
    found = []
    for name in files:
        data = (ROOT / name).read_bytes()
        if name in QUOTES_MARKERS or not is_text(data):
            continue
        found += [f"{name}:{number}: {line}" for number, line in marker_lines(data.decode("utf-8", errors="replace"))]
    assert not found, "merge conflict markers:\n" + "\n".join(found)


def test_every_listed_exception_still_quotes_a_marker():
    for name, reason in QUOTES_MARKERS.items():
        assert reason and (ROOT / name).is_file(), f"{name} is listed without a reason or does not exist"
        assert marker_lines((ROOT / name).read_text(encoding="utf-8")), f"{name} quotes no marker any more; take it out of the list"


def test_marker_lines_finds_the_three_markers_of_git_and_nothing_else():
    text = "a row\n<<<<<<< HEAD\nours\n=======\ntheirs\n>>>>>>> origin/main\n======\n<<<<<<<\n=== heading ===\n--------\n"
    assert marker_lines(text) == [(2, "<<<<<<< HEAD"), (4, "======="), (6, ">>>>>>> origin/main")]
