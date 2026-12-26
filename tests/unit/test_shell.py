"""The commands the factory shows its owner, for cmd and PowerShell on Windows and for a POSIX shell elsewhere (issue #154)."""

import ast
import base64
import json
import re
import shlex
import subprocess
import sys
from pathlib import Path

import jsonschema
import pytest

from factory import shell
from factory.application.scrub import folders, without_paths
from factory.center import assistant, export, resources
from factory.center.adapters import LiveAdapter
from helpers.cli_project import CliProject

ROOT = Path(__file__).resolve().parents[2]
CONTRACT = ROOT / "docs" / "03-architecture" / "spec" / "command-center"

pytestmark = pytest.mark.req("IR-020", "FR-146")

FOLDERS = [r"C:\work\trusscalc", r"C:\work\R&D (x)\p^q", r"C:\100% sure\%TEMP%\x", r"C:\a$b\$HOME\$(calc)", r"C:\a`tb", r"C:\it's",
           "C:\\\u201cq\u201d \u2018s\u2019", "C:\\a b\\", "C:\\ab\\", "C:\\a$ b\\", "C:\\a\\%b\\%c%", r"C:\!x;y,z={}#~[]+@", r"\\srv\share\a b",
           "-x", "@x"]
# What a record, GitHub or a model could hold to add a second command, for either shell
HOSTILE = ['x" & echo PWNED>pwned & "', "x\necho PWNED>pwned", "x\r\necho PWNED>pwned\r\n", "x & echo PWNED>pwned", "x; echo PWNED>pwned",
           "x'; echo PWNED>pwned; '", "x\u201d; echo PWNED>pwned; \u201c", "x\u2019; echo PWNED>pwned; \u2018", "$(echo PWNED>pwned)",
           '`"; echo PWNED>pwned', "x|sort", 'x^" & echo PWNED>pwned', "%COMSPEC% /c echo PWNED>pwned", 'x\\" & echo PWNED>pwned & rem', "--%",
           ">pwned", "<pwned", "@(echo PWNED>pwned)", "%TEMP:~0,1^%&echo PWNED>pwned", "x\u2028echo PWNED>pwned", "x\x00\x1a\x1b[2Jy", "\u202ex"]


@pytest.fixture
def windows(monkeypatch):
    monkeypatch.setattr(shell, "WINDOWS", True)


@pytest.fixture
def posix(monkeypatch):
    monkeypatch.setattr(shell, "WINDOWS", False)


def one_command_in_cmd(line: str) -> bool:
    """Whether cmd reads one command: outside quotes no sign that joins or redirects, and no %NAME% it would replace."""
    outside = re.sub(r"\^.", "", re.sub(r'"[^"]*"', "", line))
    return not re.search(r'[&|<>()%\x00-\x1f\u2028"]', outside) and not re.search(r"%[^%\"^]*%", line)


def one_command_in_powershell(line: str) -> bool:
    """Whether PowerShell reads one command: every word is bare, or in quotes that nothing in it ends or opens for a value."""
    single, double = "'\u2018\u2019\u201a\u201b", "\"\u201c\u201d\u201e"
    word = rf"(?:[\w./:=…-]+|'(?:[^{single}]|[{single}]{{2}})*'|\"[^$`{double}]*\")"
    return re.fullmatch(rf"{word}(?: {word})*", line) is not None and not re.search(r"[\x00-\x1f\u2028]", line)


# ----------------------------------------------------------- one text, or two

@pytest.mark.parametrize("folder", [r"C:\work\a b", r"C:\work\R&D (x)\p^q", r"C:\it's", r"C:\!x;y,z={}#~[]+@"])
def test_a_command_that_is_the_same_in_both_shells_has_one_text(windows, folder):
    """Issue #154: double quotes are right in cmd and PowerShell; nothing is printed twice without need."""
    made = shell.line("factory run TASK-0001 --project", folder)
    assert made == f'factory run TASK-0001 --project "{folder}"' and shell.in_powershell(made) is None
    assert shell.in_words(made) == f"{made} (cmd and PowerShell)" and shell.in_terminal(made) == made


