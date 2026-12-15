"""Tests of reading the answer of a role tolerantly with its meaning kept strict, and of keeping the answers of a failed role
run (RC-016, FR-186, FR-187): the forms the live acceptance of 15 Dec 2026 met, in which four of five role runs failed at
the parser. Nothing here calls a model."""

import pytest

from factory import role_output
from factory.role_runs import Answer, Finding

REVIEW = {"verdict": "ok", "findings": [{"severity": "note", "path": "src/x.py", "text": "Fine."}]}
YAML = "verdict: ok\nfindings:\n  - severity: note\n    path: src/x.py\n    text: Fine.\n"
JSON = '{"verdict": "ok", "findings": [{"severity": "note", "path": "src/x.py", "text": "Fine."}]}'


@pytest.mark.req("FR-186", "FR-187")
@pytest.mark.parametrize("name, text", [
    ("fenced yaml", f"```yaml\n{YAML}```\n"),
    ("fenced json", f"```json\n{JSON}\n```"),
    ("bare fence", f"```\n{JSON}\n```"),
    ("prose, then yaml", f"Here is my review of the change.\n\n{YAML}"),
    ("prose around a fence", f"I reviewed the diff.\n\n```json\n{JSON}\n```\n\nLet me know if you need more."),
    ("prose around braces", f"My answer: {JSON} That is all."),
    ("bare json", JSON),
    ("bare yaml", YAML),
    ("windows line endings", f"```yaml\r\n{YAML.replace(chr(10), chr(13) + chr(10))}```"),
    # the review of #116: prose before a colon reads as YAML, and a fence that quotes the diff comes before the answer
    ("prose with a colon, no fence", f"Looking at the diff:\n{JSON}"),
    ("a quoted yaml fence before the answer", f"The task file says:\n```yaml\nid: TASK-0001\nallowed_paths: [src/]\n```\nMy review:\n```yaml\n{YAML}```"),
    ("a quoted json fence before the answer", 'The diff adds\n```json\n{"name": "x"}\n```\nso:\n```json\n' + JSON + "\n```"),
])
def test_the_one_object_of_an_answer_is_read_in_every_form_a_model_gives_it(name, text):
    assert role_output.read_document(text, "verdict") == REVIEW, name


@pytest.mark.req("FR-186", "FR-187")
@pytest.mark.parametrize("text", ["I cannot review this change.", "OK", "", "```python\nprint(1)\n```", "- a list\n- not a mapping\n",
                                  "verdict ok findings none", "Looking at the diff:\n  nothing to say", '{"findings": []}',
                                  "```yaml\nid: TASK-0001\n```"])
def test_a_text_that_holds_no_object_with_the_required_field_is_read_as_nothing(text):
    assert role_output.read_document(text, "verdict") is None            # the role run fails; the text is kept, never guessed at
    assert role_output.read_document('{"ranked": []}', "verdict") is None and role_output.read_document('{"ranked": []}', "ranked") == {"ranked": []}


@pytest.mark.req("FR-187")
def test_the_verdict_is_read_in_any_case_and_spelling_and_every_other_value_stays_what_it_is():
    for written in ("ok", "OK", " Ok ", "changes_requested", "Changes requested", "changes-requested", "CHANGES REQUESTED"):
        assert role_output.verdict_of(written) in ("ok", "changes_requested"), written
    assert role_output.verdict_of("Changes requested") == "changes_requested" and role_output.verdict_of("OK") == "ok"
    for other in ("approved", "ok with notes", "changes", "", None, True, 1):
        assert role_output.verdict_of(other) == other, other                # strict meaning: the refusal names the value as given


@pytest.mark.req("FR-186")
def test_a_path_is_spelled_as_the_diff_spells_it_and_a_line_is_dropped(tmp_path):
    checkout = tmp_path / "trusscalc"
    (checkout / "src").mkdir(parents=True)
    for written, read in [
        ("src/x.py", "src/x.py"), ("src\\trusscalc\\x.py", "src/trusscalc/x.py"), ("./src/x.py", "src/x.py"),
        (str(checkout / "src" / "x.py"), "src/x.py"), (str(checkout).replace("\\", "/") + "/src/x.py", "src/x.py"),
        ("src/x.py:12", "src/x.py"), ("src/x.py:12-20", "src/x.py"), ("src/x.py#L12", "src/x.py"), ("src/x.py#L12-L20", "src/x.py"),
        (str(checkout / "src" / "x.py") + ":7", "src/x.py"), (" src/x.py ", "src/x.py"),
        ("none", "none"), ("None", "none"), ("", "none"), ("N/A", "none"),
        ("/somewhere/else/x.py", "/somewhere/else/x.py"), ("../x.py", "../x.py"),       # still invalid: the role run fails
    ]:
        assert role_output.path_of(written, checkout) == read, written


