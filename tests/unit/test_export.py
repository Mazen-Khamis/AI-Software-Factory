"""Tests of `factory export --public` (FR-166, proposed with RC-006; the public read-only view of FR-194).

The snapshot is checked as files: what it holds, what it must not hold, and
that nothing in it needs a server. No test opens a browser.
"""

import json
import re
import shutil
from pathlib import Path

import jsonschema
import pytest

from factory.center import export
from factory.cli import output
from factory.cli.app import build_parser
from helpers.cli_project import CliProject
from helpers.records_project import FRAME

pytestmark = pytest.mark.req("FR-166")

ROOT = Path(__file__).resolve().parents[2]
CONTRACT = ROOT / "docs" / "03-architecture" / "spec" / "command-center" / "schemas"
SAMPLE_GRAPH = ROOT / "tests" / "fixtures" / "graphify" / "graph.json"
LOCAL_PATH = re.compile(r"[A-Za-z]:\\\\|/home/|/tmp/|/Users/|/work/|\\.factory/config|--project|--human-key|--recording-key")
TOKEN = "ghp_" + "a1B2c3D4e5F6g7H8"                       # has the form of a token of GitHub; it is none
DATA = re.compile(r"<script>window\.FACTORY_READ_ONLY=true;window\.FACTORY_DATA=(.*?);</script>\n", re.S)


@pytest.fixture
def made(tmp_path, monkeypatch, capsys):
    return CliProject(tmp_path, monkeypatch, capsys)


def schema(name: str) -> dict:
    return json.loads((CONTRACT / f"{name}.schema.json").read_text(encoding="utf-8"))


def errors(checked: dict, value) -> list[str]:
    return [error.message for error in jsonschema.Draft202012Validator(checked).iter_errors(value)]


def markup(page: str) -> str:
    """The page without what stands inside its scripts and styles: the built frontend is text the checks of the page skip."""
    return re.sub(r"<script>.*?</script>|<style>.*?</style>", "", page, flags=re.S)


def data_of(folder: Path) -> dict:
    """`window.FACTORY_DATA` of the page, which is the first thing in its head."""
    page = (folder / "index.html").read_text(encoding="utf-8")
    found = DATA.search(page)
    assert found and page[:found.start()].rstrip(" ").endswith("<head>\n")
    return json.loads(found[1].replace("<\\/", "</"))


def test_export_of_an_open_project_holds_the_answers_of_every_screen_and_nothing_of_this_machine(made, tmp_path):
    made.to_evidence()
    graph = json.loads(SAMPLE_GRAPH.read_text(encoding="utf-8"))
    graph["nodes"][0]["label"] = f"a label with {TOKEN} in it"
    (made.project.repo / "graphify-out").mkdir()
    (made.project.repo / "graphify-out" / "graph.json").write_text(json.dumps(graph), encoding="utf-8")
    folder = tmp_path / "public"
    records_before = made.project.git("rev-parse", "refs/heads/factory-records")
    answer = made.factory("export", "--public", folder, "--json")
    assert answer.code == 0 and made.project.git("rev-parse", "refs/heads/factory-records") == records_before
    files = answer.json["data"]["files"]
    assert {"index.html", export.MARKER, "data/overview.json", "data/inbox.json", "data/portfolio.json", "data/projects.json",
            "data/projects-trusscalc.json", "data/projects-trusscalc-chains-REQ-0001.json", "data/projects-trusscalc-graph.json",
            "data/projects-trusscalc-session.json", "data/proposals.json"} <= set(files)
    assert sorted(path.relative_to(folder).as_posix() for path in folder.rglob("*") if path.is_file()) == files

    answers = data_of(folder)
    assert set(answers) == {"overview", "inbox", "portfolio", "projects", "projects/trusscalc", "projects/trusscalc/graph",
                            "projects/trusscalc/workflow", "projects/trusscalc/plans", "projects/trusscalc/session", "proposals",
                            "projects/trusscalc/chains/REQ-0001"}
    for path, envelope in answers.items():
        assert errors(schema("envelope"), envelope) == [] and errors(schema(envelope["resource"]), envelope["data"]) == [], path
        assert envelope["derived"]["source"] == "export" and "folder" not in json.dumps(envelope), path
        assert json.loads((folder / "data" / (path.replace("/", "-") + ".json")).read_text(encoding="utf-8")) == envelope
    waiting = answers["inbox"]["data"]["items"]                                 # no command and no next step at all (RC-007)
    assert waiting and all(item["command"] is None for item in waiting) and all(e["next"] is None for e in answers.values())
    portfolio = answers["portfolio"]["data"]
    assert portfolio["registry"] is None and portfolio["inbox"] == waiting and portfolio["projects"][0]["session"]["open"] is False
    assert answers["projects/trusscalc/session"]["data"]["open"] is False and answers["proposals"]["data"]["proposals"] == []
    assert len(answers["projects/trusscalc/graph"]["data"]["nodes"]) == 25
    text = json.dumps(answers)
    assert "factory approve" not in text and not LOCAL_PATH.search(text), LOCAL_PATH.search(text)

    for path in folder.rglob("*"):
        if path.is_file():
            text = path.read_text(encoding="utf-8")
            assert not output.SECRETS.search(text) and TOKEN not in text, path
            for private in (str(tmp_path), str(made.project.human), str(made.project.repo.resolve())):
                assert private not in text and private.replace("\\", "\\\\") not in text, path
            if path.name != "index.html":                                            # the page holds the built frontend as well
                assert not LOCAL_PATH.search(text), (path, LOCAL_PATH.search(text))


