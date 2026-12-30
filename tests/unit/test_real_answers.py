"""The real answers against the fixtures (FR-160, FR-161): a field the page can read in the mock and never gets from the core is a gap
that the fixture hides, as the six counts of a project were until 30 Dec 2026.

Compared is each object the real server delivers with the same object in every fixture of its resource. A gap is repaired, or stands
below with its reason.
"""

import json
from pathlib import Path

import pytest

from factory.center import jobs, live_rows
from factory.center.adapters import LiveAdapter, RegistryAdapter
from test_command_center_server import conforms
from test_drafts_resource import QUESTIONS, READY, with_four_drafts
from test_intent import made  # noqa: F401 - the project with the fake drafting platform, made after the others
from test_portfolio import two  # noqa: F401 - two projects with a run each

FIXTURES = Path(__file__).resolve().parents[2] / "docs" / "03-architecture" / "spec" / "command-center" / "fixtures"
# Proposed fields that no command delivers.
NOT_DELIVERED = {
    "overview": {".exceptions[].since", ".projects[].light.since", ".projects[].oldest_waiting_since", ".totals.green", ".totals.grey",
                 ".totals.red", ".totals.yellow",
                 ".projects[].estimated_cost_usd"},                       # read by the page, which then says "not available"
    "inbox": {".items[].since", ".items[].decision_by"},                  # the same
    "project": {".frame.approvers", ".frame.owner", ".graph", ".light.since",
                ".runs[].state", ".runs[].pr", ".runs[].verify-trusted", ".runs[].approval-gate"},      # of GitHub: `github` of the run says them
    "session": {".policy.budget_per_plan_usd", ".policy.projects"},       # they stand beside the policy
    "chain": {".graph"}}
# Delivered, but not for the projects of this test: they have no review, no merge and no agent that reports its tokens.
OF_OTHER_RECORDS = {
    "workflow": {".agents[].outcomes.failed", ".requirements[].tasks[].runs[].tokens.cache_creation",
                 ".requirements[].tasks[].runs[].tokens.cache_read"},
    "lifecycle": {f".tasks[].links[].current[].{name}" for name in ("blocking", "evidence", "findings", "pull_request", "signer")},
    "network": {".cut.run"}}


def data_of(resource):
    answers = [json.loads(path.read_text(encoding="utf-8")) for path in FIXTURES.glob(f"{resource}.*.json")]
    return [answer["data"] for answer in answers if answer["resource"] == resource and answer["data"]]


def objects(value, path=""):
    """Every object in the value as (path, its fields); the items of a list share one path."""
    if isinstance(value, dict):
        yield path, set(value)
        for name, inner in value.items():
            yield from objects(inner, f"{path}.{name}")
    elif isinstance(value, list):
        for inner in value:
            yield from objects(inner, f"{path}[]")


def gaps(resource, real):
    """The fields of the fixtures that no real answer gives, in the objects it does give."""
    given, shown = {}, {}
    for found, answers in ((given, real), (shown, data_of(resource))):
        for answer in answers:
            for path, fields in objects(answer):
                found.setdefault(path, set()).update(fields)
    return {f"{path}.{name}" for path in given for name in shown.get(path, set()) - given[path]}


@pytest.mark.req("FR-160", "FR-161", "IR-025")
def test_no_fixture_shows_a_field_the_core_never_delivers(two, request):  # noqa: F811
    across = RegistryAdapter()
    real: dict[str, list] = {}

    def ask(adapter, resource, **given):
        answer = live_rows.LiveRows(jobs.Jobs(), None, None).added(adapter, adapter.get(resource, **given))
        assert conforms(answer) and answer["outcome"] in ("done", "nothing_to_do"), answer
        real.setdefault(resource, []).append(answer["data"])

    for resource in ("overview", "inbox", "portfolio", "projects", "memory", "agent-registry", "proposals"):
        ask(across, resource)
    for name in ("trusscalc", "beamcheck"):
        for resource in ("project", "workflow", "plans", "session", "lifecycle", "network", "drafts"):
            ask(across, resource, project=name)
    ask(across, "chain", project="trusscalc", requirement="REQ-0001")
    drafted = request.getfixturevalue("made")
    with_four_drafts(drafted)
    first = LiveAdapter(drafted.project.repo)
    ask(first, "inbox")
    ask(first, "drafts", project="trusscalc")
    for task in (READY, QUESTIONS):
        ask(first, "draft", project="trusscalc", task=task)
    found = {resource: gaps(resource, answers) for resource, answers in real.items()}
    assert {resource: fields for resource, fields in found.items() if fields} == {**NOT_DELIVERED, **OF_OTHER_RECORDS}


@pytest.mark.req("FR-160")
def test_the_six_counts_of_a_project_are_the_records_of_the_core(two):  # noqa: F811
    for made_project in two[:2]:
        name = "trusscalc" if made_project is two[0] else "beamcheck"
        summary, kinds = RegistryAdapter().get("project", project=name)["data"]["summary"], ("workorder", "run", "evidence", "blocker")
        assert summary["approvals"] == len(made_project.records("approval")) and summary["rejections"] == len(made_project.records("rejection"))
        assert summary["blocker_decisions"] == len(made_project.records("decision")) and summary["changes_merged"] == 0
        assert summary["steps_by_factory"] == sum(len(made_project.records(kind)) for kind in kinds) > 0
        assert summary["changes_verified"] == len([one for one in made_project.records("evidence") if one.data["result"] == "passed"])