@pytest.mark.req("FR-186")
def test_conform_changes_the_spelling_of_an_answer_and_nothing_of_its_meaning(tmp_path):
    answer = Answer("m", "not reported", (Finding("Blocking", "src\\x.py:3", "Wrong."), Finding("note", "none", "Fine.")), "Changes requested", "raw")
    conformed = role_output.conform(answer, tmp_path)
    assert conformed.verdict == "changes_requested" and conformed.text == "raw" and conformed.model_reported == "m"
    assert [(f.severity, f.path, f.text) for f in conformed.findings] == [("blocking", "src/x.py", "Wrong."), ("note", "none", "Fine.")]


@pytest.mark.req("FR-186")
def test_the_usage_of_two_answers_is_added_and_a_count_one_of_them_lacks_is_not_reported():
    first = {"billing": "api", "source": "s", "models": {"m": {"input": 10, "output": 5}}, "tokens": {"input": 10, "output": 5},
             "estimated_cost_usd": 0.001, "billed_cost_usd": None, "turns": 1}
    second = {**first, "models": {"m": {"input": 20, "output": 1}}, "tokens": {"input": 20, "output": 1}, "estimated_cost_usd": 0.002}
    summed = role_output.summed_usage(first, second)
    assert summed["tokens"] == {"input": 30, "output": 6} and summed["models"] == {"m": {"input": 30, "output": 6}}
    assert summed["estimated_cost_usd"] == pytest.approx(0.003) and summed["turns"] == 2 and summed["billing"] == "api"
    partial = role_output.summed_usage(first, {**second, "tokens": {"input": "not reported", "output": 1}, "estimated_cost_usd": "not reported"})
    assert partial["tokens"] == {"input": "not reported", "output": 6} and partial["estimated_cost_usd"] == "not reported"
    assert role_output.summed_usage(first, "not reported") == "not reported"


@pytest.mark.req("FR-186")
def test_the_answers_of_a_failed_role_run_are_kept_in_the_state_of_the_human_as_they_came(tmp_path, monkeypatch):
    monkeypatch.setenv("USERPROFILE", str(tmp_path / "home"))
    role_run = "RR-20261215T174347Z-5f7f42"
    sentence = role_output.kept_sentence(role_run, ["Sure! ```json\n{}\n```", '{"verdict": "approved"}'],
                                         ["the answer holds no verdict", "the verdict 'approved' is not one of ok, changes_requested"])
    file = tmp_path / "home" / ".factory" / "role-outputs" / f"{role_run}.txt"
    assert sentence == f"the answer of the model is kept at {file}" and file.is_file()
    text = file.read_text(encoding="utf-8")
    assert text.startswith(f"# role run {role_run}: the answers of the model as they came, unsigned, not a record")
    assert "# answer 1: the answer holds no verdict\nSure! ```json\n{}\n```\n" in text
    assert "# answer 2: the verdict 'approved' is not one of ok, changes_requested\n{\"verdict\": \"approved\"}\n" in text
    assert role_output.kept_path(role_run) == file


@pytest.mark.req("FR-186")
def test_a_kept_file_another_program_holds_is_said_and_stops_nothing(tmp_path, monkeypatch):
    """Windows refuses to replace a file another program holds open; the role run still ends with its reason."""
    monkeypatch.setenv("USERPROFILE", str(tmp_path / "home"))
    from pathlib import Path

    def held(self, *args, **kwargs):
        raise PermissionError(13, "The process cannot access the file because it is being used by another process", str(self))

    monkeypatch.setattr(Path, "write_text", held)
    sentence = role_output.kept_sentence("RR-20261215T174347Z-5f7f42", ["x"], ["no verdict"])
    assert sentence.startswith("the answer of the model could not be kept at ") and "being used by another process" in sentence
    assert "RR-20261215T174347Z-5f7f42.txt" in sentence
