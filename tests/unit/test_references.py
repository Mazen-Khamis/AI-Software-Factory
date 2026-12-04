"""Every reference a reader or a tool follows inside the repository leads somewhere.

Checked: the relative links and anchors of every Markdown file, and the static files that the packaging, the
workflows, the browser checks and the fixture loaders name. Not checked: links to other sites, paths that are built
at run time, and paths written as plain text or code in a sentence. A link from another site to an old path of this
repository is not redirected by anything here.
"""

import json
import re
import subprocess
import tomllib
from pathlib import Path
from urllib.parse import unquote

import pytest

pytestmark = pytest.mark.support

ROOT = Path(__file__).resolve().parents[2]

# Markdown files whose links are not checked, each with its reason.
NOT_CHECKED = {
    "docs/90-archive/": "superseded documents, kept as they were; the README says that their links may be dead",
    "docs/07-optimization/research/sources/": "notes on other sites, copied as they were found",
}
# Paths named in a workflow or a script that exist only while it runs, each with its reason.
MADE_AT_RUN_TIME = {
    "reports/junit.xml": "written by pytest in CI and uploaded from there",
}

FENCE = re.compile(r"^(```|~~~).*?^\1[^\n]*$", re.MULTILINE | re.DOTALL)
CODE = re.compile(r"`[^`\n]*`")
LINK = re.compile(r"!?\[(?:[^\]\[]|\[[^\]]*\])*\]\(\s*<?([^)\s>]+)>?(?:\s+\"[^\"]*\")?\s*\)")
HEADING = re.compile(r"^#{1,6}[ \t]+(.+?)[ \t]*#*[ \t]*$", re.MULTILINE)
HTML_ANCHOR = re.compile(r"<a\s+(?:id|name)=\"([^\"]+)\"")
PATH_IN_A_SCRIPT = re.compile(r"(?<![\w$/.{-])((?:src|tools|tests|docs|schemas|\.github|\.devcontainer)/[\w./*-]+)")


def markdown_files():
    listed = subprocess.run(["git", "-C", str(ROOT), "ls-files", "-z", "--cached", "--others", "--exclude-standard", "*.md"],
                            capture_output=True, text=True, encoding="utf-8")
    names = [name for name in listed.stdout.split("\0") if name] if listed.returncode == 0 else \
        [path.relative_to(ROOT).as_posix() for path in ROOT.rglob("*.md")]
    return sorted(name for name in names if (ROOT / name).is_file() and not name.startswith(tuple(NOT_CHECKED)))


def prose(text):
    """The text without fenced blocks; `links_of` also leaves out what stands in code spans."""
    return FENCE.sub("", text)


def anchors_of(text):
    """The anchors GitHub gives the headings of a Markdown text, and those written as HTML."""
    found, counts = set(HTML_ANCHOR.findall(text)), {}
    for title in HEADING.findall(prose(text)):
        title = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", title)                 # a link in a heading counts with its text
        slug = re.sub(r"[^\w\- ]", "", title.replace("`", "").strip().lower()).replace(" ", "-")
        number = counts.get(slug, 0)
        counts[slug] = number + 1
        found.add(slug if number == 0 else f"{slug}-{number}")
    return found


def links_of(text):
    return [target for target in LINK.findall(CODE.sub("", prose(text))) if not re.match(r"[a-z][a-z0-9+.-]*:", target, re.IGNORECASE)]


def broken_links(name):
    file = ROOT / name
    text = file.read_text(encoding="utf-8")
    problems = []
    for link in links_of(text):
        path, _, anchor = link.partition("#")
        target = (file.parent / unquote(path)).resolve() if path else file
        if not target.exists():
            problems.append(f"{name}: {link} leads to no file")
        elif anchor and target.suffix == ".md" and unquote(anchor).lower() not in anchors_of(target.read_text(encoding="utf-8")):
            problems.append(f"{name}: {link} names no heading of {target.relative_to(ROOT).as_posix()}")
    return problems


def test_every_relative_link_and_anchor_of_the_markdown_files_resolves():
    files = markdown_files()
    assert len(files) > 50, "the Markdown files of the repository were not found"
    problems = [problem for name in files for problem in broken_links(name)]
    assert not problems, "\n" + "\n".join(problems)


def test_the_anchor_of_a_heading_is_formed_as_github_forms_it():
    text = "# One: Two (three)\n\n## `factory init` and more\n\n## Twice\n\n## Twice\n\n```\n# not a heading\n```\n<a id=\"own\"></a>\n"
    assert anchors_of(text) == {"one-two-three", "factory-init-and-more", "twice", "twice-1", "own"}
    assert links_of("[a](x.md#y) `[b](not.md)` ![c](p.png) [d](https://example.org/z.md) [e](<with space.md>)") == ["x.md#y", "p.png"]


def test_every_pattern_of_the_package_data_names_a_file():
    setup = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["tool"]["setuptools"]
    folders = setup["package-dir"]
    for package, patterns in setup["package-data"].items():
        folder = ROOT / folders.get(package, Path(folders[""], *package.split(".")).as_posix())
        empty = [pattern for pattern in patterns if not any(path.is_file() for path in folder.glob(pattern))]
        assert not empty, f"package-data of {package} in pyproject.toml names no file: {empty}"


def named_paths(name):
    """The paths of this repository that a workflow or a script names in its text."""
    return sorted(set(PATH_IN_A_SCRIPT.findall((ROOT / name).read_text(encoding="utf-8"))) - set(MADE_AT_RUN_TIME))


@pytest.mark.parametrize("name", [".github/workflows/tests.yml", ".devcontainer/devcontainer.json", "tests/browser/run.sh",
                                  "tests/browser/README.md"])
def test_every_path_a_workflow_or_the_browser_checks_name_exists(name):
    missing = [path for path in named_paths(name) if not any(ROOT.glob(path.rstrip("/.")))]
    assert not missing, f"{name} names paths that do not exist: {missing}"
    if name.endswith("run.sh"):
        scripts = re.search(r"for script in ([\w ]+); do", (ROOT / name).read_text(encoding="utf-8")).group(1).split()
        assert scripts and all((ROOT / "tests" / "browser" / f"{script}.py").is_file() for script in scripts)


def test_the_fixture_loaders_and_the_schema_loader_find_their_files():
    from factory import records
    from factory.center import adapters, server
    assert (server.STATIC / "index.html").is_file() and any(records.SCHEMA_DIR.glob("*.schema.json"))
    cases = json.loads((adapters.FIXTURES / adapters.CASES).read_text(encoding="utf-8"))
    for resource, case in cases["default"].items():
        assert (adapters.FIXTURES / f"{resource}.{case}.json").is_file(), f"{resource}.{case}.json"
    resources = set(cases["default"])
    for identifier, case in cases["by_identifier"].items():
        assert any((adapters.FIXTURES / f"{resource}.{case}.json").is_file() for resource in resources), identifier