@pytest.mark.parametrize("folder, cmd, powershell", [
    (r"C:\a$b", r'"C:\a$b"', r"'C:\a$b'"),
    (r"C:\a`b", r'"C:\a`b"', r"'C:\a`b'"),
    (r"C:\$it's", r'"C:\$it' + "'s\"", r"'C:\$it''s'"),
    (r"C:\%TEMP%\x", r'"C:\\"^%"TEMP"^%"\x"', r'"C:\%TEMP%\x"'),
    ("C:\\\u201cq\u201d", '"C:\\\u201cq\u201d"', "'C:\\\u201cq\u201d'"),
    ("C:\\ab\\", '"C:\\ab\\\\"', '"C:\\ab\\"'),
])
def test_a_folder_the_shells_read_differently_gives_two_texts(windows, folder, cmd, powershell):
    """Issue #154: `$`, a backtick, a curly quote and a last backslash are signs of PowerShell, `%` is one of cmd."""
    made = shell.line("git -C", folder, "pull --ff-only origin main")
    assert made == f"git -C {cmd} pull --ff-only origin main"
    assert shell.in_powershell(made) == f"git -C {powershell} pull --ff-only origin main"
    assert shell.in_words(made) == shell.in_terminal(made) == f"{made} (cmd) or {shell.in_powershell(made)} (PowerShell)"


@pytest.mark.parametrize("folder", ["/home/a b/$x", "/w/it's", "/w/`id`", '/w/a"b', "/w/a\\b", "/w/plain", "-x"])
def test_elsewhere_the_command_is_for_a_posix_shell(posix, folder):
    """Issue #154: the same place quotes for a POSIX shell, which reads the folder back as it is."""
    made = shell.line("factory run TASK-0001 --project", folder)
    assert shlex.split(made)[-1].removeprefix("./") == folder and shell.in_powershell(made) is None
    assert shell.in_words(made) == f"{made} (bash)"


@pytest.mark.parametrize("text", HOSTILE)
def test_a_value_is_data_and_never_adds_a_second_command(windows, text):
    """Issue #154: whatever a record, GitHub or a model holds, bare, in quotes or as a folder, the hint stays one command."""
    for made in (shell.line(f"factory run {text} --again"), shell.line(f'factory decide BLK-1 retry --note "{text}"'),
                 shell.line("factory inbox --project", text)):
        assert made.startswith("factory ") and one_command_in_cmd(made), made
        assert one_command_in_powershell(shell.in_powershell(made) or made), shell.in_powershell(made) or made


@pytest.mark.parametrize("text", HOSTILE)
def test_a_value_adds_no_second_command_in_a_posix_shell(posix, text):
    """Issue #154, the same elsewhere: the only signs outside quotes are those of plain words."""
    made = shell.line(f"factory run {text} --again")
    assert "\n" not in made and not [word for word in shlex.shlex(made, punctuation_chars=True) if set(word) <= set("();<>|&")], made
    assert not re.search(r'"[^"]*[$`][^"]*"', re.sub(r"'[^']*'", "", made))


@pytest.mark.skipif(sys.platform != "win32", reason="cmd and PowerShell are programs of Windows")
def test_both_shells_of_windows_hand_over_the_folder_as_it_is_and_run_nothing_else(tmp_path):
    """Issue #154, in cmd.exe and Windows PowerShell 5.1 themselves, with a program that only prints its arguments."""
    (tmp_path / "show.py").write_text("import json, sys\nprint(json.dumps(sys.argv[1:]))\n", encoding="utf-8")
    lines = [shell.line("python show.py --project", folder, "pull --ff-only") for folder in FOLDERS]
    hostile = [shell.line(f"python show.py {text}") for text in HOSTILE]
    expected = [["--project", shell._no_option(folder), "pull", "--ff-only"] for folder in FOLDERS]

    in_cmd = [subprocess.run(f'cmd.exe /D /S /C "{line}"', cwd=tmp_path, capture_output=True).stdout for line in lines + hostile]
    assert [json.loads(answer) for answer in in_cmd[:len(lines)]] == expected and all(answer.count(b"[") == 1 for answer in in_cmd[len(lines):])
    script = "\n".join(shell.in_powershell(line) or line for line in lines + hostile)
    in_powershell = subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-EncodedCommand",
                                    base64.b64encode(script.encode("utf-16-le")).decode()], cwd=tmp_path, capture_output=True).stdout.splitlines()
    assert [json.loads(answer) for answer in in_powershell[:len(lines)]] == expected and len(in_powershell) == len(lines + hostile)
    assert not (tmp_path / "pwned").exists()