@pytest.mark.req("FR-166", "FR-194")
def test_export_opens_from_the_folder_without_a_server_read_only_and_without_a_token(made, tmp_path):
    folder = tmp_path / "public"
    assert made.factory("export", "--public", folder).code == 0
    page = (folder / "index.html").read_text(encoding="utf-8")
    built = (export.DIST / "index.html").read_text(encoding="utf-8")
    assert "window.FACTORY_READ_ONLY=true" in page and page.count("</script>") == 2           # the answers, and the one script
    rest = markup(page)
    assert 'type="module"' not in rest and "<link" not in rest and 'src="' not in rest and "crossorigin" not in rest
    assert "factory-token" not in rest and 'name="factory-token" content=""' in built            # the token belongs to a start of the server
    for script in export.DIST.glob("assets/*.js"):
        assert script.read_text(encoding="utf-8").strip()[:200] in page                          # the script is written into the page
    linked = [export._asset(export.DIST, reference) for reference in export._STYLESHEET.findall(built)]
    assert linked and page.count("<style>") == len(linked)                                     # every stylesheet the page links, no other
    for sheet in linked:
        assert f"<style>{sheet.read_text(encoding='utf-8').strip()[:120]}" in page
    assert page.index("window.FACTORY_DATA") < page.index("<style>") < page.index('<div id="root">') < page.rindex("<script>")
    assert re.sub(r"\s", "", rest) == re.sub(r"<script[^>]*></script>|<link[^>]*>|<meta name=\"factory-token\"[^>]*>|\s", "", built)


def test_export_refuses_a_build_of_more_than_one_script(made, tmp_path):
    dist = tmp_path / "dist"
    shutil.copytree(export.DIST, dist)
    (dist / "assets" / "second.js").write_text("// a second chunk", encoding="utf-8")
    with pytest.raises(export.ExportRefused, match="2 scripts"):
        export.write(tmp_path / "public", {}, dist)
    assert not (tmp_path / "public").exists()


@pytest.mark.parametrize("level", ["restricted", "local only"])
def test_export_is_refused_for_a_project_that_is_not_open_and_writes_nothing(made, tmp_path, level):
    made.project.commit("main", {".factory/frame.yaml": FRAME.replace(b"confidentiality: open", f"confidentiality: {level}".encode())})
    folder = tmp_path / "public"
    answer = made.factory("export", "--public", folder, "--json")
    assert answer.code == 1 and answer.json["error"]["code"] == "export_refused" and level in answer.json["error"]["text"]
    assert not folder.exists()


