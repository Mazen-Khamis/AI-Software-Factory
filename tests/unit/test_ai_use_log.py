"""The AI use log in two parts (CR-005): the frozen archive `docs/ai-use-log.md` and one file per work session
under `docs/ai-use-log/`, printed as one table by `tools/ai_use_log.py`."""
import importlib.util
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.req("CR-005")

REPO = Path(__file__).resolve().parents[2]
TOOL = REPO / "tools" / "ai_use_log.py"

ENTRY = ("# wp/{slug}, {date}\n\n- **Date:** {date}\n- **Tool and model:** a tool, a model\n- **Task:** {task}\n"
         "- **Result and affected files:** one file\n- **Human review:** Open\n")


def load_tool():
    spec = importlib.util.spec_from_file_location("ai_use_log", TOOL)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def write_log(tmp_path: Path, entries: dict[str, str]) -> tuple[Path, Path]:
    archive = tmp_path / "ai-use-log.md"
    archive.write_text("# AI Use Log\n\n| No. | Date | Tool and model | Task | Result and affected files | Human review |\n"
                       "| --- | --- | --- | --- | --- | --- |\n| 94 | 12 Dec 2026 | a tool | task 94 | files | Open |\n"
                       "| 95 | 12 Dec 2026 | a tool | task 95 | files | Open |\n", encoding="utf-8")
    folder = tmp_path / "ai-use-log"
    folder.mkdir()
    for name, text in entries.items():
        (folder / name).write_text(text, encoding="utf-8")
    return archive, folder


def test_every_entry_of_the_repository_has_the_five_fields_and_a_name_of_the_form():
    tool = load_tool()
    entries = tool.entries(tool.FOLDER)
    assert entries, "the folder docs/ai-use-log/ holds no entry"
    assert [problem for path, fields in entries for problem in tool.problems_of(path, fields)] == []


def test_the_whole_log_is_the_archive_followed_by_the_files_in_the_order_of_their_names_numbered_on(tmp_path):
    tool = load_tool()
    archive, folder = write_log(tmp_path, {
        "2026-12-14-later.md": ENTRY.format(slug="later", date="14 Dec 2026", task="the later task"),
        "2026-12-13-earlier.md": ENTRY.format(slug="earlier", date="13 Dec 2026", task="the earlier | task"),
    })
    rows, problems = tool.rows(archive, folder)
    assert problems == []
    assert [row.split(" | ")[0] for row in rows] == ["| 94", "| 95", "| 96", "| 97"]
    assert rows[2] == "| 96 | 13 Dec 2026 | a tool, a model | the earlier \\| task | one file | Open |"
    assert "the later task" in rows[3]


def test_a_file_without_a_field_or_with_a_wrong_name_or_date_is_named_with_its_problem(tmp_path):
    tool = load_tool()
    archive, folder = write_log(tmp_path, {
        "2026-12-13-short.md": ENTRY.format(slug="short", date="13 Dec 2026", task="a task").replace("- **Human review:** Open\n", ""),
        "notes.md": ENTRY.format(slug="notes", date="13 Dec 2026", task="a task"),
        "2026-12-13-moved.md": ENTRY.format(slug="moved", date="14 Dec 2026", task="a task"),
    })
    _, problems = tool.rows(archive, folder)
    assert problems == [
        "2026-12-13-moved.md: the field `Date` (14 Dec 2026) is not the date of the name",
        "2026-12-13-short.md: the field `Human review` is missing or empty",
        "notes.md: the name is not <yyyy-mm-dd>-<branch slug>.md",
    ]


def test_the_tool_prints_an_arrow_even_on_a_cp1252_console(tmp_path):
    docs = tmp_path / "docs"
    docs.mkdir()
    write_log(docs, {"2026-12-14-arrow.md": ENTRY.format(slug="arrow", date="14 Dec 2026", task="plan → task")})
    scripts = tmp_path / "tools"
    scripts.mkdir()
    tool = shutil.copy(TOOL, scripts)
    done = subprocess.run([sys.executable, tool], env={**os.environ, "PYTHONIOENCODING": "cp1252:strict"},
                          capture_output=True, encoding="utf-8", check=True)
    assert "plan → task" in done.stdout


def test_the_tool_prints_the_archive_and_the_folder_as_one_table_and_exits_with_zero():
    done = subprocess.run([sys.executable, "-I", str(TOOL)], capture_output=True, text=True, encoding="utf-8", cwd=REPO)
    assert done.returncode == 0, done.stderr
    lines = done.stdout.splitlines()
    assert lines[0].startswith("| No. | Date |")
    assert any(line.startswith("| 95 |") for line in lines)
    entry_files = list((REPO / "docs" / "ai-use-log").glob("*.md"))
    assert lines[-1].startswith(f"| {95 + len(entry_files)} |"), lines[-1][:80]