# ------------------------------------------------------- the answers of the core

@pytest.fixture
def awkward(tmp_path, monkeypatch, capsys, windows):
    """A project in a folder whose name both shells read, with a change that waits, and `factory` called with --project."""
    made = CliProject(tmp_path, monkeypatch, capsys)
    made.to_evidence()
    folder = tmp_path / "R&D $HOME %TEMP% it's"
    monkeypatch.chdir(tmp_path)
    made.project.repo.rename(folder)
    made.folder = folder
    return made


def test_every_command_of_an_answer_has_its_form_for_powershell(awkward):
    """Issue #154: `inbox`, `workflow` and `overview` with --json; the schemas allow the field, and the other fields stay."""
    folder = str(awkward.folder)
    for label in ("inbox", "workflow", "overview"):
        answer = awkward.factory(label, "--project", folder)
        in_json = awkward.factory(label, "--project", folder, "--json")
        found = [part for part in _dicts(in_json.json["data"]) + _dicts(in_json.json["next"]) if str(part.get("command", "")).startswith("factory ")]
        assert found and answer.code == 0
        for part in found:
            assert one_command_in_cmd(part["command"]) and one_command_in_powershell(part["powershell"]), part
            assert part["powershell"].endswith("'" + folder.replace("'", "''") + "'"), part
    shown = awkward.factory("inbox", "--project", folder)
    assert "(cmd) or factory approve change" in shown.next and shown.next.endswith("(PowerShell)")


def test_a_command_with_one_text_has_no_second_field(tmp_path, monkeypatch, capsys, windows):
    """Issue #154: the field is there only where it says something."""
    made = CliProject(tmp_path, monkeypatch, capsys)
    answer = made.factory("inbox", "--project", made.project.repo, "--json")
    assert "powershell" not in answer.out and answer.json["next"]["command"].endswith(f'--project "{made.project.repo}"')


def test_the_envelope_of_the_command_center_conforms_with_both_forms_and_the_public_view_with_none(windows):
    """Issue #154: `next` and an item of the inbox carry `powershell`; the export takes it out with the command (FR-166)."""
    command = shell.line("factory approve change RUN-20261202T140733Z-a81c27 --project", r"C:\a$b")
    item = {"kind": "approve_change", "task": "TASK-0002", "run": "RUN-20261202T140733Z-a81c27", "record": None, "reason": f"see {shell.in_words(command)}",
            "command": command, "plan": None, "project": "trusscalc", "since": None, "decision_by": "human"}
    made = resources.envelope("inbox", {"outcome": "done", "next": {"command": command}, "error": None}, {"items": [item], "count": 1})
    assert made["next"]["powershell"] == made["data"]["items"][0]["powershell"] == shell.in_powershell(command)
    for name, value in (("envelope", made), ("inbox", made["data"])):
        schema = json.loads((CONTRACT / "schemas" / f"{name}.schema.json").read_text(encoding="utf-8"))
        jsonschema.Draft202012Validator(schema).validate(value)
    public = export._without_commands_and_paths(made["data"])
    assert "powershell" not in public["items"][0] and public["items"][0]["command"] is None
    assert public["items"][0]["reason"] == "see [a command]"


