"""Tests of the resource `session` with the bounds of the policy beside it (C.1d): what the page reads to show a session
without opening the policy, null or empty while no session is open, and the same from a real project with a throwaway key.
"""

import json

import pytest
from jsonschema import Draft202012Validator

from factory.center import resources
from factory.center.adapters import LiveAdapter
from test_command_center_contract import CONTRACT, SCHEMAS
from test_server_session import made, with_policy  # noqa: F401 - the fixture of the project

SCHEMA = Draft202012Validator(SCHEMAS["session"])
OVERVIEW = {"frame": {"project": "trusscalc", "confidentiality": "open"}, "repository": "example/trusscalc", "project": {}}
BESIDE = ("count", "approves", "projects", "budget_per_plan_usd", "max_hours", "max_approvals")


def errors(data):
    return [error.message for error in SCHEMA.iter_errors(data)]


@pytest.mark.req("FR-172", "IR-028")
def test_the_session_carries_the_bounds_of_its_policy_beside_it_and_null_or_empty_without_a_session():
    policy = {"hash": "sha256:" + "a" * 64, "tasks": "all", "max_hours": 12, "max_approvals": 10, "approves": ["change", "states"],
              "plans": "all", "projects": ["example/trusscalc"], "budget_per_plan_usd": 5}
    status = {"open": True, "session": "SES-20261224T080000Z-1a2b3c", "valid_until": "2026-12-24T20:00:00Z", "approvals_left": 7,
              "ended": [], "plans": [], "policy": policy}
    made = resources.session(OVERVIEW, status)
    assert errors(made) == [] and "folder" not in made["project"]
    assert {key: made[key] for key in BESIDE} == {"count": {"used": 3, "max": 10}, "approves": ["change", "states"],
                                                  "projects": ["example/trusscalc"], "budget_per_plan_usd": 5, "max_hours": 12, "max_approvals": 10}
    assert made["plans"] == [] and made["policy"]["plans"] == "all"                   # the grant's plans, and the clause of the policy
    old = {k: v for k, v in policy.items() if k not in ("projects", "budget_per_plan_usd")}   # a policy of before ADR-0022
    before = resources.session(OVERVIEW, {**status, "policy": old, "approvals_left": 10})
    assert errors(before) == [] and before["projects"] is None and before["budget_per_plan_usd"] is None and before["count"] == {"used": 0, "max": 10}
    none = resources.session(OVERVIEW, {"open": False, "session": None, "valid_until": None, "approvals_left": None, "ended": [], "plans": [],
                                        "policy": None})
    assert errors(none) == [] and {key: none[key] for key in BESIDE} == resources.NO_POLICY_BESIDE
    for case in ("normal", "empty", "warning", "widened"):
        fixture = json.loads((CONTRACT / "fixtures" / f"session.{case}.json").read_text(encoding="utf-8"))["data"]
        assert errors(fixture) == [] and set(BESIDE) <= set(fixture), case
    assert errors({k: v for k, v in made.items() if k != "count"}) != []                 # the page may rely on every field


@pytest.mark.req("FR-172", "IR-028", "SR-056")
def test_a_real_project_answers_the_bounds_of_the_session_it_opened_and_none_before(made):  # noqa: F811
    adapter = LiveAdapter(made.project.repo)
    closed = adapter.get("session")
    assert closed["outcome"] == "done" and errors(closed["data"]) == [] and closed["data"]["open"] is False
    assert {key: closed["data"][key] for key in BESIDE} == resources.NO_POLICY_BESIDE
    grant = with_policy(made)
    opened = LiveAdapter(made.project.repo).get("session")["data"]
    assert errors(opened) == [] and opened["open"] is True and opened["session"] == grant.id
    # `factory session status --json` carries no `projects` and no `budget_per_plan_usd` of the policy yet (`session.policy_clause`
    # of the core and `schemas/cli/session-status.schema.json`): the resource says null for them until it does (report of C.1d)
    assert {key: opened[key] for key in BESIDE} == {"count": {"used": 0, "max": 10}, "approves": ["change", "states", "plan", "decision", "plan-control"],
                                                    "projects": None, "budget_per_plan_usd": None, "max_hours": 12, "max_approvals": 10}
    assert opened["policy"]["plans"] == "all" and opened["plans"] == []
