"""Tests of `factory export --public` (FR-166, proposed with RC-006; the public read-only view of FR-194).

The snapshot is checked as files: what it holds, what it must not hold, and
that nothing in it needs a server. No test opens a browser.
"""

import base64
import json
import re
import shutil
import time
from pathlib import Path

import jsonschema
import pytest

from factory.application import lifecycle_links
from factory.center import export
from factory.center.adapters import LiveAdapter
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
    assert set(answers) == {"overview", "inbox", "portfolio", "projects", "projects/trusscalc", "projects/trusscalc/graph", "projects/trusscalc/network",
                            "projects/trusscalc/workflow", "projects/trusscalc/lifecycle", "projects/trusscalc/plans", "projects/trusscalc/session", "proposals",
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
    assert not re.search(r"planned|pending decision|RC-P\d", rest, re.I)                         # planned screens are the owner's alone
    assert 'type="module"' not in rest and "<link" not in rest and 'src="' not in rest and "crossorigin" not in rest
    assert "factory-token" not in rest and 'name="factory-token" content=""' in built            # the token belongs to a start of the server
    [entry] = export._MODULE.findall(built)
    for script in export.DIST.glob("assets/*.js"):                                              # the script of the page is written into it, no other
        assert (script.read_text(encoding="utf-8").strip()[:200] in page) == (script == export._asset(export.DIST, entry))
    assert "import.meta" not in page                                                            # which only a module may say
    linked = [export._asset(export.DIST, reference) for reference in export._STYLESHEET.findall(built)]
    assert linked and page.count("<style>") == len(linked)                                     # every stylesheet the page links, no other
    for sheet in linked:
        assert f"{sheet.read_text(encoding='utf-8').strip()[-120:]}</style>" in page                 # its end: at its head the fonts are written in
    assert page.index("window.FACTORY_DATA") < page.index("<style>") < page.index('<div id="root">') < page.rindex("<script>")
    assert re.sub(r"\s", "", rest) == re.sub(r"<script[^>]*></script>|<link[^>]*>|<meta name=\"factory-token\"[^>]*>|\s", "", built)


@pytest.mark.req("FR-166", "QR-024")
def test_export_carries_its_fonts_inside_the_page_and_their_licences_beside_it(made, tmp_path):
    folder = tmp_path / "public"
    assert made.factory("export", "--public", folder).code == 0
    style = "".join(re.findall(r"<style>(.*?)</style>", (folder / "index.html").read_text(encoding="utf-8"), re.S))
    fonts = sorted((export.DIST / "fonts").glob("*.woff2"))
    assert len(fonts) == 3 and len(re.findall(r"url\(", style)) == 3                               # nothing else is asked for
    for font in fonts:
        assert f"url(data:font/woff2;base64,{base64.b64encode(font.read_bytes()).decode()})" in style, font.name
    for licence in (export.DIST / "fonts").glob("*-OFL.txt"):
        assert (folder / "fonts" / licence.name).read_bytes() == licence.read_bytes()


def planned_in(value) -> list:
    """Every link that is planned as a whole, and every planned part of a link, wherever it stands in an answer."""
    if isinstance(value, dict):
        own = [value] if value.get("state") == "planned" else []
        return own + list(value.get("planned") or []) + [found for part in value.values() for found in planned_in(part)]
    return [found for part in value for found in planned_in(part)] if isinstance(value, list) else []


@pytest.mark.req("FR-166", "FR-194")
def test_export_holds_no_planned_link_and_no_planned_part_of_a_link(made, tmp_path):
    """The owner's decision 14 of 29 Dec 2026: what is only planned is not public. The local resource keeps it."""
    made.to_evidence()
    folder = tmp_path / "public"
    assert made.factory("export", "--public", folder).code == 0
    assert planned_in(LiveAdapter(made.project.repo).get("lifecycle"))
    answers = {path.name: json.loads(path.read_text(encoding="utf-8")) for path in folder.rglob("*.json")}
    assert answers["projects-trusscalc-lifecycle.json"]["data"]["tasks"]
    assert planned_in(answers) == [] and planned_in(data_of(folder)) == []
    texts = [text for parts in lifecycle_links.PLANNED_PARTS.values() for text in parts.values()]
    for path in folder.rglob("*"):
        if path.is_file():
            held = path.read_text(encoding="utf-8")
            assert texts and not [text for text in texts if text in held], path


@pytest.mark.req("FR-166")
def test_a_link_planned_as_a_whole_leaves_the_export_and_the_rest_still_conforms():
    shown = json.loads((CONTRACT.parent / "fixtures" / "lifecycle.warning.json").read_text(encoding="utf-8"))["data"]
    left = export._without_planned(shown)
    assert any(link["state"] == "planned" for task in shown["tasks"] for link in task["links"]) and planned_in(left) == []
    assert [task["id"] for task in left["tasks"]] == [task["id"] for task in shown["tasks"]]
    assert errors(schema("lifecycle"), left) == []


def test_export_refuses_a_page_of_more_than_one_script(made, tmp_path):
    dist = tmp_path / "dist"
    shutil.copytree(export.DIST, dist)
    page = (dist / "index.html").read_text(encoding="utf-8")
    (dist / "index.html").write_text(page.replace("</head>", '<script type="module" src="/assets/second.js"></script>\n</head>'), encoding="utf-8")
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
    assert "stopped; [a command], see [a local path]" in json.dumps(answers)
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
    for hint in ("factory serve --session", "factory approve plan PLN-20261213T100000Z-1a2b3c --from draft/TASK-0004", "factory export --public FOLDER",
                 "factory project create"):
        assert export._without_commands_and_paths(f"Run {hint}.") == "Run [a command]."
    assert export._without_commands_and_paths("see https://github.com/work/x; the AI Software Factory") == "see https://github.com/work/x; the AI Software Factory"


CUT = "[a local path]"
clean = export._without_commands_and_paths


@pytest.mark.parametrize("path", [
    r"C:\Users\A Name\run.log", "C:/Users/A Name/my files/run.log", r"d:\work\x", r"C:\\Users\\A Name\\run.log",
    "file:///C:/Users/A%20Name/run.log", "file:///home/ann/run.log", "file://server/share/run.log", "FILE:/home/ann/x", "file:C:/Users/ann/x",
    r"\\server\share\A Name\run.log", r"\\\\server\\share\\run.log", "//server/share/run.log", r"\\?\C:\Users\A Name\run.log",
    "/c/Users/A Name/run.log", "/mnt/c/Users/ann/run.log", "/cygdrive/c/Users/ann/run.log",
    "/home/ann/my files/run.log", "/Users/ann/run.log", "/root/x", "/tmp/x", "/work/x", "/var/log/x.log", "/opt/tool/bin/x", "/srv/www/x", "/etc/passwd",
    "/private/var/folders/x", "/usr/local/bin/x", "/__w/project/project/x", "/run/user/1000/x", "/Volumes/My Disk/x", "~/.factory/config.toml",
    "~ann/x", "-I/usr/include/x", "%2Fhome%2Fann%2Fx", "C%3A%5CUsers%5Cann", "%252Fhome%252Fann", "/anything/ann",
    "http://127.0.0.1:8787/v0/overview", "http://localhost", "http://localhost:8787/#/projects/x", "https://LOCALHOST/x?file=/home/ann/my files/x",
    "http://localhost:1/home/ann b/my files/x", "http://[::1]:8787/", "http://0.0.0.0:80", "http://ann@localhost:1/x", "ws://127.0.0.1:1/x", "127.0.0.1:8787",
    "localhost:8787/x", "http://a.localhost/x", "http://192.168.1.4/x", "http://my-laptop/x", "https://example.org/a/%2Fhome%2Fann", "https://ann:x@example.org/a",
    "https://example.org/a,/home/ann/x", "https://example.org/a=C:/Users/ann", "ssh://host/home/ann", "vscode://file/home/ann/x"])
def test_issue_150_a_line_is_cut_from_the_first_word_that_may_name_a_place_on_a_machine(path):
    for before in ("", "see ", "see src/a.py, then ", "https://example.org/a, "):
        assert clean(f"{before}{path} and more prose\nnext line") == f"{before}{CUT}\nnext line"
    for before, after in (('"', '"'), ("(", ")"), ("path=", ";"), ("log:", ""), ("**", "**"), ("*", "*"), ("- ", ""), ("-", ""), ("}", ""), ("~~", "~~"), ("<", ">")):
        if (before, path[0]) not in (("-", "-"), ("<", "-")):
            assert clean(f"see {before}{path}{after}").removeprefix("see ").removeprefix("- ") == CUT, (before, path)


@pytest.mark.parametrize("text", [
    "src/trusscalc/report/table.py and tests/acceptance/TASK-0004.md", "GET /v0/projects/trusscalc/drafts/TASK-0004", "/v0/jobs/x", ".factory/config.toml",
    "https://github.com/owner/repo/blob/main/home/x.py", "https://example.org/c/Users/x and http://example.org", "(see https://example.org:8443/a).",
    "http://localhost.example.org/x", "./tmp/x and ../home/x", "src/home/ann.py", "docs/usr/x.md", "draft/TASK-0004", "owner/draft-TASK-0004",
    "and/or, 3/4, km/h, a / b, // a remark", "TASK-0004: the file: none", "10:30/11:00", "the ratio is ~5/6", "origin/main", "10% of 5%", "a\n\nb\r\nc\n"])
def test_issue_150_a_text_without_a_sign_of_a_machine_stays_as_it_is(text):
    assert clean(text) == text


@pytest.mark.parametrize("text, left", [
    ("see src\\trusscalc\\table.py now", "see "), ("a\\b", ""), ("in #/projects/trusscalc/plans", "in "), ("tests/**/c/x.py and src/a.py", ""),
    ("only **/x.py may change", "only "), ("src/{name}/c/x.py", ""), ("a </tmp> tag", "a "), ("localhost is this machine", "")])
def test_issue_150_what_the_coarse_rule_loses_although_it_names_no_machine(text, left):
    assert clean(text) == left + CUT


@pytest.mark.parametrize("held", ["/home/bob/x", r"C:\Users\bob\x", "%2Fhome%2Fbob%2Fx", "C%3A%5CUsers%5Cbob", "%252Fhome%252Fbob%252Fx", "file:///home/bob/x", "%2Fodd%20place%2Fbob",
                                  "http://localhost:8787/bob", "x,/home/bob/x", "q=forces&next=https://example.org/a", "/projects/a%20b"])
@pytest.mark.parametrize("start", ["http://host.example/?file=", "https://host.example/a/b?x=1&file=", "https://host.example/a#", "https://host.example/a?x#at=",
                                   "https://host.example/a(b)?file="])
def test_issue_150_a_web_address_always_loses_its_query_and_its_fragment(start, held):
    left = f"see {re.split('[?#]', start)[0]}"
    assert clean(f"see {start}{held} b/my files/x\nnext") == f"{left} {CUT}\nnext"         # a folder may go on after the space


def test_issue_150_a_query_without_a_sign_of_a_machine_leaves_the_rest_of_the_line():
    assert clean("see https://host.example/a?x=1&part=2#part-2 now") == "see https://host.example/a now"


@pytest.mark.parametrize("folder", ["D:\\Odd Place\\trusscalc", "/odd place/ann/trusscalc", "/home/ann"])
def test_issue_150_the_folders_of_the_exporting_machine_are_cut_in_every_spelling(folder):
    here, slashes = export._folders(folder), folder.replace("\\", "/")
    spellings = {folder, slashes, slashes.replace("/", "\\"), slashes.replace("/", "\\\\"), slashes.replace(" ", "%20"), slashes.upper()}
    if folder[1] == ":":
        spellings |= {"/d" + slashes[2:], "/mnt/d" + slashes[2:]}
    for spelling in spellings:
        for text in (f"in {spelling}", f"in {spelling}/src/a b/x.py", f"in vscode://file{spelling}/x", f"in a{spelling} b", f"in ?file={spelling}/x"):
            assert clean(text, here) == "in " + CUT, text
    assert clean("src/ann/trusscalc and https://example.org/a", here) == "src/ann/trusscalc and https://example.org/a"


def test_issue_150_an_export_names_neither_the_folder_of_the_project_nor_the_home_folder_in_any_text(made, tmp_path, monkeypatch):
    home = tmp_path / "odd home"
    monkeypatch.setattr(Path, "home", lambda: home)
    graph = json.loads(SAMPLE_GRAPH.read_text(encoding="utf-8"))
    graph["nodes"][0]["label"] = f"at x{made.project.repo}/src\nand x{home}/y"
    graph["nodes"][1]["source_file"] = "src\\a.py"
    (made.project.repo / "graphify-out").mkdir()
    (made.project.repo / "graphify-out" / "graph.json").write_text(json.dumps(graph), encoding="utf-8")
    assert made.factory("export", "--public", tmp_path / "public").code == 0
    nodes = data_of(tmp_path / "public")["projects/trusscalc/graph"]["data"]["nodes"]
    assert nodes[0]["label"] == f"at {CUT}\nand {CUT}" and nodes[1]["file"] == "src/a.py"


def texts_of(value, key=""):
    """Every text of an answer with the name of its field."""
    if isinstance(value, dict):
        return [found for name, part in value.items() for found in texts_of(part, name)]
    if isinstance(value, list):
        return [found for part in value for found in texts_of(part, key)]
    return [(key, value)] if isinstance(value, str) else []


def test_issue_150_the_rule_for_texts_damages_no_identifier_and_no_name_of_a_file(made, tmp_path, monkeypatch):
    made.to_evidence()
    (made.project.repo / "graphify-out").mkdir()
    shutil.copy(SAMPLE_GRAPH, made.project.repo / "graphify-out" / "graph.json")
    seen, rule = [], export._without_paths
    monkeypatch.setattr(export, "_without_paths", lambda text, here: seen.append((text, rule(text, here))) or rule(text, here))
    assert made.factory("export", "--public", tmp_path / "public").code == 0
    assert len(seen) > 500 and [pair for pair in seen if pair[0] != pair[1]] == []               # the exported example is whole
    exported = {answer["resource"] for answer in data_of(tmp_path / "public").values()} | {"plan-live"}
    assert not any("allowed_paths" in json.dumps(schema(name)) for name in exported)              # a glob would be lost
    for file in (CONTRACT.parent / "fixtures").glob("*.json"):
        if file.name.split(".")[0] in exported:
            changed = {key for key, text in texts_of(json.loads(file.read_text(encoding="utf-8"))) if rule(text, export.NOWHERE) != text}
            assert changed <= {"folder", "registry", "command", "powershell", "action", "text", "error", "fact", "ref"}, (file.name, changed)


@pytest.mark.parametrize("piece", ["a", " ", "/", "\\", "\\\\", "a ", "a,", ", ", "C:", "C:\\", "/home/", "/home/a, ", "/home/a b", "//", "~", "file:", "https://",
                                   "\\\\a", "factory run <", 'factory run "', "factory run '", "factory run ", "factory run A-", "http://a?", "http://a?/tmp/ ", "http://a?%25",
                                   "http://localhost", "localhost ", "a@", "%2F", "*", "**/", "a.", "1:", "https://a.b/c ", "https://a.b/c?", "-", "\n", "a/", "a/ ",
                                   ' --project "', " --project '", " --project \"a\"^%", "git -C ", " (cmd) or ", " (cmd) or a (PowerShell)"])
def test_issue_150_a_long_line_is_cleaned_in_a_time_that_grows_with_its_length_only(piece):
    here = export._folders("/home/a b/c", "C:\\Users\\a")
    for text in (piece * (300_000 // len(piece)), "https://" + piece * (300_000 // len(piece)), "a " + piece * (300_000 // len(piece)) + "/home/a b/c"):
        started = time.monotonic()
        clean(text, here)
        assert time.monotonic() - started < 10                # a quadratic pattern needs minutes