def test_the_public_view_keeps_nothing_of_a_folder_cmd_reads(windows):
    """Issue #154: the form for cmd leaves its quotes for a `%`; the whole folder is part of the command that is taken out."""
    text = f"stopped; type {shell.in_words(shell.line('factory plan run PLN-1 --project', 'secret%TEMP%place'))} again"
    assert export._without_commands_and_paths(text) == "stopped; type [a command] again"


def test_the_record_of_a_stop_names_the_shell_and_no_folder(windows):
    """Issue #154: a stop keeps its next step as a text; the folder of this machine is taken out of both forms (ADR-0024)."""
    for folder in (r"C:\work\a b", r"C:\a$b\%TEMP%"):
        step = shell.step_in_words({"command": shell.line("factory plan run PLN-1 --project", folder)})
        assert shell.without_folder(step) == "factory plan run PLN-1 (cmd and PowerShell)"
        step = f"commit, then: {shell.in_words(shell.line('git -C', folder, 'pull'))}"
        assert shell.without_folder(step) == "commit, then: git pull (cmd and PowerShell)"
    assert shell.step_in_words({"action": "wait"}) == "wait" and shell.step_in_words(None) is None


# ------------------------------------- what leaves the machine names no folder, however a shell writes it

# Every name holds the word "hidden" on each side of a sign that a shell writes in another form
NAMES = ["hidden & hidden", "hidden%TEMP%hidden", "hidden $x it's hidden", "it's hidden`$(hidden)", "hidden % hidden's $hidden & %hidden%"]


def sentences(folder: str) -> list[str]:
    """What a hint, a reason or a note of a stop can hold: a command of the factory or of Git, alone and inside a sentence."""
    run, pull = shell.line("factory plan run PLN-1 --project", folder), shell.line("git -C", folder, "pull --ff-only origin main")
    other = shell.in_powershell(run) or run
    return [run, other, f"stopped; {shell.in_words(run)} goes on", f"commit, then: {shell.in_words(pull)}, and again {shell.in_words(run)}",
            f"cut in the middle: {run[:-3]}", f"cut in the middle: {other[:-3]}"]


@pytest.mark.req("SR-046", "FR-170")
@pytest.mark.parametrize("on_windows", [True, False])
@pytest.mark.parametrize("name", NAMES)
def test_the_assistant_is_given_the_commands_without_the_folder_of_the_project(tmp_path, monkeypatch, capsys, name, on_windows):
    """Issue #154: nothing the model provider gets names the folder, in a command, in a sentence or in the reason of a failure."""
    monkeypatch.setattr(shell, "WINDOWS", on_windows)
    made = CliProject(tmp_path, monkeypatch, capsys)
    made.to_evidence()
    folder = tmp_path / name
    monkeypatch.chdir(tmp_path)
    made.project.repo.rename(folder)

    class Telling(LiveAdapter):
        told, fails = "", False

        def get(self, resource, **named):
            if self.fails and resource == "workflow":
                return {"outcome": "refused", "error": {"text": self.told}, "data": {}}
            answer = json.loads(json.dumps(super().get(resource, **named)))
            if resource == "inbox":
                answer["data"]["items"][0]["reason"] = self.told
            return answer

    adapter = Telling(folder)
    raw = json.dumps(adapter.get("inbox"))
    assert "hidden" in raw and "--project" in raw                                   # there is something to keep back
    for tool, given in (("overview", {}), ("workflow", {}), ("inbox", {}), ("chain", {"requirement": "REQ-0001"}), ("use", {})):
        text, failed = assistant.read(adapter, tool, given)
        assert not failed and "hidden" not in text and "--project " not in text, (tool, text)
    assert '"factory approve change RUN-' in assistant.read(adapter, "inbox", {})[0]          # the command itself stays
    for place in (str(folder), name, f"sub/{name}"):                                          # also a folder that is no whole path
        for adapter.told in sentences(place):
            adapter.fails = False
            assert "hidden" not in assistant.read(adapter, "inbox", {})[0], adapter.told
            adapter.fails = True
            text, failed = assistant.read(adapter, "workflow", {})
            assert failed and "hidden" not in text, adapter.told


