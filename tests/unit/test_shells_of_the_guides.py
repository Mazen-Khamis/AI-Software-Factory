"""Every command block of the documents the owner works from names its shell (issue #154).

The line before a block of commands names it: `cmd:`, `PowerShell:`, `cmd and PowerShell:`, `bash:` or `cmd, PowerShell and
bash:`, with a remark in brackets where one helps. A block of something else names its language behind the three backticks.
"""

import re
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
# What the owner does not work from: requirements and decisions (accepted texts), reports, research, the history, the agents' own rules.
LEFT_OUT = ("docs/00-", "docs/01-", "docs/02-", "docs/03-architecture/adr/", "docs/05-", "docs/06-", "docs/07-", "docs/90-", "docs/releases/",
            "docs/ai-use-log", ".claude/", "AGENTS.md", "CHANGELOG.md", "src/factory/project_files/", "src/factory/center/next/")
FENCE = {"cmd": "bat", "PowerShell": "powershell", "cmd and PowerShell": "shell", "cmd, PowerShell and bash": "shell", "bash": "bash"}
LABEL = re.compile(rf"\s*(?:\d+\. )?({'|'.join(sorted(FENCE, key=len, reverse=True))})(?: \([^()]*\))?:")
BLOCK = re.compile(r"^(?P<indent> *(?:\d+\. )?)```(?P<info>\S*)\n(?P<body>.*?)^ *```$", re.DOTALL | re.MULTILINE)
PLACEHOLDER = re.compile(r"<[^<>\n]+>")
PROGRAMS = r"(?:git|gh|factory|python3?|docker|pip|npm|ssh-add|ssh-keygen|icacls|cmdkey|set|call|cd|copy|mkdir|where(?:\.exe)?|export)"
COMMAND = re.compile(rf"\s*{PROGRAMS} ")
# what only one of the two shells reads as it is meant, outside double quotes; inside them; and an argument that is empty, which
# PowerShell 5.1 leaves out
ONE_SHELL = re.compile(r"['^&|<>$`;%]|(?<!\S)@|\\$|^\s*(?:set|call|where|export|foreach|for) |^\s*cd /d ", re.MULTILINE)
ONE_SHELL_IN_QUOTES = re.compile(r"[$`]|%\w+%")
EMPTY = re.compile(r'(?<!\S)""(?!\S)')


def documents() -> list[str]:
    listed = subprocess.run(["git", "-C", str(ROOT), "ls-files", "*.md"], capture_output=True, text=True, check=True).stdout.split()
    return [name for name in listed if not name.startswith(LEFT_OUT)]


def problems(text: str) -> list[str]:
    """What is wrong with the command blocks of a document, one text each, with the line."""
    found = []
    for block in BLOCK.finditer(text):
        before, body = text[:block.start()], block["body"]
        where = f"line {before.count(chr(10)) + 1}"
        said = (before.rstrip().splitlines() or [""])[-1]
        shell = (LABEL.fullmatch(said) or [None, None])[1]
        if block["info"] in ("", *FENCE.values()) and shell is None:
            found.append(f"{where}: no line before the block names its shell")
        elif shell and block["info"] != FENCE[shell]:
            found.append(f"{where}: a block for {shell} is marked {FENCE[shell]}")
        elif shell is None and any(COMMAND.match(line) for line in body.splitlines()) and block["info"] == "text":
            found.append(f"{where}: a block of commands is marked text")
        elif shell and shell.startswith("cmd") and shell != "cmd":
            plain = PLACEHOLDER.sub("X", body)
            quoted = re.findall(r'"([^"\n]*)"', plain)
            if ONE_SHELL.search(re.sub(r'"[^"\n]*"', "X", plain)) or any(ONE_SHELL_IN_QUOTES.search(part) for part in quoted) \
                    or EMPTY.search(plain):
                found.append(f"{where}: the block is not the same in cmd and PowerShell")
    for number, line in enumerate(BLOCK.sub(lambda block: "\n" * block[0].count("\n"), text).splitlines(), 1):
        for code in re.findall(r"`([^`]+)`", line):
            if COMMAND.match(code) and re.search(r"%[A-Z_]+%|\$env:", code) and not re.search(r"PowerShell|\bcmd\b", line):
                found.append(f"line {number}: `{code}` is for one shell, and the line does not name it")
    return found


@pytest.mark.req("IR-020")
@pytest.mark.parametrize("name", documents())
def test_every_command_block_names_its_shell(name):
    """Issue #154: a block copied into the other shell failed, or did something else."""
    assert problems((ROOT / name).read_text(encoding="utf-8")) == []


@pytest.mark.req("IR-020")
@pytest.mark.parametrize("text, wrong", [
    ("Run:\n\n```\nfactory doctor\n```\n", "names its shell"),
    ("Run:\n\n```shell\nfactory doctor\n```\n", "names its shell"),
    ("Run:\n\n```text\nfactory doctor\n```\n", "marked text"),
    ("cmd:\n\n```bash\nset X=1\n```\n", "is marked bat"),
    ("cmd and PowerShell:\n\n```shell\nset X=1\n```\n", "not the same"),
    ("cmd and PowerShell:\n\n```shell\npython \"%S%\\a.py\"\n```\n", "not the same"),
    ("cmd and PowerShell:\n\n```shell\nfactory decide X retry --note 'why'\n```\n", "not the same"),
    ("cmd and PowerShell:\n\n```shell\ngit add a && git status\n```\n", "not the same"),
    ("cmd and PowerShell:\n\n```shell\ngh run list \\\n  --limit 3\n```\n", "not the same"),
    ("cmd and PowerShell:\n\n```shell\ngh pr create --body \"\"\n```\n", "not the same"),
    ("Type `python %S%\\owner.py use`.\n", "for one shell"),
])
def test_the_check_finds_a_block_without_a_shell_or_with_the_wrong_one(text, wrong):
    """Issue #154: the check itself."""
    assert [found for found in problems(text) if wrong in found]


@pytest.mark.req("IR-020")
def test_the_check_takes_blocks_that_name_their_shell():
    """Issue #154: the check itself; a placeholder in angle brackets is replaced by the reader."""
    assert problems('cmd and PowerShell:\n\n```shell\nfactory reject <RUN-…> --reason "it\'s wrong & late"\n```\n\n'
                    'cmd (once per window):\n\n```bat\nset "X=%Y%"\n```\n\n1. PowerShell:\n\n   ```powershell\n   $env:X = "1"\n   ```\n'
                    '\n```json\n{}\n```\n') == []
