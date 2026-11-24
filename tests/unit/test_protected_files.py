"""Tests of tools/check_protected_files.py, each in a temporary Git repository.

Every rule is triggered once and not triggered once.
"""

import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
TOOL = REPO / "tools" / "check_protected_files.py"
ADR = "docs/03-architecture/adr/ADR-0099-example.md"

ADR_PROPOSED = """\
# ADR-0099: Example

Status: proposed, 1 Jan 2026.

## Decision

The example is decided.

## Risk accepted

(open)

## Accepted by

Names, date: (open)

## Review

Reviewed after stage A.
"""

pytestmark = pytest.mark.support


class Repo:
    def __init__(self, path):
        self.path = path
        self.git("init", "--quiet", "--initial-branch=main")

    def git(self, *args):
        result = subprocess.run(
            ["git", "-c", "user.name=Test", "-c", "user.email=test@example.invalid",
             "-c", "core.autocrlf=false", "-c", "commit.gpgsign=false", *args],
            cwd=self.path, capture_output=True, text=True, check=True,
        )
        return result.stdout.strip()

    def commit(self, files):
        """Write the files (path -> text), commit them and return the commit."""
        for name, text in files.items():
            target = self.path / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(text, encoding="utf-8", newline="\n")
        self.git("add", "--all")
        self.git("commit", "--quiet", "--message", "change")
        return self.git("rev-parse", "HEAD")

    def check(self, base, head):
        return subprocess.run(
            [sys.executable, str(TOOL), base, head],
            cwd=self.path, capture_output=True, text=True,
        )


@pytest.fixture
def repo(tmp_path):
    return Repo(tmp_path)


@pytest.fixture
def base(repo):
    return repo.commit({
        "README.md": "start\n",
        "docs/02-requirements/approvals.md": "| 1 | approved |\n",
        "docs/02-requirements/verification.md": "| 1 | verified |\n",
        "docs/02-requirements/01-functional.md": "| FR-001 | text |\n",
        ADR: ADR_PROPOSED,
        ".github/workflows/tests.yml": "name: tests\n",
    })


def test_other_changes_give_no_finding(repo, base):
    head = repo.commit({
        "README.md": "changed\n",
        "docs/02-requirements/01-functional.md": "| FR-001 | new text |\n",
        "src/module.py": "x = 1\n",
    })
    result = repo.check(base, head)
    assert result.returncode == 0, result.stdout
    assert "no finding" in result.stdout
    assert "::warning" not in result.stdout


@pytest.mark.parametrize("name", ["approvals.md", "verification.md"])
def test_change_of_a_protected_file_fails(repo, base, name):
    path = f"docs/02-requirements/{name}"
    before = (repo.path / path).read_text(encoding="utf-8")
    head = repo.commit({path: before + "| 2 | added |\n"})
    result = repo.check(base, head)
    assert result.returncode == 1
    assert f"{path}:2:" in result.stdout


def test_status_accepted_fails(repo, base):
    head = repo.commit({ADR: ADR_PROPOSED.replace("Status: proposed, 1 Jan 2026.", "Status: accepted, 2 Jan 2026.")})
    result = repo.check(base, head)
    assert result.returncode == 1
    assert f"{ADR}:3:" in result.stdout


def test_other_status_passes(repo, base):
    head = repo.commit({ADR: ADR_PROPOSED.replace("Status: proposed, 1 Jan 2026.", "Status: proposed, 2 Jan 2026, revised.")})
    result = repo.check(base, head)
    assert result.returncode == 0, result.stdout


def test_status_accepted_outside_the_decision_records_passes(repo, base):
    head = repo.commit({"docs/06-backlog/plan.md": "Status: accepted, 2 Jan 2026.\n"})
    result = repo.check(base, head)
    assert result.returncode == 0, result.stdout


def test_changed_line_in_section_accepted_by_fails(repo, base):
    head = repo.commit({ADR: ADR_PROPOSED.replace("Names, date: (open)", "Names, date: A. Person, 2 Jan 2026")})
    result = repo.check(base, head)
    assert result.returncode == 1
    assert f"{ADR}:15:" in result.stdout


