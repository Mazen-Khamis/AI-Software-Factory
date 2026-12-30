"""ADR-0017 requires the reviewed frontend to reproduce in the keyless build container."""

import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
NEXT = Path("src/factory/center/next")
CONTRACT = Path("docs/03-architecture/spec/command-center")


def assets(folder):
    return {path.relative_to(folder): path.read_bytes() for path in folder.rglob("*") if path.is_file()}


@pytest.mark.req("FR-164", "FR-167", "IR-025", "IR-026", "QR-024")
@pytest.mark.skipif(sys.platform == "win32" or not Path("/.dockerenv").exists(),
                    reason="ADR-0017 builds only in the keyless development or CI container")
def test_next_build_matches_every_shipped_byte(tmp_path):
    build = tmp_path / NEXT
    shutil.copytree(ROOT / NEXT, build, ignore=shutil.ignore_patterns("node_modules", "dist", "generated"))
    shutil.copytree(ROOT / CONTRACT, tmp_path / CONTRACT)
    for command in (["ci", "--ignore-scripts"], ["run", "build"], ["test"]):
        subprocess.run(["npm", *command], cwd=build, check=True, timeout=180)
    assert assets(build / "dist") == assets(ROOT / NEXT / "dist")


@pytest.mark.req("QR-024")
def test_the_two_copies_of_the_tokens_are_the_same():
    """`/tokens.css` and the build read the same colours and fonts (ADR-0017): one file, held twice."""
    assert (ROOT / "src/factory/center/tokens.css").read_bytes() == (ROOT / NEXT / "src/tokens.css").read_bytes()


@pytest.mark.req("QR-024")
def test_every_font_of_the_tokens_is_a_file_of_the_repository_with_its_open_licence():
    """No other site is asked for a font, and each font lies beside its licence, the OFL 1.1 (question 12 of 29 Dec 2026)."""
    tokens, fonts = (ROOT / "src/factory/center/tokens.css").read_text(encoding="utf-8"), ROOT / NEXT / "public/fonts"
    named = re.findall(r"url\(/fonts/([\w-]+\.woff2)\)", tokens)
    assert len(named) == tokens.count("url(") == tokens.count("@font-face") == 3
    assert sorted(named) == sorted(path.name for path in fonts.glob("*.woff2"))
    for font in named:
        assert (fonts / font).read_bytes()[:4] == b"wOF2" == (ROOT / NEXT / "dist/fonts" / font).read_bytes()[:4]
        (licence,) = [path for path in fonts.glob("*-OFL.txt") if font.startswith(path.name.removesuffix("-OFL.txt"))]
        assert "SIL OPEN FONT LICENSE Version 1.1 - 26 February 2007" in licence.read_text(encoding="utf-8")


@pytest.mark.req("FR-164")
def test_every_screen_without_a_source_quotes_its_row_of_the_function_map():
    """Package D0: what the navigation calls planned, or waiting for a change record, is in the function map word for word."""
    table = (ROOT / NEXT / "src/navigation.ts").read_text(encoding="utf-8").split("unbuilt:Record", 1)[1].split("\n}\n", 1)[0]
    entries = re.findall(r"\{name:'([^']+)', icon:'\w+',(?: decision:'(RC-P\d)',)?(?: adr:'ADR-\d{4}',)?(?: builtBy:'D\d+',)?\s+source:\['([\d.]+)', '([^']+)', '([^']+)'\]\}", table)
    assert len(entries) == table.count("source:[") == 15
    sections = dict(re.findall(r"^### ([\d.]+) [^\n]*\n(.*?)(?=^##|\Z)", (ROOT / "docs/design/function-map.md").read_text(encoding="utf-8"), re.S | re.M))
    for name, decision, section, screen, shows in entries:
        rows = [row for row in sections[section].splitlines() if row.startswith(f"| {screen} | {shows} |")]
        assert len(rows) == 1, name
        assert "RC-P" not in rows[0] if not decision else decision in rows[0], name