def test_export_writes_only_into_an_empty_folder_or_one_it_wrote_before(made, tmp_path):
    folder = tmp_path / "documents"
    folder.mkdir()
    (folder / "letter.txt").write_text("not an export", encoding="utf-8")
    answer = made.factory("export", "--public", folder, "--json")
    assert answer.code == 1 and answer.json["error"]["code"] == "export_refused"
    assert [path.name for path in folder.iterdir()] == ["letter.txt"]
    shutil.rmtree(folder)
    assert made.factory("export", "--public", folder).code == 0 and made.factory("export", "--public", folder).code == 0


def test_a_file_of_the_folder_that_windows_still_holds_stops_the_export_with_its_reason(made, tmp_path, monkeypatch):
    folder = tmp_path / "public"
    assert made.factory("export", "--public", folder).code == 0

    def held(self, text, encoding=None, newline=None):
        raise PermissionError(32, "The process cannot access the file because it is being used by another process", str(self))

    monkeypatch.setattr(Path, "write_text", held)
    answer = made.factory("export", "--public", folder, "--json")
    assert answer.code != 0 and "being used by another process" in answer.json["error"]["text"], answer


@pytest.mark.req("FR-170", "FR-166", "FR-194")
def test_export_holds_no_question_for_the_assistant_and_no_address_of_a_server(made, tmp_path):
    made.to_evidence()
    folder = tmp_path / "public"
    assert made.factory("export", "--public", folder, "--json").code == 0
    rest = markup((folder / "index.html").read_text(encoding="utf-8"))
    assert "<link" not in rest and 'src="' not in rest and "factory-token" not in rest             # nothing is loaded, no token
    for path in folder.glob("data/*.json"):
        text = path.read_text(encoding="utf-8")
        for word in ("/v0/ask", "/v0/assistant", "X-Factory-Ask", "POST", '"command": "factory'):
            assert word not in text, (path.name, word)


@pytest.mark.req("FR-166", "FR-194")
def test_issue_150_a_command_or_a_path_inside_a_text_of_the_project_is_not_exported_and_the_answers_still_conform(made, tmp_path):
    made.to_evidence()
    graph = json.loads(SAMPLE_GRAPH.read_text(encoding="utf-8"))
    graph["nodes"][0]["label"] = 'stopped; factory decide BLK-20261203T082655Z-d4410f retry --note "<why>", see C:\\Users\\A Name\\run.log now'
    (made.project.repo / "graphify-out").mkdir()
    (made.project.repo / "graphify-out" / "graph.json").write_text(json.dumps(graph), encoding="utf-8")
    folder = tmp_path / "public"
    assert made.factory("export", "--public", folder).code == 0
    answers = data_of(folder)
    assert "stopped; [a command], see [a local path] now" in json.dumps(answers)
    texts = [json.dumps(answers), markup((folder / "index.html").read_text(encoding="utf-8")),
             *(path.read_text(encoding="utf-8") for path in folder.glob("data/*.json"))]
    for text in texts:
        assert not export._COMMAND.search(text) and not LOCAL_PATH.search(text) and "terminal" not in text
        assert not re.search(r'"command": "', text)
    for path, envelope in answers.items():
        assert errors(schema("envelope"), envelope) == [] and errors(schema(envelope["resource"]), envelope["data"]) == [], path


def test_issue_150_every_subcommand_of_the_command_line_is_known_to_the_export():
    subcommands = next(action.choices for action in build_parser()._actions if isinstance(action.choices, dict))
    assert set(export.SUBCOMMANDS) == set(subcommands)
    for hint in ("factory serve --session", "factory approve plan PLN-20261213T100000Z-1a2b3c --from draft/TASK-0004", "factory export --public FOLDER"):
        assert export._without_commands_and_paths(f"Run {hint}.") == "Run [a command]."
    assert export._without_commands_and_paths("see https://github.com/work/x; the AI Software Factory") == "see https://github.com/work/x; the AI Software Factory"
