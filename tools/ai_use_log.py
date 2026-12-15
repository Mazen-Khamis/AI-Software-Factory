"""Print the whole AI use log (CR-005): the frozen archive, then one file per work session, in order.

Usage: python tools/ai_use_log.py

`docs/ai-use-log.md` holds the entries 1 to 95 as a table and is frozen since 13 Dec 2026. Every later work session
writes one file `docs/ai-use-log/<yyyy-mm-dd>-<branch slug>.md` with the five fields of a row and no running number,
so that two branches never have to change the same file (finding of 13 Dec 2026: two agents in parallel, and every
branch appended to the one table). This tool prints both as one table, numbering the files on from the last row of
the archive, and ends with exit code 1 and one line per problem when a file lacks a field or its name has the wrong
form. Only the standard library is used.
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ARCHIVE = ROOT / "docs" / "ai-use-log.md"
FOLDER = ROOT / "docs" / "ai-use-log"
FIELDS = ("Date", "Tool and model", "Task", "Result and affected files", "Human review")
HEADER = ["| No. | Date | Tool and model | Task | Result and affected files | Human review |",
          "| --- | --- | --- | --- | --- | --- |"]
MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
NAME = re.compile(r"^(\d{4}-\d{2}-\d{2})-[a-z0-9]+(?:-[a-z0-9]+)*\.md$")
FIELD = re.compile(r"^- \*\*([^*]+):\*\* *(.*)$")
ARCHIVE_ROW = re.compile(r"^\| (\d+) \|")


def archive_rows(archive: Path) -> list[str]:
    """The numbered rows of the table of the archive, as they are written."""
    return [line for line in archive.read_text(encoding="utf-8").splitlines() if ARCHIVE_ROW.match(line)]


def fields_of(text: str) -> dict[str, str]:
    """The fields of one entry file: `- **Field:** value`, one line each."""
    found = {}
    for line in text.splitlines():
        match = FIELD.match(line)
        if match:
            found[match.group(1).strip()] = match.group(2).strip()
    return found


def iso_date(text: str) -> str | None:
    """`13 Dec 2026` as `2026-12-13`; None when the text is not a date of that form."""
    parts = text.split()
    if len(parts) == 3 and parts[0].isdigit() and parts[1] in MONTHS and parts[2].isdigit():
        return f"{parts[2]}-{MONTHS.index(parts[1]) + 1:02d}-{int(parts[0]):02d}"
    return None


def problems_of(path: Path, fields: dict[str, str]) -> list[str]:
    """Why one entry file does not have the form of an entry; empty when it does."""
    problems = []
    name = NAME.match(path.name)
    if not name:
        problems.append(f"{path.name}: the name is not <yyyy-mm-dd>-<branch slug>.md")
    for field in FIELDS:
        if not fields.get(field):
            problems.append(f"{path.name}: the field `{field}` is missing or empty")
    if name and fields.get("Date") and iso_date(fields["Date"]) != name.group(1):
        problems.append(f"{path.name}: the field `Date` ({fields['Date']}) is not the date of the name")
    return problems


def entries(folder: Path) -> list[tuple[Path, dict[str, str]]]:
    """The entry files in the order of their names, which begin with the date."""
    return [(path, fields_of(path.read_text(encoding="utf-8"))) for path in sorted(folder.glob("*.md"))]


def rows(archive: Path, folder: Path) -> tuple[list[str], list[str]]:
    """The rows of the whole log, and the problems of the entry files."""
    found = archive_rows(archive)
    number = int(ARCHIVE_ROW.match(found[-1]).group(1)) if found else 0
    problems = []
    for path, fields in entries(folder):
        problems += problems_of(path, fields)
        number += 1
        cells = [str(number), *(fields.get(field, "").replace("|", chr(92) + "|") for field in FIELDS)]
        found.append("| " + " | ".join(cells) + " |")
    return found, problems


def main() -> int:
    found, problems = rows(ARCHIVE, FOLDER)
    print("\n".join(HEADER + found))
    for problem in problems:
        print(f"ai_use_log: {problem}", file=sys.stderr)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