def test_added_line_in_section_accepted_by_fails(repo, base):
    head = repo.commit({ADR: ADR_PROPOSED.replace("Names, date: (open)\n", "Names, date: (open)\n\nConfirmed: A. Person\n")})
    result = repo.check(base, head)
    assert result.returncode == 1
    assert f"{ADR}:17:" in result.stdout


def test_removed_line_in_section_accepted_by_fails(repo, base):
    head = repo.commit({ADR: ADR_PROPOSED.replace("Names, date: (open)\n\n", "")})
    result = repo.check(base, head)
    assert result.returncode == 1
    assert f"{ADR}:15 (before the change):" in result.stdout


NEW_ADR = "docs/03-architecture/adr/ADR-0100-new.md"
NEW_ADR_TEXT = """\
# ADR-0100: New

Status: proposed, 2 Jan 2026.

## Decision

Something new is decided.

## Accepted by

Open
"""


def test_new_record_with_open_in_section_accepted_by_passes(repo, base):
    head = repo.commit({NEW_ADR: NEW_ADR_TEXT})
    result = repo.check(base, head)
    assert result.returncode == 0, result.stdout


@pytest.mark.parametrize("line", ["A. Person", "2 Jan 2026", "Open: A. Person, 2 Jan 2026"])
def test_new_record_with_name_or_date_in_section_accepted_by_fails(repo, base, line):
    head = repo.commit({NEW_ADR: NEW_ADR_TEXT.replace("\nOpen\n", f"\n{line}\n")})
    result = repo.check(base, head)
    assert result.returncode == 1
    assert f"{NEW_ADR}:11:" in result.stdout


def test_replacing_open_by_a_name_fails(repo, base):
    start = repo.commit({NEW_ADR: NEW_ADR_TEXT})
    head = repo.commit({NEW_ADR: NEW_ADR_TEXT.replace("\nOpen\n", "\nA. Person, 3 Jan 2026\n")})
    result = repo.check(start, head)
    assert result.returncode == 1
    assert f"{NEW_ADR}:11:" in result.stdout


def test_changed_line_in_another_section_passes(repo, base):
    head = repo.commit({ADR: ADR_PROPOSED.replace("The example is decided.", "The example is decided otherwise.")
                        .replace("Reviewed after stage A.", "Reviewed after stage B.")})
    result = repo.check(base, head)
    assert result.returncode == 0, result.stdout


@pytest.mark.parametrize("line", ["Accepted by the owner: A. Person, 2 Jan 2026", "Risk accepted by A. Person"])
def test_acceptance_line_fails(repo, base, line):
    head = repo.commit({ADR: ADR_PROPOSED.replace("(open)\n\n## Accepted by", f"{line}\n\n## Accepted by")})
    result = repo.check(base, head)
    assert result.returncode == 1
    assert f"{ADR}:11:" in result.stdout


def test_line_that_only_mentions_acceptance_passes(repo, base):
    head = repo.commit({ADR: ADR_PROPOSED.replace("(open)\n\n## Accepted by", "The risk is not yet accepted by anyone.\n\n## Accepted by")})
    result = repo.check(base, head)
    assert result.returncode == 0, result.stdout


def test_workflow_change_warns_without_failing(repo, base):
    head = repo.commit({".github/workflows/tests.yml": "name: other\n"})
    result = repo.check(base, head)
    assert result.returncode == 0, result.stdout
    assert "::warning file=.github/workflows/tests.yml::" in result.stdout


def test_only_the_changes_of_the_branch_count(repo, base):
    """The diff starts at the merge base: a change of the default branch is not a finding of the branch."""
    repo.git("checkout", "--quiet", "-b", "wp")
    head = repo.commit({"README.md": "branch\n"})
    repo.git("checkout", "--quiet", "main")
    main = repo.commit({"docs/02-requirements/approvals.md": "| 1 | approved |\n| 2 | approved |\n"})
    result = repo.check(main, head)
    assert result.returncode == 0, result.stdout
