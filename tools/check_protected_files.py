"""Check of the job `protected-files` (development workflow, section 5).

Usage: python tools/check_protected_files.py <base> <head>

Looks at the diff from the merge base of <base> and <head> to <head>, which is
the diff of a pull request, and

- fails if it changes `docs/02-requirements/approvals.md` or
  `docs/02-requirements/verification.md`;
- fails if, in a file under `docs/03-architecture/adr/`, it adds a line that
  starts with "Status: accepted", adds, changes or removes a line in a section
  "## Accepted by" (an added line that is exactly "Open" is allowed, so that a
  new decision record can come through a pull request), or adds a line that
  starts with "Accepted by" or "Risk accepted";
- writes a warning annotation, without failing, if it changes anything under
  `.github/workflows/`.

Only the standard library is used.
"""

import os
import re
import subprocess
import sys

PROTECTED_FILES = (
    "docs/02-requirements/approvals.md",
    "docs/02-requirements/verification.md",
)
ADR_DIR = "docs/03-architecture/adr/"
WORKFLOW_DIR = ".github/workflows/"
# Windows then does not take a git.exe of the checked folder for Git (issue #184; this script imports nothing of the factory).
os.environ["NoDefaultCurrentDirectoryInExePath"] = "1"

HUNK = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@")
HEADING = re.compile(r"^#{1,6}\s")
ACCEPTED_BY_SECTION = re.compile(r"^##\s+Accepted by\s*$", re.IGNORECASE)
STATUS_ACCEPTED = re.compile(r"^Status:\s*accepted", re.IGNORECASE)
# The only text a pull request may add in a section "## Accepted by": the
# placeholder of a decision record that is not yet accepted.
OPEN_PLACEHOLDER = "Open"
ACCEPTANCE_LINE = re.compile(r"^(Accepted by|Risk accepted)", re.IGNORECASE)


def git(*args):
    result = subprocess.run(
        ["git", "-c", "core.quotepath=false", *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if result.returncode != 0:
        raise SystemExit(f"git {' '.join(args)} failed: {result.stderr.strip()}")
    return result.stdout


def changed_files(base, head):
    out = git("diff", "--name-only", "--no-renames", f"{base}...{head}")
    return [line for line in out.splitlines() if line]


def changed_lines(base, head, path):
    """Return (added, removed): lists of (line number, text).

    Added lines are numbered as in <head>, removed lines as in the merge base.
    """
    out = git("diff", "--unified=0", "--no-color", "--no-ext-diff", "--no-renames",
              f"{base}...{head}", "--", path)
    added, removed = [], []
    old_no = new_no = 0
    in_hunk = False
    for line in out.splitlines():
        match = HUNK.match(line)
        if match:
            old_no, new_no = int(match.group(1)), int(match.group(3))
            in_hunk = True
        elif not in_hunk:
            continue
        elif line.startswith("+"):
            added.append((new_no, line[1:]))
            new_no += 1
        elif line.startswith("-"):
            removed.append((old_no, line[1:]))
            old_no += 1
    return added, removed


def file_at(commit, path):
    """Lines of the file at the commit, or [] if it does not exist there."""
    result = subprocess.run(
        ["git", "show", f"{commit}:{path}"],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
    )
    return result.stdout.splitlines() if result.returncode == 0 else []


def lines_in_accepted_by(lines):
    """Numbers of the lines below a heading "## Accepted by", up to the next heading."""
    numbers = set()
    inside = False
    for number, text in enumerate(lines, start=1):
        if ACCEPTED_BY_SECTION.match(text.strip()):
            inside = True
        elif HEADING.match(text):
            inside = False
        elif inside:
            numbers.add(number)
    return numbers


def check(base, head):
    """Return (findings, warnings) as lists of strings."""
    findings, warnings = [], []
    merge_base = git("merge-base", base, head).strip()

    for path in changed_files(base, head):
        if path in PROTECTED_FILES:
            added, removed = changed_lines(base, head, path)
            line = added[0][0] if added else (removed[0][0] if removed else 1)
            findings.append(f"{path}:{line}: this file is changed only by the owner, outside pull requests")

        elif path.startswith(ADR_DIR):
            added, removed = changed_lines(base, head, path)
            section_new = lines_in_accepted_by(file_at(head, path))
            section_old = lines_in_accepted_by(file_at(merge_base, path))
            for number, text in added:
                stripped = text.strip()
                if STATUS_ACCEPTED.match(stripped):
                    findings.append(f"{path}:{number}: adds a status line \"accepted\": {stripped}")
                elif ACCEPTANCE_LINE.match(stripped):
                    findings.append(f"{path}:{number}: adds an acceptance line: {stripped}")
                elif number in section_new and stripped and stripped != OPEN_PLACEHOLDER:
                    findings.append(f"{path}:{number}: adds or changes a line in the section \"Accepted by\": {stripped}")
            for number, text in removed:
                if number in section_old and text.strip():
                    findings.append(f"{path}:{number} (before the change): removes or changes a line in the section \"Accepted by\": {text.strip()}")

        if path.startswith(WORKFLOW_DIR):
            warnings.append(f"{path}: this pull request changes a workflow and could change the checks themselves")

    return findings, warnings


def main(argv):
    if len(argv) != 3:
        print(__doc__, file=sys.stderr)
        return 2
    findings, warnings = check(argv[1], argv[2])
    for warning in warnings:
        path = warning.split(":", 1)[0]
        print(f"::warning file={path}::{warning}")
    for finding in findings:
        print(finding)
    if findings:
        print(f"protected-files: {len(findings)} finding(s). Only the owner makes these changes, in his own commits.")
        return 1
    print("protected-files: no finding.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
