"""FR-196, ADR-0025: the action catalog against the parser, the routes, the contract and the page, in both directions."""

import argparse
import importlib
import json
import re
import shlex
import subprocess
import sys
from pathlib import Path

import pytest

from factory import merge
from factory.application import actions
from factory.application.actions import CATALOG
from factory.center import adapters, jobs, routes
from factory.cli import app

ROOT = Path(__file__).resolve().parents[2]
PAGE = ROOT / "src" / "factory" / "center" / "next" / "src"
OPENAPI = json.loads((ROOT / "docs" / "03-architecture" / "spec" / "command-center" / "openapi.json").read_text(encoding="utf-8"))
POLICY = json.loads((ROOT / "schemas" / "factory-policy-1.schema.json").read_text(encoding="utf-8"))
ID = "20261213T100000Z-1a2b3c"
EXAMPLES = {"project": "trusscalc", "task": "TASK-0004", "run": f"RUN-{ID}", "plan": f"PLN-{ID}", "blocker": f"BLK-{ID}",
            "proposal": f"PRP-{ID}", "head": "a" * 40, "before": "b" * 40, "factory": "c" * 40, "requirement": "REQ-0001",
            "branch": "owner/topic", "decision": "retry", "folder": "a folder", "text": "a text", "question": "a question", "prepared": f"PRA-{ID}",
            "name": "plates", "confidentiality": "open", "description": "Checks plates.", "reason": "why", "note": "why"}
SHARED = {"--help", "-h", "--project", "--repo", "--human-key", "--recording-key", "--gh", "--json", "--plain"}
# The routes whose control on the page comes with the pages of the managers (packages 6 to 8 of the SYNAPT run). Whoever builds one
# takes it out: the test of the page fails while a name stands here that the page offers, or that the list of the page has not.
WAITS_FOR_ITS_PAGE: set[str] = set()
by_id = pytest.mark.parametrize("action", CATALOG, ids=lambda action: action.id)


def subcommands(parser=None):
    """Every subcommand of the parser that does something, by its label."""
    parser = parser or app.build_parser()
    groups = [action for action in parser._actions if isinstance(action, argparse._SubParsersAction)]
    if not groups:
        return {parser.get_default("label"): parser}
    return {label: leaf for group in groups for made in group.choices.values() for label, leaf in subcommands(made).items()}


def options_in(words):
    return {word.split("=")[0] for word in words if word.startswith("--")}


# ------------------------------------------------------------------- an entry

@pytest.mark.req("FR-196")
@by_id
def test_an_entry_is_complete_and_consistent(action):
    assert [other.id for other in CATALOG].count(action.id) == 1
    assert action.action_class in (actions.READ_ONLY, actions.PRE_AUTHORISED, actions.APPROVAL_REQUIRED)
    assert action.title and re.fullmatch(r"[A-Z][^\n]+\.", action.effect)
    assert set(action.policy_kinds) <= set(POLICY["properties"]["session"]["properties"]["approves"]["items"]["enum"])
    module, name = action.function.rsplit(".", 1)
    assert callable(getattr(importlib.import_module(module), name))
    names = {given.name for given in action.inputs}
    for text in filter(None, (action.route, action.typed, *action.words, *action.without_click)):
        assert set(re.findall(r"\{(\w+)\}", text)) <= names, text
    assert all(re.fullmatch(given.pattern, EXAMPLES[given.name]) for given in action.inputs if given.pattern)
    assert action.reason_required is bool(names & {"reason", "note"})


@pytest.mark.req("FR-196")
@by_id
def test_the_class_agrees_with_who_signs_and_who_may_prepare(action):
    if action.action_class == actions.READ_ONLY:
        assert action.signed_by == actions.NOBODY and not action.policy_kinds
    if action.action_class == actions.APPROVAL_REQUIRED:
        assert action.signed_by in (actions.HUMAN, actions.HUMAN_OR_SESSION, actions.RECORDING_AT_WORD)
        assert not action.without_click
    # never handed to a session: the one with a route names the command for the terminal and signs nothing (test_project_create.py)
    assert (action.signed_by == actions.HUMAN) <= ((not action.route or action.id == "project-create") and not action.policy_kinds)


@pytest.mark.req("FR-196", "FR-199")
def test_the_actions_open_to_a_manager_are_the_first_scope():
    """To ask for a plan draft is no operation of the core yet: it has no entry. A project is prepared for the workspace only."""
    assert actions.BY_ID["project-create"].prepared_by == (actions.GENERAL_MANAGER,)
    assert {action.id for action in CATALOG if action.prepared_by} == {"project-create", "submitIntent", "answerQuestions", "startPlan", "pausePlan", "resumePlan"}


@pytest.mark.req("FR-196", "FR-191")
def test_only_what_the_requirement_names_goes_on_without_a_click():
    assert {action.id for action in CATALOG if action.without_click} == {"resumeRun", "continueDraft", "startPlan", "pull"}


