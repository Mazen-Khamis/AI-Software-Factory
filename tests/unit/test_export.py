"""Tests of `factory export --public` (FR-166, proposed with RC-006).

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
from helpers.cli_project import CliProject
from helpers.records_project import FRAME

pytestmark = pytest.mark.req("FR-166")

ROOT = Path(__file__).resolve().parents[2]
CONTRACT = ROOT / "docs" / "03-architecture" / "spec" / "command-center" / "schemas"
SAMPLE_GRAPH = ROOT / "tests" / "fixtures" / "graphify" / "graph.json"
LOCAL_PATH = re.compile(r"[A-Za-z]:\\\\|/home/|/tmp/|/Users/|/work/|\\.factory/config|--project|--human-key|--recording-key")
TOKEN = "ghp_" + "a1B2c3D4e5F6g7H8"                       # has the form of a token of GitHub; it is none


@pytest.fixture
def made(tmp_path, monkeypatch, capsys):
    return CliProject(tmp_path, monkeypatch, capsys)


def schema(name: str) -> dict:
    return json.loads((CONTRACT / f"{name}.schema.json").read_text(encoding="utf-8"))


def errors(checked: dict, value) -> list[str]:
    return [error.message for error in jsonschema.Draft202012Validator(checked).iter_errors(value)]


def test_export_of_an_open_project_holds_the_screens_and_their_answers_and_nothing_of_this_machine(made, tmp_path):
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
    assert {"index.html", "app.css", "tokens.css", "bundle.js", "data.js", "data/overview.json", "data/inbox.json",
            "data/projects-trusscalc.json", "data/projects-trusscalc-chains-REQ-0001.json",
            "data/projects-trusscalc-graph.json"} <= set(files)
    assert sorted(path.relative_to(folder).as_posix() for path in folder.rglob("*") if path.is_file()) == files

    answers = json.loads((folder / "data.js").read_text(encoding="utf-8").removeprefix("window.FACTORY_EXPORT = ").rstrip(";\n"))
    assert set(answers) == {"/v0/overview", "/v0/inbox", "/v0/projects/trusscalc", "/v0/projects/trusscalc/graph",
                            "/v0/projects/trusscalc/workflow", "/v0/projects/trusscalc/plans",
                            "/v0/projects/trusscalc/chains/REQ-0001"}
    for path, envelope in answers.items():
        assert errors(schema("envelope"), envelope) == [] and errors(schema(envelope["resource"]), envelope["data"]) == [], path
        assert envelope["derived"]["source"] == "export" and "folder" not in json.dumps(envelope)
    waiting = answers["/v0/inbox"]["data"]["items"]                             # no command and no next step at all (RC-007)
    assert waiting and all(item["command"] is None for item in waiting) and all(e["next"] is None for e in answers.values())
    assert "factory approve" not in (folder / "data.js").read_text(encoding="utf-8")
    assert len(answers["/v0/projects/trusscalc/graph"]["data"]["nodes"]) == 25

    for path in folder.rglob("*"):
        if path.is_file():
            text = path.read_text(encoding="utf-8")
            assert not LOCAL_PATH.search(text), (path, LOCAL_PATH.search(text))
            assert not output.SECRETS.search(text) and TOKEN not in text, path
            for private in (str(tmp_path), str(made.project.human), str(made.project.repo.resolve())):
                assert private not in text and private.replace("\\", "\\\\") not in text, path


def test_export_opens_from_the_folder_without_a_server(made, tmp_path):
    folder = tmp_path / "public"
    assert made.factory("export", "--public", folder).code == 0
    page, script = (folder / "index.html").read_text(encoding="utf-8"), (folder / "bundle.js").read_text(encoding="utf-8")
    assert 'type="module"' not in page and 'href="/' not in page and 'src="/' not in page
    assert page.index('src="data.js"') < page.index('src="bundle.js"')              # the answers are there before the script runs
    assert not re.search(r"^\s*(import|export)\b", script, flags=re.M)               # a plain script, no module
    assert {"/" + path.relative_to(export.STATIC).as_posix() for path in export.STATIC.rglob("*.js")} - {"/ask.js", "/approve.js"} \
        == {f"/{name}" for name in export.MODULES} == set(re.findall(r'^modules\["([^"]+)"\] = ', script, flags=re.M))
    page = (folder / "index.html").read_text(encoding="utf-8")
    for word in ("approve.js", "ask.js", "factory-token"):                           # no control of a decision and no token (FR-174)
        assert word not in page, word
    for word in ("/v0/changes", "X-Factory-Token", "setDecisionControl(control)", "Approve the change"):
        assert word not in script, word
    for name in export.MODULES:                                                      # every module comes after what it imports
        source = (export.STATIC / name).read_text(encoding="utf-8")
        for imported in re.findall(r'^import .* from "/([^"]+)";$', source, flags=re.M):
            assert export.MODULES.index(imported) < export.MODULES.index(name), (name, imported)
    shared = (export.STATIC / "shared.js").read_text(encoding="utf-8")
    assert "commandHeader = snapshot ? null" in shared and 'if (snapshot) return "";' in shared     # no command, no next step
    assert "if (!snapshot && " in (export.STATIC / "app.js").read_text(encoding="utf-8")      # and no event stream is opened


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


@pytest.mark.req("FR-170", "FR-166")
def test_export_holds_no_tab_ask_and_no_address_of_the_assistant(made, tmp_path):
    made.to_evidence()
    folder = tmp_path / "public"
    assert made.factory("export", "--public", folder, "--json").code == 0
    assert "ask.js" in (export.STATIC / "index.html").read_text(encoding="utf-8") and "ask.js" not in export.MODULES
    for path in folder.rglob("*"):
        if path.is_file():
            text = path.read_text(encoding="utf-8")
            for word in ("/v0/ask", "/v0/assistant", "ask.js", '"Ask"', "X-Factory-Ask", "POST"):
                assert word not in text, (path.name, word)