@pytest.mark.req("FR-166")
@pytest.mark.parametrize("on_windows", [True, False])
@pytest.mark.parametrize("name", NAMES)
def test_the_public_view_and_the_record_of_a_stop_name_no_folder_either(monkeypatch, name, on_windows):
    """Issue #154, as for the assistant: the texts of the export, and those of a record that is signed and pushed."""
    monkeypatch.setattr(shell, "WINDOWS", on_windows)
    for place in (name, f"sub/{name}", f"C:\\work\\{name}" if on_windows else f"/work/{name}"):
        for text in sentences(place):
            assert "hidden" not in export._without_commands_and_paths(text), text
            assert "hidden" not in without_paths(text, folders()), text


def _dicts(value) -> list[dict]:
    if isinstance(value, list):
        return [found for part in value for found in _dicts(part)]
    return [value, *(found for part in value.values() for found in _dicts(part))] if isinstance(value, dict) else []


# ------------------------------------------------------- the check that stays

SHIPPED = ("project_files", "merge_rule.py")                   # files of a project, not hints of this machine
SAYS = {"action", "note", "show", "Refused", "Usage", "Environment", "PlatformProblem", "Apart", "End", "Problem", "Step", "DraftError"}
A_COMMAND = re.compile(r"(?:\b(?:run|with|type|then|first)|[:(;]) (?:factory|git|gh|ssh-keygen|python3?|taskkill|tasklist) (?!asks|reads)-?-?[a-z]")
BY_HAND = re.compile(r'(?:--project|-C) ["\']?$')


def _texts(node: ast.AST) -> list[tuple[int, str]]:
    """The literal texts a call says; what stands inside a call of `factory.shell` is written for a shell already."""
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and getattr(node.func.value, "id", "") == "shell":
        return []
    if isinstance(node, ast.JoinedStr):                        # one text, with a mark where a value stands
        text = "".join(part.value if isinstance(part, ast.Constant) else "\0" for part in node.values)
        return [(node.lineno, text), *(found for part in node.values if not isinstance(part, ast.Constant) for found in _texts(part))]
    if isinstance(node, ast.Constant):
        return [(node.lineno, node.value)] if isinstance(node.value, str) else []
    return [found for child in ast.iter_child_nodes(node) for found in _texts(child)]


def hints_without_a_shell(source: str) -> list[tuple[int, str]]:
    found = []
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Call) and (getattr(node.func, "id", None) or getattr(node.func, "attr", None)) in SAYS:
            found += [(line, text) for part in [*node.args, *(word.value for word in node.keywords)] for line, text in _texts(part)
                      if A_COMMAND.search(f" {text}")]
        if isinstance(node, ast.JoinedStr):                    # a folder that is put between quotes by hand
            found += [(node.lineno, part.value) for part in node.values if isinstance(part, ast.Constant) and BY_HAND.search(part.value)]
    return sorted(set(found))


def test_no_hint_of_the_core_is_written_past_the_one_place():
    """Issue #154: a command in a sentence names its shell (`shell.in_words`), and a folder gets into a command only there."""
    wrong = {}
    for path in sorted((ROOT / "src" / "factory").rglob("*.py")):
        if path.name != "shell.py" and not set(SHIPPED) & set(path.parts) and (found := hints_without_a_shell(path.read_text(encoding="utf-8"))):
            wrong[str(path.relative_to(ROOT))] = found
    assert wrong == {}


def test_the_check_finds_a_hint_without_a_shell():
    """Issue #154: the check itself."""
    assert hints_without_a_shell('action("then run factory init again")') and hints_without_a_shell('x = f\'factory run --project "{folder}"\'')
    assert hints_without_a_shell('action(f"{a}: git pull")') and not hints_without_a_shell('action(f"then: {shell.in_words(\'git pull\')}")')