# ---------------------------------------------------------------- the parser

@pytest.mark.req("FR-196")
def test_every_subcommand_has_an_entry_and_every_entry_with_a_command_has_its_subcommand():
    assert {action.command for action in CATALOG if action.command} == set(subcommands())
    assert [action.id for action in CATALOG if action.command is None] == ["draft-list", "draft-show", "askAssistant"]     # the page reads the drafts


@pytest.mark.req("FR-196")
@pytest.mark.parametrize("label, parser", subcommands().items())
def test_the_entries_of_a_subcommand_name_every_option_it_has_and_no_other(label, parser):
    entries = [action for action in CATALOG if action.command == label]
    named = set().union(*(options_in([*entry.typed.split(), *entry.words, *entry.without_click, *entry.options]) for entry in entries))
    assert named == {option for made in parser._actions for option in made.option_strings} - SHARED


@pytest.mark.req("FR-196", "IR-021")
@pytest.mark.parametrize("action", [action for action in CATALOG if action.command], ids=lambda action: action.id)
def test_the_parser_reads_every_command_of_an_entry_as_that_subcommand(action):
    lines = [shlex.split(action.typed), list(action.words), list(action.without_click)]
    for words in filter(None, lines):
        given = app.build_parser().parse_args([word.format_map(EXAMPLES) for word in words])
        assert given.label == action.command


# ------------------------------------------------------ the routes and the contract

def contract():
    """The POST operations of the contract by path; the two decisions on a change have a path each."""
    posts = {path: methods["post"]["operationId"] for path, methods in OPENAPI["paths"].items() if "post" in methods}
    assert posts.pop("/v0/changes/{run}/{decision}") == "decideChange"
    return {**posts, "/v0/changes/{run}/approve": "approveChange", "/v0/changes/{run}/reject": "rejectChange"}


@pytest.mark.req("FR-196", "IR-035")
def test_the_catalog_and_the_contract_name_the_same_routes():
    assert {action.route: action.id for action in CATALOG if action.route} == contract()


@pytest.mark.req("FR-196", "IR-035", "IR-028")
def test_the_server_takes_every_route_of_the_catalog_and_no_other():
    served = {action.operation for action in routes.ACTIONS}
    for action in CATALOG:
        if action.route and action.id != "askAssistant":
            path = action.route.format_map(EXAMPLES)
            found, decision = routes.find(path), routes.DECISION.fullmatch(path)
            assert (found[0].operation == action.id) if found else decision, path
    assert served == {action.id for action in CATALOG if action.route} - {"askAssistant", "approveChange", "rejectChange"}
    for decision, entry in (("approve", "approveChange"), ("reject", "rejectChange")):
        assert " ".join(adapters.DECISION_WORDS[decision]) == actions.BY_ID[entry].command
    assert set(jobs.LONG) <= served


@pytest.mark.req("FR-196")
def test_the_bound_of_a_reason_is_the_one_of_the_core():
    assert actions.REASON.longest == merge.REASON_LENGTH


# ------------------------------------------------------------------- the page

@pytest.mark.req("FR-196")
def test_the_list_of_the_page_is_the_output_of_its_generator():
    made = subprocess.run([sys.executable, str(ROOT / "tools" / "make_page_actions.py"), "--check"], capture_output=True, text=True)
    assert made.returncode == 0, made.stdout + made.stderr


@pytest.mark.req("FR-196")
def test_the_page_starts_only_actions_of_the_catalog_and_offers_each_of_them():
    sources = {path.name: path.read_text(encoding="utf-8") for path in PAGE.glob("*.ts*") if ".test." not in path.name and path.name != "harness.tsx"}
    listed = set(re.findall(r'^  "([\w-]+)": \{"label"', sources.pop("actions.ts"), flags=re.M))
    used = set(re.findall(r'\bop="([\w-]+)"', "".join(sources.values())))
    used |= set(re.findall(r"'(\w+Plan)'", sources["Plans.tsx"]))                # the controls of a plan come from one list
    used |= set(re.findall(r"(?:ask|renew|dismiss):'(\w+)'", sources["Conversation.tsx"]))      # the three operations of each manager
    assert used | WAITS_FOR_ITS_PAGE == listed and not used & WAITS_FOR_ITS_PAGE
    # one place sends, with the route of the list; a question to a manager needs no dialog and is sent by exchange.ts;
    # the question of the assistant has its own entry and sends no action
    assert {name for name, text in sources.items() if re.search(r"\bpost\(", text)} == {"Confirm.tsx", "exchange.ts", "data.ts"}
    assert "post(operation.path(ids)" in sources["Confirm.tsx"]
    assert {name for name, text in sources.items() if "method:'POST'" in text} == {"Assistant.tsx", "data.ts"}
